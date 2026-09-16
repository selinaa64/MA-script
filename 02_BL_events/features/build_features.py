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
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import (PREPARED_ZIGBEE_DIR, PREPARED_ETH_DIR,
                           FEATURES_DIR, ensure_dirs)

NS = 1_000_000_000

# Abstand, ab dem zwei Pakete zu verschiedenen Bloecken gehoeren.
# 2 s liegt deutlich unter dem kuerzesten Hintergrundtakt (7,49 s Polling)
# und deutlich ueber der Dauer eines Bursts.
BURST_GAP_S = 2.0

# Rahmenlaenge der Sensormeldung auf dem Zigbee-Kanal.
#
# ACHTUNG, K56: dieser Wert ist KEINE reine Ereignissignatur. Der Knoten mit
# Kontakt- und Erschuetterungsdienst sendet alle 7201,35 s +- 0,02 s einen
# 52-B-Statusbericht, in 24 h also zwoelfmal ohne jedes Ereignis. Die kurzen
# Baselines (je 14,8 min) konnten das nicht finden. Fuer die Merkmalsbildung
# ist das unkritisch - die Spalten zaehlen, was da ist - aber eine
# Detektionsregel auf dieser Laenge hat 12 Fehlalarme pro Tag.
EVENT_FRAME_LEN = 52

# Laengen, die als eigene Spalte gezaehlt werden.
ZIGBEE_LENGTHS = (43, 45, 49, 52)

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

def stats(values: list[float]) -> tuple[float, float, float, float]:
    """Mittel, Median, Maximum, Standardabweichung. Leere Liste -> Nullen."""
    if not values:
        return (0.0, 0.0, 0.0, 0.0)
    return (
        sum(values) / len(values),
        statistics.median(values),
        max(values),
        statistics.pstdev(values) if len(values) > 1 else 0.0,
    )


def bursts(timestamps: list[float]) -> tuple[list[int], list[float]]:
    """Blockgroessen und Blockabstaende bei Luecke > BURST_GAP_S."""
    if not timestamps:
        return [], []
    groups, current = [], [timestamps[0]]
    for a, b in zip(timestamps, timestamps[1:]):
        if b - a > BURST_GAP_S:
            groups.append(current)
            current = [b]
        else:
            current.append(b)
    groups.append(current)
    starts = [g[0] for g in groups]
    gaps = [b - a for a, b in zip(starts, starts[1:])]
    return [len(g) for g in groups], gaps


def is_public_ip(ip: str) -> bool:
    """Oeffentliche Adresse nach RFC1918 - kein festes Testbed-Subnetz."""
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

def feat_common(prefix: str, packets: list[dict], duration: float) -> dict:
    """Volumen, Paketgroesse, Zwischenankunftszeit, Bloecke. Beide Kanaele."""
    f: dict[str, float] = {}
    ts = [float(r["frame_time_epoch"]) for r in packets]
    lengths = [int(r["frame_len"]) for r in packets]
    n = len(packets)

    f[prefix + "n"] = n
    f[prefix + "bytes"] = sum(lengths)
    f[prefix + "rate"] = n / duration
    f[prefix + "byterate"] = sum(lengths) / duration
    f[prefix + "len_mean"] = (sum(lengths) / n) if n else 0.0
    f[prefix + "len_max"] = max(lengths) if lengths else 0

    iat = [b - a for a, b in zip(ts, ts[1:])]
    mean, median, maximum, stdev = stats(iat)
    f[prefix + "iat_mean"] = mean
    f[prefix + "iat_med"] = median
    f[prefix + "iat_max"] = maximum
    f[prefix + "iat_std"] = stdev

    sizes, gaps = bursts(ts)
    f[prefix + "burst_n"] = len(sizes)
    f[prefix + "burst_size_mean"] = (sum(sizes) / len(sizes)) if sizes else 0.0
    f[prefix + "burst_size_max"] = max(sizes) if sizes else 0
    f[prefix + "burst_gap_min"] = min(gaps) if gaps else 0.0
    f[prefix + "burst_gap_max"] = max(gaps) if gaps else 0.0
    return f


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


def feat_zigbee(packets: list[dict], duration: float) -> dict:
    f = feat_common("zb_", packets, duration)

    # --- Senderstruktur, adressunabhaengig -------------------------------
    senders = collections.Counter(r["wpan_src16"] for r in packets if r["wpan_src16"])
    f["zbREL_n_sender"] = len(senders)
    f["zbREL_top_sender_n"] = senders.most_common(1)[0][1] if senders else 0

    # "Der Knoten, der den Ereignisframe geschickt hat" statt einer festen
    # Kurzadresse. zbREL_evsrc_iat_med misst dessen Pollrate (15,01 s beim
    # Bewegungsmelder, 7,49 s beim Kontakt) - eine Firmwareeigenschaft und
    # damit auf ein baugleiches System uebertragbar.
    event_src = next(
        (r["wpan_src16"] for r in packets if int(r["frame_len"]) == EVENT_FRAME_LEN),
        None,
    )
    src_packets = [r for r in packets if r["wpan_src16"] == event_src] if event_src else []
    f["zbREL_evsrc_n"] = len(src_packets)
    f["zbREL_evsrc_share"] = len(src_packets) / max(len(packets), 1)
    src_ts = sorted(float(r["frame_time_epoch"]) for r in src_packets)
    src_iat = [b - a for a, b in zip(src_ts, src_ts[1:])]
    f["zbREL_evsrc_iat_med"] = statistics.median(src_iat) if src_iat else -1.0
    f["zbREL_evsrc_iat_max"] = max(src_iat) if src_iat else -1.0

    # --- Rahmentypen ------------------------------------------------------
    types = collections.Counter(r["wpan_frame_type"] for r in packets if r["wpan_frame_type"])
    n = max(len(packets), 1)
    f["zb_share_ack"] = types.get("0x0002", 0) / n
    f["zb_share_cmd"] = types.get("0x0003", 0) / n
    f["zb_share_data"] = types.get("0x0001", 0) / n
    f["zb_sec_frames"] = sum(1 for r in packets if r["zbee_sec_counter"])

    # --- Laengenhistogramm ------------------------------------------------
    lengths = collections.Counter(int(r["frame_len"]) for r in packets)
    for length in ZIGBEE_LENGTHS:
        f[f"zbLEN_len{length}"] = lengths.get(length, 0)

    # --- Ereignisrelative Zeitstruktur ------------------------------------
    # Traegt die Klassifikation: ohne diese Familie 0,723 MacroF1, mit ihr
    # 0,900. zbEV_d1 ist das wichtigste Einzelmerkmal ueberhaupt - sein
    # Median je Klasse sind die Zeitkonstanten der Geraete:
    #   window_open 1,74 s | window_close 4,69 s | motion 3,82 s | shock 30,01 s
    event_ts = sorted(
        float(r["frame_time_epoch"]) for r in packets
        if int(r["frame_len"]) == EVENT_FRAME_LEN
    )
    t0 = min((float(r["frame_time_epoch"]) for r in packets), default=0.0)
    rel = [t - t0 for t in event_ts]
    f["zbEV_n"] = len(rel)
    for i in range(3):
        f[f"zbEV_t{i + 1}"] = rel[i] if len(rel) > i else -1.0
    deltas = [b - a for a, b in zip(rel, rel[1:])]
    for i in range(2):
        f[f"zbEV_d{i + 1}"] = deltas[i] if len(deltas) > i else -1.0
    f["zbEV_d_min"] = min(deltas) if deltas else -1.0
    f["zbEV_d_max"] = max(deltas) if deltas else -1.0
    # Bewegungsmelderpaar 3,78-3,89 s und induzierte Erschuetterung 1,25-3,25 s
    f["zbEV_paar_1_5s"] = sum(1 for d in deltas if 1.0 <= d <= 5.0)
    # Rueckstellung des Erschuetterungssensors, Haltezeit 30,0 s
    f["zbEV_restore_30s"] = sum(1 for d in deltas if 28.0 <= d <= 36.0)
    return f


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
