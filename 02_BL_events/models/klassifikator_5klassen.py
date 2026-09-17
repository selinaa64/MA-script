#!/usr/bin/env python3
"""Variante B: einstufiger 5-Klassen-Klassifikator (Angreifer).

Statt zweistufig (52-Byte-Regel entscheidet 'Ereignis ja/nein', dann
Klassifikation) lernt EIN Modell die fuenf Klassen direkt:

    window_open · window_close · motion · shock · none

'none' (Baseline / nichts passiert) wird damit eine echte Vorhersageklasse
statt einer vorgeschalteten Regel. Der Detektor ist dann implizit im Modell.

Grundlage: window_features.csv (aus build_features.py). Aendert NICHTS an der
Daten-Pipeline - die 'none'-Fenster sind dort schon vorhanden. Nur die
Modellierung nimmt sie hier mit, statt sie wie train_eval.py wegzufiltern.

Feature-Set A-ZB (Zigbee, alle Configs), GEN als Holdout ausgeschlossen,
'none' pro Run gedeckelt (sonst dominiert die 24-h-Baseline die Klasse),
Bewertung Leave-one-run-out ueber 5 Seeds.

Aufruf:  python models/klassifikator_5klassen.py [none_cap]   (Standard 40)
"""
from __future__ import annotations
import csv, sys, collections
from datetime import datetime, timezone
import numpy as np
from pathlib import Path
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.metrics import f1_score, accuracy_score, confusion_matrix

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import FEATURES_DIR, EVALUATION_DIR, ensure_dirs
from features.zigbee_merkmale import A_ZB_SPALTEN

WIN = FEATURES_DIR / "_windows" / "window_features.csv"
HOLDOUT = {"E-W-B-GEN"}
SEEDS = (0, 1, 2, 3, 4)
NONE_CAP = int(sys.argv[1]) if len(sys.argv) > 1 else 40
LABELS = ["motion", "shock", "window_close", "window_open", "none"]


def cap_none(rows: list[dict], cap: int) -> list[dict]:
    """'none'-Fenster pro Run gleichmaessig deckeln (wie make_feature_set)."""
    ev = [r for r in rows if r["event_class"] != "none"]
    by = collections.defaultdict(list)
    for r in rows:
        if r["event_class"] == "none":
            by[(r["condition"], r["run"])].append(r)
    sel = []
    for g in by.values():
        g = sorted(g, key=lambda r: int(r["start_ns"]))
        if len(g) > cap:
            step = len(g) / cap
            g = [g[int(i * step)] for i in range(cap)]
        sel += g
    return ev + sel


def main() -> None:
    ensure_dirs()
    rows = [r for r in csv.DictReader(open(WIN, encoding="utf-8"))
            if r["condition"] not in HOLDOUT]
    # Kanonische A-ZB-Spalten (features/zigbee_merkmale.py) - identisch mit
    # train_eval.py, train_final_model.py und dem Online-Klassifikator.
    cols = A_ZB_SPALTEN

    data = cap_none(rows, NONE_CAP)
    n_none = sum(1 for r in data if r["event_class"] == "none")
    X = np.array([[float(r[c]) for c in cols] for r in data])
    y = np.array([r["event_class"] for r in data])
    g = np.array([f'{r["condition"]}/{r["run"]}' for r in data])

    print(f"Variante B: 5-Klassen-Klassifikator (A-ZB), none-Deckelung {NONE_CAP}/Run")
    print(f"  {len(data)} Fenster: {len(data)-n_none} Ereignis + {n_none} none")
    print(f"  {len(cols)} Merkmale, {len(set(g))} Runs, GEN ausgeschlossen\n")

    f1s, accs, first_pred = [], [], None
    for sd in SEEDS:
        pred = np.array([None] * len(y), dtype=object)
        for tr, te in LeaveOneGroupOut().split(X, y, g):
            if len(set(y[tr].tolist())) < 2:
                pred[te] = y[tr][0]; continue
            m = RandomForestClassifier(n_estimators=400, random_state=sd,
                                       class_weight="balanced").fit(X[tr], y[tr])
            pred[te] = m.predict(X[te])
        pred = np.array(pred.tolist(), dtype=y.dtype)
        f1s.append(f1_score(y, pred, average="macro"))
        accs.append(accuracy_score(y, pred))
        if first_pred is None:
            first_pred = pred
    f1s, accs = np.array(f1s), np.array(accs)

    print(f"  MacroF1 {f1s.mean():.3f} +- {f1s.std():.3f}   Accuracy {accs.mean():.3f}\n")
    print("  per-Klasse F1 (Seed 0):")
    for l in LABELS:
        print(f"     {l:14s} {f1_score(y, first_pred, labels=[l], average='macro'):.3f}")

    cm = confusion_matrix(y, first_pred, labels=LABELS)
    print("\n  Konfusion (Zeilen = wahr):")
    print("               " + " ".join(f"{l[:8]:>9s}" for l in LABELS))
    for l, row in zip(LABELS, cm):
        print(f"  {l:12s} " + " ".join(f"{v:9d}" for v in row))

    ev_i = [i for i, v in enumerate(y) if v != "none"]
    no_i = [i for i, v in enumerate(y) if v == "none"]
    miss = sum(1 for i in ev_i if first_pred[i] == "none")
    fa = sum(1 for i in no_i if first_pred[i] != "none")
    print(f"\n  Ereignis faelschlich als 'none' (verpasst):  {miss}/{len(ev_i)} = {miss/len(ev_i)*100:.1f}%")
    print(f"  'none' faelschlich als Ereignis (Fehlalarm): {fa}/{len(no_i)} = {fa/len(no_i)*100:.1f}%")

    out = EVALUATION_DIR / "klassifikator_5klassen_confusion.csv"
    with out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["wahr"] + LABELS)
        for l, row in zip(LABELS, cm):
            w.writerow([l] + list(row))
    print(f"\n  Konfusionsmatrix -> {out}")

    # Kennzahlen als Artefakt, damit die Zahl der Arbeit aus einer
    # versionierten Datei stammt statt aus der Konsole (Audit P0-3).
    metriken = EVALUATION_DIR / "klassifikator_5klassen.csv"
    with metriken.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=[
            "n_fenster", "n_ereignis", "n_none", "none_cap", "n_runs",
            "macro_f1_mittel", "macro_f1_std", "accuracy_mittel",
            "verpasst_als_none", "n_ereignis_gesamt",
            "fehlalarm_none_als_ereignis", "n_none_gesamt",
            "seeds", "erzeugt"])
        w.writeheader()
        w.writerow({
            "n_fenster": len(data), "n_ereignis": len(data) - n_none,
            "n_none": n_none, "none_cap": NONE_CAP, "n_runs": len(set(g)),
            "macro_f1_mittel": round(float(f1s.mean()), 4),
            "macro_f1_std": round(float(f1s.std()), 4),
            "accuracy_mittel": round(float(accs.mean()), 4),
            "verpasst_als_none": miss, "n_ereignis_gesamt": len(ev_i),
            "fehlalarm_none_als_ereignis": fa, "n_none_gesamt": len(no_i),
            "seeds": len(SEEDS),
            "erzeugt": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    print(f"  Kennzahlen -> {metriken}")


if __name__ == "__main__":
    main()
