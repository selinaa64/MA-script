#!/usr/bin/env python3
"""Stufe 4: Modell trainieren und auswerten.

Angreifer (Feature-Sets A-*): zwei Aufgaben.
    Detektion       liegt ueberhaupt ein Ereignis im Fenster?
    Klassifikation  welches der vier Ereignisse? (nur auf Ereignisfenstern)

Betreiber (Feature-Sets B-*): Einklassenmodell auf der Normalklasse, weil die
Positivklasse - die Angriffe - noch nicht aufgenommen ist. Ausgewertet wird
die Fehlalarmseite auf dem zeitlich abgetrennten letzten Drittel der
Langzeitaufnahme.

KREUZVALIDIERUNG: Leave-one-run-out. Nicht k-fold ueber Fenster.
    Fenster aus demselben Run teilen Uhrzeit, Funkumgebung und Geraetezustand.
    Zufaellig gemischt landen Nachbarfenster in Training und Test, und das
    Ergebnis misst Wiedererkennung statt Generalisierung.

METRIK beim IDS: Alarme pro Tag, nicht F1.
    Das IDS laeuft durchgehend und sieht fast nur Normalverkehr. Bei 40-s-
    Fenstern sind das 2160 Fenster am Tag - 1 % Fehlalarmrate heisst 22 Alarme
    taeglich, und nach einer Woche schaut niemand mehr hin.

Aufruf:
    python models/train_eval.py                alle vorhandenen Sets
    python models/train_eval.py A-ZB B-ZB      nur diese
"""

from __future__ import annotations

import collections
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from sklearn.ensemble import RandomForestClassifier, IsolationForest
from sklearn.metrics import accuracy_score, f1_score, confusion_matrix
from sklearn.model_selection import LeaveOneGroupOut

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import FEATURES_DIR, MODELS_DIR, EVALUATION_DIR, ensure_dirs

VERSION = "v01"
SEEDS = (0, 1, 2, 3, 4)
N_TREES = 300
WINDOWS_PER_DAY = 24 * 3600 / 40.0          # 2160 bei 40-s-Fenstern
CONTAMINATIONS = (0.05, 0.02, 0.01, 0.005, 0.002, 0.001)

META = {"group", "condition", "run", "config", "start_ns", "end_ns",
        "anchor_ns", "event_class", "is_attack", "kind", "split"}


def load_set(name: str) -> tuple[list[dict], list[str]] | None:
    path = FEATURES_DIR / f"{name}_{VERSION}" / "features.csv"
    if not path.exists():
        return None
    with path.open(encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        header = list(reader.fieldnames or [])
        rows = list(reader)
    return rows, [c for c in header if c not in META]


def matrix(rows: list[dict], columns: list[str]) -> np.ndarray:
    return np.array([[float(r[c]) for c in columns] for r in rows])


def leave_one_run_out(rows: list[dict], columns: list[str],
                      labels: list, seed: int) -> np.ndarray:
    X = matrix(rows, columns)
    y = np.array(labels)
    groups = np.array([f'{r["condition"]}/{r["run"]}' for r in rows])
    predicted = np.array([None] * len(y), dtype=object)
    for train_idx, test_idx in LeaveOneGroupOut().split(X, y, groups):
        if len(set(y[train_idx].tolist())) < 2:
            predicted[test_idx] = y[train_idx][0]
            continue
        model = RandomForestClassifier(n_estimators=N_TREES, random_state=seed,
                                       class_weight="balanced")
        model.fit(X[train_idx], y[train_idx])
        predicted[test_idx] = model.predict(X[test_idx])
    return np.array(predicted.tolist(), dtype=y.dtype)


def evaluate_attacker(name: str, rows: list[dict], columns: list[str]) -> list[dict]:
    results = []

    tasks = []
    detection_rows = rows
    if any(r["kind"] == "negativ" for r in rows):
        tasks.append(("detektion", detection_rows,
                      [0 if r["event_class"] == "none" else 1 for r in detection_rows]))
    event_rows = [r for r in rows if r["event_class"] != "none"]
    tasks.append(("klassifikation", event_rows,
                  [r["event_class"] for r in event_rows]))

    for task, subset, labels in tasks:
        if len(set(labels)) < 2:
            continue
        scores = []
        last_pred = None
        for seed in SEEDS:
            pred = leave_one_run_out(subset, columns, labels, seed)
            scores.append((accuracy_score(labels, pred),
                           f1_score(labels, pred, average="macro")))
            last_pred = pred
        acc = np.array([s[0] for s in scores])
        f1 = np.array([s[1] for s in scores])
        results.append({
            "feature_set": name, "aufgabe": task, "n_fenster": len(subset),
            "n_runs": len({f'{r["condition"]}/{r["run"]}' for r in subset}),
            "n_merkmale": len(columns),
            "accuracy_mittel": round(float(acc.mean()), 4),
            "macro_f1_mittel": round(float(f1.mean()), 4),
            "macro_f1_std": round(float(f1.std()), 4),
            "macro_f1_min": round(float(f1.min()), 4),
            "macro_f1_max": round(float(f1.max()), 4),
        })
        print(f"   {task:<15}{len(subset):>6} Fenster  "
              f"Acc {acc.mean():.3f}   MacroF1 {f1.mean():.3f} +- {f1.std():.3f}")

        if task == "klassifikation":
            write_confusion(name, labels, last_pred)
    return results


def write_confusion(name: str, y_true: list, y_pred: np.ndarray) -> None:
    labels = sorted(set(y_true))
    cm = confusion_matrix(y_true, y_pred, labels=labels)
    path = EVALUATION_DIR / f"{name}_{VERSION}" / "confusion_klassifikation.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["wahr"] + labels)
        for label, row in zip(labels, cm):
            writer.writerow([label] + list(row))
    print(f"      Konfusionsmatrix -> {path.name}")
    print("          " + " ".join(f"{l[:11]:>12s}" for l in labels))
    for label, row in zip(labels, cm):
        print(f"      {label:<12}" + " ".join(f"{v:12d}" for v in row))


def evaluate_operator(name: str, rows: list[dict], columns: list[str]) -> list[dict]:
    """Einklassenmodell: Normalklasse = Baselines UND Ereignisruns.

    Nur auf Baselines trainiert schlaegt das Modell bei 59 % aller normalen
    Fensteroeffnungen Alarm - fuer den Betreiber ist ein geoeffnetes Fenster
    aber Normalbetrieb.
    """
    train_rows = [r for r in rows if r["split"] == "train"]
    fp_rows = [r for r in rows if r["split"] == "holdout_fp"]
    event_rows = [r for r in train_rows if r["event_class"] != "none"]

    if not fp_rows:
        print("   keine Fehlalarm-Messstrecke (split=holdout_fp) vorhanden")
        return []

    resolution = 1.0 / len(fp_rows)
    print(f"   Training {len(train_rows)} Fenster | "
          f"Fehlalarmmessung {len(fp_rows)} Fenster "
          f"(= {len(fp_rows) * 40 / 3600:.1f} h, kleinste aufloesbare "
          f"FP-Rate {resolution * 100:.3f} %)")
    print(f"   {'contam':>8}{'FP-Rate':>10}{'Alarme/Tag':>13}"
          f"{'Alarm auf Ereignis':>21}")

    X_train = matrix(train_rows, columns)
    X_fp = matrix(fp_rows, columns)
    results = []
    for contamination in CONTAMINATIONS:
        # Wie beim Angreifer ueber mehrere Seeds, damit die Streuung des
        # Verfahrens sichtbar wird (Audit P2-9) - vorher nur random_state=0.
        fp_rates, event_rates = [], []
        for seed in SEEDS:
            model = IsolationForest(n_estimators=N_TREES,
                                    contamination=contamination,
                                    random_state=seed).fit(X_train)
            fp_rates.append(float((model.predict(X_fp) == -1).mean()))

            # Alarmrate auf Ereignisfenstern leave-one-run-out: der jeweilige
            # Run ist nicht im Training, sonst waere die Zahl beschoenigt.
            alarms = []
            for key in sorted({(r["condition"], r["run"]) for r in event_rows}):
                inner_train = [r for r in train_rows
                               if (r["condition"], r["run"]) != key]
                inner_test = [r for r in event_rows
                              if (r["condition"], r["run"]) == key]
                m = IsolationForest(n_estimators=N_TREES,
                                    contamination=contamination,
                                    random_state=seed).fit(matrix(inner_train, columns))
                alarms.extend((m.predict(matrix(inner_test, columns)) == -1).tolist())
            event_rates.append(float(np.mean(alarms)) if alarms else float("nan"))

        fp_arr = np.array(fp_rates)
        ev_arr = np.array(event_rates)
        results.append({
            "feature_set": name, "aufgabe": "einklassenmodell",
            "contamination": contamination,
            "fp_rate": round(float(fp_arr.mean()), 5),
            "fp_rate_std": round(float(fp_arr.std()), 5),
            "alarme_pro_tag": round(float(fp_arr.mean()) * WINDOWS_PER_DAY, 2),
            "alarm_auf_ereignis": round(float(ev_arr.mean()), 4),
            "fp_messfenster": len(fp_rows),
            "kleinste_messbare_fp_rate": round(resolution, 5),
        })
        print(f"   {contamination:>8.3f}{fp_arr.mean() * 100:>9.2f}%"
              f"{fp_arr.mean() * WINDOWS_PER_DAY:>13.1f}{ev_arr.mean() * 100:>20.1f}%")
    return results


def main() -> None:
    ensure_dirs()
    wanted = sys.argv[1:] or ["A-ZB", "A-ZB-strikt", "A-ETH", "A-BOTH", "B-ZB", "B-ALL"]

    all_results = []
    for name in wanted:
        loaded = load_set(name)
        if loaded is None:
            print(f"\n{name}: nicht vorhanden - erst make_feature_set.py laufen lassen")
            continue
        rows, columns = loaded
        print(f"\n{'=' * 70}\n{name}   {len(rows)} Fenster, {len(columns)} Merkmale\n{'=' * 70}")
        if name.startswith("A-"):
            all_results.extend(evaluate_attacker(name, rows, columns))
        else:
            all_results.extend(evaluate_operator(name, rows, columns))

    if not all_results:
        return

    EVALUATION_DIR.mkdir(parents=True, exist_ok=True)
    out = EVALUATION_DIR / f"metrics_{VERSION}.csv"

    # Jede Zeile traegt ihren Erzeugungszeitpunkt. Damit ist beim Mischen
    # alter und neuer Sets (Teil-Lauf) sichtbar, welche Zeile von welchem
    # Datenstand stammt (Audit P2-6).
    erzeugt = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for r in all_results:
        r["erzeugt"] = erzeugt

    # Frueher gemessene Sets erhalten, wenn nur einzelne neu gerechnet wurden.
    if out.exists():
        with out.open(encoding="utf-8") as fh:
            alt = [r for r in csv.DictReader(fh)
                   if r.get("feature_set") not in {r2["feature_set"] for r2 in all_results}]
        all_results = alt + all_results

    fields: list[str] = []
    for r in all_results:
        for k in r:
            if k not in fields:
                fields.append(k)
    with out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(all_results)

    meta = {
        "erzeugt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "version": VERSION,
        "kreuzvalidierung": "LeaveOneGroupOut, Gruppe = Run",
        "seeds": list(SEEDS),
        "modell_angreifer": f"RandomForest(n_estimators={N_TREES}, class_weight=balanced)",
        "modell_betreiber": f"IsolationForest(n_estimators={N_TREES})",
        "fenster_pro_tag": WINDOWS_PER_DAY,
    }
    with (EVALUATION_DIR / f"metrics_{VERSION}_meta.json").open("w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2, ensure_ascii=False)

    print(f"\n{out}: {len(all_results)} Zeilen")


if __name__ == "__main__":
    main()
