#!/usr/bin/env python3
"""Erzeugt die Zahlen der Arbeit als LaTeX-Makros.

Damit steht keine Kennzahl doppelt: sie wird aus den Pipeline-Ausgaben
berechnet und als \\newcommand geschrieben. Aendert sich der Datensatz,
aendert ein Lauf dieses Skripts alle Stellen in der Arbeit gleichzeitig.

Aufruf:
    python analysis_pipeline/make_thesis_numbers.py                 -> pipeline_output/thesis/zahlen.tex
    python analysis_pipeline/make_thesis_numbers.py <zielpfad.tex>  -> dorthin
    ... --alte-behalten   Makros, deren Quelle in diesem Lauf fehlt, aus der
                          vorhandenen Zieldatei uebernehmen

--alte-behalten gibt es wegen des Neustarts ab Stufe 3: die Analyse-JSONs und
Modellmetriken liegen nur noch im Archiv. Ohne die Option fehlten deren
Makros, und die Thesis wuerde nicht mehr uebersetzen. Uebernommene Makros
stehen in einem eigenen, gekennzeichneten Block und werden beim Lauf
aufgelistet - sie sind NICHT neu berechnet.

Im Text dann z. B.  \\NVibrOhneLabel  statt einer harten Zahl.
Benoetigt \\usepackage{xspace} in der Praeambel.
"""

from __future__ import annotations

import argparse
import collections
import csv
import json
import re
import statistics
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import (PREPARED_DIR, PREPARED_ZIGBEE_DIR, ANALYSIS_DIR, THESIS_DIR,
                           EVALUATION_DIR, QC_DIR, CAPTURE_META_CSV, E7_BEDINGUNGEN,
                           HOLDOUT_BEDINGUNGEN, STRESSTEST_BEDINGUNGEN, NICHT_ENTWICKLUNG,
                           ist_entwicklung)
from prepare.build_eval_reference import COUPLING_WINDOW_S, MATCH_TOLERANCE_S
from prepare.build_busy_intervals import PRE_ROLL_S, POST_ROLL_S
from prepare.build_zigbee_ground_truth import (DEVICES as ZIGBEE_GERAETE, ABNAHME_DT_MIN_S,
                                               ABNAHME_DT_MAX_S, ABNAHME_AUSSCHLUSS)

NS = 10 ** 9
GT = PREPARED_DIR / "ground_truth"

# BEZUGSMENGEN (27.10.2026). Die Rollen stehen zentral in utils/configs.py.
#   Gesamt (ohne E7)   alles, was read() liefert: 13 Baselines, 30 Ereignisruns,
#                      Holdout E-W-B-GEN, Stresstest E-COMBI (45 Runs). Makros
#                      ohne Zusatz "Entwicklung" beziehen sich darauf, sofern der
#                      Kommentar nichts anderes sagt (Aufbereitung, Referenz-
#                      bildung, Qualitaet: dort zaehlt jede Aufnahme).
#   Entwicklung        43 Runs (ist_entwicklung); Makros mit Zusatz "Entwicklung"
#                      und alle Raten/Pausen des Analysekapitels.
#   Holdout/Stresstest einzeln benannt (NRunsHoldout, NRunsStresstest).
# Korrektur 27.10.2026: vorher zaehlten NRunsEntwicklung, NPaketeEntwicklung und
# die Zigbee-/ETH-Raten nur E-W-B-GEN heraus; E-COMBI blieb faelschlich in der
# Entwicklungsmenge (44 statt 43 Runs; Median der Zigbee-Ereignisrate 1,04
# statt 1,05 Pakete/s).
HOLDOUT = set(HOLDOUT_BEDINGUNGEN)

# Zeitfenster, in dem eine Erschuetterung als Folge eines Kontaktwechsels gilt.
KOPPLUNG_S = 10.0

# Abnahme der Zigbee-Ground-Truth gegen die API: Toleranz und Ausschlussmenge
# kommen aus prepare/build_zigbee_ground_truth.py (ABNAHME_*), dieselben wie
# in helper_zigbee_ground_truth.py.

# Uhrenabweichung Sniffer <-> Systemuhr: nur Runs mit genug zugeordneten
# Meldungen fuer eine Trendgerade.
FENSTER_S = 40.0


def read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as fh:
        # E7-Bestaetigungslaeufe (FF2) gehoeren nicht zum FF1-Datensatz der Arbeit
        return [r for r in csv.DictReader(fh) if r.get("condition") not in E7_BEDINGUNGEN]


def de(wert, nachkomma: int = 0) -> str:
    """Zahl in deutscher Schreibweise: Komma als Dezimaltrenner,
    schmales Leerzeichen als Tausendertrenner. Negative Werte mit echtem
    Minuszeichen statt Bindestrich."""
    if wert < 0:
        return "$-$" + de(-wert, nachkomma)
    if nachkomma:
        text = f"{wert:,.{nachkomma}f}".replace(",", "\x00").replace(".", ",")
        return text.replace("\x00", "\\,")
    return f"{int(round(wert)):,}".replace(",", "\\,")


zahlen: dict[str, str] = {}


def setze(name: str, wert, nachkomma: int = 0) -> None:
    zahlen[name] = de(wert, nachkomma)


# ---------------------------------------------------------------- Quellen
run_index = read(PREPARED_DIR / "run_index.csv")
events = [e for e in read(GT / "events.csv") if e["kind"] == "sensor_event"]
marker = [e for e in read(GT / "events.csv") if e["kind"] == "context_marker"]
api = read(GT / "api_events.csv")
ev = read(GT / "eval_events.csv")
busy = read(GT / "busy_intervals.csv")
manifest = read(PREPARED_DIR / "prepare_manifest.csv")

# ---------------------------------------------------------------- Aufnahmen
# Zahl der Rohdateien (beide Kanaele) aus Schritt 0; check_capture_meta.py prueft
# sie gegen dataset/ und gibt sie mit demselben Makronamen aus.
capture_meta = read(CAPTURE_META_CSV) if CAPTURE_META_CSV.exists() else []
if capture_meta:
    setze("NCaptureDateien", len(capture_meta))
if run_index:
    setze("NRuns", len(run_index))
    setze("NRunsEntwicklung", sum(1 for r in run_index if ist_entwicklung(r["condition"])))
    setze("NRunsEntwicklungBaseline",
          sum(1 for r in run_index if ist_entwicklung(r["condition"]) and r["condition"].startswith("B-")))
    setze("NRunsEntwicklungEreignis",
          sum(1 for r in run_index if ist_entwicklung(r["condition"]) and not r["condition"].startswith("B-")))
    setze("NRunsHoldout", sum(1 for r in run_index if r["condition"] in HOLDOUT_BEDINGUNGEN))
    setze("NRunsStresstest", sum(1 for r in run_index if r["condition"] in STRESSTEST_BEDINGUNGEN))
    # Nicht auswertbare Runs (fehlender Kanal, leeres Fenster) haben keine
    # Dauern und bleiben bei den Verlustzahlen aussen vor.
    nutzbar = [r for r in run_index if str(r["usable"]).strip().lower() == "true"]
    # Verlust bezieht sich auf die Ethernet-Dauer (loss_* in run_index.csv).
    verlust = [float(r["loss_start_s"]) + float(r["loss_end_s"]) for r in nutzbar]
    setze("VerlustMax", max(verlust), 2)
    setze("VerlustMedian", statistics.median(verlust), 2)
    setze("NRunsOhneVerlust", sum(1 for v in verlust if v == 0))
    # Relativ, damit kurze und lange Aufnahmen vergleichbar sind (sec:gueltigkeitsfenster):
    # je Aufnahme als Anteil der Ethernet-Dauer, gesamt als Anteil der Summe aller Dauern.
    anteil = [100 * v / float(r["eth_duration_s"]) for v, r in zip(verlust, nutzbar)]
    setze("VerlustAnteilMedian", statistics.median(anteil), 1)
    setze("VerlustAnteilMax", max(anteil), 1)
    # zwei Nachkommastellen: der Wert liegt bei 0,075 %, mit einer Stelle wuerde
    # daraus 0,1 und damit derselbe Wert wie der Paketanteil.
    setze("VerlustAnteilGesamt",
          100 * sum(verlust) / sum(float(r["eth_duration_s"]) for r in nutzbar), 2)
    # Getrennt davon: was vom Zigbee-Mitschnitt ausserhalb des Fensters liegt.
    verlust_zb = [float(r["zigbee_duration_s"]) - float(r["valid_duration_s"])
                  for r in nutzbar]
    setze("VerlustZigbeeMax", max(verlust_zb), 2)
    setze("VerlustZigbeeMedian", statistics.median(verlust_zb), 2)

# ---------------------------------------------------------------- Handlungsebene
if events:
    setze("NSensorereignisse", len(events))                     # Gesamt ohne E7 (inkl. Holdout, Stresstest, B-SESSION)
    setze("NSensorereignisseEntwicklung",
          sum(1 for e in events if ist_entwicklung(e["condition"])))   # 200 gelabelte Sensorereignisse der 43 Runs
    setze("NKontextmarker", len(marker))
    # Kleinster Abstand eines Labels zum Rand des Gueltigkeitsfensters
    # (aus run_gt.csv; traegt die "rund 38 s"-Aussage der Ground Truth).
    run_gt_zeilen = read(GT / "run_gt.csv")
    margins = [float(r["min_margin_s"]) for r in run_gt_zeilen
               if r.get("min_margin_s") not in ("", None)]
    if margins:
        setze("LabelRandabstandMin", min(margins), 1)
    je_aktion = collections.Counter(e["action"] for e in events)
    for aktion, name in (("window_open", "NFensterAuf"), ("window_close", "NFensterZu"),
                         ("motion", "NBewegung"), ("shock", "NErschuetterung")):
        setze(name, je_aktion.get(aktion, 0))
    setze("NRunsMitEreignissen", len({(e["condition"], e["run"]) for e in events}))

# ---------------------------------------------------------------- Meldungsebene
if api:
    sensor = [a for a in api if a["kind"] == "sensor_report"]
    setze("NApiMeldungen", len(api))
    setze("NSensormeldungen", len(sensor))
    setze("NSystemmeldungen", sum(1 for a in api if a["kind"] == "system_message"))
    setze("NApiUnbekannt", sum(1 for a in api if a["kind"] == "unknown"))
    # Verzoegerung Geraeteereignis -> Zustellung beim Long-Poll-Client. Nur
    # LatestMotion traegt einen Geraetezeitstempel der Zentrale; beide Zeiten
    # sind UTC, die Zustellzeit stammt von der Systemuhr des Pi.
    verzug = [int(a["received_epoch_ns"]) / NS
              - datetime.fromisoformat(a["device_event_utc"].replace("Z", "+00:00")).timestamp()
              for a in sensor if a["device_event_utc"]]
    if verzug:
        setze("NApiMitGeraetezeit", len(verzug))
        setze("ApiVerzugMin", min(verzug), 3)
        setze("ApiVerzugMedian", statistics.median(verzug), 3)
        setze("ApiVerzugMax", max(verzug), 3)
    # Nicht aus api_events zaehlen: Baselines mit Long-Poll, aber ohne Meldung
    # kommen dort nicht vor. Massgeblich ist das Flag im Run-Bericht.
    run_gt = read(GT / "run_gt.csv")
    if run_gt:
        mit = sum(1 for r in run_gt if str(r["has_longpoll_gt"]).strip().lower() == "true")
        setze("NRunsMitLongpoll", mit)
        setze("NRunsOhneLongpoll", len(run_gt) - mit)

# ---------------------------------------------------------------- Bewertungsreferenz
if ev:
    setze("NEvalZeilen", len(ev))
    setze("NMitLabel", sum(1 for r in ev if r["origin"] == "labeled"))
    setze("NOhneLabel", sum(1 for r in ev if r["origin"] == "unlabeled"))
    # Meldungsquelle je Run (seit der Zigbee-Ground-Truth, 26.09.)
    for quelle, name in (("api", "Api"), ("zigbee", "Zigbee")):
        setze(f"NEvalZeilen{name}", sum(1 for r in ev if r["reference_source"] == quelle))
        setze(f"NRunsQuelle{name}", len({(r["condition"], r["run"]) for r in ev
                                         if r["reference_source"] == quelle}))
    setze("NVibrOhneLabelZigbee",
          sum(1 for r in ev if r["event_role"] == "onset" and r["origin"] == "unlabeled"
              and r["reference_source"] == "zigbee"))

    onsets = [r for r in ev if r["event_role"] == "onset"]
    setze("NEpisoden", len(onsets))
    setze("NVibrMitLabel", sum(1 for r in onsets if r["origin"] == "labeled"))
    setze("NVibrOhneLabel", sum(1 for r in onsets if r["origin"] == "unlabeled"))
    je_klasse = collections.Counter(r["event_class"] for r in onsets)
    setze("NShockEigenstaendig", je_klasse.get("shock_standalone", 0))
    setze("NShockVomOeffnen", je_klasse.get("shock_from_open", 0))
    setze("NShockVomSchliessen", je_klasse.get("shock_from_close", 0))

    # Runs, in denen Erschuetterungen ohne Label auftreten
    setze("NRunsVibrOhneLabel",
          len({(r["condition"], r["run"]) for r in onsets if r["origin"] == "unlabeled"}))

    # Parameter der Zusammenfuehrung
    setze("ToleranzZuordnung", MATCH_TOLERANCE_S)
    setze("FensterKopplung", COUPLING_WINDOW_S)
    # Begruendung der Toleranz: groesster gemessener Abstand Meldung <-> Label
    # und kleinster Abstand zweier gleichartiger Handlungen im selben Run.
    deltas = [abs(float(r["match_delta_s"])) for r in ev if r["match_delta_s"] != ""]
    if deltas:
        setze("ZuordnungAbstandMax", max(deltas), 1)
    # Vorzeichenbehaftet: Meldung minus Label. Negativ = die Meldung kam vor
    # dem Tastendruck (Label-Nachlauf); traegt den Satz "mehrere Sekunden
    # versetzt" in 5.4.1. Gleiche Rechnung in helper_eval_reference.py (W19).
    signiert = [float(r["match_delta_s"]) for r in ev if r["match_delta_s"] != ""]
    if signiert:
        setze("LabelMeldungAbstandMin", min(signiert), 1)
        setze("LabelMeldungAbstandMax", max(signiert), 1)
        setze("NLabelNachMeldung", sum(1 for d in signiert if d < 0))
    labels_je_run = collections.defaultdict(list)
    for e in events:
        labels_je_run[(e["condition"], e["run"], e["action"])].append(int(e["epoch_ns"]))
    spannen = [(b - a) / NS for zeiten in labels_je_run.values()
               for a, b in zip(sorted(zeiten), sorted(zeiten)[1:])]
    if spannen:
        setze("DurchgangAbstandMin", min(spannen), 1)

    # Dauer der Erschuetterungsepisoden (Ausloesung -> Rueckstellung). Ersetzt
    # die frueheren Werte aus der archivierten Analyse. Eigenstaendige Episoden
    # zeigen den Zeitgeber des Sensors; die laengsten Episoden entstehen, wenn
    # das Fenster waehrend einer laufenden Episode geschlossen wird.
    episoden: dict[str, dict[str, int]] = collections.defaultdict(dict)
    klasse_je_episode: dict[str, str] = {}
    for r in ev:
        if r["event_role"] in ("onset", "restore"):
            episoden[r["episode_id"]][r["event_role"]] = int(r["event_epoch_ns"])
            klasse_je_episode[r["episode_id"]] = r["event_class"]
    dauer = {e: (t["restore"] - t["onset"]) / NS for e, t in episoden.items()
             if "onset" in t and "restore" in t}
    eigen = [d for e, d in dauer.items() if klasse_je_episode[e] == "shock_standalone"]
    if eigen:
        setze("RestoreStandaloneMin", min(eigen), 1)
        setze("RestoreStandaloneMax", max(eigen), 1)
    if dauer:
        setze("RestoreRetriggerMax", max(dauer.values()), 1)
        setze("NEpisodenVerlaengert", sum(1 for d in dauer.values() if d > 35))
    abstaende = [float(r["prev_contact_delta_s"]) for r in ev
                 if r.get("prev_contact_delta_s") not in (None, "")]
    if abstaende:
        setze("KopplungAbstandMin", min(abstaende), 2)
        setze("KopplungAbstandMax", max(abstaende), 2)

    # Kopplung: je Kontaktwechsel ausgeloest / maskiert / gar nicht
    je_run = collections.defaultdict(list)
    for r in ev:
        je_run[(r["condition"], r["run"])].append(r)
    n = collections.Counter()
    for reihen in je_run.values():
        reihen.sort(key=lambda r: int(r["event_epoch_ns"]))
        kontakte = [r for r in reihen if r["report_level"] == "contact"]
        vib = [r for r in reihen if r["report_level"] == "vibration"]
        for k in kontakte:
            t = int(k["event_epoch_ns"])
            if any(v["event_role"] == "onset" and 0 < int(v["event_epoch_ns"]) - t
                   <= KOPPLUNG_S * NS for v in vib):
                n["ausgeloest"] += 1
                continue
            davor = [v for v in vib if int(v["event_epoch_ns"]) < t]
            n["maskiert" if davor and davor[-1]["event_role"] == "onset" else "ohne"] += 1
    setze("NKontaktwechsel", sum(n.values()))
    setze("NKopplungAusgeloest", n["ausgeloest"])
    setze("NKopplungMaskiert", n["maskiert"])
    setze("NKopplungOhne", n["ohne"])
    if sum(n.values()):
        for k, name in (("ausgeloest", "AnteilKopplungAusgeloest"),
                        ("maskiert", "AnteilKopplungMaskiert"),
                        ("ohne", "AnteilKopplungOhne")):
            setze(name, 100 * n[k] / sum(n.values()))

# ---------------------------------------------------------------- Nullverteilung
if busy and run_index:
    fenster = {(r["condition"], r["run"]): (int(r["valid_from_ns"]), int(r["valid_to_ns"]))
               for r in run_index}
    je_run = collections.defaultdict(list)
    for b in busy:
        je_run[(b["condition"], b["run"])].append((int(b["from_ns"]), int(b["to_ns"])))
    frei = dauer = 0.0
    for key, (a, z) in fenster.items():
        dauer += (z - a) / NS
        vereint: list[list[int]] = []
        for von, bis in sorted(je_run.get(key, [])):
            if vereint and von <= vereint[-1][1]:
                vereint[-1][1] = max(vereint[-1][1], bis)
            else:
                vereint.append([von, bis])
        frei += (z - a - sum(b - a2 for a2, b in vereint)) / NS
    setze("NSperrintervalle", len(busy))
    setze("VorlaufSperre", PRE_ROLL_S)
    setze("NachlaufSperre", POST_ROLL_S)
    # no_reference heisst seit 26.09. so (vorher no_api_reference: damals
    # wurden alle A/C-Ereignisruns ganz gesperrt).
    setze("NSperrenOhneReferenz",
          sum(1 for b in busy if b["reason"] in ("no_reference", "no_api_reference")))
    setze("NSperrenSnifferLoss", sum(1 for b in busy if b["reason"] == "sniffer_loss"))
    anteile = []
    for key, (a, z) in fenster.items():
        sl = sorted((int(b["from_ns"]), int(b["to_ns"])) for b in busy
                    if (b["condition"], b["run"]) == key and b["reason"] == "sniffer_loss")
        vereint_sl: list[list[int]] = []
        for von, bis in sl:
            if vereint_sl and von <= vereint_sl[-1][1]:
                vereint_sl[-1][1] = max(vereint_sl[-1][1], bis)
            else:
                vereint_sl.append([von, bis])
        if vereint_sl:
            anteile.append(sum(b - a2 for a2, b in vereint_sl) / (z - a))
    if anteile:
        setze("SnifferLossMaxAnteil", 100 * max(anteile))
    # Preis der Sperre wegen Mitschnittverlust: freie Zeit, die ohne die
    # sniffer_loss-Intervalle zusaetzlich zur Verfuegung stuende.
    frei_ohne_sl = 0.0
    for key, (a, z) in fenster.items():
        vereint3: list[list[int]] = []
        for von, bis in sorted((int(b["from_ns"]), int(b["to_ns"])) for b in busy
                               if (b["condition"], b["run"]) == key
                               and b["reason"] != "sniffer_loss"):
            if vereint3 and von <= vereint3[-1][1]:
                vereint3[-1][1] = max(vereint3[-1][1], bis)
            else:
                vereint3.append([von, bis])
        frei_ohne_sl += (z - a - sum(b - a2 for a2, b in vereint3)) / NS
    setze("SnifferLossPreisMin", (frei_ohne_sl - frei) / 60, 1)
    # Laengste Spanne einer einzelnen Counter-Luecke (letzter Frame vor bis
    # erster Frame nach der Luecke).
    spannen_luecke = [(int(g["t_nachher_ns"]) - int(g["t_vorher_ns"])) / NS
                      for g in read(GT / "zigbee_counter_gaps.csv")]
    if spannen_luecke:
        setze("SnifferLossSpanneMax", max(spannen_luecke))
    setze("FreieZeitStunden", frei / 3600, 1)
    setze("AnteilFreieZeit", 100 * frei / dauer)
    run_gt2 = {(r["condition"], r["run"]): int(r["n_sensor_events"])
               for r in read(GT / "run_gt.csv")}
    frei_baseline = 0.0
    for key, (a, z) in fenster.items():
        if run_gt2.get(key, 0):
            continue
        vereint2: list[list[int]] = []
        for von, bis in sorted(je_run.get(key, [])):
            if vereint2 and von <= vereint2[-1][1]:
                vereint2[-1][1] = max(vereint2[-1][1], bis)
            else:
                vereint2.append([von, bis])
        frei_baseline += (z - a - sum(b - a2 for a2, b in vereint2)) / NS
    if frei:
        setze("AnteilFreieZeitBaselines", 100 * frei_baseline / frei)

# ---------------------------------------------------------------- Zigbee-Ground-Truth
# Aus prepare/build_zigbee_ground_truth.py (26.09.). Die Abnahme rechnet
# dieselbe 1:1-Zuordnung wie helper_zigbee_ground_truth.py; der Helper ist
# die Pruefung, hier werden nur die Zahlen fuer die Arbeit gebildet. Seit
# 14.10.2026 ohne E-COMBI (ABNAHME_AUSSCHLUSS), vorher 28 Runs, 254/252/251.
zb = read(GT / "zigbee_events.csv")
zb_runs = read(GT / "zigbee_run_gt.csv")
zb_gaps = read(GT / "zigbee_counter_gaps.csv")
if zb_runs:
    setze("NZigbeeRuns", len(zb_runs))
    setze("NZigbeeMeldungen", len(zb))
    setze("NZigbeeMeldungenBaselines", sum(1 for z in zb if z["condition"].startswith("B-")))
    setze("NBaselineRuns", sum(1 for r in zb_runs if r["condition"].startswith("B-")))
    luecken = [g for g in zb_gaps if g["art"] == "luecke"]
    setze("NZigbeeLuecken", len(luecken))
    setze("NZigbeeLueckenRuns", len({(g["condition"], g["run"]) for g in luecken}))
    setze("NZigbeeLueckenFrames", sum(int(g["n_fehlend"]) for g in luecken))
    setze("NZigbeeZeitUnsicher", sum(1 for z in zb if z["zeit_unsicher"] == "True"))
    # Meldungen, die auf der Annahme "Ruhezustand vor dem ersten Statusframe"
    # beruhen, und Statusframes ohne Bitwechsel (periodische Statusberichte).
    setze("NZigbeeStartannahme", sum(1 for z in zb if z["startannahme"] == "True"))
    setze("NZigbeeStatusOhneWechsel", sum(int(r["n_status_ohne_wechsel"]) for r in zb_runs))
    setze("NZigbeeRetransmissions", sum(int(r["n_retransmissions"]) for r in zb_runs))

# Takt der periodischen Statusberichte, gemessen in B-LONG (24 h ohne
# Ereignis, also jeder dieser Frames ohne Zustandswechsel). Ohne Schluessel
# bestimmt, ueber Geraet und Framelaenge: Supervisionsbericht des
# Fenster-/Erschuetterungssensors 52 B, Statusbericht des Bewegungsmelders 51 B.
# Wiederholungen (gleicher Counter) zaehlen nur einmal.
lang = PREPARED_ZIGBEE_DIR / "B-LONG" / "run01" / "B-LONG_run01_ZIGBEE.csv"
if lang.exists():
    eui_je_rolle = {d["role"]: eui for eui, d in ZIGBEE_GERAETE.items()}
    for rolle, laenge, name in (("contact_vibration", "52", "SupervisionTaktKontaktMin"),
                                ("motion", "51", "StatusTaktBewegungMin")):
        zeiten, gesehen = [], set()
        for z in read(lang):
            if (z["zbee_sec_src64"] == eui_je_rolle[rolle] and z["frame_len"] == laenge
                    and z["zbee_sec_counter"] not in gesehen):
                gesehen.add(z["zbee_sec_counter"])
                zeiten.append(int(z["epoch_ns"]))
        if len(zeiten) > 1:
            setze(name, statistics.median(b - a for a, b in zip(zeiten, zeiten[1:])) / NS / 60, 1)

    ref_runs = {(r["condition"], r["run"]) for r in read(GT / "run_gt.csv")
                if str(r["has_longpoll_gt"]).strip().lower() == "true"
                and r["condition"] not in ABNAHME_AUSSCHLUSS}
    api_s = [a for a in api if a["kind"] == "sensor_report"
             and (a["condition"], a["run"]) in ref_runs]
    zb_s = [z for z in zb if (z["condition"], z["run"]) in ref_runs]
    gruppen = collections.defaultdict(lambda: ([], []))
    for a in api_s:
        gruppen[(a["condition"], a["run"], a["service"], a["state_value"])][0].append(a)
    for z in zb_s:
        gruppen[(z["condition"], z["run"], z["service"], z["state_value"])][1].append(z)
    deltas = []
    for key, (aa, zz) in gruppen.items():
        kandidaten = sorted(
            (abs(dt), i, j, dt)
            for i, a in enumerate(aa) for j, z in enumerate(zz)
            for dt in [(int(a["received_epoch_ns"]) - int(z["frame_epoch_ns"])) / NS]
            if ABNAHME_DT_MIN_S <= dt <= ABNAHME_DT_MAX_S)
        ua, uz = set(), set()
        for _, i, j, dt in kandidaten:
            if i in ua or j in uz:
                continue
            ua.add(i); uz.add(j); deltas.append(dt)
    setze("NAbnahmeRuns", len(ref_runs))
    setze("NAbnahmeApi", len(api_s))
    setze("NAbnahmeAbgeleitet", len(zb_s))
    setze("NAbnahmeZugeordnet", len(deltas))
    setze("NAbnahmeApiOhneFrame", len(api_s) - len(deltas))
    setze("NAbnahmeAbgeleitetOhneApi", len(zb_s) - len(deltas))
    if deltas:
        setze("AbnahmeVerzugMin", min(deltas), 2)
        setze("AbnahmeVerzugMedian", statistics.median(deltas), 3)
        setze("AbnahmeVerzugMax", max(deltas), 2)

# ---------------------------------------------------------------- Uhren
# Der Zigbee-Sniffer uebernimmt die Systemzeit nur beim ersten Frame und
# zaehlt dann mit seinem eigenen Zeitgeber weiter (sniffer_file/
# nrf802154_sniffer.py, correct_time); eth0 laeuft auf der Systemuhr.
# Quelle ist die freigegebene Drift-QC (NEW_analysis_captures/
# analyse_clock_drift.py -> pipeline_output/qc/clock_drift/, eingefrorener
# Stand 04.10.2026, docs/clock_drift_qc.md): Theil-Sen-Steigung von
# offset = Systemzeit - Zigbee-Zeit ueber die Laufzeit, Hauptquelle je Run,
# nur belastbare Fits (Entwicklungssatz plus Live-Kontrolllauf). Negativ =
# die Sniffer-Uhr laeuft voraus. Makros als Betrag; die Richtung steht im
# Text. Die fruehere Schaetzung (gewoehnliche Regression auf API-Zustellung
# minus Funkframe, 161 ppm) ist damit abgeloest.
DRIFT_DIR = QC_DIR / "clock_drift"
drift = read(DRIFT_DIR / "drift_je_run.csv") if (DRIFT_DIR / "drift_je_run.csv").exists() else []
if drift:
    haupt = [r for r in drift if r["hauptquelle"] == "True"]
    gut = [r for r in haupt if r["belastbar"] == "True"]
    ppm = [float(r["drift_theilsen_ppm"]) for r in gut]
    median_ppm = statistics.median(ppm)
    setze("UhrDriftPpm", abs(median_ppm))
    setze("UhrDriftPpmMin", min(abs(x) for x in ppm), 1)
    setze("UhrDriftPpmMax", max(abs(x) for x in ppm), 1)
    setze("UhrDriftRuns", len(gut))
    setze("UhrDriftRunsEntwicklung", sum(1 for r in gut if r["art"] != "live"))
    setze("UhrDriftRunsGleicheRichtung",
          sum(1 for x in ppm if (x < 0) == (median_ppm < 0)))
    ohne_referenz = [r for r in haupt if r["art"] != "live"
                     and r["grund"].startswith("keine gemeinsame Referenz")]
    setze("UhrDriftRunsOhneReferenz", len(ohne_referenz))
    setze("UhrDriftRunsNichtBelastbar",
          sum(1 for r in haupt if r["art"] != "live" and r["belastbar"] != "True")
          - len(ohne_referenz))
    # Aufgelaufener Versatz am Ende der laengsten kurzen Aufnahme (alle ausser
    # B-LONG und B-LONG-A; die Bewegungsaufnahmen dauern bis rund 25 min).
    kurz = [float(r["zigbee_duration_s"]) for r in run_index
            if str(r["usable"]).strip().lower() == "true"
            and not r["condition"].startswith("B-LONG")]
    kurz_max = max(kurz) if kurz else 900.0
    setze("DauerKurzMaxMinuten", kurz_max / 60)
    setze("UhrDriftSekundenKurz", abs(median_ppm) * 1e-6 * kurz_max, 2)
    setze("UhrDriftSekundenProStunde", abs(median_ppm) * 1e-6 * 3600, 1)
    setze("UhrDriftSekundenProTag", abs(median_ppm) * 1e-6 * 86400, 1)
    setze("UhrDriftMsJeFenster", abs(median_ppm) * 1e-6 * FENSTER_S * 1000, 1)
if (DRIFT_DIR / "drift_aufnahmeende.csv").exists():
    aufnahmeende = {r["condition"]: r for r in read(DRIFT_DIR / "drift_aufnahmeende.csv")}
    if "B-LONG" in aufnahmeende:
        # Schranke aus dem Aufnahmeende der 24-h-Baseline: letzter Zigbee-
        # Stempel nach dem Sniffer-Stopp (hart), kein Fit.
        setze("UhrDriftLongUeberhang",
              float(aufnahmeende["B-LONG"]["letzter_zigbee_stempel_minus_sniffer_stopp_s"]), 1)
        setze("UhrDriftLongSchranke",
              abs(float(aufnahmeende["B-LONG"]["drift_schranke_hart_ppm"])))
for r in run_index:
    if r["condition"] == "B-LONG":
        setze("LongZigbeeMehrdauer",
              float(r["zigbee_duration_s"]) - float(r["eth_duration_s"]), 1)

# ---------------------------------------------------------------- Paketdaten
if manifest:
    setze("NPaketeGesamt", sum(int(m["n_eingelesen"]) for m in manifest))
    setze("NPaketeAufbereitet", sum(int(m["n_geschrieben"]) for m in manifest))
    setze("NPaketeEntwicklung", sum(int(m["n_geschrieben"]) for m in manifest
                                    if ist_entwicklung(m["condition"])))
    setze("NRetransmissions", sum(int(m["n_retransmissions"]) for m in manifest))

# Retransmissions (K29) und Funkverlust je Knoten aus den aufbereiteten
# Zigbee-Dateien. Ersetzt die frueheren Retransmission-Abstaende aus
# signatures.json der archivierten Analyse.
#   Abstand: jede Wiederholung zur VORANGEHENDEN Aussendung desselben Frames
#            (gleiche Kurzadresse, gleicher Security-Counter), nicht zum
#            Original - bei mehrfacher Wiederholung ist das der Abstand
#            zwischen zwei Sendeversuchen.
#   Verlust: fehlende Counter-Werte je Quellgeraet (EUI-64) im Fenster, wie
#            loss_frames in analyze_traffic.py, hier nach Rolle aufgeteilt.
zb_dateien = sorted(PREPARED_ZIGBEE_DIR.glob("*/*/*_ZIGBEE.csv"))
if zb_dateien:
    rolle_je_eui = {eui: d["role"] for eui, d in ZIGBEE_GERAETE.items()}
    abstaende_ms: list[float] = []
    wiederholungen: collections.Counter = collections.Counter()
    fehlend_je_rolle: collections.Counter = collections.Counter()
    for pfad in zb_dateien:
        zuletzt: dict[tuple[str, str], int] = {}
        zaehler_je_eui: dict[str, set[int]] = collections.defaultdict(set)
        for z in read(pfad):
            if not z["zbee_sec_counter"]:
                continue
            schluessel = (z["wpan_src16"], z["zbee_sec_counter"])
            t = int(z["epoch_ns"])
            if z["is_retransmission"] == "True":
                abstaende_ms.append((t - zuletzt[schluessel]) / 1e6)
                wiederholungen[(pfad.name, schluessel)] += 1
            zuletzt[schluessel] = t
            if z["zbee_sec_src64"]:
                zaehler_je_eui[z["zbee_sec_src64"]].add(int(z["zbee_sec_counter"]))
        for eui, werte in zaehler_je_eui.items():
            werte = sorted(werte)
            fehlend_je_rolle[rolle_je_eui.get(eui, "coordinator")] += sum(
                b - a - 1 for a, b in zip(werte, werte[1:]))
    if abstaende_ms:
        setze("RetransAbstandMinMs", min(abstaende_ms), 1)
        setze("RetransAbstandMedianMs", statistics.median(abstaende_ms), 1)
        setze("RetransAbstandMaxMs", max(abstaende_ms), 1)
        je_anzahl = collections.Counter(wiederholungen.values())
        setze("NRetransFrames", len(wiederholungen))
        setze("NRetransFramesEinmal", je_anzahl.get(1, 0))
        setze("NRetransFramesZweimal", je_anzahl.get(2, 0))
        setze("NRetransFramesDreimal", je_anzahl.get(3, 0))
        setze("NRetransMaxWiederholungen", max(je_anzahl))
    setze("NFunkverlustKoordinator", fehlend_je_rolle["coordinator"])
    setze("NFunkverlustBewegung", fehlend_je_rolle["motion"])
    setze("NFunkverlustKontakt", fehlend_je_rolle["contact_vibration"])

# ---------------------------------------------------------------- Verkehrsanalyse (Teil 1)
# Kennzahlen aus analyze_traffic.py fuer das Kapitel "Analyse des
# Netzwerkverkehrs" (Umfang und Qualitaet). Ergaenzt 25.09.
traffic = read(ANALYSIS_DIR / "traffic_volume.csv")
if traffic:
    setze("NPaketeBeschnitten", sum(int(r["cut_total"]) for r in traffic))
    setze("NPaketeBeschnittenAnteil",
          100 * sum(int(r["cut_total"]) for r in traffic)
          / sum(int(r["pcap_packets"]) for r in traffic), 1)

    zigbee = [r for r in traffic if r["channel"] == "ZIGBEE"]
    eth = [r for r in traffic if r["channel"] == "ETH0"]
    setze("NPaketeZigbeeFenster", sum(int(r["window_packets"]) for r in zigbee))
    setze("NPaketeEthFenster", sum(int(r["window_packets"]) for r in eth))

    # Funkseitiger Verlust (Zaehlerluecken; untere Schranke, nur gesicherte
    # Frames -- siehe counter_gaps() in analyze_traffic.py).
    setze("NFunkverlustFrames", sum(int(r["loss_frames"]) for r in zigbee))
    setze("NFunkverlustRuns", sum(1 for r in zigbee if int(r["loss_frames"]) > 0))
    setze("NFunkverlustRunsOhne", sum(1 for r in zigbee if int(r["loss_frames"]) == 0))
    setze("FunkverlustMaxLuecke", max(int(r["loss_max_gap"]) for r in zigbee))

    # Paketraten je Kanal (gegen die Gueltigkeitsfensterdauer gerechnet).
    # Zigbee GETRENNT nach Baselines und Ereignis-Runs (Korrektur 25.09.):
    # die frueheren RateZigbee*-Makros mischten beide Gruppen, wurden im
    # Text aber als "Baseline-Raten" zitiert - die hohen Werte stammten
    # aus Ereignisaufnahmen.
    # Kapitel Analyse rechnet ausschliesslich auf dem Entwicklungssatz: Holdout
    # (E-W-B-GEN) und Stresstest (E-COMBI) bleiben bei Raten und Pausen aussen
    # vor (Korrektur 28.09.: Holdout; Korrektur 27.10.: auch E-COMBI, vorher
    # faelschlich enthalten).
    zigbee_entw = [r for r in zigbee if ist_entwicklung(r["condition"])]
    eth_entw = [r for r in eth if ist_entwicklung(r["condition"])]
    zb_base = sorted(float(r["window_rate_per_s"]) for r in zigbee
                     if r["condition"].startswith("B-"))
    zb_event = sorted(float(r["window_rate_per_s"]) for r in zigbee_entw
                      if not r["condition"].startswith("B-"))
    eth_raten = sorted(float(r["window_rate_per_s"]) for r in eth_entw)
    setze("RateZigbeeMin", zb_base[0], 2)
    setze("RateZigbeeMedian", statistics.median(zb_base), 2)
    setze("RateZigbeeMax", zb_base[-1], 2)
    setze("RateZigbeeEreignisMin", zb_event[0], 2)
    setze("RateZigbeeEreignisMedian", statistics.median(zb_event), 2)
    setze("RateZigbeeEreignisMax", zb_event[-1], 2)
    setze("RateEthMin", eth_raten[0], 2)
    setze("RateEthMedian", statistics.median(eth_raten), 2)
    setze("RateEthMax", eth_raten[-1], 2)

    # ETH-Rate je Konfiguration: der Client verdreifacht die Rate grob
    # (A -> B), die offene App legt jeweils zusaetzlich auf (A -> C, B -> D).
    def konfiguration(condition: str) -> str:
        if condition == "B-LONG-A":
            return "A"
        if condition in ("B-LONG", "B-SESSION") or condition in NICHT_ENTWICKLUNG:
            return "B"          # Holdout/Stresstest sind hier bereits herausgefiltert
        return condition.rsplit("-", 1)[-1]

    je_cfg: dict[str, list[float]] = collections.defaultdict(list)
    for r in eth_entw:
        je_cfg[konfiguration(r["condition"])].append(float(r["window_rate_per_s"]))
    for cfg in ("A", "B", "C", "D"):
        if je_cfg.get(cfg):
            setze(f"RateEthMedian{cfg}", statistics.median(je_cfg[cfg]), 2)

    # Unsortierte Eingabedateien (K1): Anzahl Dateien und Pakete.
    unsort = [int(r["extract_unsorted_packets"]) for r in traffic
              if r["extract_unsorted_packets"] not in ("", None)
              and int(r["extract_unsorted_packets"]) > 0]
    setze("NDateienUnsortiert", len(unsort))
    setze("NPaketeUnsortiert", sum(unsort))

    # Ausfalldetektor K10: groesste eth0-Pause im gesamten Datensatz.
    # Min/Max der groessten Pause JE RUN zusammen belegen den ~10-s-Takt:
    # die Obergrenze wird nie ueberschritten und in jedem Run fast erreicht.
    setze("EthPauseMax", max(float(r["window_max_iat_s"]) for r in eth_entw), 2)
    setze("EthPauseMinJeRun", min(float(r["window_max_iat_s"]) for r in eth_entw), 2)

# ---------------------------------------------------------------- Verkehrsanalyse (Teil 2)
# Zusammensetzung und Zeitkonstanten aus analyze_event_structure.py.
# Ergaenzt 25.09.
struktur_json = ANALYSIS_DIR / "event_structure.json"
if struktur_json.exists():
    with struktur_json.open(encoding="utf-8") as fh:
        es = json.load(fh)

    setze("AnteilZigbeeProtokoll",
          es["zusammensetzung"]["anteil_protokoll_prozent"], 1)
    jr = es["zusammensetzung"].get("anteil_protokoll_je_run")
    if jr:
        setze("AnteilZigbeeProtokollJeRunMin", jr["min"], 1)
        setze("AnteilZigbeeProtokollJeRunMedian", jr["median"], 1)
        setze("AnteilZigbeeProtokollJeRunMax", jr["max"], 1)
    setze("PollTaktKontakt", es["poll_takt"]["kontakt"]["median"], 2)
    setze("PollTaktMotion", es["poll_takt"]["motion"]["median"], 2)
    setze("FastPollMedian", es["fast_poll"]["fast"]["median"], 2)
    setze("AnteilFastPoll", es["fast_poll"]["anteil_fast_prozent"], 1)
    setze("NachlaufIatMedian", es["fast_poll"]["alle"]["median"], 2)
    setze("HeartbeatPeriode", es["heartbeat"]["median"], 2)
    setze("NHeartbeatIntervalle", es["heartbeat"]["n"])

    setze("RestoreStandaloneMin", es["restore_standalone"]["min"], 1)
    setze("RestoreStandaloneMax", es["restore_standalone"]["max"], 1)
    setze("RestoreRetriggerMax", es["restore_mit_retrigger"]["max"], 1)

    for name, klasse in (("Kontakt", "kontakt"), ("Shock", "shock"),
                         ("Motion", "motion")):
        v = es["label_frame_versatz"][klasse]
        setze(f"LabelFrame{name}Median", v["median"], 2)
        setze(f"LabelFrame{name}Min", v["min"], 2)
        setze(f"LabelFrame{name}Max", v["max"], 2)

    setze("MotionBurstMin", es["motion_doppelburst"]["min"], 2)
    setze("MotionBurstMedian", es["motion_doppelburst"]["median"], 2)
    setze("MotionBurstMax", es["motion_doppelburst"]["max"], 2)

# ---------------------------------------------------------------- Verkehrsanalyse (Teil 3)
# ETH-Struktur aus analyze_eth_structure.py. Ergaenzt 25.09.
# Der 443-Burst-Abstand bekommt BEWUSST kein Makro: er haengt stark an der
# Blockbildungs-Konvention; die Aussage der Arbeit ("kein sauberer
# 300-s-Takt") ist qualitativ.
eth_json = ANALYSIS_DIR / "eth_structure.json"
if eth_json.exists():
    with eth_json.open(encoding="utf-8") as fh:
        et = json.load(fh)
    setze("CloudTaktPortAnteil",
          et["grundtakt_ohne_client"]["anteil_port443_prozent"], 1)
    setze("LongPollZyklus", et["longpoll_zyklus"]["median"], 2)
    setze("LongPollZyklusPakete", et["longpoll_idle_pakete"]["median"])
    setze("LeerlaufblockPaketeMin", et["longpoll_idle_pakete"]["min"])
    setze("LeerlaufblockPaketeMax", et["longpoll_idle_pakete"]["max"])
    setze("ZustellblockPakete", et["zustellung_pakete"]["median"])
    setze("ZustellblockPaketeMin", et["zustellung_pakete"]["min"])
    setze("ZustellblockPaketeMax", et["zustellung_pakete"]["max"])
    setze("EthBlockVorlaufMax", et["block_vorlauf_max_s"], 2)
    setze("LabelBlockVersatzMedian",
          et["label_blockstart_versatz"]["median"], 2)
    raten = et.get("raten_je_konfiguration")
    if raten:
        for cfg in ("A", "B", "C", "D"):
            if cfg in raten:
                setze(f"RateCloudMedian{cfg}", raten[cfg]["p443"], 2)
                if raten[cfg].get("p8444"):
                    setze(f"RateApiMedian{cfg}", raten[cfg]["p8444"], 2)

# ---------------------------------------------------------------- Verkehrsanalyse (Teil 4)
# Signaturen/Anker-Abdeckung aus analyze_signatures.py. Ergaenzt 25.09.
sig_json = ANALYSIS_DIR / "signatures.json"
if sig_json.exists():
    with sig_json.open(encoding="utf-8") as fh:
        sg = json.load(fh)
    setze("AnkerAbdeckung", sg["anker_abdeckung"]["quote_prozent"], 1)
    setze("NMeldungenMitFrame", sg["anker_abdeckung"]["n_mit_frame"])

# ---------------------------------------------------------------- Modellmetriken
# Seit dem Audit-Refactoring (P0-3) schreiben alle Modell-/Validierungsskripte
# ihre Kennzahlen als Artefakte nach pipeline_output/evaluation/. Hier werden
# sie zu Makros, damit die Thesis KEINE dieser Zahlen von Hand traegt.
metrics = read(EVALUATION_DIR / "metrics_v01.csv")
if metrics:
    # LaTeX-Makronamen duerfen keine Ziffern enthalten.
    setnamen = {"A-ZB": "Azb", "A-ZB-strikt": "AzbStrikt", "A-ETH": "Aeth",
                "A-BOTH": "Aboth", "B-ZB": "Bzb", "B-ALL": "Ball"}
    aufgaben = {"detektion": "Detektion", "klassifikation": "Klassifikation"}
    for r in metrics:
        setname = setnamen.get(r["feature_set"])
        aufgabe = aufgaben.get(r["aufgabe"])
        if setname and aufgabe and r.get("macro_f1_mittel"):
            setze(f"{setname}{aufgabe}F", float(r["macro_f1_mittel"]), 3)
            setze(f"{setname}{aufgabe}Std", float(r["macro_f1_std"]), 3)
    # IDS-Fehlalarmseite: die Zeile mit contamination 0,005 als Referenzpunkt.
    for r in metrics:
        if r["aufgabe"] == "einklassenmodell" and r.get("contamination") == "0.005":
            setname = setnamen.get(r["feature_set"])
            if setname:
                setze(f"{setname}FehlalarmProzent", 100 * float(r["fp_rate"]), 3)
                setze(f"{setname}AlarmeProTag", float(r["alarme_pro_tag"]), 1)

inv = read(EVALUATION_DIR / "invarianz_experiment.csv")
for r in inv:
    name = {"klassifikation": "InvarianzKlassifikationF",
            "detektion": "InvarianzDetektionF"}.get(r["aufgabe"])
    if name:
        setze(name, float(r["macro_f1_mittel"]), 3)

anker = read(EVALUATION_DIR / "anker_validierung.csv")
for r in anker:
    name = {"label": "AnkerLabelF", "frame": "AnkerFrameF"}.get(r["anker"])
    if name:
        setze(name, float(r["macro_f1_mittel"]), 3)
if len(anker) == 2:
    setze("AnkerDelta", abs(float(anker[0]["macro_f1_mittel"])
                            - float(anker[1]["macro_f1_mittel"])), 3)
    setze("AnkerVersatzMedian", float(anker[1]["versatz_median_s"]), 2)

fuenf = read(EVALUATION_DIR / "klassifikator_5klassen.csv")
if fuenf:
    r = fuenf[0]
    setze("FuenfKlassenF", float(r["macro_f1_mittel"]), 3)
    setze("FuenfKlassenVerpasst", int(r["verpasst_als_none"]))
    setze("FuenfKlassenFehlalarm", int(r["fehlalarm_none_als_ereignis"]))
    setze("FuenfKlassenNoneFenster", int(r["n_none"]))

gen_json = EVALUATION_DIR / "online_E-W-B-GEN_run01.json"
if gen_json.exists():
    with gen_json.open(encoding="utf-8") as fh:
        g = json.load(fh)
    setze("GenOnlineAnker", g["n_klassifiziert"])
    a = g.get("auswertung")
    if a:
        setze("GenOnlineTypKorrekt", a["n_typ_korrekt"])
        setze("GenOnlineFehldetektion", a["n_fehldetektion"])
        setze("GenWahreEreignisse", a["n_wahre_ereignisse"])
        setze("GenOnlineErfasst", a["n_erfasst"])

# ---------------------------------------------------------------- schreiben
ap = argparse.ArgumentParser()
ap.add_argument("ziel", nargs="?", default=str(THESIS_DIR / "zahlen.tex"))
ap.add_argument("--alte-behalten", action="store_true",
                help="nicht berechnete Makros aus der vorhandenen Zieldatei uebernehmen")
args = ap.parse_args()
ziel = Path(args.ziel)

uebernommen: dict[str, str] = {}
if args.alte_behalten and ziel.exists():
    muster = re.compile(r"\\newcommand\{\\(\w+)\}\{(.*)\\xspace\}")
    for zeile in ziel.read_text(encoding="utf-8").splitlines():
        m = muster.match(zeile.strip())
        if m and m.group(1) not in zahlen:
            uebernommen[m.group(1)] = m.group(2)

ziel.parent.mkdir(parents=True, exist_ok=True)
with ziel.open("w", encoding="utf-8") as fh:
    fh.write("% Automatisch erzeugt von analysis_pipeline/make_thesis_numbers.py\n"
             "% NICHT von Hand aendern - Aenderungen gehen beim naechsten Lauf verloren.\n"
             "% Benoetigt \\usepackage{xspace}.\n\n")
    for name, wert in zahlen.items():
        fh.write(f"\\newcommand{{\\{name}}}{{{wert}\\xspace}}\n")
    if uebernommen:
        fh.write("\n% ---------------------------------------------------------------\n"
                 "% NICHT NEU BERECHNET: aus dem vorherigen Stand uebernommen, weil\n"
                 "% die Quelle in diesem Lauf fehlt (Analyse-JSONs und Modell-\n"
                 "% metriken der archivierten Pipeline). Vor der Abgabe durch\n"
                 "% neue Ergebnisse ersetzen.\n"
                 "% ---------------------------------------------------------------\n")
        for name, wert in uebernommen.items():
            fh.write(f"\\newcommand{{\\{name}}}{{{wert}\\xspace}}\n")

print(f"{ziel}: {len(zahlen)} Makros berechnet, {len(uebernommen)} uebernommen")
for name, wert in zahlen.items():
    print(f"   \\{name:<28}{wert}")
if uebernommen:
    print("\nUEBERNOMMEN (nicht neu berechnet):")
    print("   " + ", ".join(uebernommen))
