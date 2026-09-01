#!/usr/bin/env python3

"""Erfasst Metadaten aller PCAP/PCAPNG-Dateien des Datensatzes.

Neue Capture-Dateien werden an capture_meta.csv angehängt.
Bereits erfasste Dateien werden übersprungen.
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

import subprocess
from datetime import datetime, timezone

def tool_version(tool: str) -> str:
    """Erste Zeile von '<tool> -v'. Auf manchen Systemen schreibt der Aufruf
    zusätzlich Warnungen, deshalb gezielt die Zeile mit dem Werkzeugnamen."""
    try:
        out = subprocess.run([tool, "-v"], capture_output=True, text=True, timeout=5).stdout
        for line in out.splitlines():
            if line.lower().startswith(tool.lower()):
                return line.strip()
    except Exception as e:
        print(f"Warning: Could not get version of {tool}: {e}", file=sys.stderr)
    return ""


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
# Capture identifizieren
# ---------------------------------------------------------------------------

def identify_capture(pcap: Path) -> dict:
    """
    Bestimmt group, condition, run und channel.

    Beispiel:
        dataset/events/E-W-D/run02/E-W-D_run02_ETH0.pcap
    """

    rel = pcap.relative_to(DATASET_ROOT)

    if len(rel.parts) < 4:
        raise ValueError(
            f"Unerwartete Verzeichnisstruktur: {rel}"
        )

    group = rel.parts[0]
    condition = rel.parts[1]
    run = rel.parts[2]

    stem = pcap.stem.upper()

    if stem.endswith("_ETH0"):
        channel = "ETH0"

    elif stem.endswith("_ZIGBEE"):
        channel = "ZIGBEE"

    else:
        raise ValueError(
            f"Unbekannter Kanal: {pcap.name}"
        )

    return {
        "group": group,
        "condition": condition,
        "run": run,
        "channel": channel,
        "source_file": rel.as_posix(),
    }


# ---------------------------------------------------------------------------
# Bereits erfasste Captures
# ---------------------------------------------------------------------------

def load_existing() -> set[str]:
    """Lädt alle bereits in capture_meta.csv vorhandenen Dateien."""

    if not CAPTURE_META_CSV.exists():
        return set()

    with CAPTURE_META_CSV.open(
        "r",
        newline="",
        encoding="utf-8",
    ) as f:

        return {
            row["source_file"]
            for row in csv.DictReader(f)
        }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:

    # Konfiguration prüfen
    validate_paths()

    # Ausgabeordner erzeugen
    ensure_dirs()

    existing = load_existing()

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

    csv_exists = CAPTURE_META_CSV.exists()

    with CAPTURE_META_CSV.open(
        "a",
        newline="",
        encoding="utf-8",
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=COLUMNS,
        )

        if not csv_exists:
            writer.writeheader()

        for pcap in captures:

            source_file = (
                pcap
                .relative_to(DATASET_ROOT)
                .as_posix()
            )

            # # Bereits vorhanden
            # if source_file in existing:
            #     print(f"[SKIP] {source_file}")
            #     continue

            # Neue Aufnahme
            row = identify_capture(pcap)
            row.update(read_meta(pcap))
            row.update(capinfos_version=CAPINFOS_VERSION)
            row.update(extracted_at=EXTRACTED_AT)
            writer.writerow(row)

            existing.add(source_file)

            print(f"[ADD]  {source_file}")


if __name__ == "__main__":
    main()