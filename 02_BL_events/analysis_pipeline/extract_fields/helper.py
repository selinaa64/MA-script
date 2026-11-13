#!/usr/bin/env python3
"""Pruefungen zur Subsection "Paketextraktion ohne Netzwerkschluessel" (Stufe 1).

Jede Behauptung des Thesis-Abschnitts ist hier eine eigene Pruefung mit
OK/FEHLT-Ausgabe; bei mindestens einer Abweichung endet das Skript mit
Exit-Code 1 (wie check_capture_meta.py und helper_analysis.py):

    1  pruefe_struktur         je Kanal eine CSV je Rohdatei, Kopfzeile = aktuelle
                               Feldliste, keine verrutschten Zeilen, frame_number
                               1..n lueckenlos, Zeilen = packet_count (capinfos),
                               Provenienz (group/condition/run/channel/source_file)
                               = capture_meta.csv
    2  pruefe_leere_spalten    durchgehend leer sind GENAU tls_record_opaque_type
                               (ETH0) bzw. wpan_src64, wpan_dst64, zbee_nwk_cmd_id
                               (Zigbee); alle anderen Spalten sind befuellt
    3  pruefe_eth_inhalt       genau ein TLS-Record mit undefiniertem Typ (25),
                               Folge der abgeschalteten Desegmentierung; Zaehlung
                               der Records und der Retransmissions je Aufnahme
    4  pruefe_zigbee_inhalt    genau eine PAN-ID, genau drei Quell-Kurzadressen,
                               Zieladressen = diese drei plus Broadcast 0xffff,
                               genau drei Frames ohne PAN-ID und Adressen (E-W-C/run01,
                               Frame-Typ 0x0000), NWK-Quelladresse = MAC-Quelladresse
                               (Single-Hop), alle MAC-Kommandoframes sind Data Requests,
                               max. Framelaenge <= 127 B, jeder ACK 3 B (wpan-nofcs)
    5  pruefe_archivvergleich  falls das Archiv der Extraktion MIT Schluessel
                               vorliegt: alle Spalten ausser zbee_nwk_cmd_id
                               identisch, zbee_nwk_cmd_id dort befuellt

Verteilungen (EtherType, Ports, TLS-Typen, Framelaengen) werden als INFO
ausgegeben; sie sind Befunde fuer Kapitel 6, keine Pruefkriterien.

Nicht mehr hier: Frame-Counter-Luecken, Zeitordnung und Gueltigkeitsfenster
(Stufe 2a/2b und helper_analysis.py decken das ab).

Aufruf aus 02_BL_events/:
    python analysis_pipeline/extract_fields/helper.py

Liest nur; schreibt nichts.
"""
from __future__ import annotations

import collections
import csv
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils.configs import (CAPTURE_META_CSV, EXTRACTED_ETH_DIR, EXTRACTED_ZIGBEE_DIR, FF2_BEDINGUNGEN,
                           OUTPUT_ROOT)
from utils.fields import ETH0_FIELDS, ZIGBEE_FIELDS
from extract_fields.extract_packets import csv_header

VALID_TLS_TYPES = {"20", "21", "22", "23", "24"}   # CCS, Alert, Handshake, AppData, Heartbeat
LEER_SOLL = {"ETH0": {"tls_record_opaque_type"},
             "ZIGBEE": {"wpan_src64", "wpan_dst64", "zbee_nwk_cmd_id"}}
IEEE_MAX = 127            # aMaxPHYPacketSize IEEE 802.15.4
WPAN_TYP_ACK = "0x0002"   # wpan.frame_type: 0 Beacon, 1 Data, 2 Ack, 3 Command
WPAN_TYP_CMD = "0x0003"
WPAN_CMD_DATA_REQUEST = "0x04"
BROADCAST16 = "0xffff"
# Drei Frames einer Aufnahme tragen Frame-Typ 0 (Beacon) ohne PAN-ID und
# Adressen; ohne FCS ist nicht entscheidbar, ob fehlerhaft empfangen oder fremd.
OHNE_ADRESSEN_SOLL = {("E-W-C", "run01"): 3}
ACK_OHNE_FCS = 3
N_PAN_SOLL = 1            # ein eigenes Netz
N_SRC16_SOLL = 3          # Koordinator, Fenster-/Erschuetterungssensor, Bewegungsmelder
N_TLS_TYP25_SOLL = 1      # "einer von rund 133 000 Records" im Text
ARCHIV_MIT_SCHLUESSEL = OUTPUT_ROOT / "_archiv" / "extracted_zigbee_mit_schluessel"

fehler = 0


def pruefe(bedingung: bool, text: str, detail: str = "") -> None:
    global fehler
    if bedingung:
        print(f"  OK    {text}")
    else:
        fehler += 1
        print(f"  FEHLT {text}" + (f"  -> {detail}" if detail else ""))


def _kopf(nr: int, text: str) -> None:
    print(f"\n=== [{nr}] {text} " + "=" * max(1, 60 - len(text)))


def dateien(base: Path) -> list[Path]:
    return sorted(base.glob("*/*/*.csv"))


def lies(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str, keep_default_na=False, low_memory=False)


def meta_je_kanal(meta: pd.DataFrame, kanal: str) -> dict[tuple[str, str], dict]:
    m = meta[meta["channel"] == kanal]
    return {(r.condition, r.run): r._asdict() for r in m.itertuples(index=False)}


# ---------------------------------------------------------------------------
# 1) Struktur und Vollstaendigkeit je Kanal
# ---------------------------------------------------------------------------

def pruefe_struktur(kanal: str, files: list[Path], meta: pd.DataFrame, fields: list) -> None:
    _kopf(1, f"{kanal}: Struktur und Vollstaendigkeit")
    soll = meta_je_kanal(meta, kanal)
    header_soll = csv_header(fields)
    schlecht_header, schlecht_breite, schlecht_nummer, schlecht_prov, schlecht_zeilen = [], [], [], [], []
    gesehen = set()
    zeilen_gesamt = 0

    for f in files:
        with f.open(encoding="utf-8", newline="") as fh:
            reader = csv.reader(fh)
            header = next(reader, [])
            breite = len(header)
            if header != header_soll:
                schlecht_header.append(f.name)
            nummern, prov = [], None
            n = 0
            for row in reader:
                n += 1
                if len(row) != breite:
                    schlecht_breite.append(f.name)
                    break
                d = dict(zip(header, row))
                nummern.append(int(d["frame_number"]))
                p = (d["group"], d["condition"], d["run"], d["channel"], d["source_file"])
                if prov is None:
                    prov = p
                elif p != prov:
                    schlecht_prov.append(f.name)
                    break
        zeilen_gesamt += n
        if nummern != list(range(1, len(nummern) + 1)):
            schlecht_nummer.append(f.name)
        key = (f.parts[-3], f.parts[-2])
        gesehen.add(key)
        erwartet = soll.get(key)
        if erwartet is None:
            schlecht_prov.append(f"{f.name}: kein Eintrag in capture_meta.csv")
            continue
        if n != int(erwartet["packet_count"]):
            schlecht_zeilen.append(f"{f.name}: {n} statt {erwartet['packet_count']}")
        if prov is not None and prov != (erwartet["group"], erwartet["condition"], erwartet["run"],
                                         erwartet["channel"], erwartet["source_file"]):
            schlecht_prov.append(f"{f.name}: Provenienz weicht von capture_meta.csv ab")

    fehlend = sorted(set(soll) - gesehen)
    print(f"  INFO  {len(files)} Dateien, {zeilen_gesamt} Zeilen")
    pruefe(len(files) == len(soll) and not fehlend,
           f"eine CSV je Rohdatei ({len(soll)} laut capture_meta.csv)", f"fehlend: {fehlend[:3]}")
    pruefe(not schlecht_header, "Kopfzeile = aktuelle Feldliste (Provenienz + fields.py)", str(schlecht_header[:3]))
    pruefe(not schlecht_breite, "keine verrutschten Zeilen (Feldzahl = Kopfzeile)", str(schlecht_breite[:3]))
    pruefe(not schlecht_nummer, "frame_number 1..n lueckenlos in jeder Datei", str(schlecht_nummer[:3]))
    pruefe(not schlecht_zeilen, "Zeilen je Datei = packet_count aus capinfos", str(schlecht_zeilen[:3]))
    pruefe(not schlecht_prov, "Provenienz je Zeile = capture_meta.csv (group/condition/run/channel/source_file)",
           str(schlecht_prov[:3]))


# ---------------------------------------------------------------------------
# 2) Leere Spalten
# ---------------------------------------------------------------------------

def pruefe_leere_spalten(kanal: str, files: list[Path]) -> None:
    _kopf(2, f"{kanal}: durchgehend leere Spalten")
    befuellt = collections.Counter()
    spalten: list[str] = []
    for f in files:
        d = lies(f)
        if not spalten:
            spalten = list(d.columns)
        for c in d.columns:
            befuellt[c] += int((d[c] != "").sum())
    leer = {c for c in spalten if befuellt[c] == 0}
    soll = LEER_SOLL[kanal]
    pruefe(leer == soll, f"durchgehend leer sind genau {sorted(soll)}",
           f"leer: {sorted(leer)}")


# ---------------------------------------------------------------------------
# 3) Ethernet-Inhalt
# ---------------------------------------------------------------------------

def pruefe_eth_inhalt(files: list[Path]) -> None:
    _kopf(3, "ETH0: TLS-Records und Retransmissions")
    ethertype, ip_proto, ports, tls = (collections.Counter() for _ in range(4))
    multi_record = ungueltig = 0
    retrans: dict[str, int] = {}
    for f in files:
        d = lies(f)
        ethertype.update(d["eth_type"][d["eth_type"] != ""])
        ip_proto.update(d["ip_proto"][d["ip_proto"] != ""])
        tcp = d[d["tcp_srcport"] != ""]
        ports.update(min(int(a), int(b)) for a, b in zip(tcp["tcp_srcport"], tcp["tcp_dstport"]))
        for v in d["tls_record_content_type"][d["tls_record_content_type"] != ""]:
            teile = v.split("|")
            multi_record += len(teile) > 1
            for x in teile:
                tls[x] += 1
                ungueltig += x not in VALID_TLS_TYPES
        n_re = int((d["tcp_analysis_retransmission"] != "").sum())
        if n_re:
            retrans[f"{f.parts[-3]}/{f.parts[-2]}"] = n_re

    print(f"  INFO  EtherType {dict(ethertype)}; ip_proto {dict(ip_proto)}; "
          f"TCP-Ports (kleinerer) {dict(ports.most_common(4))}")
    print(f"  INFO  TLS-Records {sum(tls.values())} {dict(sorted(tls.items()))}; "
          f"Pakete mit mehreren Records {multi_record}")
    top = sorted(retrans.items(), key=lambda kv: -kv[1])[:3]
    print(f"  INFO  tcp_analysis_retransmission: {sum(retrans.values())} Pakete in "
          f"{len(retrans)} Aufnahmen, groesste {top}  (Zahlen fuer sec:paketpfad_pruefung)")
    pruefe(ungueltig == N_TLS_TYP25_SOLL,
           f"genau {N_TLS_TYP25_SOLL} TLS-Record mit undefiniertem Typ (Folge der abgeschalteten Desegmentierung)",
           f"{ungueltig} ungueltige Record-Typen")


# ---------------------------------------------------------------------------
# 4) Zigbee-Inhalt
# ---------------------------------------------------------------------------

def pruefe_zigbee_inhalt(files: list[Path]) -> None:
    _kopf(4, "Zigbee: PAN-ID, Adressen, Topologie, Framelaengen")
    frame_len, frame_type, src16, dst16, pan, cmd = (collections.Counter() for _ in range(6))
    n_ack = ack_andere = kurz_kein_ack = 0
    n_nwk = nwk_abweichend = 0
    ohne_adressen: collections.Counter = collections.Counter()
    ohne_adressen_typen: collections.Counter = collections.Counter()
    for f in files:
        d = lies(f)
        laenge = d["frame_len"].astype(int)
        frame_len.update(laenge)
        frame_type.update(d["wpan_frame_type"])
        src16.update(d["wpan_src16"][d["wpan_src16"] != ""])
        dst16.update(d["wpan_dst16"][d["wpan_dst16"] != ""])
        pan.update(d["wpan_dst_pan"][d["wpan_dst_pan"] != ""])
        ist_ack = d["wpan_frame_type"] == WPAN_TYP_ACK
        n_ack += int(ist_ack.sum())
        ack_andere += int((ist_ack & (laenge != ACK_OHNE_FCS)).sum())
        kurz_kein_ack += int((~ist_ack & (laenge <= ACK_OHNE_FCS)).sum())
        # Frames ohne PAN-ID und Adressen (ACKs tragen regulaer keine)
        leer = d[~ist_ack & (d["wpan_dst_pan"] == "") & (d["wpan_src16"] == "")
                 & (d["wpan_dst16"] == "")]
        if len(leer):
            ohne_adressen[(f.parts[-3], f.parts[-2])] += len(leer)
            ohne_adressen_typen.update(leer["wpan_frame_type"])
        # Topologie: NWK-Quelle = MAC-Quelle heisst, kein Frame wurde weitergeleitet
        nwk = d[d["zbee_nwk_src"] != ""]
        n_nwk += len(nwk)
        nwk_abweichend += int((nwk["zbee_nwk_src"] != nwk["wpan_src16"]).sum())
        cmd.update(d["wpan_cmd"][d["wpan_frame_type"] == WPAN_TYP_CMD])

    print(f"  INFO  Frames {sum(frame_type.values())}; Typen {dict(frame_type)}; "
          f"Laengen {min(frame_len)}-{max(frame_len)} B, haeufigste {dict(frame_len.most_common(5))}")
    print(f"  INFO  PAN-IDs {dict(pan)}; Quell-Kurzadressen {dict(src16)}; Zieladressen {dict(dst16)}")
    print(f"  INFO  NWK-Frames {n_nwk}; MAC-Kommandoframes {sum(cmd.values())} {dict(cmd)}; "
          f"Frames ohne PAN-ID und Adressen {dict(ohne_adressen)} Typen {dict(ohne_adressen_typen)}")
    pruefe(len(pan) == N_PAN_SOLL, f"genau {N_PAN_SOLL} PAN-ID im gesamten Mitschnitt", str(dict(pan)))
    pruefe(len(src16) == N_SRC16_SOLL, f"genau {N_SRC16_SOLL} Quell-Kurzadressen", str(dict(src16)))
    pruefe(set(dst16) == set(src16) | {BROADCAST16},
           f"Zieladressen sind genau die {N_SRC16_SOLL} Kurzadressen und Broadcast {BROADCAST16}",
           str(sorted(dst16)))
    pruefe(dict(ohne_adressen) == OHNE_ADRESSEN_SOLL and set(ohne_adressen_typen) <= {"0x0000"},
           f"genau {sum(OHNE_ADRESSEN_SOLL.values())} Frames ohne PAN-ID und Adressen "
           f"({', '.join('/'.join(k) for k in OHNE_ADRESSEN_SOLL)}), alle mit Frame-Typ 0x0000",
           f"{dict(ohne_adressen)} Typen {dict(ohne_adressen_typen)}")
    pruefe(n_nwk > 0 and nwk_abweichend == 0,
           f"NWK-Quelladresse = MAC-Quelladresse in allen {n_nwk} NWK-Frames (Single-Hop)",
           f"{nwk_abweichend} abweichend")
    pruefe(set(cmd) == {WPAN_CMD_DATA_REQUEST},
           f"alle {sum(cmd.values())} MAC-Kommandoframes sind Data Requests ({WPAN_CMD_DATA_REQUEST})",
           str(dict(cmd)))
    pruefe(max(frame_len) <= IEEE_MAX, f"max. Framelaenge {max(frame_len)} <= {IEEE_MAX} B")
    pruefe(n_ack > 0 and ack_andere == 0 and kurz_kein_ack == 0,
           f"alle {n_ack} ACK-Frames haben {ACK_OHNE_FCS} B und kein anderer Frame ist so kurz (wpan-nofcs)",
           f"{ack_andere} ACKs mit anderer Laenge, {kurz_kein_ack} kurze Nicht-ACKs")


# ---------------------------------------------------------------------------
# 5) Vergleich mit der archivierten Extraktion MIT Schluessel
# ---------------------------------------------------------------------------

def pruefe_archivvergleich(files: list[Path]) -> None:
    _kopf(5, "Zigbee: Vergleich mit der archivierten Extraktion mit Schluessel")
    if not ARCHIV_MIT_SCHLUESSEL.is_dir():
        print(f"  INFO  {ARCHIV_MIT_SCHLUESSEL} nicht vorhanden; Vergleich uebersprungen "
              f"(einmalig am 09.10.2026 bestanden: 45/45 Dateien identisch ausser zbee_nwk_cmd_id)")
        return
    abweichend, fehlend = [], []
    cmd_id_archiv = 0
    n = 0
    for f in files:
        rel = f.relative_to(EXTRACTED_ZIGBEE_DIR)
        if rel.parts[0] in FF2_BEDINGUNGEN:
            continue  # FF2-Laeufe (E7, E1, EU): keine archivierte Extraktion mit Schluessel (R3, 21.10.2026; erweitert 10.11.2026)
        g = ARCHIV_MIT_SCHLUESSEL / rel
        if not g.exists():
            fehlend.append(str(rel))
            continue
        a, b = lies(f), lies(g)
        cmd_id_archiv += int((b["zbee_nwk_cmd_id"] != "").sum())
        spalten = [c for c in a.columns if c != "zbee_nwk_cmd_id"]
        if list(a.columns) != list(b.columns) or not a[spalten].equals(b[spalten]):
            abweichend.append(str(rel))
        n += 1
    pruefe(not fehlend and not abweichend,
           f"{n} Dateien: alle Spalten ausser zbee_nwk_cmd_id identisch mit der Extraktion mit Schluessel",
           f"fehlend {fehlend[:3]}, abweichend {abweichend[:3]}")
    pruefe(cmd_id_archiv > 0, f"zbee_nwk_cmd_id war mit Schluessel befuellt ({cmd_id_archiv} Zellen), ohne leer")


def main() -> int:
    meta = pd.read_csv(CAPTURE_META_CSV, dtype=str, keep_default_na=False)
    eth = dateien(EXTRACTED_ETH_DIR)
    zb = dateien(EXTRACTED_ZIGBEE_DIR)
    print(f"extracted: {len(eth)} ETH0- und {len(zb)} Zigbee-Dateien")

    pruefe_struktur("ETH0", eth, meta, ETH0_FIELDS)
    pruefe_struktur("ZIGBEE", zb, meta, ZIGBEE_FIELDS)
    pruefe_leere_spalten("ETH0", eth)
    pruefe_leere_spalten("ZIGBEE", zb)
    pruefe_eth_inhalt(eth)
    pruefe_zigbee_inhalt(zb)
    pruefe_archivvergleich(zb)

    print()
    if fehler:
        print(f"{fehler} Abweichungen -- nicht weitermachen, bevor sie geklaert sind.")
        return 1
    print("Alle Pruefungen bestanden.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
