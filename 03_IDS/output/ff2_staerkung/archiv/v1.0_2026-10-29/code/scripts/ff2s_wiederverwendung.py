#!/usr/bin/env python3
"""FF2-Staerkung: Wiederverwendung ohne Neuberechnung (Hash-Pruefung).

Aufruf aus 03_IDS/:  python scripts/ff2s_wiederverwendung.py
Vergleicht die in den Manifesten von E0, G1, G2, FF2.1 (inkl. Einzelunterdrueckung), FF2.2, FF2.3, E7,
Pilot und Sensitivitaet des Paarungsfensters festgehaltenen SHA-256 (Eingaben, Rohdaten, Ausgaben) mit den
heutigen Dateien. Schluessel ohne Pfad werden ueber alle gleichnamigen Dateien aufgeloest; 'gleich' heisst,
dass eine von ihnen den festgehaltenen Hash hat (die Datei wird genannt). Nichts wird neu gerechnet.
Ausgabe: output/ff2_staerkung/wiederverwendung.csv
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ids import konfig  # noqa: E402
import ff2s_gemeinsam as gm  # noqa: E402

OUT = konfig.OUTPUT_DIR
WURZEL = konfig.BL_ROOT.parent
MANIFESTE = {"E0": OUT / "manifest.json", "G1": OUT / "g1" / "manifest.json", "G2": OUT / "g2" / "manifest.json",
             "FF2.1": OUT / "ff21" / "manifest.json", "FF2.2": OUT / "ff22" / "manifest.json", "FF2.3": OUT / "ff23" / "manifest.json",
             "E7": OUT / "e7" / "E-V-B" / "manifest.json", "Pilot": OUT / "pilot_e1" / "manifest.json",
             "Sensitivitaet": OUT / "sensitivitaet_fenster" / "manifest.json"}
SUCHE = (konfig.BL_ROOT / "pipeline_output", konfig.BL_ROOT / "NEW_analysis_captures", OUT)


def kandidaten(schluessel: str, ordner: Path, basis: Path | None = None) -> list[Path]:
    k = Path(schluessel.replace("\\", "/"))
    if basis is not None:
        return [basis / k] if (basis / k).exists() else []
    for b in (WURZEL, konfig.BL_ROOT, konfig.IDS_ROOT, OUT, ordner):
        if (b / k).is_file():
            return [b / k]
    if len(k.parts) == 1:
        return sorted({p for s in SUCHE for p in s.rglob(k.name) if p.is_file() and gm.FF2S not in p.parents})
    return []


def pruefe(ergebnis: str, art: str, schluessel: str, soll: str, ordner: Path, basis: Path | None = None) -> dict:
    kand = kandidaten(schluessel, ordner, basis)
    treffer = [p for p in kand if gm.sha(p) == soll]
    status = "gleich" if treffer else ("abweichend" if kand else "fehlt")
    return {"ergebnis": ergebnis, "art": art, "schluessel": schluessel, "status": status, "kandidaten": len(kand),
            "datei": str((treffer or kand or [Path("")])[0].relative_to(WURZEL)) if (treffer or kand) else "",
            "sha_manifest": soll}


def main() -> None:
    sha_prae = gm.pruefe_praeregistrierung()
    vorher = gm.schnappschuss()
    zeilen = []
    for ergebnis, mp in MANIFESTE.items():
        m = json.loads(mp.read_text(encoding="utf-8"))
        for art in ("eingaben_sha256", "ausgaben_sha256"):
            for k, v in m.get(art, {}).items():
                zeilen.append(pruefe(ergebnis, art.split("_")[0], k, v, mp.parent, mp.parent if art == "ausgaben_sha256" else None))
        if "e0_entscheidungen_sha256" in m:
            zeilen.append(pruefe(ergebnis, "eingaben", "e0_entscheidungen.csv", m["e0_entscheidungen_sha256"], mp.parent, OUT))
        if "rohdaten_sha256" in m:
            for k, v in m["rohdaten_sha256"].items():
                zeilen.append(pruefe(ergebnis, "rohdaten", k, v, mp.parent, mp.parent / "rohdaten" / "attacks" / "A3-PILOT" / "run01"))
        if "holdout_manifest_sha256" in m:
            zeilen.append(pruefe(ergebnis, "eingaben", "pipeline_output/holdout/manifest.json", m["holdout_manifest_sha256"], mp.parent, konfig.BL_ROOT))
    df = pd.DataFrame(zeilen)
    gm.schreibe(gm.FF2S, "wiederverwendung.csv", df)
    print(df.groupby(["ergebnis", "status"]).size().unstack(fill_value=0).to_string())
    gm.pruefe_unveraendert(vorher)
    print(f"   Praeregistrierung {sha_prae[:12]}")


if __name__ == "__main__":
    main()
