#!/usr/bin/env python3
"""Pruefungen zur Section "Metadaten der Aufnahmen" (Stufe 0).

Jede Behauptung des Thesis-Abschnitts ist hier als eigene Funktion mit
klarer Konsolenausgabe reproduzierbar:

    1  pruefe_zeitordnung          Ruecksprünge/Gleichstaende der 5 nicht
                                   strikt geordneten ETH-Dateien (tshark)
    2  pruefe_kanalabdeckung       Start-/Endversatz ETH <-> Zigbee je Run
    3  pruefe_snaplen_interface    IDB-Snaplen 262144 in allen ETH-Dateien
    4  pruefe_eth_kuerzung         keine Kuerzung (frame_len == frame_cap_len,
                                   alle Pakete) + Offload-Superframes > 1514 B
    5  pruefe_zigbee_laengen       max <= 127 B (IEEE) und min == 3 B
                                   (5-Byte-ACK ohne FCS -> wpan-nofcs-Beleg)
    6  pruefe_hashes               SHA-256 aller Rohdateien neu gerechnet und
                                   gegen capture_meta.csv verglichen

Aufruf aus 02_BL_events/:
    python analysis_pipeline/extract_metadata/helper_analysis.py

Liest nur; schreibt nichts. Laufzeit wenige Minuten (Hash-Neuberechnung und
tshark-Nachlesen von B-LONG dominieren).
"""
from __future__ import annotations

import hashlib
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils.configs import DATASET_ROOT, CAPTURE_META_CSV, EXTRACTED_ETH_DIR, EXTRACTED_ZIGBEE_DIR

ETH_RAHMEN_MAX = 1514      # uebliche Ethernet-Rahmengroesse (ohne Offload)
IEEE_MAX = 127             # aMaxPHYPacketSize IEEE 802.15.4
IDB_SNAPLEN_SOLL = 262144


def _kopf(nr: int, text: str) -> None:
    print(f"\n=== [{nr}] {text} " + "=" * max(1, 60 - len(text)))


# ---------------------------------------------------------------------------
# 1) Zeitordnung der nicht strikt geordneten Dateien
# ---------------------------------------------------------------------------

def check_time_order(pcap: Path) -> pd.Series:
    """Misst Rückwärtsschritte und Gleichstände in den Zeitstempeln einer Datei."""
    out = subprocess.run(
        ["tshark", "-r", str(pcap), "-T", "fields", "-e", "frame.time_epoch"],
        capture_output=True, text=True, check=True,
    ).stdout.split()

    ts = [Decimal(x) for x in out]      # Decimal, nicht float - sonst gehen ns verloren
    back = [ts[i] - ts[i - 1] for i in range(1, len(ts)) if ts[i] < ts[i - 1]]
    equal = sum(1 for i in range(1, len(ts)) if ts[i] == ts[i - 1])

    return pd.Series({
        "packets": len(ts),
        "backward": len(back),
        "equal": equal,
        # abs(): min(back) ist das negativste Delta; berichtet wird der Betrag.
        "max_backward_us": float(abs(min(back)) * 1_000_000) if back else 0.0,
    })


def pruefe_zeitordnung(df: pd.DataFrame) -> None:
    _kopf(1, "Zeitordnung (strict_time_order = False)")
    mask = df["strict_time_order"].astype(str).str.strip().str.lower().eq("false")
    filtered_df = df[mask].reset_index(drop=True)
    print(f"{len(filtered_df)} Dateien mit strict_time_order = False\n")

    checks = filtered_df["source_file"].apply(lambda rel: check_time_order(DATASET_ROOT / rel))
    report = pd.concat(
        [filtered_df[["condition", "run", "channel"]], checks], axis=1
    ).astype({"packets": int, "backward": int, "equal": int})
    print(report.to_string(index=False))

    mit_ruecksprung = int((report["backward"] > 0).sum())
    nur_gleichstand = int(((report["backward"] == 0) & (report["equal"] > 0)).sum())
    max_us = float(report["max_backward_us"].max())
    print(f"\n-> {mit_ruecksprung} Dateien mit echten Rücksprüngen "
          f"(max {max_us:.2f} µs), {nur_gleichstand} nur mit identischen Zeitstempeln")


# ---------------------------------------------------------------------------
# 2) Kanalabdeckung (Start-/Endversatz beider Mitschnitte)
# ---------------------------------------------------------------------------

def pruefe_kanalabdeckung(df: pd.DataFrame) -> None:
    _kopf(2, "Kanalabdeckung ETH0 <-> Zigbee")
    times = df[["condition", "run", "channel", "start_time_local", "end_time_local"]].copy()
    for col in ("start_time_local", "end_time_local"):
        times[col] = pd.to_datetime(
            times[col].astype(str).str.replace(",", ".", regex=False)
        )
    wide = times.pivot(index=["condition", "run"], columns="channel",
                       values=["start_time_local", "end_time_local"])
    coverage = pd.DataFrame({
        "start_offset_s": (wide[("start_time_local", "ZIGBEE")]
                           - wide[("start_time_local", "ETH0")]).dt.total_seconds(),
        "end_offset_s":   (wide[("end_time_local", "ZIGBEE")]
                           - wide[("end_time_local", "ETH0")]).dt.total_seconds(),
    }).reset_index()
    coverage["zigbee_endet_frueher"] = coverage["end_offset_s"] < 0

    print(coverage.describe().loc[["min", "max"]].to_string())
    print(f"\nZigbee endet früher in {coverage['zigbee_endet_frueher'].sum()} "
          f"von {len(coverage)} Runs")


# ---------------------------------------------------------------------------
# 3) IDB-Snaplen der pcapng-Dateien
# ---------------------------------------------------------------------------

def pruefe_snaplen_interface(df: pd.DataFrame) -> None:
    """These im Text: 'in allen Aufnahmen ein Snaplen von 262144 Byte'."""
    _kopf(3, "Interface-Snaplen (pcapng-IDB) aus capture_meta.csv")
    eth = df[df["channel"] == "ETH0"]
    zb = df[df["channel"] == "ZIGBEE"]
    # pandas liest die Spalte wegen der leeren Zigbee-Zeilen als float ein.
    werte = (pd.to_numeric(eth["snaplen_interface"], errors="coerce")
             .dropna().astype(int).value_counts().to_dict())
    leer_zb = int(pd.to_numeric(zb["snaplen_interface"], errors="coerce").isna().sum())
    print(f"ETH0  snaplen_interface: {werte}")
    print(f"ZIGBEE snaplen_interface leer: {leer_zb} von {len(zb)}")
    ok = werte == {IDB_SNAPLEN_SOLL: len(eth)} and leer_zb == len(zb)
    if ok:
        print(f"-> OK: alle {len(eth)} ETH-Dateien mit IDB-Snaplen {IDB_SNAPLEN_SOLL}, "
              f"alle Zigbee-Dateien ohne (klassisches pcap)")
    else:
        print(f"-> ABWEICHUNG: {werte}")


# ---------------------------------------------------------------------------
# 4) Keine Kuerzung der Ethernet-Pakete + Offload-Superframes
# ---------------------------------------------------------------------------

def pruefe_eth_kuerzung() -> None:
    """These im Text: gespeicherte == erfasste Laenge fuer ALLE Pakete;
    Pakete > 1514 Byte sind Offload-Artefakte des Aufnahme-Kernels."""
    _kopf(4, "Ethernet: Kuerzungsfreiheit und Maximallaengen")
    mismatches = 0
    gesamt = 0
    max_len = 0
    max_len_capture=""
    ueber_rahmen = 0
    for p in sorted(EXTRACTED_ETH_DIR.glob("*/*/*.csv")):
        d = pd.read_csv(p, usecols=["frame_len", "frame_cap_len"], low_memory=False)
        gesamt += len(d)
        mismatches += int((d.frame_len != d.frame_cap_len).sum())
        max_len_temp=max(max_len, int(d.frame_len.max()))
        if max_len_temp !=max_len:
            max_len=max_len_temp
            max_len_capture=p.parts[-1]
        ueber_rahmen += int((d.frame_len > ETH_RAHMEN_MAX).sum())
    print(f"Pakete gesamt: {gesamt}")
    print(f"frame_len != frame_cap_len: {mismatches}  "
          f"-> {'OK: keine Kuerzung' if mismatches == 0 else 'ABWEICHUNG!'}")
    print(f"laengstes Paket: {max_len} Byte in File {max_len_capture}; "
          f"Pakete > {ETH_RAHMEN_MAX} Byte (Kernel-Offload/GRO): {ueber_rahmen}")


# ---------------------------------------------------------------------------
# 5) Zigbee-Laengenschranken (IEEE-Maximum und FCS-Beleg)
# ---------------------------------------------------------------------------

def pruefe_zigbee_laengen() -> None:
    """Thesen im Text: Snaplen 255 liegt oberhalb der IEEE-Maximallaenge 127
    (keine Kuerzung zu erwarten) und wpan-nofcs speichert Frames ohne die
    2-Byte-FCS. Empirischer Beleg fuer Letzteres: der kuerzeste Frame ist der
    5-Byte-ACK und erscheint mit 3 Byte."""
    _kopf(5, "Zigbee: Laengenschranken")
    zmin, zmax, gesamt = 999, 0, 0
    for p in sorted(EXTRACTED_ZIGBEE_DIR.glob("*/*/*.csv")):
        d = pd.read_csv(p, usecols=["frame_len"], low_memory=False)
        gesamt += len(d)
        zmin = min(zmin, int(d.frame_len.min()))
        zmax = max(zmax, int(d.frame_len.max()))
    print(f"Frames gesamt: {gesamt};  Laengen {zmin}-{zmax} Byte")
    print(f"max <= {IEEE_MAX} (IEEE-Maximum): "
          f"{'OK' if zmax <= IEEE_MAX else 'ABWEICHUNG!'}")
    print(f"min == 3 (5-Byte-ACK ohne 2-Byte-FCS, wpan-nofcs): "
          f"{'OK' if zmin == 3 else f'ABWEICHUNG: {zmin}'}")


# ---------------------------------------------------------------------------
# 6) Hash-Re-Verifikation der Rohdateien
# ---------------------------------------------------------------------------

def pruefe_hashes(df: pd.DataFrame) -> None:
    """These im Text: die SHA-256-Hashes dienen als Nachweis, dass die
    Rohdateien unveraendert bleiben. Hier werden sie neu gerechnet und gegen
    capture_meta.csv verglichen -- derselbe Vergleich belegt auch, dass ein in
    Wireshark hinterlegter Schluessel die Dateien nicht veraendert."""
    _kopf(6, "SHA-256-Re-Verifikation aller Rohdateien")
    abweichungen = []
    for _, r in df.iterrows():
        p = DATASET_ROOT / r["source_file"]
        h = hashlib.sha256()
        with p.open("rb") as fh:
            for block in iter(lambda: fh.read(1 << 20), b""):
                h.update(block)
        if h.hexdigest().lower() != str(r["sha256"]).strip().lower():
            abweichungen.append(r["source_file"])
    print(f"{len(df)} Dateien neu gehasht; Abweichungen zu capture_meta.csv: "
          f"{len(abweichungen)}  -> {'OK: Rohdaten unveraendert' if not abweichungen else 'ABWEICHUNG!'}")
    for a in abweichungen:
        print(f"   {a}")


def main() -> None:
    df = pd.read_csv(CAPTURE_META_CSV)
    print(f"capture_meta.csv: {len(df)} Zeilen")
    pruefe_zeitordnung(df)
    pruefe_kanalabdeckung(df)
    pruefe_snaplen_interface(df)
    pruefe_eth_kuerzung()
    pruefe_zigbee_laengen()
    pruefe_hashes(df)


if __name__ == "__main__":
    main()
