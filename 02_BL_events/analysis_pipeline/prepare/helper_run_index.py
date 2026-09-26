#!/usr/bin/env python3
"""Auswertung des Run-Index (Stufe 2, Teil A).

Liest ausschliesslich pipeline_output/prepared/run_index.csv und wertet aus,
wie stark sich die Zeitabdeckung der beiden Kanaele je Run unterscheidet.
Schreibt nichts.
"""

from __future__ import annotations

import csv
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils.configs import PREPARED_DIR

RUN_INDEX_CSV = PREPARED_DIR / "run_index.csv"


def load_runs() -> list[dict]:
    """Run-Index einlesen und die Zahlenspalten typisieren."""
    numeric = ("eth_duration_s", "zigbee_duration_s", "valid_duration_s",
               "start_offset_s", "end_offset_s",
               "loss_start_s", "loss_end_s", "loss_total_s")
    boolean = ("usable", "zigbee_starts_later", "zigbee_ends_earlier")

    rows = []
    with RUN_INDEX_CSV.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            for key in boolean:
                row[key] = str(row.get(key, "")).strip().lower() == "true"
            if row["usable"]:
                for key in numeric:
                    row[key] = float(row[key])
            rows.append(row)
    return rows


def per_run_table(runs: list[dict]) -> None:
    """Verlust je Run, aufgeschluesselt nach Anfang und Ende."""
    print(f"{'Bedingung':<12}{'Run':<8}{'ETH-Dauer':>10}{'gemeinsam':>11}"
          f"{'Verlust':>9}{'Start':>8}{'Ende':>8}{'Anteil':>9}")
    for r in runs:
        if not r["usable"]:
            print(f"{r['condition']:<12}{r['run']:<8}  nicht auswertbar: {r['note']}")
            continue
        share = 100 * r["loss_total_s"] / r["eth_duration_s"]
        print(f"{r['condition']:<12}{r['run']:<8}{r['eth_duration_s']:>10.1f}"
              f"{r['valid_duration_s']:>11.1f}{r['loss_total_s']:>9.2f}"
              f"{r['loss_start_s']:>8.2f}{r['loss_end_s']:>8.2f}{share:>8.2f}%")


def summary(runs: list[dict]) -> None:
    usable = [r for r in runs if r["usable"]]
    losses = [r["loss_total_s"] for r in usable]
    shares = [100 * r["loss_total_s"] / r["eth_duration_s"] for r in usable]
    worst = max(usable, key=lambda r: r["loss_total_s"])
    worst_share = max(usable, key=lambda r: r["loss_total_s"] / r["eth_duration_s"])
    zero = [r for r in usable if r["loss_total_s"] == 0]

    print(f"\nRuns: {len(usable)} auswertbar, {len(runs) - len(usable)} nicht auswertbar")
    print(f"Verlust gesamt : min {min(losses):.2f} s | max {max(losses):.2f} s "
          f"({worst['condition']}/{worst['run']}) | Median {statistics.median(losses):.2f} s")
    print(f"Groesster Anteil an der Runlaenge: {max(shares):.2f} % "
          f"({worst_share['condition']}/{worst_share['run']})")
    print(f"Runs ohne Verlust     : {len(zero)}"
          + (f"  ({', '.join(r['condition'] + '/' + r['run'] for r in zero)})" if zero else ""))
    print(f"Zigbee beginnt spaeter: {sum(1 for r in usable if r['zigbee_starts_later'])} von {len(usable)}")
    print(f"Zigbee endet frueher  : {sum(1 for r in usable if r['zigbee_ends_earlier'])} von {len(usable)}")
    print(f"Versatz Start: {min(r['start_offset_s'] for r in usable):+.2f} bis "
          f"{max(r['start_offset_s'] for r in usable):+.2f} s")
    print(f"Versatz Ende : {min(r['end_offset_s'] for r in usable):+.2f} bis "
          f"{max(r['end_offset_s'] for r in usable):+.2f} s")


def consistency(runs: list[dict]) -> None:
    """Identitaet pruefen: die beiden Teilverluste muessen den Gesamtverlust
    ergeben. Faengt Verwechslungen von Versatz und Verlust ab."""
    ok = bad = 0
    for r in runs:
        if not r["usable"]:
            continue
        expected = r["eth_duration_s"] - r["valid_duration_s"]
        # Toleranz 1e-5: alle Spalten sind in der CSV auf sechs Nachkommastellen
        # gerundet, drei unabhaengige Rundungen koennen sich um wenige 1e-6
        # unterscheiden. Ein echter Fehler waere um Groessenordnungen groesser.
        if abs((r["loss_start_s"] + r["loss_end_s"]) - expected) < 1e-5:
            ok += 1
        else:
            bad += 1
            print(f"  ABWEICHUNG {r['condition']}/{r['run']}: "
                  f"{r['loss_start_s']} + {r['loss_end_s']} != {expected:.6f}")
    print(f"\nKonsistenz loss_start + loss_end == eth_duration - valid_duration: "
          f"{ok}/{ok + bad} OK")


def main() -> int:
    runs = load_runs()
    per_run_table(runs)
    summary(runs)
    consistency(runs)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
