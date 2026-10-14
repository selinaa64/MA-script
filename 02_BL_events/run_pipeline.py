#!/usr/bin/env python3
"""Fuehrt die Pipeline-Schritte nacheinander aus.

Reihenfolge wie im README. Bricht beim ersten Schritt ab, der mit einem
Fehlercode endet - die folgenden Schritte wuerden sonst auf veralteten oder
halben Daten weiterrechnen.

Aufruf (aus 02_BL_events/):
    python run_pipeline.py                 alle Schritte
    python run_pipeline.py --ab 3a         ab Schritt 3a (z. B. nach neuen Labels)
    python run_pipeline.py --pruefen       danach alle Helper und Tests
    python run_pipeline.py --nur-pruefen   nur Helper und Tests
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent

SCHRITTE = [
    ("0",   "extract_fields/extract_metadata.py",    "capture_meta.csv"),
    ("1",   "extract_fields/extract_packets.py",     "Paket-CSVs (Profil 'angreifer')"),
    ("2a",  "prepare/build_run_index.py",            "Gueltigkeitsfenster"),
    ("2b",  "prepare/build_prepared_packets.py",     "sortieren, beschneiden, indizieren"),
    ("3a",  "prepare/build_ground_truth.py",         "manuelle Labels"),
    ("3b",  "prepare/build_api_ground_truth.py",     "Long-Poll-Referenz"),
    ("3b'", "prepare/build_zigbee_ground_truth.py",  "Zigbee-Referenz (Profil 'zigbee_gt')"),
    ("3c",  "prepare/build_eval_reference.py",       "Bewertungsreferenz"),
    ("3d",  "prepare/build_busy_intervals.py",       "Sperrintervalle"),
    ("4a",  "analysis_pipeline/analyze_traffic.py",  "Verkehrskennzahlen"),
]

PRUEFUNGEN = [
    "analysis_pipeline/extract_metadata/check_capture_meta.py",
    "analysis_pipeline/extract_metadata/helper_analysis.py",
    "analysis_pipeline/extract_fields/helper.py",
    "analysis_pipeline/prepare/helper_run_index.py",
    "analysis_pipeline/prepare/helper_prepared_packets.py",
    "analysis_pipeline/prepare/helper_ground_truth.py",
    "analysis_pipeline/prepare/helper_zigbee_ground_truth.py",
    "analysis_pipeline/prepare/helper_eval_reference.py",
    "analysis_pipeline/prepare/helper_busy_intervals.py",
    "analysis_pipeline/helper_clock_drift.py",
    "tests/test_invarianten.py",
]


def ausfuehren(skript: str, titel: str) -> bool:
    print(f"\n{'=' * 70}\n{titel}\n   python {skript}\n{'=' * 70}", flush=True)
    start = time.time()
    code = subprocess.run([sys.executable, skript], cwd=ROOT).returncode
    dauer = time.time() - start
    print(f"--> {'OK' if code == 0 else f'FEHLER (Exit {code})'}  nach {dauer:.0f} s",
          flush=True)
    return code == 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ab", metavar="SCHRITT",
                    help="ab diesem Schritt starten: " + ", ".join(s for s, _, _ in SCHRITTE))
    ap.add_argument("--pruefen", action="store_true", help="danach Helper und Tests")
    ap.add_argument("--nur-pruefen", action="store_true", help="nur Helper und Tests")
    args = ap.parse_args()

    schritte = [] if args.nur_pruefen else SCHRITTE
    if args.ab:
        namen = [s for s, _, _ in SCHRITTE]
        if args.ab not in namen:
            ap.error(f"unbekannter Schritt {args.ab!r}, erlaubt: {', '.join(namen)}")
        schritte = SCHRITTE[namen.index(args.ab):]

    gesamt = time.time()
    for nr, skript, text in schritte:
        if not ausfuehren(skript, f"Schritt {nr}: {text}"):
            print(f"\nAbbruch in Schritt {nr}. Spaetere Schritte wurden nicht ausgefuehrt.")
            return 1

    fehlgeschlagen = []
    if args.pruefen or args.nur_pruefen:
        # Pruefungen laufen alle durch, auch wenn eine scheitert - man will
        # sehen, WELCHE rot sind.
        for skript in PRUEFUNGEN:
            if not ausfuehren(skript, f"Pruefung: {Path(skript).stem}"):
                fehlgeschlagen.append(skript)

    print(f"\n{'=' * 70}")
    print(f"{len(schritte)} Schritte ausgefuehrt in {time.time() - gesamt:.0f} s")
    if fehlgeschlagen:
        print("Fehlgeschlagene Pruefungen:")
        for s in fehlgeschlagen:
            print(f"   - {s}")
        return 1
    if args.pruefen or args.nur_pruefen:
        print("Alle Pruefungen bestanden.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
