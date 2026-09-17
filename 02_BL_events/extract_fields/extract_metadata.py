#!/usr/bin/env python3

"""Erfasst Metadaten aller PCAP/PCAPNG-Dateien des Datensatzes.

capture_meta.csv wird bei jedem Lauf VOLLSTÄNDIG NEU geschrieben.

Früher wurde angehängt (mit auskommentierter Überspring-Logik), wodurch ein
zweiter Lauf alle Zeilen verdoppelte und die Datei vorher von Hand gelöscht
werden musste (Audit P2-1). Neu schreiben ist bei 90 Dateien billig und
macht den Schritt idempotent.
"""

from __future__ import annotations

import csv
import subprocess
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from utils.configs import (
    DATASET_ROOT,
    CAPTURE_META_CSV,
    ensure_dirs,
    validate_paths,
)
from utils.utils import identify_capture, tool_version

from datetime import datetime, timezone

# ---------------------------------------------------------------------------
# capinfos-Spaltenname -> Name in capture_meta.csv
# ---------------------------------------------------------------------------

KEEP = {
    "File type": "file_type",
    "File encapsulation": "encapsulation",
    "File time precision": "time_precision",
    "Packet size limit": "snaplen",
    "Number of packets": "packet_count",
    "File size (bytes)": "file_size",
    "Capture duration (seconds)": "duration_s",
    "Start time": "start_time_local",
    "End time": "end_time_local",
    "SHA256": "sha256",
    "Strict time order": "strict_time_order",
    "Capture oper-sys": "capture_os",
    "Capture application": "capture_application",
}


COLUMNS = [
    "group",
    "condition",
    "run",
    "channel",
    "source_file",
    *KEEP.values(),
    "capinfos_version",
    "extracted_at",
]


# Einmal beim Start ermitteln und an jede Zeile hängen.
CAPINFOS_VERSION = tool_version("capinfos")
EXTRACTED_AT = datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------------------------------------------------------------------------
# capinfos
# ---------------------------------------------------------------------------

def read_meta(pcap: Path) -> dict:
    """Liest Metadaten einer Capture-Datei mit capinfos."""

    result = subprocess.run(
        ["capinfos", "-T", "-m", "-Q", "-K", "-P", str(pcap)],
        capture_output=True,
        text=True,
        check=True,
    )

    raw = next(csv.DictReader(result.stdout.splitlines()))

    # Schritt 1: umbenennen. Ab hier heißen die Schlüssel wie in capture_meta.csv.
    meta = {target: raw.get(source, "") for source, target in KEEP.items()}

    # Schritt 2: normalisieren. capinfos formatiert Zahlen in der Locale des
    # Systems - auf deutschem Windows also mit Dezimalkomma ("896,079418721").
    # Die CSV soll unabhängig vom Rechner denselben Inhalt haben.
    for key in ("duration_s", "start_time_local", "end_time_local"):
        meta[key] = meta[key].replace(",", ".")

    # Schritt 3: typisieren, damit Fehler hier auffallen und nicht erst später.
    meta["packet_count"] = int(meta["packet_count"])
    meta["file_size"] = int(meta["file_size"])
    meta["duration_s"] = float(meta["duration_s"])

    return meta


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:

    # Konfiguration prüfen
    validate_paths()

    # Ausgabeordner erzeugen
    ensure_dirs()

    # Alle .pcap und .pcapng finden.
    # Der tatsächliche interne Dateityp wird von capinfos erkannt.
    captures = sorted(
        p
        for p in DATASET_ROOT.rglob("*")
        if (
            p.is_file()
            and p.suffix.lower() in {".pcap", ".pcapng"}
        )
    )

    # Immer komplett neu schreiben: idempotent, keine Dubletten möglich.
    with CAPTURE_META_CSV.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=COLUMNS,
        )
        writer.writeheader()

        for pcap in captures:

            source_file = (
                pcap
                .relative_to(DATASET_ROOT)
                .as_posix()
            )

            row = identify_capture(pcap)
            row.update(read_meta(pcap))
            row.update(capinfos_version=CAPINFOS_VERSION)
            row.update(extracted_at=EXTRACTED_AT)
            writer.writerow(row)

            print(f"[ADD]  {source_file}")

    print(f"\n{len(captures)} Dateien -> {CAPTURE_META_CSV}")


if __name__ == "__main__":
    main()