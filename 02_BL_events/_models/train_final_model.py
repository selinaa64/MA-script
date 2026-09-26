#!/usr/bin/env python3
"""Stufe 5a: finales Angreifer-Modell trainieren und speichern.

train_eval.py macht nur Kreuzvalidierung (Bewertung) und wirft das Modell
danach weg. Fuer die Live-Anwendung braucht man EIN trainiertes Modell auf
der Platte. Dieses Skript trainiert den Event-Classifier auf ALLEN
Ereignisfenstern (Feature-Set A-ZB) ausser dem GEN-Holdout und legt Modell,
Merkmalsliste und Klassen als eine Datei ab.

Aufruf:  python models/train_final_model.py
Ausgabe: pipeline_output/models/event_classifier_A-ZB.joblib
"""
from __future__ import annotations
import csv, sys
import numpy as np
from pathlib import Path
import joblib
from sklearn.ensemble import RandomForestClassifier

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import FEATURES_DIR, MODELS_DIR, ensure_dirs
from features.zigbee_merkmale import A_ZB_SPALTEN

WIN = FEATURES_DIR / "_windows" / "window_features.csv"
OUT = MODELS_DIR / "event_classifier_A-ZB.joblib"
HOLDOUT = {"E-W-B-GEN"}

def main() -> None:
    ensure_dirs()
    rows = list(csv.DictReader(open(WIN, encoding="utf-8")))
    # A-ZB: kanonische Spaltenliste aus features/zigbee_merkmale.py - dieselbe
    # Reihenfolge, die auch der Online-Klassifikator rechnet.
    cols = A_ZB_SPALTEN
    fehlend = [c for c in cols if c not in rows[0]]
    if fehlend:
        raise SystemExit(f"window_features.csv ohne Spalten {fehlend} - "
                         "build_features.py neu laufen lassen.")

    ev = [r for r in rows if r["condition"] not in HOLDOUT and r["event_class"] != "none"]
    X = np.array([[float(r[c]) for c in cols] for r in ev])
    y = np.array([r["event_class"] for r in ev])

    model = RandomForestClassifier(n_estimators=400, random_state=0, class_weight="balanced")
    model.fit(X, y)

    joblib.dump({
        "model": model,
        "columns": cols,
        "classes": sorted(set(y.tolist())),
        "feature_set": "A-ZB",
        "n_train": len(ev),
        "trained_on": "alle Ereignisruns ausser " + ", ".join(sorted(HOLDOUT)),
        "window": {"anker": "52-Byte-Ereignisframe (live) bzw. Label (Training)",
                   "vor_s": 5.0, "nach_s": 35.0},
    }, OUT)
    print(f"Modell gespeichert: {OUT}")
    print(f"  Feature-Set A-ZB, {len(cols)} Merkmale, {len(ev)} Trainingsfenster")
    print(f"  Klassen: {sorted(set(y.tolist()))}")


if __name__ == "__main__":
    main()
