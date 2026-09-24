#!/usr/bin/env python3
"""Stufe 2, Teil A2: Ground Truth aufbereiten und gegen die Gültigkeitsfenster prüfen.

Liest die `labels.csv` jedes Runs aus dem Datensatz und den Run-Index aus
Teil A. Erzeugt zwei Dateien unter pipeline_output/prepared/ground_truth/:

    events.csv   eine Zeile je gelabeltem Ereignis
    run_gt.csv   eine Zeile je Run mit Anzahlen und Fensterprüfung

WICHTIG: Diese Dateien sind ausschliesslich Ground Truth. Sie dienen der
Bewertung und dürfen niemals in den Merkmalsraum gelangen - deshalb liegen
sie in einem eigenen Unterordner und nicht im Run-Index, der technische
Eigenschaften der Aufnahmen beschreibt.
"""

from __future__ import annotations

import collections
import csv
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import DATASET_ROOT, PREPARED_DIR, ensure_dirs, validate_paths

RUN_INDEX_CSV = PREPARED_DIR / "run_index.csv"
GT_DIR = PREPARED_DIR / "ground_truth"
EVENTS_CSV = GT_DIR / "events.csv"
RUN_GT_CSV = GT_DIR / "run_gt.csv"

NS = 1_000_000_000

# capture_start und capture_end markieren die Aufnahme, sind aber keine
# Ereignisse im Sinne der Klassifikation.
NON_EVENTS = {"capture_start", "capture_end"}

# Aktionsarten, die im Datensatz vorkommen. Feste Listen, damit die Spalten
# des Run-Berichts stabil bleiben und ein neuer, unbekannter Wert auffällt.
#
# Die Unterscheidung ist wichtig:
#   SENSOR_EVENTS   sind die zu klassifizierenden Ereignisse.
#   CONTEXT_MARKERS markieren den Zustandswechsel eines Störfaktors - in
#                   B-SESSION das Öffnen und Schließen der App. Dort wurde
#                   kein Sensor ausgelöst; die Marker trennen die Abschnitte
#                   der Aufnahme und sind niemals eine Klasse.
SENSOR_EVENTS = ["window_open", "window_close", "motion", "shock"]
CONTEXT_MARKERS = ["app_open", "app_close"]
ACTIONS = SENSOR_EVENTS + CONTEXT_MARKERS


def action_kind(action: str) -> str:
    if action in SENSOR_EVENTS:
        return "sensor_event"
    if action in CONTEXT_MARKERS:
        return "context_marker"
    return "unknown"


# ---------------------------------------------------------------------------
# Schritt 1: Gültigkeitsfenster aus dem Run-Index
# ---------------------------------------------------------------------------

def load_windows() -> dict:
    """(condition, run) -> (valid_from_ns, valid_to_ns) für auswertbare Runs."""
    windows = {}
    with RUN_INDEX_CSV.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if str(row["usable"]).strip().lower() != "true":
                continue
            windows[(row["condition"], row["run"])] = (
                int(row["valid_from_ns"]), int(row["valid_to_ns"])
            )
    return windows


# ---------------------------------------------------------------------------
# Schritt 2: Labels einlesen
# ---------------------------------------------------------------------------

def read_labels(path: Path) -> list[dict]:
    """Eine labels.csv einlesen.

    Es gibt zwei Formate im Datensatz: die kurzen Baselines haben nur
    (action, epoch), die neueren Aufnahmen zusätzlich (id, run, trial, config).
    Fehlende Spalten werden als leer behandelt.
    """
    with path.open(encoding="utf-8") as fh:
        return [
            {"action": row.get("action", ""),
             "epoch": row.get("epoch", ""),
             "trial": row.get("trial", "")}
            for row in csv.DictReader(fh)
        ]


def to_ns(epoch_text: str) -> int:
    """Epoch-Sekunden als Text -> ganzzahlige Nanosekunden (siehe K2)."""
    return int(Decimal(epoch_text) * NS)


def utc_text(ns: int) -> str:
    return datetime.fromtimestamp(ns / NS, tz=timezone.utc).isoformat(
        timespec="milliseconds"
    )


# ---------------------------------------------------------------------------
# Schritt 3: Ereignisse gegen das Fenster prüfen
# ---------------------------------------------------------------------------

def build(windows: dict) -> tuple[list[dict], list[dict], set]:
    events, runs = [], []
    unknown_actions = set()

    for labels_path in sorted(DATASET_ROOT.glob("*/*/*/labels.csv")):
        run_dir = labels_path.parent
        group = run_dir.parent.parent.name
        condition = run_dir.parent.name
        run = run_dir.name
        key = (condition, run)

        window = windows.get(key)
        counts = collections.Counter()
        margins = []
        outside = 0

        for row in read_labels(labels_path):
            action = row["action"]
            if action in NON_EVENTS or not row["epoch"]:
                continue
            if action not in ACTIONS:
                unknown_actions.add(action)

            epoch_ns = to_ns(row["epoch"])
            counts[action] += 1
            ## kind: sensor event oder context_marker wenn app püen / close
            record = {
                "group": group, "condition": condition, "run": run,
                "trial": row["trial"], "action": action,
                "kind": action_kind(action),
                "epoch_ns": epoch_ns, "epoch_utc": utc_text(epoch_ns),
            }

            if window is None:
                record.update({"in_valid_window": "", "margin_start_s": "",
                               "margin_end_s": ""})
            else:
                valid_from, valid_to = window
                margin_start = (epoch_ns - valid_from) / NS
                margin_end = (valid_to - epoch_ns) / NS
                inside = margin_start >= 0 and margin_end >= 0
                if not inside:
                    outside += 1
                margins.append(min(margin_start, margin_end))
                record.update({
                    "in_valid_window": inside,
                    "margin_start_s": round(margin_start, 3),
                    "margin_end_s": round(margin_end, 3),
                })

            events.append(record)

        runs.append({
            "condition": condition, "run": run,
            "has_labels": True,
            # Die Long-Poll-Mitschnitte sind eine zweite, unabhängige
            # Ground-Truth-Quelle. Sie fehlen in den A- und C-Bedingungen,
            # weil dort kein lokaler API-Client lief.
            "has_longpoll_gt": bool(list(run_dir.glob("longpoll_events*.jsonl"))),
            # Getrennt zählen: nur n_sensor_events ist die Zahl, mit der
            # später gerechnet und die in der Arbeit berichtet wird.
            "n_sensor_events": sum(counts[a] for a in SENSOR_EVENTS),
            "n_context_markers": sum(counts[a] for a in CONTEXT_MARKERS),
            **{f"n_{a}": counts.get(a, 0) for a in ACTIONS},
            "n_outside_window": outside,
            # Kleinster Abstand eines Ereignisses zu einem Fensterrand.
            # Kleine Werte sind eine Warnung für die Fensterbildung (K13).
            "min_margin_s": round(min(margins), 3) if margins else "",
        })

    return events, runs, unknown_actions


EVENT_COLUMNS = ["group", "condition", "run", "trial", "action", "kind",
                 "epoch_ns", "epoch_utc", "in_valid_window",
                 "margin_start_s", "margin_end_s"]

RUN_COLUMNS = (["condition", "run", "has_labels", "has_longpoll_gt",
                "n_sensor_events", "n_context_markers"]
               + [f"n_{a}" for a in ACTIONS]
               + ["n_outside_window", "min_margin_s"])


def write_csv(path: Path, columns: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    validate_paths()
    ensure_dirs()

    if not RUN_INDEX_CSV.is_file():
        raise SystemExit(f"Run-Index fehlt: {RUN_INDEX_CSV}\n"
                         "Erst prepare/build_run_index.py ausführen.")

    windows = load_windows()
    events, runs, unknown = build(windows)

    write_csv(EVENTS_CSV, EVENT_COLUMNS, events)
    write_csv(RUN_GT_CSV, RUN_COLUMNS, runs)

    outside = sum(r["n_outside_window"] for r in runs)
    with_gt = sum(1 for r in runs if r["has_longpoll_gt"])
    n_sensor = sum(r["n_sensor_events"] for r in runs)
    n_marker = sum(r["n_context_markers"] for r in runs)

    print(f"{n_sensor} Sensorereignisse und {n_marker} Kontextmarker "
          f"in {len(runs)} Runs")
    print(f"ausserhalb des Gültigkeitsfensters: {outside}")
    print(f"Runs mit Long-Poll-Ground-Truth   : {with_gt} von {len(runs)}")
    print(f"geschrieben: {EVENTS_CSV}")
    print(f"geschrieben: {RUN_GT_CSV}")

    if unknown:
        print(f"\nWARNUNG unbekannte Aktionsarten: {sorted(unknown)}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
