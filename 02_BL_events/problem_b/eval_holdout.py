#!/usr/bin/env python3
"""Problem B: der Auswertungspfad fuer den Holdout E-W-B-GEN.

Plan und Entscheidungen: docs/problem_b_gen_plan.md (E1 bis E8).

ZWEI BETRIEBSARTEN, EIN PFAD
    --trockenlauf   (Standard) alle Entwicklungsruns der Konfiguration des
                    Holdouts (B). Prueft die Mechanik gegen die eingefrorenen
                    Tabellen; die finalen Artefakte haben diese Runs gesehen,
                    die Kennzahlen sind KEINE Evaluation.
    --oeffnen       E-W-B-GEN. Nur diese Betriebsart laedt den Holdout.
    Beide durchlaufen denselben Code: Laden -> Bezug anwenden -> Stroeme ohne
    Referenz -> finale Artefakte und Regeln anwenden (Entscheidungen) ->
    Zielereignisreferenz anhaengen -> Kennzahlen.

WAS VOR DEN ENTSCHEIDUNGEN GELESEN WIRD
    Die Zielereignisreferenz (Ground Truth: Labels, Ankertabelle,
    Zuordnung Kandidat -> Anker) wird erst NACH den Entscheidungen angehaengt
    und geht in keine Entscheidung ein.
    Beim Laden laeuft s_stoerintervalle der Ereignisanalyse unveraendert. Es
    liest Counter-Luecken des Sniffers, nicht-sensorische Systemmeldungen der
    API und Fehlerschleifen des Long-Poll-Clients und bildet daraus
    Sonderintervalle. Diese beeinflussen die Kandidatenauswahl nicht; sie
    sind nur Kennzeichnung und QC (Spalte sonderintervall).

HIER WIRD NICHTS GELERNT
    Das Skript passt kein Modell an, lernt keine Tabelle und waehlt nichts
    aus. Modelle und Tabellen kommen aus Dateien, deren Pruefsummen im
    Manifest stehen (train_final_holdout.py); weicht eine ab, bricht es ab.
    Stroeme, Merkmale und Regeln kommen aus den eingefrorenen Skripten.

VARIANTEN (E1 bis E3), alle berichtet, keine ausgewaehlt
    A1      primary (pooled) und secondary (B); LR, RF, D7; B0 und B1_trigger
    A3      primary (alle Runs mit lokalem Client) und secondary (B)
    A1+A3   A1-LR und A3 derselben Variante; strict und fallback
    A1+A2   primary und secondary; LR, RF, D7; B0 und B1_trigger
    A2      G1 + RegelA2 primary und secondary. G2 und G3 sind nur fuer C und
            D definiert und werden nicht gerechnet

KENNZAHLEN (E4, E5)
    Fehlalarm      jeder Alert, der kein korrekt gemeldetes Zielereignis ist:
                   falsche Klasse am Ziel, Alert an einer Folgemeldung, Alert
                   ohne Referenz, Alert auf einer Baseline
    je Klasse      Zielereignisse, Recall mit 95-%-Wilson-Intervall und
                   Rohzaehlung, Precision, F1
    Macro-F1_observed   Mittel der F1 ueber die Zielklassen, die in den
                   ausgewerteten Runs mindestens ein Zielereignis haben. Der
                   Klassensatz steht daneben und wird aus der Referenz der
                   Runs bestimmt, nicht festgeschrieben. Nicht mit dem
                   Macro-F1 ueber vier Klassen des Entwicklungssatzes
                   vergleichbar
    Alerts einer Klasse ohne Zielereignis sind Fehlalarme und stehen
    zusaetzlich getrennt.
    Die Wilson-Intervalle sind beschreibend. Die Aktionen stammen aus
    derselben Aufnahme; es ist keine starke populationsstatistische Inferenz.
    Anker und Kandidaten mit unsicherem Zeitpunkt gehen in keine Kennzahl ein.

LATENZ (eingefrorene Entscheidungszeiten, keine neue Definition)
    Latenz = Entscheidungszeit minus Zigbee-Anker, fuer richtig gemeldete
    Zielereignisse. Unkorrigiert; keine Driftkorrektur.
    A1, A1+A2   Entscheidung = Root + ENTSCHEIDUNG_NACH_NS des Live-Trackers
                (Kontext 4,5 s plus ACK-Frist). Der Root eines richtig
                gemeldeten Zielereignisses ist sein Zigbee-Anker
    A3, A2      Entscheidung = Blockende plus Blockpause (entscheidbar_ns);
                Latenz ueber zwei Uhren
    A1+A3       die kausale Logik aus fusion_a1a3.py:
                  A3 klassifizierbar, restore oder Follow-up:
                      max(entscheidbar_ns des A3-Blocks, Root)
                  A3 unknown: strict ebenso, fallback Root + A1-Wartezeit
                  kein A3:    strict Root + D6, fallback Root + A1-Wartezeit
                Wo ein A3-Block eingeht, Latenz ueber zwei Uhren

ROHDATEN
    Labels und Long-Poll-Mitschnitt eines Runs liegen im Datensatz unter
    dataset/<gruppe>/<condition>/<run>. Die Gruppe wird nicht festgeschrieben,
    sondern wie in der Aufbereitung (build_ground_truth.py) am Ordner des
    Runs gefunden: die Entwicklungsruns liegen unter 'events', der Holdout in
    einer eigenen Gruppe. Vor dem Laden prueft das Skript, dass alle
    Eingabedateien vorhanden sind; fehlt eine, bricht es ab, bevor
    oeffnung.json geschrieben wird.

LEERE STROEME
    Enthalten die Runs keinen A3- oder keinen G1-Kandidaten, stehen die
    Zeilen der Sicht trotzdem in kennzahlen.csv (Candidate Recall 0, keine
    Alerts). A1+A3 rechnet dann jeden Root als 'kein A3'.

SICHERUNGEN
    Manifest      jede Pruefsumme wird vor jedem Lauf geprueft
    --oeffnen     nur mit bestandenem, wiederholtem Trockenlauf zum selben
                  Manifest, sauberem Arbeitsstand und der Markierung
                  HOLDOUT_TAG auf dem aktuellen Commit
    Einmaligkeit  --oeffnen schreibt holdout/gen/oeffnung.json, bevor es den
                  Holdout laedt. Existiert die Datei, ist nur noch eine
                  Reproduktion mit demselben Manifest moeglich (Ausgabe nach
                  holdout/gen_reproduktion/, Vergleich der Pruefsummen) oder
                  ein technischer Rerun (--technischer-rerun NAME, Ausgabe
                  nach holdout/gen_technischer_rerun_NAME/; die urspruengliche
                  Ausgabe bleibt, docs/holdout_protokoll.md, E7)
    Ausgabe       nur unter pipeline_output/holdout/

AUSGABE (trockenlauf/ bzw. gen/)
    laeufe.csv            die ausgewerteten Runs
    anker.csv             Referenz: Ankertabelle der Runs
    a1_roots.csv          A1 und A1+A2: je Variante, Modell und Root
    a3_kandidaten.csv     A3: je Variante und Kandidat
    a1a3_roots.csv        A1+A3: je Variante und Root, mit den
                          Entscheidungszeiten von strict und fallback
    a2_kandidaten.csv     A2: je Variante und G1-Kandidat
    kennzahlen.csv        je Sicht, Variante, Modell und Ausgang
    klassen.csv           je Klasse, mit Wilson-Intervall
    fehlalarme.csv        nach Herkunft und Klasse
    pruefungen.csv        nur Trockenlauf: die Gleichheitspruefungen
    protokoll.json        nur Trockenlauf: bestanden, Manifest, Pruefsummen
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import hashlib
import io
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import DATASET_ROOT, OUTPUT_ROOT, PREPARED_ETH_DIR, PREPARED_ZIGBEE_DIR

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "NEW_analysis_captures"))
import analyse_kern as kern
import analyze_baseline as ab
import analyze_events as ae

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "features"))
import build_features as bf
from build_windows import NACH_NS, VOR_NS, ZIELKLASSE

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "models"))
import fold_bezug as fb

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_candidates import VARIANTE, kandidaten_eines_runs, merkmalsspalten
from build_candidates_a2 import bloecke_der_aufnahmen
from build_candidates_a3 import kandidaten_der_aufnahmen
from dedup_eval import B1_EINGABEN, b1_zustand
from eval_a3 import (FOLGE_NS, LABEL_TOLERANZ_S, LABEL_ZU_ZIGBEE, TOLERANZ_NS, gierig,
                     haenge_referenz_an)
from live_modell import LiveModell
from live_tracker import ENTSCHEIDUNG_NACH_NS
from regeln import R1Knoten
from regeln_a3 import UNKNOWN, A3Folge
from regeln_fusion import KEIN_A3
from regeln_fusion import UNKNOWN as A3_UNKNOWN
from regeln_fusion import VARIANTEN as FUSIONSVARIANTEN
from regeln_fusion import a3_fall, ausgang, paare

HOLDOUT_DIR = OUTPUT_ROOT / "holdout"
ARTEFAKT_DIR = HOLDOUT_DIR / "artefakte"
MANIFEST_JSON = HOLDOUT_DIR / "manifest.json"
TROCKEN_DIR = HOLDOUT_DIR / "trockenlauf"
GEN_DIR = HOLDOUT_DIR / "gen"
PROTOKOLL_JSON = TROCKEN_DIR / "protokoll.json"
OEFFNUNG_JSON = GEN_DIR / "oeffnung.json"
BEZUG_JSON = fb.BEZUG_DIR / "alle_baselines.json"
HOLDOUT_TAG = "holdout-gen-bereit"
PROBLEM_B = OUTPUT_ROOT / "problem_b"
MODELLE = ("lr", "rf", "d7")
HAUPTMODELL = "lr"
REGELN = ("B0", "B1_trigger")
DIENST_A2, DIENST_A3 = "tcp_443", "tcp_8444"
A2_MERKMAL = "fusion_a2_bei_fokus"
ZIELKLASSEN = ["window_open", "window_close", "motion", "shock"]


TEXTDATEIEN = {".py", ".json", ".csv"}


def sha256(pfad: Path) -> str:
    """Pruefsumme des Inhalts. Bei Textdateien unabhaengig vom Zeilenende:
    git kann sie beim Auschecken zwischen LF und CRLF umschreiben, und das
    darf keine Pruefsumme aendern."""
    daten = Path(pfad).read_bytes()
    if Path(pfad).suffix in TEXTDATEIEN:
        daten = daten.replace(b"\r\n", b"\n")
    return hashlib.sha256(daten).hexdigest()


def still(funktion, *argumente):
    with contextlib.redirect_stdout(io.StringIO()):
        return funktion(*argumente)


def wilson(x: int, n: int) -> tuple[float, float]:
    """95-%-Wilson-Intervall fuer x von n."""
    if n == 0:
        return float("nan"), float("nan")
    z = 1.959963984540054
    p = x / n
    mitte = (p + z * z / (2 * n)) / (1 + z * z / n)
    halb = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    # an den Raendern exakt: 0 von n hat die Untergrenze 0, n von n die Obergrenze 1
    return (0.0 if x == 0 else max(0.0, mitte - halb),
            1.0 if x == n else min(1.0, mitte + halb))


# =============================================================================
# SICHERUNGEN
# =============================================================================

def pruefe_manifest(manifest_json: Path = MANIFEST_JSON, artefakt_dir: Path = ARTEFAKT_DIR,
                    bezug_json: Path = BEZUG_JSON) -> tuple[dict, str]:
    """Manifest laden und jede Pruefsumme nachrechnen. Rueckgabe: Manifest und
    seine eigene Pruefsumme."""
    manifest = json.loads(manifest_json.read_text(encoding="utf-8"))
    soll = {artefakt_dir / a["datei"]: a["sha256"] for a in manifest["artefakte"]}
    soll[bezug_json] = manifest["bezug"]["sha256"]
    soll[PROBLEM_B / "live_modell" / manifest["live_modell_a1"]["datei"]] = \
        manifest["live_modell_a1"]["sha256"]
    for datei, summe in manifest["regeln_code"].items():
        soll[Path(__file__).resolve().parent / datei] = summe
    for pfad, summe in soll.items():
        if not pfad.exists() or sha256(pfad) != summe:
            raise ValueError(f"Pruefsumme weicht vom Manifest ab oder Datei fehlt: {pfad.name}")
    return manifest, sha256(manifest_json)


def hindernisse_oeffnung(manifest_sha: str, protokoll: dict | None, arbeitsstand_sauber: bool,
                         tags_am_commit: list[str]) -> list[str]:
    """Was dem Oeffnen des Holdouts entgegensteht (leer = nichts)."""
    aus = []
    if protokoll is None:
        aus.append("kein Protokoll eines Trockenlaufs")
    else:
        if not protokoll.get("bestanden"):
            aus.append("der Trockenlauf ist nicht bestanden")
        if protokoll.get("manifest_sha256") != manifest_sha:
            aus.append("der Trockenlauf gehoert zu einem anderen Manifest")
        if not protokoll.get("wiederholung_bytegleich"):
            aus.append("der Trockenlauf wurde nicht bytegleich wiederholt")
    if not arbeitsstand_sauber:
        aus.append("der Arbeitsstand ist nicht sauber (uncommittete Aenderungen)")
    if HOLDOUT_TAG not in tags_am_commit:
        aus.append(f"der aktuelle Commit traegt die Markierung {HOLDOUT_TAG} nicht")
    return aus


def git(*argumente: str) -> str:
    return subprocess.run(["git", *argumente], cwd=Path(__file__).resolve().parents[1],
                          capture_output=True, text=True, check=True).stdout.strip()


def ausgaben_summen(verzeichnis: Path) -> dict[str, str]:
    return {p.name: sha256(p) for p in sorted(verzeichnis.glob("*.csv"))}


# =============================================================================
# LADEN
# =============================================================================

def rohdaten_verzeichnis(condition: str, run: str) -> Path:
    """Der Ordner des Runs im Datensatz, dataset/<gruppe>/<condition>/<run>,
    gefunden wie in der Aufbereitung (prepare/build_ground_truth.py sucht
    '*/*/*/labels.csv'). Genau ein Treffer, sonst Fehler."""
    treffer = sorted(p for p in DATASET_ROOT.glob(f"*/{condition}/{run}") if p.is_dir())
    if len(treffer) != 1:
        raise ValueError(f"{condition}/{run}: {len(treffer)} Ordner im Datensatz statt genau "
                         f"einem")
    return treffer[0]


def fehlende_eingaben(bedingungen: list[str]) -> list[str]:
    """Was vor dem Laden fehlt (leer = nichts). Prueft nur, ob Dateien da
    sind; liest keinen Inhalt ausser dem Run-Index."""
    index = [r for r in kern.lies_tabelle(kern.RUN_INDEX_CSV)
             if r["usable"] == "True" and r["condition"] in bedingungen]
    if not index:
        return [f"kein auswertbarer Run der Bedingungen {bedingungen} im Run-Index"]
    aus = []
    for r in index:
        cond, run = r["condition"], r["run"]
        for pfad in (PREPARED_ZIGBEE_DIR / cond / run / f"{cond}_{run}_ZIGBEE.csv",
                     PREPARED_ETH_DIR / cond / run / f"{cond}_{run}_ETH0.csv"):
            if not pfad.is_file():
                aus.append(f"{cond}/{run}: aufbereitete Datei fehlt: {pfad.name}")
        try:
            if not (rohdaten_verzeichnis(cond, run) / "labels.csv").is_file():
                aus.append(f"{cond}/{run}: labels.csv fehlt im Ordner des Runs")
        except ValueError as fehler:
            aus.append(str(fehler))
    return aus


def lade(bedingungen: list[str], konfiguration: str, mit_baselines: bool) -> tuple[list, list]:
    """Baselines und Ereignisaufnahmen laden und vorbereiten wie
    fold_bezug.lade_aufnahmen - aber nur die genannten Bedingungen."""
    index = [r for r in kern.lies_tabelle(kern.RUN_INDEX_CSV) if r["usable"] == "True"]

    def aufnahme(r: dict, rolle: str) -> kern.Aufnahme:
        cond, run = r["condition"], r["run"]
        return kern.Aufnahme(
            condition=cond, run=run, konfiguration=konfiguration, rolle=rolle,
            valid_from_ns=int(r["valid_from_ns"]), valid_to_ns=int(r["valid_to_ns"]),
            zigbee=kern.lade_kanal(PREPARED_ZIGBEE_DIR / cond / run / f"{cond}_{run}_ZIGBEE.csv"),
            eth=kern.lade_kanal(PREPARED_ETH_DIR / cond / run / f"{cond}_{run}_ETH0.csv"))

    index.sort(key=lambda r: (r["condition"], r["run"]))
    ereignisse = [aufnahme(r, "ereignis") for r in index if r["condition"] in bedingungen]
    baselines = [aufnahme(r, ab.ROLLE[r["condition"]]) for r in index
                 if mit_baselines and ab.KONFIGURATION.get(r["condition"]) == konfiguration]
    if not ereignisse:
        raise ValueError(f"Keine Aufnahme der Bedingungen {bedingungen} im Run-Index")
    # s_stoerintervalle sucht den Long-Poll-Mitschnitt unter <Gruppe>/<condition>/<run>
    gruppen = {rohdaten_verzeichnis(a.condition, a.run).parents[1] for a in ereignisse}
    if len(gruppen) != 1:
        raise ValueError(f"Die Ereignisaufnahmen liegen in {len(gruppen)} Gruppen des Datensatzes")
    ae.EREIGNIS_ROHDATEN = gruppen.pop()
    for liste in (baselines, ereignisse):
        rueckfall: dict[str, set[str]] = {}
        for a in liste:
            for kurz, euis in kern.lerne_kurzadressen(a.zigbee).items():
                rueckfall.setdefault(kurz, set()).update(euis)
        for a in liste:
            kern.u1_zigbee_einordnen(a, rueckfall)
            kern.u1_eth_einordnen(a)
    if baselines:
        ab.s3_sonderintervalle(baselines)
    ae.s_stoerintervalle(ereignisse)
    if baselines:
        kern.z3_laengen(baselines)
    kern.z3_laengen(ereignisse)
    return baselines, ereignisse


# =============================================================================
# STROEME OHNE REFERENZ
# =============================================================================

def art(a) -> str:
    return "baseline" if a.rolle != "ereignis" else "ereignis"


def a1_strom(aufnahmen: list, spalten: list[str]) -> pd.DataFrame:
    """Kandidaten, Kontext, Merkmale und R1 wie build_candidates.main."""
    zeilen = []
    for a in aufnahmen:
        funk = bf.Funkverkehr(a.zigbee)
        kand = kandidaten_eines_runs(a.zigbee)
        reihenfolge = list(dict.fromkeys(funk.k2c_knoten))
        for i, (t, adresse) in enumerate(zip(kand["epoch_ns"], kand["wpan_src16"])):
            t, start, ende = int(t), int(t) - VOR_NS, int(t) + NACH_NS
            m = bf.funkmerkmale(funk, start, ende, t, a.valid_from_ns, fokus=(adresse, t))
            zeilen.append({
                "kandidat_id": f"{a.condition}_{a.run}_k{i + 1:05d}",
                "condition": a.condition, "run": a.run, "konfiguration": a.konfiguration,
                "aufnahmeart": art(a), "kandidat_ns": t,
                "t_rel_s": round((t - a.valid_from_ns) / 1e9, 3),
                "knoten_im_run": f"k{reihenfolge.index(adresse) + 1}",
                "start_ns": start, "end_ns": ende,
            } | {s: m[s] for s in spalten})
    k = pd.DataFrame(zeilen, columns=["kandidat_id", "condition", "run", "konfiguration",
                                      "aufnahmeart", "kandidat_ns", "t_rel_s", "knoten_im_run",
                                      "start_ns", "end_ns"] + spalten)
    k["r1_rolle"] = ""
    for _, g in k.groupby(["condition", "run", "knoten_im_run"], sort=False):
        r1 = R1Knoten(NACH_NS)
        for idx, t in zip(g.index, g["kandidat_ns"]):
            k.at[idx, "r1_rolle"] = r1.rolle(int(t))
    return k


def ausgaenge_b(v: pd.DataFrame) -> pd.DataFrame:
    """B0 und B1_trigger fuer die Roots EINER Gruppe (ein Modell, eine
    Variante), je Run in zeitlicher Folge. v braucht B1_EINGABEN, condition,
    run. Rueckgabe: B0, B1_trigger (Klasse oder ''), b1_unterdrueckt."""
    aus = pd.DataFrame({"B0": np.where(v["vorhersage"] != "idle", v["vorhersage"], ""),
                        "B1_trigger": "", "b1_unterdrueckt": False}, index=v.index)
    for _, g in v.groupby(["condition", "run"], sort=False):
        g = g.sort_values("kandidat_ns")
        zustand = b1_zustand(g[B1_EINGABEN], "trigger")
        aus.loc[g.index, "b1_unterdrueckt"] = zustand["unterdrueckt"].to_numpy()
        aus.loc[g.index, "B1_trigger"] = np.where(
            (g["vorhersage"] != "idle") & ~zustand["unterdrueckt"], g["vorhersage"], "")
    return aus


def a3_folge(k: pd.DataFrame) -> pd.DataFrame:
    """Follow-up-Regel von A3 je Run in zeitlicher Folge. k braucht
    condition, run, kandidat_ns, meldungsart. Rueckgabe: a3_rolle, alert."""
    aus = pd.DataFrame({"a3_rolle": "", "alert": ""}, index=k.index)
    for _, g in k.groupby(["condition", "run"], sort=False):
        g = g.sort_values("kandidat_ns")
        regel = A3Folge(FOLGE_NS)
        for idx, t, meldungsart in zip(g.index, g["kandidat_ns"], g["meldungsart"]):
            z = regel.schritt(int(t), meldungsart)
            aus.at[idx, "a3_rolle"], aus.at[idx, "alert"] = z["rolle"], z["alert"]
    return aus


def fusion_a1a3(roots: pd.DataFrame, a3: pd.DataFrame) -> pd.DataFrame:
    """Je Root der zugeordnete A3-Kandidat, die Ausgaenge strict und
    fallback (regeln_fusion) und die kausalen Entscheidungszeiten wie in
    fusion_a1a3.py. roots: condition, run, kandidat_ns, A1_B1_trigger. a3:
    condition, run, kandidat_id, kandidat_ns, entscheidbar_ns, meldungsart,
    a3_rolle, alert."""
    aus = pd.DataFrame({"a3_kandidat_id": "", "a3_fall": "", "strict": "", "fallback": "",
                        "a3_entscheidbar_ns": "", "strict_entscheidung_ns": 0,
                        "fallback_entscheidung_ns": 0, "fallback_quelle": ""},
                       index=roots.index).astype({"a3_entscheidbar_ns": object})
    for (cond, run), g in roots.groupby(["condition", "run"], sort=False):
        g = g.sort_values("kandidat_ns")
        kand = a3[(a3["condition"] == cond) & (a3["run"] == run)].sort_values(
            "kandidat_ns").reset_index(drop=True)
        zuordnung = paare(g["kandidat_ns"].astype("int64").tolist(),
                          kand["kandidat_ns"].astype("int64").tolist(), TOLERANZ_NS)
        for i, (idx, a1, root) in enumerate(zip(g.index, g["A1_B1_trigger"],
                                                g["kandidat_ns"].astype("int64"))):
            partner = kand.loc[zuordnung[i]].to_dict() if i in zuordnung else None
            fall = a3_fall(partner)
            aus.at[idx, "a3_kandidat_id"] = partner["kandidat_id"] if partner else ""
            aus.at[idx, "a3_fall"] = fall
            for variante in FUSIONSVARIANTEN:
                aus.at[idx, variante] = ausgang(variante, a1, partner)
            # kausale Entscheidungszeit je Variante (fusion_a1a3.py, Modulkopf)
            root = int(root)
            a1_zeit = root + ENTSCHEIDUNG_NACH_NS
            a3_zeit = max(int(partner["entscheidbar_ns"]), root) if partner else None
            aus.at[idx, "a3_entscheidbar_ns"] = int(partner["entscheidbar_ns"]) if partner else ""
            aus.at[idx, "strict_entscheidung_ns"] = root + TOLERANZ_NS if fall == KEIN_A3 \
                else a3_zeit
            aus.at[idx, "fallback_entscheidung_ns"] = a1_zeit if fall in (KEIN_A3, A3_UNKNOWN) \
                else a3_zeit
            aus.at[idx, "fallback_quelle"] = "a1" if fall in (KEIN_A3, A3_UNKNOWN) else "a3"
    return aus


# =============================================================================
# REFERENZ (nur zum Bewerten)
# =============================================================================

ANKER_SPALTEN = ["condition", "run", "konfiguration", "event_id", "event_class", "event_role",
                 "ereignisart", "anchor_status", "anker_ns", "t_rel_s", "primaer_event_id"]


def ankertabelle(ereignisse: list, arbeit: Path) -> pd.DataFrame:
    """Ankertabelle der Ereignisaufnahmen mit dem Code der Ereignisanalyse."""
    ae.BEOBACHTUNGEN_CSV = arbeit / "beobachtungen.csv"
    zeilen = still(ae.a_ankertabelle, ereignisse)
    anker = pd.DataFrame(zeilen)
    if anker.empty:
        raise ValueError("Die Referenz der Ereignisaufnahmen ist leer")
    anker["anker_ns"] = anker["anker_ns"].astype(str)
    anker["t_rel_s"] = anker["t_rel_s"].astype(str)
    anker["ist_ziel"] = (anker["ereignisart"] == "primaer") & anker["event_class"].isin(ZIELKLASSE)
    anker["klasse"] = anker["event_class"].map(ZIELKLASSE)
    return anker


def pruefe_label_zigbee(anker: pd.DataFrame) -> pd.DataFrame:
    """Label -> Zigbee-Ereignis ohne die API, verglichen mit der Ankertabelle
    (dieselbe Regel wie eval_a3.pruefe_label_zigbee, fuer die geladenen Runs)."""
    zb = pd.DataFrame(kern.lies_tabelle(kern.ZIGBEE_EVENTS_CSV))
    zeilen = []
    for (cond, run), g in anker[anker["ist_ziel"]].groupby(["condition", "run"]):
        labels = [z for z in kern.lies_tabelle(rohdaten_verzeichnis(cond, run) / "labels.csv")
                  if z["action"] in LABEL_ZU_ZIGBEE]
        z = zb[(zb["condition"] == cond) & (zb["run"] == run)].reset_index(drop=True)
        kandidaten = []
        for i, lab in enumerate(labels):
            t = float(lab["epoch"]) * 1e9
            dienst, zustand = LABEL_ZU_ZIGBEE[lab["action"]]
            for j, e in z[(z["service"] == dienst) & (z["state_value"] == zustand)].iterrows():
                d = abs(int(e["frame_epoch_ns"]) - t) / 1e9
                if d <= LABEL_TOLERANZ_S:
                    kandidaten.append((d, i, j))
        zuordnung = gierig(kandidaten)
        direkt = {int(z.loc[j, "frame_epoch_ns"]) for j in zuordnung.values()}
        tabelle = {int(a) for a in g["anker_ns"] if a != ""}
        zeilen.append({"condition": cond, "run": run, "labels": len(labels),
                       "zielereignisse_ankertabelle": len(g),
                       "labels_mit_zigbee_ereignis": len(zuordnung),
                       "gleicher_frame_wie_ankertabelle": len(direkt & tabelle),
                       "identisch": direkt == tabelle and len(labels) == len(g)})
    return pd.DataFrame(zeilen)


def a1_referenz(k: pd.DataFrame, anker: pd.DataFrame) -> pd.DataFrame:
    """gt_typ, gt_primaer_id, gt_klasse, herkunft je A1-Kandidat, wie
    eval_candidates.main und classify_candidates.main."""
    mit = anker[anker["anker_ns"] != ""].assign(anker_ns=lambda x: x["anker_ns"].astype("int64"))
    je_frame: dict[tuple[str, str, int], list] = {}
    for a in mit.itertuples(index=False):
        je_frame.setdefault((a.condition, a.run, a.anker_ns), []).append(a)
    typ, primaer = [], []
    for c in k.itertuples(index=False):
        refs = je_frame.get((c.condition, c.run, c.kandidat_ns), [])
        ziele = [a for a in refs if a.ist_ziel]
        if ziele:
            sicher = [a for a in ziele if a.anchor_status == "ok"]
            a = (sicher or ziele)[0]
            typ.append(("ziel:" if sicher else "ziel_unsicher:") + ZIELKLASSE[a.event_class])
            primaer.append(a.event_id)
        elif refs:
            typ.append(refs[0].ereignisart)
            primaer.append(refs[0].primaer_event_id)
        else:
            typ.append("bericht_2h" if c.aufnahmeart == "baseline" else "ohne_referenz")
            primaer.append("")
    aus = pd.DataFrame({"gt_typ": typ, "gt_primaer_id": primaer}, index=k.index)
    for _, g in k.groupby(["condition", "run", "knoten_im_run"]):
        zeiten = g["kandidat_ns"].to_numpy()
        typen = aus.loc[g.index, "gt_typ"].to_numpy()
        for i, idx in enumerate(g.index):
            if typen[i] != "ohne_referenz":
                continue
            davor = [j for j in range(i) if typen[j] in ("ziel:motion", "ziel_unsicher:motion")
                     and 0 < zeiten[i] - zeiten[j] <= NACH_NS]
            if davor:
                aus.at[idx, "gt_typ"] = "folge_motion_2"
                aus.at[idx, "gt_primaer_id"] = aus.loc[g.index[davor[-1]], "gt_primaer_id"]
    aus["gt_klasse"] = aus["gt_typ"].str.replace("ziel_unsicher:", "ziel:").str.removeprefix(
        "ziel:")
    aus["herkunft"] = herkunft_aus(aus["gt_typ"])
    return aus


def herkunft_aus(gt_typ: pd.Series) -> pd.Series:
    return pd.Series(np.where(gt_typ.str.startswith("ziel:"), "ziel",
                              np.where(gt_typ.str.startswith("ziel_unsicher"), "ziel_unsicher",
                                       gt_typ)), index=gt_typ.index)


def strom_referenz(strom: pd.DataFrame, anker: pd.DataFrame) -> pd.DataFrame:
    """Referenz fuer A3- und A2-Kandidaten (eval_a3.haenge_referenz_an) mit
    den einheitlichen Spalten herkunft und gt_klasse."""
    if strom.empty:
        return strom.assign(gt_typ="", gt_event_id="", gt_primaer_id="", gt_anker_ns="",
                            gt_versatz_s="", herkunft="", gt_klasse="")
    k = haenge_referenz_an(strom, anker)
    k["herkunft"] = herkunft_aus(k["gt_typ"])
    k["gt_klasse"] = k["gt_typ"].str.replace("ziel_unsicher:", "ziel:").str.removeprefix("ziel:")
    return k


# =============================================================================
# KENNZAHLEN
# =============================================================================

def kennzahlen(e: pd.DataFrame, ziele_alle: pd.DataFrame, baseline_h: float) -> tuple[dict, list, list]:
    """Kennzahlen fuer eine Gruppe von Einheiten (Roots oder Kandidaten) mit
    den Spalten alert, herkunft, gt_klasse, gt_primaer_id, aufnahmeart und
    wahlweise latenz_s. Rueckgabe: Zusammenfassung, Zeilen je Klasse,
    Fehlalarme nach Herkunft."""
    ziele = ziele_alle[ziele_alle["anchor_status"] == "ok"]
    vorhanden = [k for k in ZIELKLASSEN if (ziele["klasse"] == k).any()]
    m = e[e["herkunft"] != "ziel_unsicher"]
    gemeldet = m[m["alert"] != ""]
    richtig = gemeldet[(gemeldet["herkunft"] == "ziel") & (gemeldet["alert"] == gemeldet["gt_klasse"])]
    falsch = gemeldet.drop(richtig.index)
    herkunft = np.where(falsch["herkunft"] == "ziel", "ziel_falsche_klasse", falsch["herkunft"])
    mit_kandidat = set(m.loc[m["herkunft"] == "ziel", "gt_primaer_id"]) & set(ziele["event_id"])
    richtig_ids = set(richtig["gt_primaer_id"])
    klassen = []
    for k in ZIELKLASSEN:
        z = ziele[ziele["klasse"] == k]
        tp = int(z["event_id"].isin(richtig_ids).sum())
        alerts = int((gemeldet["alert"] == k).sum())
        kand = int(z["event_id"].isin(mit_kandidat).sum())
        r = tp / len(z) if len(z) else float("nan")
        p = tp / alerts if alerts else 0.0
        von, bis = wilson(tp, len(z))
        kvon, kbis = wilson(kand, len(z))
        klassen.append({
            "klasse": k, "im_klassensatz": k in vorhanden, "zielereignisse": len(z),
            "mit_kandidat": kand,
            "candidate_recall": round(kand / len(z), 4) if len(z) else "",
            "candidate_recall_wilson_von": round(kvon, 4) if len(z) else "",
            "candidate_recall_wilson_bis": round(kbis, 4) if len(z) else "",
            "richtig_gemeldet": tp, "alerts_der_klasse": alerts,
            "recall": round(r, 4) if len(z) else "",
            "recall_wilson_von": round(von, 4) if len(z) else "",
            "recall_wilson_bis": round(bis, 4) if len(z) else "",
            "precision": round(p, 4) if len(z) or alerts else "",
            "f1": (round(2 * p * r / (p + r), 4) if p + r else 0.0) if len(z) else ""})
    f1 = [z["f1"] for z in klassen if z["klasse"] in vorhanden]
    je_ziel = (gemeldet[gemeldet["gt_primaer_id"] != ""].groupby("gt_primaer_id").size()
               .reindex(ziele["event_id"]).fillna(0))
    n = len(ziele)
    cr_von, cr_bis = wilson(len(mit_kandidat), n)
    r_von, r_bis = wilson(len(richtig), n)
    folgen = m[m["herkunft"] == "folge_restore"]
    auf_basis = gemeldet[gemeldet["aufnahmeart"] == "baseline"]
    latenz = (richtig["latenz_s"].astype(float) if "latenz_s" in richtig
              else pd.Series(dtype=float)).dropna()
    zusammen = {
        "einheiten": len(m), "zielereignisse": n,
        "zielereignisse_unsicher": len(ziele_alle) - n,
        "klassensatz": ", ".join(vorhanden),
        "ziele_mit_kandidat": len(mit_kandidat),
        "candidate_recall": round(len(mit_kandidat) / n, 4) if n else "",
        "candidate_recall_wilson_von": round(cr_von, 4) if n else "",
        "candidate_recall_wilson_bis": round(cr_bis, 4) if n else "",
        "alerts": len(gemeldet), "alerts_richtig": len(richtig),
        "recall_gesamt": round(len(richtig) / n, 4) if n else "",
        "recall_gesamt_wilson_von": round(r_von, 4) if n else "",
        "recall_gesamt_wilson_bis": round(r_bis, 4) if n else "",
        "fehlalarme": len(falsch),
        "fehlalarme_falsche_klasse_am_ziel": int((herkunft == "ziel_falsche_klasse").sum()),
        "fehlalarme_restore": int((herkunft == "folge_restore").sum()),
        "fehlalarme_induziert": int((herkunft == "folge_induziert").sum()),
        "fehlalarme_ohne_referenz": int((herkunft == "ohne_referenz").sum()),
        "fehlalarme_baseline": int(np.isin(herkunft, ["baseline", "bericht_2h"]).sum()),
        "fehlalarme_sonst": int((~np.isin(herkunft, [
            "ziel_falsche_klasse", "folge_restore", "folge_induziert", "ohne_referenz",
            "baseline", "bericht_2h"])).sum()),
        "alerts_klasse_ohne_zielereignis": int((~gemeldet["alert"].isin(vorhanden)).sum()),
        "macro_f1_observed": round(float(np.mean(f1)), 4) if f1 else "",
        "ziele_ohne_alert": int((je_ziel == 0).sum()),
        "alerts_je_zielereignis": round(float(je_ziel.mean()), 3) if n else "",
        "zielereignisse_mit_mehreren_alerts": int((je_ziel >= 2).sum()),
        "rueckstellungen": len(folgen),
        "rueckstellungen_gemeldet": int((folgen["alert"] != "").sum()),
        "baseline_h": round(baseline_h, 2),
        "alerts_baseline": len(auf_basis),
        "alerts_baseline_je_h": round(len(auf_basis) / baseline_h, 3) if baseline_h else "",
        "latenz_median_s": round(float(latenz.median()), 3) if len(latenz) else "",
        "latenz_max_s": round(float(latenz.max()), 3) if len(latenz) else "",
    }
    fehl = [{"herkunft": h, "alert": klasse, "anzahl": int(anzahl)}
            for (h, klasse), anzahl in pd.Series(1, index=pd.MultiIndex.from_arrays(
                [herkunft, falsch["alert"]])).groupby(level=[0, 1]).sum().items()]
    return zusammen, klassen, fehl


# =============================================================================
# DER PFAD
# =============================================================================

def werte_aus(bedingungen: list[str], mit_baselines: bool, manifest: dict, aus_dir: Path) -> dict:
    """Der ganze Pfad fuer die genannten Bedingungen. Schreibt die Tabellen
    nach aus_dir und gibt sie fuer die Pruefungen des Trockenlaufs zurueck."""
    aus_dir.mkdir(parents=True, exist_ok=True)
    arbeit = aus_dir / "arbeit"
    arbeit.mkdir(exist_ok=True)
    kern.setze_ausgabe(arbeit, "holdout_")
    konfiguration = manifest["holdout"]["konfiguration"]
    spalten = merkmalsspalten()
    artefakte = {(a["sicht"], a["variante"]): ARTEFAKT_DIR / a["datei"]
                 for a in manifest["artefakte"]}
    varianten = list(manifest["varianten"])
    bezug = json.loads(BEZUG_JSON.read_text(encoding="utf-8"))

    # --- 1. Laden, 2. Bezug anwenden ---
    baselines, ereignisse = still(lade, bedingungen, konfiguration, mit_baselines)
    alle = baselines + ereignisse
    cloud, _, _ = still(fb.wende_an, BEZUG_JSON, alle)
    laeufe = pd.DataFrame([{
        "condition": a.condition, "run": a.run, "konfiguration": a.konfiguration,
        "aufnahmeart": art(a), "dauer_h": round(a.dauer_s / 3600, 4),
        "mit_a3": bool((a.eth["dienst"] == DIENST_A3).any())} for a in alle])
    baseline_h = float(laeufe.loc[laeufe["aufnahmeart"] == "baseline", "dauer_h"].sum())

    # --- 3. Stroeme ohne Referenz ---
    k1 = a1_strom(alle, spalten)
    roots = k1[k1["r1_rolle"] == "root"].copy()
    roots[A2_MERKMAL] = [
        bf.ethmerkmale(cloud.get((c, r)), None, False, int(s), int(e), int(t))[A2_MERKMAL]
        for c, r, s, e, t in zip(roots["condition"], roots["run"], roots["start_ns"],
                                 roots["end_ns"], roots["kandidat_ns"])]
    mit_a3 = [a for a in alle if (a.eth["dienst"] == DIENST_A3).any()]
    # Ein leerer Strom bringt die Spalte der Kennung schon mit; sie wird hier vergeben
    k3 = kandidaten_der_aufnahmen(mit_a3, bezug["blockpause_s"][DIENST_A3]).drop(
        columns="kandidat_id", errors="ignore")
    k3.insert(0, "kandidat_id", [f"{c}_{r}_a3_{i:04d}" for c, r, i in zip(
        k3["condition"], k3["run"], k3.groupby(["condition", "run"]).cumcount() + 1)])
    b2 = bloecke_der_aufnahmen(alle, bezug["blockpause_s"][DIENST_A2])
    k2 = b2[b2["g1"].astype(bool)].reset_index(drop=True).drop(columns="block_id",
                                                               errors="ignore")
    k2.insert(0, "block_id", [f"{c}_{r}_a2_{i:05d}" for c, r, i in zip(
        k2["condition"], k2["run"], k2.groupby(["condition", "run"]).cumcount() + 1)])

    # --- 4. Entscheiden: finale Artefakte und eingefrorene Regeln ---
    kopf = ["kandidat_id", "condition", "run", "konfiguration", "aufnahmeart", "knoten_im_run",
            "kandidat_ns", "t_rel_s", "zweiter_52_vorhanden", A2_MERKMAL]
    a1_teile = []
    for sicht in ("A1", "A1+A2"):
        for variante in varianten:
            modelle = joblib.load(artefakte[(sicht, variante)])
            for modell, (vorhersage, _) in modelle.sage(roots).items():
                t = roots[kopf].copy()
                t.insert(0, "modell", modell)
                t.insert(0, "variante", variante)
                t.insert(0, "sicht", sicht)
                t["vorhersage"] = vorhersage
                t = pd.concat([t, ausgaenge_b(t)], axis=1)
                # eingefrorene Entscheidungszeit des Live-Trackers
                t["entscheidung_ns"] = t["kandidat_ns"].astype("int64") + ENTSCHEIDUNG_NACH_NS
                t["latenz_s"] = round(ENTSCHEIDUNG_NACH_NS / 1e9, 4)
                a1_teile.append(t)
    a1 = pd.concat(a1_teile, ignore_index=True)

    a3_teile = []
    for variante in varianten:
        tabelle = pd.read_csv(artefakte[("A3", variante)])
        nachschlagen = dict(zip(tabelle["nutzlast_vom"].astype(int), tabelle["meldungsart"]))
        t = k3.copy()
        t.insert(0, "variante", variante)
        t["meldungsart"] = [nachschlagen.get(int(v), UNKNOWN) for v in t["nutzlast_vom"]]
        a3_teile.append(pd.concat([t, a3_folge(t)], axis=1))
    a3 = pd.concat(a3_teile, ignore_index=True)

    a1a3_teile = []
    for variante in varianten:
        r = a1[(a1["sicht"] == "A1") & (a1["variante"] == variante)
               & (a1["modell"] == HAUPTMODELL)].copy()
        r = r.rename(columns={"vorhersage": "a1_klasse", "B0": "A1_B0",
                              "B1_trigger": "A1_B1_trigger"}).drop(
            columns=["entscheidung_ns", "latenz_s"])
        a1a3_teile.append(pd.concat([r, fusion_a1a3(r, a3[a3["variante"] == variante])], axis=1))
    a1a3 = pd.concat(a1a3_teile, ignore_index=True).drop(columns=["sicht", "modell"])

    a2_teile = []
    for variante in varianten:
        regel = joblib.load(artefakte[("A2", variante)])
        t = k2.copy()
        t.insert(0, "variante", variante)
        vorhersage = regel.sage(pd.DataFrame({"a2_kandidat_in_toleranz": 1,
                                              "a2_nutzlast_vom": t["nutzlast_vom"]}))
        t["regel_a2"] = vorhersage
        t["alert"] = np.where(vorhersage == "idle", "", vorhersage)
        a2_teile.append(t)
    a2 = pd.concat(a2_teile, ignore_index=True)

    # --- 5. Referenz zuletzt ---
    anker = ankertabelle(ereignisse, arbeit)
    label = pruefe_label_zigbee(anker)
    if not len(label) or not label["identisch"].all():
        raise SystemExit("ABBRUCH: Die Zuordnung Label -> Zigbee-Ereignis ohne API weicht von "
                         "der Ankertabelle ab; die Zielereignisse sind nicht unabhaengig von "
                         "der API bestimmt.")
    gt1 = a1_referenz(k1, anker)
    k1 = pd.concat([k1, gt1], axis=1)
    je_root = k1.set_index("kandidat_id")[["gt_typ", "gt_primaer_id", "gt_klasse", "herkunft"]]
    a1 = a1.join(je_root, on="kandidat_id")
    a1a3 = a1a3.join(je_root, on="kandidat_id")
    a3 = pd.concat([strom_referenz(a3[a3["variante"] == v], anker) for v in varianten],
                   ignore_index=True)
    a2 = pd.concat([strom_referenz(a2[a2["variante"] == v].rename(
        columns={"block_id": "kandidat_id"}), anker) for v in varianten], ignore_index=True)
    for t in (a3, a2):
        t["latenz_s"] = [round((int(e) - int(a)) / 1e9, 4) if a != "" else np.nan
                         for e, a in zip(t["entscheidbar_ns"], t["gt_anker_ns"])]
    shutil.rmtree(arbeit, ignore_errors=True)

    # --- 6. Kennzahlen ---
    ziele_alle = anker[anker["ist_ziel"]]
    zusammen, klassen, fehl = [], [], []

    def nimm(kopfzeile: dict, einheiten: pd.DataFrame) -> None:
        z, kl, f = kennzahlen(einheiten, ziele_alle, baseline_h)
        zusammen.append(kopfzeile | z)
        klassen.extend(kopfzeile | x for x in kl)
        fehl.extend(kopfzeile | x for x in f)

    for (sicht, variante, modell), g in a1.groupby(["sicht", "variante", "modell"], sort=False):
        for regel in REGELN:
            nimm({"sicht": sicht, "variante": variante, "modell": modell, "ausgang": regel},
                 g.assign(alert=g[regel]))
    # Jede Sicht und Variante bekommt ihre Zeile, auch mit leerem Strom
    for variante in varianten:
        nimm({"sicht": "A3", "variante": variante, "modell": "regel", "ausgang": "A3"},
             a3[a3["variante"] == variante])
    for variante in varianten:
        g = a1a3[a1a3["variante"] == variante]
        for fusion in FUSIONSVARIANTEN:
            nimm({"sicht": "A1+A3", "variante": variante, "modell": HAUPTMODELL,
                  "ausgang": fusion},
                 g.assign(alert=g[fusion], latenz_s=(
                     g[f"{fusion}_entscheidung_ns"].astype("int64")
                     - g["kandidat_ns"].astype("int64")) / 1e9))
    for variante in varianten:
        nimm({"sicht": "A2", "variante": variante, "modell": "regel", "ausgang": "G1+RegelA2"},
             a2[a2["variante"] == variante])
    zusammen, klassen = pd.DataFrame(zusammen), pd.DataFrame(klassen)
    fehl = pd.DataFrame(fehl, columns=["sicht", "variante", "modell", "ausgang", "herkunft",
                                       "alert", "anzahl"])
    tabellen = {"laeufe": laeufe, "anker": anker[ANKER_SPALTEN + ["klasse"]], "a1_roots": a1,
                "a3_kandidaten": a3, "a1a3_roots": a1a3, "a2_kandidaten": a2,
                "kennzahlen": zusammen, "klassen": klassen, "fehlalarme": fehl}
    for name, t in tabellen.items():
        t.to_csv(aus_dir / f"{name}.csv", index=False, lineterminator="\n")
    return tabellen | {"a1_strom": k1, "roots": roots, "anker_voll": anker, "label": label}


# =============================================================================
# TROCKENLAUF: GLEICHHEIT MIT DEN EINGEFRORENEN TABELLEN
# =============================================================================

def vergleiche(ist: pd.DataFrame, soll: pd.DataFrame, schluessel: list[str],
               spalten: list[str]) -> tuple[bool, str]:
    """Dieselben Zeilen (nach Schluessel) und dieselben Werte in spalten."""
    a = ist.sort_values(schluessel).reset_index(drop=True)
    b = soll.sort_values(schluessel).reset_index(drop=True)
    if len(a) != len(b) or not (a[schluessel].astype(str) == b[schluessel].astype(str)).all().all():
        return False, f"{len(a)} gegen {len(b)} Zeilen oder andere Schluessel"
    for s in spalten:
        x, y = a[s], b[s]
        if pd.api.types.is_numeric_dtype(x) and pd.api.types.is_numeric_dtype(y):
            gleich = np.isclose(x.astype(float), y.astype(float), rtol=0, atol=1e-6,
                                equal_nan=True)
        else:
            gleich = (x.fillna("").astype(str) == y.fillna("").astype(str)).to_numpy()
        if not gleich.all():
            return False, f"Spalte {s}: {int((~gleich).sum())} von {len(a)} Zeilen weichen ab"
    return True, f"{len(a)} Zeilen, {len(spalten)} Spalten"


def pruefe_trockenlauf(t: dict, manifest: dict) -> pd.DataFrame:
    """Die Pflichtpruefungen 1 bis 4 und 6 (docs/problem_b_gen_plan.md,
    Abschnitt 6). Pruefung 5 (zweiter Lauf bytegleich) macht main."""
    kennung = manifest["bezug"]["kennung"]
    zuordnung = pd.DataFrame(kern.lies_tabelle(fb.ZUORDNUNG_CSV))
    z = zuordnung[(zuordnung["schema"] == manifest["holdout"]["konfiguration"])
                  & (zuordnung["kennung"] == kennung)]
    if len(z) != 1:
        raise ValueError("Keine Falte der Holdout-Konfiguration mit dem Bezug aller Baselines")
    schema, falte = z["schema"].iloc[0], int(z["falte"].iloc[0])
    laeufe = set(zip(t["laeufe"]["condition"], t["laeufe"]["run"]))

    def nur(tabelle: pd.DataFrame) -> pd.DataFrame:
        return tabelle.loc[np.array([x in laeufe for x in zip(tabelle["condition"],
                                                              tabelle["run"])], dtype=bool)]

    zeilen = []

    def merke(nummer: str, name: str, ergebnis: tuple[bool, str]) -> None:
        zeilen.append({"pruefung": nummer, "name": name, "bestanden": bool(ergebnis[0]),
                       "einzelheit": ergebnis[1]})

    spalten = merkmalsspalten()
    # --- 1. Stroeme ---
    soll = nur(pd.read_csv(PROBLEM_B / "kandidaten_roh.csv"))
    merke("1a", "A1-Strom = kandidaten_roh.csv", vergleiche(
        t["a1_strom"], soll, ["kandidat_id"],
        ["kandidat_ns", "knoten_im_run", "start_ns", "end_ns", "r1_rolle"] + spalten))
    soll = pd.read_csv(PROBLEM_B / "a3" / "kandidaten_roh.csv")
    soll = nur(soll[(soll["schema"] == schema) & (soll["falte"] == falte)])
    ist = t["a3_kandidaten"][t["a3_kandidaten"]["variante"] == "primary"]
    merke("1b", f"A3-Strom = a3/kandidaten_roh.csv (Schema {schema}, Falte {falte})", vergleiche(
        ist, soll, ["condition", "run", "kandidat_ns"],
        ["nutzlast_vom", "entscheidbar_ns", "folge", "sonderintervall"]))
    soll = pd.read_csv(PROBLEM_B / "a2" / "bloecke_roh.csv", low_memory=False)
    soll = nur(soll[(soll["sicht"] == schema) & (soll["falte"] == falte) & soll["g1"]])
    ist = t["a2_kandidaten"][t["a2_kandidaten"]["variante"] == "primary"]
    merke("1c", f"G1-Kandidaten = a2/bloecke_roh.csv (Sicht {schema}, Falte {falte})", vergleiche(
        ist, soll, ["condition", "run", "kandidat_ns"],
        ["nutzlast_vom", "nutzlast_zum", "entscheidbar_ns", "klasse_robust", "sonderintervall"]))
    soll = pd.read_csv(PROBLEM_B / "fusion_a1a2" / "roots.csv")
    soll = nur(soll[(soll["schema"] == schema) & (soll["falte"] == falte)
                    & (soll["modell"] == HAUPTMODELL)])
    ist = t["roots"][t["roots"]["kandidat_id"].isin(soll["kandidat_id"])]
    merke("1d", f"{A2_MERKMAL} am Root = fusion_a1a2/roots.csv (Falte {falte})", vergleiche(
        ist, soll, ["kandidat_id"], [A2_MERKMAL]))

    # --- 2. Referenz ---
    soll = nur(pd.DataFrame(kern.lies_tabelle(
        OUTPUT_ROOT / "analysis_new" / "events" / "events_anker.csv")))
    merke("2a", "Ankertabelle = events_anker.csv", vergleiche(
        t["anker_voll"].astype(str), soll.astype(str), ["event_id"],
        ["condition", "run", "event_class", "event_role", "ereignisart", "anchor_status",
         "anker_ns", "primaer_event_id"]))
    soll = nur(pd.read_csv(PROBLEM_B / "kandidaten_gt.csv", keep_default_na=False))
    merke("2b", "A1-Referenz = kandidaten_gt.csv", vergleiche(
        t["a1_strom"], soll, ["kandidat_id"], ["gt_typ", "gt_primaer_id", "gt_klasse"]))
    soll = pd.read_csv(PROBLEM_B / "a3" / "kandidaten_gt.csv", keep_default_na=False)
    soll = nur(soll[(soll["schema"] == schema) & (soll["falte"] == falte)])
    ist = t["a3_kandidaten"][t["a3_kandidaten"]["variante"] == "primary"]
    merke("2c", "A3-Referenz = a3/kandidaten_gt.csv", vergleiche(
        ist.astype(str), soll.astype(str), ["condition", "run", "kandidat_ns"],
        ["gt_typ", "gt_event_id", "gt_primaer_id"]))
    soll = pd.read_csv(PROBLEM_B / "a2" / "kandidaten_gt.csv", keep_default_na=False,
                       low_memory=False)
    # Die eingefrorene Tabelle enthaelt je Falte nur die Testruns, jede Falte mit
    # ihrem Bezug. Verglichen werden die Kandidaten, die es auch hier gibt.
    soll = nur(soll[(soll["sicht"] == schema) & (soll["generator"] == "G1")]).astype(str)
    ist = t["a2_kandidaten"][t["a2_kandidaten"]["variante"] == "primary"].astype(str)
    gemeinsam = set(zip(ist["condition"], ist["run"], ist["kandidat_ns"])) & set(
        zip(soll["condition"], soll["run"], soll["kandidat_ns"]))

    def davon(x: pd.DataFrame) -> pd.DataFrame:
        return x.loc[np.array([k in gemeinsam for k in zip(x["condition"], x["run"],
                                                           x["kandidat_ns"])], dtype=bool)]

    ok, einzelheit = vergleiche(davon(ist), davon(soll), ["condition", "run", "kandidat_ns"],
                                ["gt_typ", "gt_event_id", "gt_primaer_id"])
    merke("2d", "A2-Referenz = a2/kandidaten_gt.csv (gemeinsame G1-Kandidaten der Testruns "
                "aller Falten)", (ok and len(gemeinsam) > 0,
                                  f"{einzelheit}; eingefroren {len(soll)}, hier {len(ist)}"))
    soll = nur(pd.read_csv(PROBLEM_B / "a3" / "label_zigbee_pruefung.csv"))
    merke("2e", "Label -> Zigbee ohne API = a3/label_zigbee_pruefung.csv", vergleiche(
        t["label"], soll, ["condition", "run"],
        ["labels", "labels_mit_zigbee_ereignis", "gleicher_frame_wie_ankertabelle", "identisch"]))

    # --- 3. Regeln mit den eingefrorenen Out-of-fold-Vorhersagen ---
    v = pd.read_csv(PROBLEM_B / "klassifikation" / "vorhersagen.csv", keep_default_na=False,
                    low_memory=False)
    v = nur(v[v["schema"].isin(manifest["varianten"].values())])
    v = v.merge(t["a1_strom"][["kandidat_id", "zweiter_52_vorhanden"]], on="kandidat_id",
                validate="many_to_one")
    teile = []
    for _, g in v.groupby(["schema", "modell"], sort=False):
        teile.append(pd.concat([g, ausgaenge_b(g)], axis=1))
    ist = pd.concat(teile, ignore_index=True)
    m = pd.read_csv(PROBLEM_B / "dedup" / "meldungen.csv", keep_default_na=False)
    m = nur(m[m["schema"].isin(manifest["varianten"].values())])
    for regel in REGELN:
        soll = m[m["variante"] == regel].assign(
            alert=lambda x: np.where(x["gemeldet"].astype(str) == "True", x["vorhersage"], ""))
        merke("3a", f"{regel} mit den OOF-Vorhersagen = dedup/meldungen.csv", vergleiche(
            ist.assign(alert=ist[regel]), soll, ["schema", "modell", "kandidat_id"], ["alert"]))
    alerts = pd.read_csv(PROBLEM_B / "a3" / "alerts.csv", keep_default_na=False)
    alerts = nur(alerts[alerts["auswertung"] == schema])
    ist = pd.concat([alerts.drop(columns=["a3_rolle", "alert"]),
                     a3_folge(alerts[["condition", "run", "kandidat_ns", "meldungsart"]])], axis=1)
    merke("3b", "A3-Follow-up-Regel mit den eingefrorenen Meldungsarten = a3/alerts.csv",
          vergleiche(ist, alerts, ["kandidat_id"], ["a3_rolle", "alert"]))
    f = pd.read_csv(PROBLEM_B / "fusion_a1a3" / "roots.csv", keep_default_na=False)
    f = nur(f[f["auswertung"] == schema])
    ist = pd.concat([f[["kandidat_id"]], fusion_a1a3(
        f.rename(columns={"root_ns": "kandidat_ns"})[["condition", "run", "kandidat_ns",
                                                      "A1_B1_trigger"]], alerts)], axis=1)
    merke("3c", "strict und fallback mit den eingefrorenen Eingaben = fusion_a1a3/roots.csv",
          vergleiche(ist, f, ["kandidat_id"], ["a3_kandidat_id", "a3_fall", "strict", "fallback"]))
    merke("3d", "Entscheidungszeiten von strict und fallback = fusion_a1a3/roots.csv",
          vergleiche(ist, f, ["kandidat_id"], ["a3_entscheidbar_ns", "strict_entscheidung_ns",
                                               "fallback_entscheidung_ns", "fallback_quelle"]))

    # --- 4. A1 final (pooled, LR) = Live-Modell ---
    live = LiveModell()
    if live.sha256_joblib != manifest["live_modell_a1"]["sha256"]:
        merke("4", "A1 final = Live-Modell", (False, "Parameterdatei gehoert zu einem anderen "
                                              "Modell als im Manifest"))
    else:
        r = t["roots"]
        vor_live = pd.Series([live.sage(x) for x in r[spalten].to_numpy(dtype=float)],
                             index=r["kandidat_id"])
        a1 = t["a1_roots"]
        final = a1[(a1["sicht"] == "A1") & (a1["variante"] == "primary")
                   & (a1["modell"] == HAUPTMODELL)].set_index("kandidat_id")["vorhersage"]
        gleich = (final.reindex(vor_live.index) == vor_live)
        merke("4", "A1 final (pooled, LR) = Live-Modell auf allen Roots",
              (bool(gleich.all()), f"{int(gleich.sum())} von {len(gleich)} Roots"))

    # --- 6. Sperren ---
    manifest_sha = sha256(MANIFEST_JSON)
    gut = {"bestanden": True, "manifest_sha256": manifest_sha, "wiederholung_bytegleich": True}
    faelle = [
        ("ohne Protokoll", hindernisse_oeffnung(manifest_sha, None, True, [HOLDOUT_TAG])),
        ("Trockenlauf nicht bestanden", hindernisse_oeffnung(
            manifest_sha, gut | {"bestanden": False}, True, [HOLDOUT_TAG])),
        ("anderes Manifest", hindernisse_oeffnung("0" * 64, gut, True, [HOLDOUT_TAG])),
        ("nicht wiederholt", hindernisse_oeffnung(
            manifest_sha, gut | {"wiederholung_bytegleich": False}, True, [HOLDOUT_TAG])),
        ("unsauberer Arbeitsstand", hindernisse_oeffnung(manifest_sha, gut, False, [HOLDOUT_TAG])),
        ("ohne Markierung", hindernisse_oeffnung(manifest_sha, gut, True, [])),
    ]
    frei = hindernisse_oeffnung(manifest_sha, gut, True, [HOLDOUT_TAG])
    with tempfile.TemporaryDirectory() as tmp:
        kopie = Path(tmp) / "artefakte"
        shutil.copytree(ARTEFAKT_DIR, kopie)
        opfer = kopie / manifest["artefakte"][-1]["datei"]
        opfer.write_bytes(opfer.read_bytes() + b"\n")
        try:
            pruefe_manifest(MANIFEST_JSON, kopie)
            veraendert_erkannt = False
        except ValueError:
            veraendert_erkannt = True
    merke("6", "Sperren greifen", (
        all(len(h) == 1 for _, h in faelle) and not frei and veraendert_erkannt,
        "; ".join(f"{name}: {'gesperrt' if h else 'OFFEN'}" for name, h in faelle)
        + f"; alles erfuellt: {'frei' if not frei else 'gesperrt'}"
        + f"; veraendertes Artefakt: {'erkannt' if veraendert_erkannt else 'NICHT erkannt'}"))
    return pd.DataFrame(zeilen)


# =============================================================================
# AUFRUF
# =============================================================================

def drucke_kennzahlen(zusammen: pd.DataFrame) -> None:
    spalten = ["sicht", "variante", "modell", "ausgang", "zielereignisse", "klassensatz",
               "candidate_recall", "alerts", "alerts_richtig", "fehlalarme", "macro_f1_observed"]
    print(zusammen[spalten].to_string(index=False).replace("\n", "\n   ").join(["   ", ""]))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    gruppe = parser.add_mutually_exclusive_group()
    gruppe.add_argument("--trockenlauf", action="store_true", help="nur Entwicklungsruns (Standard)")
    gruppe.add_argument("--oeffnen", action="store_true", help="den Holdout auswerten")
    parser.add_argument("--technischer-rerun", metavar="NAME", default="",
                        help="nach einem technischen Fehler (E7): Ausgabe in ein eigenes "
                             "Verzeichnis, die urspruengliche Ausgabe bleibt")
    argumente = parser.parse_args()
    manifest, manifest_sha = pruefe_manifest()
    holdout = manifest["holdout"]["bedingung"]
    konfiguration = manifest["holdout"]["konfiguration"]

    if not argumente.oeffnen:
        if argumente.technischer_rerun:
            raise SystemExit("--technischer-rerun gibt es nur mit --oeffnen")
        bedingungen = sorted(c for c in ae.ENTWICKLUNGSSATZ if c.split("-")[-1] == konfiguration)
        if holdout in bedingungen or set(bedingungen) & set(ae.AUSGESCHLOSSEN):
            raise ValueError("Ausgeschlossene Aufnahme im Trockenlauf")
        print(f"TROCKENLAUF (keine Evaluation): {', '.join(bedingungen)} und die Baselines der "
              f"Konfiguration {konfiguration}\n   Manifest {manifest_sha[:16]}", flush=True)
        if fehlende_eingaben(bedingungen):
            raise SystemExit("ABBRUCH: " + "; ".join(fehlende_eingaben(bedingungen)))
        t = werte_aus(bedingungen, True, manifest, TROCKEN_DIR)
        if set(t["laeufe"]["condition"]) & set(ae.AUSGESCHLOSSEN):
            raise ValueError("Ausgeschlossene Aufnahme geladen")
        pruefungen = pruefe_trockenlauf(t, manifest)
        pruefungen.to_csv(TROCKEN_DIR / "pruefungen.csv", index=False, lineterminator="\n")
        summen = ausgaben_summen(TROCKEN_DIR)
        vorher = (json.loads(PROTOKOLL_JSON.read_text(encoding="utf-8"))
                  if PROTOKOLL_JSON.exists() else None)
        bestanden = bool(pruefungen["bestanden"].all())
        wiederholt = bool(vorher is not None and vorher.get("bestanden")
                          and vorher.get("manifest_sha256") == manifest_sha
                          and vorher.get("ausgaben_sha256") == summen)
        PROTOKOLL_JSON.write_text(json.dumps({
            "bestanden": bestanden, "manifest_sha256": manifest_sha,
            "wiederholung_bytegleich": wiederholt and bestanden,
            "laeufe": sorted(t["laeufe"]["condition"] + "/" + t["laeufe"]["run"]),
            "ausgeschlossene_aufnahmen_geladen": [],
            "ausgaben_sha256": summen,
            "zeit": datetime.datetime.now().isoformat(timespec="seconds"),
        }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"\n{len(t['laeufe'])} Runs. Pruefungen:")
        for z in pruefungen.itertuples():
            print(f"   {'OK  ' if z.bestanden else 'FEHL'} {z.pruefung:<3}{z.name}: {z.einzelheit}")
        print(f"   {'OK  ' if wiederholt else '--  '} 5  zweiter Lauf bytegleich: "
              f"{'ja' if wiederholt else 'noch kein identischer frueherer Lauf zu diesem Manifest'}")
        print("\nKennzahlen des Trockenlaufs (die Artefakte haben diese Runs gesehen):")
        drucke_kennzahlen(t["kennzahlen"])
        print(f"\n   {TROCKEN_DIR}")
        if not bestanden:
            raise SystemExit(1)
        return

    # ---------------------------------------------------------------- Holdout
    protokoll = (json.loads(PROTOKOLL_JSON.read_text(encoding="utf-8"))
                 if PROTOKOLL_JSON.exists() else None)
    sauber = git("status", "--porcelain") == ""
    commit = git("rev-parse", "HEAD")
    tags = git("tag", "--points-at", "HEAD").split()
    geoeffnet = json.loads(OEFFNUNG_JSON.read_text(encoding="utf-8")) if OEFFNUNG_JSON.exists() \
        else None
    if argumente.technischer_rerun:
        # E7: Korrektur nur auf Umsetzungsebene, neuer Commit, Artefakte unveraendert
        if geoeffnet is None:
            raise SystemExit("ABBRUCH: Ein technischer Rerun setzt eine Oeffnung voraus.")
        if geoeffnet["manifest_sha256"] != manifest_sha or not sauber:
            raise SystemExit("ABBRUCH: Technischer Rerun nur mit demselben Manifest und "
                             "sauberem Arbeitsstand.")
        aus_dir = HOLDOUT_DIR / f"gen_technischer_rerun_{argumente.technischer_rerun}"
        if aus_dir.exists():
            raise SystemExit(f"ABBRUCH: {aus_dir.name} existiert bereits.")
        art_des_laufs = "technischer Rerun"
    else:
        if geoeffnet is None:
            hindernisse = hindernisse_oeffnung(manifest_sha, protokoll, sauber, tags)
        else:
            # Reproduktion: die Markierung liegt dann nicht mehr auf dem aktuellen
            # Commit (die Ergebnisse sind inzwischen committet); massgeblich sind
            # dasselbe Manifest und der Vergleich der Pruefsummen am Ende
            hindernisse = [] if sauber else ["der Arbeitsstand ist nicht sauber"]
            if geoeffnet["manifest_sha256"] != manifest_sha:
                hindernisse.append("der Holdout wurde mit einem anderen Manifest geoeffnet")
            if geoeffnet.get("status") != "abgeschlossen":
                hindernisse.append("die Oeffnung wurde begonnen und nicht abgeschlossen; nur "
                                   "ein technischer Rerun ist moeglich (E7)")
        if hindernisse:
            raise SystemExit("ABBRUCH, der Holdout bleibt zu:\n   - " + "\n   - ".join(hindernisse))
        aus_dir = GEN_DIR if geoeffnet is None else HOLDOUT_DIR / "gen_reproduktion"
        art_des_laufs = "erste Oeffnung" if geoeffnet is None else "Reproduktion"
    fehlend = fehlende_eingaben([holdout])
    if fehlend:
        raise SystemExit("ABBRUCH vor dem Laden, es wurde nichts geschrieben:\n   - "
                         + "\n   - ".join(fehlend))
    kopf = {"art": art_des_laufs, "bedingung": holdout, "commit": commit, "tags": tags,
            "manifest_sha256": manifest_sha,
            "zeit": datetime.datetime.now().isoformat(timespec="seconds")}
    aus_dir.mkdir(parents=True, exist_ok=True)
    vermerk = OEFFNUNG_JSON if geoeffnet is None else aus_dir / "lauf.json"
    vermerk.write_text(json.dumps(kopf | {"status": "begonnen"}, indent=2) + "\n",
                       encoding="utf-8")
    print(f"HOLDOUT {holdout}: {art_des_laufs}\n   Commit {commit[:12]}, Manifest "
          f"{manifest_sha[:16]}", flush=True)
    t = werte_aus([holdout], False, manifest, aus_dir)
    summen = ausgaben_summen(aus_dir)
    vermerk.write_text(json.dumps(kopf | {
        "status": "abgeschlossen",
        "laeufe": sorted(t["laeufe"]["condition"] + "/" + t["laeufe"]["run"]),
        "ausgaben_sha256": summen}, indent=2) + "\n", encoding="utf-8")
    if art_des_laufs == "Reproduktion":
        gleich = summen == geoeffnet["ausgaben_sha256"]
        print(f"   Reproduktion bytegleich mit der ersten Oeffnung: {'ja' if gleich else 'NEIN'}")
        if not gleich:
            raise SystemExit(1)
    print(f"\n{len(t['laeufe'])} Runs. Kennzahlen:")
    drucke_kennzahlen(t["kennzahlen"])
    print(f"\n   {aus_dir}")


if __name__ == "__main__":
    main()
