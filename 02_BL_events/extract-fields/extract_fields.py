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
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True, type=Path)
    args = ap.parse_args()

    count = 0
    for rec in discover(args.dataset):
        print(f"{rec['group']:<10} {rec['condition']:<10} {rec['run']:<6} "
              f"{rec['channel']:<7} {rec['path'].name}")
        count += 1
    print(f"\n{count} Dateien gefunden")


if __name__ == "__main__":
    main()