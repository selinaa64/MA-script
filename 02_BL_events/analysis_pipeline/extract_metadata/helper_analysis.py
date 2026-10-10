#!/usr/bin/env python3
"""Pruefungen zur Section "Metadaten der Aufnahmen" (Stufe 0).

Jede Behauptung des Thesis-Abschnitts ist hier als eigene Funktion mit
klarer Konsolenausgabe reproduzierbar:

    1  pruefe_zeitordnung          Ruecksprünge/Gleichstaende der nicht strikt
                                   geordneten ETH-Dateien (tshark), alle unter
                                   3,5 µs, Anzahl = Quelle von \\NPaketeUnsortiert
    2  pruefe_kanalabdeckung       Start-/Endversatz ETH <-> Zigbee je Run
                                   (beschreibend; geprueft wird nur, dass beide
                                   Kanaele je Run Zeiten haben)
    3  pruefe_snaplen_interface    IDB-Snaplen 262144 in allen ETH-Dateien,
                                   Gegenprobe mit capinfos -I
    4  pruefe_eth_kuerzung         keine Kuerzung (frame_len == frame_cap_len,
                                   alle Pakete) + Offload-Superframes > 1514 B
    5  pruefe_zigbee_laengen       max <= 127 B (IEEE); jeder ACK-Frame hat
                                   3 B (5-Byte-ACK ohne FCS -> wpan-nofcs-Beleg)
    6  pruefe_hashes               SHA-256 aller Rohdateien neu gerechnet und
                                   gegen capture_meta.csv verglichen

Jede Pruefung meldet OK oder FEHLT; bei mindestens einer Abweichung endet
das Skript mit Exit-Code 1 (wie check_capture_meta.py).

Aufruf aus 02_BL_events/:
    python analysis_pipeline/extract_metadata/helper_analysis.py

Liest nur; schreibt nichts. Laufzeit etwa 15 s (Hash-Neuberechnung und
tshark-Nachlesen von B-LONG dominieren).
"""
from __future__ import annotations

import hashlib
import re
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils.configs import (ANALYSIS_DIR, CAPTURE_META_CSV, DATASET_ROOT, EXTRACTED_ETH_DIR,
                           EXTRACTED_ZIGBEE_DIR)

ETH_RAHMEN_MAX = 1514      # uebliche Ethernet-Rahmengroesse (ohne Offload)
ETH_LAENGE_MAX_TEXT = 2962 # "bis zu 2962 Byte" im Text (sec:metadaten)
IEEE_MAX = 127             # aMaxPHYPacketSize IEEE 802.15.4
IDB_SNAPLEN_SOLL = 262144
RUECKSPRUNG_MAX_US = 3.5   # "jeweils unterhalb von 3,5 Mikrosekunden" im Text
WPAN_TYP_ACK = 2           # wpan.frame_type: 0 Beacon, 1 Data, 2 Ack, 3 Command
ACK_OHNE_FCS = 3           # Frame Control (2) + Sequenznummer (1); die FCS (2) fehlt

# Quelle der Makros \NDateienUnsortiert und \NPaketeUnsortiert
# (make_thesis_numbers.py liest dort extract_unsorted_packets).
TRAFFIC_VOLUME_CSV = ANALYSIS_DIR / "traffic_volume.csv"

fehler = 0


def pruefe(bedingung: bool, text: str, detail: str = "") -> None:
    """Wie in check_capture_meta.py: OK oder FEHLT, Abweichungen werden gezaehlt."""
    global fehler
    if bedingung:
        print(f"  OK    {text}")
    else:
        fehler += 1
        print(f"  FEHLT {text}" + (f"  -> {detail}" if detail else ""))


def _kopf(nr: int, text: str) -> None:
    print(f"\n=== [{nr}] {text} " + "=" * max(1, 60 - len(text)))


def _pakete_soll(df: pd.DataFrame, kanal: str) -> int:
    """Paketzahl eines Kanals laut capinfos (Spalte packet_count)."""
    return int(df.loc[df["channel"] == kanal, "packet_count"].sum())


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

    if filtered_df.empty:
        report = pd.DataFrame(columns=["condition", "run", "channel", "packets",
                                       "backward", "equal", "max_backward_us"])
    else:
        checks = filtered_df["source_file"].apply(lambda rel: check_time_order(DATASET_ROOT / rel))
        report = pd.concat(
            [filtered_df[["condition", "run", "channel"]], checks], axis=1
        ).astype({"packets": int, "backward": int, "equal": int})
        print(report.to_string(index=False) + "\n")

    max_us = float(report["max_backward_us"].max()) if len(report) else 0.0
    print(f"  INFO  {int((report['backward'] > 0).sum())} Dateien mit echten Rücksprüngen, "
          f"{int(report['equal'].sum())} identische Zeitstempel")

    # capinfos (Stufe 0) und tshark muessen dieselbe Unordnung sehen.
    ohne_befund = report.loc[(report["backward"] + report["equal"]) == 0, "condition"].tolist()
    pruefe(not ohne_befund,
           "tshark bestaetigt capinfos: jede gemeldete Datei hat Rücksprung oder Gleichstand",
           str(ohne_befund))
    pruefe(max_us < RUECKSPRUNG_MAX_US,
           f"alle Rücksprünge unter {RUECKSPRUNG_MAX_US} µs (max {max_us:.3f} µs)")

    # Gegenprobe zur Pipeline: tshark direkt auf den PCAPs gegen die
    # Rueckwaertsschritte, die Stufe 2 in den extrahierten Daten gezaehlt hat.
    tshark = {(r.condition, r.run, r.channel): int(r.backward)
              for r in report.itertuples() if r.backward > 0}
    if not TRAFFIC_VOLUME_CSV.exists():
        pruefe(False, "Rücksprünge je Datei = traffic_volume.csv",
               f"{TRAFFIC_VOLUME_CSV.name} fehlt, erst Schritt 4a laufen lassen")
        return
    tv = pd.read_csv(TRAFFIC_VOLUME_CSV,
                     usecols=["condition", "run", "channel", "extract_unsorted_packets"])
    tv = tv[tv["extract_unsorted_packets"].fillna(0) > 0]
    pipeline = {(r.condition, r.run, r.channel): int(r.extract_unsorted_packets)
                for r in tv.itertuples()}
    pruefe(tshark == pipeline,
           f"Rücksprünge je Datei = extract_unsorted_packets in traffic_volume.csv "
           f"({len(tshark)} Dateien, {sum(tshark.values())} Rücksprünge "
           f"-> \\NDateienUnsortiert, \\NPaketeUnsortiert)",
           f"tshark {tshark}, Pipeline {pipeline}")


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
    print(f"\n  INFO  Zigbee endet früher in {coverage['zigbee_endet_frueher'].sum()} "
          f"von {len(coverage)} Runs (laut Zeitstempeln; der Endversatz enthaelt die "
          f"Drift der Zigbee-Uhr, siehe docs/clock_drift_qc.md)")
    luecken = coverage[coverage[["start_offset_s", "end_offset_s"]].isna().any(axis=1)]
    pruefe(luecken.empty, f"Start und Ende beider Kanaele fuer alle {len(coverage)} Runs vorhanden",
           str(luecken[["condition", "run"]].values.tolist()[:3]))


# ---------------------------------------------------------------------------
# 3) IDB-Snaplen der pcapng-Dateien
# ---------------------------------------------------------------------------

def pruefe_snaplen_interface(df: pd.DataFrame) -> None:
    """These im Text: 'in allen Aufnahmen ein Snaplen von 262144 Byte'.

    Die Spalte snaplen_interface schreibt idb_snaplen() in extract_metadata.py
    mit einem eigenen Leser der pcapng-Bloecke. Die Gegenprobe liest dieselbe
    Angabe unabhaengig davon mit capinfos -I und prueft zugleich, dass jede
    Datei genau eine Schnittstelle hat (idb_snaplen() liest nur die erste).
    """
    _kopf(3, "Interface-Snaplen (pcapng-IDB)")
    eth = df[df["channel"] == "ETH0"]
    zb = df[df["channel"] == "ZIGBEE"]
    # pandas liest die Spalte wegen der leeren Zigbee-Zeilen als float ein.
    spalte = pd.to_numeric(eth["snaplen_interface"], errors="coerce")
    werte = spalte.dropna().astype(int).value_counts().to_dict()
    leer_zb = int(pd.to_numeric(zb["snaplen_interface"], errors="coerce").isna().sum())
    pruefe(werte == {IDB_SNAPLEN_SOLL: len(eth)},
           f"ETH0: snaplen_interface in capture_meta.csv ueberall {IDB_SNAPLEN_SOLL}", str(werte))
    pruefe(leer_zb == len(zb), "ZIGBEE: snaplen_interface leer (klassisches pcap)",
           f"{leer_zb} von {len(zb)} leer")

    abweichend, nicht_eine = [], []
    for (_, r), soll in zip(eth.iterrows(), spalte):
        out = subprocess.run(["capinfos", "-I", str(DATASET_ROOT / r["source_file"])],
                             capture_output=True, text=True, check=True).stdout
        n_if = re.search(r"Number of interfaces in file:\s*(\d+)", out)
        laengen = [int(x) for x in re.findall(r"Capture length = (\d+)", out)]
        if not n_if or int(n_if.group(1)) != 1:
            nicht_eine.append(r["source_file"])
        if pd.isna(soll) or laengen != [int(soll)]:
            abweichend.append((r["source_file"], laengen))
    pruefe(not nicht_eine, "ETH0: jede Datei hat genau eine Schnittstelle (capinfos -I)",
           str(nicht_eine[:3]))
    pruefe(not abweichend, "ETH0: capinfos -I 'Capture length' = snaplen_interface je Datei",
           str(abweichend[:3]))


# ---------------------------------------------------------------------------
# 4) Keine Kuerzung der Ethernet-Pakete + Offload-Superframes
# ---------------------------------------------------------------------------

def pruefe_eth_kuerzung(df: pd.DataFrame) -> None:
    """These im Text: gespeicherte == erfasste Laenge fuer ALLE Pakete;
    Pakete > 1514 Byte sind Offload-Artefakte des Aufnahme-Kernels."""
    _kopf(4, "Ethernet: Kuerzungsfreiheit und Maximallaengen")
    mismatches = 0
    gesamt = 0
    max_len = 0
    max_len_capture = ""
    ueber_rahmen = 0
    for p in sorted(EXTRACTED_ETH_DIR.glob("*/*/*.csv")):
        d = pd.read_csv(p, usecols=["frame_len", "frame_cap_len"], low_memory=False)
        gesamt += len(d)
        mismatches += int((d.frame_len != d.frame_cap_len).sum())
        if int(d.frame_len.max()) > max_len:
            max_len = int(d.frame_len.max())
            max_len_capture = p.name
        ueber_rahmen += int((d.frame_len > ETH_RAHMEN_MAX).sum())

    # "In saemtlichen Paketen": die Pruefung muss alle Pakete gesehen haben.
    soll = _pakete_soll(df, "ETH0")
    pruefe(gesamt == soll, f"alle {soll} ETH0-Pakete laut capinfos gelesen", f"gelesen {gesamt}")
    pruefe(mismatches == 0, "frame_len == frame_cap_len in allen Paketen (keine Kuerzung)",
           f"{mismatches} Pakete gekuerzt")
    pruefe(max_len == ETH_LAENGE_MAX_TEXT,
           f"laengstes Paket {ETH_LAENGE_MAX_TEXT} Byte wie im Text ({max_len_capture})",
           f"{max_len} Byte in {max_len_capture}")
    print(f"  INFO  Pakete > {ETH_RAHMEN_MAX} Byte (Kernel-Offload/GRO): {ueber_rahmen}")


# ---------------------------------------------------------------------------
# 5) Zigbee-Laengenschranken (IEEE-Maximum und FCS-Beleg)
# ---------------------------------------------------------------------------

def pruefe_zigbee_laengen(df: pd.DataFrame) -> None:
    """Thesen im Text: Snaplen 255 liegt oberhalb der IEEE-Maximallaenge 127
    (keine Kuerzung zu erwarten) und wpan-nofcs speichert Frames ohne die
    2-Byte-FCS.

    Beleg fuer Letzteres ist der ACK-Frame: er hat immer genau 5 Byte
    (Frame Control, Sequenznummer, FCS). Ohne FCS muss JEDER ACK 3 Byte haben,
    und kein anderer Frame darf so kurz sein. Das ist staerker als nur
    "kuerzester Frame = 3 Byte", weil es den Frametyp mitprueft.
    """
    _kopf(5, "Zigbee: Laengenschranken")
    zmin, zmax, gesamt = 999, 0, 0
    n_ack, ack_andere_laenge, kurz_kein_ack = 0, 0, 0
    for p in sorted(EXTRACTED_ZIGBEE_DIR.glob("*/*/*.csv")):
        d = pd.read_csv(p, usecols=["frame_len", "wpan_frame_type"],
                        dtype={"wpan_frame_type": str}, low_memory=False)
        gesamt += len(d)
        zmin = min(zmin, int(d.frame_len.min()))
        zmax = max(zmax, int(d.frame_len.max()))
        # wpan_frame_type steht als Hex-Text in der CSV, z. B. "0x0002"
        # (Basis 16 nimmt das Praefix "0x" mit; Frametypen sind 0-7).
        typ = d["wpan_frame_type"].map(lambda v: int(v, 16) if isinstance(v, str) and v else -1)
        ist_ack = typ == WPAN_TYP_ACK
        n_ack += int(ist_ack.sum())
        ack_andere_laenge += int((ist_ack & (d.frame_len != ACK_OHNE_FCS)).sum())
        kurz_kein_ack += int((~ist_ack & (d.frame_len <= ACK_OHNE_FCS)).sum())

    soll = _pakete_soll(df, "ZIGBEE")
    print(f"  INFO  Frames gesamt: {gesamt};  Laengen {zmin}-{zmax} Byte; ACK-Frames: {n_ack}")
    pruefe(gesamt == soll, f"alle {soll} Zigbee-Frames laut capinfos gelesen", f"gelesen {gesamt}")
    pruefe(zmax <= IEEE_MAX, f"max {zmax} <= {IEEE_MAX} Byte (IEEE-Maximum)")
    pruefe(n_ack > 0 and ack_andere_laenge == 0,
           f"alle {n_ack} ACK-Frames haben {ACK_OHNE_FCS} Byte (5-Byte-ACK ohne 2-Byte-FCS, wpan-nofcs)",
           f"{ack_andere_laenge} ACKs mit anderer Laenge")
    pruefe(kurz_kein_ack == 0, f"Frames mit <= {ACK_OHNE_FCS} Byte sind ausschliesslich ACKs",
           f"{kurz_kein_ack} andere Frames")


# ---------------------------------------------------------------------------
# 6) Hash-Re-Verifikation der Rohdateien
# ---------------------------------------------------------------------------

def pruefe_hashes(df: pd.DataFrame) -> None:
    """These im Text: die SHA-256-Hashes dienen als Nachweis, dass die
    Rohdateien unveraendert bleiben. Hier werden sie neu gerechnet und gegen
    capture_meta.csv verglichen -- derselbe Vergleich belegt auch, dass ein in
    Wireshark hinterlegter Schluessel die Dateien nicht veraendert.

    Bezug ist capture_meta.csv aus dem letzten Lauf von Schritt 0; belegt ist
    damit "unveraendert seit diesem Lauf"."""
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
    pruefe(not abweichungen,
           f"{len(df)} Dateien neu gehasht, SHA-256 = capture_meta.csv (letzter Lauf von Schritt 0)",
           f"{len(abweichungen)} Abweichungen: {abweichungen[:3]}")


def main() -> int:
    df = pd.read_csv(CAPTURE_META_CSV)
    print(f"capture_meta.csv: {len(df)} Zeilen")
    pruefe_zeitordnung(df)
    pruefe_kanalabdeckung(df)
    pruefe_snaplen_interface(df)
    pruefe_eth_kuerzung(df)
    pruefe_zigbee_laengen(df)
    pruefe_hashes(df)

    print()
    if fehler:
        print(f"{fehler} Abweichungen -- nicht weitermachen, bevor sie geklaert sind.")
        return 1
    print("Alle Pruefungen bestanden.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
