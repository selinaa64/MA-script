#!/usr/bin/env python3
"""Baseline-Analyse: Netzwerkverkehr ohne gezielt ausgeloeste Sensorereignisse.

Gehoert zu Kapitel Analyse, Abschnitt "Analyse des Baseline-Verkehrs".

ZIEL
    Beschreiben, wie der Verkehr aussieht, wenn niemand etwas tut. Das ist die
    Referenz fuer drei spaetere Schritte:
      1. Ereignisanalyse   - was aendert sich gegenueber der Baseline?
      2. Merkmale          - welche Groessen trennen Ereignis von Hintergrund?
      3. IDS               - was ist "normal", welche Schwellen haben Abstand?

EINGABE (nur lesen)
    pipeline_output/prepared/run_index.csv            Gueltigkeitsfenster je Run
    pipeline_output/prepared/zigbee/B-*/run*/*.csv    aufbereitete Zigbee-Frames
    pipeline_output/prepared/eth/B-*/run*/*.csv       aufbereitete eth0-Pakete
    pipeline_output/analysis/traffic_volume.csv       nur zum Abgleich
    pipeline_output/prepared/ground_truth/*.csv       nur fuer S2 (Pruefung) und
                                                      S3 (Markierung), nie als
                                                      Kennzahl oder Merkmal
    dataset/baselines/*/run*/longpoll_events*.jsonl   nur S3: Fehlerantworten
                                                      des Clients stehen nicht
                                                      in api_events.csv

AUSGABE
    pipeline_output/analysis_new/baseline/baseline_*.csv, eine Datei je
    Schritt. Die Dateinamen stehen in SCHRITTE.

ENTSCHEIDUNGEN (27.09.2026)
    S2     Die Ereignisfreiheit ist durch die Ground Truth belegt und hier nur
           noch eine Pruefung mit Abbruch, keine Analyse. Aus 52-B-Frames wird
           keine Ereignisfreiheit mehr abgeleitet.
    S4     Aufnahmedatum und Firmware werden vorerst nicht unterschieden:
           zurueckgestellt.
    F1     Das Fensterprofil ist zurueckgestellt, bis Primaer- und
           Episodenfenster nach der Ereignisanalyse feststehen. Die frueheren
           40-s-Fenster gelten nicht mehr.
    A2/A3  Die Sichten werden nach Rolle und Dienst getrennt, nicht nach dem
           IP-Paar: DNS zum Gateway und der lokale API-Client laufen beide
           zwischen 192.168.4.25 und 192.168.4.1.
               A2 = am Netzuebergang sichtbar, einschliesslich DNS zum Gateway
               A3 = A2 + lokaler Integrationsverkehr auf 8444 mit den
                    zugehoerigen TCP-Segmenten (SYN, FIN, RST)
    Anker  Problem A verankert alle Sichten einheitlich am Zigbee-
           Ereignisframe aus zigbee_events.csv; fuer eth0 allein ist das
           Oracle-Segmentierung. reference_source in eval_events.csv gibt die
           Herkunft der Referenz an, nicht die Fensterlage. Fuer die Baseline
           folgt daraus: auch Hard Negatives werden an Frames verankert
           (Schritt KR). Problem B hat keinen gemeinsamen Anker, jede Sicht
           braucht ihren eigenen Kandidatengenerator.

REIHENFOLGE
    0   Einlesen, Eingabe pruefen, S2, Inventar, Abgleich
    1   U1      Ueberblick zuerst: Frames und Pakete einordnen, dann je Run
                zeigen, was vorliegt, wie es ueber die Zeit verlaeuft und was
                auffaellt. Alle Z- und E-Schritte bauen auf den Spalten auf,
                die U1 ergaenzt. Erst danach wird entschieden, wie die
                Sonderintervalle aussehen
    2   S3      Sonderintervalle: jede Kennzahl ab hier wird mit und ohne sie
                ausgewiesen
    3   Z2-Z4   Zigbee
    4   E2, E3  eth0, je Sicht
    5   T       Taktkatalog, fuehrt die Takte aus Z2, Z3 und E2 zusammen
    6   KR      Kandidaten je Generator, braucht das Leerlaufmuster aus E2 und T
    7   K1      Koinzidenz beider Kanaele, an Zufallszeitpunkten und an den
                Kandidaten aus KR
    8   F2      Konfigurationstest ueber die Tabellen der Schritte 1 bis 7
    --  S4, F1  zurueckgestellt, nicht in SCHRITTE

    Die Platzhalter stehen in der Datei in der Reihenfolge
    U1, S2, S3, Z2, Z3, Z4, E2, E3, T, K1, S4, F1, F2; der Hilfsschritt KR
    steht bei dem Schritt, der ihn braucht. Die frueheren Schritte V1 und V2
    (Einordnen) sind in U1 aufgegangen.

AUFBAU
    Dieses Skript enthaelt nur, was die Baseline betrifft: welche Aufnahmen
    geladen werden, ihre Konfiguration und Rolle, die Pruefung der
    Ereignisfreiheit (S2), die Quellen der Sonderintervalle (S3), den
    Vergleich der Konfigurationen (F2) und den Durchlauf. Die Schritte
    selbst, das Einordnen, die Hilfsfunktionen und alle Suchparameter stehen
    in analyse_kern.py, damit die Ereignisanalyse dieselben Funktionen
    benutzt.

STAND (01.10.2026): Alle Schritte in SCHRITTE sind umgesetzt. Z1, E1, V1
und V2 sind in U1 aufgegangen. Zurueckgestellt und weiter Platzhalter sind
S4 und F1. Ein Platzhalter loest NotImplementedError aus, und der Durchlauf
meldet ihn als "offen". Eine Uebersicht ueber Vorgehen, Probleme und Folgen
steht in docs/baseline_analyse_uebersicht.md. features/ und models/ duerfen
nach dieser Analyse angepasst werden - die Ergebnisse sind echte
Entwurfsgrundlage, keine Nachbegruendung.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import (ANALYSIS_NEW_DIR, DATASET_ROOT, PREPARED_ETH_DIR,
                           PREPARED_ZIGBEE_DIR)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyse_kern import (schreibe_bezug, setze_ausgabe, API_EVENTS_CSV, Aufnahme, ERGEBNISSE,
    KOPPLUNG_TOLERANZ_S,
    EVAL_EVENTS_CSV, EVENTS_CSV, RUN_GT_CSV, RUN_INDEX_CSV, ZIGBEE_EVENTS_CSV,
    ZIGBEE_GAPS_CSV, ZIGBEE_RUN_GT_CSV, abgleich_traffic_volume,
    drucke_sonderintervalle, e2_blockstruktur, e3_verbindungsverhalten,
    fehlerfolgen, gegenprobe, grenze_luecke, inventar, k1_kanalkopplung,
    kr_kandidatenrate, lade_kanal, lies_tabelle, schreibe_csv, t_taktkatalog,
    u1_ueberblick, utc, verbindungen_ausser_takt, z2_knoten_und_takte,
    z3_laengen, z4_zaehlerkontinuitaet)

BASELINE_ROHDATEN = DATASET_ROOT / "baselines"
LONGPOLL_DATEI = "longpoll_events_baseline.jsonl"

OUT_DIR = ANALYSIS_NEW_DIR / "baseline"
BASELINE_RUNS_CSV = OUT_DIR / "baseline_runs.csv"
KONFIGURATION_RUNS_CSV = OUT_DIR / "baseline_konfiguration_runs.csv"
BEZUG_JSON = OUT_DIR / "baseline_bezug.json"

# Alle Schritte des Kerns schreiben in dieses Verzeichnis, mit diesem Vorsatz.
setze_ausgabe(OUT_DIR, "baseline_")

# Konfiguration = Zustand von App und lokalem API-Client waehrend der Aufnahme
# (Abschnitt Messreihen). B-LONG und B-SESSION tragen den Buchstaben nicht im
# Namen, wurden aber in Konfiguration B aufgenommen. Die Zuordnung ist hier
# ausdruecklich aufgeschrieben statt aus dem Namen geraten: ein unbekannter
# Name soll als Fehler auffallen, nicht still in einer Konfiguration landen.
KONFIGURATION = {
    "B-A": "A", "B-B": "B", "B-C": "C", "B-D": "D",
    "B-LONG": "B", "B-LONG-A": "A", "B-SESSION": "B",
}

# Rolle der Aufnahme fuer die Auswertung. Die drei Gruppen duerfen nicht
# einfach zusammengeworfen werden:
#   kurz     je rund 15 min Ruhezustand, eine je Konfiguration und Wiederholung
#   lang     24 h (B) bzw. 12 h (A); nur hier sind langsame Takte sichtbar
#            (z. B. der 2-h-Statusbericht), aber sie stellen zusammen 93 %
#            aller Baseline-Frames bzw. -Pakete und wuerden gepoolte
#            Kennzahlen dominieren - deshalb erst je Run, dann ueber Runs
#   session  App wird geoeffnet und geschlossen, also kein reiner Ruhezustand
ROLLE = {
    "B-A": "kurz", "B-B": "kurz", "B-C": "kurz", "B-D": "kurz",
    "B-LONG": "lang", "B-LONG-A": "lang",
    "B-SESSION": "session",
}

# Gegenprobe der Sonderintervalle am Verkehr (S3): je Art die Reihe, an der
# das Intervall sichtbar sein sollte, und die Breite des Rands davor und
# danach, in dem dieselbe Reihe gemessen wird. Der Rand ist ein Messfenster,
# keine Grenze: er verschiebt kein Intervall.
PRUEF_REIHE = {
    "update_download":       ("eth", "tcp_443"),
    "client_fehlerschleife": ("eth", "tcp_8444"),
    "app_sitzung":           ("eth", "tcp_443"),
    "systemmeldung":         ("eth", "tcp_8444"),
    "sniffer_loss":          ("zigbee", ""),
    "cloud_neuaufbau":       ("eth", "tcp_443"),
    "verbindung_ausser_takt": ("eth", "tcp_443"),
    "verbindungsversuch":    ("eth", "tcp_443"),
}

# Konfigurationstest (F2): eine Kenngroesse gilt nur dann als trennend, wenn
# sich die Mediane beider Seiten um mindestens diesen Anteil unterscheiden.
# Ohne diese Grenze meldet der Vergleich der Wertebereiche auch Unterschiede,
# die nur aus dem Zaehlen entstehen: ein Block mehr oder weniger in einem
# 15-Minuten-Run aendert eine Rate von 89 Bloecken schon um 1,1 %.
F2_MIN_UNTERSCHIED = 0.05


def lade_baselines() -> list[Aufnahme]:
    """Alle auswertbaren Baseline-Runs aus run_index.csv laden.

    Massgeblich ist run_index.csv und nicht ein Verzeichnis-Glob: dort steht,
    welche Runs auswertbar sind und wo ihr Gueltigkeitsfenster liegt. Baseline
    ist jede Bedingung mit Praefix 'B-'; die Generalisierungsaufnahme und die
    Pilotaufnahmen koennen hier deshalb gar nicht hineingeraten.
    """
    with RUN_INDEX_CSV.open(encoding="utf-8", newline="") as fh:
        index = [r for r in csv.DictReader(fh)
                 if r["condition"].startswith("B-") and r["usable"] == "True"]

    aufnahmen = []
    for r in sorted(index, key=lambda r: (r["condition"], r["run"])):
        cond, run = r["condition"], r["run"]
        if cond not in KONFIGURATION:
            raise ValueError(f"Unbekannte Baseline-Bedingung: {cond!r} - "
                             f"KONFIGURATION und ROLLE ergaenzen.")
        aufnahmen.append(Aufnahme(
            condition=cond,
            run=run,
            konfiguration=KONFIGURATION[cond],
            rolle=ROLLE[cond],
            valid_from_ns=int(r["valid_from_ns"]),
            valid_to_ns=int(r["valid_to_ns"]),
            zigbee=lade_kanal(PREPARED_ZIGBEE_DIR / cond / run / f"{cond}_{run}_ZIGBEE.csv"),
            eth=lade_kanal(PREPARED_ETH_DIR / cond / run / f"{cond}_{run}_ETH0.csv"),
        ))
    return aufnahmen


# =============================================================================
# SCHRITT 0b: PRUEFEN, BEVOR IRGENDETWAS GERECHNET WIRD
# =============================================================================

def pruefe(aufnahmen: list[Aufnahme]) -> list[str]:
    """Annahmen, auf denen alle folgenden Schritte beruhen.

    Jede Pruefung steht fuer eine Eigenschaft, die Stufe 2 zusichert. Schlaegt
    eine fehl, ist nicht die Analyse falsch, sondern ihre Eingabe - dann wird
    abgebrochen statt mit falschen Daten weitergerechnet.
    """
    fehler = []
    for a in aufnahmen:
        for kanal, df in (("zigbee", a.zigbee), ("eth", a.eth)):
            if df.empty:
                fehler.append(f"{a.name} {kanal}: keine Pakete")
                continue
            if set(df["group"]) != {"baselines"}:
                fehler.append(f"{a.name} {kanal}: group={set(df['group'])}")
            # K1: Stufe 2 sortiert stabil nach Zeit.
            if not df["epoch_ns"].is_monotonic_increasing:
                fehler.append(f"{a.name} {kanal}: nicht zeitlich sortiert")
            # K12: alles liegt im Gueltigkeitsfenster, beidseitig geprueft.
            if df["epoch_ns"].min() < a.valid_from_ns or df["epoch_ns"].max() > a.valid_to_ns:
                fehler.append(f"{a.name} {kanal}: Pakete ausserhalb des Gueltigkeitsfensters")
    return fehler


# -----------------------------------------------------------------------------
# S2 Ereignisfreiheit (laeuft als Pruefung in main(), nicht ueber SCHRITTE)
# -----------------------------------------------------------------------------

def s2_ereignisfreiheit(aufnahmen: list[Aufnahme]) -> tuple[list[str], list[dict]]:
    """S2: pruefen, dass die Referenz in keiner Baseline eine Sensormeldung
    kennt.

    Keine Analyse. Die Ereignisfreiheit ist durch die Ground Truth belegt
    (Z4 in helper_zigbee_ground_truth.py); hier wird sie uebernommen und
    zugesichert, damit die Analyse nicht auf einer veraenderten Referenz
    weiterrechnet. Aus dem Verkehr selbst wird nichts abgeleitet.

    Geprueft wird je Aufnahme:
        zigbee_run_gt.csv   die Zigbee-Referenz liegt vor und hat etwas
                            entschluesselt. "Keine Zeile" ist nur dann ein
                            Beleg, wenn die Quelle den Run gelesen hat -
                            sonst hiesse es nur "nicht nachgesehen".
        zigbee_events.csv   keine Zeile
        api_events.csv      keine Zeile mit kind == sensor_report
        eval_events.csv     keine Zeile

    Der Long-Poll liegt nur dort vor, wo der lokale Client lief. Er ist fuer
    die Ereignisfreiheit die zweite, unabhaengige Quelle, nicht die
    Voraussetzung; welche Runs ihn haben, steht in run_gt.csv.

    System- und unbekannte Meldungen der API sind keine Sensormeldungen und
    hier kein Verstoss. Sie werden aufgelistet, weil S3 sie als
    Sonderintervalle braucht.

    Rueckgabe:
        verstoesse  wie pruefe(): leer = bestanden, sonst Abbruch
        meldungen   eine Zeile je API-Meldung ohne Sensorbezug, zeitlich
                    sortiert. Welche Aufnahmen ueberhaupt einen Long-Poll
                    haben, liefert s2_referenzlage()
    """
    baselines = {(a.condition, a.run): a for a in aufnahmen}
    verstoesse = []

    fehlend = [p for p in (ZIGBEE_RUN_GT_CSV, ZIGBEE_EVENTS_CSV, API_EVENTS_CSV,
                           EVAL_EVENTS_CSV, RUN_GT_CSV) if not p.exists()]
    if fehlend:
        return [f"S2: {p.name} fehlt" for p in fehlend], []

    def in_baseline(zeile: dict) -> bool:
        # Beide Bedingungen: die Gruppe laut Pipeline und die Aufnahmen, mit
        # denen hier tatsaechlich gerechnet wird.
        return (zeile["group"] == "baselines"
                or (zeile["condition"], zeile["run"]) in baselines)

    # 1. Die Zigbee-Referenz hat jeden Run gelesen.
    zigbee_gt = {(z["condition"], z["run"]): z for z in lies_tabelle(ZIGBEE_RUN_GT_CSV)}
    for schluessel, a in baselines.items():
        z = zigbee_gt.get(schluessel)
        if z is None or z["has_zigbee_gt"] != "True":
            verstoesse.append(f"S2 {a.name}: keine Zigbee-Referenz")
        elif int(z["n_aps_entschluesselt"]) == 0:
            verstoesse.append(f"S2 {a.name}: Zigbee-Referenz hat nichts entschluesselt")

    # 2. Keine Sensormeldung in einer der drei Tabellen.
    api = [z for z in lies_tabelle(API_EVENTS_CSV) if in_baseline(z)]
    gefunden = (
        [("zigbee_events", z) for z in lies_tabelle(ZIGBEE_EVENTS_CSV) if in_baseline(z)]
        + [("api_events", z) for z in api if z["kind"] == "sensor_report"]
        + [("eval_events", z) for z in lies_tabelle(EVAL_EVENTS_CSV) if in_baseline(z)]
    )
    for tabelle, z in gefunden:
        verstoesse.append(f"S2 {z['condition']}/{z['run']}: Sensormeldung in "
                          f"{tabelle}.csv ({z['service']})")

    # 3. Was uebrig bleibt, sind Meldungen ohne Sensorbezug.
    meldungen = []
    for z in api:
        if z["kind"] == "sensor_report":
            continue
        a = baselines.get((z["condition"], z["run"]))
        t_ns = int(z["received_epoch_ns"])
        meldungen.append({
            "condition": z["condition"],
            "run": z["run"],
            "kind": z["kind"],
            "service": z["service"],
            "received_epoch_ns": t_ns,
            "received_utc": z["received_utc"],
            "t_rel_s": round((t_ns - a.valid_from_ns) / 1e9, 3) if a else "",
            "in_valid_window": z["in_valid_window"],
        })
    meldungen.sort(key=lambda m: (m["condition"], m["run"], m["received_epoch_ns"]))
    return verstoesse, meldungen


def s2_referenzlage(aufnahmen: list[Aufnahme]) -> dict[str, str]:
    """Je Aufnahme: auf welche Quellen stuetzt sich die Ereignisfreiheit?

    'zigbee' heisst, nur die entschluesselte Funkreferenz liegt vor;
    'zigbee+api' heisst, zusaetzlich hat der Long-Poll den Run mitgeschrieben.
    Nur in diesen Runs kann es ueberhaupt System- oder unbekannte Meldungen
    geben: in den anderen fehlt nicht die Meldung, sondern die Quelle.
    """
    longpoll = {(z["condition"], z["run"]): z["has_longpoll_gt"] == "True"
                for z in lies_tabelle(RUN_GT_CSV)}
    return {a.name: "zigbee+api" if longpoll.get((a.condition, a.run)) else "zigbee"
            for a in aufnahmen}


# -----------------------------------------------------------------------------
# Schritt 2: S3 Sonderintervalle
# -----------------------------------------------------------------------------

def s3_sonderintervalle(aufnahmen: list[Aufnahme]) -> list[dict]:
    """S3: Zeitbereiche markieren, die kein gewoehnlicher Ruhezustand sind.

    Markieren, nicht loeschen: die Pakete bleiben in den Daten.

    Arten mit einer Referenz ausserhalb des Verkehrs:

        sniffer_loss           Counter-Luecke eines Sensorknotens
                               (zigbee_counter_gaps.csv), eingegrenzt wie in
                               grenze_luecke beschrieben
        systemmeldung          jede API-Meldung ohne Sensorbezug, als
                               Zeitpunkt (api_events.csv)
        update_download        erste bis letzte SoftwareUpdate-Meldung eines
                               Runs (api_events.csv). Der Beginn wird auf das
                               erste Paket der Verbindung vorgezogen, die im
                               Intervall die meisten Bytes traegt: der
                               Download laeuft schon, bevor die Zentrale ihn
                               meldet
        app_sitzung            app_open bis app_close (events.csv)
        client_fehlerschleife  erste bis letzte Fehlerantwort einer
                               zusammenhaengenden Folge im Long-Poll-Mitschnitt
                               unter dataset/. Laeuft der Mitschnitt ueber die
                               Aufnahme hinaus, endet das Intervall am Ende des
                               Gueltigkeitsfensters

    Gegenprobe am Verkehr: je Intervall wird die zugehoerige Reihe
    (PRUEF_REIHE) viermal gemessen - im Intervall, in PRUEF_RAND_NS davor,
    in PRUEF_RAND_NS danach und im Rest der Aufnahme ausserhalb aller
    Sonderintervalle. Liegt der Wert davor oder danach deutlich ueber dem
    Rest, ist die Grenze aus der Referenz zu eng. Das wird ausgewiesen und
    nicht korrigiert: ob und wie ein Intervall erweitert wird, ist eine
    Entscheidung, keine Messung.

    Arten ohne Referenz, nur am Verkehr erkannt (verbindungen_ausser_takt):

        cloud_neuaufbau        Vorgang, in dem eine Verbindung auf tcp_443
                               abgebaut und eine neue aufgebaut wird
        verbindung_ausser_takt Auf- oder Abbau einer Verbindung auf tcp_443
                               ausserhalb des 300-s-Takts, ohne das jeweils
                               andere
        verbindungsversuch     Verbindungsaufbau ohne Antwort der Gegenstelle

    Fuer diese drei Arten gibt es keine unabhaengige Bestaetigung. Sie sind
    in Konfiguration A und C die einzige Moeglichkeit, solche Vorgaenge zu
    finden, weil dort kein Long-Poll mitlaeuft.

    Kein Sonderintervall sind periodische Frames (z. B. 52 B alle 2 h) und
    schnelle Pollfolgen: sie gehoeren zum Ruhezustand und zu Z2, Z3 und KR.

    Das Ergebnis wird zusaetzlich an Aufnahme.sonderintervalle gehaengt.

    Ausgabe je Intervall: condition, run, art, von_ns, bis_ns, t_rel_von_s,
    t_rel_bis_s, dauer_s, quelle, hinweis, pruef_reihe, einheit, rate_innen,
    rate_davor, rate_danach, rate_rest.
    Abnehmer: Negativklasse, alle Schritte ab Z2.

    Die Uebernahme in die Pipeline (Sperre oder Sampling-Regel) ist ein
    eigener Schritt in prepare/. Dieses Skript schreibt nur nach analysis_new/.

    SONDERINTERVALLE GELTEN FUER BEIDE KANAELE (Entscheidung 01.10.2026).
    Jedes Intervall nimmt im Umfang ohne_sonderintervalle den Verkehr beider
    Kanaele heraus, auch wenn es der Sache nach nur einen betrifft: eine
    Luecke des Funk-Sniffers blendet auch eth0 aus, ein Verbindungsversuch
    auf tcp_443 auch den Funkverkehr. Das ist bewusst so gelassen:
        - Es gibt nur einen Umfang und eine Bezugsdauer je Aufnahme; Zahlen
          beider Kanaele bleiben nebeneinander vergleichbar, und die
          Kanalkopplung (K1) braucht ohnehin denselben Zeitraum fuer beide.
        - Die Wirkung ist klein: markiert ist unter 1 % der Baseline-Zeit.
    Sichtbar wird es bei Zaehlungen seltener Vorgaenge. Beispiel: In B-B
    run01 faellt eine der drei Takt-Verbindungen auf tcp_443 in das 11-s-
    Intervall der Zigbee-Luecke; E3 zaehlt dort im Umfang
    ohne_sonderintervalle zwei statt drei Verbindungsaufbauten (8,2 statt
    12,1 je Stunde). Der Umfang alles ist davon nicht betroffen.

    ABWEICHUNG VON DER PIPELINE (Entscheidung 01.10.2026). Bei sniffer_loss
    grenzt die Analyse die Luecke auf die Stelle ein, an der der Frame fehlt
    (grenze_luecke). prepare/build_busy_intervals.py sperrt dagegen
    weiterhin die ganze Spanne zwischen den beiden gesicherten Frames plus
    Rand; in B-B run01 sind das 689 s von 894 s. Die Pipeline wird vorerst
    nicht angepasst:
        - Die Abweichung geht in die sichere Richtung. Die Pipeline sperrt
          mehr, als die Analyse markiert; kein Negativfenster kann in einen
          Bereich fallen, den die Analyse als Sonderintervall fuehrt.
        - Der Gewinn waere klein gegenueber der freien Baseline-Zeit, und
          eine Aenderung an Schritt 3d zieht Helper, Test und Neulauf nach
          sich.
        - In den Ereignisruns der Konfigurationen A und C gibt es keine
          zweite Quelle, die sagt, ob in einer Luecke eine Meldung verloren
          ging. Dort ist die weite Sperre begruendet.
    Die Uebernahme lohnt sich erst, wenn beim Fensterbau die IDLE-Fenster
    einer Konfiguration knapp werden. In der Thesis ist die Abweichung zu
    nennen.
    """
    for a in aufnahmen:
        if "sender_rolle" not in a.zigbee or "dienst" not in a.eth:
            raise ValueError(f"{a.name}: S3 braucht die Spalten aus U1")
        a.sonderintervalle = []
    baselines = {(a.condition, a.run): a for a in aufnahmen}
    ausserhalb = []          # Intervalle der Referenz, die ganz ausserhalb liegen

    def merke(a: Aufnahme, art: str, von_ns: int, bis_ns: int, quelle: str,
              hinweis: str) -> None:
        if bis_ns < a.valid_from_ns or von_ns > a.valid_to_ns:
            ausserhalb.append(f"{a.name} {art}: {hinweis}")
            return
        beschnitten = von_ns < a.valid_from_ns or bis_ns > a.valid_to_ns
        a.sonderintervalle.append({
            "art": art,
            "von_ns": max(von_ns, a.valid_from_ns),
            "bis_ns": min(bis_ns, a.valid_to_ns),
            "quelle": quelle,
            "hinweis": hinweis + ("; auf das Gueltigkeitsfenster beschnitten"
                                  if beschnitten else ""),
        })

    # --- sniffer_loss ---
    for z in lies_tabelle(ZIGBEE_GAPS_CSV):
        if a := baselines.get((z["condition"], z["run"])):
            for von_ns, bis_ns, wie in grenze_luecke(a, z):
                merke(a, "sniffer_loss", von_ns, bis_ns, ZIGBEE_GAPS_CSV.name,
                      f"{z['device_role']}: {z['n_fehlend']} Frame fehlt, Counter "
                      f"{z['counter_vorher']} -> {z['counter_nachher']}; {wie}")

    # --- systemmeldung und update_download ---
    update: dict[tuple, list[int]] = {}
    for z in lies_tabelle(API_EVENTS_CSV):
        schluessel = (z["condition"], z["run"])
        if schluessel not in baselines or z["kind"] == "sensor_report":
            continue
        t_ns = int(z["received_epoch_ns"])
        merke(baselines[schluessel], "systemmeldung", t_ns, t_ns, API_EVENTS_CSV.name,
              f"{z['kind']}, Dienst {z['service']}")
        if z["service"] == "SoftwareUpdate":
            update.setdefault(schluessel, []).append(t_ns)
    for schluessel, zeiten in update.items():
        a, von_ns, bis_ns = baselines[schluessel], min(zeiten), max(zeiten)
        hinweis = f"{len(zeiten)} SoftwareUpdate-Meldungen"
        e = a.eth[a.eth["dienst"] == "tcp_443"]
        innen = e[(e["epoch_ns"] >= von_ns) & (e["epoch_ns"] <= bis_ns)]
        if len(innen):
            gegen = innen.groupby("gegenstelle")["frame_len"].sum().idxmax()
            verbindungen = set(innen.loc[innen["gegenstelle"] == gegen, "tcp_stream"])
            erstes_ns = int(e.loc[e["tcp_stream"].isin(verbindungen), "epoch_ns"].min())
            if erstes_ns < von_ns:
                hinweis += (f"; Beginn {(von_ns - erstes_ns) / 1e9:.1f} s vor der ersten "
                            f"Meldung, am ersten Paket der Verbindung mit den meisten Bytes")
                von_ns = erstes_ns
        merke(a, "update_download", von_ns, bis_ns, API_EVENTS_CSV.name, hinweis)

    # --- app_sitzung ---
    marker: dict[tuple, list[tuple[int, str]]] = {}
    for z in lies_tabelle(EVENTS_CSV):
        schluessel = (z["condition"], z["run"])
        if schluessel in baselines and z["action"] in ("app_open", "app_close"):
            marker.setdefault(schluessel, []).append((int(z["epoch_ns"]), z["action"]))
    for schluessel, liste in marker.items():
        a, offen = baselines[schluessel], None
        for t_ns, aktion in sorted(liste):
            if aktion == "app_open" and offen is None:
                offen = t_ns
            elif aktion == "app_close" and offen is not None:
                merke(a, "app_sitzung", offen, t_ns, EVENTS_CSV.name,
                      "Kontextmarker app_open bis app_close")
                offen = None
            else:
                raise ValueError(f"{a.name}: Kontextmarker {aktion} ohne Gegenstueck")
        if offen is not None:
            raise ValueError(f"{a.name}: app_open ohne app_close")

    # --- client_fehlerschleife ---
    for a in aufnahmen:
        datei = BASELINE_ROHDATEN / a.condition / a.run / LONGPOLL_DATEI
        if not datei.exists():
            continue                      # Konfiguration ohne lokalen Client
        for folge in fehlerfolgen(datei):
            im_fenster = sum(a.valid_from_ns <= t <= a.valid_to_ns for t in folge["zeiten"])
            merke(a, "client_fehlerschleife", folge["zeiten"][0], folge["zeiten"][-1],
                  f"dataset/.../{LONGPOLL_DATEI}",
                  f"{len(folge['zeiten'])} Fehlerantworten in Folge, davon "
                  f"{im_fenster} im Gueltigkeitsfenster; Fehlercode {folge['codes']}")

    # --- cloud_neuaufbau, verbindung_ausser_takt, verbindungsversuch ---
    for a in aufnahmen:
        for art, von_ns, bis_ns, hinweis in verbindungen_ausser_takt(a):
            merke(a, art, von_ns, bis_ns, "Verkehr auf tcp_443", hinweis)

    # --- Tabelle mit Gegenprobe ---
    zeilen = []
    for a in aufnahmen:
        a.sonderintervalle.sort(key=lambda i: (i["von_ns"], i["bis_ns"], i["art"]))
        for i in a.sonderintervalle:
            kanal, dienst = PRUEF_REIHE[i["art"]]
            probe = gegenprobe(a, kanal, dienst, i["von_ns"], i["bis_ns"])
            i.update(probe)
            zeilen.append({
                "condition": a.condition, "run": a.run, "art": i["art"],
                "von_ns": i["von_ns"], "bis_ns": i["bis_ns"],
                "t_rel_von_s": round((i["von_ns"] - a.valid_from_ns) / 1e9, 3),
                "t_rel_bis_s": round((i["bis_ns"] - a.valid_from_ns) / 1e9, 3),
                "dauer_s": round((i["bis_ns"] - i["von_ns"]) / 1e9, 3),
                "utc_von": utc(i["von_ns"]),
                "quelle": i["quelle"], "hinweis": i["hinweis"], **probe,
            })

    drucke_sonderintervalle(aufnahmen, zeilen, ausserhalb)
    return zeilen


# -----------------------------------------------------------------------------
# Zurueckgestellt - nicht in SCHRITTE
# -----------------------------------------------------------------------------

def s4_zeitliche_stabilitaet(aufnahmen: list[Aufnahme]) -> list[dict]:
    """S4: August gegen September. Zurueckgestellt (27.09.2026): Aufnahmedatum
    und Firmware werden vorerst nicht unterschieden."""
    raise NotImplementedError


def f1_fensterprofil(aufnahmen: list[Aufnahme]) -> list[dict]:
    """F1: Merkmalsverteilung je Fenster als Referenz fuer Ereignisse und IDS.
    Zurueckgestellt (27.09.2026), bis Primaer- und Episodenfenster nach der
    Ereignisanalyse feststehen. Verankerung dann wie bei KR an Frames."""
    raise NotImplementedError


# -----------------------------------------------------------------------------
# F2 Konfigurationstest
# -----------------------------------------------------------------------------

def f2_konfigurationstest(aufnahmen: list[Aufnahme]) -> list[dict]:
    """F2: welche Groessen verraten die Konfiguration statt des Ereignisses?

    Ein Merkmal, das im Ruhezustand schon zwischen den Konfigurationen
    unterscheidet, traegt diese Unterscheidung in jedes Modell, das ueber
    mehrere Konfigurationen lernt. F2 sagt je Kenngroesse, ob das der Fall
    ist. Gerechnet wird nichts Neues: F2 nimmt Kenngroessen je Run aus den
    Ergebnissen dieses Laufs (ERGEBNISSE: U1, Z2, Z4, E2, E3, KR, K1) und
    stellt sie nach Konfiguration nebeneinander. Wo es beide Umfaenge gibt,
    gilt ohne_sonderintervalle.

    Die Konfigurationen unterscheiden sich in zwei Dingen:
        App-Achse      App verbunden: nein in A und B, ja in C und D
        Client-Achse   lokaler API-Client: nein in A und C, ja in B und D

    Verglichen werden nur die kurzen Runs (A 2, B 4, C 1, D 2): gleiche
    Dauer, gleiche Nacht, kein gezielter Eingriff. B-SESSION und die beiden
    Langzeitaufnahmen stehen daneben, zaehlen aber nicht mit.

    Je Kenngroesse und Achse:
        unterschied_<achse> Unterschied der Mediane beider Seiten, bezogen
                            auf den groesseren
        trennt_<achse>      True, wenn sich die Wertebereiche der beiden
                            Seiten nicht ueberlappen UND der Unterschied
                            mindestens F2_MIN_UNTERSCHIED betraegt. Die
                            Wertebereiche sind die vorsichtigste Aussage, die
                            neun Runs erlauben: sie setzen keine Verteilung
                            voraus. Die Mindestgroesse verhindert, dass eine
                            praktisch konstante Groesse als trennend gilt
        abstand_<achse>     Abstand der Mediane beider Seiten, geteilt durch
                            die groesste Spanne innerhalb einer Konfiguration
                            (nur Konfigurationen mit mindestens zwei Runs).
                            Ueber 1 heisst: die Seiten liegen weiter
                            auseinander, als Runs derselben Konfiguration
                            streuen. Leer, wenn die Spanne null ist

    Zu pruefen: unter A2 sollte keine Kenngroesse auf der Client-Achse
    trennen, weil der lokale Client dort nicht sichtbar ist (B wie A, D wie
    C); der Funkverkehr sollte auf keiner Achse trennen. Fuer A3 gibt es nur
    B und D, also nur die App-Achse.

    Die Aussage ist beschreibend: je Konfiguration liegen ein bis vier kurze
    Aufnahmen vor, C hat nur eine. Eine Trennung mit so wenigen Runs kann
    Zufall sein; keine Trennung heisst nicht, dass es keinen Unterschied gibt.
    Der Vergleich auf Fensterebene folgt mit F1.

    Geschrieben werden zwei Dateien: die Kenngroessen je Run
    (KONFIGURATION_RUNS_CSV) und der Vergleich (Rueckgabe).
    Abnehmer: Merkmalsauswahl, Thesis (Leckage der Aufnahmebedingung).
    """
    noetig = ["zigbee_inventar", "eth_inventar", "Z2", "Z4 wiederholungen", "E2", "E3",
              "KR", "K1"]
    fehlend = [k for k in noetig if not ERGEBNISSE.get(k)]
    if fehlend:
        raise ValueError(f"F2 braucht die Ergebnisse dieses Laufs von: {', '.join(fehlend)}")
    tab = {k: pd.DataFrame(ERGEBNISSE[k]) for k in noetig}
    for k, df in tab.items():
        if "umfang" in df:
            tab[k] = df[df["umfang"] == "ohne_sonderintervalle"]
    zi, ei, z2, z4, e2, e3, kr, k1 = (tab[k] for k in noetig)
    e2 = e2[(e2["einheit"] == "block") & ((e2["klassenart"] == "robust")
                                         | ~e2["dienst"].str.startswith("tcp_"))]

    def zahl(reihe: pd.Series, wie: str = "sum") -> float:
        werte = pd.to_numeric(reihe, errors="coerce").dropna()
        if werte.empty:
            return float("nan")
        return float(werte.sum() if wie == "sum" else werte.max() if wie == "max"
                     else werte.iloc[0])

    # (Sicht, Kenngroesse, Einheit, Quelle, Funktion je Run)
    def knoten(spalte: str, rolle: str):
        return lambda r: zahl(r["Z2"].loc[r["Z2"]["sender_rolle"] == rolle, spalte], "erst")

    def verbindung(dienst: str, spalte: str):
        return lambda r: zahl(r["E3"].loc[r["E3"]["dienst"] == dienst, spalte], "erst")

    def block(dienst: str, klasse: str):
        return lambda r: zahl(r["E2"].loc[(r["E2"]["dienst"] == dienst)
                                          & (r["E2"]["klasse"] == klasse), "rate_pro_h"])

    def kandidat(generator: str):
        return lambda r: zahl(r["KR"].loc[r["KR"]["generator"] == generator,
                                          "kandidaten_pro_h"], "erst")

    def zufall(folge: str, toleranz: float):
        return lambda r: zahl(r["K1"].loc[(r["K1"]["folge"] == folge)
                                          & (r["K1"]["anker"] == "zufall")
                                          & (r["K1"]["toleranz_s"] == toleranz), "rate"], "erst")

    def anteil_vom(r) -> float:
        x = r["ei"][r["ei"]["dienst"] == "tcp_443"]
        return float(x.loc[x["richtung"] == "vom_controller", "bytes"].sum() / x["bytes"].sum()) \
            if x["bytes"].sum() else float("nan")

    groessen = [
        ("A1", "frames je h", "1/h", "U1", lambda r: zahl(r["zi"]["rate_pro_h"])),
        ("A1", "anteil ack", "Anteil", "U1",
         lambda r: zahl(r["zi"].loc[r["zi"]["sender_rolle"] == "ack", "anteil"])),
        ("A1", "anteil data_request", "Anteil", "U1",
         lambda r: zahl(r["zi"].loc[r["zi"]["rahmenart"] == "data_request", "anteil"])),
        ("A1", "poll-takt bewegung", "s", "Z2", knoten("takt_s", "bewegung")),
        ("A1", "poll-takt kontakt", "s", "Z2", knoten("takt_s", "kontakt")),
        ("A1", "pollfolgen bewegung je h", "1/h", "Z2", knoten("folgen_pro_h", "bewegung")),
        ("A1", "pollfolgen kontakt je h", "1/h", "Z2", knoten("folgen_pro_h", "kontakt")),
        ("A1", "mac-wiederholungen je h", "1/h", "Z4",
         lambda r: zahl(r["Z4"].loc[r["Z4"]["art"] == "mac_wiederholung", "rate_pro_h"])),
        ("A1", "kandidaten je h", "1/h", "KR", kandidat("zigbee_laenge")),

        ("A2", "bytes je h", "B/h", "U1",
         lambda r: zahl(r["ei"].loc[r["ei"]["sicht_a2"], "bytes_pro_h"])),
        ("A2", "pakete je h", "1/h", "U1",
         lambda r: zahl(r["ei"].loc[r["ei"]["sicht_a2"], "pakete_pro_h"])),
        ("A2", "443 anteil bytes vom controller", "Anteil", "U1", anteil_vom),
        ("A2", "443 gegenstellen", "Anzahl", "U1",
         lambda r: zahl(r["ei"].loc[r["ei"]["dienst"] == "tcp_443", "gegenstellen_dienst"],
                        "max")),
        ("A2", "dns pakete je h", "1/h", "U1",
         lambda r: zahl(r["ei"].loc[r["ei"]["dienst"] == "dns_53", "pakete_pro_h"])),
        ("A2", "443 aufbau je h", "1/h", "E3", verbindung("tcp_443", "aufbau_pro_h")),
        ("A2", "443 durchgehende verbindungen", "Anzahl", "E3",
         verbindung("tcp_443", "durchgehend")),
        ("A2", "443 tls-datenrecords je h", "1/h", "E3",
         verbindung("tcp_443", "tls_application_data_pro_h")),
        ("A2", "443 tcp-wiederholungen je h", "1/h", "E3",
         verbindung("tcp_443", "tcp_wiederholungen_pro_h")),
        ("A2", "443 lebenszeichen 35|31 je h", "1/h", "E2", block("tcp_443", "35|31")),
        ("A2", "443 leere bestaetigungen je h", "1/h", "E2", block("tcp_443", "leer 2|66|66")),
        ("A2", "443 block 31|31 je h", "1/h", "E2", block("tcp_443", "31|31")),
        ("A2", "kandidaten je h", "1/h", "KR", kandidat("cloud_block")),
        ("A2", "zufallsfolge in toleranz, jeder block", "Anteil", "K1",
         zufall("a2_jeder", KOPPLUNG_TOLERANZ_S)),
        ("A2", "zufallsfolge in toleranz, kandidat", "Anteil", "K1",
         zufall("a2_kandidat", KOPPLUNG_TOLERANZ_S)),

        ("A3", "bytes je h", "B/h", "U1",
         lambda r: zahl(r["ei"].loc[r["ei"]["sicht_a3"], "bytes_pro_h"])),
        ("A3", "8444 aufbau je h", "1/h", "E3", verbindung("tcp_8444", "aufbau_pro_h")),
        ("A3", "8444 dauer verbindung", "s", "E3", verbindung("tcp_8444", "dauer_median_s")),
        ("A3", "8444 rst je h", "1/h", "E3", verbindung("tcp_8444", "rst_gegenstelle_pro_h")),
        ("A3", "8444 rst je verbindung", "Anzahl", "E3",
         verbindung("tcp_8444", "rst_je_verbindung_median")),
        ("A3", "8444 tls-datenrecords je h", "1/h", "E3",
         verbindung("tcp_8444", "tls_application_data_pro_h")),
        ("A3", "kandidaten je h", "1/h", "KR", kandidat("lp_zyklus")),
        ("A3", "zufallsfolge in toleranz, jeder block", "Anteil", "K1",
         zufall("a3_jeder", KOPPLUNG_TOLERANZ_S)),
    ]

    # --- Kenngroessen je Run ---
    je_run = []
    for a in aufnahmen:
        r = {name: df[(df["condition"] == a.condition) & (df["run"] == a.run)]
             for name, df in (("zi", zi), ("ei", ei), ("Z2", z2), ("Z4", z4), ("E2", e2),
                              ("E3", e3), ("KR", kr), ("K1", k1))}
        hat_client = bool((r["ei"]["dienst"] == "tcp_8444").any())
        for sicht, name, einheit, quelle, funktion in groessen:
            if sicht == "A3" and not hat_client:
                continue                         # die Sicht gibt es hier nicht
            wert = funktion(r)
            je_run.append({
                "condition": a.condition, "run": a.run, "konfiguration": a.konfiguration,
                "rolle": a.rolle, "sicht": sicht, "kenngroesse": name, "einheit": einheit,
                "quelle": quelle, "wert": "" if np.isnan(wert) else round(wert, 4),
            })
    schreibe_csv(KONFIGURATION_RUNS_CSV, je_run)

    # --- Vergleich ---
    runs = pd.DataFrame(je_run)
    runs["wert"] = pd.to_numeric(runs["wert"], errors="coerce")
    achsen = {"app": ({"A", "B"}, {"C", "D"}), "client": ({"A", "C"}, {"B", "D"})}
    zeilen = []
    for (sicht, name), g in runs.groupby(["sicht", "kenngroesse"], sort=False):
        kurz = g[g["rolle"] == "kurz"].dropna(subset=["wert"])
        zeile = {"sicht": sicht, "kenngroesse": name, "einheit": g["einheit"].iloc[0],
                 "quelle": g["quelle"].iloc[0]}
        for konf in "ABCD":
            w = kurz.loc[kurz["konfiguration"] == konf, "wert"]
            zeile |= {f"{konf}_n": len(w),
                      f"{konf}_median": round(float(w.median()), 4) if len(w) else "",
                      f"{konf}_min": round(float(w.min()), 4) if len(w) else "",
                      f"{konf}_max": round(float(w.max()), 4) if len(w) else ""}
        session = g.loc[g["rolle"] == "session", "wert"].dropna()
        zeile["session_median"] = round(float(session.median()), 4) if len(session) else ""
        for a in aufnahmen:
            if a.rolle == "lang":
                w = g.loc[(g["condition"] == a.condition) & (g["run"] == a.run), "wert"]
                zeile[f"lang_{a.konfiguration}"] = (round(float(w.iloc[0]), 4)
                                                    if len(w) and not np.isnan(w.iloc[0])
                                                    else "")
        spannen = [w.max() - w.min() for _, w in kurz.groupby("konfiguration")["wert"]
                   if len(w) >= 2]
        spanne = max(spannen) if spannen else float("nan")
        for achse, (links, rechts) in achsen.items():
            x = kurz.loc[kurz["konfiguration"].isin(links), "wert"]
            y = kurz.loc[kurz["konfiguration"].isin(rechts), "wert"]
            if len(x) and len(y):
                groesser = max(abs(x.median()), abs(y.median()))
                unterschied = abs(x.median() - y.median()) / groesser if groesser else 0.0
                zeile[f"unterschied_{achse}"] = round(float(unterschied), 4)
                zeile[f"trennt_{achse}"] = bool((x.max() < y.min() or y.max() < x.min())
                                                and unterschied >= F2_MIN_UNTERSCHIED)
                zeile[f"abstand_{achse}"] = (round(float(abs(x.median() - y.median()) / spanne), 2)
                                             if spanne and spanne > 0 else "")
            else:
                zeile[f"unterschied_{achse}"] = ""
                zeile[f"trennt_{achse}"] = ""
                zeile[f"abstand_{achse}"] = ""
        zeilen.append(zeile)

    drucke_konfiguration(zeilen)
    return zeilen


def drucke_konfiguration(zeilen: list[dict]) -> None:
    def drucke(t: pd.DataFrame) -> None:
        print(t.to_string(float_format=lambda x: f"{x:.3g}", na_rep="-")
              .replace("\n", "\n   ").join(["   ", ""]))

    k = pd.DataFrame(zeilen)
    print("\n   F2  Konfigurationstest (kurze Runs; Umfang ohne_sonderintervalle, wo es ihn "
          "gibt)")
    print(f"   Median je Konfiguration; trennt = Wertebereiche ueberlappen nicht und "
          f"Unterschied der Mediane mindestens {F2_MIN_UNTERSCHIED:.0%};")
    print("   Unt. = Unterschied der Mediane, Abst. = Median-Abstand / groesste Spanne in "
          "einer Konfiguration")
    print("   App-Achse: A, B gegen C, D.  Client-Achse: A, C gegen B, D.")
    for sicht, g in k.groupby("sicht", sort=False):
        t = g.set_index("kenngroesse")[
            ["A_median", "B_median", "C_median", "D_median", "session_median"]
            + [c for c in g.columns if c.startswith("lang_")]
            + ["trennt_app", "unterschied_app", "abstand_app",
               "trennt_client", "unterschied_client", "abstand_client"]].copy()
        t.columns = [c.replace("_median", "").replace("trennt_", "trennt ")
                     .replace("abstand_", "Abst. ").replace("unterschied_", "Unt. ")
                     for c in t.columns]
        zahlen = [c for c in t.columns if not c.startswith("trennt")]
        t[zahlen] = t[zahlen].apply(pd.to_numeric, errors="coerce")
        t = t.replace({True: "ja", False: "nein", "": "-"})
        print(f"\n   Sicht {sicht}")
        drucke(t)
        for achse in ("app", "client"):
            ja = g[g[f"trennt_{achse}"] == True]["kenngroesse"].tolist()   # noqa: E712
            moeglich = int((g[f"trennt_{achse}"] != "").sum())
            if moeglich:
                print(f"   {achse}-Achse: {len(ja)} von {moeglich} trennen"
                      + (": " + ", ".join(ja) if ja else ""))
    print(f"\n   {KONFIGURATION_RUNS_CSV}")


# =============================================================================
# DURCHLAUF
# =============================================================================

# Ausfuehrungsreihenfolge: (Kuerzel, Schritt, Ausgabedatei oder None).
# Begruendung der Reihenfolge im Kopf der Datei.
SCHRITTE = [
    ("U1", u1_ueberblick,               None),   # schreibt seine Dateien selbst
    ("S3", s3_sonderintervalle,         "baseline_sonderintervalle.csv"),
    ("Z2", z2_knoten_und_takte,         "baseline_zigbee_knoten.csv"),
    ("Z3", z3_laengen,                  "baseline_zigbee_laengen.csv"),
    ("Z4", z4_zaehlerkontinuitaet,      "baseline_zigbee_zaehler.csv"),
    ("E2", e2_blockstruktur,            "baseline_eth_blockklassen.csv"),
    ("E3", e3_verbindungsverhalten,     "baseline_eth_verbindungen.csv"),
    ("T",  t_taktkatalog,               "baseline_takte.csv"),
    ("KR", kr_kandidatenrate,           "baseline_kandidaten.csv"),
    ("K1", k1_kanalkopplung,            "baseline_koinzidenz.csv"),
    ("F2", f2_konfigurationstest,       "baseline_konfiguration.csv"),
]


def main() -> None:
    aufnahmen = lade_baselines()

    fehler = pruefe(aufnahmen)
    verstoesse, meldungen = s2_ereignisfreiheit(aufnahmen)
    fehler += verstoesse
    if fehler:
        print("ABBRUCH, Eingabe verletzt Annahmen:")
        for f in fehler:
            print(f"   {f}")
        sys.exit(1)
    gesamt_laenge = (sum(a.dauer_s for a in aufnahmen))/3600
    print(f"\n   {len(aufnahmen)} Baseline-Aufnahmen, insgesamt {gesamt_laenge:.1f} h")
    zeilen = inventar(aufnahmen)
    print(f"{len(aufnahmen)} Baseline-Aufnahmen eingelesen\n")
    print(f"   {'Aufnahme':<20}{'Konf.':<7}{'Rolle':<9}{'Dauer s':>10}"
          f"{'Zigbee':>9}{'eth0':>9}{'ZB/s':>8}{'eth/s':>8}")
    for z in zeilen:
        print(f"   {z['condition'] + '/' + z['run']:<20}{z['konfiguration']:<7}"
              f"{z['rolle']:<9}{z['dauer_s']:>10.1f}{z['zigbee_frames']:>9}"
              f"{z['eth_pakete']:>9}{z['zigbee_rate_per_s']:>8.3f}"
              f"{z['eth_rate_per_s']:>8.3f}")

    abweichungen = abgleich_traffic_volume(aufnahmen)
    print("\n   Abgleich mit traffic_volume.csv: "
          + ("identisch" if not abweichungen else f"{len(abweichungen)} Abweichungen"))
    for a in abweichungen:
        print(f"      {a}")

    schreibe_csv(BASELINE_RUNS_CSV, zeilen)
    print(f"\n{BASELINE_RUNS_CSV}")

    referenz = s2_referenzlage(aufnahmen)
    mit_api = [n for n, r in referenz.items() if r == "zigbee+api"]
    print(f"\nS2 Ereignisfreiheit: bestanden, keine Sensormeldung in "
          f"{len(aufnahmen)} Baselines")
    print(f"   Zigbee-Referenz in {len(referenz)} von {len(aufnahmen)} Aufnahmen, "
          f"zusaetzlich Long-Poll in {len(mit_api)}")
    print(f"   ohne Long-Poll: "
          f"{', '.join(n for n in referenz if n not in mit_api)}")
    print(f"   Meldungen ohne Sensorbezug (nur aus dem Long-Poll): {len(meldungen)}")
    for m in meldungen:
        print(f"      {m['condition'] + '/' + m['run']:<18}{m['received_utc']:<32}"
              f"{m['t_rel_s']:>11.3f} s  {m['kind']:<16}{m['service']}")

    print("\nAnalyseschritte in Ausfuehrungsreihenfolge:")
    for kuerzel, schritt, datei in SCHRITTE:
        try:
            ergebnis = schritt(aufnahmen)
        except NotImplementedError:
            print(f"   {kuerzel:<4}{schritt.__name__:<30}offen")
            continue
        ERGEBNISSE[kuerzel] = ergebnis
        if datei and ergebnis:
            schreibe_csv(OUT_DIR / datei, ergebnis)
            print(f"   {kuerzel:<4}{schritt.__name__:<30}{OUT_DIR / datei}")
        else:
            print(f"   {kuerzel:<4}{schritt.__name__:<30}fertig")

    # Was E2 und KR an den Baselines gelernt haben, wird eingefroren: die
    # Ereignisanalyse wendet es an und lernt es nicht neu.
    schreibe_bezug(BEZUG_JSON, aufnahmen)
    print(f"\nBezug fuer die Ereignisanalyse: {BEZUG_JSON}")


if __name__ == "__main__":
    main()
