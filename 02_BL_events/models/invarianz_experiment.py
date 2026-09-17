#!/usr/bin/env python3
"""Invarianzexperiment: Übertragbarkeit über Konfigurationen.

Belegt die Annahme, auf der das Feature-Set A-ZB steht: dass das Zigbee-Modell
NICHT von der Config abhängt. Statt Leave-one-run-out (bei dem in jeder Falte
noch Runs aller Configs im Training liegen) wird hier hart getrennt:

    Training NUR auf Config B + D   (App offen / Client an)
    Test     NUR auf Config A + C   (die angreifer-realistischen Bedingungen)

Kein einziges A- oder C-Fenster ist im Training. Hält die Leistung, ist die
Config-Invarianz gezeigt — und das ist der beste verfügbare Beleg für
"auf einem Setup trainieren, auf einem anderen anwenden", solange nur ein
Testbed vorliegt.

Spalten kommen seit dem Audit-Refactoring aus features/zigbee_merkmale.py
(A_ZB_SPALTEN, identisch mit allen anderen Modellstufen). Ergebnis wird als
CSV-Artefakt geschrieben (pipeline_output/evaluation/invarianz_experiment.csv).

Aufruf:  python models/invarianz_experiment.py
"""
from __future__ import annotations

import csv
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import f1_score, accuracy_score, confusion_matrix

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import FEATURES_DIR, EVALUATION_DIR, ensure_dirs
from features.zigbee_merkmale import A_ZB_SPALTEN

SEEDS = (0, 1, 2, 3, 4)
N_TREES = 400
WIN = FEATURES_DIR / "_windows" / "window_features.csv"
HOLDOUT = {"E-W-B-GEN"}
AUSGABE_CSV = EVALUATION_DIR / "invarianz_experiment.csv"


def X(rows: list[dict]) -> np.ndarray:
    return np.array([[float(r[c]) for c in A_ZB_SPALTEN] for r in rows])


def main() -> None:
    ensure_dirs()
    rows = [r for r in csv.DictReader(open(WIN, encoding="utf-8"))
            if r["condition"] not in HOLDOUT]

    # --- Klassifikation: nur Ereignisfenster ------------------------------
    ev = [r for r in rows if r["event_class"] != "none"]
    train = [r for r in ev if r["config"] in ("B", "D")]
    test = [r for r in ev if r["config"] in ("A", "C")]
    ytr = np.array([r["event_class"] for r in train])
    yte = np.array([r["event_class"] for r in test])

    print("INVARIANZEXPERIMENT  (Zigbee-Merkmale, kanonische A-ZB-Spalten)")
    print(f"  Training NUR B+D: {len(train)} Fenster   "
          f"Test NUR A+C: {len(test)} Fenster\n")
    f1_klass = []
    for sd in SEEDS:
        m = RandomForestClassifier(n_estimators=N_TREES, random_state=sd,
                                   class_weight="balanced").fit(X(train), ytr)
        f1_klass.append(f1_score(yte, m.predict(X(test)), average="macro"))
    f1_klass = np.array(f1_klass)

    m = RandomForestClassifier(n_estimators=N_TREES, random_state=0,
                               class_weight="balanced").fit(X(train), ytr)
    pred = m.predict(X(test))
    print(f"  Klassifikation MacroF1: {f1_klass.mean():.3f} +- {f1_klass.std():.3f}"
          f"  [{f1_klass.min():.3f}, {f1_klass.max():.3f}]")
    print(f"  Accuracy (Seed 0): {accuracy_score(yte, pred):.3f}")

    lab = ["motion", "shock", "window_close", "window_open"]
    cm = confusion_matrix(yte, pred, labels=lab)
    print("\n  Konfusion (train B/D -> test A/C), Zeilen = wahr:")
    print("               " + " ".join(f"{l[:11]:>12s}" for l in lab))
    for l, row in zip(lab, cm):
        print(f"  {l:12s} " + " ".join(f"{v:12d}" for v in row))

    # --- Detektion: alle Fenster, ueber dieselben Seeds -------------------
    tr = [r for r in rows if r["config"] in ("B", "D")]
    te = [r for r in rows if r["config"] in ("A", "C")]
    ytr_d = np.array([0 if r["event_class"] == "none" else 1 for r in tr])
    yte_d = np.array([0 if r["event_class"] == "none" else 1 for r in te])
    f1_det = []
    for sd in SEEDS:
        m = RandomForestClassifier(n_estimators=N_TREES, random_state=sd,
                                   class_weight="balanced").fit(X(tr), ytr_d)
        f1_det.append(f1_score(yte_d, m.predict(X(te)), average="macro"))
    f1_det = np.array(f1_det)
    print(f"\n  Detektion (train B/D -> test A/C): "
          f"MacroF1 {f1_det.mean():.3f} +- {f1_det.std():.3f}")

    # --- Artefakt ---------------------------------------------------------
    AUSGABE_CSV.parent.mkdir(parents=True, exist_ok=True)
    erzeugt = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with AUSGABE_CSV.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=[
            "aufgabe", "n_train", "n_test", "macro_f1_mittel", "macro_f1_std",
            "seeds", "n_trees", "erzeugt"])
        w.writeheader()
        w.writerow({"aufgabe": "klassifikation", "n_train": len(train),
                    "n_test": len(test),
                    "macro_f1_mittel": round(float(f1_klass.mean()), 4),
                    "macro_f1_std": round(float(f1_klass.std()), 4),
                    "seeds": len(SEEDS), "n_trees": N_TREES, "erzeugt": erzeugt})
        w.writerow({"aufgabe": "detektion", "n_train": len(tr), "n_test": len(te),
                    "macro_f1_mittel": round(float(f1_det.mean()), 4),
                    "macro_f1_std": round(float(f1_det.std()), 4),
                    "seeds": len(SEEDS), "n_trees": N_TREES, "erzeugt": erzeugt})
    print(f"\n  Artefakt -> {AUSGABE_CSV}")


if __name__ == "__main__":
    main()
