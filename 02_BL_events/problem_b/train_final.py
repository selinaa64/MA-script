#!/usr/bin/env python3
"""Problem B, Live: das finale gepoolte Modell fuer den Live-Tracker.

Ein Modell, angepasst an ALLE Fenster des Entwicklungssatzes (Set a1_pooled,
Variante kern+abstand). Es ist dasselbe Verfahren wie in jeder Falte von
Problem A und Problem B, nur ohne zurueckgehaltene Runs:
    Median-Imputer -> StandardScaler -> multinomiale logistische Regression,
    L2, C = 1, klassenbalancierte Gewichte 1 / (5 * Fenster der Klasse),
    hochgerechnet auf die Zahl der Fenster.
Keine Suche, keine Auswahl. E-W-B-GEN und E-COMBI sind nicht enthalten.

WICHTIG. Dieses Modell hat alle Entwicklungsruns gesehen. Wird es auf
Entwicklungsruns angewendet (Replay), ist das KEINE Evaluation. Die Guete
steht in den out-of-fold-Ergebnissen (classify_candidates.py,
dedup_eval.py); der spaetere Holdout und der Live-Test sind die einzigen
neuen Daten.

AUSGABE unter problem_b/live_modell/
    lr_kern_abstand.joblib   sklearn-Pipeline (Imputer, Scaler, Modell)
    manifest.json            Merkmalsreihenfolge, Parameter, Trainingsruns,
                             Versionen, Hash des Artefakts, Konstanten von
                             R1 und B1, Kontextfenster
"""

from __future__ import annotations

import hashlib
import json
import platform
import sys
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.exceptions import ConvergenceWarning
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import FEATURES_DIR

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "NEW_analysis_captures"))
from analyse_kern import ACK_FRIST_NS, KANDIDAT_LAENGEN_B

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "features"))
from build_windows import AUSGESCHLOSSEN, NACH_NS, VOR_NS

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "models"))
from build_folds import KLASSEN
from train_eval import LR_PARAMETER

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_candidates import AUS_DIR, VARIANTE, merkmalsspalten
from regeln import RESTORE_BIS_NS, RESTORE_VON_NS

MODELL_DIR = AUS_DIR / "live_modell"
MODELL_JOBLIB = MODELL_DIR / "lr_kern_abstand.joblib"
MANIFEST_JSON = MODELL_DIR / "manifest.json"
SETNAME = "a1_pooled"


def sha256(pfad: Path) -> str:
    return hashlib.sha256(pfad.read_bytes()).hexdigest()


def main() -> None:
    spalten = merkmalsspalten()
    daten = pd.read_csv(FEATURES_DIR / SETNAME / "features.csv")
    if set(daten["condition"]) & set(AUSGESCHLOSSEN):
        raise ValueError("Ausgeschlossene Aufnahme in den Trainingsdaten")
    x = daten[spalten].to_numpy(dtype=float)
    y = daten["klasse"]
    w = (1.0 / (len(KLASSEN) * daten.groupby("klasse")["window_id"].transform("size"))
         ).to_numpy() * len(daten)

    modell = Pipeline([
        ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("skala", StandardScaler()),
        ("lr", LogisticRegression(**LR_PARAMETER)),
    ])
    with warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        modell.fit(x, y, lr__sample_weight=w)

    MODELL_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(modell, MODELL_JOBLIB)
    geladen = joblib.load(MODELL_JOBLIB)
    if not (geladen.predict(x) == modell.predict(x)).all():
        raise ValueError("Gespeichertes Modell sagt anders vorher als das angepasste")

    runs = sorted(set(daten["condition"] + "/" + daten["run"]))
    manifest = {
        "artefakt": MODELL_JOBLIB.name,
        "sha256": sha256(MODELL_JOBLIB),
        "zweck": "Live-Tracker Problem B, Sicht A1; an allen Entwicklungsruns angepasst, "
                 "keine Evaluation auf diesen Runs",
        "merkmale": spalten,
        "variante": VARIANTE,
        "klassen": [str(k) for k in modell.named_steps["lr"].classes_],
        "pipeline": ["SimpleImputer(median, keep_empty_features)", "StandardScaler",
                     "LogisticRegression(multinomial, L2)"],
        "lr_parameter": LR_PARAMETER,
        "gewichtung": "klassenbalanciert 1/(5*n_klasse), als sample_weight * n",
        "imputer_median": dict(zip(spalten, np.round(
            modell.named_steps["imputer"].statistics_, 6).tolist())),
        "trainingsset": SETNAME,
        "trainingsdaten_sha256": sha256(FEATURES_DIR / SETNAME / "features.csv"),
        "trainingsfenster": int(len(daten)),
        "trainingsfenster_je_klasse": {k: int(v) for k, v in y.value_counts().items()},
        "trainingsruns": runs,
        "nicht_enthalten": sorted(AUSGESCHLOSSEN),
        "kandidat": {"rahmenart": "Daten (0x0001)", "laenge_b": list(KANDIDAT_LAENGEN_B),
                     "richtung": "Sensorknoten -> Koordinator (0x0000)",
                     "ohne_funkwiederholung": True},
        "kontext_ns": {"vor": VOR_NS, "nach": NACH_NS},
        "ack_frist_ns": ACK_FRIST_NS,
        "r1": {"immediate_followup_wenn_unter_ns_nach_letztem_root": NACH_NS},
        "b1_trigger": {"restore_von_ns": RESTORE_VON_NS, "restore_bis_ns": RESTORE_BIS_NS,
                       "bezug": "state_trigger_ns",
                       "aktivieren": "Vorhersage shock, oder window_open/window_close mit "
                                     "zweiter_52_vorhanden = 1"},
        "versionen": {"python": platform.python_version(), "scikit-learn": sklearn.__version__,
                      "numpy": np.__version__, "pandas": pd.__version__,
                      "joblib": joblib.__version__},
    }
    MANIFEST_JSON.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
                             encoding="utf-8")
    print(f"Finales Modell: {len(daten)} Fenster aus {len(runs)} Runs, {len(spalten)} Merkmale")
    print(f"   {MODELL_JOBLIB}\n   sha256 {manifest['sha256']}\n   {MANIFEST_JSON}")
    print(f"   Fenster je Klasse: {manifest['trainingsfenster_je_klasse']}")


if __name__ == "__main__":
    main()
