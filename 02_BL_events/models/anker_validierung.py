#!/usr/bin/env python3
"""Anker-Validierung: haelt die Klassifikation, wenn am 52-Byte-Ereignisframe
statt am manuellen Label verankert wird?

Im Training wird am Label verankert; der reale Angreifer hat kein Label und
muss sich am einzigen beobachtbaren Signal orientieren - dem 52-Byte-Frame.
Dieses Skript baut die Fenster beide Male und vergleicht die MacroF1.
Gleiche Zahl => die Merkmalsrechnung vertraegt den Ankerversatz.

EINORDNUNG (Audit P1-4): Die Kandidatensuche nutzt das Label (52-B-Frame
+-10 s um das Label). Das Experiment belegt also die Robustheit der
Fensterlage, nicht den label-losen End-to-End-Angriff - den zeigt der
Online-PoC (models/online_klassifikator.py) mit eigenem Segmentierer.

Merkmale kommen seit dem Audit-Refactoring aus features/zigbee_merkmale.py -
derselben Implementierung und Spaltenreihenfolge wie Training und Online-
Anwendung. Ergebnis wird zusaetzlich als CSV-Artefakt geschrieben
(pipeline_output/evaluation/anker_validierung.csv), damit die Zahl der
Arbeit aus einem versionierten Artefakt stammt statt aus einer Konsole.

Aufruf:  python models/anker_validierung.py
"""
from __future__ import annotations

import csv
import statistics
import sys
import warnings
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import f1_score

warnings.filterwarnings("ignore")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import PREPARED_DIR, EVALUATION_DIR, ensure_dirs
from features.zigbee_merkmale import feat_zigbee, A_ZB_SPALTEN

NS = 1_000_000_000
PRE, POST = 5.0, 35.0
EVLEN = 52
SEEDS = (0, 1, 2, 3, 4)
N_TREES = 300
SUCHFENSTER_S = 10.0          # Kandidatensuche: 52-B-Frame +- 10 s um das Label
HOLDOUT = {"E-W-B-GEN"}

AUSGABE_CSV = EVALUATION_DIR / "anker_validierung.csv"


def lade_pakete(cache: dict, cond: str, run: str) -> list[dict] | None:
    if (cond, run) not in cache:
        p = PREPARED_DIR / "zigbee" / cond / run / f"{cond}_{run}_ZIGBEE.csv"
        cache[(cond, run)] = (list(csv.DictReader(open(p, encoding="utf-8")))
                              if p.exists() else None)
    return cache[(cond, run)]


def baue_fenster(events: list[dict], run_index: dict, cache: dict,
                 anchor_mode: str) -> tuple[list[dict], int]:
    rows, fallback = [], 0
    for e in events:
        cond, run = e["condition"], e["run"]
        if cond in HOLDOUT or (cond, run) not in run_index:
            continue
        pk = lade_pakete(cache, cond, run)
        if pk is None:
            continue
        vf = int(run_index[(cond, run)]["valid_from_ns"])
        vt = int(run_index[(cond, run)]["valid_to_ns"])
        label = int(e["epoch_ns"])
        if anchor_mode == "label":
            anchor = label
        else:
            cand = [float(r["frame_time_epoch"]) * NS for r in pk
                    if int(r["frame_len"]) == EVLEN
                    and abs(float(r["frame_time_epoch"]) * NS - label) <= SUCHFENSTER_S * NS]
            if cand:
                anchor = int(min(cand, key=lambda t: abs(t - label)))
            else:
                anchor = label
                fallback += 1
        s, t = anchor - int(PRE * NS), anchor + int(POST * NS)
        if s < vf or t > vt:
            continue
        win = [r for r in pk if s <= float(r["frame_time_epoch"]) * NS <= t]
        row = feat_zigbee(win, (t - s) / NS)
        row["_cls"] = e["action"]
        row["_grp"] = f"{cond}/{run}"
        rows.append(row)
    return rows, fallback


def loro_f1(rows: list[dict]) -> np.ndarray:
    X = np.array([[float(r[c]) for c in A_ZB_SPALTEN] for r in rows])
    y = np.array([r["_cls"] for r in rows])
    g = np.array([r["_grp"] for r in rows])
    f1s = []
    for sd in SEEDS:
        pred = np.array([None] * len(y), dtype=object)
        for grp in np.unique(g):
            te = g == grp
            tr = ~te
            if len(set(y[tr].tolist())) < 2:
                pred[te] = y[tr][0]
                continue
            m = RandomForestClassifier(n_estimators=N_TREES, random_state=sd,
                                       class_weight="balanced").fit(X[tr], y[tr])
            pred[te] = m.predict(X[te])
        f1s.append(f1_score(y, np.array(pred.tolist(), dtype=y.dtype), average="macro"))
    return np.array(f1s)


def main() -> None:
    ensure_dirs()
    run_index = {(r["condition"], r["run"]): r
                 for r in csv.DictReader(open(PREPARED_DIR / "run_index.csv", encoding="utf-8"))}
    events = [r for r in csv.DictReader(
                  open(PREPARED_DIR / "ground_truth" / "events.csv", encoding="utf-8"))
              if r["kind"] == "sensor_event"]
    cache: dict = {}

    print("ANKER-VALIDIERUNG  (A-ZB Klassifikation, Leave-one-run-out, "
          f"{len(SEEDS)} Seeds)\n")
    rows_label, _ = baue_fenster(events, run_index, cache, "label")
    f1_label = loro_f1(rows_label)
    print(f"  {'Anker = manuelles Label':<30}{len(rows_label)} Fenster   "
          f"MacroF1 {f1_label.mean():.3f} +- {f1_label.std():.3f}")

    rows_frame, fallback = baue_fenster(events, run_index, cache, "frame")
    f1_frame = loro_f1(rows_frame)
    print(f"  {'Anker = 52-Byte-Ereignisframe':<30}{len(rows_frame)} Fenster   "
          f"MacroF1 {f1_frame.mean():.3f} +- {f1_frame.std():.3f}")
    print(f"\n  Frame-Anker gefunden: {len(rows_frame) - fallback}/{len(rows_frame)} "
          f"(Fallback auf Label: {fallback})")
    print(f"  Differenz: {abs(f1_label.mean() - f1_frame.mean()):.3f} MacroF1")

    # Versatz Label -> naechster 52-B-Frame
    diffs = []
    for e in events:
        cond, run = e["condition"], e["run"]
        if cond in HOLDOUT:
            continue
        pk = lade_pakete(cache, cond, run)
        if pk is None:
            continue
        label = int(e["epoch_ns"])
        cand = [float(r["frame_time_epoch"]) * NS for r in pk
                if int(r["frame_len"]) == EVLEN
                and abs(float(r["frame_time_epoch"]) * NS - label) <= SUCHFENSTER_S * NS]
        if cand:
            diffs.append((min(cand, key=lambda t: abs(t - label)) - label) / NS)
    print(f"  Versatz Label->52B-Frame: median {statistics.median(diffs):+.2f} s  "
          f"Spanne [{min(diffs):+.2f}, {max(diffs):+.2f}] s  (n={len(diffs)})")

    # Artefakt schreiben - eine Zeile je Ankermodus.
    AUSGABE_CSV.parent.mkdir(parents=True, exist_ok=True)
    erzeugt = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with AUSGABE_CSV.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=[
            "anker", "n_fenster", "n_fallback", "macro_f1_mittel", "macro_f1_std",
            "versatz_median_s", "versatz_min_s", "versatz_max_s",
            "seeds", "n_trees", "erzeugt"])
        w.writeheader()
        for name, rows, f1s, fb in (("label", rows_label, f1_label, 0),
                                    ("frame", rows_frame, f1_frame, fallback)):
            w.writerow({
                "anker": name, "n_fenster": len(rows), "n_fallback": fb,
                "macro_f1_mittel": round(float(f1s.mean()), 4),
                "macro_f1_std": round(float(f1s.std()), 4),
                "versatz_median_s": round(statistics.median(diffs), 3),
                "versatz_min_s": round(min(diffs), 3),
                "versatz_max_s": round(max(diffs), 3),
                "seeds": len(SEEDS), "n_trees": N_TREES, "erzeugt": erzeugt})
    print(f"\n  Artefakt -> {AUSGABE_CSV}")


if __name__ == "__main__":
    main()
