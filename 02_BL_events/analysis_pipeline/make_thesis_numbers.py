#!/usr/bin/env python3
"""Erzeugt die Zahlen der Arbeit als LaTeX-Makros.

Damit steht keine Kennzahl doppelt: sie wird aus den Pipeline-Ausgaben
berechnet und als \\newcommand geschrieben. Aendert sich der Datensatz,
aendert ein Lauf dieses Skripts alle Stellen in der Arbeit gleichzeitig.

Aufruf:
    python analysis_pipeline/make_thesis_numbers.py                 -> pipeline_output/thesis/zahlen.tex
    python analysis_pipeline/make_thesis_numbers.py <zielpfad.tex>  -> dorthin

Im Text dann z. B.  \\NVibrOhneLabel  statt einer harten Zahl.
Benoetigt \\usepackage{xspace} in der Praeambel.
"""

from __future__ import annotations

import collections
import csv
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import PREPARED_DIR, OUTPUT_ROOT, EVALUATION_DIR
from prepare.build_eval_reference import COUPLING_WINDOW_S, MATCH_TOLERANCE_S
from prepare.build_busy_intervals import PRE_ROLL_S, POST_ROLL_S

NS = 10 ** 9
GT = PREPARED_DIR / "ground_truth"

# Zeitfenster, in dem eine Erschuetterung als Folge eines Kontaktwechsels gilt.
KOPPLUNG_S = 10.0


def read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def de(wert, nachkomma: int = 0) -> str:
    """Zahl in deutscher Schreibweise: Komma als Dezimaltrenner,
    schmales Leerzeichen als Tausendertrenner."""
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
if run_index:
    setze("NRuns", len(run_index))
    setze("NRunsEntwicklung",
          sum(1 for r in run_index if not r["condition"].endswith("-GEN")))
    verlust = [float(r["loss_start_s"]) + float(r["loss_end_s"]) for r in run_index]
    setze("VerlustMax", max(verlust), 2)
    setze("VerlustMedian", statistics.median(verlust), 2)
    setze("NRunsOhneVerlust", sum(1 for v in verlust if v == 0))

# ---------------------------------------------------------------- Handlungsebene
if events:
    setze("NSensorereignisse", len(events))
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
    setze("NSperrenOhneReferenz",
          sum(1 for b in busy if b["reason"] == "no_api_reference"))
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

# ---------------------------------------------------------------- Paketdaten
if manifest:
    setze("NPaketeGesamt", sum(int(m["n_eingelesen"]) for m in manifest))
    setze("NPaketeAufbereitet", sum(int(m["n_geschrieben"]) for m in manifest))
    setze("NPaketeEntwicklung", sum(int(m["n_geschrieben"]) for m in manifest
                                    if not m["condition"].endswith("-GEN")))
    setze("NRetransmissions", sum(int(m["n_retransmissions"]) for m in manifest))

# ---------------------------------------------------------------- Verkehrsanalyse (Teil 1)
# Kennzahlen aus analyze_traffic.py fuer das Kapitel "Analyse des
# Netzwerkverkehrs" (Umfang und Qualitaet). Ergaenzt 25.09.
traffic = read(OUTPUT_ROOT / "analysis" / "traffic_volume.csv")
if traffic:
    setze("NPaketeBeschnitten", sum(int(r["cut_total"]) for r in traffic))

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
    zb_base = sorted(float(r["window_rate_per_s"]) for r in zigbee
                     if r["condition"].startswith("B-"))
    zb_event = sorted(float(r["window_rate_per_s"]) for r in zigbee
                      if not r["condition"].startswith("B-"))
    eth_raten = sorted(float(r["window_rate_per_s"]) for r in eth)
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
        if condition in ("B-LONG", "B-SESSION", "E-COMBI") or condition.endswith("-GEN"):
            return "B"
        return condition.rsplit("-", 1)[-1]

    je_cfg: dict[str, list[float]] = collections.defaultdict(list)
    for r in eth:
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
    setze("EthPauseMax", max(float(r["window_max_iat_s"]) for r in eth), 2)
    setze("EthPauseMinJeRun", min(float(r["window_max_iat_s"]) for r in eth), 2)

# ---------------------------------------------------------------- Verkehrsanalyse (Teil 2)
# Zusammensetzung und Zeitkonstanten aus analyze_event_structure.py.
# Ergaenzt 25.09.
struktur_json = OUTPUT_ROOT / "analysis" / "event_structure.json"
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
eth_json = OUTPUT_ROOT / "analysis" / "eth_structure.json"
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
sig_json = OUTPUT_ROOT / "analysis" / "signatures.json"
if sig_json.exists():
    with sig_json.open(encoding="utf-8") as fh:
        sg = json.load(fh)
    setze("AnkerAbdeckung", sg["anker_abdeckung"]["quote_prozent"], 1)
    setze("NMeldungenMitFrame", sg["anker_abdeckung"]["n_mit_frame"])
    rt = sg["retransmission_abstand"]
    setze("RetransAbstandMinMs", rt["min"] * 1000, 1)
    setze("RetransAbstandMedianMs", rt["median"] * 1000, 1)
    setze("RetransAbstandMaxMs", rt["max"] * 1000, 1)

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
ziel = Path(sys.argv[1]) if len(sys.argv) > 1 else OUTPUT_ROOT / "thesis" / "zahlen.tex"
ziel.parent.mkdir(parents=True, exist_ok=True)
with ziel.open("w", encoding="utf-8") as fh:
    fh.write("% Automatisch erzeugt von analysis_pipeline/make_thesis_numbers.py\n"
             "% NICHT von Hand aendern - Aenderungen gehen beim naechsten Lauf verloren.\n"
             "% Benoetigt \\usepackage{xspace}.\n\n")
    for name, wert in zahlen.items():
        fh.write(f"\\newcommand{{\\{name}}}{{{wert}\\xspace}}\n")

print(f"{ziel}: {len(zahlen)} Makros")
for name, wert in zahlen.items():
    print(f"   \\{name:<28}{wert}")
