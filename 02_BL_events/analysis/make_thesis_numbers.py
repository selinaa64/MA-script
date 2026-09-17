#!/usr/bin/env python3
"""Erzeugt die Zahlen der Arbeit als LaTeX-Makros.

Damit steht keine Kennzahl doppelt: sie wird aus den Pipeline-Ausgaben
berechnet und als \\newcommand geschrieben. Aendert sich der Datensatz,
aendert ein Lauf dieses Skripts alle Stellen in der Arbeit gleichzeitig.

Aufruf:
    python analysis/make_thesis_numbers.py                 -> pipeline_output/thesis/zahlen.tex
    python analysis/make_thesis_numbers.py <zielpfad.tex>  -> dorthin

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
    verlust = [float(r["loss_start_s"]) + float(r["loss_end_s"]) for r in run_index]
    setze("VerlustMax", max(verlust), 2)
    setze("VerlustMedian", statistics.median(verlust), 2)
    setze("NRunsOhneVerlust", sum(1 for v in verlust if v == 0))

# ---------------------------------------------------------------- Handlungsebene
if events:
    setze("NSensorereignisse", len(events))
    setze("NKontextmarker", len(marker))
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
    setze("NRetransmissions", sum(int(m["n_retransmissions"]) for m in manifest))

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
    fh.write("% Automatisch erzeugt von analysis/make_thesis_numbers.py\n"
             "% NICHT von Hand aendern - Aenderungen gehen beim naechsten Lauf verloren.\n"
             "% Benoetigt \\usepackage{xspace}.\n\n")
    for name, wert in zahlen.items():
        fh.write(f"\\newcommand{{\\{name}}}{{{wert}\\xspace}}\n")

print(f"{ziel}: {len(zahlen)} Makros")
for name, wert in zahlen.items():
    print(f"   \\{name:<28}{wert}")
