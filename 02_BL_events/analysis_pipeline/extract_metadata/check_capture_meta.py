#!/usr/bin/env python3
"""Stichprobenpruefung der Stufe 0: capture_meta.csv.

Prueft nur, schreibt nichts. Ergaenzt analysis_pipeline/extract_metadata/helper_analysis.py,
das sich um strict_time_order und die Kanalabdeckung kuemmert.

Aufruf aus 02_BL_events/:
    python analysis_pipeline/extract_metadata/check_capture_meta.py
"""

from __future__ import annotations

import collections
import csv
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from utils.configs import CAPTURE_META_CSV, DATASET_ROOT
from extract_fields.extract_packets import load_manifest

# Toleranz fuer end_time - start_time gegen duration_s. Die Zeiten werden auf
# Mikrosekunden gekuerzt eingelesen; ein Fehler beim Dezimalkomma oder ein
# vertauschtes Feld liegt um Groessenordnungen darueber.
DAUER_TOLERANZ_S = 0.001

# Erwartungswerte aus den Einzelanalysen der sechs neuen Runs.
# Unabhaengig von der Pipeline mit capinfos/tshark ermittelt.
NEU = {
    ("E-W-A", "run01", "ETH0"): (649, 1085.137),
    ("E-W-A", "run01", "ZIGBEE"): (1147, 1080.984),
    ("E-W-C", "run01", "ETH0"): (1696, 1081.186),
    ("E-W-C", "run01", "ZIGBEE"): (1173, 1084.912),
    ("E-M-C", "run01", "ETH0"): (2180, 1501.106),
    ("E-M-C", "run01", "ZIGBEE"): (1261, 1506.123),
    ("E-S-B", "run03", "ETH0"): (1305, 600.043),
    ("E-S-B", "run03", "ZIGBEE"): (605, 601.446),
    ("E-S-B", "run04", "ETH0"): (1309, 605.521),
    ("E-S-B", "run04", "ZIGBEE"): (627, 604.124),
    ("E-W-B-GEN", "run01", "ETH0"): (2498, 1081.029),
    ("E-W-B-GEN", "run01", "ZIGBEE"): (1141, 1084.843),
}

fehler = 0


def pruefe(bedingung: bool, text: str, detail: str = "") -> None:
    global fehler
    if bedingung:
        print(f"  OK    {text}")
    else:
        fehler += 1
        print(f"  FEHLT {text}" + (f"  -> {detail}" if detail else ""))


def zeit(text: str) -> datetime:
    """capinfos-Zeit 'JJJJ-MM-TT hh:mm:ss.fffffffff', auf Mikrosekunden gekuerzt."""
    return datetime.fromisoformat(text[:26])


def version(text: str) -> str:
    """Versionsnummer aus 'Capinfos (Wireshark) 4.6.6 (...)' bzw. 'TShark ...'."""
    treffer = re.search(r"\d+\.\d+\.\d+", text or "")
    return treffer.group() if treffer else ""


def main() -> int:
    global fehler
    with CAPTURE_META_CSV.open(encoding="utf-8") as fh:
        zeilen = list(csv.DictReader(fh))

    print(f"capture_meta.csv: {len(zeilen)} Datenzeilen\n")

    # Sollwerte aus dem Datensatz ableiten statt hart zu kodieren -
    # frueher stand hier fest "76 Zeilen / 38 Runs" und das Skript meldete
    # nach jeder neuen Aufnahme Fehler (Audit P2-5).
    captures = sorted(p for p in DATASET_ROOT.rglob("*")
                      if p.is_file() and p.suffix.lower() in {".pcap", ".pcapng"})
    soll_gruppen = collections.Counter(
        p.relative_to(DATASET_ROOT).parts[0] for p in captures)
    n_soll = len(captures)
    n_runs = len({p.parent for p in captures})

    print("Struktur")
    pruefe(len(zeilen) == n_soll,
           f"{n_soll} Zeilen ({n_runs} Runs, aus dataset/ abgeleitet)   -> \\NCaptureDateien, \\NRuns",
           f"sind {len(zeilen)}")

    quellen = [z["source_file"] for z in zeilen]
    dubletten = [q for q, n in collections.Counter(quellen).items() if n > 1]
    pruefe(not dubletten, "keine doppelte source_file", f"{len(dubletten)} Dubletten: {dubletten[:3]}")

    # Gleiche Anzahl reicht nicht: eine Zeile zu einer fremden Datei und eine
    # fehlende echte Datei ergaeben ebenfalls n_soll Zeilen.
    soll_quellen = {p.relative_to(DATASET_ROOT).as_posix() for p in captures}
    fehlend = sorted(soll_quellen - set(quellen))
    fremd = sorted(set(quellen) - soll_quellen)
    pruefe(not fehlend and not fremd, "source_file = genau die PCAPs in dataset/",
           f"ohne Zeile: {fehlend[:3]}, ohne Datei: {fremd[:3]}")

    # Kennung und Pfad: dataset/<group>/<condition>/<run>/<condition>_<run>_<channel>.pcap*
    falsch_abgelegt = [z["source_file"] for z in zeilen
                       if z["source_file"].split("/")[:3] != [z["group"], z["condition"], z["run"]]
                       or Path(z["source_file"]).stem.upper()
                       != f"{z['condition']}_{z['run']}_{z['channel']}".upper()]
    pruefe(not falsch_abgelegt, "group/condition/run/channel passen zu Ordner und Dateiname",
           str(falsch_abgelegt[:3]))

    kanaele = collections.defaultdict(list)
    for z in zeilen:
        kanaele[(z["group"], z["condition"], z["run"])].append(z["channel"])
    unvollstaendig = [k for k, v in kanaele.items() if sorted(v) != ["ETH0", "ZIGBEE"]]
    pruefe(not unvollstaendig, f"je Run genau eine ETH0- und eine ZIGBEE-Datei ({len(kanaele)} Runs)",
           str(unvollstaendig[:3]))

    hashes = [z["sha256"] for z in zeilen]
    gleich = [h for h, n in collections.Counter(hashes).items() if n > 1]
    pruefe(not gleich, f"alle {n_soll} sha256 verschieden", f"{len(gleich)} identische Dateien")

    gruppen = collections.Counter(z["group"] for z in zeilen)
    pruefe(gruppen == soll_gruppen,
           f"group-Verteilung wie in dataset/: {dict(sorted(soll_gruppen.items()))}",
           str(dict(gruppen)))

    print("\nEinheitlichkeit des Laufs")
    for spalte in ("capinfos_version", "extracted_at"):
        werte = {z[spalte] for z in zeilen}
        pruefe(len(werte) == 1, f"{spalte} ueberall gleich",
               f"{len(werte)} verschiedene: {sorted(werte)[:3]}")

    # capture_os und capture_application stehen nur im pcapng-Optionsblock.
    # Die Zigbee-Dateien sind einfaches pcap und haben diesen Block nicht,
    # deshalb sind dort beide Felder leer -- das ist kein Fehler.
    eth = [z for z in zeilen if z["channel"] == "ETH0"]
    apps = collections.Counter(z["capture_application"] for z in eth)
    pruefe(len(apps) == 1, f"ETH0: capture_application einheitlich ({list(apps)[0] if apps else '-'})",
           str(dict(apps)))
    oss = collections.Counter(z["capture_os"] for z in eth)
    pruefe(len(oss) == 1, f"ETH0: capture_os einheitlich ({list(oss)[0] if oss else '-'})",
           str(dict(oss)))
    leer = collections.Counter(z["channel"] for z in zeilen if not z["capture_application"])
    pruefe(dict(leer) == {"ZIGBEE": n_runs},
           "capture_application nur bei ZIGBEE leer (pcap ohne Optionsblock)", str(dict(leer)))
    leer_os = collections.Counter(z["channel"] for z in zeilen if not z["capture_os"])
    pruefe(dict(leer_os) == {"ZIGBEE": n_runs},
           "capture_os nur bei ZIGBEE leer (pcap ohne Optionsblock)", str(dict(leer_os)))

    # Stufe 0 (capinfos) und Stufe 1 (tshark) sollen mit derselben
    # Wireshark-Version laufen; der Text nennt eine Version fuer beide.
    cap_versionen = {version(z["capinfos_version"]) for z in zeilen}
    ts_versionen = {version(e["tshark_version"]) for e in load_manifest().values()}
    pruefe(len(cap_versionen) == 1 and cap_versionen == ts_versionen and "" not in cap_versionen,
           f"capinfos-Version = tshark-Version aus Stufe 1 ({', '.join(sorted(cap_versionen))})",
           f"capinfos {sorted(cap_versionen)}, tshark {sorted(ts_versionen)}")

    print("\nKonsistenz der Werte")
    # file_size gegen die Datei selbst: unabhaengig von capinfos. Zeilen ohne
    # Datei meldet schon die Pruefung "genau die PCAPs in dataset/".
    groesse = [z["source_file"] for z in zeilen
               if (DATASET_ROOT / z["source_file"]).is_file()
               and int(z["file_size"]) != (DATASET_ROOT / z["source_file"]).stat().st_size]
    pruefe(not groesse, "file_size = Dateigroesse auf der Platte", str(groesse[:3]))

    leer_lauf = [z["source_file"] for z in zeilen
                 if int(z["packet_count"]) <= 0 or float(z["duration_s"]) <= 0]
    pruefe(not leer_lauf, "packet_count > 0 und duration_s > 0", str(leer_lauf[:3]))

    # Faengt Fehler beim Normalisieren (Dezimalkomma) und vertauschte Felder ab.
    dauer_abw = {z["source_file"]: abs((zeit(z["end_time_local"]) - zeit(z["start_time_local"]))
                                       .total_seconds() - float(z["duration_s"]))
                 for z in zeilen}
    schlecht = {k: v for k, v in dauer_abw.items() if v > DAUER_TOLERANZ_S}
    pruefe(not schlecht,
           f"end_time - start_time = duration_s (max. Abweichung {max(dauer_abw.values()):.6f} s)",
           str(list(schlecht.items())[:3]))

    print("\nKanal-Invarianten")
    # ETH0 ist pcapng und hat KEINEN Snaplen im Dateikopf -- capinfos meldet
    # dort "(not set)". Die 262144 stehen im Interface Description Block und
    # tauchen in dieser Spalte nicht auf. Siehe sec:metadaten.
    erwartet = {
        "ETH0": {"encapsulation": "ether", "snaplen": "(not set)"},
        "ZIGBEE": {"encapsulation": "wpan-nofcs", "snaplen": "255"},
    }
    for kanal, regeln in erwartet.items():
        rows = [z for z in zeilen if z["channel"] == kanal]
        pruefe(len(rows) == n_runs, f"{kanal}: {n_runs} Zeilen", f"sind {len(rows)}")
        for spalte, soll in regeln.items():
            ist = collections.Counter(z[spalte] for z in rows)
            pruefe(set(ist) == {soll}, f"{kanal}: {spalte} ueberall {soll}", str(dict(ist)))
        soll_typ = {"ETH0": ("pcapng", "nanoseconds"), "ZIGBEE": ("pcap", "microseconds")}[kanal]
        for spalte, wert in zip(("file_type", "time_precision"), soll_typ):
            ist = collections.Counter(z[spalte] for z in rows)
            pruefe(set(ist) == {wert}, f"{kanal}: {spalte} ueberall {wert}", str(dict(ist)))

    print("\nOrdnung der Zeitstempel")
    # Kein fester Sollwert: unsortierte Dateien sind kein Fehler (Stufe 2
    # sortiert, K1), sie werden nur sichtbar gemacht.
    werte = collections.Counter(str(z["strict_time_order"]).strip() for z in zeilen)
    pruefe(set(werte) <= {"True", "False"}, "strict_time_order nur True/False", str(dict(werte)))
    zb_unsortiert = [z["source_file"] for z in zeilen
                     if z["channel"] == "ZIGBEE" and str(z["strict_time_order"]).strip() != "True"]
    pruefe(not zb_unsortiert, "ZIGBEE: alle Dateien strikt aufsteigend", str(zb_unsortiert[:3]))
    unsortiert = [z for z in zeilen if str(z["strict_time_order"]).strip().lower() == "false"]
    print(f"  INFO  {len(unsortiert)} Dateien mit strict_time_order = False "
          f"(werden in Stufe 2 sortiert, K1; Rueckspruenge prueft helper_analysis.py)")
    for z in unsortiert:
        print(f"        {z['condition']}/{z['run']}/{z['channel']}")

    print("\nDie sechs neuen Runs gegen die Einzelanalysen")
    for (cond, run, kanal), (pakete, dauer) in NEU.items():
        treffer = [z for z in zeilen
                   if z["condition"] == cond and z["run"] == run and z["channel"] == kanal]
        if len(treffer) != 1:
            fehler += 1
            print(f"  FEHLT {cond}/{run}/{kanal}: {len(treffer)} Zeilen gefunden")
            continue
        z = treffer[0]
        ist_p = int(z["packet_count"])
        ist_d = float(z["duration_s"])
        ok = ist_p == pakete and abs(ist_d - dauer) < 0.01
        marke = "OK   " if ok else "FEHLT"
        if not ok:
            fehler += 1
        print(f"  {marke} {cond}/{run}/{kanal}: {ist_p} Pakete / {ist_d:.3f} s"
              f"   erwartet {pakete} / {dauer:.3f}")

    summe = sum(int(z["packet_count"]) for z in zeilen)
    print(f"\n  INFO  Summe packet_count: {summe}"
          f"   (muss der Zahl 'Pakete eingelesen' aus build_prepared_packets.py entsprechen)")

    print()
    if fehler:
        print(f"{fehler} Abweichungen -- nicht weitermachen, bevor sie geklaert sind.")
        return 1
    print("Alle Pruefungen bestanden.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
