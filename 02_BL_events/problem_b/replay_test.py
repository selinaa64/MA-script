#!/usr/bin/env python3
"""Problem B, Live: Replay-Test des Streaming-Kerns (Pflicht vor dem Live-Test).

Speist den Live-Tracker Frame fuer Frame, in zeitlicher Folge, mit den
aufbereiteten Zigbee-Frames aller Entwicklungsruns und vergleicht das
Ergebnis mit der Offline-Pipeline. Jede Abweichung ist ein Fehler: es wird
nichts toleriert und nichts angeglichen.

TEIL 1, GLEICHHEIT MIT DER OFFLINE-PIPELINE
    Damit die Vorhersagen vergleichbar sind, laeuft der Tracker je Run mit
    dem Modell der aeusseren Falte, in der dieser Run im Test liegt (Schema
    pooled, logistische Regression) - demselben Modell, das die
    Offline-Vorhersage erzeugt hat. Verglichen wird, exakt:
        Kandidaten            Zeitpunkte und Zahl     (kandidaten_roh.csv)
        Knoten im Run         k1, k2 ...
        R1-Rolle              root | immediate_followup
        13 Merkmale der Roots Wert fuer Wert, NaN gegen NaN
        Vorhersage            (klassifikation/vorhersagen.csv, pooled, lr)
        B0-Meldung            (dedup/meldungen.csv, pooled, lr, B0)
        B1_trigger            unterdrueckt und Meldung
    Der Tracker bekommt von jedem Frame nur die Felder aus FRAME_FELDER; die
    Spalte is_retransmission der Aufbereitung bekommt er NICHT, er bestimmt
    die Funkwiederholungen selbst.

TEIL 2, PARSER DER LIVE-ANBINDUNG
    Dieselben Frames eines Runs werden als Zeilen im tshark-Format
    geschrieben und durch den Parser von live_pi.py geschickt; der Tracker
    muss dasselbe Ergebnis liefern wie in Teil 1.

TEIL 3, FINALES MODELL (keine Evaluation)
    Der Tracker laeuft mit dem Artefakt aus train_final.py ueber alle Runs.
    Das Modell kennt diese Runs; berichtet wird nur, dass es laeuft, wie oft
    es mit den out-of-fold-Vorhersagen uebereinstimmt und die Latenz.
    Verglichen wird hier nur eines: das Pickle (scikit-learn) gegen die
    Parameterdatei (live_modell.py, numpy), die auf dem Raspberry Pi laeuft.
    Beide muessen fuer jeden Root-Kandidaten dieselbe Klasse sagen.

TEIL 4, ERWARTUNG FUER DEN SELBSTTEST AUF DEM PI
    Fuer die Runs in live_pi.SELBSTTEST_RUNS werden die Entscheidungen des
    Wegs Parser -> Tracker -> Parameterdatei geschrieben. live_pi.py
    --selbsttest rechnet sie auf dem Pi nach.

AUSGABE: problem_b/live/replay_vergleich.json (Ergebnis je Pruefpunkt),
problem_b/live/replay_log_final.csv (Log im Format des Live-Betriebs) und
problem_b/live_modell/selbsttest_erwartung.csv.
Ende mit Fehlercode, wenn Teil 1, 2 oder der Modellvergleich in Teil 3 abweicht.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import FEATURES_DIR, PREPARED_ZIGBEE_DIR

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "NEW_analysis_captures"))
from analyse_kern import lies_tabelle

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "features"))
from build_windows import AUSGESCHLOSSEN, lade_runs

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "models"))
from build_folds import FOLDS_CSV

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_candidates import AUS_DIR, KANDIDATEN_CSV, merkmalsspalten
from classify_candidates import KLASS_DIR, Modelle
from dedup_eval import DEDUP_DIR
from live_modell import PARAMETER_JSON, LiveModell
from live_pi import (LOG_SPALTEN, SELBSTTEST_RUNS, SELBSTTEST_SPALTEN, parse_zeile,
                     selbsttest_entscheidungen, tshark_zeile)
from live_tracker import FRAME_FELDER, LiveTracker
from train_final import MANIFEST_JSON, MODELL_JOBLIB, sha256

LIVE_DIR = AUS_DIR / "live"
VERGLEICH_JSON = LIVE_DIR / "replay_vergleich.json"
LOG_FINAL_CSV = LIVE_DIR / "replay_log_final.csv"
ERWARTUNG_CSV = PARAMETER_JSON.with_name("selbsttest_erwartung.csv")
SCHEMA = "pooled"


def frames_eines_runs(cond: str, run: str) -> list[dict]:
    """Die aufbereiteten Frames, nur mit den Feldern, die der Tracker bekommt."""
    z = pd.read_csv(PREPARED_ZIGBEE_DIR / cond / run / f"{cond}_{run}_ZIGBEE.csv", dtype=str,
                    keep_default_na=False, usecols=FRAME_FELDER)
    return z.to_dict("records")


def laufe(frames: list[dict], klassifiziere, spalten: list[str]) -> LiveTracker:
    tracker = LiveTracker(klassifiziere, spalten)
    for f in frames:
        tracker.frame(f)
    tracker.abschluss()
    return tracker


def gleich(a: pd.Series, b: pd.Series) -> int:
    """Zahl der Stellen, an denen a und b abweichen (NaN gleich NaN)."""
    a, b = a.reset_index(drop=True), b.reset_index(drop=True)
    return int((~((a == b) | (a.isna() & b.isna()))).sum())


def main() -> None:
    spalten = merkmalsspalten()
    runs = lade_runs()
    runs = runs[runs["rolle"] == "entwicklung"]
    if set(runs["condition"]) & set(AUSGESCHLOSSEN):
        raise ValueError("Ausgeschlossene Aufnahme in der Runliste")
    folds = pd.DataFrame(lies_tabelle(FOLDS_CSV))
    folds = folds[folds["schema"] == SCHEMA].assign(falte=lambda x: x["falte"].astype(int))
    fenster = pd.read_csv(FEATURES_DIR / f"a1_{SCHEMA}" / "features.csv")

    kand = pd.read_csv(KANDIDATEN_CSV)
    vor = pd.read_csv(KLASS_DIR / "vorhersagen.csv")
    vor = vor[(vor["schema"] == SCHEMA) & (vor["modell"] == "lr")].set_index("kandidat_id")
    mel = pd.read_csv(DEDUP_DIR / "meldungen.csv")
    mel = mel[(mel["schema"] == SCHEMA) & (mel["modell"] == "lr")]
    b0 = mel[mel["variante"] == "B0"].set_index("kandidat_id")
    b1 = mel[mel["variante"] == "B1_trigger"].set_index("kandidat_id")

    # --- Teil 1: je Falte das Modell der Falte, Runs im Test ---
    abweichung = {p: 0 for p in ("kandidaten_zahl", "kandidaten_zeit", "knoten_im_run",
                                 "r1_rolle", "merkmale", "vorhersage", "b0_meldung",
                                 "b1_unterdrueckt", "b1_meldung")}
    je_merkmal = dict.fromkeys(spalten, 0)
    zahlen = {"runs": 0, "frames": 0, "kandidaten": 0, "roots": 0}
    details, fold_modelle = [], {}
    for falte in sorted(folds["falte"].unique()):
        f = folds[folds["falte"] == falte]
        train = set(zip(f.loc[f["rolle"] == "train", "condition"],
                        f.loc[f["rolle"] == "train", "run"]))
        test = sorted(set(zip(f.loc[f["rolle"] == "test", "condition"],
                              f.loc[f["rolle"] == "test", "run"])))
        tr = fenster[[x in train for x in zip(fenster["condition"], fenster["run"])]]
        modell = Modelle(tr, spalten, mit_rf=False)

        def klassifiziere(werte: list[float], modell=modell) -> str:
            x = modell.skala.transform(modell.imputer.transform(
                np.array([werte], dtype=float)))
            return str(modell.lr.predict(x)[0])
        for cond, run in test:
            fold_modelle[(cond, run)] = klassifiziere
            frames = frames_eines_runs(cond, run)
            tracker = laufe(frames, klassifiziere, spalten)
            soll = kand[(kand["condition"] == cond) & (kand["run"] == run)].reset_index(drop=True)
            ist = pd.DataFrame(tracker.kandidaten, columns=["kandidat_ns", "knoten_im_run",
                                                            "r1_rolle", "_adresse"])
            zahlen["runs"] += 1
            zahlen["frames"] += len(frames)
            zahlen["kandidaten"] += len(soll)
            if len(ist) != len(soll):
                abweichung["kandidaten_zahl"] += 1
                details.append(f"{cond}/{run}: {len(ist)} statt {len(soll)} Kandidaten")
                continue
            abweichung["kandidaten_zeit"] += gleich(ist["kandidat_ns"], soll["kandidat_ns"])
            abweichung["knoten_im_run"] += gleich(ist["knoten_im_run"], soll["knoten_im_run"])
            abweichung["r1_rolle"] += gleich(ist["r1_rolle"], soll["r1_rolle"])

            soll_r = soll[soll["r1_rolle"] == "root"].reset_index(drop=True)
            e = pd.DataFrame(tracker.entscheidungen)
            zahlen["roots"] += len(soll_r)
            if len(e) != len(soll_r):
                abweichung["kandidaten_zahl"] += 1
                details.append(f"{cond}/{run}: {len(e)} statt {len(soll_r)} Entscheidungen")
                continue
            if len(soll_r) == 0:
                continue
            for s in spalten:
                n = gleich(e[s].astype(float), soll_r[s].astype(float))
                je_merkmal[s] += n
                abweichung["merkmale"] += n
            ids = soll_r["kandidat_id"]
            abweichung["vorhersage"] += gleich(e["raw_prediction"],
                                               vor.loc[ids, "vorhersage"])
            abweichung["b0_meldung"] += gleich(e["B0_output"] != "", b0.loc[ids, "gemeldet"])
            abweichung["b1_unterdrueckt"] += gleich(e["B1_unterdrueckt"],
                                                    b1.loc[ids, "unterdrueckt"])
            abweichung["b1_meldung"] += gleich(e["B1_output"] != "", b1.loc[ids, "gemeldet"])
            if not e["kontext_vollstaendig"].all():
                details.append(f"{cond}/{run}: {int((~e['kontext_vollstaendig']).sum())} "
                               f"Entscheidung(en) erst beim Abschluss des Stroms")

    # --- Teil 2: Parser der Live-Anbindung, ein Run mit beiden Knoten ---
    parser_run = ("E-M-B", "run03")
    frames = frames_eines_runs(*parser_run)
    geparst = [parse_zeile(tshark_zeile(fr)) for fr in frames]
    a = laufe(frames, fold_modelle[parser_run], spalten)
    b = laufe(geparst, fold_modelle[parser_run], spalten)
    # Spalte fuer Spalte, NaN gleich NaN (ein Vergleich der dicts wuerde NaN
    # gegen NaN als ungleich werten)
    ea, eb = pd.DataFrame(a.entscheidungen), pd.DataFrame(b.entscheidungen)
    parser_abweichung = (int(len(ea) != len(eb)) or sum(gleich(ea[s], eb[s])
                                                        for s in ea.columns)) + int(
        [(k["kandidat_ns"], k["knoten_im_run"], k["r1_rolle"]) for k in a.kandidaten]
        != [(k["kandidat_ns"], k["knoten_im_run"], k["r1_rolle"]) for k in b.kandidaten])

    # --- Teil 3: finales Modell ueber alle Runs (keine Evaluation) ---
    manifest = json.loads(MANIFEST_JSON.read_text(encoding="utf-8"))
    if manifest["sha256"] != sha256(MODELL_JOBLIB) or manifest["merkmale"] != spalten:
        raise ValueError("Modellartefakt passt nicht zum Manifest")
    final = joblib.load(MODELL_JOBLIB)
    parameter = LiveModell()
    if parameter.sha256_joblib != manifest["sha256"] or parameter.merkmale != spalten:
        raise ValueError("Parameterdatei gehoert nicht zu diesem Modellartefakt")
    log, modell_abweichung = [], 0
    for r in runs.itertuples(index=False):
        t = laufe(frames_eines_runs(r.condition, r.run),
                  lambda werte: str(final.predict(np.array([werte], dtype=float))[0]), spalten)
        for e in t.entscheidungen:
            log.append({"condition": r.condition, "run": r.run} | {s: e[s] for s in LOG_SPALTEN})
            modell_abweichung += parameter.sage([e[s] for s in spalten]) != e["raw_prediction"]

    # --- Teil 4: Erwartung fuer den Selbsttest (Parser -> Tracker -> Parameterdatei) ---
    with open(ERWARTUNG_CSV, "w", newline="", encoding="utf-8") as fh:
        schreiber = csv.DictWriter(fh, fieldnames=["condition", "run"] + SELBSTTEST_SPALTEN
                                   + spalten, extrasaction="ignore", lineterminator="\n")
        schreiber.writeheader()
        erwartung_zeilen = 0
        for cond, run in SELBSTTEST_RUNS:
            if cond in AUSGESCHLOSSEN:
                raise ValueError("Ausgeschlossene Aufnahme im Selbsttest")
            for e in selbsttest_entscheidungen(cond, run, LiveTracker, parameter):
                schreiber.writerow({"condition": cond, "run": run} | e)
                erwartung_zeilen += 1
    log = pd.DataFrame(log)
    LIVE_DIR.mkdir(parents=True, exist_ok=True)
    log.to_csv(LOG_FINAL_CSV, index=False)
    roots = kand[kand["r1_rolle"] == "root"]
    gleich_oof = int((log["raw_prediction"].to_numpy()
                      == vor.loc[roots["kandidat_id"], "vorhersage"].to_numpy()).sum())

    identisch = (not any(abweichung.values()) and parser_abweichung == 0
                 and modell_abweichung == 0)
    ergebnis = {
        "identisch": identisch, "schema": SCHEMA, "modell_im_vergleich": "lr der Falte",
        "umfang": zahlen, "abweichungen": abweichung,
        "abweichungen_je_merkmal": {s: n for s, n in je_merkmal.items() if n},
        "hinweise": details,
        "parser": {"run": "/".join(parser_run), "abweichungen": parser_abweichung},
        "finales_modell": {
            "sha256": manifest["sha256"], "entscheidungen": int(len(log)),
            "gleich_wie_out_of_fold": gleich_oof,
            "parameterdatei_gegen_pickle_abweichungen": int(modell_abweichung),
            "selbsttest_erwartung": {"runs": ["/".join(r) for r in SELBSTTEST_RUNS],
                                     "entscheidungen": erwartung_zeilen},
            "latenz_s": {"min": float(log["candidate_to_prediction_latency_s"].min()),
                         "median": float(log["candidate_to_prediction_latency_s"].median()),
                         "max": float(log["candidate_to_prediction_latency_s"].max())},
            "hinweis": "Modell kennt diese Runs; keine Evaluation"},
    }
    VERGLEICH_JSON.write_text(json.dumps(ergebnis, indent=2, ensure_ascii=False) + "\n",
                              encoding="utf-8")

    print(f"Replay-Test: {zahlen['runs']} Runs, {zahlen['frames']} Frames, "
          f"{zahlen['kandidaten']} Kandidaten, {zahlen['roots']} Root-Kandidaten")
    print("\n1. Streaming gegen Offline (Abweichungen je Pruefpunkt; 0 = identisch)")
    for punkt, n in abweichung.items():
        print(f"   {punkt:<18}{n}")
    for s, n in ergebnis["abweichungen_je_merkmal"].items():
        print(f"      Merkmal {s}: {n}")
    for h in details:
        print(f"   Hinweis: {h}")
    print(f"\n2. Parser der Live-Anbindung ({'/'.join(parser_run)}, {len(frames)} Zeilen im "
          f"tshark-Format): {parser_abweichung} Abweichungen")
    print(f"\n3. Finales Modell ueber alle Runs (keine Evaluation): {len(log)} Entscheidungen, "
          f"{gleich_oof} wie out of fold; Latenz Kandidat -> Entscheidung "
          f"{ergebnis['finales_modell']['latenz_s']} s (im Replay schreitet die Zeit nur "
          f"mit dem naechsten Frame fort)")
    print(f"   Parameterdatei (numpy) gegen Pickle (scikit-learn): {modell_abweichung} "
          f"Abweichungen bei {len(log)} Entscheidungen")
    print(f"\n4. Erwartung fuer den Selbsttest: {erwartung_zeilen} Entscheidungen aus "
          f"{len(SELBSTTEST_RUNS)} Runs   {ERWARTUNG_CSV}")
    print(f"\n{'IDENTISCH' if identisch else 'ABWEICHUNG'}   {VERGLEICH_JSON}")
    if not identisch:
        sys.exit(1)


if __name__ == "__main__":
    main()
