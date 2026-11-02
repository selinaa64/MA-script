#!/usr/bin/env python3
"""Erzeugt die Zahlen der Arbeit als LaTeX-Makros.

Damit steht keine Kennzahl doppelt: sie wird aus den Pipeline-Ausgaben
berechnet und als \\newcommand geschrieben. Aendert sich der Datensatz,
aendert ein Lauf dieses Skripts alle Stellen in der Arbeit gleichzeitig.

Aufruf:
    python analysis_pipeline/make_thesis_numbers.py                 -> pipeline_output/thesis/zahlen.tex
    python analysis_pipeline/make_thesis_numbers.py <zielpfad.tex>  -> dorthin

Jedes Makro traegt eine kurze Bedeutung (Argument `was` von setze); sie steht
als Kommentar ueber dem \\newcommand in zahlen.tex. "45" = alle FF1-Aufnahmen
(43 Entwicklung + Holdout + Stresstest, ohne E7), "43" = Entwicklungssatz.

Bereinigung 01.11.2026: Makros, die in keinem Kapitel der Arbeit vorkommen,
und die Bloecke der archivierten Analyse (event_structure.json,
eth_structure.json, signatures.json, Modellmetriken) samt der Option
--alte-behalten wurden entfernt (Stand davor: Git-Historie).

Im Text dann z. B.  \\NVibrOhneLabel  statt einer harten Zahl.
Benoetigt \\usepackage{xspace} in der Praeambel.
"""

from __future__ import annotations

import argparse
import collections
import csv
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import (PREPARED_DIR, PREPARED_ZIGBEE_DIR, ANALYSIS_DIR, THESIS_DIR,
                           QC_DIR, CAPTURE_META_CSV, E7_BEDINGUNGEN, FF2_BEDINGUNGEN,
                           HOLDOUT_BEDINGUNGEN, STRESSTEST_BEDINGUNGEN,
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
# Abnahme der Zigbee-Ground-Truth gegen die API: Toleranz und Ausschlussmenge
# kommen aus prepare/build_zigbee_ground_truth.py (ABNAHME_*), dieselben wie
# in helper_zigbee_ground_truth.py.


def read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as fh:
        # FF2-Bestaetigungslaeufe (E7_BEDINGUNGEN, E1_BEDINGUNGEN, EU_BEDINGUNGEN) gehoeren nicht zum FF1-Datensatz der Arbeit
        assert E7_BEDINGUNGEN <= FF2_BEDINGUNGEN
        return [r for r in csv.DictReader(fh) if r.get("condition") not in FF2_BEDINGUNGEN]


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


# Eintraege in Schreibreihenfolge: ("abschnitt", Titel) oder ("makro", Name, Wert, Bedeutung)
eintraege: list[tuple] = []
zahlen: dict[str, str] = {}


def abschnitt(titel: str) -> None:
    eintraege.append(("abschnitt", titel))


def setze(name: str, wert, nachkomma: int = 0, was: str = "") -> None:
    """Makro mit Wert und Bedeutung (`was`, ein Satz, mit Einheit und Bezugsmenge)."""
    zahlen[name] = de(wert, nachkomma)
    eintraege.append(("makro", name, zahlen[name], was))


# ---------------------------------------------------------------- Quellen
run_index = read(PREPARED_DIR / "run_index.csv")
events = [e for e in read(GT / "events.csv") if e["kind"] == "sensor_event"]
api = read(GT / "api_events.csv")
ev = read(GT / "eval_events.csv")
busy = read(GT / "busy_intervals.csv")
manifest = read(PREPARED_DIR / "prepare_manifest.csv")

# ---------------------------------------------------------------- Aufnahmen
abschnitt("Aufnahmen und Gueltigkeitsfenster (run_index.csv, capture_meta.csv)")
# Zahl der Rohdateien (beide Kanaele) aus Schritt 0; check_capture_meta.py prueft
# sie gegen dataset/ und gibt sie mit demselben Makronamen aus.
capture_meta = read(CAPTURE_META_CSV) if CAPTURE_META_CSV.exists() else []
if capture_meta:
    setze("NCaptureDateien", len(capture_meta),
          was="Rohdateien (ETH0 + ZIGBEE) der 45 FF1-Aufnahmen")
if run_index:
    setze("NRuns", len(run_index),
          was="FF1-Aufnahmen gesamt: 43 Entwicklung + Holdout + Stresstest, ohne E7")
    setze("NRunsEntwicklung", sum(1 for r in run_index if ist_entwicklung(r["condition"])),
          was="Aufnahmen des Entwicklungssatzes (13 Baselines + 30 Ereignisaufnahmen); liest test_ff1_bilanz_kontrolle.py")
    setze("NRunsHoldout", sum(1 for r in run_index if r["condition"] in HOLDOUT_BEDINGUNGEN),
          was="zurueckgehaltene Holdout-Aufnahmen (E-W-B-GEN); liest test_ff1_bilanz_kontrolle.py")
    setze("NRunsStresstest", sum(1 for r in run_index if r["condition"] in STRESSTEST_BEDINGUNGEN),
          was="Stresstest-Aufnahmen (E-COMBI); liest test_ff1_bilanz_kontrolle.py")
    # Nicht auswertbare Runs (fehlender Kanal, leeres Fenster) haben keine
    # Dauern und bleiben bei den Verlustzahlen aussen vor.
    nutzbar = [r for r in run_index if str(r["usable"]).strip().lower() == "true"]
    # Verlust bezieht sich auf die Ethernet-Dauer (loss_* in run_index.csv).
    verlust = [float(r["loss_start_s"]) + float(r["loss_end_s"]) for r in nutzbar]
    # Relativ, damit kurze und lange Aufnahmen vergleichbar sind (sec:gueltigkeitsfenster):
    # je Aufnahme als Anteil der Ethernet-Dauer.
    anteil = [100 * v / float(r["eth_duration_s"]) for v, r in zip(verlust, nutzbar)]
    setze("VerlustAnteilMedian", statistics.median(anteil), 1,
          was="Median je Aufnahme: Anteil (%) der Ethernet-Aufzeichnungsdauer ausserhalb des gemeinsamen Gueltigkeitsfensters, 45 Aufnahmen")
    setze("VerlustAnteilMax", max(anteil), 1,
          was="groesster Anteil (%) der Ethernet-Aufzeichnungsdauer ausserhalb des Gueltigkeitsfensters, 45 Aufnahmen")
    # Getrennt davon: was vom Zigbee-Mitschnitt ausserhalb des Fensters liegt.
    verlust_zb = [float(r["zigbee_duration_s"]) - float(r["valid_duration_s"])
                  for r in nutzbar]
    setze("VerlustZigbeeMax", max(verlust_zb), 2,
          was="groesste Zeit (s) des Zigbee-Mitschnitts ausserhalb des Gueltigkeitsfensters, 45 Aufnahmen")
    setze("VerlustZigbeeMedian", statistics.median(verlust_zb), 2,
          was="Median (s) der Zigbee-Mitschnittzeit ausserhalb des Gueltigkeitsfensters, 45 Aufnahmen")

# ---------------------------------------------------------------- Handlungsebene
abschnitt("Handlungsprotokoll (events.csv, kind = sensor_event)")
if events:
    setze("NSensorereignisse", len(events),
          was="protokollierte Sensorhandlungen in den 45 FF1-Aufnahmen (inkl. Holdout und Stresstest; B-SESSION hat nur Kontextmarker)")
    setze("NSensorereignisseEntwicklung",
          sum(1 for e in events if ist_entwicklung(e["condition"])),
          was="protokollierte Sensorhandlungen der 43 Entwicklungsaufnahmen; liest test_ff1_bilanz_kontrolle.py")

# ---------------------------------------------------------------- Bewertungsreferenz
abschnitt("Bewertungsreferenz (eval_events.csv): Meldungen, Handlungszuordnung, Episoden")
if ev:
    setze("NEvalZeilen", len(ev),
          was="Referenzmeldungen der Bewertungsreferenz, 45 Aufnahmen (eine Zeile je Sensormeldung)")
    setze("NMitLabel", sum(1 for r in ev if r["origin"] == "labeled"),
          was="Referenzmeldungen, denen eine protokollierte Handlung zugeordnet ist")
    setze("NOhneLabel", sum(1 for r in ev if r["origin"] == "unlabeled"),
          was="Referenzmeldungen ohne Handlung (Rueckstellungen, durch Fensterbewegung ausgeloeste Erschuetterungen)")
    # Meldungsquelle je Run (seit der Zigbee-Ground-Truth, 26.09.)
    quelle_text = {"Api": ("aus der lokalen API (Long-Poll-Zustellung) in Aufnahmen mit aktivem Client",
                           "mit der lokalen API als Meldungsquelle"),
                   "Zigbee": ("aus dem entschluesselten Zigbee-Verkehr in Aufnahmen ohne Client",
                              "mit dem entschluesselten Zigbee-Verkehr als Meldungsquelle")}
    for quelle, name in (("api", "Api"), ("zigbee", "Zigbee")):
        setze(f"NEvalZeilen{name}", sum(1 for r in ev if r["reference_source"] == quelle),
              was=f"Referenzmeldungen {quelle_text[name][0]}")
        setze(f"NRunsQuelle{name}", len({(r["condition"], r["run"]) for r in ev
                                         if r["reference_source"] == quelle}),
              was=f"Ereignisaufnahmen {quelle_text[name][1]}")
    setze("NVibrOhneLabelZigbee",
          sum(1 for r in ev if r["event_role"] == "onset" and r["origin"] == "unlabeled"
              and r["reference_source"] == "zigbee"),
          was="Erschuetterungsausloesungen ohne Handlungslabel (durch Fensterbewegung) in den Aufnahmen mit Zigbee-Meldungsquelle")

    onsets = [r for r in ev if r["event_role"] == "onset"]
    setze("NEpisoden", len(onsets),
          was="Erschuetterungsepisoden (VIBRATION_DETECTED bis NO_VIBRATION), 45 Aufnahmen")
    setze("NVibrOhneLabel", sum(1 for r in onsets if r["origin"] == "unlabeled"),
          was="Erschuetterungsepisoden ohne Handlungslabel, also durch Fensterbewegung ausgeloest, 45 Aufnahmen")
    je_klasse = collections.Counter(r["event_class"] for r in onsets)
    setze("NShockEigenstaendig", je_klasse.get("shock_standalone", 0),
          was="Episoden ohne Kontaktmeldung in den FensterKopplung s davor = eigenstaendige Erschuetterungen (Zielklasse shock), 45 Aufnahmen")
    setze("NShockVomOeffnen", je_klasse.get("shock_from_open", 0),
          was="Episoden mit Kontaktmeldung OPEN in den FensterKopplung s davor (durch Oeffnen ausgeloest), 45 Aufnahmen")
    setze("NShockVomSchliessen", je_klasse.get("shock_from_close", 0),
          was="Episoden mit Kontaktmeldung CLOSED in den FensterKopplung s davor (durch Schliessen ausgeloest), 45 Aufnahmen")

    # Parameter der Zusammenfuehrung
    setze("ToleranzZuordnung", MATCH_TOLERANCE_S,
          was="Toleranz (s) der Zuordnung Handlung <-> Sensormeldung, beidseitig (MATCH_TOLERANCE_S in build_eval_reference.py)")
    setze("FensterKopplung", COUPLING_WINDOW_S,
          was="Zeitfenster (s) vor einer Erschuetterung, in dem eine Kontaktmeldung sie als Folge der Fensterbewegung einordnet (COUPLING_WINDOW_S)")
    # Begruendung der Toleranz: groesster gemessener Abstand Meldung <-> Label
    # und kleinster Abstand zweier gleichartiger Handlungen im selben Run.
    deltas = [abs(float(r["match_delta_s"])) for r in ev if r["match_delta_s"] != ""]
    if deltas:
        setze("ZuordnungAbstandMax", max(deltas), 1,
              was="groesster Betrag (s) des Zeitabstands eines zugeordneten Handlungs-Meldungs-Paares, 45 Aufnahmen")
    labels_je_run = collections.defaultdict(list)
    for e in events:
        labels_je_run[(e["condition"], e["run"], e["action"])].append(int(e["epoch_ns"]))
    spannen = [(b - a) / NS for zeiten in labels_je_run.values()
               for a, b in zip(sorted(zeiten), sorted(zeiten)[1:])]
    if spannen:
        setze("DurchgangAbstandMin", min(spannen), 1,
              was="kleinster Abstand (s) zweier gleichartiger protokollierter Handlungen in derselben Aufnahme, 45 Aufnahmen")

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
        setze("RestoreStandaloneMin", min(eigen), 1,
              was="kuerzeste Dauer (s) einer eigenstaendigen Erschuetterungsepisode von der Ausloesung bis zur Rueckstellung")
        setze("RestoreStandaloneMax", max(eigen), 1,
              was="laengste Dauer (s) einer eigenstaendigen Erschuetterungsepisode von der Ausloesung bis zur Rueckstellung")
    abstaende = [float(r["prev_contact_delta_s"]) for r in ev
                 if r.get("prev_contact_delta_s") not in (None, "")]
    if abstaende:
        setze("KopplungAbstandMin", min(abstaende), 2,
              was="kleinster Abstand (s) von einer Kontaktmeldung zur folgenden Erschuetterung bei Episoden mit Herkunft Fensterbewegung, 45 Aufnahmen")
        setze("KopplungAbstandMax", max(abstaende), 2,
              was="groesster Abstand (s) von einer Kontaktmeldung zur folgenden Erschuetterung bei Episoden mit Herkunft Fensterbewegung, 45 Aufnahmen")

# ---------------------------------------------------------------- Nullverteilung
abschnitt("Ausschlussbereiche fuer Negativbeispiele (busy_intervals.csv)")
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
    setze("NSperrintervalle", len(busy),
          was="Sperrintervalle fuer Negativbeispiele, 45 Aufnahmen (eines je Referenzmeldung plus eines je Counter-Luecke)")
    setze("VorlaufSperre", PRE_ROLL_S,
          was="Sperre (s) vor jeder Referenzmeldung bzw. Counter-Luecke (PRE_ROLL_S in build_busy_intervals.py)")
    setze("NachlaufSperre", POST_ROLL_S,
          was="Sperre (s) nach jeder Referenzmeldung bzw. Counter-Luecke (POST_ROLL_S)")
    setze("NSperrenSnifferLoss", sum(1 for b in busy if b["reason"] == "sniffer_loss"),
          was="Sperrintervalle um erkannte Counter-Luecken der beiden Sensorknoten, 45 Aufnahmen")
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
        setze("SnifferLossMaxAnteil", 100 * max(anteile),
              was="groesster Anteil (%) der gueltigen Aufnahmezeit einer Aufnahme, der durch Sperren um Counter-Luecken belegt ist")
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
    setze("SnifferLossPreisMin", (frei_ohne_sl - frei) / 60, 1,
          was="freie Zeit (min) ueber alle 45 Aufnahmen, die durch die Sperren um Counter-Luecken zusaetzlich wegfaellt")
    # Laengste Spanne einer einzelnen Counter-Luecke (letzter Frame vor bis
    # erster Frame nach der Luecke).
    spannen_luecke = [(int(g["t_nachher_ns"]) - int(g["t_vorher_ns"])) / NS
                      for g in read(GT / "zigbee_counter_gaps.csv")]
    if spannen_luecke:
        setze("SnifferLossSpanneMax", max(spannen_luecke),
              was="laengste Zeitspanne (s) einer Counter-Luecke eines Sensorknotens, vom letzten Frame davor bis zum ersten danach")
    setze("FreieZeitStunden", frei / 3600, 1,
          was="nicht gesperrte gueltige Aufnahmezeit (h) nach Vereinigung aller Sperrintervalle, 45 Aufnahmen")
    setze("AnteilFreieZeit", 100 * frei / dauer,
          was="nicht gesperrte Zeit in % der gesamten gueltigen Aufnahmezeit, 45 Aufnahmen")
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
        setze("AnteilFreieZeitBaselines", 100 * frei_baseline / frei,
              was="Anteil (%) der freien Zeit, der auf Aufnahmen ohne protokollierte Sensorhandlung (Baselines) entfaellt")

# ---------------------------------------------------------------- Zigbee-Ground-Truth
abschnitt("Zigbee-Meldungen und Abnahme gegen die API (zigbee_events.csv, api_events.csv)")
# Aus prepare/build_zigbee_ground_truth.py (26.09.). Die Abnahme rechnet
# dieselbe 1:1-Zuordnung wie helper_zigbee_ground_truth.py; der Helper ist
# die Pruefung, hier werden nur die Zahlen fuer die Arbeit gebildet. Seit
# 14.10.2026 ohne E-COMBI (ABNAHME_AUSSCHLUSS), vorher 28 Runs, 254/252/251.
zb = read(GT / "zigbee_events.csv")
zb_runs = read(GT / "zigbee_run_gt.csv")
if zb_runs:
    setze("NBaselineRuns", sum(1 for r in zb_runs if r["condition"].startswith("B-")),
          was="Baseline-Aufnahmen (Bedingung B-*) unter den 45 FF1-Aufnahmen")

# Abnahme gegen die API (bis 01.11.2026 nur gerechnet, wenn die aufbereitete
# B-LONG-Datei vorlag; die Abhaengigkeit war ein Versehen).
if zb and api:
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
    setze("NAbnahmeRuns", len(ref_runs),
          was="Entwicklungsaufnahmen mit aktivem Long-Poll-Client, in denen die Zigbee-Meldungen gegen die API abgenommen werden (ohne Holdout, Stresstest, E7); liest ff1_referenzquellen.py")
    setze("NAbnahmeApi", len(api_s),
          was="API-Sensormeldungen in den Abnahme-Aufnahmen; liest ff1_referenzquellen.py")
    setze("NAbnahmeAbgeleitet", len(zb_s),
          was="aus dem Zigbee-Verkehr abgeleitete Sensormeldungen in den Abnahme-Aufnahmen; liest ff1_referenzquellen.py")
    setze("NAbnahmeZugeordnet", len(deltas),
          was=f"1:1 gepaarte Meldungen (gleicher Dienst und Zustand) im Abnahmefenster {ABNAHME_DT_MIN_S} bis {ABNAHME_DT_MAX_S} s; liest ff1_referenzquellen.py")
    if deltas:
        setze("AbnahmeVerzugMin", min(deltas), 2,
              was="kleinster Abstand (s) API-Zustellung minus Funkframe der gepaarten Meldungen")
        setze("AbnahmeVerzugMedian", statistics.median(deltas), 3,
              was="Median (s) des Abstands API-Zustellung minus Funkframe der gepaarten Meldungen")
        setze("AbnahmeVerzugMax", max(deltas), 2,
              was="groesster Abstand (s) API-Zustellung minus Funkframe der gepaarten Meldungen")

# ---------------------------------------------------------------- Uhren
abschnitt("Uhrendrift Zigbee-Sniffer gegen Systemzeit (qc/clock_drift, Stand 04.10.2026)")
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
    setze("UhrDriftPpm", abs(median_ppm),
          was="Median (Betrag, ppm) der relativen Drift der Sniffer-Zeit gegen die Systemzeit ueber die belastbaren Schaetzungen; die Sniffer-Zeit laeuft voraus")
    setze("UhrDriftPpmMin", min(abs(x) for x in ppm), 1,
          was="kleinster Betrag (ppm) der belastbaren Driftschaetzungen")
    setze("UhrDriftPpmMax", max(abs(x) for x in ppm), 1,
          was="groesster Betrag (ppm) der belastbaren Driftschaetzungen")
    setze("UhrDriftRuns", len(gut),
          was="belastbare Driftschaetzungen (Hauptquelle je Aufnahme): Entwicklungsaufnahmen plus Live-Kontrolllauf vom 02.10.2026")
    setze("UhrDriftRunsEntwicklung", sum(1 for r in gut if r["art"] != "live"),
          was="belastbare Driftschaetzungen aus Entwicklungsaufnahmen (ohne Live-Kontrolllauf)")
    setze("UhrDriftRunsGleicheRichtung",
          sum(1 for x in ppm if (x < 0) == (median_ppm < 0)),
          was="belastbare Schaetzungen mit demselben Vorzeichen wie der Median")
    ohne_referenz = [r for r in haupt if r["art"] != "live"
                     and r["grund"].startswith("keine gemeinsame Referenz")]
    setze("UhrDriftRunsOhneReferenz", len(ohne_referenz),
          was="Entwicklungsaufnahmen ohne gemeinsame Referenz beider Zeitbasen (Baselines und Ereignisaufnahmen der Konfiguration A)")
    setze("UhrDriftRunsNichtBelastbar",
          sum(1 for r in haupt if r["art"] != "live" and r["belastbar"] != "True")
          - len(ohne_referenz),
          was="Entwicklungsaufnahmen mit Vergleichspunkten, deren Schaetzung die Qualitaetskriterien verfehlt")
    # Aufgelaufener Versatz am Ende der laengsten kurzen Aufnahme (alle ausser
    # B-LONG und B-LONG-A; die Bewegungsaufnahmen dauern bis rund 25 min).
    kurz = [float(r["zigbee_duration_s"]) for r in run_index
            if str(r["usable"]).strip().lower() == "true"
            and not r["condition"].startswith("B-LONG")]
    kurz_max = max(kurz) if kurz else 900.0
    setze("DauerKurzMaxMinuten", kurz_max / 60,
          was="laengste Zigbee-Aufzeichnungsdauer (min) einer Aufnahme ausser den Langzeit-Baselines")
    setze("UhrDriftSekundenKurz", abs(median_ppm) * 1e-6 * kurz_max, 2,
          was="bei UhrDriftPpm ueber DauerKurzMaxMinuten aufgelaufener Versatz (s)")
    setze("UhrDriftSekundenProStunde", abs(median_ppm) * 1e-6 * 3600, 1,
          was="bei UhrDriftPpm je Stunde aufgelaufener Versatz (s)")
    setze("UhrDriftSekundenProTag", abs(median_ppm) * 1e-6 * 86400, 1,
          was="bei UhrDriftPpm je 24 h aufgelaufener Versatz (s)")
if (DRIFT_DIR / "drift_aufnahmeende.csv").exists():
    aufnahmeende = {r["condition"]: r for r in read(DRIFT_DIR / "drift_aufnahmeende.csv")}
    if "B-LONG" in aufnahmeende:
        # Schranke aus dem Aufnahmeende der 24-h-Baseline: letzter Zigbee-
        # Stempel nach dem Sniffer-Stopp (hart), kein Fit.
        setze("UhrDriftLongUeberhang",
              float(aufnahmeende["B-LONG"]["letzter_zigbee_stempel_minus_sniffer_stopp_s"]), 1,
              was="B-LONG (24 h): letzter Zigbee-Zeitstempel minus Zeitpunkt des Sniffer-Stopps (s), aus dem Aufnahmeende")
        setze("UhrDriftLongSchranke",
              abs(float(aufnahmeende["B-LONG"]["drift_schranke_hart_ppm"])),
              was="B-LONG (24 h): harte untere Schranke (ppm, Betrag) der Drift aus dem Aufnahmeende, kein Fit")

# ---------------------------------------------------------------- Paketdaten
abschnitt("Paketdaten und Funkverlust (prepare_manifest.csv, aufbereitete Zigbee-Dateien, traffic_volume.csv)")
if manifest:
    setze("NPaketeGesamt", sum(int(m["n_eingelesen"]) for m in manifest),
          was="extrahierte Pakete und Frames beider Kanaele, 45 Aufnahmen (= capinfos-Paketzahl)")
    setze("NPaketeAufbereitet", sum(int(m["n_geschrieben"]) for m in manifest),
          was="davon nach dem Beschnitt auf die Gueltigkeitsfenster aufbereitet")
    setze("NPaketeEntwicklung", sum(int(m["n_geschrieben"]) for m in manifest
                                    if ist_entwicklung(m["condition"])),
          was="aufbereitete Pakete und Frames der 43 Entwicklungsaufnahmen")

# Funkverlust je Knoten aus den aufbereiteten Zigbee-Dateien: fehlende
# Counter-Werte je Quellgeraet (EUI-64) im Fenster, wie loss_frames in
# analyze_traffic.py, hier nach Rolle aufgeteilt.
zb_dateien = sorted(PREPARED_ZIGBEE_DIR.glob("*/*/*_ZIGBEE.csv"))
if zb_dateien:
    rolle_je_eui = {eui: d["role"] for eui, d in ZIGBEE_GERAETE.items()}
    fehlend_je_rolle: collections.Counter = collections.Counter()
    for pfad in zb_dateien:
        zaehler_je_eui: dict[str, set[int]] = collections.defaultdict(set)
        for z in read(pfad):
            if z["zbee_sec_counter"] and z["zbee_sec_src64"]:
                zaehler_je_eui[z["zbee_sec_src64"]].add(int(z["zbee_sec_counter"]))
        for eui, werte in zaehler_je_eui.items():
            werte = sorted(werte)
            fehlend_je_rolle[rolle_je_eui.get(eui, "coordinator")] += sum(
                b - a - 1 for a, b in zip(werte, werte[1:]))
    setze("NFunkverlustKoordinator", fehlend_je_rolle["coordinator"],
          was="fehlende Security-Frame-Counter-Werte des Koordinators (Controller) im Gueltigkeitsfenster, 45 Aufnahmen")
    setze("NFunkverlustBewegung", fehlend_je_rolle["motion"],
          was="fehlende Security-Frame-Counter-Werte des Bewegungsmelders, 45 Aufnahmen")
    setze("NFunkverlustKontakt", fehlend_je_rolle["contact_vibration"],
          was="fehlende Security-Frame-Counter-Werte des Fenster-/Erschuetterungssensors, 45 Aufnahmen")

# ---------------------------------------------------------------- Verkehrsanalyse (Teil 1)
# Kennzahlen aus analyze_traffic.py fuer das Kapitel "Analyse des
# Netzwerkverkehrs" (Umfang und Qualitaet). Ergaenzt 25.09.
traffic = read(ANALYSIS_DIR / "traffic_volume.csv")
if traffic:
    setze("NPaketeBeschnitten", sum(int(r["cut_total"]) for r in traffic),
          was="extrahierte Pakete und Frames ausserhalb der Gueltigkeitsfenster (entfernt), 45 Aufnahmen")
    setze("NPaketeBeschnittenAnteil",
          100 * sum(int(r["cut_total"]) for r in traffic)
          / sum(int(r["pcap_packets"]) for r in traffic), 1,
          was="NPaketeBeschnitten in % von NPaketeGesamt")

    zigbee = [r for r in traffic if r["channel"] == "ZIGBEE"]
    eth = [r for r in traffic if r["channel"] == "ETH0"]

    # Funkseitiger Verlust (Zaehlerluecken; untere Schranke, nur gesicherte
    # Frames -- siehe counter_gaps() in analyze_traffic.py).
    setze("NFunkverlustFrames", sum(int(r["loss_frames"]) for r in zigbee),
          was="fehlende Security-Frame-Counter-Werte aller Quellgeraete = untere Schranke nicht beobachteter Zigbee-Frames, 45 Aufnahmen")
    setze("NFunkverlustRuns", sum(1 for r in zigbee if int(r["loss_frames"]) > 0),
          was="Aufnahmen mit mindestens einer Counter-Luecke, von 45")
    setze("NFunkverlustRunsOhne", sum(1 for r in zigbee if int(r["loss_frames"]) == 0),
          was="Aufnahmen ohne Counter-Luecke, von 45")
    setze("FunkverlustMaxLuecke", max(int(r["loss_max_gap"]) for r in zigbee),
          was="groesste zusammenhaengende Counter-Luecke (Frames) in einer Aufnahme")

    abschnitt("Paketraten und Pausen (traffic_volume.csv, nur Entwicklungssatz)")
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
    setze("RateZigbeeMin", zb_base[0], 2,
          was="kleinste Zigbee-Paketrate (Frames/s im Gueltigkeitsfenster) der 13 Baseline-Aufnahmen")
    setze("RateZigbeeMedian", statistics.median(zb_base), 2,
          was="Median der Zigbee-Paketrate (Frames/s) der 13 Baseline-Aufnahmen")
    setze("RateZigbeeMax", zb_base[-1], 2,
          was="groesste Zigbee-Paketrate (Frames/s) der 13 Baseline-Aufnahmen")
    setze("RateZigbeeEreignisMin", zb_event[0], 2,
          was="kleinste Zigbee-Paketrate (Frames/s) der 30 Ereignisaufnahmen des Entwicklungssatzes")
    setze("RateZigbeeEreignisMedian", statistics.median(zb_event), 2,
          was="Median der Zigbee-Paketrate (Frames/s) der 30 Ereignisaufnahmen des Entwicklungssatzes; liest test_ff1_bilanz_kontrolle.py")
    setze("RateZigbeeEreignisMax", zb_event[-1], 2,
          was="groesste Zigbee-Paketrate (Frames/s) der 30 Ereignisaufnahmen des Entwicklungssatzes")

    # Unsortierte Eingabedateien (K1): Anzahl Dateien und Pakete.
    unsort = [int(r["extract_unsorted_packets"]) for r in traffic
              if r["extract_unsorted_packets"] not in ("", None)
              and int(r["extract_unsorted_packets"]) > 0]
    setze("NDateienUnsortiert", len(unsort),
          was="Rohdateien mit Zeitstempelrueckspruengen (nur ETH0), von 90")
    setze("NPaketeUnsortiert", sum(unsort),
          was="Pakete mit Zeitstempelruecksprung (Rueckwaertsschritte) in diesen Dateien")

    # Ausfalldetektor K10: groesste eth0-Pause im gesamten Datensatz.
    # Min/Max der groessten Pause JE RUN zusammen belegen den ~10-s-Takt:
    # die Obergrenze wird nie ueberschritten und in jedem Run fast erreicht.
    setze("EthPauseMax", max(float(r["window_max_iat_s"]) for r in eth_entw), 2,
          was="groesster Abstand (s) zweier aufeinanderfolgender eth0-Pakete im Gueltigkeitsfenster, 43 Entwicklungsaufnahmen")
    setze("EthPauseMinJeRun", min(float(r["window_max_iat_s"]) for r in eth_entw), 2,
          was="kleinste der groessten eth0-Paketpausen je Aufnahme (s), 43 Entwicklungsaufnahmen")

# ---------------------------------------------------------------- schreiben
ap = argparse.ArgumentParser()
ap.add_argument("ziel", nargs="?", default=str(THESIS_DIR / "zahlen.tex"))
args = ap.parse_args()
ziel = Path(args.ziel)

ziel.parent.mkdir(parents=True, exist_ok=True)
with ziel.open("w", encoding="utf-8") as fh:
    fh.write("% Automatisch erzeugt von analysis_pipeline/make_thesis_numbers.py\n"
             "% NICHT von Hand aendern - Aenderungen gehen beim naechsten Lauf verloren.\n"
             "% Benoetigt \\usepackage{xspace}.\n"
             "% Ueber jedem Makro steht seine Bedeutung. \"45 Aufnahmen\" = alle FF1-Aufnahmen\n"
             "% (43 Entwicklung + Holdout + Stresstest, ohne E7); \"43\" = Entwicklungssatz.\n")
    for e in eintraege:
        if e[0] == "abschnitt":
            fh.write(f"\n% ===== {e[1]}\n")
        else:
            _, name, wert, was = e
            fh.write(f"% {was}\n\\newcommand{{\\{name}}}{{{wert}\\xspace}}\n")

ohne = [e[1] for e in eintraege if e[0] == "makro" and not e[3]]
print(f"{ziel}: {len(zahlen)} Makros berechnet" + (f", OHNE Bedeutung: {ohne}" if ohne else ""))
for e in eintraege:
    if e[0] == "makro":
        print(f"   \\{e[1]:<28}{e[2]}")
