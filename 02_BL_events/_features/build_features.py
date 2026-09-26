#!/usr/bin/env python3
"""Stufe 3, Teil B: Merkmale je Fenster, beide Kanaele, unabhaengig vom Set.

Rechnet ALLE Merkmale fuer JEDES Fenster aus windows.csv. Welche Spalten ein
bestimmtes Feature-Set benutzt, entscheidet erst Stufe C.

Der Grund: die Zigbee-Merkmale werden EINMAL berechnet. Wuerden sie in
`A-ZB` und `B-ZB` getrennt gerechnet, waere der Vergleich der beiden wertlos,
sobald jemand eines der Skripte anfasst.

KEINE TESTBEDSPEZIFIK. Das ist die wichtigste Regel dieser Datei, denn das
Angreifermodell soll auf einem BAUGLEICHEN Opfersystem laufen:
    - keine festen Kurzadressen (0x748c/0x7995 werden beim Join vergeben),
      stattdessen "der Knoten, der den Ereignisframe geschickt hat"
    - keine feste IP und kein festes Subnetz, stattdessen privat/oeffentlich
      nach RFC1918
    - keine PAN-ID, kein Kanal
    - kein entschluesselter Inhalt; der Netzwerkschluessel dient
      ausschliesslich der Ground Truth und kommt hier nicht vor
Einzige Ausnahme: die Kurzadresse 0x0000 des Koordinators. Sie ist in der
Zigbee-Spezifikation festgelegt und damit in jedem Netz dieselbe.

Ausgabe: pipeline_output/features/_windows/window_features.csv
"""

from __future__ import annotations

import collections
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import (PREPARED_ZIGBEE_DIR, PREPARED_ETH_DIR,
                           FEATURES_DIR, ensure_dirs)
# Die Zigbee-Merkmalsberechnung liegt seit dem Audit-Refactoring zentral in
# features/zigbee_merkmale.py und wird von build_features, anker_validierung
# und online_klassifikator gemeinsam benutzt (eine Implementierung, eine
# Spaltenreihenfolge).
from features.zigbee_merkmale import feat_common, feat_zigbee

NS = 1_000_000_000

# Teilfenster fuer das zeitaufgeloeste Profil (Peek-a-Boo, Smart Home is No
# Castle). Auf eth0 gemessen +0,140 MacroF1 bei der Detektion, auf Zigbee
# -0,011. Wird fuer beide Kanaele gerechnet; zuschalten tut Stufe C.
N_SUBWINDOWS = 8

WINDOWS_DIR = FEATURES_DIR / "_windows"
WINDOWS_CSV = WINDOWS_DIR / "windows.csv"
WINDOW_FEATURES_CSV = WINDOWS_DIR / "window_features.csv"

META_COLUMNS = [
    "group", "condition", "run", "config",
    "start_ns", "end_ns", "anchor_ns",
    "event_class", "trial", "is_attack", "kind",
]


# =============================================================================
# HILFSFUNKTIONEN
# =============================================================================

def is_public_ip(ip: str) -> bool:
    """Oeffentliche Adresse nach RFC1918 - kein festes Testbed-Subnetz.

    Bewusst unveraendert gelassen (Audit P3-1): Multicast/Broadcast/
    Link-Local (224.x, 255.x, 169.254.x) und CGNAT 100.64/10 zaehlen hier
    als "oeffentlich". Eine Korrektur wuerde die eth-Merkmale und damit
    window_features.csv veraendern; sie ist fuer einen kuenftigen
    Neuberechnungslauf vorgemerkt, nicht fuer einen stillen Patch.
    """
    if not ip:
        return False
    if ip.startswith("10.") or ip.startswith("192.168."):
        return False
    if ip.startswith("172."):
        try:
            return not (16 <= int(ip.split(".")[1]) <= 31)
        except (ValueError, IndexError):
            return True
    return True


# =============================================================================
# MERKMALE
# =============================================================================

def feat_subwindows(prefix: str, packets: list[dict],
                    start_s: float, end_s: float, k: int = N_SUBWINDOWS) -> dict:
    """Paket- und Byteprofil ueber k gleich lange Teilfenster.

    Beantwortet "WANN im Fenster kommt der Verkehr", nicht "wie viel".
    Auf eth0 das einzige Merkmal, das die Detektion ueber die Trivialregel
    hebt (0,364 -> 0,504 MacroF1).
    """
    f: dict[str, float] = {}
    width = (end_s - start_s) / k
    for i in range(k):
        a = start_s + i * width
        b = start_s + (i + 1) * width
        sel = [r for r in packets if a <= float(r["frame_time_epoch"]) < b]
        f[f"{prefix}sw{i}_n"] = len(sel)
        f[f"{prefix}sw{i}_bytes"] = sum(int(r["frame_len"]) for r in sel)
    return f


# feat_zigbee kommt aus features/zigbee_merkmale.py (kanonische Implementierung).


def feat_eth(packets: list[dict], duration: float) -> dict:
    f = feat_common("eth_", packets, duration)

    ports = collections.Counter()
    for r in packets:
        for key in ("tcp_srcport", "tcp_dstport"):
            if r[key] in ("443", "8444"):
                ports[r[key]] += 1
    f["eth_p443"] = ports["443"]
    # Port 8444 = lokaler API-Client. NUR fuer Betreiber-Sets zulaessig; der
    # Angreifer darf beim Opfer keinen laufenden Client voraussetzen.
    f["eth_p8444"] = ports["8444"]

    flags = collections.Counter(r["tcp_flags"] for r in packets if r["tcp_flags"])
    f["eth_rst"] = sum(v for k, v in flags.items() if k and int(k, 16) & 0x04)
    f["eth_syn"] = sum(v for k, v in flags.items() if k and int(k, 16) & 0x02)
    f["eth_psh"] = sum(v for k, v in flags.items() if k and int(k, 16) & 0x08)

    peers = collections.Counter(r["ip_src"] for r in packets if is_public_ip(r["ip_src"]))
    peers.update(r["ip_dst"] for r in packets if is_public_ip(r["ip_dst"]))
    f["eth_peers"] = len(peers)
    f["eth_top_peer_n"] = peers.most_common(1)[0][1] if peers else 0
    return f


# =============================================================================
# DURCHLAUF
# =============================================================================

def load_packets(channel: str, condition: str, run: str) -> list[dict] | None:
    base = PREPARED_ZIGBEE_DIR if channel == "zb" else PREPARED_ETH_DIR
    suffix = "ZIGBEE" if channel == "zb" else "ETH0"
    path = base / condition / run / f"{condition}_{run}_{suffix}.csv"
    if not path.exists():
        return None
    with path.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def main() -> None:
    ensure_dirs()

    with WINDOWS_CSV.open(encoding="utf-8") as fh:
        windows = list(csv.DictReader(fh))

    by_run: dict[tuple[str, str], list[dict]] = collections.defaultdict(list)
    for w in windows:
        by_run[(w["condition"], w["run"])].append(w)

    rows, missing = [], []
    for key in sorted(by_run):
        condition, run = key
        zigbee = load_packets("zb", condition, run)
        eth = load_packets("eth", condition, run)
        if zigbee is None or eth is None:
            missing.append(f"{condition}/{run}")
            continue

        zigbee_ts = [(float(r["frame_time_epoch"]), r) for r in zigbee]
        eth_ts = [(float(r["frame_time_epoch"]), r) for r in eth]

        for w in by_run[key]:
            start = int(w["start_ns"]) / NS
            end = int(w["end_ns"]) / NS
            duration = end - start
            pz = [r for t, r in zigbee_ts if start <= t <= end]
            pe = [r for t, r in eth_ts if start <= t <= end]

            row = dict(w)
            row.update(feat_zigbee(pz, duration))
            row.update(feat_eth(pe, duration))
            row.update(feat_subwindows("zbSW_", pz, start, end))
            row.update(feat_subwindows("ethSW_", pe, start, end))
            rows.append(row)

        print(f"   {condition}/{run:<8}{len(by_run[key]):>6} Fenster")

    columns = META_COLUMNS + [c for c in rows[0] if c not in META_COLUMNS]
    WINDOW_FEATURES_CSV.parent.mkdir(parents=True, exist_ok=True)
    with WINDOW_FEATURES_CSV.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)

    print(f"\n{WINDOW_FEATURES_CSV}: {len(rows)} Fenster x {len(columns)} Spalten")
    print(f"   davon Merkmale {len(columns) - len(META_COLUMNS)}")
    print("   Klassen:")
    for k, n in sorted(collections.Counter(r["event_class"] for r in rows).items()):
        print(f"      {k:<14}{n:>6}")

    if missing:
        print(f"\n   WARNUNG: {len(missing)} Runs ohne aufbereitete Paketdaten, "
              f"uebersprungen:")
        for m in missing:
            print(f"      {m}")


if __name__ == "__main__":
    main()
