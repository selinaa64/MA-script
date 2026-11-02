#!/usr/bin/env python3
"""Pruefungen zur Section "Zeitbasis und kanaluebergreifende Vergleichbarkeit" (5.3).

Liest nur: pipeline_output/qc/clock_drift/drift_je_run.csv, drift_aufnahmeende.csv,
drift_erwartung.csv (eingefrorener Stand der Drift-QC, analyse_clock_drift.py) und
pipeline_output/prepared/run_index.csv. Schreibt nichts; Exit-Code 1 bei FEHLT.

    1  Datenbasis      genau eine Hauptquelle je Run; kein Holdout (E-W-B-GEN) und
                       kein Stresstest (E-COMBI) in der Tabelle; alle 43 Aufnahmen
                       des Entwicklungssatzes vorhanden
    2  Kriterien       das Flag 'belastbar' folgt aus den Spalten (n_punkte,
                       anteil_der_dauer / spanne_punkte_s, rest_mad_ms,
                       ki95_breite_ppm) nach den Festlegungen vom 04.10.2026
    3  Ergebnis        Kennzahlen der belastbaren Hauptfits mit Makronamen; alle
                       Steigungen mit gleichem Vorzeichen (Zigbee-Zeit voraus)
    4  Aufnahmeende    Baseline-Schranke konsistent mit dem Run-Index (Laufzeit aus
                       zigbee_first/last_ns) und rechnerisch mit dem Ueberhang
    5  Erwartung       drift_erwartung.csv = Median x Dauer

Die Kriterien stehen hier bewusst noch einmal als Konstanten (gleiche Werte wie in
NEW_analysis_captures/analyse_clock_drift.py), damit das Pruefskript ohne scipy,
pandas und die Analysemodule laeuft.

Aufruf aus 02_BL_events/:
    python analysis_pipeline/helper_clock_drift.py
"""
from __future__ import annotations

import collections
import csv
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from utils.configs import FF2_BEDINGUNGEN, PREPARED_DIR, QC_DIR

DRIFT_DIR = QC_DIR / "clock_drift"
NICHT_IM_ENTWICKLUNGSSATZ = ("E-W-B-GEN", "E-COMBI") + tuple(sorted(FF2_BEDINGUNGEN))  # FF2-Bestaetigungslaeufe E7/E1 (21.10.2026; E1 01.11.2026)
N_ENTWICKLUNG_SOLL = 43

# Festlegungen vom 04.10.2026 (analyse_clock_drift.py: MIN_PUNKTE, MIN_ANTEIL,
# MIN_SPANNE_S, MAX_MAD_S, MAX_KI_BREITE_PPM)
MIN_PUNKTE = 5
MIN_ANTEIL = 0.5
MIN_SPANNE_S = 300.0
MAX_MAD_MS = 5.0
MAX_KI_BREITE_PPM = 30.0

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


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def wahr(v: str) -> bool:
    return str(v).strip().lower() == "true"


def main() -> int:
    for name in ("drift_je_run.csv", "drift_aufnahmeende.csv", "drift_erwartung.csv"):
        if not (DRIFT_DIR / name).exists():
            print(f"FEHLT {DRIFT_DIR / name} -- analyse_clock_drift.py noch nicht gelaufen")
            return 1
    tabelle = read_csv(DRIFT_DIR / "drift_je_run.csv")
    ende = read_csv(DRIFT_DIR / "drift_aufnahmeende.csv")
    erwartung = read_csv(DRIFT_DIR / "drift_erwartung.csv")
    run_index = {(r["condition"], r["run"]): r for r in read_csv(PREPARED_DIR / "run_index.csv")}

    # ------------------------------------------------------------ [1]
    _kopf(1, "Datenbasis")
    haupt = [r for r in tabelle if wahr(r["hauptquelle"])]
    je_run = collections.Counter(r["run_name"] for r in haupt)
    pruefe(all(n == 1 for n in je_run.values()) and len(je_run) == len({r["run_name"] for r in tabelle}),
           "genau eine Hauptquelle je Run", str([k for k, n in je_run.items() if n != 1][:3]))
    fremd = [r["run_name"] for r in tabelle if r["run_name"].split("/")[0] in NICHT_IM_ENTWICKLUNGSSATZ]
    pruefe(not fremd, "kein E-W-B-GEN und kein E-COMBI in der Tabelle", str(fremd[:3]))
    entw = [r for r in haupt if r["art"] != "live"]
    live = [r for r in haupt if r["art"] == "live"]
    erwartet = {f"{c}/{r}" for (c, r), z in run_index.items() if c not in NICHT_IM_ENTWICKLUNGSSATZ}
    pruefe({r["run_name"] for r in entw} == erwartet and len(entw) == N_ENTWICKLUNG_SOLL,
           f"alle {N_ENTWICKLUNG_SOLL} Aufnahmen des Entwicklungssatzes vorhanden",
           f"{len(entw)} Zeilen; fehlend {sorted(erwartet - {r['run_name'] for r in entw})[:3]}")
    print(f"  INFO  {len(live)} Live-Laeufe in der Tabelle: {[r['run_name'] for r in live]}")

    # ------------------------------------------------------------ [2]
    _kopf(2, "Belastbarkeitskriterien aus den Spalten nachgerechnet")
    abweichend, n_fit = [], 0
    for r in tabelle:
        if r["drift_theilsen_ppm"] == "":
            if wahr(r["belastbar"]):
                abweichend.append(f"{r['run_name']} ({r['referenzquelle']}): belastbar ohne Fit")
            continue
        n_fit += 1
        n = int(r["n_punkte"])
        anteil, spanne = float(r["anteil_der_dauer"]), float(r["spanne_punkte_s"])
        mad, breite = float(r["rest_mad_ms"]), float(r["ki95_breite_ppm"])
        soll = (n >= MIN_PUNKTE and (anteil >= MIN_ANTEIL or spanne >= MIN_SPANNE_S)
                and mad <= MAX_MAD_MS and breite <= MAX_KI_BREITE_PPM)
        if soll != wahr(r["belastbar"]):
            abweichend.append(f"{r['run_name']} ({r['referenzquelle']}): Spalten sagen {soll}, Flag {r['belastbar']}")
    pruefe(not abweichend, f"'belastbar' folgt bei allen {n_fit} Fits aus den Kriterienspalten",
           "; ".join(abweichend[:3]))
    ohne_grund = [r["run_name"] for r in tabelle if not wahr(r["belastbar"]) and not r["grund"]]
    pruefe(not ohne_grund, "jede nicht belastbare Zeile nennt einen Grund", str(ohne_grund[:3]))

    # ------------------------------------------------------------ [3]
    _kopf(3, "Ergebnis (Quelle der Makros UhrDrift*)")
    gut = [r for r in haupt if wahr(r["belastbar"])]
    ppm = [float(r["drift_theilsen_ppm"]) for r in gut]
    median = statistics.median(ppm)
    pruefe(len(ppm) > 0 and all((x < 0) == (median < 0) for x in ppm),
           f"alle {len(ppm)} belastbaren Hauptfits mit gleichem Vorzeichen"
           + (" (negativ: Zigbee-Zeit laeuft voraus)" if median < 0 else ""),
           f"{sum(1 for x in ppm if (x < 0) != (median < 0))} abweichend")
    gut_entw = [r for r in gut if r["art"] != "live"]
    ohne_ref = [r for r in entw if r["grund"].startswith("keine gemeinsame Referenz")]
    nicht_bel = [r for r in entw if not wahr(r["belastbar"]) and r not in ohne_ref]
    print(f"  Belastbar: {len(gut)} ({len(gut_entw)} Entwicklungssatz, {len(gut) - len(gut_entw)} live); "
          f"Median {median:.1f} ppm, Bereich {min(ppm):.1f} bis {max(ppm):.1f} ppm"
          f"   -> \\UhrDriftRuns, \\UhrDriftRunsEntwicklung, \\UhrDriftPpm, \\UhrDriftPpmMin, \\UhrDriftPpmMax")
    print(f"  Ohne gemeinsame Referenz: {len(ohne_ref)} ({sum(1 for r in ohne_ref if r['art'] == 'baseline')} Baselines, "
          f"{sum(1 for r in ohne_ref if r['art'] != 'baseline')} Ereignisaufnahmen); nicht belastbar: {len(nicht_bel)}"
          f"   -> \\UhrDriftRunsOhneReferenz, \\UhrDriftRunsNichtBelastbar")
    quellen = collections.Counter(r["referenzquelle"] for r in gut)
    print(f"  Hauptquellen der belastbaren Fits: {dict(quellen)}")
    kurz = max(float(r["zigbee_duration_s"]) for (c, _), r in run_index.items()
               if not c.startswith("B-LONG") and wahr(r["usable"]))
    print(f"  Versatz bei {abs(median):.1f} ppm: {abs(median) * 1e-6 * kurz:.3f} s nach {kurz / 60:.1f} min "
          f"(laengste kurze Aufnahme), {abs(median) * 3.6e-3:.2f} s je Stunde, {abs(median) * 86.4e-3:.2f} s je Tag"
          f"   -> \\UhrDriftSekundenKurz, \\DauerKurzMaxMinuten, \\UhrDriftSekundenProStunde, \\UhrDriftSekundenProTag")

    # ------------------------------------------------------------ [4]
    _kopf(4, "Aufnahmeende der Baselines gegen den Run-Index")
    laufzeit_falsch, schranke_falsch = [], []
    for r in ende:
        ri = run_index.get((r["condition"], r["run"]))
        if ri is None:
            laufzeit_falsch.append(f"{r['condition']}/{r['run']} nicht im Run-Index"); continue
        laufzeit = (int(ri["zigbee_last_ns"]) - int(ri["zigbee_first_ns"])) / 1e9
        if abs(laufzeit - float(r["laufzeit_zigbee_s"])) > 0.1:
            laufzeit_falsch.append(f"{r['condition']}/{r['run']}: {laufzeit:.1f} gegen {r['laufzeit_zigbee_s']}")
        # Laufzeit exakt aus dem Run-Index; der Ueberhang steht nur auf 3 Nachkomma-
        # stellen in der CSV, daraus folgen bis zu 0,6 ppm Rundungsabstand.
        ueberhang = float(r["letzter_zigbee_stempel_minus_sniffer_stopp_s"])
        hart = -ueberhang / laufzeit * 1e6
        if abs(hart - float(r["drift_schranke_hart_ppm"])) > 1.0:
            schranke_falsch.append(f"{r['condition']}/{r['run']}: {hart:.1f} gegen {r['drift_schranke_hart_ppm']}")
    pruefe(len(ende) == sum(1 for r in entw if r["art"] == "baseline"),
           f"Schranke fuer alle {len(ende)} Baselines vorhanden")
    pruefe(not laufzeit_falsch, "Zigbee-Laufzeit der Schranke = Run-Index (zigbee_last - zigbee_first)",
           "; ".join(laufzeit_falsch[:3]))
    pruefe(not schranke_falsch, "harte Schranke = -Ueberhang / Laufzeit", "; ".join(schranke_falsch[:3]))
    lang = {r["condition"]: r for r in ende if r["condition"].startswith("B-LONG")}
    for cond, r in sorted(lang.items()):
        print(f"  {cond}: letzter Zigbee-Stempel {float(r['letzter_zigbee_stempel_minus_sniffer_stopp_s']):+.1f} s "
              f"nach dem Sniffer-Stopp, Schranke {float(r['drift_schranke_hart_ppm']):.0f} ppm"
              + ("   -> \\UhrDriftLongUeberhang, \\UhrDriftLongSchranke" if cond == "B-LONG" else ""))
    if "B-LONG" in lang:
        pruefe(float(lang["B-LONG"]["letzter_zigbee_stempel_minus_sniffer_stopp_s"]) > 0
               and float(lang["B-LONG"]["drift_schranke_hart_ppm"]) < 0 and median < 0,
               "B-LONG: Zigbee-Stempel nach dem Stopp, Schranke und Median gleiches Vorzeichen")

    # ------------------------------------------------------------ [5]
    _kopf(5, "Erwartungstabelle")
    falsch = [f"{r['dauer']}: {r['offset_median_belastbar_s']} gegen {median * float(r['sekunden']) / 1e6:.2f}"
              for r in erwartung
              if abs(float(r["offset_median_belastbar_s"]) - median * float(r["sekunden"]) / 1e6) > 0.011]
    pruefe(not falsch, "offset_median_belastbar_s = Median x Dauer fuer alle Zeilen", "; ".join(falsch[:3]))

    print()
    if fehler:
        print(f"{fehler} Abweichungen -- nicht weitermachen, bevor sie geklaert sind.")
        return 1
    print("Alle Pruefungen bestanden.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
