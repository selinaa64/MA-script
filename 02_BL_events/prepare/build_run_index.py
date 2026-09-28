#!/usr/bin/env python3
"""Stufe 2, Teil A: Run-Index mit Gültigkeitsfenstern.

Für jeden Run wird aus den extrahierten Paketdaten bestimmt, welcher
Zeitbereich von BEIDEN Kanälen abgedeckt ist. ETH0 und Zigbee wurden von
getrennten Prozessen mitgeschnitten und starten bzw. enden nicht gleichzeitig;
nur der überlappende Bereich ist für Ereignis- und Nullverteilungsfenster
verwendbar (Konsequenzen K3 und K4).

Ausgabe: pipeline_output/prepared/run_index.csv, eine Zeile je Run.
"""

from __future__ import annotations

import collections
import csv
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import (
    EXTRACTED_ETH_DIR,
    EXTRACTED_ZIGBEE_DIR,
    PREPARED_DIR,
    ensure_dirs,
    validate_paths,
)

# Liegt bewusst hier und nicht in configs.py, solange nur dieses Skript sie
# benutzt. Sobald Stufe 3 sie ebenfalls braucht, gehört sie in die Config.
RUN_INDEX_CSV = PREPARED_DIR / "run_index.csv"

NS = 1_000_000_000


# ---------------------------------------------------------------------------
# Schritt 1: Grenzen je Datei
# ---------------------------------------------------------------------------

def to_ns(epoch_text: str) -> int:
    """Epoch-Sekunden als Text -> ganzzahlige Nanosekunden.

    Decimal statt float: die ETH0-Zeitstempel haben neun Nachkommastellen,
    float64 löst bei Werten um 1,79e9 nur noch rund 240 ns auf (2^-22 s, K2).
    """
    return int(Decimal(epoch_text) * NS)


def file_bounds(path: Path) -> dict:
    """Erster und letzter Zeitstempel sowie Paketzahl einer Paket-CSV.

    Die Datei wird komplett durchlaufen (gestreamt), weil die letzte Zeile
    nur so verlässlich zu bekommen ist. Es wird nicht sortiert - eventuelle
    Rücksprünge liegen im Mikrosekundenbereich und ändern erste und letzte
    Zeile nicht.
    """
    first = last = None
    count = 0
    with path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            value = to_ns(row["frame_time_epoch"])
            if first is None:
                first = value
            last = value
            count += 1
    if first is None:
        raise ValueError(f"Keine Datenzeilen in {path}")
    return {"first_ns": first, "last_ns": last, "packets": count}


def collect_bounds(base: Path) -> dict:
    """Grenzen aller Dateien eines Kanals, geschlüsselt nach (condition, run)."""
    out = {}
    for path in sorted(base.glob("*/*/*.csv")):
        condition, run = path.parts[-3], path.parts[-2]
        out[(condition, run)] = file_bounds(path)
    return out


# ---------------------------------------------------------------------------
# Schritt 2: Gültigkeitsfenster je Run
# ---------------------------------------------------------------------------

def utc_text(ns: int) -> str:
    """Nanosekunden -> lesbarer UTC-Zeitstempel. Nur zur Anzeige; gerechnet
    wird immer mit den ns-Werten."""
    return datetime.fromtimestamp(ns / NS, tz=timezone.utc).isoformat(
        timespec="milliseconds"
    )


def build_rows(eth: dict, zigbee: dict) -> list[dict]:
    rows = []
    for key in sorted(set(eth) | set(zigbee)):
        condition, run = key
        e, z = eth.get(key), zigbee.get(key)

        if e is None or z is None:
            # Ein Kanal fehlt - der Run ist nicht auswertbar, soll aber
            # sichtbar bleiben statt stillschweigend zu verschwinden.
            rows.append({
                "condition": condition, "run": run,
                "usable": False,
                "note": "ETH0 fehlt" if e is None else "Zigbee fehlt",
            })
            continue

        valid_from = max(e["first_ns"], z["first_ns"])
        valid_to = min(e["last_ns"], z["last_ns"])

        # Ueberlappen sich die Mitschnitte nicht, gibt es kein Fenster. Der
        # Run bleibt wie bei einem fehlenden Kanal sichtbar, gilt aber als
        # nicht auswertbar.
        if valid_to <= valid_from:
            rows.append({
                "condition": condition, "run": run,
                "usable": False,
                "note": "kein gemeinsamer Zeitbereich beider Kanaele",
                "eth_packets": e["packets"], "zigbee_packets": z["packets"],
                "eth_first_ns": e["first_ns"], "eth_last_ns": e["last_ns"],
                "zigbee_first_ns": z["first_ns"], "zigbee_last_ns": z["last_ns"],
            })
            continue

        # Versatz vorzeichenbehaftet: positiv = Zigbee spaeter als ETH0.
        start_offset = z["first_ns"] - e["first_ns"]
        end_offset = z["last_ns"] - e["last_ns"]

        # Verlust entsteht nur, wenn Zigbee SPAETER beginnt bzw. FRUEHER endet.
        # Beginnt Zigbee frueher, geht am Anfang nichts verloren - deshalb
        # max(0, ...) und nicht der Betrag des Versatzes.
        loss_start = max(0, start_offset)
        loss_end = max(0, -end_offset)

        rows.append({
            "condition": condition,
            "run": run,
            "usable": True,
            "note": "",

            "eth_packets": e["packets"],
            "zigbee_packets": z["packets"],

            "eth_first_ns": e["first_ns"], "eth_last_ns": e["last_ns"],
            "zigbee_first_ns": z["first_ns"], "zigbee_last_ns": z["last_ns"],

            "valid_from_ns": valid_from,
            "valid_to_ns": valid_to,
            "valid_from_utc": utc_text(valid_from),
            "valid_to_utc": utc_text(valid_to),

            "eth_duration_s": round((e["last_ns"] - e["first_ns"]) / NS, 6),
            "zigbee_duration_s": round((z["last_ns"] - z["first_ns"]) / NS, 6),
            "valid_duration_s": round((valid_to - valid_from) / NS, 6),

            # Versatz der beiden Mitschnitte, vorzeichenbehaftet.
            "start_offset_s": round(start_offset / NS, 6),
            "end_offset_s": round(end_offset / NS, 6),

            # Tatsaechlich verlorene Zeit. Es gilt:
            # loss_start_s + loss_end_s == eth_duration_s - valid_duration_s
            "loss_start_s": round(loss_start / NS, 6),
            "loss_end_s": round(loss_end / NS, 6),
            "loss_total_s": round((loss_start + loss_end) / NS, 6),

            "zigbee_starts_later": start_offset > 0,
            "zigbee_ends_earlier": end_offset < 0,
        })
    return rows


COLUMNS = [
    "condition", "run", "usable", "note",
    "eth_packets", "zigbee_packets",
    "eth_first_ns", "eth_last_ns", "zigbee_first_ns", "zigbee_last_ns",
    "valid_from_ns", "valid_to_ns", "valid_from_utc", "valid_to_utc",
    "eth_duration_s", "zigbee_duration_s", "valid_duration_s",
    "start_offset_s", "end_offset_s",
    "loss_start_s", "loss_end_s", "loss_total_s",
    "zigbee_starts_later", "zigbee_ends_earlier",
]


def main() -> int:
    validate_paths()
    ensure_dirs()

    eth = collect_bounds(EXTRACTED_ETH_DIR)
    zigbee = collect_bounds(EXTRACTED_ZIGBEE_DIR)
    rows = build_rows(eth, zigbee)

    RUN_INDEX_CSV.parent.mkdir(parents=True, exist_ok=True)
    with RUN_INDEX_CSV.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    usable = [r for r in rows if r["usable"]]
    print(f"{len(rows)} Runs, davon {len(usable)} auswertbar")
    print(f"geschrieben: {RUN_INDEX_CSV}")

    if usable:
        losses = [r["eth_duration_s"] - r["valid_duration_s"] for r in usable]
        print(f"\nVerlust an gemeinsamer Dauer: {min(losses):.1f}-{max(losses):.1f} s")
        print(f"Zigbee endet früher in "
              f"{sum(1 for r in usable if r['zigbee_ends_earlier'])} von {len(usable)} Runs")

    for row in rows:
        if not row["usable"]:
            print(f"NICHT AUSWERTBAR: {row['condition']}/{row['run']} - {row['note']}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
