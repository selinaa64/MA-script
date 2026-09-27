#!/usr/bin/env python3
"""Analyse, Teil 2: Zusammensetzung und Zeitkonstanten des Zigbee-Verkehrs.

Liefert die bisher nur in Notizen/Einzelanalysen belegten Groessen des
Kapitels "Analyse des Netzwerkverkehrs" reproduzierbar aus den prepared-
Daten und der Ground Truth:

    [1] Zusammensetzung des Baseline-Verkehrs nach Frame-Typ
        -> Anteil protokollbedingter Frames (Polls, ACKs, Kommandos)
    [2] Poll-Takte je Sensorknoten im Leerlauf (Data-Request-IATs, Baselines)
    [3] Fast-Poll nach Ereignissen (Data-Request-IATs unmittelbar nach
        einer Sensormeldung, Ereignis-Runs)
    [4] 2-Stunden-Statusheartbeat (52-B-Frames in den Langzeitbaselines)
    [5] Zeitkonstanten der Ereignisse aus der Bewertungsreferenz:
        Kopplung Kontakt->Erschuetterung, Restore-Abstand je Episode
    [6] Versatz manuelles Label -> naechster 52-B-Ereignisframe je Klasse
        (der Anker-Beleg fuer die Fensterbildung in Kapitel 5) sowie der
        Motion-Doppelburst-Abstand

Nur lesen, nichts an der Pipeline aendern. Ausgabe:
    pipeline_output/analysis/event_structure.json   (fuer make_thesis_numbers)
    Konsolenreport

Aufruf aus 02_BL_events/:
    python analysis_pipeline/analyze_event_structure.py
"""
from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import (OUTPUT_ROOT, PREPARED_DIR, PREPARED_ZIGBEE_DIR)

GT = PREPARED_DIR / "ground_truth"
AUSGABE = OUTPUT_ROOT / "analysis" / "event_structure.json"

NS = 1_000_000_000

KONTAKT_NODE = "0x748c"   # Fensterkontakt inkl. Erschuetterungssensor
MOTION_NODE = "0x7995"    # Bewegungsmelder
EREIGNIS_LAENGE = 52      # empirischer 52-B-Ereignisanker (geraetespezifisch)

# Data-Request-IATs oberhalb dieser Schwelle sind keine Taktabstaende mehr,
# sondern Uebergaenge zwischen Poll-Phasen (z. B. nach Fast-Poll-Ende).
POLL_IAT_MAX_S = 60.0
# Untergrenze (Konvention, 25.09.): IATs im Millisekundenbereich sind
# MAC-Wiederholungen desselben Data Requests. Sie sind NICHT ueber
# is_retransmission filterbar - MAC-Kommandos tragen keinen Security-
# Counter, die Spalte ist dort leer (geprueft: 0 von 242 markiert).
POLL_IAT_MIN_S = 0.05
# Fast-Poll-Fenster nach einer Sensormeldung.
FASTPOLL_FENSTER_S = 10.0
# Suchfenster fuer den naechsten Ereignisframe um ein manuelles Label.
LABEL_FRAME_FENSTER_S = 10.0


def kopf(nr: int, text: str) -> None:
    print(f"\n=== [{nr}] {text} " + "=" * max(1, 62 - len(text)))


def lade_zigbee(condition: str, run: str) -> pd.DataFrame:
    p = PREPARED_ZIGBEE_DIR / condition / run / f"{condition}_{run}_ZIGBEE.csv"
    d = pd.read_csv(p, low_memory=False)
    d["t"] = d["epoch_ns"].astype("int64") / NS
    return d


def stat(werte: list[float], nachkomma: int = 2) -> dict:
    if not werte:
        return {"n": 0}
    return {
        "n": len(werte),
        "min": round(min(werte), nachkomma),
        "median": round(statistics.median(werte), nachkomma),
        "max": round(max(werte), nachkomma),
    }


def main() -> None:
    run_index = pd.read_csv(PREPARED_DIR / "run_index.csv")
    runs = [(r.condition, r.run) for r in run_index.itertuples() if r.usable]
    # ENTWICKLUNGSSATZ: die Generalisierungsaufnahmen bleiben aus allen
    # ereignisbezogenen Statistiken dieses Skripts draussen (25.09.). Aus
    # ihnen werden Entwurfsentscheidungen (Fensterbreite, Anker,
    # Segmentierungsregeln) begruendet - GEN darf diese nicht mitpraegen,
    # sonst ist der spaetere Bestaetigungscharakter verwirkt.
    eval_events = pd.read_csv(GT / "eval_events.csv")
    eval_events = eval_events[~eval_events.condition.str.endswith("-GEN")]
    labels = pd.read_csv(GT / "events.csv")
    labels = labels[(labels.kind == "sensor_event")
                    & (~labels.condition.str.endswith("-GEN"))]

    baselines = [(c, r) for c, r in runs if c.startswith("B-")]
    ereignis_runs = sorted(set(zip(eval_events.condition, eval_events.run))
                           & set(runs))
    ergebnis: dict = {}

    # ------------------------------------------------------------------ [1]
    kopf(1, "Zusammensetzung des Baseline-Verkehrs (Zigbee)")
    kategorien = {"ack": 0, "mac_kommando": 0, "beacon": 0,
                  "nwk_kommando": 0, "nwk_daten": 0, "sonstig": 0}
    # Zusaetzlich je Run: die Gesamtsumme ist mengengewichtet und wird von
    # B-LONG dominiert; die Spanne je Run macht die Aussage dagegen robust
    # und deckt Ausreisser-Runs auf. Zwei Kennzahlen, zwei Saetze.
    anteil_je_run: list[float] = []
    for c, r in baselines:
        d = lade_zigbee(c, r)
        ft = d.wpan_frame_type.astype(str)
        nwk = d.zbee_nwk_frame_type.astype(str)
        daten = ft == "0x0001"
        run_nwk_daten = int((daten & (nwk == "0x0000")).sum())
        anteil_je_run.append(100.0 * (len(d) - run_nwk_daten) / len(d))
        kategorien["ack"] += int((ft == "0x0002").sum())
        kategorien["mac_kommando"] += int((ft == "0x0003").sum())
        kategorien["beacon"] += int((ft == "0x0000").sum())
        kategorien["nwk_kommando"] += int((daten & (nwk == "0x0001")).sum())
        kategorien["nwk_daten"] += run_nwk_daten
        kategorien["sonstig"] += int((daten & ~nwk.isin(["0x0000", "0x0001"])).sum())
    gesamt = sum(kategorien.values())
    anteil_protokoll = 100.0 * (gesamt - kategorien["nwk_daten"]) / gesamt
    ergebnis["zusammensetzung"] = {
        **kategorien, "gesamt": gesamt,
        "anteil_protokoll_prozent": round(anteil_protokoll, 1),
        "anteil_protokoll_je_run": stat(anteil_je_run, 1),
        "n_baseline_runs": len(baselines),
    }
    for k, v in kategorien.items():
        print(f"   {k:<14}{v:>8}  ({100 * v / gesamt:5.1f} %)")
    print(f"   gesamt        {gesamt:>8}  ueber {len(baselines)} Baseline-Runs")
    print(f"-> protokollbedingt (alles ausser NWK-Daten): "
          f"{anteil_protokoll:.1f} % (mengengewichtet)")
    jr = ergebnis["zusammensetzung"]["anteil_protokoll_je_run"]
    print(f"   je Run: {jr['min']}-{jr['max']} %, Median {jr['median']} %")

    # ------------------------------------------------------------------ [2]
    kopf(2, "Poll-Takte im Leerlauf (Data-Request-IATs, Baselines)")
    ergebnis["poll_takt"] = {}
    # Polls = Data Requests (wpan.cmd 0x04), nicht beliebige MAC-Kommandos.
    # Empirisch macht das in DIESEM Datensatz keinen Unterschied: alle
    # 44 937 MAC-Kommandos stammen von den zwei Sensoren und sind 0x04
    # (gemessen 25.09.). Der explizite Filter macht die Messung semantisch
    # korrekt und robust gegen kuenftige Aufnahmen mit anderen Kommandos
    # (z. B. Beacon/Association Requests nach einem Rejoin).
    for node, name in ((KONTAKT_NODE, "kontakt"), (MOTION_NODE, "motion")):
        iats: list[float] = []
        for c, r in baselines:
            d = lade_zigbee(c, r)
            dr = d[(d.wpan_frame_type.astype(str) == "0x0003")
                   & (d.wpan_cmd.astype(str) == "0x04")
                   & (d.wpan_src16.astype(str) == node)]
            diffs = dr.t.diff().dropna()
            iats += [x for x in diffs
                     if POLL_IAT_MIN_S <= x <= POLL_IAT_MAX_S]
        s = stat(iats)
        ergebnis["poll_takt"][name] = s
        print(f"   {name} ({node}): n={s['n']}  "
              f"median {s['median']} s  ({s['min']}-{s['max']} s)")

    # ------------------------------------------------------------------ [3]
    kopf(3, "Fast-Poll nach Sensormeldungen (Ereignis-Runs)")
    # Drei Messentscheidungen (25.09., nach Review):
    # 1. NUR der Knoten, dessen Sensor gemeldet hat - zugeordnet ueber die
    #    service-Spalte (ShutterContact UND VibrationSensor -> Kontaktknoten).
    #    Unter dem alten <2-s-Vorfilter war das fast wirkungslos (der andere
    #    Knoten liefert im Fenster hoechstens einen 7,5/15-s-IAT); noetig
    #    wird es durch Punkt 3, sonst verfaelschen dessen Basis-Polls die
    #    Gesamtverteilung.
    # 2. Ueberlappende Fenster dedupliziert: Open -> induzierter Shock liegen
    #    1,25-3,25 s auseinander, ihre Fenster teilen sich IATs desselben
    #    Knotens - jedes IAT-Paar zaehlt nur einmal.
    # 3. ERST alle IATs im Nachlauf sammeln, DANN <2 s als Kategorie
    #    auswerten. So ist die Existenz des Fast-Polls ein Ergebnis der
    #    Messung und keine Vorannahme des Filters.
    node_je_service = {"ShutterContact": KONTAKT_NODE,
                       "VibrationSensor": KONTAKT_NODE,
                       "LatestMotion": MOTION_NODE}
    alle_iats: list[float] = []
    gesehen: set[tuple] = set()
    for (c, r), grp in eval_events.groupby(["condition", "run"]):
        if (c, r) not in runs:
            continue
        d = lade_zigbee(c, r)
        dr = d[(d.wpan_frame_type.astype(str) == "0x0003")
               & (d.wpan_cmd.astype(str) == "0x04")]
        je_knoten = {n: sorted(g.t) for n, g in
                     dr.groupby(dr.wpan_src16.astype(str))}
        for e in grp.itertuples():
            node = node_je_service.get(e.service)
            zeiten_knoten = je_knoten.get(node, [])
            t0 = int(e.event_epoch_ns) / NS
            im_fenster = [x for x in zeiten_knoten
                          if t0 <= x <= t0 + FASTPOLL_FENSTER_S]
            for a, b in zip(im_fenster, im_fenster[1:]):
                schluessel = (c, r, node, round(a, 6))
                if b > a and schluessel not in gesehen:
                    gesehen.add(schluessel)
                    alle_iats.append(b - a)
    fast_iats = [x for x in alle_iats if x < 2.0]
    ergebnis["fast_poll"] = {
        "alle": stat(alle_iats),
        "fast": stat(fast_iats),
        "anteil_fast_prozent": round(100.0 * len(fast_iats)
                                     / len(alle_iats), 1) if alle_iats else 0,
    }
    fp = ergebnis["fast_poll"]
    print(f"   alle IATs des meldenden Knotens im "
          f"{FASTPOLL_FENSTER_S:.0f}-s-Nachlauf: n={fp['alle']['n']}  "
          f"median {fp['alle']['median']} s  "
          f"({fp['alle']['min']}-{fp['alle']['max']} s)")
    print(f"   davon < 2 s (Fast-Poll): n={fp['fast']['n']} "
          f"({fp['anteil_fast_prozent']} %)  "
          f"median {fp['fast']['median']} s")

    # ------------------------------------------------------------------ [4]
    kopf(4, "Status-Heartbeat in den Langzeitbaselines (52-B-Frames)")
    perioden: list[float] = []
    for c, r in [x for x in baselines if x[0].startswith("B-LONG")]:
        d = lade_zigbee(c, r)
        hb = d[(d.frame_len == EREIGNIS_LAENGE)
               & (d.wpan_src16.astype(str) == KONTAKT_NODE)
               & (d.is_retransmission != True)]  # noqa: E712
        perioden += [x for x in hb.t.diff().dropna() if x > 60]
    s = stat(perioden)
    ergebnis["heartbeat"] = s
    print(f"   Intervalle: n={s['n']}  median {s['median']} s  "
          f"({s['min']}-{s['max']} s)")

    # ------------------------------------------------------------------ [5]
    kopf(5, "Zeitkonstanten aus der Bewertungsreferenz")
    kopplung = [float(x) for x in eval_events.prev_contact_delta_s.dropna()]
    ergebnis["kopplung"] = stat(kopplung)
    onset = eval_events[eval_events.event_role == "onset"] \
        .set_index("episode_id").event_epoch_ns
    restore = eval_events[eval_events.event_role == "restore"] \
        .set_index("episode_id").event_epoch_ns
    gemeinsam = onset.index.intersection(restore.index)
    restore_abstand = [(int(restore[e]) - int(onset[e])) / NS
                       for e in gemeinsam]
    ergebnis["restore"] = stat(restore_abstand, 1)
    print(f"   Kopplung Kontakt->Erschuetterung: "
          f"{ergebnis['kopplung']['min']}-{ergebnis['kopplung']['max']} s "
          f"(n={ergebnis['kopplung']['n']})")
    print(f"   Restore-Abstand je Episode: "
          f"{ergebnis['restore']['min']}-{ergebnis['restore']['max']} s "
          f"(n={ergebnis['restore']['n']})")

    # ------------------------------------------------------------------ [6]
    kopf(6, "Label -> naechster 52-B-Frame je Klasse; Motion-Doppelburst")
    node_je_aktion = {"window_open": KONTAKT_NODE, "window_close": KONTAKT_NODE,
                      "shock": KONTAKT_NODE, "motion": MOTION_NODE}
    versatz: dict[str, list[float]] = {a: [] for a in node_je_aktion}
    burst_abstand: list[float] = []
    for (c, r), grp in labels.groupby(["condition", "run"]):
        if (c, r) not in runs:
            continue
        d = lade_zigbee(c, r)
        frames = {}
        for node in (KONTAKT_NODE, MOTION_NODE):
            f = d[(d.frame_len == EREIGNIS_LAENGE)
                  & (d.wpan_src16.astype(str) == node)
                  & (d.is_retransmission != True)]  # noqa: E712
            frames[node] = f.t.to_numpy()
        for lab in grp.itertuples():
            node = node_je_aktion[lab.action]
            t0 = int(lab.epoch_ns) / NS
            kandidaten = [x for x in frames[node]
                          if abs(x - t0) <= LABEL_FRAME_FENSTER_S]
            if kandidaten:
                naechster = min(kandidaten, key=lambda x: abs(x - t0))
                versatz[lab.action].append(round(naechster - t0, 3))
            if lab.action == "motion":
                nach = sorted(x for x in frames[MOTION_NODE]
                              if t0 - 2 <= x <= t0 + 15)
                paare = [b - a for a, b in zip(nach, nach[1:]) if b - a < 10]
                if paare:
                    burst_abstand.append(round(paare[0], 3))
    ergebnis["label_frame_versatz"] = {a: stat(v) for a, v in versatz.items()}
    # Beide Kontaktrichtungen zusammengefasst - so zitiert Kapitel 5 den
    # Anker-Versatz des Fensterkontakts mit einer Zahl.
    ergebnis["label_frame_versatz"]["kontakt"] = stat(
        versatz["window_open"] + versatz["window_close"])
    ergebnis["motion_doppelburst"] = stat(burst_abstand)

    # Restore-Abstand getrennt nach eigenstaendigen Episoden (entspricht der
    # Firmware-Ruecksetzzeit) und Episoden mit maskierten Retriggern (der
    # Zeitgeber startet bei jedem Trigger neu, ohne neue Meldung).
    onset_df = eval_events[eval_events.event_role == "onset"]
    dauer_je_klasse: dict[str, list[float]] = {}
    for e in gemeinsam:
        klasse = onset_df.loc[onset_df.episode_id == e, "event_class"].iloc[0]
        dauer_je_klasse.setdefault(
            "standalone" if klasse == "shock_standalone" else "mit_retrigger",
            []).append((int(restore[e]) - int(onset[e])) / NS)
    ergebnis["restore_standalone"] = stat(
        dauer_je_klasse.get("standalone", []), 1)
    ergebnis["restore_mit_retrigger"] = stat(
        dauer_je_klasse.get("mit_retrigger", []), 1)
    print(f"   Restore eigenstaendig: "
          f"{ergebnis['restore_standalone']['min']}-"
          f"{ergebnis['restore_standalone']['max']} s "
          f"(n={ergebnis['restore_standalone']['n']}); "
          f"mit Retriggern bis {ergebnis['restore_mit_retrigger']['max']} s")
    for a, v in versatz.items():
        s = stat(v)
        print(f"   {a:<13} n={s['n']:>3}  median {s['median']:>6} s  "
              f"({s['min']} bis {s['max']} s)")
    s = ergebnis["motion_doppelburst"]
    print(f"   Motion-Doppelburst: n={s['n']}  median {s['median']} s  "
          f"({s['min']}-{s['max']} s)")

    # ------------------------------------------------------------------ schreiben
    AUSGABE.parent.mkdir(parents=True, exist_ok=True)
    with AUSGABE.open("w", encoding="utf-8") as fh:
        json.dump(ergebnis, fh, ensure_ascii=False, indent=2)
    print(f"\ngeschrieben: {AUSGABE}")


if __name__ == "__main__":
    main()
