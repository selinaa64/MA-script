#!/usr/bin/env python3
"""FF2-Staerkung: Sicherung des Code- und Ergebnisstands mit Versionsinformationen und SHA-256.

Aufruf aus 03_IDS/:  python scripts/ff2s_sicherung.py --stand v1.1
Schreibt output/ff2_staerkung/STAND_<stand>.json und bricht ab, wenn die Datei schon existiert (ein Stand
wird nie ueberschrieben). Erfasst: Git-Version (HEAD, Zweig, Status der erfassten Dateien), Python- und
Bibliotheksversionen, SHA-256 der Praeregistrierung, aller beteiligten Codedateien (eigene Skripte und die
eingefroren genutzten Pipeline-Module und Bezuege) und aller Ergebnisdateien unter ff2_staerkung (ohne
Arbeitsordner; archivierte Staende ueber ihr ARCHIV.json), dazu die Liste der Berichtigungen.
"""
from __future__ import annotations

import argparse
import datetime
import json
import platform
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ids import konfig  # noqa: E402
import ff2s_gemeinsam as gm  # noqa: E402
from utils.configs import FEATURES_DIR  # noqa: E402

WURZEL = konfig.BL_ROOT.parent
CODE = ["03_IDS/ids/referenzstatus.py", "03_IDS/ids/konfig.py", "03_IDS/ids/eingaben.py", "03_IDS/ids/entscheider.py", "03_IDS/ids/zustand.py",
        "03_IDS/ids/e7.py", "03_IDS/ids/kennzahlen_v2.py", "03_IDS/scripts/ff2s_gemeinsam.py", "03_IDS/scripts/ff2s_referenzstatus.py",
        "03_IDS/scripts/ff2s_fallakte.py", "03_IDS/scripts/ff2s_wiederverwendung.py", "03_IDS/scripts/ff2s_messluecke.py",
        "03_IDS/scripts/ff2s_pruefung_a.py", "03_IDS/scripts/ff2s_praefix.py", "03_IDS/scripts/ff2s_haltprobe.py", "03_IDS/scripts/pilot_e1.py", "03_IDS/scripts/ff2s_sicherung.py",
        "03_IDS/scripts/pi/e7_lib.sh", "03_IDS/scripts/pi/capture_halt_probe.sh", "03_IDS/scripts/pi/halt_notfall.sh", "03_IDS/tests/test_ff2s_haltprobe.py", "03_IDS/tests/test_ff2s_referenzstatus.py",
        "03_IDS/tests/test_ff2s_ausgaben.py", "02_BL_events/utils/configs.py", "02_BL_events/NEW_analysis_captures/analyse_kern.py",
        "02_BL_events/NEW_analysis_captures/analyze_events.py", "02_BL_events/NEW_analysis_captures/analyze_baseline.py",
        "02_BL_events/models/fold_bezug.py", "02_BL_events/problem_b/build_candidates_a3.py", "02_BL_events/problem_b/regeln_a3.py",
        "02_BL_events/problem_b/eval_a3.py"]
BERICHTIGUNGEN = [
    {"nr": 1, "art": "Implementierungsberichtigung", "datum": "2026-10-29", "titel": "Zeitstempel API -> Client-Antwort",
     "inhalt": "api_events.csv und Client-Log stellen denselben Gleitkomma-Zeitstempel bis 192 ns verschieden dar; Zuordnung zur einzigen Antwort < 1 us.",
     "wirkung": "nur V4/T1: 10 Entscheidungen je Oracle-Zelle, 11 je Classifier-Zelle (E0); E7, Pilot keine", "beleg": "pruefung_a/zeitstempel/"},
    {"nr": 2, "art": "Implementierungsberichtigung", "datum": "2026-10-29", "titel": "Eigene Meldung bei zwei Funkmeldungen im selben Rahmen",
     "inhalt": "Rahmen E-W-B run04 traegt Schliessen 0004 und induzierte Erschuetterung 0005; Root k00004 wurde gegen 0005 bewertet (Woerterbuch ueberschrieb).",
     "wirkung": "E-W-B run04 k00004 in 5 Classifier-Zellen: R1 nicht_uebertragen, U4, T1 falsch, T2 uebersehen (je Variante +1 Fehler); Messluecke 14 Zeilen",
     "beleg": "archiv/v1.0_2026-10-29/ gegen den aktuellen Stand"},
    {"nr": 3, "art": "Robustheit ohne Ergebniswirkung", "datum": "2026-10-29", "titel": "stroeme() bei leerer Eingabe",
     "inhalt": "leere Stromtabelle mit Spalten statt KeyError (nur im Diagnoselauf mit Paketen bis t_dec erreicht)", "wirkung": "keine (Hash referenzstatus_e0.csv unveraendert)"},
    {"nr": 4, "art": "Infrastruktur ohne Ergebniswirkung", "datum": "2026-10-29", "titel": "Arbeitstabellen der Kernschritte ausserhalb von OneDrive",
     "inhalt": "Abbruch OSError 22 beim Schreiben einer Wegwerftabelle unter OneDrive; Tabellen jetzt im lokalen Temp-Ordner", "wirkung": "keine (Selbsttest L = 0 19/19 bitgleich)"},
    {"nr": 5, "art": "Protokollierung", "datum": "2026-10-29", "titel": "Manifest des Selbsttests getrennt",
     "inhalt": "ff2s_messluecke --selbsttest schreibt manifest_selbsttest.json und ueberschreibt das Laufmanifest nicht mehr", "wirkung": "keine"}]


def git(*arg: str) -> str:
    p = subprocess.run(["git", *arg], cwd=WURZEL, capture_output=True, text=True)
    return p.stdout.strip()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--stand", required=True)
    a = ap.parse_args()
    ziel = gm.FF2S / f"STAND_{a.stand}.json"
    if ziel.exists():
        raise SystemExit(f"ABBRUCH: {ziel.name} existiert bereits; ein Stand wird nie ueberschrieben")
    sha_prae = gm.pruefe_praeregistrierung()
    code = {c: gm.sha(WURZEL / c) for c in CODE}
    bezuege = {str(p.relative_to(WURZEL)).replace("\\", "/"): gm.sha(p) for p in sorted((FEATURES_DIR / "_folds" / "bezug").glob("*.json"))}
    ergebnisse, archive = {}, {}
    for p in sorted(gm.FF2S.rglob("*")):
        teile = p.relative_to(gm.FF2S).parts
        if not p.is_file() or "arbeit" in teile or p.name.startswith("STAND_"):
            continue
        if teile[0] == "archiv":
            if p.name == "ARCHIV.json":
                archive[str(p.relative_to(gm.FF2S)).replace("\\", "/")] = gm.sha(p)
            continue
        ergebnisse[str(p.relative_to(gm.FF2S)).replace("\\", "/")] = gm.sha(p)
    status = git("status", "--porcelain", "--", *CODE, "03_IDS/output/ff2_staerkung", "03_IDS/docs/DOKU_FF2.md")
    inhalt = {"stand": a.stand, "erstellt": datetime.datetime.now().isoformat(timespec="seconds"),
              "praeregistrierung_sha256": sha_prae,
              "git": {"head": git("rev-parse", "HEAD"), "zweig": git("rev-parse", "--abbrev-ref", "HEAD"),
                      "hinweis": "nicht committet; Status der erfassten Dateien unten", "status": status.splitlines()},
              "umgebung": {"python": sys.version.split()[0], "pandas": pd.__version__, "numpy": np.__version__,
                           "plattform": platform.platform()},
              "code_sha256": code, "bezuege_sha256": bezuege, "ergebnisse_sha256": ergebnisse, "archivierte_staende": archive,
              "berichtigungen": BERICHTIGUNGEN, "doku": {"03_IDS/docs/DOKU_FF2.md": gm.sha(WURZEL / "03_IDS/docs/DOKU_FF2.md")}}
    ziel.write_text(json.dumps(inhalt, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"   geschrieben: ff2_staerkung/{ziel.name}: {len(code)} Codedateien, {len(bezuege)} Bezuege, {len(ergebnisse)} Ergebnisdateien, "
          f"{len(archive)} archivierte Staende; SHA-256 {gm.sha(ziel)}")


if __name__ == "__main__":
    main()
