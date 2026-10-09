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
import struct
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
# capture_application beschreibt die Aufnahme (im pcapng gespeichert, vom Capture-Host geschrieben)
# capinfos_version beschreibt die Auswertung (zur Laufzeit von Stufe 0 ermittelt).
KEEP = {
    # Dateiformat und Interpretation
    "File type": "file_type",
    "File encapsulation": "encapsulation",
    "File time precision": "time_precision",
    "Packet size limit": "snaplen",

    # Umfang der Aufnahme
    "Number of packets": "packet_count",
    "File size (bytes)": "file_size",
    "Capture duration (seconds)": "duration_s",

    # Zeitliche Einordnung
    "Start time": "start_time_local",
    "End time": "end_time_local",
    "Strict time order": "strict_time_order",

    # Integrität und Reproduzierbarkeit
    "SHA256": "sha256",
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
    # Snaplen aus dem pcapng-Interface-Description-Block. capinfos meldet in
    # der Spalte `snaplen` nur das Dateikopf-Feld, das es im pcapng-Format
    # nicht gibt ("(not set)"); der tatsaechlich wirksame Wert steht je
    # Schnittstelle im IDB (Wireshark zeigt ihn unter den Eigenschaften der
    # Aufzeichnungsdatei). Fuer klassische pcap-Dateien bleibt die Spalte
    # leer, dort gilt das Dateikopf-Feld in `snaplen`.
    "snaplen_interface",
    "capinfos_version",
    "extracted_at",
]


def idb_snaplen(pcap: Path) -> str:
    """SnapLen des ersten Interface-Description-Blocks einer pcapng-Datei.

    Laeuft die Blockstruktur vom Section Header Block aus ab (Byteorder aus
    der Byte-Order-Magic). Fuer klassische pcap-Dateien (Magic 0xA1B2C3D4
    bzw. Nanosekunden-Variante) wird "" zurueckgegeben - dort steht der
    Snaplen im Dateikopf und bereits in der Spalte `snaplen`.
    """
    with pcap.open("rb") as fh:
        kopf = fh.read(12)
        if len(kopf) < 12 or kopf[:4] != b"\x0a\x0d\x0d\x0a":
            return ""                                   # kein pcapng
        endian = "<" if kopf[8:12] == b"\x4d\x3c\x2b\x1a" else ">"
        shb_len = struct.unpack(endian + "I", kopf[4:8])[0]
        fh.seek(shb_len)
        while True:
            blockkopf = fh.read(8)
            if len(blockkopf) < 8:
                return ""
            blocktyp, blocklen = struct.unpack(endian + "II", blockkopf)
            if blocktyp == 0x00000001:                  # Interface Description
                body = fh.read(8)                       # LinkType, Reserved, SnapLen
                if len(body) < 8:
                    return ""
                return str(struct.unpack(endian + "I", body[4:8])[0])
            fh.seek(blocklen - 8, 1)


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

    # Einmal beim Start ermitteln und an jede Zeile hängen. Erst hier und
    # nicht beim Import, und vor dem Öffnen der CSV: ohne Version bleibt
    # die vorhandene capture_meta.csv unangetastet (wie in Stufe 1).
    capinfos_version = tool_version("capinfos")
    if not capinfos_version:
        raise SystemExit("capinfos-Version nicht ermittelbar ('capinfos -v'), Abbruch.")
    extracted_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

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

            # identify_capture liefert auch source_file (Pfad relativ zu dataset/).
            row = identify_capture(pcap)
            row.update(read_meta(pcap))
            row.update(snaplen_interface=idb_snaplen(pcap))
            row.update(capinfos_version=capinfos_version)
            row.update(extracted_at=extracted_at)
            writer.writerow(row)

            print(f"[ADD]  {row['source_file']}")

    print(f"\n{len(captures)} Dateien -> {CAPTURE_META_CSV}")


if __name__ == "__main__":
    main()