#!/usr/bin/env python3
"""Stufe 2, Teil B: aufbereitete Paketdaten.

Nimmt die 64 Paket-CSVs aus Stufe 1 und macht sie auswertbar. Es werden
KEINE Merkmale gebildet und keine Pakete inhaltlich gefiltert - dieselben
Pakete, nur sortiert, zeitlich indiziert und auf den auswertbaren Bereich
beschnitten.

Umgesetzt werden die Konsequenzen aus den bisherigen Stufen:

    K1   nach Zeitstempel sortieren. In fuenf ETH0-Aufnahmen ist die
         Dateireihenfolge nicht streng monoton; ohne Sortierung entstehen
         negative Interarrival-Zeiten.
    K2   Zeitstempel als ganzzahlige Nanosekunden. float64 hat bei
         Epoch-Werten um 1,79e18 nur rund 256 ns Aufloesung, die ETH0-Daten
         sind aber nanosekundengenau.
    K12  auf das Gueltigkeitsfenster beschneiden. Ausserhalb liegen keine
         Daten beider Kanaele; Merkmale waeren dort strukturell leer.
    K29  Retransmissions markieren. Sie tragen denselben NWK-Frame-Counter
         wie das Original und wuerden sonst als zusaetzliche Ereignisse
         zaehlen. Sie werden NICHT geloescht, nur gekennzeichnet.

Neue Spalten (an die vorhandenen angehaengt, damit die Herkunft erhalten
bleibt):

    epoch_ns           Zeitstempel als ganzzahlige Nanosekunden
    t_rel_s            Sekunden seit valid_from des Runs
    iat_s              Abstand zum vorherigen Paket derselben Datei
    pkt_index          Position nach der Sortierung, 0-basiert
    is_retransmission  nur Zigbee: Frame-Counter schon einmal dagewesen

Ausgabe:
    pipeline_output/prepared/eth/<condition>/<run>/<condition>_<run>_ETH0.csv
    pipeline_output/prepared/zigbee/<condition>/<run>/<condition>_<run>_ZIGBEE.csv
    pipeline_output/prepared/prepare_manifest.csv
"""

from __future__ import annotations

import csv
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import (EXTRACTED_ETH_DIR, EXTRACTED_ZIGBEE_DIR,
                           PREPARED_DIR, PREPARED_ETH_DIR, PREPARED_ZIGBEE_DIR,
                           ensure_dirs, validate_paths)

NS = 1_000_000_000

RUN_INDEX_CSV = PREPARED_DIR / "run_index.csv"
MANIFEST_CSV = PREPARED_DIR / "prepare_manifest.csv"

NEUE_SPALTEN = ["epoch_ns", "t_rel_s", "iat_s", "pkt_index"]


def load_windows() -> dict[tuple[str, str], tuple[int, int]]:
    """(condition, run) -> (valid_from_ns, valid_to_ns) fuer auswertbare Runs."""
    with RUN_INDEX_CSV.open(encoding="utf-8") as fh:
        return {(r["condition"], r["run"]): (int(r["valid_from_ns"]), int(r["valid_to_ns"]))
                for r in csv.DictReader(fh)
                if str(r["usable"]).strip().lower() == "true"}


def to_ns(text: str) -> int:
    """Epoch-Sekunden als Text in ganzzahlige Nanosekunden (K2).

    Ueber Decimal statt float, damit die Nanosekunden erhalten bleiben.
    """
    return int(Decimal(text) * NS)


def markiere_retransmissions(zeilen: list[dict]) -> int:
    """Setzt is_retransmission je Zigbee-Frame und liefert deren Zahl (K29).

    Eine Retransmission traegt denselben NWK-Frame-Counter wie das Original.
    Der Zaehler ist je Sender eindeutig, deshalb wird auf (Quelle, Zaehler)
    geprueft. Frames ohne Sicherheitsheader haben keinen Zaehler; bei ihnen
    bleibt die Spalte leer, weil sich die Frage dort nicht stellen laesst.
    """
    gesehen: set[tuple[str, str]] = set()
    anzahl = 0
    for zeile in zeilen:
        counter = zeile.get("zbee_sec_counter", "")
        if not counter:
            zeile["is_retransmission"] = ""
            continue
        schluessel = (zeile.get("wpan_src16", ""), counter)
        wiederholung = schluessel in gesehen
        gesehen.add(schluessel)
        zeile["is_retransmission"] = wiederholung
        anzahl += wiederholung
    return anzahl


def aufbereiten(quelle: Path, ziel: Path, fenster: tuple[int, int],
                ist_zigbee: bool) -> dict:
    """Eine Paket-CSV sortieren, beschneiden, indizieren und schreiben."""
    valid_from, valid_to = fenster

    with quelle.open(encoding="utf-8") as fh:
        leser = csv.DictReader(fh)
        spalten = list(leser.fieldnames or [])
        zeilen = list(leser)

    eingelesen = len(zeilen)

    # K2: Zeitstempel einmal exakt umrechnen, danach nur noch damit rechnen.
    for zeile in zeilen:
        zeile["epoch_ns"] = to_ns(zeile["frame_time_epoch"])

    # K1: stabil nach Zeit sortieren. Die Dateireihenfolge bleibt bei
    # gleichen Zeitstempeln erhalten.
    unsortiert = sum(1 for a, b in zip(zeilen, zeilen[1:])
                     if b["epoch_ns"] < a["epoch_ns"])
    zeilen.sort(key=lambda z: z["epoch_ns"])

    # K12: auf das Gueltigkeitsfenster beschneiden.
    vor_fenster = sum(1 for z in zeilen if z["epoch_ns"] < valid_from)
    nach_fenster = sum(1 for z in zeilen if z["epoch_ns"] > valid_to)
    zeilen = [z for z in zeilen if valid_from <= z["epoch_ns"] <= valid_to]

    # Zeitindex und Paketabstand auf den verbleibenden Paketen.
    vorheriges = None
    for index, zeile in enumerate(zeilen):
        zeile["t_rel_s"] = f"{(zeile['epoch_ns'] - valid_from) / NS:.9f}"
        zeile["iat_s"] = ("" if vorheriges is None
                          else f"{(zeile['epoch_ns'] - vorheriges) / NS:.9f}")
        zeile["pkt_index"] = index
        vorheriges = zeile["epoch_ns"]

    retransmissions = markiere_retransmissions(zeilen) if ist_zigbee else 0

    ausgabespalten = spalten + NEUE_SPALTEN + (["is_retransmission"] if ist_zigbee else [])
    ziel.parent.mkdir(parents=True, exist_ok=True)
    with ziel.open("w", encoding="utf-8", newline="") as fh:
        schreiber = csv.DictWriter(fh, fieldnames=ausgabespalten)
        schreiber.writeheader()
        schreiber.writerows(zeilen)

    return {
        "n_eingelesen": eingelesen,
        "n_geschrieben": len(zeilen),
        "n_vor_fenster": vor_fenster,
        "n_nach_fenster": nach_fenster,
        "n_rueckwaertsschritte": unsortiert,
        "n_retransmissions": retransmissions,
        "max_iat_s": max((float(z["iat_s"]) for z in zeilen if z["iat_s"]), default=0.0),
        "erstes_t_rel_s": zeilen[0]["t_rel_s"] if zeilen else "",
        "letztes_t_rel_s": zeilen[-1]["t_rel_s"] if zeilen else "",
    }


def main() -> None:
    validate_paths()
    ensure_dirs()
    windows = load_windows()

    manifest = []
    for kanal, quellordner, zielordner, endung in (
            ("eth0", EXTRACTED_ETH_DIR, PREPARED_ETH_DIR, "ETH0"),
            ("zigbee", EXTRACTED_ZIGBEE_DIR, PREPARED_ZIGBEE_DIR, "ZIGBEE")):
        for quelle in sorted(quellordner.glob(f"*/*/*_{endung}.csv")):
            condition, run = quelle.parent.parent.name, quelle.parent.name
            fenster = windows.get((condition, run))
            if fenster is None:
                print(f"   uebersprungen (nicht auswertbar): {condition}/{run}")
                continue
            ziel = zielordner / condition / run / quelle.name
            ergebnis = aufbereiten(quelle, ziel, fenster, kanal == "zigbee")
            manifest.append({"channel": kanal, "condition": condition, "run": run,
                             **ergebnis})
            print(f"   {kanal:<7}{condition + '/' + run:<16}"
                  f"{ergebnis['n_eingelesen']:>8} -> {ergebnis['n_geschrieben']:>8}")

    with MANIFEST_CSV.open("w", encoding="utf-8", newline="") as fh:
        schreiber = csv.DictWriter(fh, fieldnames=list(manifest[0].keys()))
        schreiber.writeheader()
        schreiber.writerows(manifest)

    ein = sum(m["n_eingelesen"] for m in manifest)
    aus = sum(m["n_geschrieben"] for m in manifest)
    print(f"\n{len(manifest)} Dateien: {ein} Pakete eingelesen, {aus} geschrieben "
          f"({ein - aus} ausserhalb des Gueltigkeitsfensters)")
    print(f"Manifest: {MANIFEST_CSV}")


if __name__ == "__main__":
    main()
