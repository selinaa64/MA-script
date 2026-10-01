#!/usr/bin/env python3
"""Ereignisanalyse: Netzwerkverkehr rund um gezielt ausgeloeste Sensorereignisse.

Gehoert zu Kapitel Analyse, Abschnitt "Analyse des Ereignisverkehrs". Phase 2
im Arbeitsplan docs/feature_sets_event_classifier_ids_aktualisiert_v3.md.

ZIEL
    Beschreiben, was sich gegenueber der Baseline aendert, wenn ein Sensor
    etwas meldet - getrennt nach Meldungsart, Konfiguration und Sicht. Das
    Ergebnis ist Entwurfsgrundlage fuer Fenster (D1, D2), Negativklasse (D4)
    und Merkmalsliste (D9); es legt sie nicht selbst fest.

EINGABE (nur lesen)
    pipeline_output/prepared/run_index.csv            Gueltigkeitsfenster je Run
    pipeline_output/prepared/zigbee/E-*/run*/*.csv    aufbereitete Zigbee-Frames
    pipeline_output/prepared/eth/E-*/run*/*.csv       aufbereitete eth0-Pakete
    pipeline_output/prepared/ground_truth/*.csv       Referenz, siehe unten
    dataset/events/*/run*/longpoll*.jsonl             nur S: Fehlerantworten
    pipeline_output/analysis_new/baseline/baseline_bezug.json
                                                      der eingefrorene Bezug

AUSGABE
    pipeline_output/analysis_new/events/, Dateivorsatz events_ (die Dateien
    des Ueberblicks U1 tragen keinen Vorsatz). Getrennt von der Baseline; aus
    deren Verzeichnis wird nur baseline_bezug.json gelesen, bewusst und mit
    Pruefung der Suchparameter.

DATENSATZ
    Nur der Entwicklungssatz. E-W-B-GEN ist Holdout und wird genau einmal am
    Ende ausgewertet; E-COMBI ist Stresstest. Beide werden hier nicht
    geladen, und eine unbekannte Bedingung bricht den Lauf ab.

ENTSCHEIDUNGEN (02.10.2026)
    Anker      Der Zigbee-Ereignisframe aus zigbee_events.csv ist der
               einheitliche Anker fuer Zigbee, eth0 und Fusion (Problem A,
               Oracle-Segmentierung). Fehlt er, gibt es keinen Anker: kein
               Rueckfall auf die API-Zeit. Die API-Zeit ist zweite Referenz
               fuer Pruefung und Latenz, nie Anker.
    Kontext    Ausgewertet wird ein Bereich um den Anker (KONTEXT_VOR_NS,
               KONTEXT_NACH_NS). Das ist NICHT die Fensterlaenge der Merkmale
               (D1 bleibt offen), sondern der Ausschnitt, in dem
               Primaersignatur, Pollnachlauf, induzierte Erschuetterung,
               Rueckstellung und weitere Folgeaktivitaet getrennt untersucht
               werden.
    Nachbarn   In 64 % der Kontexte liegt ein weiteres Ereignis. Es wird
               unterschieden: abhaengige Folgen desselben Vorgangs
               (induzierte Erschuetterung, Rueckstellung) und konkurrierende
               Ereignisse eines anderen Vorgangs. Die Primaersignatur (P)
               endet am naechsten Ereignis gleich welcher Art; die Episode
               (N) behaelt die abhaengigen Folgen und endet erst am naechsten
               konkurrierenden Ereignis.
    Referenz   Die Ground Truth liefert nur Analysemetadaten: Anker, Klasse,
               Rolle (onset, restore), Herkunft (gelabelt, induziert),
               Zuordnung zu Trial und Episode, Pruefvermerke. Jede
               Verkehrskennzahl (Signatur, Pollzahl, Bytes, Blockklasse,
               TLS-Laenge ...) wird aus den Paketdaten gemessen. Kein Feld der
               Referenz ist spaeter Merkmal.
    Bezug      Blockpause, Vertreter der robusten Blockklassen, Bezugsliste
               des wiederkehrenden Hintergrunds und Leerlaufzyklus des
               Long-Polls werden an der Baseline gelernt und hier nur
               angewendet (analyse_kern.BEZUG). Ein Block, der zu keinem
               Vertreter passt, heisst 'neu ...'; der Bezug wird durch
               Ereignisverkehr nie erweitert.
    Stoerung   Als Sonderintervall gilt nur, was unabhaengig vom Ereignis
               stoert: Verlust des Sniffers, Systemmeldung, Fehlerschleife
               des Clients. Am Verkehr erkannte Vorgaenge (Neuaufbau einer
               Cloud-Verbindung, Verbindung ausserhalb des Takts,
               Verbindungsversuch) sind hier BEOBACHTUNGEN: sie koennten die
               Reaktion auf das Ereignis sein und werden deshalb markiert,
               nicht ausgeschlossen.
    Unsicher   Ein Anker mit zeit_unsicher (vor ihm fehlt ein Frame des
               Geraets) ist als Zeitpunkt nicht belastbar; in einem Fall
               liegt er 2,38 s nach der API-Zeit. Er wird aus zeitkritischen
               Auswertungen (Latenz, Cross-Layer, Abstaende zum Anker)
               ausgeschlossen bzw. getrennt berichtet. Lokale Eigenschaften
               des beobachteten Frames bleiben beschreibend erhalten.
    Zeitbezug  Der Versatz zwischen Zigbee-Anker und eth0-Folgeverkehr wird
               mit Vorzeichen gemessen (F). Daraus ist die Toleranz
               festgelegt (D6): +-0,5 s, symmetrisch um den Anker
               (KOPPLUNG_TOLERANZ_S im Kern, dort begruendet). Baseline-K1
               und Ereignisanalyse benutzen dieselbe Definition.

REIHENFOLGE
    0   Einlesen, Eingabe pruefen, Bezug laden
    1   U1   Ueberblick aus dem Kern; ergaenzt die Spalten, die alles Weitere
             braucht
    2   S    Stoerintervalle und Beobachtungen
    3   A    Ankertabelle mit Pruefvermerken und Nachbarn (braucht S, um
             Anker in einer Stoerung zu kennzeichnen)
    4   Z2-Z4, E2, E3, KR   aus dem Kern, mit eingefrorenem Bezug
    5   P    Primaersignatur am Anker
    6   N    Episode: Pollnachlauf, induzierte Erschuetterung, Rueckstellung
    7   F    Folgeverkehr auf eth0 mit signiertem Versatz
    8   V    Vergleich mit der Baseline

STAND (02.10.2026): alle Schritte laufen. Die Toleranz fuer die Kopplung
der Kanaele ist festgelegt (D6, +-0,5 s); V rechnet zusaetzlich die
uebrigen Toleranzen aus KOPPLUNG_TOLERANZEN_S, damit die Empfindlichkeit
sichtbar bleibt.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import (DATASET_ROOT, OUTPUT_ROOT, PREPARED_ETH_DIR,
                           PREPARED_ZIGBEE_DIR)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyse_kern import (
    API_EVENTS_CSV, ERGEBNISSE, EVAL_EVENTS_CSV, KANDIDAT_LAENGEN_B,
    KOPPLUNG_TOLERANZEN_S, POLL_SCHNELL_ANTEIL,
    RUN_INDEX_CSV,
    ZIGBEE_EVENTS_CSV,
    ZIGBEE_GAPS_CSV, Aufnahme, drucke_sonderintervalle, e2_blockstruktur,
    e3_verbindungsverhalten, fehlerfolgen, gegenprobe, grenze_luecke, inventar,
    kr_kandidatenrate, lade_bezug, lade_kanal, lies_tabelle, schreibe_csv,
    setze_ausgabe, u1_ueberblick, utc, verbindungen_ausser_takt, vereinige,
    z2_knoten_und_takte, z3_laengen, z4_zaehlerkontinuitaet)

EREIGNIS_ROHDATEN = DATASET_ROOT / "events"

OUT_DIR = OUTPUT_ROOT / "analysis_new" / "events"
EREIGNIS_RUNS_CSV = OUT_DIR / "events_runs.csv"
BEOBACHTUNGEN_CSV = OUT_DIR / "events_beobachtungen.csv"
BEZUG_JSON = OUTPUT_ROOT / "analysis_new" / "baseline" / "baseline_bezug.json"

# Alle Schritte des Kerns schreiben in dieses Verzeichnis, mit diesem Vorsatz.
setze_ausgabe(OUT_DIR, "events_")

# Der Entwicklungssatz, ausdruecklich aufgezaehlt. Meldungsart und
# Konfiguration stehen im Namen: E-<Art>-<Konfiguration> mit W = Fenster,
# M = Bewegung, S = Erschuetterung.
ENTWICKLUNGSSATZ = {f"E-{art}-{konf}" for art in "WMS" for konf in "ABCD"}
# Nicht Teil dieser Analyse. Stehen sie trotzdem in der Liste der geladenen
# Aufnahmen, ist das ein Fehler und kein Fall zum Ueberspringen.
AUSGESCHLOSSEN = {
    "E-W-B-GEN": "Holdout, wird genau einmal am Ende ausgewertet",
    "E-COMBI": "Stresstest fuer Ueberlagerungen, nicht fuer die Merkmalsfindung",
}

# Analysebereich um den Anker. Nicht die Fensterlaenge der Merkmale (D1).
# Davor 10 s: genug, um den Zustand vor dem Ereignis zu sehen (ein Poll-Takt
# des Bewegungsmelders sind 15 s, des Kontaktknotens 7,5 s). Danach 40 s: die
# Rueckstellung einer Erschuetterung kommt nach bis zu rund 33,5 s.
KONTEXT_VOR_NS = 10 * 10**9
KONTEXT_NACH_NS = 40 * 10**9

# So weit darf der Zigbee-Frame hoechstens von der Zeit der Referenzmeldung
# entfernt sein, um ihr zugeordnet zu werden. Gemessen liegt die groesste
# Abweichung bei 2,38 s (ein Anker mit zeit_unsicher); der kleinste Abstand
# zweier gleichartiger Meldungen in einem Run ist deutlich groesser.
ANKER_TOLERANZ_NS = 10 * 10**9

# Gegenprobe der Stoerintervalle am Verkehr: die Reihe, an der das Intervall
# sichtbar sein sollte (wie PRUEF_REIHE in der Baseline-Analyse).
PRUEF_REIHE = {
    "sniffer_loss":          ("zigbee", ""),
    "systemmeldung":         ("eth", "tcp_8444"),
    "client_fehlerschleife": ("eth", "tcp_8444"),
}

# Signaturen der Baseline (Z3), fuer den Vergleich in P. Neben dem Bezug der
# einzige Lesezugriff von P auf das Verzeichnis der Baseline.
BASELINE_AUSTAUSCH_CSV = BEZUG_JSON.parent / "baseline_zigbee_austausch.csv"
# Schnelle Pollfolgen der Baseline (Z2), fuer den Vergleich in N.
BASELINE_POLLFOLGEN_CSV = BEZUG_JSON.parent / "baseline_zigbee_pollfolgen.csv"
# Kandidaten und Bloecke der Baseline (KR, E2), fuer den Vergleich in V.
BASELINE_KANDIDATEN_CSV = BEZUG_JSON.parent / "baseline_kandidaten.csv"
BASELINE_KANDIDATEN_ZEITPUNKTE_CSV = BEZUG_JSON.parent / "baseline_kandidaten_zeitpunkte.csv"
BASELINE_BLOECKE_CSV = BEZUG_JSON.parent / "baseline_eth_bloecke.csv"

# Die Bestaetigung (ACK) eines Frames traegt keine Adresse; sie wird ueber die
# MAC-Sequenznummer und die Zeit zugeordnet. Gemessen an allen 12 854 Frames
# des Entwicklungssatzes, die eine Bestaetigung anfordern: Median 0,543 ms,
# 99,9 % unter 8,4 ms, groesster Wert 21,3 ms. Die Frist liegt deutlich
# darueber und weit unter dem Abstand zum naechsten Frame mit derselben Nummer.
ACK_FRIST_NS = 100 * 10**6

# Folgeverkehr (F): so weit um den Anker wird der naechste Kandidat auf eth0
# gesucht. Bewusst weit und in beide Richtungen, weil der Versatz erst
# gemessen wird: gemessen liegt er zwischen -0,43 und +1,11 s (Long-Poll).
# Die Grenze liegt darueber und unter dem kleinsten Abstand zweier
# konkurrierender Ereignisse (rund 6 s zwischen Oeffnen und Schliessen).
F_SUCHE_NS = 5 * 10**9

# Die Sichten auf eth0 und ihr Kandidatengenerator aus KR.
F_SICHTEN = {"a3": ("lp_zyklus", "tcp_8444"), "a2": ("cloud_block", "tcp_443")}

# Am Verkehr erkannte Vorgaenge je Aufnahme (Schritt S) und die Ankertabelle
# je Aufnahme (Schritt A). Die Schritte P, N und F lesen beides.
BEOBACHTUNGEN: dict[str, list[dict]] = {}
ANKER: dict[str, pd.DataFrame] = {}


# =============================================================================
# SCHRITT 0: EINLESEN UND PRUEFEN
# =============================================================================

def lade_ereignisse() -> list[Aufnahme]:
    """Alle auswertbaren Ereignisaufnahmen des Entwicklungssatzes laden.

    Massgeblich ist run_index.csv. Jede Bedingung mit Praefix 'E-' muss
    entweder zum Entwicklungssatz gehoeren oder ausdruecklich ausgeschlossen
    sein; alles andere bricht ab, damit eine neue Aufnahme nicht still in der
    Analyse landet oder still fehlt.
    """
    index = [r for r in lies_tabelle(RUN_INDEX_CSV)
             if r["condition"].startswith("E-") and r["usable"] == "True"]
    unbekannt = sorted({r["condition"] for r in index}
                       - ENTWICKLUNGSSATZ - set(AUSGESCHLOSSEN))
    if unbekannt:
        raise ValueError(f"Unbekannte Ereignisbedingung: {unbekannt} - ENTWICKLUNGSSATZ "
                         f"oder AUSGESCHLOSSEN ergaenzen.")
    aufnahmen = []
    for r in sorted(index, key=lambda r: (r["condition"], r["run"])):
        cond, run = r["condition"], r["run"]
        if cond in AUSGESCHLOSSEN:
            continue
        aufnahmen.append(Aufnahme(
            condition=cond, run=run,
            konfiguration=cond.split("-")[-1],
            rolle="ereignis",
            valid_from_ns=int(r["valid_from_ns"]),
            valid_to_ns=int(r["valid_to_ns"]),
            zigbee=lade_kanal(PREPARED_ZIGBEE_DIR / cond / run / f"{cond}_{run}_ZIGBEE.csv"),
            eth=lade_kanal(PREPARED_ETH_DIR / cond / run / f"{cond}_{run}_ETH0.csv"),
        ))
    return aufnahmen


def pruefe(aufnahmen: list[Aufnahme]) -> list[str]:
    """Annahmen, auf denen alle folgenden Schritte beruhen. Wie in der
    Baseline-Analyse, dazu die Pruefung des Datensatzes: keine ausgeschlossene
    Aufnahme darf geladen sein."""
    fehler = []
    for a in aufnahmen:
        if a.condition in AUSGESCHLOSSEN:
            fehler.append(f"{a.name}: {AUSGESCHLOSSEN[a.condition]} - darf nicht geladen sein")
        if a.condition not in ENTWICKLUNGSSATZ:
            fehler.append(f"{a.name}: gehoert nicht zum Entwicklungssatz")
        for kanal, df in (("zigbee", a.zigbee), ("eth", a.eth)):
            if df.empty:
                fehler.append(f"{a.name} {kanal}: keine Pakete")
                continue
            if set(df["group"]) != {"events"}:
                fehler.append(f"{a.name} {kanal}: group={set(df['group'])}")
            if not df["epoch_ns"].is_monotonic_increasing:
                fehler.append(f"{a.name} {kanal}: nicht zeitlich sortiert")
            if df["epoch_ns"].min() < a.valid_from_ns or df["epoch_ns"].max() > a.valid_to_ns:
                fehler.append(f"{a.name} {kanal}: Pakete ausserhalb des Gueltigkeitsfensters")
    return fehler


# =============================================================================
# SCHRITT S: STOERINTERVALLE UND BEOBACHTUNGEN
# =============================================================================

def s_stoerintervalle(aufnahmen: list[Aufnahme]) -> list[dict]:
    """S: was stoert die Aufnahme unabhaengig vom Ereignis, und was faellt am
    Verkehr auf?

    STOERINTERVALLE haben eine Quelle ausserhalb des Ereignisses. Nur sie
    werden an Aufnahme.sonderintervalle gehaengt und damit im Umfang
    ohne_sonderintervalle der Kernschritte herausgenommen:

        sniffer_loss           Counter-Luecke eines Sensorknotens
                               (zigbee_counter_gaps.csv), eingegrenzt wie in
                               der Baseline (grenze_luecke im Kern)
        systemmeldung          API-Meldung ohne Sensorbezug, als Zeitpunkt
        client_fehlerschleife  Folge von Fehlerantworten im Long-Poll-
                               Mitschnitt unter dataset/events/

    Die Sensormeldungen selbst sind keine Stoerung, sondern der Gegenstand.

    BEOBACHTUNGEN werden am Verkehr erkannt (verbindungen_ausser_takt im
    Kern): cloud_neuaufbau, verbindung_ausser_takt, verbindungsversuch. In
    der Baseline sind das Sonderintervalle. Hier nicht: eine Verbindung
    ausserhalb des Takts kurz nach einem Ereignis kann genau die Reaktion
    sein, die gesucht wird. Sie werden mit ihrem Abstand zum naechsten Anker
    aufgelistet (BEOBACHTUNGEN_CSV, geschrieben von Schritt A, der die Anker
    kennt) und erst nach Pruefung als Stoerung oder als Ereignisfolge
    eingeordnet.

    Nebenwirkung: verbindungen_ausser_takt bestimmt die Verbindungen des
    300-s-Takts je Aufnahme; E2 braucht sie.

    Ausgabe je Stoerintervall wie in der Baseline, mit Gegenprobe am Verkehr.
    Abnehmer: A (Kennzeichnung der Anker), alle Schritte mit zwei Umfaengen.
    """
    for a in aufnahmen:
        if "sender_rolle" not in a.zigbee or "dienst" not in a.eth:
            raise ValueError(f"{a.name}: S braucht die Spalten aus U1")
        a.sonderintervalle = []
    geladen = {(a.condition, a.run): a for a in aufnahmen}
    ausserhalb = []

    def merke(a: Aufnahme, art: str, von_ns: int, bis_ns: int, quelle: str,
              hinweis: str) -> None:
        if bis_ns < a.valid_from_ns or von_ns > a.valid_to_ns:
            ausserhalb.append(f"{a.name} {art}: {hinweis}")
            return
        a.sonderintervalle.append({
            "art": art, "von_ns": max(von_ns, a.valid_from_ns),
            "bis_ns": min(bis_ns, a.valid_to_ns), "quelle": quelle, "hinweis": hinweis})

    for z in lies_tabelle(ZIGBEE_GAPS_CSV):
        if a := geladen.get((z["condition"], z["run"])):
            for von_ns, bis_ns, wie in grenze_luecke(a, z):
                merke(a, "sniffer_loss", von_ns, bis_ns, ZIGBEE_GAPS_CSV.name,
                      f"{z['device_role']}: {z['n_fehlend']} Frame fehlt, Counter "
                      f"{z['counter_vorher']} -> {z['counter_nachher']}; {wie}")

    for z in lies_tabelle(API_EVENTS_CSV):
        a = geladen.get((z["condition"], z["run"]))
        if a is not None and z["kind"] != "sensor_report":
            t_ns = int(z["received_epoch_ns"])
            merke(a, "systemmeldung", t_ns, t_ns, API_EVENTS_CSV.name,
                  f"{z['kind']}, Dienst {z['service']}")

    for a in aufnahmen:
        # Der Mitschnitt heisst je nach Aufnahmeskript verschieden.
        for datei in sorted((EREIGNIS_ROHDATEN / a.condition / a.run).glob("longpoll*.jsonl")):
            for folge in fehlerfolgen(datei):
                merke(a, "client_fehlerschleife", folge["zeiten"][0], folge["zeiten"][-1],
                      f"dataset/.../{datei.name}",
                      f"{len(folge['zeiten'])} Fehlerantworten in Folge; "
                      f"Fehlercode {folge['codes']}")

        BEOBACHTUNGEN[a.name] = [
            {"art": art, "von_ns": von_ns, "bis_ns": bis_ns, "hinweis": hinweis}
            for art, von_ns, bis_ns, hinweis in verbindungen_ausser_takt(a)]

    zeilen = []
    for a in aufnahmen:
        a.sonderintervalle.sort(key=lambda i: (i["von_ns"], i["bis_ns"], i["art"]))
        for i in a.sonderintervalle:
            probe = gegenprobe(a, *PRUEF_REIHE[i["art"]], i["von_ns"], i["bis_ns"])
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
    n = sum(len(b) for b in BEOBACHTUNGEN.values())
    arten = pd.Series([b["art"] for bs in BEOBACHTUNGEN.values() for b in bs]).value_counts()
    print(f"\n   Beobachtungen am Verkehr (nicht ausgeschlossen): {n}  {arten.to_dict()}")
    return zeilen


# =============================================================================
# SCHRITT A: ANKERTABELLE
# =============================================================================

def ereignisart(klasse: str, rolle: str) -> str:
    """Primaerereignis oder abhaengige Folge?

        primaer           vom Versuch gewollt: Fenster auf, Fenster zu,
                          Bewegung, Beginn einer eigenstaendigen Erschuetterung
        folge_induziert   Erschuetterung, die die Fensterbewegung ausloest
        folge_restore     Rueckstellung einer Erschuetterung, gleich welcher
    """
    if rolle == "restore":
        return "folge_restore"
    if klasse.startswith("shock_from_"):
        return "folge_induziert"
    return "primaer"


def a_ankertabelle(aufnahmen: list[Aufnahme]) -> list[dict]:
    """A: eine Zeile je Referenzmeldung mit ihrem Zigbee-Anker, Pruefvermerken
    und Nachbarn.

    ZUORDNUNG. eval_events.csv traegt in den Runs mit lokalem Client die
    Zustellzeit der API, nicht den Funkframe. Der Anker wird deshalb aus
    zigbee_events.csv zugeordnet: gleicher Run, gleicher Dienst, gleicher
    Zustand, zeitlich naechster noch nicht vergebener Frame, hoechstens
    ANKER_TOLERANZ_NS entfernt. Die Meldungen eines Runs werden in zeitlicher
    Reihenfolge abgearbeitet.

    anchor_status:
        ok             Anker vorhanden
        zeit_unsicher  Anker vorhanden, aber vor ihm fehlt ein Frame des
                       Geraets: der Zeitpunkt ist nicht belastbar
        kein_zigbee    kein Frame gefunden. Die Zeile bleibt in der Tabelle,
                       hat aber keinen Anker. Es gibt keinen Rueckfall auf
                       die API-Zeit

    VORGANG. Jede Meldung gehoert zu einem Primaerereignis (primaer_event_id):
    das Primaerereignis zu sich selbst, die Rueckstellung zum Beginn ihrer
    Episode, die induzierte Erschuetterung zur vorausgehenden Fensterbewegung
    (auf bei shock_from_open, zu bei shock_from_close).

    NACHBARN im Kontext [-KONTEXT_VOR_NS, +KONTEXT_NACH_NS] um den Anker:
        n_abhaengig          andere Meldungen desselben Vorgangs
        n_konkurrierend      Meldungen anderer Vorgaenge
        p_bis_s              Ende des Bereichs fuer die Primaersignatur: das
                             naechste Ereignis gleich welcher Art, hoechstens
                             das Kontextende
        episode_bis_s        Ende des Bereichs fuer die Episode: das naechste
                             konkurrierende Ereignis, hoechstens das
                             Kontextende. Abhaengige Folgen liegen darin
        p_bis_ns,            dieselben Grenzen ungerundet in ns; mit ihnen
        episode_bis_ns       schneiden P und N
        voriges_ereignis_s,  Abstand zum Ereignis davor (negativ), gleich
        voriger_konkurrent_s welcher Art bzw. konkurrierend
        folgen               die abhaengigen Folgen im Kontext, mit Abstand
    Als Zeitpunkt eines Nachbarn ohne Zigbee-Anker dient seine API-Zeit. Das
    ist keine Verankerung: es geht nur darum, dass sein Verkehr im Kontext
    liegt und nicht dem Ankerereignis zugeschrieben wird.

    WEITERE VERMERKE:
        kontext_im_fenster   der ganze Kontext liegt im Gueltigkeitsfenster,
                             also in beiden Kanaelen
        im_stoerintervall    der Anker liegt in einem Stoerintervall (S)
        stoerung_im_kontext  Arten der Stoerintervalle, die den Kontext
                             beruehren
        beobachtung_im_kontext  ebenso fuer die Beobachtungen am Verkehr
        api_minus_zigbee_s   Zustellzeit der API minus Anker, nur wo es eine
                             API-Zeit gibt. Zweite Referenz, kein Anker

    Alle Spalten dieser Tabelle sind Analysemetadaten aus der Referenz. Keine
    ist ein Merkmal, und keine Verkehrskennzahl wird aus ihr gerechnet.

    Die Tabelle bleibt je Aufnahme in ANKER stehen. Zusaetzlich schreibt der
    Schritt BEOBACHTUNGEN_CSV: jede Beobachtung aus S mit ihrem Abstand zum
    naechsten Anker.
    Abnehmer: P, N, F, V.
    """
    geladen = {(a.condition, a.run): a for a in aufnahmen}
    ev = pd.DataFrame(lies_tabelle(EVAL_EVENTS_CSV))
    zb = pd.DataFrame(lies_tabelle(ZIGBEE_EVENTS_CSV))
    ev["event_epoch_ns"] = ev["event_epoch_ns"].astype("int64")
    zb["frame_epoch_ns"] = zb["frame_epoch_ns"].astype("int64")

    zeilen = []
    for (cond, run), a in geladen.items():
        e = ev[(ev["condition"] == cond) & (ev["run"] == run)].sort_values("event_epoch_ns")
        z = zb[(zb["condition"] == cond) & (zb["run"] == run)]
        vergeben: set = set()
        run_zeilen = []
        for m in e.itertuples(index=False):
            kandidaten = z[(z["service"] == m.service) & (z["state_value"] == m.state)
                           & ~z.index.isin(vergeben)]
            abstand = (kandidaten["frame_epoch_ns"] - m.event_epoch_ns).abs()
            nah = abstand[abstand <= ANKER_TOLERANZ_NS]
            zeile = {
                "condition": cond, "run": run, "konfiguration": a.konfiguration,
                "event_id": m.event_id, "episode_id": m.episode_id,
                "event_class": m.event_class, "event_role": m.event_role,
                "ereignisart": ereignisart(m.event_class, m.event_role),
                "origin": m.origin, "label_trial": m.label_trial,
                "service": m.service, "state": m.state,
                "reference_source": m.reference_source,
                "anker_kandidaten": len(nah),
            }
            api_ns = m.event_epoch_ns if m.reference_source == "api" else None
            if len(nah):
                f = z.loc[nah.idxmin()]
                vergeben.add(nah.idxmin())
                anker_ns = int(f["frame_epoch_ns"])
                zeile |= {
                    "anchor_status": "zeit_unsicher" if f["zeit_unsicher"] == "True" else "ok",
                    "anker_ns": anker_ns, "anker_utc": utc(anker_ns),
                    "t_rel_s": round((anker_ns - a.valid_from_ns) / 1e9, 3),
                    "frame_number": f["frame_number"], "device_role": f["device_role"],
                }
            else:
                zeile |= {"anchor_status": "kein_zigbee", "anker_ns": "", "anker_utc": "",
                          "t_rel_s": "", "frame_number": "", "device_role": ""}
                anker_ns = None
            zeile["api_ns"] = "" if api_ns is None else int(api_ns)
            zeile["api_minus_zigbee_s"] = (round((api_ns - anker_ns) / 1e9, 4)
                                           if api_ns is not None and anker_ns is not None else "")
            # Zeitpunkt nur fuer die Nachbarschaft, siehe Docstring
            zeile["_t"] = anker_ns if anker_ns is not None else int(m.event_epoch_ns)
            zeile["_ev_t"] = int(m.event_epoch_ns)
            run_zeilen.append(zeile)

        # --- Vorgang: zu welchem Primaerereignis gehoert die Meldung? ---
        nach_id = {r["event_id"]: r for r in run_zeilen}
        beginn_der_episode = {r["episode_id"]: r for r in run_zeilen
                              if r["event_role"] != "restore"}
        for r in run_zeilen:
            wurzel = r
            if r["ereignisart"] == "folge_restore" and r["episode_id"] in beginn_der_episode:
                wurzel = beginn_der_episode[r["episode_id"]]
            if wurzel["ereignisart"] == "folge_induziert":
                gesucht = ("window_open" if wurzel["event_class"] == "shock_from_open"
                           else "window_close")
                davor = [x for x in run_zeilen
                         if x["event_class"] == gesucht and x["_ev_t"] <= wurzel["_ev_t"]]
                wurzel = max(davor, key=lambda x: x["_ev_t"]) if davor else None
            r["primaer_event_id"] = wurzel["event_id"] if wurzel is not None else ""
        del nach_id

        # --- Nachbarn, Bereiche, Vermerke ---
        stoerungen = [(i["von_ns"], i["bis_ns"], i["art"]) for i in a.sonderintervalle]
        beobachtungen = [(b["von_ns"], b["bis_ns"], b["art"]) for b in BEOBACHTUNGEN.get(a.name, [])]
        for r in run_zeilen:
            leer = dict.fromkeys(
                ["kontext_im_fenster", "n_abhaengig", "n_konkurrierend", "p_bis_s",
                 "episode_bis_s", "p_bis_ns", "episode_bis_ns", "voriges_ereignis_s", "voriger_konkurrent_s", "folgen",
                 "im_stoerintervall", "stoerung_im_kontext", "beobachtung_im_kontext"], "")
            if r["anker_ns"] == "":
                r |= leer
                continue
            t0 = r["anker_ns"]
            von, bis = t0 - KONTEXT_VOR_NS, t0 + KONTEXT_NACH_NS
            andere = [x for x in run_zeilen if x is not r and von < x["_t"] < bis]
            eigene = [x for x in andere if x["primaer_event_id"] == r["primaer_event_id"]
                      and r["primaer_event_id"] != ""]
            fremde = [x for x in andere if x not in eigene]
            danach = sorted(x["_t"] - t0 for x in andere if x["_t"] > t0)
            fremd_danach = sorted(x["_t"] - t0 for x in fremde if x["_t"] > t0)
            davor = sorted(x["_t"] - t0 for x in andere if x["_t"] <= t0)
            fremd_davor = sorted(x["_t"] - t0 for x in fremde if x["_t"] <= t0)
            r |= {
                "kontext_im_fenster": bool(von >= a.valid_from_ns and bis <= a.valid_to_ns),
                "n_abhaengig": len(eigene), "n_konkurrierend": len(fremde),
                "p_bis_s": round(min(danach[0] if danach else KONTEXT_NACH_NS,
                                     KONTEXT_NACH_NS) / 1e9, 3),
                "episode_bis_s": round(min(fremd_danach[0] if fremd_danach else KONTEXT_NACH_NS,
                                           KONTEXT_NACH_NS) / 1e9, 3),
                "p_bis_ns": int(min(danach[0] if danach else KONTEXT_NACH_NS,
                                    KONTEXT_NACH_NS)),
                "episode_bis_ns": int(min(fremd_danach[0] if fremd_danach else KONTEXT_NACH_NS,
                                          KONTEXT_NACH_NS)),
                "voriges_ereignis_s": round(davor[-1] / 1e9, 3) if davor else "",
                "voriger_konkurrent_s": round(fremd_davor[-1] / 1e9, 3) if fremd_davor else "",
                "folgen": "; ".join(
                    f"{x['event_class']}:{x['event_role']}@{(x['_t'] - t0) / 1e9:+.2f}"
                    for x in sorted(eigene, key=lambda x: x["_t"]) if x["_t"] > t0),
                "im_stoerintervall": any(v <= t0 <= b for v, b, _ in stoerungen),
                "stoerung_im_kontext": "|".join(sorted({art for v, b, art in stoerungen
                                                        if v <= bis and b >= von})),
                "beobachtung_im_kontext": "|".join(sorted({art for v, b, art in beobachtungen
                                                           if v <= bis and b >= von})),
            }
        for r in run_zeilen:
            del r["_t"], r["_ev_t"]
        ANKER[a.name] = pd.DataFrame(run_zeilen)
        zeilen += run_zeilen

    # --- Beobachtungen mit ihrem Abstand zum naechsten Anker ---
    beob_zeilen = []
    for a in aufnahmen:
        anker = ANKER[a.name]
        anker = anker[anker["anker_ns"] != ""]
        zeiten = anker["anker_ns"].to_numpy(dtype="int64")
        for b in BEOBACHTUNGEN.get(a.name, []):
            zeile = {
                "condition": a.condition, "run": a.run, "konfiguration": a.konfiguration,
                "art": b["art"], "von_ns": b["von_ns"], "bis_ns": b["bis_ns"],
                "t_rel_von_s": round((b["von_ns"] - a.valid_from_ns) / 1e9, 3),
                "dauer_s": round((b["bis_ns"] - b["von_ns"]) / 1e9, 3),
                "hinweis": b["hinweis"],
            }
            if len(zeiten):
                i = int(np.abs(zeiten - b["von_ns"]).argmin())
                n = anker.iloc[i]
                zeile |= {"naechster_anker_s": round((b["von_ns"] - int(zeiten[i])) / 1e9, 3),
                          "naechster_anker_klasse": n["event_class"],
                          "naechster_anker_rolle": n["event_role"],
                          "naechster_anker_status": n["anchor_status"]}
            else:
                zeile |= dict.fromkeys(["naechster_anker_s", "naechster_anker_klasse",
                                        "naechster_anker_rolle", "naechster_anker_status"], "")
            beob_zeilen.append(zeile)
    if beob_zeilen:
        schreibe_csv(BEOBACHTUNGEN_CSV, beob_zeilen)

    drucke_anker(zeilen, beob_zeilen)
    return zeilen


def drucke_anker(zeilen: list[dict], beob_zeilen: list[dict]) -> None:
    def drucke(t: pd.DataFrame | pd.Series) -> None:
        print(t.to_string(na_rep="-").replace("\n", "\n   ").join(["   ", ""]))

    k = pd.DataFrame(zeilen)
    mit = k[k["anker_ns"] != ""]
    print("\n   A  Ankertabelle")
    print(f"   {len(k)} Referenzmeldungen in {k.groupby(['condition', 'run']).ngroups} Runs; "
          f"Status: {k['anchor_status'].value_counts().to_dict()}")
    print("\n   Meldungen je Ereignisart, Klasse und Konfiguration (alle Status)")
    drucke(pd.crosstab([k["ereignisart"], k["event_class"], k["event_role"]],
                       k["konfiguration"], margins=True, margins_name="gesamt"))

    nicht_ok = k[k["anchor_status"] != "ok"]
    print(f"\n   Nicht ok: {len(nicht_ok)}")
    drucke(nicht_ok[["condition", "run", "event_class", "event_role", "origin", "label_trial",
                     "anchor_status", "api_minus_zigbee_s"]].set_index(["condition", "run"]))

    ok = k[k["anchor_status"] == "ok"]
    latenz = pd.to_numeric(ok["api_minus_zigbee_s"], errors="coerce").dropna()
    print(f"\n   API minus Zigbee, nur Status ok (n = {len(latenz)}): Median "
          f"{latenz.median():.4f} s, Mittel {latenz.mean():.4f} s, "
          f"5 %/95 % {latenz.quantile(0.05):.3f}/{latenz.quantile(0.95):.3f} s, "
          f"Spanne {latenz.min():.3f} bis {latenz.max():.3f} s")

    print(f"\n   Nachbarn im Kontext -{KONTEXT_VOR_NS // 10**9} s bis "
          f"+{KONTEXT_NACH_NS // 10**9} s ({len(mit)} Anker)")
    zahl = mit[["n_abhaengig", "n_konkurrierend"]].astype(int)
    print(f"      ohne anderes Ereignis:            {int((zahl.sum(axis=1) == 0).sum())}")
    print(f"      nur abhaengige Folgen:            "
          f"{int(((zahl['n_abhaengig'] > 0) & (zahl['n_konkurrierend'] == 0)).sum())}")
    print(f"      mit konkurrierendem Ereignis:     {int((zahl['n_konkurrierend'] > 0).sum())}")
    print(f"      Kontext nicht ganz im Fenster:    "
          f"{int((mit['kontext_im_fenster'] == False).sum())}")      # noqa: E712
    print(f"      Anker in einem Stoerintervall:    "
          f"{int((mit['im_stoerintervall'] == True).sum())}")        # noqa: E712
    print(f"      Stoerung im Kontext:              {int((mit['stoerung_im_kontext'] != '').sum())}")
    print(f"      Beobachtung im Kontext:           "
          f"{int((mit['beobachtung_im_kontext'] != '').sum())}")

    primaer = mit[mit["ereignisart"] == "primaer"]
    print("\n   Primaerereignisse: Ende des Bereichs fuer P (naechstes Ereignis) und fuer "
          "die Episode (naechster Konkurrent), Median und kleinster Wert in s")
    drucke(primaer.assign(p=primaer["p_bis_s"].astype(float),
                          ep=primaer["episode_bis_s"].astype(float))
           .groupby("event_class").agg(n=("p", "size"), p_median=("p", "median"),
                                       p_min=("p", "min"), episode_median=("ep", "median"),
                                       episode_min=("ep", "min")))

    if beob_zeilen:
        b = pd.DataFrame(beob_zeilen)
        b["abstand"] = pd.to_numeric(b["naechster_anker_s"], errors="coerce")
        nah = b[(b["abstand"] > -KONTEXT_VOR_NS / 1e9) & (b["abstand"] < KONTEXT_NACH_NS / 1e9)]
        print(f"\n   Beobachtungen am Verkehr: {len(b)}, davon {len(nah)} im Kontext eines "
              f"Ankers. Je Art und Konfiguration:")
        drucke(pd.crosstab(b["art"], b["konfiguration"], margins=True, margins_name="gesamt"))
        print(f"   {BEOBACHTUNGEN_CSV}")


# =============================================================================
# ANKERBEZOGENE SCHRITTE - Platzhalter, werden gemeinsam gefuellt
# =============================================================================
# Gemeinsame Regeln:
#   - Verankert wird am Zigbee-Ereignisframe (ANKER). Zeilen ohne Anker
#     kommen in keiner Kennzahl vor und werden gezaehlt.
#   - Erst je Ereignis rechnen, dann je Run, dann je Klasse und
#     Konfiguration zusammenfassen. A, C und D haben je Klasse zwei Runs.
#   - Anker mit zeit_unsicher: aus allem, was vom Zeitpunkt abhaengt,
#     ausgeschlossen bzw. getrennt berichtet; lokale Eigenschaften des Frames
#     bleiben beschreibend erhalten.
#   - Jede Kennzahl stammt aus dem Verkehr. Die Referenz liefert nur, wo und
#     in welcher Gruppe gemessen wird.
#   - Fenster und Monat sind gekoppelt (Fensterereignisse in A und C aus dem
#     September, in B und D aus dem August): ein Unterschied zwischen den
#     Konfigurationen ist dort nie rein konfigurationsbedingt.

def baseline_signaturen() -> dict[tuple[str, str], tuple[int, int]]:
    """Signaturen der Baseline je Knoten: (Knoten, Signatur) -> (Anzahl ueber
    alle Baselines, Zahl der Baselines, in denen sie vorkommt).

    Umfang alles, damit auch Signaturen aus Sonderintervallen zaehlen: fuer
    die Frage 'kommt das ohne Ereignis vor?' ist jedes Vorkommen eines.

    Die Signaturen der Baseline enthalten Wiederholungen auf dem Funkweg, die
    Primaersignatur nicht. Ein Austausch der Baseline, in dem ein Frame
    wiederholt wurde, wird deshalb nicht mitgezaehlt: die Anzahl ist eine
    untere Grenze.
    """
    b = pd.DataFrame(lies_tabelle(BASELINE_AUSTAUSCH_CSV))
    b = b[b["umfang"] == "alles"].assign(
        anzahl=lambda x: x["anzahl"].astype(int),
        lauf=lambda x: x["condition"] + "/" + x["run"])
    g = b.groupby(["knoten", "signatur"])
    return {k: (int(n), int(r)) for k, n, r in
            zip(g.groups, g["anzahl"].sum(), g["lauf"].nunique())}


def p_primaersignatur(aufnahmen: list[Aufnahme]) -> list[dict]:
    """P: was sieht ein Beobachter unmittelbar am Ereignis?

    Eine Zeile je Anker. Alles wird aus den Frames gemessen; die Referenz
    sagt nur, welcher Frame der Anker ist und zu welcher Gruppe er gehoert.

    ANKERFRAME. Laenge, Sender- und Zielrolle, Rahmenart, ob er eine
    Bestaetigung anfordert, ob er als Wiederholung markiert ist. Damit wird
    KANDIDAT_LAENGEN_B aus dem Kern von einem Parameter zur Messung.
    Gegenprobe dazu: wie viele Frames dieser Laenge senden die Sensorknoten
    in den Ereignisaufnahmen insgesamt, wie viele davon sind Anker, wie
    viele die Wiederholung eines Frames, und was bleibt?

    BESTAETIGUNG. Der ACK auf den Ankerframe (gleiche MAC-Sequenznummer,
    hoechstens ACK_FRIST_NS spaeter) und sein Pending-Bit. Das Bit sagt dem
    Knoten, ob der Koordinator Daten fuer ihn bereithaelt.

    SIGNATUR. Der Austausch aus Z3, in dem der Ankerframe liegt, in drei
    Fassungen:
        signatur_austausch   der ganze Austausch, wie Z3 ihn bildet. Liegen
                             zwei Ereignisse naeher als AUSTAUSCH_LUECKE_NS
                             beieinander (Fenster auf, 1,7 s spaeter die
                             Erschuetterung), stehen beide im selben
                             Austausch (anker_im_austausch > 1)
        signatur_p           der Teil ab dem Ankerframe bis vor das naechste
                             Ereignis (p_bis_ns aus A): die Primaersignatur
        signatur_p_ohne_wdh  dieselbe ohne die Frames, die die Aufbereitung
                             als Wiederholung markiert (is_retransmission).
                             Wie oft wiederholt wird, haengt vom Funkweg ab
                             und nicht vom Vorgang
    frames_vor_anker zaehlt, was im Austausch vor dem Ankerframe liegt.

    Gleiche Tokens hintereinander werden NICHT zusammengefasst: beim
    Bewegungsmelder folgen regelmaessig zwei verschiedene Frames gleicher
    Laenge und Richtung aufeinander (eigene MAC- und NWK-Sequenznummer,
    gemessen je 100 Faelle fuer C>K:43, C>K:48 und K>C:43).

    VERGLEICH. Zu jeder Primaersignatur ohne Wiederholungen: wie oft und in
    wie vielen Baselines kommt sie beim selben Knoten als ganzer Austausch
    vor (baseline_anzahl, baseline_runs; untere Grenze, siehe
    baseline_signaturen)? Kommt sie vor, ist sie ein Hard Negative: die
    Signatur allein unterscheidet das Ereignis dann nicht von einem Vorgang
    ohne Ereignis.

    Anker mit zeit_unsicher bleiben in der Tabelle: die Eigenschaften des
    beobachteten Frames sind gemessen. Ob dieser Frame das Ereignis selbst
    ist, ist bei ihnen offen; die Zusammenfassung zaehlt deshalb nur Anker
    mit Status ok und fuehrt die anderen einzeln auf.

    Abnehmer: Merkmale A1, Regelbaseline (D7), Kandidatengenerator, N.
    """
    bekannt = baseline_signaturen()
    zeilen, gegenprobe_zeilen = [], []
    for a in aufnahmen:
        if a.name not in ANKER or a.austausch is None:
            raise ValueError(f"{a.name}: P braucht die Ankertabelle (A) und "
                             f"Aufnahme.austausch (Z3)")
        z = a.zigbee
        anker = ANKER[a.name]
        anker = anker[anker["anker_ns"] != ""]
        acks = z[z["rahmenart"] == "ack"]
        anker_zeiten = set(anker["anker_ns"])

        for r in anker.itertuples(index=False):
            f = z[z["frame_number"] == str(r.frame_number)]
            if len(f) != 1 or int(f["epoch_ns"].iloc[0]) != r.anker_ns:
                raise ValueError(f"{a.name}: Ankerframe {r.frame_number} nicht eindeutig")
            f = f.iloc[0]
            t0, knoten = int(r.anker_ns), f["sender_rolle"]

            ack = acks[(acks["epoch_ns"] > t0) & (acks["epoch_ns"] <= t0 + ACK_FRIST_NS)
                       & (acks["wpan_seq_no"] == f["wpan_seq_no"])]
            zeile = {
                "condition": a.condition, "run": a.run, "konfiguration": a.konfiguration,
                "event_id": r.event_id, "event_class": r.event_class,
                "event_role": r.event_role, "ereignisart": r.ereignisart,
                "anchor_status": r.anchor_status, "frame_number": r.frame_number,
                "frame_len": int(f["frame_len"]), "sender_rolle": knoten,
                "ziel_rolle": f["ziel_rolle"], "rahmenart": f["rahmenart"],
                "ack_angefordert": f["wpan_ack_request"],
                "wiederholung": f["is_retransmission"],
                "ack_gesehen": bool(len(ack)),
                "ack_pending": ack["wpan_pending"].iloc[0] if len(ack) else "",
                "ack_abstand_ms": (round((int(ack["epoch_ns"].iloc[0]) - t0) / 1e6, 3)
                                   if len(ack) else ""),
            }

            au = a.austausch[(a.austausch["knoten"] == knoten) & (a.austausch["von_ns"] <= t0)
                             & (a.austausch["bis_ns"] >= t0)]
            if len(au) != 1:
                zeilen.append(zeile | dict.fromkeys(
                    ["signatur_austausch", "anker_im_austausch", "frames_vor_anker",
                     "signatur_p", "signatur_p_ohne_wdh", "frames_p", "dauer_p_s", "p_bis_s",
                     "baseline_anzahl", "baseline_runs"], ""))
                continue
            au = au.iloc[0]
            m = z[(z["rahmenart"] == "daten") & (z["epoch_ns"] >= au["von_ns"])
                  & (z["epoch_ns"] <= au["bis_ns"])
                  & ((z["sender_rolle"] == knoten)
                     | ((z["sender_rolle"] == "koordinator") & (z["ziel_rolle"] == knoten)))]
            marke = (np.where(m["sender_rolle"] == knoten, "K>C:", "C>K:")
                     + m["frame_len"].astype(str))
            zeit = m["epoch_ns"].to_numpy()
            in_p = (zeit >= t0) & (zeit < t0 + int(r.p_bis_ns))
            signatur_p = " ".join(marke[in_p])
            ohne_wdh = " ".join(marke[in_p & (m["is_retransmission"] != "True").to_numpy()])
            anzahl, runs = bekannt.get((knoten, ohne_wdh), (0, 0))
            zeilen.append(zeile | {
                "signatur_austausch": au["signatur"],
                "anker_im_austausch": len({t for t in anker_zeiten
                                           if au["von_ns"] <= t <= au["bis_ns"]}),
                "frames_vor_anker": int((zeit < t0).sum()),
                "signatur_p": signatur_p,
                "signatur_p_ohne_wdh": ohne_wdh,
                "frames_p": int(in_p.sum()),
                "dauer_p_s": round((int(zeit[in_p].max()) - t0) / 1e9, 3),
                "p_bis_s": r.p_bis_s,
                "baseline_anzahl": anzahl, "baseline_runs": runs,
            })

        # Gegenprobe: alle Frames der Kandidatenlaenge von einem Sensorknoten
        gleich = z[z["sender_rolle"].isin(["bewegung", "kontakt"])
                   & z["frame_len"].isin(KANDIDAT_LAENGEN_B)]
        gegenprobe_zeilen.append({
            "aufnahme": a.name, "konfiguration": a.konfiguration, "art": a.condition[2],
            "frames": len(gleich),
            "anker": int(gleich["epoch_ns"].isin(anker_zeiten).sum()),
            "wiederholung": int((~gleich["epoch_ns"].isin(anker_zeiten)
                                 & (gleich["is_retransmission"] == "True")).sum()),
            "uebrig": int((~gleich["epoch_ns"].isin(anker_zeiten)
                           & (gleich["is_retransmission"] != "True")).sum()),
        })

    drucke_primaersignatur(zeilen, gegenprobe_zeilen)
    return zeilen


def drucke_primaersignatur(zeilen: list[dict], gegenprobe_zeilen: list[dict]) -> None:
    def drucke(t: pd.DataFrame | pd.Series) -> None:
        print(t.to_string(na_rep="-").replace("\n", "\n   ").join(["   ", ""]))

    k = pd.DataFrame(zeilen)
    k["meldung"] = k["event_class"] + ":" + k["event_role"]
    ok = k[k["anchor_status"] == "ok"]
    print("\n   P  Primaersignatur")
    print(f"   {len(k)} Anker, davon {len(ok)} mit Status ok")

    print("\n   Ankerframe (alle Anker): Laenge, Sender, Ziel, Rahmenart, Bestaetigung")
    drucke(k.groupby(["frame_len", "sender_rolle", "ziel_rolle", "rahmenart",
                      "ack_angefordert", "wiederholung", "ack_gesehen", "ack_pending"])
           .size().rename("anker").reset_index().set_index("frame_len"))
    passt = int(k["frame_len"].isin(KANDIDAT_LAENGEN_B).sum())
    print(f"   {passt} von {len(k)} Ankerframes haben eine Laenge aus KANDIDAT_LAENGEN_B "
          f"{KANDIDAT_LAENGEN_B}")

    g = pd.DataFrame(gegenprobe_zeilen)
    print(f"\n   Gegenprobe: Frames mit {KANDIDAT_LAENGEN_B} B von einem Sensorknoten, "
          f"je Meldungsart der Aufnahme und Konfiguration\n"
          f"   (Frames = Anker + Wiederholung eines Frames + uebrig)")
    spalten = ["frames", "anker", "wiederholung", "uebrig"]
    summe = g.groupby(["art", "konfiguration"])[spalten].sum()
    drucke((summe["frames"].astype(str) + " = " + summe["anker"].astype(str) + " + "
            + summe["wiederholung"].astype(str) + " + " + summe["uebrig"].astype(str))
           .unstack("konfiguration"))
    gesamt = g[spalten].sum()
    print(f"   gesamt {gesamt['frames']} Frames = {gesamt['anker']} Anker + "
          f"{gesamt['wiederholung']} Wiederholungen + {gesamt['uebrig']} uebrig "
          f"(ohne Referenzmeldung)")

    print("\n   Austausch um den Anker (Status ok): Frames vor dem Anker und Anker je Austausch")
    drucke(pd.crosstab(ok["meldung"], [ok["frames_vor_anker"].astype(int).clip(upper=3)
                                       .rename("frames_vor_anker (3 = 3 und mehr)")]))
    drucke(pd.crosstab(ok["meldung"], ok["anker_im_austausch"].astype(int)))

    print("\n   Primaersignatur ohne Wiederholungen je Meldung, Status ok: Anker je Konfiguration, "
          "Runs, Vorkommen in der Baseline (Anzahl / Baselines)")
    tab = pd.crosstab([ok["meldung"], ok["signatur_p_ohne_wdh"]], ok["konfiguration"])
    tab["gesamt"] = tab.sum(axis=1)
    lauf = (ok["condition"] + "/" + ok["run"]).groupby(
        [ok["meldung"], ok["signatur_p_ohne_wdh"]]).nunique()
    tab["runs"] = lauf
    basis = ok.groupby(["meldung", "signatur_p_ohne_wdh"])[["baseline_anzahl",
                                                           "baseline_runs"]].first()
    tab["baseline"] = (basis["baseline_anzahl"].astype(str) + " / "
                       + basis["baseline_runs"].astype(str))
    tab = tab.sort_values(["meldung", "gesamt"], ascending=[True, False])
    drucke(tab)

    je = ok.groupby("meldung").agg(
        anker=("signatur_p_ohne_wdh", "size"),
        signaturen=("signatur_p_ohne_wdh", "nunique"),
        haeufigste_anteil=("signatur_p_ohne_wdh",
                           lambda x: round(x.value_counts().iloc[0] / len(x), 3)),
        in_baseline=("baseline_anzahl", lambda x: int((x.astype(int) > 0).sum())))
    print("\n   Je Meldung: Zahl verschiedener Signaturen, Anteil der haeufigsten, Anker "
          "mit einer Signatur, die auch in der Baseline vorkommt")
    drucke(je)

    rest = k[k["anchor_status"] != "ok"]
    print(f"\n   Anker mit zeit_unsicher ({len(rest)}), nur beschreibend")
    drucke(rest[["condition", "run", "meldung", "frame_number", "frame_len",
                 "frames_vor_anker", "signatur_p_ohne_wdh", "baseline_anzahl"]]
           .set_index(["condition", "run"]))


def n_episode(aufnahmen: list[Aufnahme]) -> list[dict]:
    """N: was folgt auf ein Ereignis - Pollnachlauf, abhaengige Folgen,
    weiterer Verkehr des Knotens?

    Eine Zeile je Anker. Der erste Teil gilt fuer jeden Anker, der zweite nur
    fuer Primaerereignisse.

    POLLNACHLAUF (jeder Anker). Nach einer Meldung fragt der Knoten in kurzen
    Abstaenden nach, statt in seinem Takt. Ein Abstand gilt als kurz wie in
    Z2: unter POLL_SCHNELL_ANTEIL des oberen Quartils aller Pollabstaende des
    Knotens in dieser Aufnahme. Der Nachlauf beginnt mit dem ersten Data
    Request nach dem Anker, wenn er in kurzem Abstand folgt, und endet vor
    dem ersten regulaeren Abstand.
        poll_davor_s            letzter Data Request vor dem Anker (negativ)
        lief_schon              beim Anker lief schon ein Nachlauf: der Data
                                Request davor liegt in kurzem Abstand zum
                                Anker UND wurde selbst in kurzem Abstand
                                erreicht. Die zweite Bedingung ist noetig,
                                weil auch ein regulaerer Data Request zufaellig
                                kurz vor dem Anker liegen kann
        erster_poll_s           erster Data Request nach dem Anker
        nachlauf_polls,         Zahl der Data Requests und Zeit vom Anker bis
        nachlauf_dauer_s        zum letzten
        nachlauf_polls_p        davon vor dem naechsten Ereignis (p_bis_ns)
        nachlauf_ueber_folge    der Nachlauf reicht ueber das naechste
                                Ereignis hinaus: seine Laenge gehoert dann
                                nicht diesem Anker allein
        nach_letztem_frame_s    Zeit vom letzten Datenframe des Knotens im
                                Nachlauf bis zum letzten Data Request: wie
                                lange fragt der Knoten nach, wenn nichts mehr
                                kommt?
        poll_danach_s           Abstand vom letzten Data Request des Nachlaufs
                                zum naechsten: beginnt der Takt neu?
        acks, acks_pending      Bestaetigungen auf die Data Requests des
                                Nachlaufs und wie viele das Pending-Bit
                                tragen (der Koordinator hat Daten)

    EPISODE (Primaerereignis). Bereich vom Anker bis episode_bis_ns: das
    naechste konkurrierende Ereignis beendet ihn, abhaengige Folgen bleiben
    darin.
        induziert, induziert_s  folgt eine induzierte Erschuetterung, und
                                wann (nur Fensterbewegungen)
        restore_s,              Rueckstellung der Erschuetterung: Abstand zum
        restore_minus_beginn_s  Anker und zum Beginn der Erschuetterung. Bei
                                einer Fensterbewegung ist der Beginn die
                                induzierte Erschuetterung, sonst der Anker
        restore_in_episode      die Rueckstellung liegt vor dem naechsten
                                konkurrierenden Ereignis. Wenn nicht, liegt
                                ein anderes Ereignis zwischen Beginn und
                                Rueckstellung; die Zusammenfassung trennt
                                danach
        folgen_ohne_anker       abhaengige Folgen der Referenz ohne
                                Zigbee-Frame; fuer sie gibt es keinen Abstand
        austausche_danach       Austausche des Knotens (Z3), die nach dem
                                Austausch des Ankers in der Episode beginnen
                                und keinen Anker enthalten: Verkehr ohne
                                Referenzmeldung, als 'Abstand:Signatur'
    Welche Meldung zu welchem Primaerereignis gehoert, stammt aus der
    Referenz (A); die Abstaende sind Abstaende zwischen gemessenen Frames.

    Zum Vergleich druckt der Schritt die schnellen Pollfolgen der Baseline
    (Z2). Dort loest sie ein Check-in aus, kein Ereignis.

    Anker mit zeit_unsicher bleiben in der Tabelle; alle Abstaende zum Anker
    sind bei ihnen nicht belastbar. Die Zusammenfassung zaehlt nur Anker mit
    Status ok.

    Abnehmer: Episodenfenster (D2), Deduplizierung in Problem B, Merkmale A1
    (Pollabstaende, Dauer des Nachlaufs), Negativklasse (D4).
    """
    bekannt = baseline_signaturen()
    zeilen = []
    for a in aufnahmen:
        if a.name not in ANKER or a.austausch is None:
            raise ValueError(f"{a.name}: N braucht die Ankertabelle (A) und "
                             f"Aufnahme.austausch (Z3)")
        z = a.zigbee
        alle = ANKER[a.name]
        anker = alle[alle["anker_ns"] != ""]
        anker_zeiten = np.array(sorted(set(anker["anker_ns"])), dtype="int64")
        acks = z.loc[z["rahmenart"] == "ack", ["epoch_ns", "wpan_seq_no", "wpan_pending"]]

        # --- je Knoten: Data Requests, ihre Bestaetigung, Schwelle fuer 'kurz' ---
        knoten_daten = {}
        for knoten in ("bewegung", "kontakt"):
            k = z[z["sender_rolle"] == knoten]
            polls = k.loc[k["rahmenart"] == "data_request", ["epoch_ns", "wpan_seq_no"]]
            if len(polls) < 2:
                continue
            t = polls["epoch_ns"].to_numpy()
            mit_ack = pd.merge_asof(polls, acks, on="epoch_ns", by="wpan_seq_no",
                                    direction="forward", tolerance=ACK_FRIST_NS,
                                    allow_exact_matches=False)
            knoten_daten[knoten] = {
                "polls": t,
                "schwelle_ns": int(POLL_SCHNELL_ANTEIL * np.quantile(np.diff(t), 0.75)),
                "ack": mit_ack["wpan_pending"].notna().to_numpy(),
                "pending": (mit_ack["wpan_pending"] == "True").to_numpy(),
                "daten": k.loc[k["rahmenart"] == "daten", "epoch_ns"].to_numpy(),
            }

        for r in anker.itertuples(index=False):
            t0 = int(r.anker_ns)
            knoten = z.loc[z["frame_number"] == str(r.frame_number), "sender_rolle"].iloc[0]
            zeile = {
                "condition": a.condition, "run": a.run, "konfiguration": a.konfiguration,
                "event_id": r.event_id, "event_class": r.event_class,
                "event_role": r.event_role, "ereignisart": r.ereignisart,
                "anchor_status": r.anchor_status, "knoten": knoten,
            }

            # --- Pollnachlauf ---
            leer = dict.fromkeys(
                ["poll_davor_s", "lief_schon", "erster_poll_s", "nachlauf_polls",
                 "nachlauf_dauer_s", "nachlauf_polls_p", "nachlauf_ueber_folge",
                 "nach_letztem_frame_s", "poll_danach_s", "acks", "acks_pending"], "")
            kd = knoten_daten.get(knoten)
            if kd is not None:
                t, schwelle = kd["polls"], kd["schwelle_ns"]
                i = int(np.searchsorted(t, t0, side="right"))
                if i > 0:
                    leer["poll_davor_s"] = round((t[i - 1] - t0) / 1e9, 3)
                    leer["lief_schon"] = bool(i > 1 and t0 - t[i - 1] < schwelle
                                              and t[i - 1] - t[i - 2] < schwelle)
                if i < len(t):
                    leer["erster_poll_s"] = round((t[i] - t0) / 1e9, 3)
                if i < len(t) and t[i] - t0 < schwelle:
                    j = i
                    while j + 1 < len(t) and t[j + 1] - t[j] < schwelle:
                        j += 1
                    letzter = kd["daten"][(kd["daten"] >= t0) & (kd["daten"] <= t[j])].max()
                    leer |= {
                        "nachlauf_polls": j - i + 1,
                        "nachlauf_dauer_s": round((t[j] - t0) / 1e9, 3),
                        "nachlauf_polls_p": int((t[i:j + 1] < t0 + int(r.p_bis_ns)).sum()),
                        "nachlauf_ueber_folge": bool(t[j] >= t0 + int(r.p_bis_ns)),
                        "nach_letztem_frame_s": round((t[j] - letzter) / 1e9, 3),
                        "poll_danach_s": round((t[j + 1] - t[j]) / 1e9, 3)
                        if j + 1 < len(t) else "",
                        "acks": int(kd["ack"][i:j + 1].sum()),
                        "acks_pending": int(kd["pending"][i:j + 1].sum()),
                    }
                else:
                    leer |= {"nachlauf_polls": 0, "nachlauf_polls_p": 0}
            zeile |= leer

            # --- Episode ---
            leer = dict.fromkeys(
                ["episode_bis_s", "episode_abgeschnitten", "induziert", "induziert_s",
                 "restore_s", "restore_minus_beginn_s", "restore_in_episode",
                 "folgen_ohne_anker", "austausche_danach_n", "austausche_danach"], "")
            if r.ereignisart == "primaer":
                ende_ns = t0 + int(r.episode_bis_ns)
                folgen = alle[(alle["primaer_event_id"] == r.event_id)
                              & (alle["event_id"] != r.event_id)]
                mit = folgen[folgen["anker_ns"] != ""]
                induziert = mit[mit["ereignisart"] == "folge_induziert"]
                restore = mit[mit["ereignisart"] == "folge_restore"]
                beginn_ns = int(induziert["anker_ns"].iloc[0]) if len(induziert) else t0
                leer |= {
                    "episode_bis_s": r.episode_bis_s,
                    "episode_abgeschnitten": bool(int(r.episode_bis_ns) < KONTEXT_NACH_NS),
                    "induziert": bool((folgen["ereignisart"] == "folge_induziert").any()),
                    "folgen_ohne_anker": int((folgen["anker_ns"] == "").sum()),
                }
                if len(induziert):
                    leer["induziert_s"] = round((beginn_ns - t0) / 1e9, 3)
                if len(restore):
                    restore_ns = int(restore["anker_ns"].iloc[0])
                    leer |= {
                        "restore_s": round((restore_ns - t0) / 1e9, 3),
                        "restore_minus_beginn_s": round((restore_ns - beginn_ns) / 1e9, 3),
                        "restore_in_episode": bool(restore_ns < ende_ns),
                    }
                au = a.austausch[a.austausch["knoten"] == knoten]
                eigener = au[(au["von_ns"] <= t0) & (au["bis_ns"] >= t0)]
                ab_ns = int(eigener["bis_ns"].iloc[0]) if len(eigener) else t0
                danach = au[(au["von_ns"] > ab_ns) & (au["von_ns"] < ende_ns)]
                danach = [x for x in danach.itertuples(index=False)
                          if not ((anker_zeiten >= x.von_ns) & (anker_zeiten <= x.bis_ns)).any()]
                leer |= {
                    "austausche_danach_n": len(danach),
                    "austausche_danach": "; ".join(
                        f"{(x.von_ns - t0) / 1e9:+.2f}:{x.signatur}" for x in danach),
                }
            zeilen.append(zeile | leer)

    drucke_episode(zeilen, bekannt)
    return zeilen


def drucke_episode(zeilen: list[dict], bekannt: dict) -> None:
    def drucke(t: pd.DataFrame | pd.Series) -> None:
        print(t.to_string(na_rep="-").replace("\n", "\n   ").join(["   ", ""]))

    def zahl(spalte: pd.Series) -> pd.Series:
        return pd.to_numeric(spalte, errors="coerce")

    k = pd.DataFrame(zeilen)
    k["meldung"] = k["event_class"] + ":" + k["event_role"]
    ok = k[k["anchor_status"] == "ok"].copy()
    for spalte in ("erster_poll_s", "nachlauf_polls", "nachlauf_polls_p", "nachlauf_dauer_s",
                   "nach_letztem_frame_s", "poll_danach_s", "acks", "acks_pending",
                   "induziert_s", "restore_s", "restore_minus_beginn_s"):
        ok[spalte] = zahl(ok[spalte])
    print("\n   N  Episode")
    print(f"   {len(k)} Anker, davon {len(ok)} mit Status ok; "
          f"{int((ok['ereignisart'] == 'primaer').sum())} Primaerereignisse")

    print("\n   Pollnachlauf je Meldung (Status ok). Mediane; in Klammern kleinster und "
          "groesster Wert")

    def spanne(x: pd.Series, stellen: int = 2) -> str:
        x = x.dropna()
        if x.empty:
            return "-"
        return f"{x.median():.{stellen}f} ({x.min():.{stellen}f}-{x.max():.{stellen}f})"

    tab = ok.groupby("meldung").apply(lambda g: pd.Series({
        "anker": len(g),
        "ohne_nachlauf": int((g["nachlauf_polls"] == 0).sum()),
        "lief_schon": int((g["lief_schon"] == True).sum()),            # noqa: E712
        "erster_poll_s": spanne(g["erster_poll_s"]),
        "polls": spanne(g["nachlauf_polls"], 0),
        "dauer_s": spanne(g["nachlauf_dauer_s"]),
        "ueber_folge": int((g["nachlauf_ueber_folge"] == True).sum()),  # noqa: E712
    }), include_groups=False)
    drucke(tab)

    allein = ok[(ok["nachlauf_ueber_folge"] == False) & (ok["lief_schon"] == False)]  # noqa: E712
    print(f"\n   Nur Nachlaeufe, die einem Anker allein gehoeren (kein Ereignis im Nachlauf, "
          f"keiner lief schon): {len(allein)}")
    tab = allein.groupby("knoten").apply(lambda g: pd.Series({
        "anker": len(g),
        "polls": spanne(g["nachlauf_polls"], 0),
        "dauer_s": spanne(g["nachlauf_dauer_s"]),
        "nach_letztem_frame_s": spanne(g["nach_letztem_frame_s"]),
        "poll_danach_s": spanne(g["poll_danach_s"]),
        "acks": int(g["acks"].sum()),
        "acks_pending": int(g["acks_pending"].sum()),
    }), include_groups=False)
    drucke(tab)
    print("   Dauer des Nachlaufs je Konfiguration (Median, dieselben Anker)")
    drucke(allein.pivot_table(index="knoten", columns="konfiguration",
                              values="nachlauf_dauer_s", aggfunc="median").round(2))

    b = pd.DataFrame(lies_tabelle(BASELINE_POLLFOLGEN_CSV))
    b = b[b["sender_rolle"].isin(["bewegung", "kontakt"])]
    print("\n   Zum Vergleich: schnelle Pollfolgen der Baseline (Z2), ohne Ereignis")
    drucke(b.assign(polls=zahl(b["polls"]), dauer_s=zahl(b["dauer_s"]))
           .groupby("sender_rolle").apply(lambda g: pd.Series({
               "folgen": len(g), "polls": spanne(g["polls"], 0),
               "dauer_s": spanne(g["dauer_s"])}), include_groups=False))

    prim = ok[ok["ereignisart"] == "primaer"]
    print("\n   Episode je Primaerereignis (Status ok)")
    tab = prim.groupby("event_class").apply(lambda g: pd.Series({
        "ereignisse": len(g),
        "abgeschnitten": int((g["episode_abgeschnitten"] == True).sum()),  # noqa: E712
        "induziert": int((g["induziert"] == True).sum()),                  # noqa: E712
        "induziert_s": spanne(g["induziert_s"]),
        "restore_minus_beginn_s": spanne(g["restore_minus_beginn_s"]),
        "restore_s": spanne(g["restore_s"]),
        "restore_in_episode": int((g["restore_in_episode"] == True).sum()),  # noqa: E712
        "folgen_ohne_anker": int(zahl(g["folgen_ohne_anker"]).sum()),
    }), include_groups=False)
    drucke(tab)
    mit_restore = prim[prim["restore_minus_beginn_s"].notna()]
    print("   Rueckstellung minus Beginn der Erschuetterung, getrennt danach, ob ein "
          "konkurrierendes Ereignis dazwischenliegt")
    drucke(mit_restore.groupby(
        ["event_class", mit_restore["restore_in_episode"].map(
            {True: "nichts dazwischen", False: "Ereignis dazwischen"}).rename("lage")])
        ["restore_minus_beginn_s"].agg(["size", "min", "median", "max"]).round(3))
    fenster = prim[prim["event_class"].isin(["window_open", "window_close"])]
    print("   Fensterbewegungen mit induzierter Erschuetterung je Konfiguration "
          "(mit / alle)")
    mit = pd.crosstab(fenster["event_class"],
                      fenster["konfiguration"], values=(fenster["induziert"] == True),  # noqa: E712
                      aggfunc="sum")
    alle = pd.crosstab(fenster["event_class"], fenster["konfiguration"])
    drucke(mit.astype(int).astype(str) + " / " + alle.astype(str))

    print("\n   Austausche des Knotens in der Episode ohne Referenzmeldung (Status ok): "
          "Signatur, Anzahl, Abstand zum Anker, Vorkommen in der Baseline")
    teile = []
    for r in prim.itertuples(index=False):
        for eintrag in filter(None, r.austausche_danach.split("; ")):
            abstand, signatur = eintrag.split(":", 1)
            teile.append({"event_class": r.event_class, "knoten": r.knoten,
                          "signatur": signatur, "abstand_s": float(abstand)})
    if teile:
        t = pd.DataFrame(teile)
        tab = t.groupby(["event_class", "signatur"]).agg(
            n=("abstand_s", "size"), abstand_median_s=("abstand_s", "median"),
            abstand_min_s=("abstand_s", "min"), abstand_max_s=("abstand_s", "max"),
            knoten=("knoten", "first")).reset_index()
        tab["baseline"] = [bekannt.get((kn, sig), (0, 0))[0]
                           for kn, sig in zip(tab["knoten"], tab["signatur"])]
        drucke(tab.drop(columns="knoten").sort_values(["event_class", "n"],
                                                      ascending=[True, False])
               .set_index(["event_class", "signatur"]))
    ohne = prim.groupby("event_class")["austausche_danach_n"].apply(
        lambda x: int((zahl(x) == 0).sum()))
    print(f"   Primaerereignisse ohne solchen Austausch: {ohne.to_dict()}")

    rest = k[k["anchor_status"] != "ok"]
    print(f"\n   Anker mit zeit_unsicher ({len(rest)}), Abstaende nicht belastbar")
    drucke(rest[["condition", "run", "meldung", "erster_poll_s", "nachlauf_polls",
                 "nachlauf_dauer_s", "induziert_s", "restore_minus_beginn_s"]]
           .set_index(["condition", "run"]))


def f_folgeverkehr(aufnahmen: list[Aufnahme]) -> list[dict]:
    """F: welcher eth0-Verkehr gehoert zum Zigbee-Anker, und mit welchem
    Versatz?

    Eine Zeile je Anker. Je Sicht wird der naechste Kandidat aus KR gesucht,
    davor oder danach, hoechstens F_SUCHE_NS entfernt:
        A3  lp_zyklus     Verbindung auf tcp_8444, die vom Leerlaufzyklus
                          abweicht; verankert am ersten abweichenden Block
        A2  cloud_block   Block auf tcp_443 ausserhalb des wiederkehrenden
                          Hintergrunds
    Was ein Kandidat ist, legt der eingefrorene Bezug der Baseline fest; die
    Referenz der Ereignisse geht nicht ein.

    Je Sicht (Spalten a3_..., a2_...):
        versatz_s       Beginn des Blocks minus Anker, MIT VORZEICHEN. Die
                        Uhren von Sniffer und eth0-Mitschnitt laufen
                        auseinander; der Folgeverkehr kann deshalb scheinbar
                        vor dem Funkframe liegen. Negativ heisst nicht, dass
                        die Zentrale vor dem Sensor sendet
        eigener         der Kandidat liegt diesem Anker naeher als jedem
                        anderen. Wenn nicht, teilt sich der Anker den
                        Kandidaten mit einem Nachbarereignis: zwei Meldungen
                        naeher als die Blockpause stehen im selben Block
        klasse          robuste Blockklasse (bei A3: des abweichenden Blocks)
        nutzlast_vom,   TCP-Nutzlast des Blocks je Richtung in Byte. Der
        nutzlast_zum    Inhalt ist verschluesselt; die Groesse ist das
                        Einzige, was ein Beobachter von der Meldung sieht
        folge           nur A3: die ganze Folge der Blockklassen der
                        Verbindung
        minus_api_s     nur A3: Beginn des Blocks minus Zustellzeit der API
                        (zweite Referenz; beides auf der Seite des Clients)
    Die Sicht A3 gibt es nur in Aufnahmen mit lokalem Client; ohne ihn
    bleiben die Spalten leer. A2 wird ueberall gesucht: dass sich ohne
    verbundene App nichts findet, ist ein Ergebnis.

    AUS DEM VERSATZ FOLGT DIE TOLERANZ. Der Schritt druckt, welcher Anteil
    der Anker einen Kandidaten in einem Bereich um den Anker hat, fuer
    KOPPLUNG_TOLERANZEN_S einmal symmetrisch und einmal nur nach dem Anker.
    Aus dieser Messung stammt die Festlegung KOPPLUNG_TOLERANZ_S (D6,
    symmetrisch); die Zeilen 'nur nach dem Anker' bleiben als Beleg stehen,
    warum eine einseitige Toleranz nicht taugt.

    GEGENRICHTUNG. Kandidaten, in deren Umgebung (F_SUCHE_NS) kein Anker
    liegt, sind in den Ereignisaufnahmen die Fehlkandidaten der Sicht.

    Zusammengefasst werden nur Anker mit Status ok; die mit zeit_unsicher
    stehen einzeln darunter. Bei ihnen ist der Versatz nicht belastbar,
    die Groesse des zugeordneten Blocks schon.

    Abnehmer: Merkmale A2 und A3, Cross-Layer-Toleranz (D6), Kandidaten-
    Recall und Latenz fuer Problem B, V.
    """
    zeilen, frei_zeilen = [], []
    for a in aufnahmen:
        if a.name not in ANKER or a.kandidaten is None or a.bloecke is None:
            raise ValueError(f"{a.name}: F braucht die Ankertabelle (A), Aufnahme.bloecke "
                             f"(E2) und Aufnahme.kandidaten (KR)")
        anker = ANKER[a.name]
        anker = anker[anker["anker_ns"] != ""]
        anker_zeiten = anker["anker_ns"].to_numpy(dtype="int64")
        hat_lp = bool((a.eth["dienst"] == "tcp_8444").any())

        je_sicht = {}
        for sicht, (generator, dienst) in F_SICHTEN.items():
            if sicht == "a3" and not hat_lp:
                continue
            kand = a.kandidaten[a.kandidaten["generator"] == generator]
            t = kand["von_ns"].to_numpy(dtype="int64")
            bloecke = a.bloecke[a.bloecke["dienst"] == dienst].drop_duplicates("von_ns")
            je_sicht[sicht] = (t, kand["beschreibung"].to_numpy(),
                               bloecke.set_index("von_ns"))
            # Gegenrichtung: Kandidaten ohne Anker in ihrer Umgebung
            for t_ns, beschreibung in zip(t, kand["beschreibung"]):
                if not len(anker_zeiten) or np.abs(anker_zeiten - t_ns).min() > F_SUCHE_NS:
                    frei_zeilen.append({"aufnahme": a.name, "konfiguration": a.konfiguration,
                                        "sicht": sicht, "beschreibung": beschreibung})

        for r in anker.itertuples(index=False):
            t0 = int(r.anker_ns)
            zeile = {
                "condition": a.condition, "run": a.run, "konfiguration": a.konfiguration,
                "event_id": r.event_id, "event_class": r.event_class,
                "event_role": r.event_role, "ereignisart": r.ereignisart,
                "anchor_status": r.anchor_status,
            }
            for sicht in F_SICHTEN:
                felder = dict.fromkeys(
                    [f"{sicht}_{x}" for x in ("sicht_vorhanden", "versatz_s", "eigener",
                                              "klasse", "nutzlast_vom", "nutzlast_zum")], "")
                if sicht == "a3":
                    felder |= {"a3_folge": "", "a3_minus_api_s": ""}
                felder[f"{sicht}_sicht_vorhanden"] = sicht in je_sicht
                if sicht in je_sicht and len(je_sicht[sicht][0]):
                    t, beschreibung, bloecke = je_sicht[sicht]
                    i = int(np.abs(t - t0).argmin())
                    if abs(int(t[i]) - t0) <= F_SUCHE_NS:
                        block = bloecke.loc[int(t[i])]
                        felder |= {
                            f"{sicht}_versatz_s": round((int(t[i]) - t0) / 1e9, 4),
                            f"{sicht}_eigener": bool(
                                np.abs(anker_zeiten - t[i]).min() == abs(int(t[i]) - t0)),
                            f"{sicht}_klasse": block["klasse_robust"],
                            f"{sicht}_nutzlast_vom": int(block["nutzlast_vom_controller"]),
                            f"{sicht}_nutzlast_zum": int(block["nutzlast_zum_controller"]),
                        }
                        if sicht == "a3":
                            felder["a3_folge"] = beschreibung[i]
                            if r.api_ns != "":
                                felder["a3_minus_api_s"] = round(
                                    (int(t[i]) - int(r.api_ns)) / 1e9, 4)
                zeile |= felder
            zeilen.append(zeile)

    drucke_folgeverkehr(zeilen, frei_zeilen)
    return zeilen


def drucke_folgeverkehr(zeilen: list[dict], frei_zeilen: list[dict]) -> None:
    def drucke(t: pd.DataFrame | pd.Series) -> None:
        print(t.to_string(na_rep="-").replace("\n", "\n   ").join(["   ", ""]))

    k = pd.DataFrame(zeilen)
    k["meldung"] = k["event_class"] + ":" + k["event_role"]
    for sicht in F_SICHTEN:
        for spalte in ("versatz_s", "nutzlast_vom", "nutzlast_zum"):
            k[f"{sicht}_{spalte}"] = pd.to_numeric(k[f"{sicht}_{spalte}"], errors="coerce")
    k["a3_minus_api_s"] = pd.to_numeric(k["a3_minus_api_s"], errors="coerce")
    ok = k[k["anchor_status"] == "ok"]
    print("\n   F  Folgeverkehr auf eth0")
    print(f"   {len(k)} Anker, davon {len(ok)} mit Status ok; gesucht wird bis "
          f"{F_SUCHE_NS / 1e9:.0f} s vor und nach dem Anker")

    print("\n   Anker mit Kandidat je Konfiguration (mit / Anker; '-' = Sicht nicht vorhanden)")
    teile = {}
    for sicht in F_SICHTEN:
        da = ok[ok[f"{sicht}_sicht_vorhanden"] == True]                    # noqa: E712
        g = da.groupby("konfiguration")[f"{sicht}_versatz_s"]
        teile[sicht.upper()] = g.count().astype(str) + " / " + g.size().astype(str)
    drucke(pd.DataFrame(teile).T)

    quantile = [0.01, 0.05, 0.5, 0.95, 0.99]
    print("\n   Versatz Kandidat minus Anker in s (Status ok, nur eigene Kandidaten)")
    tab = {}
    for sicht in F_SICHTEN:
        v = ok.loc[ok[f"{sicht}_eigener"] == True, f"{sicht}_versatz_s"]    # noqa: E712
        tab[sicht.upper()] = {"n": len(v), "min": v.min(),
                              **{f"q{int(q * 100):02d}": v.quantile(q) for q in quantile},
                              "max": v.max(), "anteil_negativ": (v < 0).mean()}
    v = ok["a3_minus_api_s"].dropna()
    tab["A3 minus API"] = {"n": len(v), "min": v.min(),
                           **{f"q{int(q * 100):02d}": v.quantile(q) for q in quantile},
                           "max": v.max(), "anteil_negativ": (v < 0).mean()}
    drucke(pd.DataFrame(tab).T.round(3).assign(n=lambda x: x["n"].astype(int)))

    print("\n   Median des Versatzes je Meldung (alle Kandidaten; in Klammern: Anker mit "
          "Kandidat, davon geteilt)")

    def zelle(g: pd.DataFrame, sicht: str) -> str:
        v = g[f"{sicht}_versatz_s"].dropna()
        if v.empty:
            return "-"
        geteilt = int((g[f"{sicht}_eigener"] == False).sum())               # noqa: E712
        return f"{v.median():+.3f} ({len(v)}, {geteilt})"

    drucke(ok.groupby("meldung").apply(lambda g: pd.Series({
        "anker_A3": int((g["a3_sicht_vorhanden"] == True).sum()),           # noqa: E712
        "A3": zelle(g, "a3"),
        "anker_A2_C_D": int(g["konfiguration"].isin(["C", "D"]).sum()),
        "A2": zelle(g, "a2")}), include_groups=False))

    print("\n   Anteil der Anker mit Kandidat im Bereich um den Anker. A3: Aufnahmen mit "
          "lokalem Client; A2: Konfiguration C und D")
    grund = {"a3": ok[ok["a3_sicht_vorhanden"] == True],                    # noqa: E712
             "a2": ok[ok["konfiguration"].isin(["C", "D"])]}
    tab = {}
    for tol in KOPPLUNG_TOLERANZEN_S:
        for name, unten in ((f"-{tol} bis +{tol} s", -tol), (f"0 bis +{tol} s", 0.0)):
            tab[name] = {sicht.upper(): round(float(
                ((g[f"{sicht}_versatz_s"] >= unten) & (g[f"{sicht}_versatz_s"] <= tol)).mean()), 3)
                for sicht, g in grund.items()}
    drucke(pd.DataFrame(tab).T)

    print("\n   A3: Nutzlast des abweichenden Blocks vom Controller in Byte, je Meldung "
          "(eigene Kandidaten, Status ok)")
    a3 = ok[ok["a3_eigener"] == True]                                       # noqa: E712
    drucke(pd.crosstab(a3["a3_nutzlast_vom"].astype(int), a3["meldung"]))
    print("   dieselben Anker nach Folge der Blockklassen: Zahl der Bloecke bis zur "
          "Abweichung")
    drucke(pd.crosstab(a3["a3_folge"].str.count(" > ").rename("bloecke_davor"),
                       a3["a3_nutzlast_vom"].astype(int) > 1500)
           .rename(columns={False: "bis 1500 B", True: "ueber 1500 B"}))

    print("\n   A2: Nutzlast des Blocks vom Controller in Byte, je Meldung (eigene "
          "Kandidaten, Status ok, Konfiguration C und D)")
    a2 = grund["a2"][grund["a2"]["a2_eigener"] == True]                     # noqa: E712
    drucke(a2.groupby("meldung")["a2_nutzlast_vom"].agg(
        n="size", verschiedene="nunique", min="min", q25=lambda x: x.quantile(0.25),
        median="median", q75=lambda x: x.quantile(0.75), max="max").astype(int))

    f = pd.DataFrame(frei_zeilen)
    print(f"\n   Gegenrichtung: Kandidaten ohne Anker in {F_SUCHE_NS / 1e9:.0f} s Umgebung")
    if len(f):
        drucke(pd.crosstab(f["sicht"].str.upper(), f["konfiguration"]))
        for sicht in F_SICHTEN:
            teil = f[f["sicht"] == sicht]
            if len(teil):
                print(f"   {sicht.upper()}, die haeufigsten: "
                      f"{teil['beschreibung'].value_counts().head(6).to_dict()}")

    rest = k[k["anchor_status"] != "ok"]
    print(f"\n   Anker mit zeit_unsicher ({len(rest)}), Versatz nicht belastbar")
    drucke(rest[["condition", "run", "meldung", "a3_versatz_s", "a3_nutzlast_vom",
                 "a3_minus_api_s", "a2_versatz_s", "a2_nutzlast_vom"]]
           .set_index(["condition", "run"]))


def v_vergleich_baseline(aufnahmen: list[Aufnahme]) -> list[dict]:
    """V: was unterscheidet den Ereignisverkehr von der Baseline?

    Stellt je Kenngroesse und Konfiguration den Wert der Baseline neben den
    der Ereignisaufnahmen. Beide Seiten werden mit derselben Definition und
    nur aus dem Verkehr gerechnet: die Referenz der Ereignisse geht hier
    nicht ein. Ein Wert der Ereignisseite beschreibt deshalb die ganze
    Aufnahme, nicht nur die Umgebung der Anker.

    Kenngroessen:
        kandidaten A1, A3, A2     Kandidaten je Stunde (KR, Umfang alles).
                                  In der Baseline ist jeder ein
                                  Fehlkandidat
        A3 mit Ereignisnutzlast   A3-Kandidaten je Stunde, deren abweichender
                                  Block eine Nutzlast hat, die F an einem
                                  Anker gemessen hat. Die Menge dieser
                                  Groessen stammt aus F und damit aus den
                                  Ereignisaufnahmen: fuer ein Modell muesste
                                  sie am Trainingsteil gelernt werden
        kopplung A1>A3, A1>A2     Anteil der A1-Kandidaten (Frame der
                                  Kandidatenlaenge von einem Sensorknoten),
                                  zu denen ein Kandidat der anderen Sicht
                                  hoechstens die Toleranz entfernt liegt,
                                  davor oder danach. Symmetrisch, weil F den
                                  Versatz ueberwiegend negativ gemessen hat;
                                  dieselbe Definition wie Baseline-K1.
                                  Festgelegt ist KOPPLUNG_TOLERANZ_S (D6);
                                  die uebrigen Toleranzen aus
                                  KOPPLUNG_TOLERANZEN_S zeigen die
                                  Empfindlichkeit
        pollfolge <knoten>        Median der Data Requests und der Dauer:
                                  Baseline = schnelle Pollfolgen (Z2),
                                  Ereignis = Nachlauf nach einem Anker (N).
                                  Die einzige Zeile, in der die Ereignisseite
                                  am Anker haengt
    Die Sicht A3 gibt es nur in B und D.

    Die Baseline-Werte stammen aus den Dateien unter analysis_new/baseline/
    (Kandidaten, Kandidaten-Zeitpunkte, Bloecke, Pollfolgen). Ihre Basis ist
    je Konfiguration sehr verschieden gross (A und B mit den langen
    Aufnahmen, C und D nur mit kurzen); die Spalten *_basis nennen sie.

    Eine Zeile je Kenngroesse und Konfiguration.
    Abnehmer: Merkmalsliste (D9), Negativklasse (D4), Thesis.
    """
    for schritt in ("KR", "N", "F"):
        if schritt not in ERGEBNISSE:
            raise ValueError(f"V braucht das Ergebnis von {schritt}")
    werte: dict[tuple[str, str, str], dict] = {}

    def merke(kenngroesse: str, einheit: str, konf: str, seite: str, wert, basis: str) -> None:
        z = werte.setdefault((kenngroesse, einheit, konf), {})
        z[seite], z[f"{seite}_basis"] = wert, basis

    # --- Kandidaten je Stunde ---
    name = {"zigbee_laenge": "kandidaten A1", "lp_zyklus": "kandidaten A3",
            "cloud_block": "kandidaten A2"}
    quellen = {"ereignis": pd.DataFrame(ERGEBNISSE["KR"]),
               "baseline": pd.DataFrame(lies_tabelle(BASELINE_KANDIDATEN_CSV))}
    dauer_h = {}
    for seite, k in quellen.items():
        k = k[k["umfang"] == "alles"].assign(
            kandidaten=lambda x: x["kandidaten"].astype(int),
            dauer_s=lambda x: x["dauer_s"].astype(float))
        for (konf, generator), g in k.groupby(["konfiguration", "generator"]):
            stunden = g["dauer_s"].sum() / 3600
            dauer_h[(seite, konf)] = stunden
            merke(name[generator], "je h", konf, seite,
                  round(g["kandidaten"].sum() / stunden, 2),
                  f"{g['kandidaten'].sum()} in {stunden:.1f} h")

    # --- Kandidaten mit Zeitpunkt, A3 mit der Nutzlast des abweichenden Blocks ---
    teile = []
    for a in aufnahmen:
        lp = a.bloecke[a.bloecke["dienst"] == "tcp_8444"].drop_duplicates("von_ns")
        teile.append(a.kandidaten[["generator", "von_ns"]].assign(
            konfiguration=a.konfiguration, lauf=a.name,
            nutzlast=a.kandidaten["von_ns"].map(
                lp.set_index("von_ns")["nutzlast_vom_controller"])))
    kand = {"ereignis": pd.concat(teile, ignore_index=True)}
    b = pd.DataFrame(lies_tabelle(BASELINE_KANDIDATEN_ZEITPUNKTE_CSV))
    bl = pd.DataFrame(lies_tabelle(BASELINE_BLOECKE_CSV))
    bl = bl[bl["dienst"] == "tcp_8444"].drop_duplicates(["condition", "run", "von_ns"])
    b = b.merge(bl[["condition", "run", "von_ns", "nutzlast_vom_controller"]],
                on=["condition", "run", "von_ns"], how="left")
    kand["baseline"] = pd.DataFrame({
        "generator": b["generator"], "von_ns": b["von_ns"].astype("int64"),
        "konfiguration": b["konfiguration"], "lauf": b["condition"] + "/" + b["run"],
        "nutzlast": pd.to_numeric(b["nutzlast_vom_controller"], errors="coerce")})

    f = pd.DataFrame(ERGEBNISSE["F"])
    f = f[(f["anchor_status"] == "ok") & (f["a3_eigener"] == True)]          # noqa: E712
    ereignis_nutzlast = sorted({int(x) for x in f["a3_nutzlast_vom"]})
    for seite, k in kand.items():
        lp = k[k["generator"] == "lp_zyklus"]
        for konf, g in lp.groupby("konfiguration"):
            n = int(g["nutzlast"].isin(ereignis_nutzlast).sum())
            merke("A3 mit Ereignisnutzlast", "je h", konf, seite,
                  round(n / dauer_h[(seite, konf)], 2),
                  f"{n} von {len(g)} Kandidaten")

    # --- Kopplung, symmetrisch ---
    for seite, k in kand.items():
        for ziel, generator, konfs in (("A3", "lp_zyklus", ("B", "D")),
                                       ("A2", "cloud_block", ("A", "B", "C", "D"))):
            abstand = []
            for (konf, lauf), g in k.groupby(["konfiguration", "lauf"]):
                if konf not in konfs:
                    continue
                t1 = g.loc[g["generator"] == "zigbee_laenge", "von_ns"].to_numpy(dtype="int64")
                t2 = g.loc[g["generator"] == generator, "von_ns"].to_numpy(dtype="int64")
                for t in t1:
                    abstand.append((konf, np.abs(t2 - t).min() / 1e9 if len(t2) else np.inf))
            if not abstand:
                continue
            d = pd.DataFrame(abstand, columns=["konfiguration", "abstand_s"])
            for tol in KOPPLUNG_TOLERANZEN_S:
                for konf, g in d.groupby("konfiguration"):
                    n = int((g["abstand_s"] <= tol).sum())
                    merke(f"kopplung A1>{ziel} +-{tol} s", "Anteil", konf, seite,
                          round(n / len(g), 3), f"{n} von {len(g)} A1-Kandidaten")

    # --- Pollfolge ---
    n_zeilen = pd.DataFrame(ERGEBNISSE["N"])
    n_zeilen = n_zeilen[n_zeilen["anchor_status"] == "ok"]
    poll = {
        "ereignis": pd.DataFrame({
            "knoten": n_zeilen["knoten"], "konfiguration": n_zeilen["konfiguration"],
            "polls": pd.to_numeric(n_zeilen["nachlauf_polls"], errors="coerce"),
            "dauer_s": pd.to_numeric(n_zeilen["nachlauf_dauer_s"], errors="coerce")}),
        "baseline": pd.DataFrame(lies_tabelle(BASELINE_POLLFOLGEN_CSV)).pipe(
            lambda x: pd.DataFrame({
                "knoten": x["sender_rolle"], "konfiguration": x["konfiguration"],
                "polls": x["polls"].astype(float), "dauer_s": x["dauer_s"].astype(float)})),
    }
    for seite, k in poll.items():
        for (knoten, konf), g in k[k["knoten"].isin(["bewegung", "kontakt"])].groupby(
                ["knoten", "konfiguration"]):
            merke(f"pollfolge {knoten} polls", "Median", konf, seite,
                  float(g["polls"].median()), f"{len(g)} Folgen")
            merke(f"pollfolge {knoten} dauer", "Median s", konf, seite,
                  round(float(g["dauer_s"].median()), 2), f"{len(g)} Folgen")

    zeilen = [{"kenngroesse": kenngroesse, "einheit": einheit, "konfiguration": konf,
               "baseline": w.get("baseline", ""), "baseline_basis": w.get("baseline_basis", ""),
               "ereignis": w.get("ereignis", ""), "ereignis_basis": w.get("ereignis_basis", "")}
              for (kenngroesse, einheit, konf), w in werte.items()]
    drucke_vergleich(zeilen, ereignis_nutzlast)
    return zeilen


def drucke_vergleich(zeilen: list[dict], ereignis_nutzlast: list[int]) -> None:
    k = pd.DataFrame(zeilen)
    print("\n   V  Vergleich mit der Baseline")
    print("   Je Kenngroesse und Konfiguration: Baseline | Ereignisaufnahmen. "
          "'-' = kein Wert (Sicht fehlt oder keine A1-Kandidaten)")
    print(f"   Nutzlasten eines Ereignisses auf A3 (aus F): {ereignis_nutzlast}")
    k["zelle"] = [f"{b if b != '' else '-'} | {e if e != '' else '-'}"
                  for b, e in zip(k["baseline"], k["ereignis"])]
    reihenfolge = list(dict.fromkeys(k["kenngroesse"]))
    tab = (k.pivot(index=["kenngroesse", "einheit"], columns="konfiguration", values="zelle")
           .reindex(reihenfolge, level="kenngroesse"))
    print(tab.to_string(na_rep="-").replace("\n", "\n   ").join(["   ", ""]))

    print("\n   Basis der Kopplung und der Kandidatenraten (Baseline | Ereignis)")
    auswahl = k[k["kenngroesse"].str.startswith(("kandidaten", "A3 mit"))
                | k["kenngroesse"].str.endswith(f"+-{KOPPLUNG_TOLERANZEN_S[0]} s")].copy()
    auswahl["zelle"] = [f"{b or '-'} | {e or '-'}" for b, e in
                        zip(auswahl["baseline_basis"], auswahl["ereignis_basis"])]
    tab = (auswahl.pivot(index="kenngroesse", columns="konfiguration", values="zelle")
           .reindex([r for r in reihenfolge if r in set(auswahl["kenngroesse"])]))
    print(tab.to_string(na_rep="-").replace("\n", "\n   ").join(["   ", ""]))


# =============================================================================
# DURCHLAUF
# =============================================================================

# Ausfuehrungsreihenfolge: (Kuerzel, Schritt, Ausgabedatei oder None).
SCHRITTE = [
    ("U1", u1_ueberblick,           None),   # schreibt seine Dateien selbst
    ("S",  s_stoerintervalle,       "events_stoerintervalle.csv"),
    ("A",  a_ankertabelle,          "events_anker.csv"),
    ("Z2", z2_knoten_und_takte,     "events_zigbee_knoten.csv"),
    ("Z3", z3_laengen,              "events_zigbee_laengen.csv"),
    ("Z4", z4_zaehlerkontinuitaet,  "events_zigbee_zaehler.csv"),
    ("E2", e2_blockstruktur,        "events_eth_blockklassen.csv"),
    ("E3", e3_verbindungsverhalten, "events_eth_verbindungen.csv"),
    ("KR", kr_kandidatenrate,       "events_kandidaten.csv"),
    ("P",  p_primaersignatur,       "events_primaersignatur.csv"),
    ("N",  n_episode,               "events_episode.csv"),
    ("F",  f_folgeverkehr,          "events_folgeverkehr.csv"),
    ("V",  v_vergleich_baseline,    "events_vergleich.csv"),
]


def main() -> None:
    aufnahmen = lade_ereignisse()
    fehler = pruefe(aufnahmen)
    if fehler:
        print("ABBRUCH, Eingabe verletzt Annahmen:")
        for f in fehler:
            print(f"   {f}")
        sys.exit(1)
    lade_bezug(BEZUG_JSON)

    zeilen = inventar(aufnahmen)
    print(f"{len(aufnahmen)} Ereignisaufnahmen eingelesen (Entwicklungssatz; nicht geladen: "
          f"{', '.join(sorted(AUSGESCHLOSSEN))})\n")
    print(f"   {'Aufnahme':<20}{'Konf.':<7}{'Dauer s':>10}{'Zigbee':>9}{'eth0':>9}"
          f"{'ZB/s':>8}{'eth/s':>8}")
    for z in zeilen:
        print(f"   {z['condition'] + '/' + z['run']:<20}{z['konfiguration']:<7}"
              f"{z['dauer_s']:>10.1f}{z['zigbee_frames']:>9}{z['eth_pakete']:>9}"
              f"{z['zigbee_rate_per_s']:>8.3f}{z['eth_rate_per_s']:>8.3f}")
    schreibe_csv(EREIGNIS_RUNS_CSV, zeilen)
    print(f"\n{EREIGNIS_RUNS_CSV}")
    print(f"Bezug aus der Baseline: {BEZUG_JSON}")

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


if __name__ == "__main__":
    main()
