#!/usr/bin/env python3
"""Pruefungen zur Subsection "Gemeinsames Gueltigkeitsfenster" (Schritt 2a).

Liest pipeline_output/prepared/run_index.csv, capture_meta.csv (Schritt 0) und
die extrahierten Paket-CSVs (Schritt 1); schreibt nichts. Jede Behauptung des
Thesis-Abschnitts ist eine eigene Pruefung mit OK/FEHLT; bei mindestens
einer Abweichung endet das Skript mit Exit-Code 1.

    1  Tabelle je Run (Verlust Anfang/Ende/Anteil), nur Information
    2  Kennzahlen: Verlust, Zigbee-Zeit ausserhalb des Fensters, Versatz,
       Zigbee-Framerate (Quelle der Zahlen im Text; Makros \\Verlust*)
    3  Konsistenz loss_start + loss_end == eth_duration - valid_duration
    4  Grenzen gegen die Quellen: eth/zigbee_first/last_ns im Run-Index sind
       exakt Minimum und Maximum von frame_time_epoch der extrahierten CSV
       (die Fensterbestimmung nimmt erste/letzte Zeile, ohne zu sortieren);
       Paketzahl und Dauer je Datei stimmen mit capinfos (capture_meta.csv)
    5  jeder Run hat beide Kanaele und ein nicht leeres Fenster (usable),
       und das Fenster ist max(erste) .. min(letzte)

Aufruf aus 02_BL_events/:
    python analysis_pipeline/prepare/helper_run_index.py
"""

from __future__ import annotations

import csv
import statistics
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils.configs import (CAPTURE_META_CSV, EXTRACTED_ETH_DIR, EXTRACTED_ZIGBEE_DIR,
                           PREPARED_DIR)

RUN_INDEX_CSV = PREPARED_DIR / "run_index.csv"
NS = 10 ** 9
DAUER_TOLERANZ_S = 1e-6   # run_index rundet Dauern auf 6 Nachkommastellen

fehler = 0


def pruefe(bedingung: bool, text: str, detail: str = "") -> None:
    global fehler
    if bedingung:
        print(f"  OK    {text}")
    else:
        fehler += 1
        print(f"  FEHLT {text}" + (f"  -> {detail}" if detail else ""))


def _kopf(nr: int, text: str) -> None:
    print(f"\n=== [{nr}] {text} " + "=" * max(1, 60 - len(text)))


def load_runs() -> list[dict]:
    """Run-Index einlesen und die Zahlenspalten typisieren."""
    numeric = ("eth_duration_s", "zigbee_duration_s", "valid_duration_s",
               "start_offset_s", "end_offset_s",
               "loss_start_s", "loss_end_s", "loss_total_s")
    integer = ("eth_packets", "zigbee_packets", "eth_first_ns", "eth_last_ns",
               "zigbee_first_ns", "zigbee_last_ns", "valid_from_ns", "valid_to_ns")
    boolean = ("usable", "zigbee_starts_later", "zigbee_ends_earlier")

    rows = []
    with RUN_INDEX_CSV.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            for key in boolean:
                row[key] = str(row.get(key, "")).strip().lower() == "true"
            if row["usable"]:
                for key in numeric:
                    row[key] = float(row[key])
                for key in integer:
                    row[key] = int(row[key])
            rows.append(row)
    return rows


def per_run_table(runs: list[dict]) -> None:
    _kopf(1, "Verlust je Run")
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
    _kopf(2, "Kennzahlen (Quelle der Zahlen im Text)")
    usable = [r for r in runs if r["usable"]]
    losses = [r["loss_total_s"] for r in usable]
    shares = [100 * r["loss_total_s"] / r["eth_duration_s"] for r in usable]
    worst = max(usable, key=lambda r: r["loss_total_s"])
    worst_share = max(usable, key=lambda r: r["loss_total_s"] / r["eth_duration_s"])
    zero = [r for r in usable if r["loss_total_s"] == 0]
    zb_out = [r["zigbee_duration_s"] - r["valid_duration_s"] for r in usable]
    zb_rate = [r["zigbee_packets"] / r["zigbee_duration_s"] for r in usable]

    print(f"  Runs: {len(usable)} auswertbar, {len(runs) - len(usable)} nicht auswertbar")
    print(f"  Verlust (ETH0-Zeit ausserhalb des Fensters): min {min(losses):.2f} s | "
          f"max {max(losses):.2f} s ({worst['condition']}/{worst['run']}) | "
          f"Median {statistics.median(losses):.2f} s   -> \\VerlustMax, \\VerlustMedian")
    print(f"  Verlust als Anteil der ETH0-Dauer je Run: Median {statistics.median(shares):.2f} % | "
          f"max {max(shares):.2f} % ({worst_share['condition']}/{worst_share['run']})"
          f"   -> \\VerlustAnteilMedian, \\VerlustAnteilMax")
    gesamt_eth = sum(r["eth_duration_s"] for r in usable)
    print(f"  Verlust ueber alle Runs: {sum(losses):.0f} s von {gesamt_eth:.0f} s = "
          f"{100 * sum(losses) / gesamt_eth:.3f} %   -> \\VerlustAnteilGesamt (2 Nachkommastellen) "
          f"(Pakete: siehe helper_prepared_packets.py, Beschnitt)")
    print(f"  Runs ohne Verlust: {len(zero)}   -> \\NRunsOhneVerlust"
          + (f"  ({', '.join(r['condition'] + '/' + r['run'] for r in zero)})" if zero else ""))
    print(f"  Zigbee-Zeit ausserhalb des Fensters: max {max(zb_out):.2f} s | "
          f"Median {statistics.median(zb_out):.2f} s   -> \\VerlustZigbeeMax, \\VerlustZigbeeMedian")
    print(f"  Zigbee beginnt spaeter: {sum(1 for r in usable if r['zigbee_starts_later'])} von {len(usable)}; "
          f"endet frueher: {sum(1 for r in usable if r['zigbee_ends_earlier'])} von {len(usable)}")
    print(f"  Versatz Start: {min(r['start_offset_s'] for r in usable):+.2f} bis "
          f"{max(r['start_offset_s'] for r in usable):+.2f} s; "
          f"Ende: {min(r['end_offset_s'] for r in usable):+.2f} bis "
          f"{max(r['end_offset_s'] for r in usable):+.2f} s")
    print(f"  Zigbee-Framerate je Run: Median {statistics.median(zb_rate):.2f} Frames/s "
          f"(min {min(zb_rate):.2f}, max {max(zb_rate):.2f})")


def consistency(runs: list[dict]) -> None:
    _kopf(3, "Konsistenz Verlust")
    bad = []
    for r in runs:
        if not r["usable"]:
            continue
        expected = r["eth_duration_s"] - r["valid_duration_s"]
        # Toleranz 1e-5: alle Spalten sind auf sechs Nachkommastellen gerundet;
        # drei unabhaengige Rundungen koennen sich um wenige 1e-6 unterscheiden.
        if abs((r["loss_start_s"] + r["loss_end_s"]) - expected) >= 1e-5:
            bad.append(f"{r['condition']}/{r['run']}")
    pruefe(not bad, "loss_start + loss_end == eth_duration - valid_duration fuer alle Runs", str(bad[:3]))


def _grenzen_der_csv(pfad: Path) -> tuple[int, int, int, int, int]:
    """(erste, letzte, min, max) als ns und Zeilenzahl, ohne zu sortieren."""
    erste = letzte = kleinste = groesste = None
    n = 0
    with pfad.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            t = int(Decimal(row["frame_time_epoch"]) * NS)
            n += 1
            if erste is None:
                erste = kleinste = groesste = t
            letzte = t
            kleinste = min(kleinste, t)
            groesste = max(groesste, t)
    return erste, letzte, kleinste, groesste, n


def grenzen_gegen_quellen(runs: list[dict]) -> None:
    _kopf(4, "Grenzen gegen extrahierte CSVs und capinfos")
    meta = {}
    with CAPTURE_META_CSV.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row["source_file"]:
                meta[(row["condition"], row["run"], row["channel"])] = row

    nicht_extrem, nicht_index, nicht_capinfos, fehlend = [], [], [], []
    n_dateien = 0
    for r in runs:
        if not r["usable"]:
            continue
        for kanal, base, praefix in (("ETH0", EXTRACTED_ETH_DIR, "eth"),
                                     ("ZIGBEE", EXTRACTED_ZIGBEE_DIR, "zigbee")):
            treffer = sorted((base / r["condition"] / r["run"]).glob("*.csv"))
            if len(treffer) != 1:
                fehlend.append(f"{r['condition']}/{r['run']}/{kanal}")
                continue
            erste, letzte, kleinste, groesste, n = _grenzen_der_csv(treffer[0])
            n_dateien += 1
            label = f"{r['condition']}/{r['run']}/{kanal}"
            if (erste, letzte) != (kleinste, groesste):
                nicht_extrem.append(label)
            if (erste, letzte) != (r[f"{praefix}_first_ns"], r[f"{praefix}_last_ns"]):
                nicht_index.append(label)
            m = meta.get((r["condition"], r["run"], kanal))
            if m is None or int(m["packet_count"]) != n or n != r[f"{praefix}_packets"] \
                    or abs(float(m["duration_s"]) - (letzte - erste) / NS) > DAUER_TOLERANZ_S:
                nicht_capinfos.append(label)

    print(f"  INFO  {n_dateien} extrahierte Dateien gelesen")
    pruefe(not fehlend, "zu jedem auswertbaren Run genau eine ETH0- und eine Zigbee-CSV", str(fehlend[:3]))
    pruefe(not nicht_extrem,
           "erste/letzte Zeile jeder CSV = Minimum/Maximum der Zeitstempel (Annahme der Fensterbestimmung)",
           str(nicht_extrem[:3]))
    pruefe(not nicht_index, "eth/zigbee_first/last_ns im Run-Index = erste/letzte Zeile der CSV (ns-genau)",
           str(nicht_index[:3]))
    pruefe(not nicht_capinfos,
           "Paketzahl und Dauer je Datei = capinfos (capture_meta.csv, Dauer +-1e-6 s)",
           str(nicht_capinfos[:3]))


def fenster_regel(runs: list[dict]) -> None:
    _kopf(5, "Fensterregel und Auswertbarkeit")
    usable = [r for r in runs if r["usable"]]
    falsch = [f"{r['condition']}/{r['run']}" for r in usable
              if r["valid_from_ns"] != max(r["eth_first_ns"], r["zigbee_first_ns"])
              or r["valid_to_ns"] != min(r["eth_last_ns"], r["zigbee_last_ns"])]
    leer = [f"{r['condition']}/{r['run']}" for r in usable if r["valid_to_ns"] <= r["valid_from_ns"]]
    pruefe(not falsch, "valid_from = max(erste), valid_to = min(letzte) fuer alle Runs", str(falsch[:3]))
    pruefe(not leer, "kein leeres Fenster", str(leer[:3]))
    nicht = [f"{r['condition']}/{r['run']} ({r['note']})" for r in runs if not r["usable"]]
    print(f"  INFO  nicht auswertbar: {nicht if nicht else 'keine'}")


def main() -> int:
    runs = load_runs()
    per_run_table(runs)
    summary(runs)
    consistency(runs)
    grenzen_gegen_quellen(runs)
    fenster_regel(runs)
    print()
    if fehler:
        print(f"{fehler} Abweichungen -- nicht weitermachen, bevor sie geklaert sind.")
        return 1
    print("Alle Pruefungen bestanden.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
