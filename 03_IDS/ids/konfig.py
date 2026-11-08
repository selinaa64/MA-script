#!/usr/bin/env python3
"""Pfade und eingefrorene Festlegungen des FF2-IDS (Spezifikation v1, 19.10.2026).

Alle Eingaben liegen in 02_BL_events/ und werden NUR GELESEN. Ausgaben entstehen
ausschliesslich unter 03_IDS/output/. Die Regelkonstanten der FF1-Pipeline
(Kontext, ACK-Frist, D6) werden importiert, nicht kopiert.

ENTWICKLUNGSDATEN DER FESTLEGUNGEN (keine Unabhaengigkeit behauptet):
    - 8444-Takt 31,31 s, 443-Lebenszeichen 10,00 s, Fehlerschleife: Aufbauabstand
      1,25 s (Median; B-LONG und E7, berichtigt 05.11.2026, vorher 1,33 s):
      Baselines B (docs/baseline_analyse_uebersicht.md, Taktkatalog; B-LONG)
    - Fenster [-0,5; +1,5] s: A3-Latenz und +781-B-Faelle der Entwicklungsruns
      (docs/problem_b_a3.md), Drift (docs/clock_drift_qc.md)
    - Nutzlasttabelle (final): 18 B/D-Ereignisruns (holdout/artefakte/a3_tabelle_primary.csv);
      in E0 seit Protokoll v2 (25.10.2026) nur noch Diagnosezelle 'detektor_insample';
      primaer ist die Out-of-fold-Meldungsart (problem_b/a3/alerts.csv, Tabelle der Testfalte)
    - Entscheidungszeit 4,6 s: FF1 (live_tracker.ENTSCHEIDUNG_NACH_NS)
    Alle Schwellen sind damit an E0 entwickelt; E0-Kennzahlen sind Entwicklungs-
    kennzahlen. Unabhaengig sind nur E1/E7 (nach Einfrieren, siehe docs/).
"""
from __future__ import annotations

import sys
from pathlib import Path

IDS_ROOT = Path(__file__).resolve().parents[1]
BL_ROOT = IDS_ROOT.parent / "02_BL_events"
for p in (BL_ROOT, BL_ROOT / "NEW_analysis_captures", BL_ROOT / "problem_b", BL_ROOT / "features"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from utils.configs import ANALYSIS_NEW_DIR, DATASET_ROOT, E1_BEDINGUNGEN, E7_BEDINGUNGEN, FF2_BEDINGUNGEN, HOLDOUT_DIR, PREPARED_DIR, PREPARED_ETH_DIR, PREPARED_ZIGBEE_DIR, PROBLEM_B_DIR  # noqa: E402
from analyse_kern import ACK_FRIST_NS, KOORDINATOR, KOPPLUNG_TOLERANZ_S, MAC_DATA_REQUEST  # noqa: E402
from build_windows import NACH_NS, VOR_NS  # noqa: E402

SPEZIFIKATION_VERSION = "v1 (2026-10-19)"
OUTPUT_DIR = IDS_ROOT / "output"

# Eingaben (eingefroren, nur gelesen)
MELDUNGEN = PROBLEM_B_DIR / "dedup" / "meldungen.csv"
KANDIDATEN_GT = PROBLEM_B_DIR / "kandidaten_gt.csv"
A3_KANDIDATEN_ROH = PROBLEM_B_DIR / "a3" / "kandidaten_roh.csv"
A3_RUNS = PROBLEM_B_DIR / "a3" / "kandidaten_runs.csv"
A3_TABELLE = HOLDOUT_DIR / "artefakte" / "a3_tabelle_primary.csv"   # final (E7; E0 nur Diagnose)
# Out-of-fold-A3 fuer E0 (Protokoll v2, Abschnitt 14.5): je Falte gelernte Tabellen, die
# OOF-Meldungsart je Testkandidat und die Referenz der Kandidaten (zum Nachrechnen der Tabellen)
A3_TABELLE_FALTEN = PROBLEM_B_DIR / "a3" / "tabelle.csv"
A3_ALERTS_OOF = PROBLEM_B_DIR / "a3" / "alerts.csv"
A3_KANDIDATEN_GT = PROBLEM_B_DIR / "a3" / "kandidaten_gt.csv"
EVENTS_ANKER = ANALYSIS_NEW_DIR / "events" / "events_anker.csv"
API_EVENTS = PREPARED_DIR / "ground_truth" / "api_events.csv"
RUN_INDEX = PREPARED_DIR / "run_index.csv"
SONDERINTERVALLE = ANALYSIS_NEW_DIR / "baseline" / "baseline_sonderintervalle.csv"

NICHT_ENTWICKLUNG = ("E-W-B-GEN", "E-COMBI") + tuple(sorted(FF2_BEDINGUNGEN))   # E7-/E1-/EU-Laeufe nie in E0
from utils import configs as _configs  # noqa: E402
assert set(NICHT_ENTWICKLUNG) == set(_configs.NICHT_ENTWICKLUNG), "Datensatzrollen weichen von utils/configs.py ab"
AUSWERTUNG = "B+D combined"          # A3-Sicht gibt es nur in B und D
A1_SCHEMA = "pooled"
A1_VARIANTE = "B1_trigger"
CONTROLLER_IP = "192.168.4.25"
CLIENT_IP = "192.168.4.1"
PORT_A3 = "8444"
PORT_A2 = "443"

# Zeitregeln (Spezifikation v1)
FENSTER_VOR_NS = 500_000_000                   # root - 0,5 s
FENSTER_NACH_NS = 1_500_000_000                # root + 1,5 s
ENTSCHEIDUNG_NACH_NS = NACH_NS + ACK_FRIST_NS  # 4,6 s wie der A1-Live-Tracker
FOLGE_NS = NACH_NS                             # induzierte Erschuetterung <= 4,5 s nach Fensterbewegung (R1-Analog)
ZUSTELL_NACHLAUF_NS = 60_000_000_000           # spaetere Zustellung bis +60 s zaehlt als 'verspaetet'

# Beobachtungsqualitaet (passiv, vorab festgelegt; Sensitivitaet +-1 Takt wird berichtet)
A3_PFAD_INAKTIV_NS = 40_000_000_000            # kein 8444-SYN des Clients in 40 s
FEHLERSCHLEIFE_FENSTER_NS = 10_000_000_000     # >= FEHLERSCHLEIFE_MIN Aufbauten in 10 s
FEHLERSCHLEIFE_MIN = 4
ETH0_STILL_NS = 30_000_000_000                 # kein eth0-Paket in 30 s
A2_LUECKE_NS = 30_000_000_000                  # kein 443-Paket in 30 s (nur Kontext, nie Veto)
A1_FUNK_LUECKE_NS = 60_000_000_000             # Counter-Sprung des Knotens in den letzten 60 s
CLIENTLOG_VERFUEGBAR_NS = 40_000_000_000       # Referenz: Zyklus im Client-Log in den letzten 40 s

ZIELKLASSEN = ("window_open", "window_close", "motion", "shock")
SENSORDIENSTE = ("ShutterContact", "VibrationSensor", "LatestMotion")
VARIANTEN = ("IDS0", "IDS0_naiv", "IDS1")

# E7-Bestaetigungslaeufe (Abonnementverfall), Freigabe 21.10.2026. Keine v1-Aenderung:
# dieselben Regeln, Fenster und Indikatoren; nur zusaetzliche Phasen- und Referenz-
# spalten und die Zusatzkennzahl enthaltung_bei_nichtzustellung (ids/e7.py).
E7_OUTPUT_DIR = OUTPUT_DIR / "e7"
E7_PHASEN = ("gueltig", "verfallen", "gestoppt", "erneuert")
E7_VERFALL_SOLL_NS = 24 * 3600 * 1_000_000_000      # Herstellerangabe: maximale Abonnementdauer 24 h
E7_VERFALL_TOLERANZ_NS = 5 * 60 * 1_000_000_000     # H7-a: +-5 min
E7_FEHLERCODE = -32001                                # "No subscription with id" (B-LONG)
NACHLIEFER_FENSTER_NS = 120 * 1_000_000_000         # Nachlieferung: bis 120 s nach der erneuten Subscription
E7_ZEITLINIE = "e7_timeline.csv"
E7_PROZESSLOG = "longpoll_prozess.log"
E7_PROZESSLOG_ERNEUERT = "longpoll_prozess_erneuert.log"
E7_CLIENTLOG = "longpoll_events.jsonl"
E7_CLIENTLOG_ERNEUERT = "longpoll_events_erneuert.jsonl"
