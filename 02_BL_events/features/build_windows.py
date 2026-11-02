#!/usr/bin/env python3
"""Stufe 5, Teil 1: Fensterliste fuer Problem A.

Legt fest, WELCHE Zeitabschnitte spaeter zu Merkmalsvektoren werden und
welches Label sie tragen. Gerechnet wird hier noch kein Merkmal.

Arbeitsplan: docs/feature_sets_event_classifier_ids_aktualisiert_v3.md,
Phase 4. Entscheidungen D1, D2, D9 vom 02.10.2026.

FENSTER (D1)
    Jedes Fenster ist [Anker - VOR_NS, Anker + NACH_NS), also -0,5 s bis
    +4,5 s um einen Zigbee-Frame eines Sensorknotens. Ereignis- und
    Negativfenster haben dieselbe Laenge.

EREIGNISFENSTER (kind = ereignis)
    Eines je Zielereignis mit Zigbee-Anker. Zielklassen (2.3 im Arbeitsplan):
        window_open, window_close, motion, shock (nur eigenstaendig)
    Der Anker ist der Zigbee-Ereignisframe aus der Referenz (Oracle-
    Segmentierung). Folgemeldungen - induzierte Erschuetterung,
    Rueckstellung, auch die Rueckstellung einer eigenstaendigen
    Erschuetterung - bekommen KEIN eigenes Fenster und keine Klasse. Sie
    bleiben als beobachtbarer Verkehr im Fenster ihres Zielereignisses, wenn
    sie hineinfallen, und werden dort nur gezaehlt (Spalten n_folge_*).
    clean_positive ist True, wenn im Fenster weder der Anker eines anderen
    Zielereignisses noch die Folgemeldung eines anderen Vorgangs liegt.
    Fenster mit clean_positive = False bleiben in der Liste; sie sind fuer
    eine Sensitivitaetspruefung gekennzeichnet, nicht entfernt.
    Verworfen wird ein Ereignisfenster, wenn
        anker_zeit_unsicher   vor dem Ankerframe fehlt ein Frame des Geraets;
                              der Frame ist als Zeitpunkt des Ereignisses
                              nicht belastbar
        counter_luecke        das Fenster ueberlappt die Spanne einer
                              Counter-Luecke: darin fehlt Verkehr
        ausserhalb_gueltigkeit das Fenster liegt nicht ganz im
                              Gueltigkeitsfenster des Runs
    Ein Zielereignis ohne Zigbee-Frame hat keinen Anker und damit kein
    Fenster (kein_zigbee_anker).

NEGATIVFENSTER (kind = negativ, klasse = idle)
    Liegen ausserhalb aller Sperrintervalle aus busy_intervals.csv (Stufe 2):
    60 s vor bis 150 s nach JEDER bekannten Meldung, gleich ob Ziel- oder
    Folgemeldung, und um jede Counter-Luecke. Damit kann keine Rueckstellung
    und keine induzierte Erschuetterung als idle gelabelt werden. Zusaetzlich
    prueft der Schritt jedes Negativfenster einzeln gegen alle bekannten
    Meldungen (eval_events, zigbee_events, api_events) und bricht ab, wenn
    eine darin liegt.

    Das ist bewusst eine konservative Definition: CLEAN IDLE fuer Problem A.
    Verkehr kurz vor und nach einem Ereignis fehlt in dieser Negativklasse.
    In Problem B muss er wieder enthalten sein; aus Problem A laesst sich
    deshalb keine Fehlalarmrate fuer den Live-Betrieb ableiten.

    Drei Herkuenfte (Spalte herkunft):
        hn_bericht_52b   verankert an einem Datenframe der Kandidatenlaenge
                         (52 B) von einem Sensorknoten, zu dem es keine
                         Meldung gibt. In den Baselines ist das der Bericht
                         alle zwei Stunden: gleiche Signatur wie ein
                         Kontaktereignis. Hard Negative
        hn_austausch     verankert am ersten Datenframe eines Knotens in
                         einem Austausch mit dem Koordinator (Check-in und
                         aehnliche), andere Laenge. Hard Negative mit
                         derselben Verankerung wie die Ereignisfenster
        idle_raster      festes Raster ab dem Beginn des Gueltigkeitsfensters,
                         Kachel an Kachel, ohne Bezug zu einem Frame
    Die ersten beiden verhindern das Anker-Artefakt: ein Ereignisfenster
    beginnt immer 0,5 s vor einem Datenframe eines Sensors, ein
    Rasterfenster fast nie. Funkwiederholungen sind nie Anker.
    Negativfenster ueberlappen sich nicht. Vorrang bei Ueberlappung:
    hn_bericht_52b, dann hn_austausch, dann idle_raster.

    VOLLSTAENDIGER POOL. Die Liste enthaelt JEDES gueltige Fenster; hier wird
    nicht gedeckelt und nicht gezogen. Auswahl und Ausgleich der Klassen
    geschehen in make_feature_set bzw. im Training, reproduzierbar mit festem
    Seed oder zeitlich geschichtet. Der groesste Teil der Rasterfenster
    stammt deshalb aus den beiden Langzeitaufnahmen.

    AUSWAHLFLUSS. Fuer jede Herkunft und jeden Run steht in
    windows_auswahlfluss.csv, was aus den rohen Kandidaten wurde:
        roh -> busy -> rand -> ueberlappung -> gueltig
    (bei Ereignisfenstern: roh -> kein_anker -> zeit_unsicher ->
    counter_luecke -> rand -> gueltig). Jeder Kandidat faellt in genau eine
    Spalte; geprueft wird, dass die Summe aufgeht.

    SONDERVERKEHR. Ein Negativfenster, das einen am Verkehr erkannten Vorgang
    der Baseline (Cloud-Neuaufbau, App-Sitzung, Update, Fehlerschleife des
    Clients ...), eine Verkehrsbeobachtung oder eine Systemmeldung beruehrt,
    bleibt im Pool und traegt deren Art in der Spalte sonderverkehr. Ob es
    als gewoehnliches idle oder als eigenes Hard Negative dient, entscheidet
    make_feature_set.

DATENSATZ
    Gebaut wird nur der Entwicklungssatz: alle Baselines und die
    Ereignisaufnahmen E-<W|M|S>-<A|B|C|D>. E-W-B-GEN (Holdout) und E-COMBI
    (Stresstest) werden nicht gelesen; der Schritt bricht ab, wenn eine
    unbekannte Bedingung im Run-Index steht oder ein Fenster aus einer
    ausgeschlossenen Aufnahme entstuende.

EINGABE (nur lesen)
    prepared/run_index.csv, prepared/ground_truth/{eval_events, zigbee_events,
    api_events, busy_intervals, zigbee_counter_gaps}.csv, prepared/zigbee/...
    Aus der Analyse (muss vorher gelaufen sein):
        analysis_new/events/events_anker.csv           Anker, Ereignisart,
                                                       Zuordnung der Folgen
        analysis_new/events/events_beobachtungen.csv   Sonderverkehr in
        analysis_new/baseline/baseline_sonderintervalle.csv   den Runs
    Die Ankertabelle wird nicht neu gebildet, damit die Zuordnung Referenz ->
    Funkframe an genau einer Stelle definiert ist (analyze_events, Schritt A).

AUSGABE
    features/_windows/windows.csv      die Fensterliste
    qc/windows/windows_anzahl.csv      Fenster je Klasse, Herkunft,
                                       Konfiguration und Run
    qc/windows/windows_auswahlfluss.csv  roh -> Ausschlussgruende -> gueltig,
                                       je Run und Herkunft
    qc/windows/windows_verworfen.csv   jedes verworfene Ereignis- und
                                       frame-verankerte Fenster mit Grund
                                       (Rasterkacheln nur als Zahl im
                                       Auswahlfluss)
    qc/windows/windows_ueberlappung.csv  Ereignisfenster mit anderem
                                       Zielereignis oder Folgemeldung darin
    qc/windows/windows_runs.csv        jeder Run des Run-Index mit Rolle und
                                       Fensterzahl (Nachweis fuer GEN, COMBI)

Die Referenz dient hier dem Labeln und Pruefen. Keine Spalte dieser Liste
ausser start_ns und end_ns geht spaeter in ein Merkmal ein.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import ANALYSIS_NEW_DIR, E1_BEDINGUNGEN, E7_BEDINGUNGEN, EU_BEDINGUNGEN, FEATURES_DIR, PREPARED_DIR, PREPARED_ZIGBEE_DIR, QC_DIR

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "NEW_analysis_captures"))
from analyse_kern import (AUSTAUSCH_LUECKE_NS, KANDIDAT_LAENGEN_B, KOORDINATOR, lade_kanal,
                          lies_tabelle, schreibe_csv)

GT_DIR = PREPARED_DIR / "ground_truth"
RUN_INDEX_CSV = PREPARED_DIR / "run_index.csv"
EVAL_EVENTS_CSV = GT_DIR / "eval_events.csv"
ZIGBEE_EVENTS_CSV = GT_DIR / "zigbee_events.csv"
API_EVENTS_CSV = GT_DIR / "api_events.csv"
BUSY_INTERVALS_CSV = GT_DIR / "busy_intervals.csv"
ZIGBEE_GAPS_CSV = GT_DIR / "zigbee_counter_gaps.csv"

ANKER_CSV = ANALYSIS_NEW_DIR / "events" / "events_anker.csv"
BEOBACHTUNGEN_CSV = ANALYSIS_NEW_DIR / "events" / "events_beobachtungen.csv"
BASELINE_SONDERINTERVALLE_CSV = (ANALYSIS_NEW_DIR / "baseline"
                                 / "baseline_sonderintervalle.csv")

WINDOWS_CSV = FEATURES_DIR / "_windows" / "windows.csv"
QC_WINDOWS_DIR = QC_DIR / "windows"
ANZAHL_CSV = QC_WINDOWS_DIR / "windows_anzahl.csv"
VERWORFEN_CSV = QC_WINDOWS_DIR / "windows_verworfen.csv"
AUSWAHLFLUSS_CSV = QC_WINDOWS_DIR / "windows_auswahlfluss.csv"
UEBERLAPPUNG_CSV = QC_WINDOWS_DIR / "windows_ueberlappung.csv"
RUNS_CSV = QC_WINDOWS_DIR / "windows_runs.csv"

# D1 (entschieden 02.10.2026): Primaerfenster um den Zigbee-Anker.
VOR_NS = 500 * 10**6
NACH_NS = 4500 * 10**6

# Zielklassen (2.3 im Arbeitsplan). Schluessel ist die Klasse der Referenz;
# nur Primaerereignisse (ereignisart = primaer in der Ankertabelle) zaehlen.
ZIELKLASSE = {"window_open": "window_open", "window_close": "window_close",
              "motion": "motion", "shock_standalone": "shock"}

# Datensatzrollen (2.4 im Arbeitsplan).
ENTWICKLUNG_EREIGNIS = {f"E-{art}-{konf}" for art in "WMS" for konf in "ABCD"}
AUSGESCHLOSSEN = {"E-W-B-GEN": "holdout", "E-COMBI": "stresstest",
                  **{c: "e7" for c in sorted(E7_BEDINGUNGEN)},  # E7-Bestaetigungslaeufe (FF2, R3 Option A, 21.10.2026)
                  **{c: "e1" for c in sorted(E1_BEDINGUNGEN)},  # E1-Bestaetigungslaeufe (FF2, Client-Stopp, 01.11.2026)
                  **{c: "eu" for c in sorted(EU_BEDINGUNGEN)}}  # EU-Bestaetigungslaeufe (FF2, Uplink-Trennung, 01.11.2026)
# Konfiguration der Baselines; muss zu KONFIGURATION in analyze_baseline.py
# passen. Bei den Ereignisaufnahmen ist es der letzte Buchstabe.
KONFIGURATION_BASELINE = {"B-A": "A", "B-B": "B", "B-C": "C", "B-D": "D",
                          "B-SESSION": "B", "B-LONG": "B", "B-LONG-A": "A"}

# Sonderintervalle der Baseline, die eine Stoerung der Messung sind und kein
# Verkehr: sie stehen schon als Sperrintervall in busy_intervals.csv.
NUR_MESSSTOERUNG = {"sniffer_loss"}


# =============================================================================
# EINLESEN
# =============================================================================

def lade_runs() -> pd.DataFrame:
    """Run-Index mit Rolle und Konfiguration. Jede Bedingung muss bekannt
    sein: eine neue Aufnahme soll weder still im Entwicklungssatz landen noch
    still fehlen."""
    r = pd.DataFrame(lies_tabelle(RUN_INDEX_CSV))
    r = r[r["usable"] == "True"].copy()
    unbekannt = sorted(set(r["condition"]) - ENTWICKLUNG_EREIGNIS - set(AUSGESCHLOSSEN)
                       - set(KONFIGURATION_BASELINE))
    if unbekannt:
        raise ValueError(f"Unbekannte Bedingung im Run-Index: {unbekannt}")
    r["rolle"] = [AUSGESCHLOSSEN.get(c, "entwicklung") for c in r["condition"]]
    r["art"] = ["baseline" if c in KONFIGURATION_BASELINE else "ereignis"
                for c in r["condition"]]
    r["konfiguration"] = [KONFIGURATION_BASELINE.get(c, c.split("-")[-1])
                          if c not in AUSGESCHLOSSEN else "" for c in r["condition"]]
    for spalte in ("valid_from_ns", "valid_to_ns"):
        r[spalte] = r[spalte].astype("int64")
    return r.sort_values(["condition", "run"], ignore_index=True)


def je_run(tabelle: pd.DataFrame, von: str, bis: str) -> dict:
    """(condition, run) -> Liste aus (von_ns, bis_ns), zeitlich sortiert."""
    aus = {}
    for (cond, run), g in tabelle.groupby(["condition", "run"]):
        aus[(cond, run)] = sorted(zip(g[von].astype("int64"), g[bis].astype("int64")))
    return aus


def vereinige(intervalle: list[tuple[int, int]]) -> list[tuple[int, int]]:
    aus: list[list[int]] = []
    for von, bis in sorted(intervalle):
        if aus and von <= aus[-1][1]:
            aus[-1][1] = max(aus[-1][1], bis)
        else:
            aus.append([von, bis])
    return [(v, b) for v, b in aus]


def beruehrt(start: int, ende: int, intervalle: list[tuple[int, int]]) -> bool:
    """Ueberlappt [start, ende) eines der Intervalle [von, bis]?"""
    return any(von < ende and start <= bis for von, bis in intervalle)


def bekannte_meldungen() -> dict:
    """(condition, run) -> Zeitpunkte ALLER bekannten Sensormeldungen aus allen
    drei Quellen, gleich ob Ziel- oder Folgemeldung. Gegen sie wird jedes
    Negativfenster geprueft."""
    zeiten: dict = {}
    for pfad, spalte, nur in ((EVAL_EVENTS_CSV, "event_epoch_ns", None),
                              (ZIGBEE_EVENTS_CSV, "frame_epoch_ns", None),
                              (API_EVENTS_CSV, "received_epoch_ns", "sensor_report")):
        for z in lies_tabelle(pfad):
            if nur is None or z["kind"] == nur:
                zeiten.setdefault((z["condition"], z["run"]), []).append(int(z[spalte]))
    return {k: np.array(sorted(v), dtype="int64") for k, v in zeiten.items()}


def sonderverkehr() -> dict:
    """(condition, run) -> Liste aus (von_ns, bis_ns, art): am Verkehr erkannte
    Vorgaenge der Baselines, Verkehrsbeobachtungen und Systemmeldungen der
    Ereignisaufnahmen. Kein Ausschluss, nur Kennzeichnung."""
    aus: dict = {}
    for z in lies_tabelle(BASELINE_SONDERINTERVALLE_CSV):
        if z["art"] not in NUR_MESSSTOERUNG:
            aus.setdefault((z["condition"], z["run"]), []).append(
                (int(z["von_ns"]), int(z["bis_ns"]), z["art"]))
    if BEOBACHTUNGEN_CSV.exists():
        for z in lies_tabelle(BEOBACHTUNGEN_CSV):
            aus.setdefault((z["condition"], z["run"]), []).append(
                (int(z["von_ns"]), int(z["bis_ns"]), z["art"]))
    return aus


# =============================================================================
# EREIGNISFENSTER
# =============================================================================

def ereignisfenster(runs: pd.DataFrame, luecken: dict) -> tuple[list[dict], list[dict],
                                                                 list[dict]]:
    """Ein Fenster je Zielereignis mit Zigbee-Anker.

    Rueckgabe: Fenster, verworfene Fenster, Ueberlappungen. Zu jedem Fenster
    wird gezaehlt, was ausser dem eigenen Anker darin liegt:
        n_ziel_im_fenster    Anker anderer Zielereignisse
        n_folge_eigen        Folgemeldungen desselben Vorgangs (induzierte
                             Erschuetterung, Rueckstellung)
        n_folge_fremd        Folgemeldungen eines anderen Vorgangs
    Folgemeldungen ohne Zigbee-Frame zaehlen mit ihrer API-Zeit.
    """
    anker = pd.DataFrame(lies_tabelle(ANKER_CSV))
    fehlt = set(zip(runs.loc[(runs["rolle"] == "entwicklung") & (runs["art"] == "ereignis"),
                             "condition"],
                    runs.loc[(runs["rolle"] == "entwicklung") & (runs["art"] == "ereignis"),
                             "run"])) - set(zip(anker["condition"], anker["run"]))
    if fehlt:
        raise ValueError(f"Ankertabelle ohne Zeilen fuer {sorted(fehlt)} - "
                         f"analyze_events.py neu laufen lassen")
    if set(anker["condition"]) & set(AUSGESCHLOSSEN):
        raise ValueError("Ankertabelle enthaelt eine ausgeschlossene Aufnahme")
    anker["zeit_ns"] = [int(a) if a != "" else int(b)
                        for a, b in zip(anker["anker_ns"], anker["api_ns"])]

    gueltig = {(r.condition, r.run): r for r in runs.itertuples(index=False)}
    fenster, verworfen, ueberlappung = [], [], []
    for (cond, run), g in anker.groupby(["condition", "run"], sort=True):
        r = gueltig[(cond, run)]
        ziel = g[(g["ereignisart"] == "primaer") & g["event_class"].isin(ZIELKLASSE)]
        for z in ziel.itertuples(index=False):
            basis = {"condition": cond, "run": run, "konfiguration": r.konfiguration,
                     "kind": "ereignis", "klasse": ZIELKLASSE[z.event_class],
                     "herkunft": "referenz", "event_id": z.event_id}
            if z.anker_ns == "":
                verworfen.append(basis | {"anker_ns": "", "grund": "kein_zigbee_anker"})
                continue
            t0 = int(z.anker_ns)
            start, ende = t0 - VOR_NS, t0 + NACH_NS
            grund = ("anker_zeit_unsicher" if z.anchor_status != "ok" else
                     "ausserhalb_gueltigkeit" if start < r.valid_from_ns or ende > r.valid_to_ns
                     else "counter_luecke" if beruehrt(start, ende, luecken.get((cond, run), []))
                     else "")
            if grund:
                verworfen.append(basis | {"anker_ns": t0, "grund": grund})
                continue
            andere = g[(g["event_id"] != z.event_id)
                       & (g["zeit_ns"] >= start) & (g["zeit_ns"] < ende)]
            ziele = andere[(andere["ereignisart"] == "primaer")
                           & andere["event_class"].isin(ZIELKLASSE)]
            folgen = andere[andere["ereignisart"] != "primaer"]
            eigen = folgen[folgen["primaer_event_id"] == z.event_id]
            fremd = folgen[folgen["primaer_event_id"] != z.event_id]
            fenster.append(basis | {
                "anker_ns": t0, "start_ns": start, "end_ns": ende,
                "t_rel_s": round((t0 - r.valid_from_ns) / 1e9, 3),
                "n_ziel_im_fenster": len(ziele), "n_folge_eigen": len(eigen),
                "n_folge_fremd": len(fremd),
                "clean_positive": len(ziele) == 0 and len(fremd) == 0,
                "sonderverkehr": "",
            })
            for art, teil in (("zielereignis", ziele), ("folge_eigen", eigen),
                              ("folge_fremd", fremd)):
                for x in teil.itertuples(index=False):
                    ueberlappung.append({
                        "condition": cond, "run": run, "konfiguration": r.konfiguration,
                        "klasse": ZIELKLASSE[z.event_class], "event_id": z.event_id,
                        "art": art, "andere_event_id": x.event_id,
                        "andere_meldung": f"{x.event_class}:{x.event_role}",
                        "abstand_s": round((x.zeit_ns - t0) / 1e9, 3),
                        "andere_ohne_zigbee_anker": x.anker_ns == "",
                    })
    return fenster, verworfen, ueberlappung


# =============================================================================
# NEGATIVFENSTER
# =============================================================================

def frame_anker(zigbee: pd.DataFrame) -> list[tuple[int, str]]:
    """Zeitpunkte, an denen ein Negativfenster wie ein Ereignisfenster
    verankert werden kann: Datenframes eines Sensorknotens an den Koordinator.

        hn_bericht_52b   jeder solche Frame der Kandidatenlaenge, der keine
                         Funkwiederholung ist
        hn_austausch     der erste Frame des Knotens in einem Austausch mit
                         dem Koordinator, andere Laenge, ebenfalls keine
                         Funkwiederholung. Austausch wie in Z3: Datenframes
                         zwischen Knoten und Koordinator, die hoechstens
                         AUSTAUSCH_LUECKE_NS auseinanderliegen

    Die Kurzadresse dient nur dazu, die Frames eines Senders zusammenzufassen
    (2.2 im Arbeitsplan); ihr Wert wird nicht weitergegeben.
    """
    daten = zigbee[zigbee["wpan_frame_type"] == "0x0001"]
    knoten = sorted(set(daten.loc[(daten["wpan_dst16"] == KOORDINATOR)
                                  & ~daten["wpan_src16"].isin(["", KOORDINATOR, "0xffff"]),
                                  "wpan_src16"]))
    anker = []
    for k in knoten:
        vom = (daten["wpan_src16"] == k) & (daten["wpan_dst16"] == KOORDINATOR)
        zum = (daten["wpan_src16"] == KOORDINATOR) & (daten["wpan_dst16"] == k)
        m = daten[vom | zum]
        neu = (m["epoch_ns"].diff() > AUSTAUSCH_LUECKE_NS) | (m["epoch_ns"].diff().isna())
        ist_vom = (m["wpan_src16"] == k).to_numpy()
        erstsendung = (m["is_retransmission"] != "True").to_numpy()
        hat_laenge = m["frame_len"].isin(KANDIDAT_LAENGEN_B).to_numpy()
        kandidat = ist_vom & hat_laenge & erstsendung
        erster = ist_vom & neu.to_numpy() & ~hat_laenge & erstsendung
        anker += [(int(t), "hn_bericht_52b") for t in m.loc[kandidat, "epoch_ns"]]
        anker += [(int(t), "hn_austausch") for t in m.loc[erster, "epoch_ns"]]
    return sorted(anker)


def negativfenster(runs: pd.DataFrame, gesperrt: dict, meldungen: dict, sonder: dict
                   ) -> tuple[list[dict], list[dict], list[dict]]:
    """Negativfenster je Run des Entwicklungssatzes: der vollstaendige Pool.

    Rueckgabe: Fenster, verworfene frame-verankerte Fenster, Auswahlfluss je
    Run und Herkunft. Jeder rohe Kandidat faellt in genau eine Spalte:
        busy          beruehrt ein Sperrintervall (Meldung oder Luecke)
        rand          liegt nicht ganz im Gueltigkeitsfenster
        ueberlappung  schneidet ein Negativfenster mit Vorrang
        gueltig       steht in der Fensterliste
    Geprueft wird in dieser Reihenfolge; der erste Grund zaehlt.
    """
    fenster, verworfen, fluss = [], [], []
    laenge = VOR_NS + NACH_NS
    for r in runs[runs["rolle"] == "entwicklung"].itertuples(index=False):
        key = (r.condition, r.run)
        sperren = vereinige(gesperrt.get(key, []))
        zigbee = lade_kanal(PREPARED_ZIGBEE_DIR / r.condition / r.run
                            / f"{r.condition}_{r.run}_ZIGBEE.csv")
        basis = {"condition": r.condition, "run": r.run, "konfiguration": r.konfiguration,
                 "kind": "negativ", "klasse": "idle", "event_id": ""}
        belegt: list[tuple[int, int]] = []
        gueltige: list[dict] = []

        def einordnen(herkunft: str, kandidaten: list[tuple[int, int]],
                      merken: bool) -> None:
            """kandidaten: (anker_ns, start_ns). Ordnet jeden ein und zaehlt."""
            zahl = dict.fromkeys(["roh", "busy", "rand", "ueberlappung", "gueltig"], 0)
            for t0, start in kandidaten:
                ende = start + laenge
                zahl["roh"] += 1
                grund = ("busy" if beruehrt(start, ende, sperren) else
                         "rand" if start < r.valid_from_ns or ende > r.valid_to_ns else
                         "ueberlappung" if beruehrt(start, ende - 1, belegt) else "")
                if grund:
                    zahl[grund] += 1
                    if merken:
                        verworfen.append(basis | {"herkunft": herkunft, "anker_ns": t0,
                                                  "grund": grund})
                    continue
                zahl["gueltig"] += 1
                belegt.append((start, ende - 1))
                gueltige.append(basis | {"herkunft": herkunft, "anker_ns": t0,
                                         "start_ns": start, "end_ns": ende})
            fluss.append({"condition": r.condition, "run": r.run,
                          "konfiguration": r.konfiguration, "kind": "negativ",
                          "herkunft": herkunft} | zahl)

        # --- frame-verankert, Vorrang hn_bericht_52b ---
        anker = frame_anker(zigbee)
        for herkunft in ("hn_bericht_52b", "hn_austausch"):
            einordnen(herkunft, [(t0, t0 - VOR_NS) for t0, h in anker if h == herkunft],
                      merken=True)
        # --- festes Raster ab dem Beginn des Gueltigkeitsfensters ---
        einordnen("idle_raster",
                  [(start + VOR_NS, start)
                   for start in range(r.valid_from_ns, r.valid_to_ns - laenge + 1, laenge)],
                  merken=False)

        zeiten = meldungen.get(key, np.array([], dtype="int64"))
        for f in gueltige:
            if ((zeiten >= f["start_ns"]) & (zeiten < f["end_ns"])).any():
                raise ValueError(f"{r.condition}/{r.run}: Negativfenster bei "
                                 f"{f['start_ns']} enthaelt eine bekannte Meldung")
            arten = sorted({art for von, bis, art in sonder.get(key, [])
                            if von < f["end_ns"] and f["start_ns"] <= bis})
            fenster.append(f | {
                "t_rel_s": round((f["anker_ns"] - r.valid_from_ns) / 1e9, 3),
                "n_ziel_im_fenster": 0, "n_folge_eigen": 0, "n_folge_fremd": 0,
                "clean_positive": "", "sonderverkehr": "|".join(arten)})
    return fenster, verworfen, fluss


# =============================================================================
# PRUEFEN UND AUSGEBEN
# =============================================================================

def pruefe(fenster: pd.DataFrame, runs: pd.DataFrame) -> None:
    """Eigenschaften, die die Fensterliste haben MUSS. Verstoss = Abbruch."""
    gueltig = {(r.condition, r.run): r for r in runs.itertuples(index=False)}
    fehler = []
    schlecht = set(fenster["condition"]) & set(AUSGESCHLOSSEN)
    if schlecht:
        fehler.append(f"Fenster aus ausgeschlossenen Aufnahmen: {sorted(schlecht)}")
    for (cond, run), g in fenster.groupby(["condition", "run"]):
        r = gueltig[(cond, run)]
        if r.rolle != "entwicklung":
            fehler.append(f"{cond}/{run}: Rolle {r.rolle}")
        if (g["start_ns"] < r.valid_from_ns).any() or (g["end_ns"] > r.valid_to_ns).any():
            fehler.append(f"{cond}/{run}: Fenster ausserhalb des Gueltigkeitsfensters")
        if ((g["end_ns"] - g["start_ns"]) != VOR_NS + NACH_NS).any():
            fehler.append(f"{cond}/{run}: Fenster mit falscher Laenge")
        neg = g[g["kind"] == "negativ"].sort_values("start_ns")
        if (neg["start_ns"].to_numpy()[1:] < neg["end_ns"].to_numpy()[:-1]).any():
            fehler.append(f"{cond}/{run}: Negativfenster ueberlappen")
        ev = g[g["kind"] == "ereignis"]
        for n in neg.itertuples(index=False):
            if ((ev["start_ns"] < n.end_ns) & (n.start_ns < ev["end_ns"])).any():
                fehler.append(f"{cond}/{run}: Negativfenster ueberlappt ein Ereignisfenster")
                break
    if fenster["window_id"].duplicated().any():
        fehler.append("window_id nicht eindeutig")
    if fehler:
        raise ValueError("Fensterliste verletzt Invarianten:\n   " + "\n   ".join(fehler))


def main() -> None:
    def drucke(t: pd.DataFrame | pd.Series) -> None:
        print(t.to_string(na_rep="-").replace("\n", "\n   ").join(["   ", ""]))

    runs = lade_runs()
    busy = pd.DataFrame(lies_tabelle(BUSY_INTERVALS_CSV))
    gesperrt = je_run(busy, "from_ns", "to_ns")
    luecken = je_run(pd.DataFrame(lies_tabelle(ZIGBEE_GAPS_CSV)), "t_vorher_ns", "t_nachher_ns")
    meldungen = bekannte_meldungen()

    ereignis, verworfen_e, ueberlappung = ereignisfenster(runs, luecken)
    negativ, verworfen_n, fluss = negativfenster(runs, gesperrt, meldungen, sonderverkehr())

    fenster = pd.DataFrame(ereignis + negativ)
    fenster = fenster.sort_values(["condition", "run", "start_ns"], ignore_index=True)
    fenster.insert(0, "datensatz", "entwicklung")
    fenster.insert(0, "window_id", [f"{c}_{r}_w{i:05d}" for c, r, i in zip(
        fenster["condition"], fenster["run"],
        fenster.groupby(["condition", "run"]).cumcount() + 1)])
    pruefe(fenster, runs)

    spalten = ["window_id", "datensatz", "condition", "run", "konfiguration", "kind", "klasse",
               "herkunft", "event_id", "anker_ns", "start_ns", "end_ns", "t_rel_s",
               "n_ziel_im_fenster", "n_folge_eigen", "n_folge_fremd", "clean_positive",
               "sonderverkehr"]
    schreibe_csv(WINDOWS_CSV, fenster[spalten].to_dict("records"))

    print(f"Fensterliste: {len(fenster)} Fenster, {VOR_NS / 1e9:.1f} s vor bis "
          f"{NACH_NS / 1e9:.1f} s nach dem Anker")
    print(f"   {WINDOWS_CSV}")

    ev = fenster[fenster["kind"] == "ereignis"]

    # --- 1. Anzahl je Klasse, Herkunft, Konfiguration und Run ---
    anzahl = (fenster.groupby(["kind", "klasse", "herkunft", "konfiguration", "condition", "run"])
              .size().rename("fenster").reset_index())
    schreibe_csv(ANZAHL_CSV, anzahl.to_dict("records"))
    print("\n1. Fenster je Klasse und Konfiguration (Runs in Klammern)")
    tab = fenster.groupby(["kind", "klasse", "konfiguration"]).agg(
        fenster=("window_id", "size"),
        runs=("run", lambda x: len(set(zip(fenster.loc[x.index, "condition"], x)))))
    drucke((tab["fenster"].astype(str) + " (" + tab["runs"].astype(str) + ")")
           .unstack("konfiguration"))
    print("\n   Ereignisfenster je Aufnahme und Run")
    drucke(pd.crosstab([ev["condition"], ev["klasse"]], ev["run"]))

    # --- 2. Auswahlfluss ---
    verworfen = pd.DataFrame(verworfen_e + verworfen_n)
    schreibe_csv(VERWORFEN_CSV, verworfen.to_dict("records"))
    gruende_e = ["kein_zigbee_anker", "anker_zeit_unsicher", "counter_luecke",
                 "ausserhalb_gueltigkeit"]
    ve = pd.DataFrame(verworfen_e)
    for (cond, run), g in ev.groupby(["condition", "run"]):
        weg = ve[(ve["condition"] == cond) & (ve["run"] == run)]
        zahl = {grund: int((weg["grund"] == grund).sum()) for grund in gruende_e}
        fluss.append({"condition": cond, "run": run,
                      "konfiguration": g["konfiguration"].iloc[0], "kind": "ereignis",
                      "herkunft": "referenz", "roh": len(g) + len(weg),
                      "kein_anker": zahl["kein_zigbee_anker"],
                      "zeit_unsicher": zahl["anker_zeit_unsicher"],
                      "counter_luecke": zahl["counter_luecke"],
                      "rand": zahl["ausserhalb_gueltigkeit"], "gueltig": len(g)})
    fl = pd.DataFrame(fluss).fillna(0)
    spalten_fluss = ["roh", "kein_anker", "zeit_unsicher", "counter_luecke", "busy", "rand",
                     "ueberlappung", "gueltig"]
    fl[spalten_fluss] = fl[spalten_fluss].astype(int)
    fl = fl[["condition", "run", "konfiguration", "kind", "herkunft"] + spalten_fluss]
    fl = fl.sort_values(["kind", "herkunft", "condition", "run"], ignore_index=True)
    if (fl["roh"] != fl[spalten_fluss[1:]].sum(axis=1)).any():
        raise ValueError("Auswahlfluss geht nicht auf: roh != Summe der Spalten")
    je_fenster = fenster.groupby(["condition", "run", "herkunft"]).size()
    if (fl.set_index(["condition", "run", "herkunft"])["gueltig"]
            .reindex(je_fenster.index) != je_fenster).any():
        raise ValueError("Auswahlfluss und Fensterliste stimmen nicht ueberein")
    schreibe_csv(AUSWAHLFLUSS_CSV, fl.to_dict("records"))
    fl["quelle"] = np.where(fl["condition"].isin(KONFIGURATION_BASELINE), "baseline",
                            "ereignisaufnahme")
    print("\n2. Auswahlfluss je Herkunft: roh -> Ausschlussgruende -> gueltig "
          "(jeder Kandidat in genau einer Spalte; je Run in windows_auswahlfluss.csv)")
    drucke(fl.groupby(["kind", "herkunft", "quelle"])[spalten_fluss].sum())
    print("   je Konfiguration (gueltig / roh)")
    summe = fl.groupby(["kind", "herkunft", "konfiguration"])[["gueltig", "roh"]].sum()
    drucke((summe["gueltig"].astype(str) + " / " + summe["roh"].astype(str))
           .unstack("konfiguration"))
    print("   Verworfene Ereignisfenster einzeln")
    drucke(ve[["condition", "run", "klasse", "event_id", "grund"]]
           .set_index(["condition", "run"]))

    # --- 3. und 4. Ueberlappungen ---
    ue = pd.DataFrame(ueberlappung)
    schreibe_csv(UEBERLAPPUNG_CSV, ue.to_dict("records"))
    start = ev.sort_values(["condition", "run", "start_ns"])
    schnitt = int((start.groupby(["condition", "run"])["start_ns"].shift(-1)
                   < start["end_ns"]).sum())
    print(f"\n3. Ueberlappung mit anderen Zielereignissen: {schnitt} Ereignisfenster "
          f"schneiden ein anderes Ereignisfenster; "
          f"{int((ev['n_ziel_im_fenster'] > 0).sum())} enthalten den Anker eines anderen "
          f"Zielereignisses")
    print("\n4. Folgemeldungen in Ereignisfenstern (Fenster mit mindestens einer / alle)")
    tab = ev.groupby("klasse").agg(
        fenster=("window_id", "size"),
        mit_eigener_folge=("n_folge_eigen", lambda x: int((x > 0).sum())),
        mit_fremder_folge=("n_folge_fremd", lambda x: int((x > 0).sum())),
        clean_positive=("clean_positive", lambda x: int((x == True).sum())))  # noqa: E712
    drucke(tab)
    if len(ue):
        print("   Welche Meldungen liegen im Fenster, mit Abstand zum Anker in s")
        drucke(ue.groupby(["klasse", "art", "andere_meldung"])["abstand_s"]
               .agg(["size", "min", "median", "max"]).round(2))

    # --- 5. Herkunft der Negativfenster ---
    neg = fenster[fenster["kind"] == "negativ"]
    neg = neg.assign(quelle=np.where(neg["condition"].isin(KONFIGURATION_BASELINE),
                                     "baseline", "ereignisaufnahme"))
    print(f"\n5. Negativfenster im Pool nach Herkunft und Quelle ({len(neg)}, ohne Deckel)")
    drucke(pd.crosstab([neg["herkunft"], neg["quelle"]], neg["konfiguration"],
                       margins=True, margins_name="gesamt"))
    lang = neg[neg["condition"].isin(["B-LONG", "B-LONG-A"])]
    print(f"   davon aus den beiden Langzeitaufnahmen: {len(lang)} "
          f"({len(lang) / len(neg):.1%})")
    print("   mit Sonderverkehr im Fenster (markiert, im Pool behalten):")
    mit = neg[neg["sonderverkehr"] != ""]
    drucke(pd.crosstab(mit["sonderverkehr"], mit["herkunft"], margins=True,
                       margins_name="gesamt"))
    print(f"   Negativfenster mit bekannter Meldung darin: 0 (einzeln geprueft gegen "
          f"{sum(len(v) for v in meldungen.values())} Zeitpunkte aus drei Quellen)")

    # --- 6. und 7. Abdeckung und Datensatzrollen ---
    je = fenster.groupby(["condition", "run", "kind"]).size().unstack("kind", fill_value=0)
    runs_qc = runs[["condition", "run", "rolle", "art", "konfiguration"]].merge(
        je.reset_index(), on=["condition", "run"], how="left").fillna(0)
    for spalte in ("ereignis", "negativ"):
        runs_qc[spalte] = runs_qc.get(spalte, 0).astype(int)
    schreibe_csv(RUNS_CSV, runs_qc.to_dict("records"))
    print("\n6. Alle Fenster liegen ganz im Gueltigkeitsfenster ihres Runs und haben die "
          "Laenge 5,0 s (geprueft, Verstoss waere Abbruch)")
    print("\n7. Datensatzrollen: Fenster je Rolle")
    drucke(runs_qc.groupby("rolle").agg(runs=("run", "size"), ereignis=("ereignis", "sum"),
                                        negativ=("negativ", "sum")))
    aus = runs_qc[runs_qc["rolle"] != "entwicklung"]
    drucke(aus[["condition", "run", "rolle", "ereignis", "negativ"]].set_index("condition"))
    ohne = runs_qc[(runs_qc["rolle"] == "entwicklung")
                   & (runs_qc["ereignis"] + runs_qc["negativ"] == 0)]
    print(f"   Runs des Entwicklungssatzes ohne Fenster: "
          f"{[f'{c}/{r}' for c, r in zip(ohne['condition'], ohne['run'])]}")
    print(f"\n   {QC_WINDOWS_DIR}")


if __name__ == "__main__":
    main()
