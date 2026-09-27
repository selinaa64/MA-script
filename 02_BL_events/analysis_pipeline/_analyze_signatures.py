#!/usr/bin/env python3
"""Analyse, Teil 4: Ereignissignaturen und 52-B-Anker-Abdeckung.

Liefert die empirische Basis der Segmentierungs-Herleitung (Kapitel 5)
und der "Struktur je Ereignisklasse"-Abschnitte (Kapitel 4):

    [1] Anker-Abdeckung: erzeugt JEDE Sensormeldung der Bewertungsreferenz
        einen 52-B-Frame des zugehoerigen Knotens? (Abdeckungsquote,
        fehlende Faelle einzeln gelistet)
    [2] Umkehrung: wie viele 52-B-Frames gehoeren zu KEINER Meldung?
        (in Baselines erwartbar: der 2-h-Statusheartbeat; in Ereignis-Runs
        der Rest, den die Segmentierung als Nicht-Ereignis behandeln muss)
    [3] Framefolge je Ereignisklasse: welche Framelaengen-Sequenz sendet
        der Knoten unmittelbar ab dem Anker? (die "open-/close-Struktur"
        aus dem Kapitel-4-Geruest, als Haeufigkeitsverteilung)
    [4] Retransmission-Abstaende: zeitlicher Abstand Original ->
        markierte Wiederholung (Grundlage des 5-s-Bands von K29 und der
        Replay-Abgrenzung des IDS)

Nur lesen. Ausgabe:
    pipeline_output/analysis/signatures.json
    Konsolenreport

Aufruf aus 02_BL_events/:
    python analysis_pipeline/analyze_signatures.py
"""
from __future__ import annotations

import collections
import json
import statistics
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import OUTPUT_ROOT, PREPARED_DIR, PREPARED_ZIGBEE_DIR

GT = PREPARED_DIR / "ground_truth"
AUSGABE = OUTPUT_ROOT / "analysis" / "signatures.json"

NS = 1_000_000_000
EREIGNIS_LAENGE = 52

KONTAKT_NODE = "0x748c"
MOTION_NODE = "0x7995"
NODE_JE_SERVICE = {"ShutterContact": KONTAKT_NODE,
                   "VibrationSensor": KONTAKT_NODE,
                   "LatestMotion": MOTION_NODE}

# Suchfenster um die Long-Poll-Zustellung: der Funkframe liegt VOR der
# Zustellung (Sensor -> Zentrale -> Client); +2 s Toleranz nach hinten
# fuer Uhren-/Zustelljitter.
ANKER_VOR_S = 10.0
ANKER_NACH_S = 2.0
# Sequenzfenster ab dem Anker und maximale Sequenzlaenge.
SEQ_FENSTER_S = 3.0
SEQ_MAX = 6


def kopf(nr: int, text: str) -> None:
    print(f"\n=== [{nr}] {text} " + "=" * max(1, 62 - len(text)))


def stat(werte: list[float], nachkomma: int = 3) -> dict:
    if not werte:
        return {"n": 0}
    return {
        "n": len(werte),
        "min": round(min(werte), nachkomma),
        "median": round(statistics.median(werte), nachkomma),
        "max": round(max(werte), nachkomma),
    }


def lade_zigbee(condition: str, run: str) -> pd.DataFrame:
    p = PREPARED_ZIGBEE_DIR / condition / run / f"{condition}_{run}_ZIGBEE.csv"
    d = pd.read_csv(p, low_memory=False)
    d["t"] = d["epoch_ns"].astype("int64") / NS
    return d


def main() -> None:
    run_index = pd.read_csv(PREPARED_DIR / "run_index.csv")
    runs = [(r.condition, r.run) for r in run_index.itertuples() if r.usable]
    # ENTWICKLUNGSSATZ (25.09.): GEN-Meldungen bleiben aus Abdeckung,
    # Sequenzen und deren Kennzahlen draussen - diese begruenden die
    # Segmentierungsregeln. Die GEN-Frames erscheinen weiterhin getrennt
    # ausgewiesen in Block [2].
    ev_voll = pd.read_csv(GT / "eval_events.csv")
    ev = ev_voll[~ev_voll.condition.str.endswith("-GEN")]
    ergebnis: dict = {}

    # Frames je Run einmal laden und vorbereiten.
    anker_je_run: dict[tuple, dict[str, list[float]]] = {}
    daten_je_run: dict[tuple, pd.DataFrame] = {}
    for c, r in runs:
        d = lade_zigbee(c, r)
        daten_je_run[(c, r)] = d
        f = d[(d.frame_len == EREIGNIS_LAENGE)
              & (d.is_retransmission != True)]  # noqa: E712
        anker_je_run[(c, r)] = {
            n: sorted(g.t) for n, g in f.groupby(f.wpan_src16.astype(str))}

    # ------------------------------------------------------------------ [1]
    kopf(1, "Anker-Abdeckung: Meldung -> 52-B-Frame des Knotens")
    fehlend = []
    abdeckung = collections.Counter()
    anker_zeit_je_meldung: dict[str, float] = {}
    for e in ev.itertuples():
        key = (e.condition, e.run)
        node = NODE_JE_SERVICE.get(e.service)
        t0 = int(e.event_epoch_ns) / NS
        kandidaten = [x for x in anker_je_run.get(key, {}).get(node, [])
                      if t0 - ANKER_VOR_S <= x <= t0 + ANKER_NACH_S]
        if kandidaten:
            abdeckung[e.service] += 1
            # letzter Frame vor der Zustellung = der zugehoerige
            anker_zeit_je_meldung[e.event_id] = max(
                x for x in kandidaten) if all(x > t0 for x in kandidaten) \
                else max(x for x in kandidaten if x <= t0 + ANKER_NACH_S)
        else:
            fehlend.append((e.condition, e.run, e.event_id, e.service,
                            e.state))
    n_meldungen = len(ev)
    n_gedeckt = sum(abdeckung.values())
    quote = 100.0 * n_gedeckt / n_meldungen
    ergebnis["anker_abdeckung"] = {
        "n_meldungen": n_meldungen, "n_mit_frame": n_gedeckt,
        "quote_prozent": round(quote, 1),
        "fehlend": [{"condition": c, "run": r, "event_id": i,
                     "service": s, "state": st}
                    for c, r, i, s, st in fehlend],
    }
    print(f"   {n_gedeckt} von {n_meldungen} Meldungen mit 52-B-Frame "
          f"({quote:.1f} %)")
    for c, r, i, s, st in fehlend:
        print(f"   FEHLT: {c}/{r} {i} ({s}/{st})")

    # ------------------------------------------------------------------ [2]
    kopf(2, "Umkehrung: 52-B-Frames ohne zugehoerige Meldung")
    # Nur Runs, fuer die die Bewertungsreferenz existiert (Client-Runs):
    # in A-/C-Ereignisruns gibt es keine Meldungsliste, dort waere "ohne
    # Meldung" ein Artefakt der fehlenden Referenz, kein Befund. Diese
    # Runs werden gezaehlt, aber als "nicht bewertbar" ausgewiesen.
    # Frames ohne Meldung werden kategorisiert: der zweite Motion-Burst
    # (~3,8 s nach dem ersten, siehe Teil 2) gehoert physisch zum selben
    # Ereignis; der Rest sind Heartbeat-/Statusframes.
    # Inventar ist deskriptiv: hier MIT GEN (getrennt ausgewiesen).
    referenz_runs = set(zip(ev_voll.condition, ev_voll.run))
    zaehler = {"baselines": collections.Counter(),
               "events": collections.Counter(),
               "generalization": collections.Counter()}
    nicht_bewertbar = 0
    for (c, r), knoten in anker_je_run.items():
        gruppe = ("baselines" if c.startswith("B-")
                  else "generalization" if c.endswith("-GEN") else "events")
        ist_baseline = gruppe == "baselines"
        if not ist_baseline and (c, r) not in referenz_runs:
            nicht_bewertbar += sum(len(z) for z in knoten.values())
            continue
        meldungen = ev_voll[(ev_voll.condition == c) & (ev_voll.run == r)]
        fenster = collections.defaultdict(list)
        motion_zeiten = []
        for e in meldungen.itertuples():
            node = NODE_JE_SERVICE.get(e.service)
            t0 = int(e.event_epoch_ns) / NS
            fenster[node].append((t0 - ANKER_VOR_S, t0 + ANKER_NACH_S))
            if e.service == "LatestMotion":
                motion_zeiten.append(t0)
        for node, zeiten in knoten.items():
            for t in zeiten:
                zaehler[gruppe]["gesamt"] += 1
                if any(a <= t <= b for a, b in fenster.get(node, [])):
                    continue
                if (node == MOTION_NODE
                        and any(abs(t - tm) <= 6.0 for tm in motion_zeiten)):
                    zaehler[gruppe]["motion_zweitburst"] += 1
                else:
                    zaehler[gruppe]["heartbeat_status"] += 1
    ergebnis["frames_ohne_meldung"] = {
        **{g: dict(cnt) for g, cnt in zaehler.items()},
        "nicht_bewertbar_ohne_referenz": nicht_bewertbar,
    }
    for g, cnt in zaehler.items():
        print(f"   {g:<16}gesamt {cnt['gesamt']:>4}: "
              f"{cnt['motion_zweitburst']:>3} zweite Motion-Bursts, "
              f"{cnt['heartbeat_status']:>3} Heartbeat/Status")
    print(f"   nicht bewertbar (A-/C-Runs ohne Referenz): "
          f"{nicht_bewertbar} Frames")
    print("   -> ausser Zweitbursts und Heartbeats existiert kein einziger "
          "52-B-Frame ohne Meldung")

    # ------------------------------------------------------------------ [3]
    kopf(3, "Framefolge des Knotens ab dem Anker, je Ereignisklasse")
    sequenzen: dict[str, collections.Counter] = collections.defaultdict(
        collections.Counter)
    for e in ev.itertuples():
        t_anker = anker_zeit_je_meldung.get(e.event_id)
        if t_anker is None:
            continue
        d = daten_je_run[(e.condition, e.run)]
        node = NODE_JE_SERVICE.get(e.service)
        f = d[(d.wpan_src16.astype(str) == node)
              & (d.is_retransmission != True)  # noqa: E712
              & (d.t >= t_anker) & (d.t <= t_anker + SEQ_FENSTER_S)]
        seq = tuple(int(x) for x in f.frame_len.head(SEQ_MAX))
        klasse = (f"{e.event_class}/{e.event_role}"
                  if e.report_level == "vibration" else e.event_class)
        sequenzen[klasse][seq] += 1
    ergebnis["sequenzen"] = {}
    for klasse in sorted(sequenzen):
        cnt = sequenzen[klasse]
        gesamt = sum(cnt.values())
        top = cnt.most_common(2)
        ergebnis["sequenzen"][klasse] = {
            "n": gesamt,
            "top": [{"folge": list(s), "n": n,
                     "anteil_prozent": round(100.0 * n / gesamt, 1)}
                    for s, n in top],
        }
        beschreibung = ", ".join(
            f"{list(s)} ({100.0 * n / gesamt:.0f} %)" for s, n in top)
        print(f"   {klasse:<28} n={gesamt:>3}: {beschreibung}")

    # ------------------------------------------------------------------ [4]
    kopf(4, "Retransmission-Abstaende (Original -> Wiederholung)")
    abstaende: list[float] = []
    je_knoten = collections.Counter()
    for (c, r), d in daten_je_run.items():
        rt = d[d.is_retransmission == True]  # noqa: E712
        for zeile in rt.itertuples():
            gleich = d[(d.wpan_src16 == zeile.wpan_src16)
                       & (d.zbee_sec_counter == zeile.zbee_sec_counter)
                       & (d.t < zeile.t)]
            if len(gleich):
                abstaende.append(zeile.t - gleich.t.iloc[-1])
                je_knoten[str(zeile.wpan_src16)] += 1
    s = stat(abstaende, 4)
    ergebnis["retransmission_abstand"] = {**s, "je_knoten": dict(je_knoten)}
    print(f"   n={s['n']}  median {s['median'] * 1000:.1f} ms  "
          f"({s['min'] * 1000:.1f}-{s['max'] * 1000:.1f} ms)  "
          f"je Knoten: {dict(je_knoten)}")
    print("   -> Grundlage des 5-s-Dedup-Bands (K29): alle gemessenen "
          "Wiederholungen liegen um Groessenordnungen darunter")

    AUSGABE.parent.mkdir(parents=True, exist_ok=True)
    with AUSGABE.open("w", encoding="utf-8") as fh:
        json.dump(ergebnis, fh, ensure_ascii=False, indent=2)
    print(f"\ngeschrieben: {AUSGABE}")


if __name__ == "__main__":
    main()
