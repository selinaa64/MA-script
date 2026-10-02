#!/usr/bin/env python3
"""Problem B, Live: das finale Modell als Parameterdatei, ohne scikit-learn.

WARUM
    Das Artefakt aus train_final.py ist ein joblib-Pickle. Ein Pickle laesst
    sich nur mit (nahezu) derselben Version von scikit-learn und numpy laden,
    mit der es geschrieben wurde. Auf dem Raspberry Pi ist diese Version nicht
    sichergestellt. Ein Modell, das sich dort nicht oder anders laden laesst,
    waere ein Fehler der Umgebung, kein Ergebnis.

    Das Modell selbst ist klein: Median je Merkmal (Imputation), Mittel und
    Streuung je Merkmal (Standardisierung), eine Koeffizientenmatrix und ein
    Achsenabschnitt je Klasse. Diese Zahlen stehen hier in einer JSON-Datei;
    die Vorhersage ist eine Zeile numpy. Es ist DASSELBE Modell, nichts wird
    neu angepasst.

NACHWEIS DER GLEICHHEIT
    --export  laedt das Pickle (Hash gegen das Manifest), schreibt die
              Parameter und vergleicht die Vorhersage beider Wege auf allen
              Trainingsfenstern. Eine Abweichung ist ein Fehler.
    replay_test.py vergleicht beide Wege zusaetzlich auf allen
    Root-Kandidaten des Replays.

Die Vorhersage ist die Klasse mit dem groessten linearen Wert. Das ist bei
der multinomialen logistischen Regression dieselbe Klasse wie die mit der
groessten Wahrscheinlichkeit; eine Wahrscheinlichkeit wird nicht berechnet
und keine Schwelle angewandt.

Aufruf (auf dem Entwicklungsrechner, braucht scikit-learn und joblib):
    python problem_b/live_modell.py --export
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import OUTPUT_ROOT

PARAMETER_JSON = OUTPUT_ROOT / "problem_b" / "live_modell" / "lr_kern_abstand_parameter.json"


class LiveModell:
    """Imputation, Standardisierung und logistische Regression aus der
    Parameterdatei. sage(13 Werte) -> Klasse."""

    def __init__(self, pfad: Path = PARAMETER_JSON) -> None:
        p = json.loads(Path(pfad).read_text(encoding="utf-8"))
        self.merkmale: list[str] = p["merkmale"]
        self.klassen: list[str] = p["klassen"]
        self.sha256_joblib: str = p["sha256_joblib"]
        self.median = np.array(p["imputer_median"], dtype=float)
        self.mittel = np.array(p["skala_mittel"], dtype=float)
        self.streuung = np.array(p["skala_streuung"], dtype=float)
        self.koeffizienten = np.array(p["koeffizienten"], dtype=float)
        self.achsenabschnitt = np.array(p["achsenabschnitt"], dtype=float)
        n, k = len(self.merkmale), len(self.klassen)
        if (self.koeffizienten.shape != (k, n) or self.achsenabschnitt.shape != (k,)
                or not self.median.shape == self.mittel.shape == self.streuung.shape == (n,)):
            raise ValueError(f"Parameterdatei unvollstaendig oder beschaedigt: {pfad}")

    def sage(self, werte: list[float]) -> str:
        x = np.asarray(werte, dtype=float)
        if x.shape != self.median.shape:
            raise ValueError(f"{x.size} statt {self.median.size} Merkmale")
        x = np.where(np.isnan(x), self.median, x)
        z = self.koeffizienten @ ((x - self.mittel) / self.streuung) + self.achsenabschnitt
        return self.klassen[int(np.argmax(z))]


def sha256(pfad: Path) -> str:
    return hashlib.sha256(Path(pfad).read_bytes()).hexdigest()


def exportiere() -> None:
    """Parameter aus dem Pickle lesen, schreiben und auf allen
    Trainingsfenstern gegen das Pickle pruefen."""
    import joblib
    import pandas as pd
    from utils.configs import FEATURES_DIR
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from train_final import MANIFEST_JSON, MODELL_JOBLIB, SETNAME

    manifest = json.loads(MANIFEST_JSON.read_text(encoding="utf-8"))
    if manifest["sha256"] != sha256(MODELL_JOBLIB):
        raise SystemExit("Modellartefakt passt nicht zum Manifest")
    pipe = joblib.load(MODELL_JOBLIB)
    imputer, skala, lr = (pipe.named_steps[s] for s in ("imputer", "skala", "lr"))
    parameter = {
        "zweck": "Parameter des finalen LR-Modells fuer den Live-Tracker; dasselbe Modell "
                 "wie das joblib-Artefakt, lesbar ohne scikit-learn",
        "sha256_joblib": manifest["sha256"],
        "merkmale": manifest["merkmale"],
        "klassen": [str(k) for k in lr.classes_],
        "imputer_median": [float(v) for v in imputer.statistics_],
        "skala_mittel": [float(v) for v in skala.mean_],
        "skala_streuung": [float(v) for v in skala.scale_],
        "koeffizienten": [[float(v) for v in zeile] for zeile in lr.coef_],
        "achsenabschnitt": [float(v) for v in lr.intercept_],
    }
    PARAMETER_JSON.write_text(json.dumps(parameter, indent=1) + "\n", encoding="utf-8")

    modell = LiveModell()
    x = pd.read_csv(FEATURES_DIR / SETNAME / "features.csv")[manifest["merkmale"]].to_numpy(float)
    pickle_sagt = pipe.predict(x)
    json_sagt = np.array([modell.sage(zeile) for zeile in x])
    abweichungen = int((pickle_sagt != json_sagt).sum())
    print(f"{PARAMETER_JSON}\n   sha256 {sha256(PARAMETER_JSON)}\n"
          f"   Vergleich mit dem Pickle auf {len(x)} Trainingsfenstern: "
          f"{abweichungen} Abweichungen")
    if abweichungen:
        sys.exit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--export", action="store_true", required=True)
    parser.parse_args()
    exportiere()
