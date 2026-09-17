#!/usr/bin/env python3
"""End-to-End-Evaluation des Angreifers auf EREIGNISEBENE (LORO-sauber).

Beantwortet die Frage, die die fensterbasierten Metriken nicht messen:

    Kann ein passiver Angreifer aus einem kontinuierlichen, unbekannten
    Zigbee-Frame-Strom ohne Ground Truth automatisiert eine praktisch
    verwertbare Liste von Sensoraktivitaeten erzeugen - mit welcher
    Genauigkeit und welcher Verzoegerung?

Vorgehen je Event-Run (GEN-Holdout ausgeschlossen):
    1. Klassifikator OHNE diesen Run trainieren (Leave-one-run-out,
       label-verankerte Fenster aus window_features.csv, A-ZB-Spalten).
    2. Der Online-Pfad bekommt AUSSCHLIESSLICH die kontinuierliche
       Zigbee-Paketfolge des Runs: Segmentierung -> Heartbeat-Filter ->
       Merkmale -> Vorhersage. Keine Labels, keine API-Daten, keine
       bekannten Ereigniszeitpunkte im Erkennungspfad.
    3. ERST DANACH wird die emittierte Ereignisliste gegen die Ground
       Truth (labels.csv via events.csv) ausgewertet.

Zuordnung Anker <-> Ereignis: greedy nach kleinstem Zeitabstand, beide
Seiten hoechstens einmal, Kandidat wenn das Ereignis in
[a - MATCH_PRE_S, a + POST] liegt (MATCH_PRE_S = 10 s deckt die gemessene
Label-Streuung von bis zu +8,47 s Label-vor-Frame ab). Daraus:
    match          Anker traegt genau ein Ereignis
    verschmolzen   Ereignis liegt in einem Ankerfenster, hat aber keinen
                   eigenen Anker (Segmentierungsgrenze)
    verpasst       Ereignis in keinem Ankerfenster
    duplikat       ueberzaehliger Anker auf bereits zugeordnetem Ereignis
    fehldetektion  Anker ohne jedes Ereignis im Fenster

Zwei Zielgroessen getrennt:
    Zustandswechsel-Ebene   jedes gelabelte Ereignis einzeln (match-Quote)
    Episoden-Ebene          ein Trial = eine Nutzeraktivitaet (Fenster
                            benutzt / Bewegung / Erschuetterung); erkannt,
                            wenn irgendein Anker sie erfasst

Segmentierung ist austauschbar (Punkt 3 des Arbeitsplans):
    --segmentierung baseline40   die unveraenderte 40-s-Gap-Regel aus
                                 online_klassifikator.finde_anker (Baseline)

Ausgabe (versioniert, eine Verzeichnisebene je Segmentierungsvariante):
    pipeline_output/evaluation/e2e_<variante>/
        e2e_events.csv     eine Zeile je Ground-Truth-Ereignis
        e2e_anchors.csv    eine Zeile je emittiertem Anker
        e2e_summary.json   alle Aggregate

Aufruf:
    python models/e2e_angreifer_eval.py                    # baseline40
    python models/e2e_angreifer_eval.py --segmentierung baseline40
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from sklearn.ensemble import RandomForestClassifier

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import PREPARED_DIR, FEATURES_DIR, EVALUATION_DIR, ensure_dirs
from features.zigbee_merkmale import A_ZB_SPALTEN, merkmalsvektor
# Dieselben Funktionen wie im Live-Werkzeug - garantiert identische Baseline.
from models.online_klassifikator import (finde_anker, finde_anker_kandidaten,
                                         ist_status, PRE, POST)

NS = 1_000_000_000
HOLDOUT = {"E-W-B-GEN"}
N_TREES = 400
SEED = 0

# Toleranz NUR fuer die Bewertungs-Zuordnung Anker <-> Ereignis (nicht fuer
# das Merkmalsfenster): das manuelle Label streut gegenueber dem Funk-Frame
# um [-1,79 s, +8,47 s] (Anker-Validierung, n=212) - das Label kann also bis
# ~8,5 s VOR dem Anker liegen. Mit nur PRE=5 s wuerde ein korrekt erkanntes
# Ereignis als Fehldetektion gezaehlt (beobachtet in E-S-D/run01).
MATCH_PRE_S = 10.0

WINDOW_FEATURES_CSV = FEATURES_DIR / "_windows" / "window_features.csv"
EVENTS_CSV = PREPARED_DIR / "ground_truth" / "events.csv"

KLASSEN = ["motion", "shock", "window_close", "window_open"]

# Abstands-Klassen fuer die Auswertung "Segmentierung vs. Abstand zum
# vorherigen Ereignis" (s).
GAP_BINS = [(0, 10), (10, 40), (40, 90), (90, float("inf"))]

SEGMENTIERUNGEN = {
    # Unveraenderte Live-Regel: 52-B-Frame startet Fenster, Folgeframes
    # < 40 s verlaengern es (online_klassifikator.finde_anker).
    "baseline40": finde_anker,
    # Kandidatenbasiert je Quellknoten: Begleitframe-Regel (<= 4,5 s) und
    # einmal konsumierbares Rueckstellband [28; 38,5] s je Onset
    # (online_klassifikator.finde_anker_kandidaten).
    "kandidaten": finde_anker_kandidaten,
}


def lade_trainingsfenster() -> list[dict]:
    rows = [r for r in csv.DictReader(open(WINDOW_FEATURES_CSV, encoding="utf-8"))
            if r["condition"] not in HOLDOUT and r["event_class"] != "none"]
    return rows


def lade_gt() -> dict[tuple[str, str], list[dict]]:
    """Gelabelte Sensorereignisse je Run (NUR fuer die Bewertung)."""
    gt = collections.defaultdict(list)
    for e in csv.DictReader(open(EVENTS_CSV, encoding="utf-8")):
        if e["kind"] != "sensor_event" or e["condition"] in HOLDOUT:
            continue
        gt[(e["condition"], e["run"])].append({
            "klasse": e["action"],
            "t": int(e["epoch_ns"]) / NS,
            "trial": e["trial"],
        })
    for evs in gt.values():
        evs.sort(key=lambda x: x["t"])
    return gt


def lade_frames(cond: str, run: str) -> list[dict]:
    p = PREPARED_DIR / "zigbee" / cond / run / f"{cond}_{run}_ZIGBEE.csv"
    rows = list(csv.DictReader(open(p, encoding="utf-8")))
    rows.sort(key=lambda r: float(r["frame_time_epoch"]))
    return rows


def trainiere_ohne(train_rows: list[dict], cond: str, run: str):
    rows = [r for r in train_rows if not (r["condition"] == cond and r["run"] == run)]
    X = np.array([[float(r[c]) for c in A_ZB_SPALTEN] for r in rows])
    y = np.array([r["event_class"] for r in rows])
    return RandomForestClassifier(n_estimators=N_TREES, random_state=SEED,
                                  class_weight="balanced").fit(X, y)


def online_lauf(frames: list[dict], modell, segmentierer) -> list[dict]:
    """Der reine Angreifer-Pfad: Frames rein, Ereignisliste raus."""
    anchors = segmentierer(frames)
    emitted = []
    for i, a in enumerate(anchors):
        if ist_status(a, anchors[:i]):
            continue
        win = [r for r in frames if a - PRE <= float(r["frame_time_epoch"]) <= a + POST]
        x = np.array([merkmalsvektor(win, PRE + POST, A_ZB_SPALTEN)])
        emitted.append({"t": a, "pred": modell.predict(x)[0]})
    return emitted


def zuordnen(emitted: list[dict], events: list[dict]):
    """Greedy-1:1-Zuordnung Anker <-> Ereignis nach kleinstem Abstand."""
    paare = []
    for i, a in enumerate(emitted):
        for j, e in enumerate(events):
            if a["t"] - MATCH_PRE_S <= e["t"] <= a["t"] + POST:
                paare.append((abs(e["t"] - a["t"]), i, j))
    paare.sort()
    anker_zu: dict[int, int] = {}
    event_zu: dict[int, int] = {}
    for _, i, j in paare:
        if i in anker_zu or j in event_zu:
            continue
        anker_zu[i] = j
        event_zu[j] = i

    # Abdeckung (unabhaengig von der 1:1-Zuordnung)
    covered = [any(a["t"] - MATCH_PRE_S <= e["t"] <= a["t"] + POST for a in emitted)
               for e in events]

    anker_urteil = []
    for i, a in enumerate(emitted):
        if i in anker_zu:
            anker_urteil.append("match")
        elif any(a["t"] - MATCH_PRE_S <= e["t"] <= a["t"] + POST for e in events):
            anker_urteil.append("duplikat")
        else:
            anker_urteil.append("fehldetektion")

    event_urteil = []
    for j, e in enumerate(events):
        if j in event_zu:
            event_urteil.append("match")
        elif covered[j]:
            event_urteil.append("verschmolzen")
        else:
            event_urteil.append("verpasst")

    return anker_zu, event_zu, anker_urteil, event_urteil


def gap_bin(gap: float | None) -> str:
    if gap is None:
        return "erstes"
    for lo, hi in GAP_BINS:
        if lo <= gap < hi:
            return f"[{lo},{'inf' if hi == float('inf') else int(hi)})"
    return "?"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--segmentierung", default="baseline40",
                    choices=sorted(SEGMENTIERUNGEN))
    args = ap.parse_args()
    segmentierer = SEGMENTIERUNGEN[args.segmentierung]

    ensure_dirs()
    out_dir = EVALUATION_DIR / f"e2e_{args.segmentierung}"
    out_dir.mkdir(parents=True, exist_ok=True)

    train_rows = lade_trainingsfenster()
    gt = lade_gt()
    runs = sorted(gt)
    print(f"END-TO-END-EVALUATION  Segmentierung={args.segmentierung}  "
          f"{len(runs)} Event-Runs, LORO, Seed {SEED}\n")

    event_zeilen, anker_zeilen = [], []
    beobachtungs_s = 0.0

    for cond, run in runs:
        frames = lade_frames(cond, run)
        beobachtungs_s += (float(frames[-1]["frame_time_epoch"])
                           - float(frames[0]["frame_time_epoch"]))
        modell = trainiere_ohne(train_rows, cond, run)
        emitted = online_lauf(frames, modell, segmentierer)
        events = gt[(cond, run)]
        anker_zu, event_zu, anker_urteil, event_urteil = zuordnen(emitted, events)

        for j, e in enumerate(events):
            i = event_zu.get(j)
            gap = e["t"] - events[j - 1]["t"] if j > 0 else None
            event_zeilen.append({
                "condition": cond, "run": run, "trial": e["trial"],
                "klasse": e["klasse"], "t_event": round(e["t"], 3),
                "gap_zu_vorherigem_s": round(gap, 2) if gap is not None else "",
                "gap_bin": gap_bin(gap),
                "urteil": event_urteil[j],
                "anker_t": round(emitted[i]["t"], 3) if i is not None else "",
                "pred": emitted[i]["pred"] if i is not None else "",
                "typ_korrekt": (emitted[i]["pred"] == e["klasse"]) if i is not None else "",
                "anker_offset_s": round(emitted[i]["t"] - e["t"], 2) if i is not None else "",
                "entscheidungsverzug_s": round(emitted[i]["t"] + POST - e["t"], 2)
                                         if i is not None else "",
            })
        for i, a in enumerate(emitted):
            j = anker_zu.get(i)
            anker_zeilen.append({
                "condition": cond, "run": run, "t_anker": round(a["t"], 3),
                "pred": a["pred"], "urteil": anker_urteil[i],
                "event_klasse": events[j]["klasse"] if j is not None else "",
            })
        m = sum(1 for u in event_urteil if u == "match")
        print(f"   {cond}/{run:<7} Ereignisse {len(events):>2}  Anker {len(emitted):>2}  "
              f"match {m:>2}  verschmolzen {event_urteil.count('verschmolzen')}  "
              f"verpasst {event_urteil.count('verpasst')}  "
              f"fehl {anker_urteil.count('fehldetektion')}")

    # ----------------------------------------------------------------- Aggregate
    n_events = len(event_zeilen)
    n_anker = len(anker_zeilen)
    n_match = sum(1 for e in event_zeilen if e["urteil"] == "match")
    n_verschmolzen = sum(1 for e in event_zeilen if e["urteil"] == "verschmolzen")
    n_verpasst = sum(1 for e in event_zeilen if e["urteil"] == "verpasst")
    n_dupl = sum(1 for a in anker_zeilen if a["urteil"] == "duplikat")
    n_fehl = sum(1 for a in anker_zeilen if a["urteil"] == "fehldetektion")

    recall = n_match / n_events
    precision = n_match / n_anker if n_anker else float("nan")
    f1 = (2 * precision * recall / (precision + recall)
          if precision + recall > 0 else 0.0)
    stunden = beobachtungs_s / 3600

    # Typklassifikation auf den Matches
    je_klasse = {}
    for k in KLASSEN:
        tp = sum(1 for e in event_zeilen if e["urteil"] == "match"
                 and e["klasse"] == k and e["pred"] == k)
        pred_k = sum(1 for a in anker_zeilen if a["urteil"] == "match" and a["pred"] == k)
        true_k = sum(1 for e in event_zeilen if e["urteil"] == "match" and e["klasse"] == k)
        p = tp / pred_k if pred_k else 0.0
        r = tp / true_k if true_k else 0.0
        je_klasse[k] = {
            "n_events": sum(1 for e in event_zeilen if e["klasse"] == k),
            "match": true_k,
            "verschmolzen": sum(1 for e in event_zeilen
                                if e["klasse"] == k and e["urteil"] == "verschmolzen"),
            "verpasst": sum(1 for e in event_zeilen
                            if e["klasse"] == k and e["urteil"] == "verpasst"),
            "typ_precision": round(p, 3), "typ_recall": round(r, 3),
            "typ_f1": round(2 * p * r / (p + r), 3) if p + r else 0.0,
        }
    typ_macro_f1 = sum(v["typ_f1"] for v in je_klasse.values()) / len(KLASSEN)
    typ_korrekt = sum(1 for e in event_zeilen if e["typ_korrekt"] is True)

    delays = [float(e["entscheidungsverzug_s"]) for e in event_zeilen
              if e["entscheidungsverzug_s"] != ""]
    offsets = [float(e["anker_offset_s"]) for e in event_zeilen
               if e["anker_offset_s"] != ""]

    # Segmentierung vs. Abstand zum vorherigen Ereignis
    je_gap = {}
    for e in event_zeilen:
        b = e["gap_bin"]
        je_gap.setdefault(b, collections.Counter())[e["urteil"]] += 1
    gap_tab = {b: {"n": sum(c.values()),
                   "match_quote": round(c["match"] / sum(c.values()), 3),
                   **{u: c[u] for u in ("match", "verschmolzen", "verpasst")}}
               for b, c in sorted(je_gap.items())}

    # Episoden-Ebene: ein Trial = eine Aktivitaet
    episoden = collections.defaultdict(list)
    for e in event_zeilen:
        episoden[(e["condition"], e["run"], e["trial"])].append(e)
    ep_erkannt = ep_typ = 0
    for evs in episoden.values():
        erfasst = [e for e in evs if e["urteil"] in ("match", "verschmolzen")]
        if erfasst:
            ep_erkannt += 1
            wahre = {e["klasse"] for e in evs}
            preds = {e["pred"] for e in evs if e["pred"]}
            # Fenster-Episode: open ODER close als Vorhersage zaehlt als
            # richtige Aktivitaetsart; motion/shock muessen exakt stimmen.
            if wahre & {"window_open", "window_close"}:
                ok = bool(preds & {"window_open", "window_close"})
            else:
                ok = bool(preds & wahre)
            ep_typ += ok

    zusammenfassung = {
        "segmentierung": args.segmentierung,
        "erzeugt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "n_runs": len(runs), "beobachtung_h": round(stunden, 2),
        "modell": f"RandomForest({N_TREES}, balanced, seed {SEED}), LORO je Run",
        "zustandswechsel": {
            "n_events": n_events, "n_anker": n_anker,
            "match": n_match, "verschmolzen": n_verschmolzen,
            "verpasst": n_verpasst, "duplikate": n_dupl,
            "fehldetektionen": n_fehl,
            "event_precision": round(precision, 3),
            "event_recall": round(recall, 3),
            "event_f1": round(f1, 3),
            "fehldetektionen_pro_stunde": round(n_fehl / stunden, 3),
            "typ_korrekt_auf_matches": f"{typ_korrekt}/{n_match}",
            "typ_accuracy_auf_matches": round(typ_korrekt / n_match, 3) if n_match else None,
            "typ_macro_f1": round(typ_macro_f1, 3),
            "entscheidungsverzug_s": {
                "median": round(statistics.median(delays), 2),
                "min": round(min(delays), 2), "max": round(max(delays), 2)},
            "anker_offset_s": {
                "median": round(statistics.median(offsets), 2),
                "min": round(min(offsets), 2), "max": round(max(offsets), 2)},
        },
        "je_klasse": je_klasse,
        "nach_abstand_zum_vorherigen_ereignis": gap_tab,
        "episoden": {
            "n": len(episoden), "erkannt": ep_erkannt,
            "recall": round(ep_erkannt / len(episoden), 3),
            "aktivitaetstyp_korrekt": ep_typ,
            "aktivitaetstyp_quote": round(ep_typ / len(episoden), 3),
        },
    }

    with (out_dir / "e2e_events.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(event_zeilen[0].keys()))
        w.writeheader(); w.writerows(event_zeilen)
    with (out_dir / "e2e_anchors.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(anker_zeilen[0].keys()))
        w.writeheader(); w.writerows(anker_zeilen)
    with (out_dir / "e2e_summary.json").open("w", encoding="utf-8") as fh:
        json.dump(zusammenfassung, fh, indent=2, ensure_ascii=False)

    z = zusammenfassung["zustandswechsel"]
    print(f"\n=== ZUSTANDSWECHSEL-EBENE ({n_events} Ereignisse, "
          f"{stunden:.1f} h Beobachtung) ===")
    print(f"   Precision {z['event_precision']}   Recall {z['event_recall']}   "
          f"F1 {z['event_f1']}")
    print(f"   verschmolzen {n_verschmolzen}   verpasst {n_verpasst}   "
          f"Duplikate {n_dupl}   Fehldetektionen {n_fehl} "
          f"({z['fehldetektionen_pro_stunde']}/h)")
    print(f"   Typ auf Matches: {z['typ_korrekt_auf_matches']} korrekt "
          f"(Acc {z['typ_accuracy_auf_matches']}, MacroF1 {z['typ_macro_f1']})")
    print(f"   Entscheidungsverzug: median {z['entscheidungsverzug_s']['median']} s "
          f"[{z['entscheidungsverzug_s']['min']}, {z['entscheidungsverzug_s']['max']}]")
    print("\n   je Klasse (match/verschmolzen/verpasst | Typ-F1):")
    for k, v in je_klasse.items():
        print(f"      {k:<14}{v['match']:>3}/{v['verschmolzen']:>3}/{v['verpasst']:>3} "
              f"von {v['n_events']:>3}   Typ-F1 {v['typ_f1']}")
    print("\n   nach Abstand zum vorherigen Ereignis:")
    for b, v in gap_tab.items():
        print(f"      {b:<10} n={v['n']:>3}   match-Quote {v['match_quote']}")
    e = zusammenfassung["episoden"]
    print(f"\n=== EPISODEN-EBENE ({e['n']} Trials) ===")
    print(f"   erkannt {e['erkannt']}/{e['n']} = {e['recall']}   "
          f"Aktivitaetstyp korrekt {e['aktivitaetstyp_korrekt']}/{e['n']} "
          f"= {e['aktivitaetstyp_quote']}")
    print(f"\nArtefakte -> {out_dir}")


if __name__ == "__main__":
    main()
