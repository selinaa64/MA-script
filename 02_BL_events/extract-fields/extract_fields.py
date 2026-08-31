#!/usr/bin/env python3
"""Stufe 1: PCAP -> CSV (eine Zeile pro Paket, eine Spalte pro Feld).

ueber alle Aufnahmen unter dataset/ (baselines UND events) 
fuer Baseline und Event - behnadelt alle Aufnahmen identisch

Aufruf:
    python extract_fields.py --dataset ../dataset --out ../extracted
    python extract_fields.py --dataset ../dataset --out ../extracted --profile angreifer
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import struct
import subprocess
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Feldlisten: (Spaltenname in der CSV, tshark-Feldname)
# Nur Paketfelder! Datei-Eigenschaften stehen in FILE_META und werden nicht
# ueber -e abgefragt -- tshark bricht sonst ab ("Some fields aren't valid").
# ---------------------------------------------------------------------------

ETH0_FIELDS = [
    ("frame_number", "frame.number"),
    ("frame_time_epoch", "frame.time_epoch"),
    ("frame_len", "frame.len"),
    ("frame_cap_len", "frame.cap_len"),
    ("eth_src", "eth.src"),
    ("eth_dst", "eth.dst"),
    ("eth_type", "eth.type"),
    ("ip_src", "ip.src"),
    ("ip_dst", "ip.dst"),
    ("ip_proto", "ip.proto"),
    ("ip_len", "ip.len"),
    ("tcp_srcport", "tcp.srcport"),
    ("tcp_dstport", "tcp.dstport"),
    ("tcp_stream", "tcp.stream"),
    ("tcp_flags", "tcp.flags"),
    ("tcp_len", "tcp.len"),
    ("tcp_seq", "tcp.seq"),
    ("tcp_analysis_retransmission", "tcp.analysis.retransmission"),
    ("tls_record_content_type", "tls.record.content_type"),
    ("tls_record_opaque_type", "tls.record.opaque_type"),
    ("tls_record_length", "tls.record.length"),
    ("udp_srcport", "udp.srcport"),
    ("udp_dstport", "udp.dstport"),
    ("dns_qry_name", "dns.qry.name"),
]

ZIGBEE_FIELDS = [
    ("frame_number", "frame.number"),
    ("frame_time_epoch", "frame.time_epoch"),
    ("frame_len", "frame.len"),
    ("wpan_frame_length", "wpan.frame_length"),
    ("wpan_frame_type", "wpan.frame_type"),
    ("wpan_security", "wpan.security"),
    ("wpan_ack_request", "wpan.ack_request"),
    ("wpan_pending", "wpan.pending"),
    ("wpan_pan_id_compression", "wpan.pan_id_compression"),
    ("wpan_version", "wpan.version"),
    ("wpan_src_addr_mode", "wpan.src_addr_mode"),
    ("wpan_dst_addr_mode", "wpan.dst_addr_mode"),
    ("wpan_seq_no", "wpan.seq_no"),
    ("wpan_dst_pan", "wpan.dst_pan"),
    ("wpan_src16", "wpan.src16"),
    ("wpan_dst16", "wpan.dst16"),
    ("wpan_src64", "wpan.src64"),
    ("wpan_dst64", "wpan.dst64"),
    ("zbee_nwk_frame_type", "zbee_nwk.frame_type"),
    ("zbee_nwk_radius", "zbee_nwk.radius"),
    ("zbee_nwk_seqno", "zbee_nwk.seqno"),
    ("zbee_nwk_src", "zbee_nwk.src"),
    ("zbee_nwk_dst", "zbee_nwk.dst"),
    ("zbee_sec_counter", "zbee.sec.counter"),
    ("zbee_sec_src64", "zbee.sec.src64"),
    ("zbee_sec_key_id", "zbee.sec.key_id"),
]

# Magic Number -> (Byte-Reihenfolge für struct, Zehnerexponent der Zeitauflösung)
# Die 4 Bytes am Dateianfang verraten beim klassischen PCAP beides auf einmal:
# ob Längenfelder little- oder big-endian stehen, und ob die Zeitstempel
# Mikro- oder Nanosekunden sind. Ein anderes Feld dafür gibt es nicht.
MAGICS = {
    b"\xd4\xc3\xb2\xa1": ("<", 6),   # little endian, Mikrosekunden
    b"\x4d\x3c\xb2\xa1": ("<", 9),   # little endian, Nanosekunden
    b"\xa1\xb2\xc3\xd4": (">", 6),   # big endian,    Mikrosekunden
    b"\xa1\xb2\x3c\x4d": (">", 9),   # big endian,    Nanosekunden
}

def read_meta(pcap: Path) -> dict:
    """Container, Linktype, Zeitauflösung, Snaplen und Paketzahl einer Aufnahme.

    Liest nur den Dateikopf und die Blockstruktur, keine Paketinhalte.
    Bewusst ohne tshark, damit die Paketzahl später als Gegenprobe taugt.
    """
    with pcap.open("rb") as f:
        magic = f.read(4)   # reinschauen ...
        f.seek(0)           # ... und zurückspulen, beide Leser starten bei 0

        if magic == b"\x0a\x0d\x0d\x0a":
            return _read_pcapng(f)
        if magic in MAGICS:
            return _read_pcap(f, magic)
        raise ValueError(f"unbekanntes Dateiformat: {pcap.name}")

def _read_pcapng(f) -> dict:
    """PCAPNG ist eine Kette von Blöcken, jeder aufgebaut als:
    4 Byte Typ | 4 Byte Gesamtlänge | Inhalt | 4 Byte Gesamtlänge (Wiederholung)
    Die 12 Byte Rahmen sind in der Gesamtlänge enthalten.
    """
    meta = {"container": "pcapng", "linktype": None,
            "tsresol_exp": None, "snaplen": None, "packet_count": 0}

    while True:
        head = f.read(8)
        if len(head) < 8:          # kein vollständiger Blockkopf mehr -> Dateiende
            break
        block_type, block_len = struct.unpack("<II", head)
        body = f.read(block_len - 12)
        f.read(4)                  # abschließende Längenwiederholung überspringen

        if block_type == 1 and meta["linktype"] is None:   # Interface Description
            meta["linktype"] = struct.unpack("<H", body[0:2])[0]
            meta["snaplen"] = struct.unpack("<I", body[4:8])[0]
            meta["tsresol_exp"] = _find_tsresol(body[8:])
        elif block_type == 6:                              # Enhanced Packet = ein Paket
            meta["packet_count"] += 1

    return meta


def _find_tsresol(options: bytes) -> int:
    """Sucht in der Optionsliste des Interface-Blocks nach if_tsresol (Code 9).

    Jede Option: 2 Byte Code | 2 Byte Länge | Wert, auf ein Vielfaches
    von 4 Byte aufgefüllt. Code 0 beendet die Liste.
    Fehlt die Option, gilt laut Spezifikation 6 (Mikrosekunden).
    """
    off = 0
    while off + 4 <= len(options):
        code, length = struct.unpack("<HH", options[off:off + 4])
        if code == 0:
            break
        if code == 9:
            return options[off + 4]
        off += 4 + ((length + 3) // 4) * 4
    return 6


def _read_pcap(f, magic: bytes) -> dict:
    """Klassisches PCAP: 24 Byte Dateikopf, danach flach Paket für Paket.
    Jeder Paket-Record: 16 Byte Kopf (Zeit, gespeicherte Länge, Originallänge)
    gefolgt von den Paketdaten.
    """
    endian, tsresol_exp = MAGICS[magic]
    header = f.read(24)

    meta = {
        "container": "pcap",
        "snaplen": struct.unpack(endian + "I", header[16:20])[0],
        "linktype": struct.unpack(endian + "I", header[20:24])[0],
        "tsresol_exp": tsresol_exp,
        "packet_count": 0,
    }

    while True:
        record = f.read(16)
        if len(record) < 16:       # kein vollständiger Record-Kopf mehr -> Dateiende
            break
        caplen = struct.unpack(endian + "I", record[8:12])[0]
        f.seek(caplen, 1)          # Paketdaten überspringen (1 = relativ zur Position)
        meta["packet_count"] += 1

    return meta
def discover(dataset: Path):
    """Findet alle Aufnahmen und leitet die Herkunft aus dem Pfad ab."""
    for pcap in sorted(dataset.glob("*/*/*/*.pcap")):
        run_dir = pcap.parent
        yield {
            "group": run_dir.parent.parent.name,     # baselines | events
            "condition": run_dir.parent.name,        # B-B, E-W-D, ...
            "run": run_dir.name,                     # run01
            "channel": "eth0" if pcap.name.endswith("_ETH0.pcap") else "zigbee",
            "path": pcap,
        }


def main():
    BASE = Path(__file__).resolve().parent
    DATASET = BASE.parent / "dataset"

    pcaps = sorted(DATASET.glob("*/*/*/*.pcap"))
    if not pcaps:
        raise SystemExit(f"Keine PCAPs unter {DATASET}")

    # Paketzahlen je Kanal aufsummieren, um sie gegen die Sollwerte zu halten.
    total = {"eth0": 0, "zigbee": 0}

    # Jede gesehene Formatkombination sammeln. Ein Set verwirft Duplikate -
    # am Ende sollte je Kanal genau EIN Eintrag drinstehen.
    formats = {"eth0": set(), "zigbee": set()}

    for pcap in pcaps:
        channel = "eth0" if pcap.name.endswith("_ETH0.pcap") else "zigbee"
        meta = read_meta(pcap)                     # einmal lesen, dann wiederverwenden

        total[channel] += meta["packet_count"]
        formats[channel].add((meta["container"], meta["linktype"],
                              meta["tsresol_exp"], meta["snaplen"]))

        # relative_to schneidet den Datensatzpfad weg -> lesbare Ausgabe
        print(f"{pcap.relative_to(DATASET)}  {meta['packet_count']} Pakete")

    print()
    print("Dateien :", len(pcaps))
    print("ETH0    :", total["eth0"], "Pakete")
    print("ZIGBEE  :", total["zigbee"], "Frames")
    print()
    for channel, seen in formats.items():
        print(f"{channel:<7}: {len(seen)} Formatvariante(n) -> {seen}")


if __name__ == "__main__":
    main()