"""QC der Stufe-1-Extraktion: liest die Paket-CSVs und prüft Struktur,
Vollständigkeit und Plausibilität. Schreibt nichts, gibt nur aus."""

import collections
import csv
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils.configs import EXTRACTED_ETH_DIR, EXTRACTED_ZIGBEE_DIR

VALID_TLS_TYPES = {"20", "21", "22", "23", "24"}   # CCS, Alert, Handshake, AppData, Heartbeat


def iter_csvs(base: Path) -> list[Path]:
    """Alle Paket-CSVs eines Kanals: <base>/<condition>/<run>/<datei>.csv"""
    return sorted(base.glob("*/*/*.csv"))


def read_rows(path: Path):
    """Zeilenweise als dict - gestreamt, damit B-LONG nicht in den Speicher muss."""
    with path.open(encoding="utf-8", newline="") as fh:
        yield from csv.DictReader(fh)


def run_key(path: Path) -> tuple[str, str]:
    """(condition, run) aus dem Ausgabepfad."""
    return path.parts[-3], path.parts[-2]


def check_structure(files: list[Path]) -> dict:
    """Formale Unversehrtheit: gleiche Kopfzeile, keine verrutschten Zeilen,
    frame_number lückenlos, Provenienz passend zum Pfad."""
    headers = set()
    total = bad_len = 0
    bad_seq, bad_prov = [], []

    for f in files:
        with f.open(encoding="utf-8", newline="") as fh:
            reader = csv.reader(fh)
            header = next(reader)
            headers.add(tuple(header))
            width = len(header)
            condition, run = run_key(f)
            numbers = []

            for row in reader:
                total += 1
                if len(row) != width:
                    bad_len += 1
                    continue
                d = dict(zip(header, row))
                numbers.append(int(d["frame_number"]))
                if (d["condition"], d["run"]) != (condition, run):
                    bad_prov.append(f.name)

            if numbers != list(range(1, len(numbers) + 1)):
                bad_seq.append(f.name)

    return {
        "files": len(files), "rows": total,
        "header_variants": len(headers), "bad_field_count": bad_len,
        "bad_frame_number": bad_seq, "bad_provenance": sorted(set(bad_prov)),
    }


def column_fill(files: list[Path]) -> dict:
    """Füllgrad je Spalte. Durchgehend leere Spalten dürfen kein Merkmal werden."""
    filled = collections.Counter()
    total = 0
    columns = []

    for f in files:
        for d in read_rows(f):
            if not columns:
                columns = list(d.keys())
            total += 1
            for key, value in d.items():
                if value != "":
                    filled[key] += 1

    return {
        "total": total,
        "always_empty": [c for c in columns if filled[c] == 0],
        "fill_pct": {c: round(100 * filled[c] / total, 1) for c in columns},
    }


def eth_content(files: list[Path]) -> dict:
    """Verteilungen, die belegen, dass nichts systematisch fehlt."""
    ethertype = collections.Counter()
    ip_proto = collections.Counter()
    ports = collections.Counter()
    tls = collections.Counter()
    streams = collections.defaultdict(set)
    multi_record = invalid_tls = 0

    for f in files:
        key = run_key(f)
        for d in read_rows(f):
            ethertype[d["eth_type"]] += 1
            if d["ip_proto"]:
                ip_proto[d["ip_proto"]] += 1
            if d["tcp_srcport"]:
                ports[min(int(d["tcp_srcport"]), int(d["tcp_dstport"]))] += 1
                streams[key].add(d["tcp_stream"])
            if d["tls_record_content_type"]:
                parts = d["tls_record_content_type"].split("|")
                if len(parts) > 1:
                    multi_record += 1
                for t in parts:
                    tls[t] += 1
                    if t not in VALID_TLS_TYPES:
                        invalid_tls += 1

    counts = [len(s) for s in streams.values()]
    return {
        "ethertype": dict(ethertype), "ip_proto": dict(ip_proto),
        "tcp_ports": dict(ports.most_common(6)), "tls_types": dict(sorted(tls.items())),
        "packets_multi_record": multi_record, "invalid_tls_types": invalid_tls,
        "streams_per_run": (min(counts), max(counts)) if counts else None,
    }


def zigbee_content(files: list[Path]) -> dict:
    """Framelängen, Rahmentypen, Knoten - und ob fremde Geräte oder PANs auftauchen."""
    frame_len = collections.Counter()
    frame_type = collections.Counter()
    src16 = collections.Counter()
    pan = collections.Counter()

    for f in files:
        for d in read_rows(f):
            frame_len[int(d["frame_len"])] += 1
            frame_type[d["wpan_frame_type"]] += 1
            if d["wpan_src16"]:
                src16[d["wpan_src16"]] += 1
            if d["wpan_dst_pan"]:
                pan[d["wpan_dst_pan"]] += 1

    return {
        "frame_len_top": dict(frame_len.most_common(8)),
        "frame_type": dict(frame_type),
        "src16": dict(src16),
        "pan_ids": dict(pan),
        # 802.15.4-ACK = 5 B mit FCS, 3 B ohne. Beleg für Linktype 230.
        "ack_all_3b": frame_len[3] == frame_type.get("0x0002", 0),
    }


## n      = Zahl der beobachteten gesicherten Frames
## dup    = n - Zahl der verschiedenen Counter-Werte
## gaps   = Summe der fehlenden Werte zwischen kleinstem und größtem Counter
## Verlust = gaps / (n + gaps)
def frame_counter_qc(files: list[Path]) -> dict:
    """NWK-Frame-Counter je Gerät: Lücke = nicht mitgeschnittener Frame,
    Duplikat = Retransmission. Ground-Truth-frei."""
    per_device = collections.defaultdict(lambda: {"n": 0, "dup": 0, "gaps": 0})

    for f in files:
        seen = collections.defaultdict(list)
        for d in read_rows(f):
            if d["zbee_sec_counter"]:
                seen[d["zbee_sec_src64"]].append(int(d["zbee_sec_counter"]))
        # Je Run getrennt auswerten - über Runs hinweg sind Sprünge normal.
        for device, values in seen.items():
            unique = sorted(set(values))
            stats = per_device[device]
            stats["n"] += len(values)
            stats["dup"] += len(values) - len(unique)
            stats["gaps"] += sum(b - a - 1 for a, b in zip(unique, unique[1:]))

    for stats in per_device.values():
        stats["loss_pct"] = round(100 * stats["gaps"] / (stats["n"] + stats["gaps"]), 2)
    return dict(per_device)


def time_order(files: list[Path]) -> dict:
    """Rückwärtsschritte, Gleichstände und größte Sendepause je Datei.

    Decimal, nicht float: die ETH0-Zeitstempel sind nanosekundengenau.
    Die größte Pause ist der beste Ausfalldetektor - ein stehengebliebener
    Sniffer zeigt sich als Lücke von Minuten.
    """
    result = {}
    for f in files:
        ts = [Decimal(d["frame_time_epoch"]) for d in read_rows(f)]
        deltas = [ts[i] - ts[i - 1] for i in range(1, len(ts))]
        backward = [x for x in deltas if x < 0]
        result[f.name] = {
            "packets": len(ts),
            "backward": len(backward),
            "equal": sum(1 for x in deltas if x == 0),
            "max_backward_us": float(min(backward) * 1_000_000) if backward else 0.0,
            "max_gap_s": float(max(deltas)) if deltas else 0.0,
        }
    return result


def validity_windows(eth_files: list[Path], zb_files: list[Path]) -> dict:
    """Gemeinsamer Zeitbereich beider Kanäle je Run.

    Beide Sniffer laufen unabhängig; nur der überlappende Bereich ist für
    Ereignis- und Nullverteilungsfenster verwendbar.
    """
    def bounds(f):
        ts = [Decimal(d["frame_time_epoch"]) for d in read_rows(f)]
        return ts[0], ts[-1]

    eth = {run_key(f): bounds(f) for f in eth_files}
    zb = {run_key(f): bounds(f) for f in zb_files}

    out = {}
    for key in sorted(set(eth) & set(zb)):
        e0, e1 = eth[key]
        z0, z1 = zb[key]
        valid_from, valid_to = max(e0, z0), min(e1, z1)
        out[key] = {
            "valid_from": valid_from, "valid_to": valid_to,
            "common_s": float(valid_to - valid_from),
            "eth_s": float(e1 - e0),
            "loss_s": float((e1 - e0) - (valid_to - valid_from)),
            "zigbee_ends_earlier": z1 < e1,
        }
    return out


def main() -> None:
    eth = iter_csvs(EXTRACTED_ETH_DIR)
    zb = iter_csvs(EXTRACTED_ZIGBEE_DIR)

    print("STRUKTUR eth   :", check_structure(eth))
    print("STRUKTUR zigbee:", check_structure(zb))
    print("\nLEERE SPALTEN eth   :", column_fill(eth)["always_empty"])
    print("LEERE SPALTEN zigbee:", column_fill(zb)["always_empty"])
    print("\nETH INHALT   :", eth_content(eth))
    print("ZIGBEE INHALT:", zigbee_content(zb))
    print("\nFRAME-COUNTER:", {k[-8:]: v for k, v in frame_counter_qc(zb).items()})

    order = time_order(eth)
    print("\nZEITORDNUNG (auffällige Dateien):",
          {k: v for k, v in order.items() if v["backward"] or v["equal"]})
    print("größte Sendepause eth:",
          round(max(v["max_gap_s"] for v in order.values()), 2), "s")

    windows = validity_windows(eth, zb)
    print("\nGÜLTIGKEITSFENSTER: Verlust %.1f-%.1f s | Zigbee endet früher in %d von %d Runs"
          % (min(v["loss_s"] for v in windows.values()),
             max(v["loss_s"] for v in windows.values()),
             sum(1 for v in windows.values() if v["zigbee_ends_earlier"]), len(windows)))


if __name__ == "__main__":
    main()