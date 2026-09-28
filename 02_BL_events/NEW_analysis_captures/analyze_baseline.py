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
    1   S3      Sonderintervalle zuerst: jede Kennzahl wird mit und ohne sie
                ausgewiesen
    2   V1, V2  Frames und Pakete einordnen; alle Z- und E-Schritte bauen auf
                diesen Spalten auf
    3   Z1-Z4   Zigbee
    4   E1-E3   eth0, je Sicht
    5   T       Taktkatalog, fuehrt die Takte aus Z2, Z3 und E2 zusammen
    6   KR      Kandidaten je Generator, braucht das Leerlaufmuster aus E2 und T
    7   K1      Koinzidenz beider Kanaele, an Zufallszeitpunkten und an den
                Kandidaten aus KR
    8   F2      Konfigurationstest ueber die Tabellen der Schritte 3 bis 7
    --  S4, F1  zurueckgestellt, nicht in SCHRITTE

STAND: Grundgeruest. Einlesen, Einordnen, Pruefen der Eingabe und Inventar
sind fertig. Alle uebrigen Schritte sind Platzhalter mit festgelegter Aufgabe,
Ausgabe und Reihenfolge; sie loesen NotImplementedError aus, und der Durchlauf
meldet sie als "offen". features/ und models/ duerfen nach dieser Analyse
angepasst werden - die Ergebnisse sind echte Entwurfsgrundlage, keine
Nachbegruendung.
"""

from __future__ import annotations

import csv
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import (DATASET_ROOT, OUTPUT_ROOT, PREPARED_DIR,
                           PREPARED_ETH_DIR, PREPARED_ZIGBEE_DIR)

RUN_INDEX_CSV = PREPARED_DIR / "run_index.csv"
TRAFFIC_VOLUME_CSV = OUTPUT_ROOT / "analysis" / "traffic_volume.csv"

# Ground Truth: nur S2 und S3 lesen sie. Keine Kennzahl dieses Skripts darf
# aus diesen Dateien gerechnet werden.
GT_DIR = PREPARED_DIR / "ground_truth"
ZIGBEE_EVENTS_CSV = GT_DIR / "zigbee_events.csv"
API_EVENTS_CSV = GT_DIR / "api_events.csv"
EVAL_EVENTS_CSV = GT_DIR / "eval_events.csv"
EVENTS_CSV = GT_DIR / "events.csv"
ZIGBEE_GAPS_CSV = GT_DIR / "zigbee_counter_gaps.csv"
BASELINE_ROHDATEN = DATASET_ROOT / "baselines"

OUT_DIR = OUTPUT_ROOT / "analysis_new" / "baseline"
BASELINE_RUNS_CSV = OUT_DIR / "baseline_runs.csv"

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

# Kennungen des Testbeds. Sie dienen nur der Einordnung der Pakete (V1, V2)
# und erscheinen in keiner Ausgabe als Merkmal: Adressen sind
# installationsspezifisch.
CONTROLLER_MAC = "64:da:a0:41:89:d0"
CONTROLLER_IP = "192.168.4.25"
GATEWAY_IP = "192.168.4.1"
KOORDINATOR = "0x0000"          # in der Zigbee-Spezifikation festgelegt

# Pfadklassen des eth0-Verkehrs mit Beteiligung des Controllers und ihre
# Sichtbarkeit (Entscheidung A2/A3). True = in Sicht A2 enthalten; A3 enthaelt
# alle Klassen dieser Tabelle.
PFADKLASSEN = {
    "cloud_443":      True,     # TCP 443, Controller <-> externe Gegenstelle
    "dns_gateway":    True,     # UDP 53, Controller <-> Gateway
    "ntp":            True,     # UDP 123, Controller <-> externe Gegenstelle
    "lokalnetz":      True,     # ARP, DHCP, mDNS, IGMP, IPv6 des Controllers
    "lokal_api_8444": False,    # TCP 8444, Controller <-> lokaler Client
}
# Keiner Sicht zugeordnet und getrennt berichtet:
#   messrechner      Pakete ohne Beteiligung des Controllers. Der Pi sendet auf
#                    eth0 auch eigenen Verkehr (mDNS, IPv6-Router-Anfragen);
#                    das ist eine Eigenschaft des Testbeds, kein Verkehr des
#                    Smart-Home-Systems.
#   unklassifiziert  alles Uebrige. Darf nicht still in einer Klasse landen.


# =============================================================================
# SCHRITT 0: EINLESEN
# =============================================================================

@dataclass
class Aufnahme:
    """Eine Baseline-Aufnahme mit beiden Kanaelen, beschnitten auf das
    gemeinsame Gueltigkeitsfenster (das hat Stufe 2 bereits erledigt)."""
    condition: str
    run: str
    konfiguration: str
    rolle: str
    valid_from_ns: int
    valid_to_ns: int
    zigbee: pd.DataFrame
    eth: pd.DataFrame
    # Von S3 gefuellt; eine Zeile je Sonderintervall dieser Aufnahme.
    sonderintervalle: list[dict] = field(default_factory=list)

    @property
    def dauer_s(self) -> float:
        return (self.valid_to_ns - self.valid_from_ns) / 1e9

    @property
    def name(self) -> str:
        return f"{self.condition}/{self.run}"


def lade_kanal(pfad: Path) -> pd.DataFrame:
    """Eine aufbereitete Paketdatei einlesen.

    Alles zunaechst als Text: Hexfelder wie wpan_cmd ('0x04') oder Ports
    wuerden sonst als Zahlen bzw. Gleitkommazahlen interpretiert, und leere
    Felder als NaN statt als 'nicht vorhanden'. Umgewandelt werden nur die
    Spalten, mit denen gerechnet wird. Die Zeit bleibt ganzzahlig in ns (K2):
    ein float64 haette bei Epochenzeiten nur rund Mikrosekunden-Genauigkeit.
    """
    df = pd.read_csv(pfad, dtype=str, keep_default_na=False)
    df["epoch_ns"] = df["epoch_ns"].astype("int64")
    df["frame_len"] = df["frame_len"].astype(int)
    return df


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


def s2_ereignisfreiheit(aufnahmen: list[Aufnahme]) -> list[str]:
    """S2: pruefen, dass die Referenz in keiner Baseline eine Sensormeldung
    kennt.

    Keine Analyse. Die Ereignisfreiheit ist durch die Ground Truth belegt
    (Z4 in helper_zigbee_ground_truth.py); hier wird sie zugesichert, damit
    die Analyse nicht auf einer veraenderten Referenz weiterrechnet.

    Geprueft wird je Aufnahme:
        zigbee_events.csv   keine Zeile (liegt fuer alle Runs vor)
        api_events.csv      keine Zeile mit kind == sensor_report
        eval_events.csv     keine Zeile

    System- und unbekannte Meldungen der API sind keine Sensormeldungen und
    hier kein Verstoss; sie gehoeren zu S3.

    Rueckgabe wie pruefe(): Liste der Verstoesse, leer = bestanden. Ein
    Verstoss bricht den Lauf ab.
    """
    raise NotImplementedError


def abgleich_traffic_volume(aufnahmen: list[Aufnahme]) -> list[str]:
    """Paketzahlen gegen traffic_volume.csv (Analyse Teil 1) abgleichen.

    Beide Skripte lesen dieselben Dateien; stimmen die Zahlen nicht ueberein,
    liest eines davon etwas anderes ein, als es glaubt. Das ist eine
    Konsistenzpruefung, keine unabhaengige Bestaetigung.
    """
    if not TRAFFIC_VOLUME_CSV.exists():
        return ["traffic_volume.csv fehlt - Abgleich uebersprungen"]
    with TRAFFIC_VOLUME_CSV.open(encoding="utf-8", newline="") as fh:
        referenz = {(r["condition"], r["run"], r["channel"]): int(r["window_packets"])
                    for r in csv.DictReader(fh)}
    abweichungen = []
    for a in aufnahmen:
        for kanal, df in (("ZIGBEE", a.zigbee), ("ETH0", a.eth)):
            soll = referenz.get((a.condition, a.run, kanal))
            if soll != len(df):
                abweichungen.append(f"{a.name} {kanal}: hier {len(df)}, "
                                    f"traffic_volume {soll}")
    return abweichungen


# =============================================================================
# SCHRITT 0c: INVENTAR (erste Ausgabe)
# =============================================================================

def inventar(aufnahmen: list[Aufnahme]) -> list[dict]:
    """Eine Zeile je Aufnahme: was liegt vor, wie lang, wie dicht."""
    zeilen = []
    for a in aufnahmen:
        zeilen.append({
            "condition": a.condition,
            "run": a.run,
            "konfiguration": a.konfiguration,
            "rolle": a.rolle,
            "dauer_s": round(a.dauer_s, 3),
            "zigbee_frames": len(a.zigbee),
            "eth_pakete": len(a.eth),
            "zigbee_rate_per_s": round(len(a.zigbee) / a.dauer_s, 4),
            "eth_rate_per_s": round(len(a.eth) / a.dauer_s, 4),
        })
    return zeilen


def schreibe_csv(pfad: Path, zeilen: list[dict]) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    with pfad.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(zeilen[0]))
        writer.writeheader()
        writer.writerows(zeilen)


# =============================================================================
# ANALYSESCHRITTE - Platzhalter, werden gemeinsam gefuellt
# =============================================================================
# Plan und Begruendung: docs/feature_sets_event_classifier_ids_aktualisiert_v3.md
#
# Gemeinsame Regeln fuer alle Schritte:
#   - Dieselbe Signatur (Liste von Aufnahmen hinein, Tabellenzeilen heraus),
#     damit die Ereignisanalyse jeden Schritt unveraendert auf
#     Ereignisaufnahmen anwenden kann.
#   - Erst je Run rechnen, dann ueber Runs zusammenfassen. Nie ueber Pakete
#     poolen: die beiden Langzeitaufnahmen wuerden alles bestimmen.
#   - Jede Kennzahl zweimal: ueber die ganze Aufnahme und ohne
#     Sonderintervalle (Spalte umfang = alles | ohne_sonderintervalle).
#   - Jede Kennzahl hat einen Abnehmer: Thesis, Merkmal oder IDS.
#   - Adressen dienen der Beschreibung, nicht als Merkmal. Die Bedeutung von
#     Framelaengen stammt aus der Entschluesselung und ist ebenfalls nur
#     Beschreibung.


# -----------------------------------------------------------------------------
# Schritt 1: S3 Sonderintervalle
# -----------------------------------------------------------------------------

def s3_sonderintervalle(aufnahmen: list[Aufnahme]) -> list[dict]:
    """S3: Zeitbereiche markieren, die kein gewoehnlicher Ruhezustand sind.

    Markieren, nicht loeschen: die Pakete bleiben in den Daten.

    Arten und ihre Quelle:
        update_download        B-LONG; SoftwareUpdate-Meldungen in
                               api_events.csv, im Verkehr das Volumen auf 443
        client_fehlerschleife  B-LONG; Fehlerantworten im Long-Poll-Mitschnitt
                               unter dataset/, im Verkehr das veraenderte
                               Muster auf 8444
        app_sitzung            B-SESSION; Kontextmarker app_open und app_close
                               aus events.csv. Vor- und Nachlauf werden am
                               Verkehr gemessen, nicht gesetzt
        systemmeldung          API-Meldungen ohne Sensorbezug (kind
                               system_message oder unknown)
        sniffer_loss           Counter-Luecken aus zigbee_counter_gaps.csv

    Die Grenzen kommen aus der Referenz und werden am Verkehr gegengeprueft.
    Das Ergebnis wird zusaetzlich an Aufnahme.sonderintervalle gehaengt.

    Ausgabe je Intervall: condition, run, art, von_ns, bis_ns, t_rel_von_s,
    t_rel_bis_s, dauer_s, quelle, hinweis.
    Abnehmer: Negativklasse, alle Schritte ab Z1.

    Die Uebernahme in die Pipeline (Sperre oder Sampling-Regel) ist ein
    eigener Schritt in prepare/. Dieses Skript schreibt nur nach analysis_new/.
    """
    raise NotImplementedError


def ausserhalb_sonderintervalle(a: Aufnahme, df: pd.DataFrame) -> pd.Series:
    """Hilfsfunktion: Maske der Zeilen von df, die in keinem Sonderintervall
    von a liegen. Grundlage der Spalte umfang in allen Schritten."""
    raise NotImplementedError


# -----------------------------------------------------------------------------
# Schritt 2: V1, V2 Einordnen
# -----------------------------------------------------------------------------

def v1_zigbee_frames_einordnen(aufnahmen: list[Aufnahme]) -> list[dict]:
    """V1: jedem Zigbee-Frame Rahmenart und Senderrolle zuordnen.

    Ergaenzt in a.zigbee die Spalten:
        rahmenart     ack | data_request | mac_kommando | daten | beacon,
                      aus wpan_frame_type und wpan_cmd
        sender_rolle  koordinator | knoten | ohne_adresse. ACKs tragen keine
                      Adresse, ihre Richtung ist nicht beobachtbar
        knoten        Kurzadresse des Senders, nur zur Beschreibung
        gesichert     Security-Header vorhanden

    zbee_nwk_cmd_id wird nicht verwendet: die Spalte ist ohne Schluessel leer.
    Netzwerkkommandos sind fuer den Beobachter nur ueber ihre Laenge
    unterscheidbar.

    Eine unbekannte Kurzadresse oder PAN-ID ist ein Befund und wird gemeldet.
    Schreibt keine Datei.
    """
    raise NotImplementedError


def v2_eth_pfade_einordnen(aufnahmen: list[Aufnahme]) -> list[dict]:
    """V2: jedem eth0-Paket Pfadklasse, Sicht und Richtung zuordnen.

    Setzt die Entscheidung A2/A3 um. Getrennt wird nach Rolle und Dienst,
    nicht nach dem IP-Paar; die Klassen stehen in PFADKLASSEN.

    Ergaenzt in a.eth die Spalten:
        pfad      Klasse aus PFADKLASSEN, sonst messrechner oder
                  unklassifiziert
        sicht_a2  True, wenn das Paket unter A2 sichtbar ist
        sicht_a3  True fuer jedes Paket mit Beteiligung des Controllers
        richtung  vom_controller | zum_controller | ohne_controller

    TCP-Segmente ohne Nutzdaten (SYN, FIN, RST, reine Bestaetigungen) erben
    die Klasse ihrer Verbindung ueber tcp_stream. Ein RST gehoert damit immer
    zu genau einem Pfad.

    Pakete der Klasse unklassifiziert werden mit Anzahl und Beispiel gemeldet.
    Schreibt keine Datei; die Zaehlung je Klasse liefert E1.
    """
    raise NotImplementedError


def zerlege_in_bloecke(zeiten_ns: pd.Series, luecke_s: float) -> pd.Series:
    """Hilfsfunktion: Blocknummer je Paket. Eine Pause ueber luecke_s beginnt
    einen neuen Block.

    Die Schwelle wird je Kanal und Pfad aus der Verteilung der Paketabstaende
    bestimmt und mit ausgegeben, nicht stillschweigend gesetzt.
    """
    raise NotImplementedError


def fasse_ueber_runs_zusammen(zeilen: list[dict], groessen: list[str]) -> list[dict]:
    """Hilfsfunktion: aus Kennzahlen je Run die Kennzahlen je Gruppe bilden.

    Gruppe = Rolle und Konfiguration. Je Groesse Median, Minimum, Maximum und
    Zahl der Runs. Konfiguration C hat nur eine Baseline, das muss an der
    Zahl der Runs ablesbar bleiben.
    """
    raise NotImplementedError


# -----------------------------------------------------------------------------
# Schritt 3: Zigbee
# -----------------------------------------------------------------------------

def z1_zusammensetzung(aufnahmen: list[Aufnahme]) -> list[dict]:
    """Z1: woraus besteht der Zigbee-Verkehr im Ruhezustand?

    Je Run Anzahl, Anteil, Bytes und Rate je Rahmenart und Senderrolle.
    Daraus der Anteil protokollbedingter Frames (Bestaetigungen, Data
    Requests, Netzwerkkommandos).

    Abnehmer: Thesis (ersetzt den uebernommenen Wert zum Protokollanteil),
    Merkmale (Anteile der Rahmenarten).
    """
    raise NotImplementedError


def z2_knoten_und_takte(aufnahmen: list[Aufnahme]) -> list[dict]:
    """Z2: wie verhaelt sich jeder Knoten zeitlich?

    Je Run und Knoten:
        Poll-Takt           Abstaende der Data Requests: Median, Streuung
        groesste Pause      laengste Zeit ohne Frame des Knotens
        schnelle Pollfolgen Folgen kurzer Abstaende ohne Ereignis, je Stunde

    Abnehmer: T (Takte), Hard Negatives (Pollfolgen ohne Ereignis), IDS
    (laengste legitime Pause als Grenze fuer den Ausfall eines Knotens).
    """
    raise NotImplementedError


def z3_laengen(aufnahmen: list[Aufnahme]) -> list[dict]:
    """Z3: welche Framelaengen treten auf, und welche sehen wie ein Ereignis
    aus?

    Je Run Laengeninventar je Senderrolle. Fuer die Laengen, die auch
    Ereignisframes haben (52 B) oder sie begleiten (51 B), sowie fuer die
    uebrigen seltenen Laengen der Sensorknoten: Anzahl, Rate je Stunde,
    Abstaende.

    Die Zeitpunkte dieser Frames gehen an KR weiter.
    Abnehmer: Hard-Negative-Katalog, T, Thesis.
    """
    raise NotImplementedError


def z4_zaehlerkontinuitaet(aufnahmen: list[Aufnahme]) -> list[dict]:
    """Z4: wie laufen Zaehler und Sequenznummern im Normalbetrieb?

    Je Run und Quellgeraet:
        Security-Counter   Fortschritt, Luecken, Wiederholungen
        Wiederholungen     Abstand zwischen Original und Wiederholung
        MAC-Sequenznummer  Fortschritt und Spruenge

    Abnehmer: IDS (Abgrenzung Wiederholung gegen Replay, legitime Luecken),
    Thesis (ersetzt die uebernommenen Werte zum Wiederholungsabstand).
    """
    raise NotImplementedError


# -----------------------------------------------------------------------------
# Schritt 4: eth0, je Sicht
# -----------------------------------------------------------------------------

def e1_dienste_und_gegenstellen(aufnahmen: list[Aufnahme]) -> list[dict]:
    """E1: welche Pfade gibt es, und wie viel Verkehr tragen sie?

    Je Run, Pfad und Richtung: Pakete, Bytes, Raten, Zahl der Gegenstellen.
    Zusaetzlich die Summen je Sicht (A2, A3) und die Klassen messrechner und
    unklassifiziert.

    Gegenstellen werden gezaehlt, nicht benannt: keine IP-Adresse in der
    Ausgabe.
    Abnehmer: Merkmale je Sicht, Thesis, F2.
    """
    raise NotImplementedError


def e2_blockstruktur(aufnahmen: list[Aufnahme]) -> list[dict]:
    """E2: in welchen Bloecken laeuft der Verkehr je Pfad?

    Je Run und Pfad die Bloecke mit Beginn, Dauer, Paketen UND Bytes. Beide
    Groessen sind noetig: ein Takt kann nach Bytes eindeutig und nach
    Paketzahl unsichtbar sein.

    Daraus je Pfad:
        lokal_api_8444  Leerlaufzyklus des Long-Polls: Laenge, Pakete, Bytes
        cloud_443       wiederkehrende Bloecke und ihre Groessenklassen

    Abnehmer: T (Takte), KR (Leerlaufmuster als Bezug), Merkmale.
    """
    raise NotImplementedError


def e3_verbindungsverhalten(aufnahmen: list[Aufnahme]) -> list[dict]:
    """E3: wie verhalten sich die Verbindungen je Pfad?

    Je Run und Pfad, bezogen auf die Stunde: neue Verbindungen (SYN),
    Abbau (FIN), RST mit Absender, TLS-Record-Typen, TCP-Wiederholungen,
    Dauer der Verbindungen.

    Abnehmer: Merkmale je Sicht, IDS-Normalbasis, F2.
    """
    raise NotImplementedError


# -----------------------------------------------------------------------------
# Schritt 5 bis 8: Takte, Kandidaten, Koinzidenz, Konfiguration
# -----------------------------------------------------------------------------

def t_taktkatalog(aufnahmen: list[Aufnahme]) -> list[dict]:
    """T: alle periodischen Mechanismen beider Kanaele in einer Tabelle.

    Fuehrt die Takte aus Z2, Z3 und E2 zusammen. Je Mechanismus: Kanal, Pfad
    oder Knoten, Periode, Streuung, Zahl der Intervalle, Runs mit Beleg.

    Dazu die Wahrscheinlichkeit, dass ein zufaellig gelegtes Fenster den
    Mechanismus enthaelt - fuer eine Liste von Fensterlaengen als Parameter,
    nicht fuer eine feste Laenge. Das ist Entscheidungsgrundlage fuer die
    Fensterlaenge, nicht deren Folge.

    Langsame Takte sind nur in den Langzeitaufnahmen belegbar.
    Abnehmer: Hard Negatives, IDS-Regeln, Fensterentscheidung.
    """
    raise NotImplementedError


def kr_kandidatenrate(aufnahmen: list[Aufnahme]) -> list[dict]:
    """KR: wie oft schlaegt ein Kandidatengenerator ohne Ereignis an?

    In der Baseline ist jeder Kandidat ein Fehlkandidat. Je Generator, Run
    und Konfiguration: Kandidaten je Stunde.

    Generatoren je Sicht:
        A1  Frame eines Sensorknotens mit der Laenge eines Ereignisframes
        A3  Transaktion auf lokal_api_8444 ausserhalb des Leerlaufmusters
        A2  Block auf cloud_443 ausserhalb der wiederkehrenden Bloecke;
            findet sich keiner, ist das selbst ein Ergebnis

    Die Zeitpunkte der Kandidaten sind die an Frames verankerten Hard
    Negatives: gleiche Verankerung wie die Ereignisfenster.
    Abnehmer: Problem B, Negativklasse.
    """
    raise NotImplementedError


def k1_kanalkopplung(aufnahmen: list[Aufnahme]) -> list[dict]:
    """K1: wie oft folgt auf einen Zigbee-Zeitpunkt zufaellig eth0-Verkehr?

    Anker sind Zufallszeitpunkte und die Zigbee-Kandidaten aus KR. Gezaehlt
    wird, ob innerhalb einer Toleranz ein Folgeblock auf eth0 beginnt, je
    Sicht und fuer eine Liste von Toleranzen.

    Verglichen wird nur innerhalb einer Aufnahme und nahe am Anker: die Uhren
    beider Kanaele laufen auseinander. Ausgegeben wird eine Rate, kein
    Latenzwert.
    Abnehmer: Cross-Layer-Merkmale (Vergleichswert fuer die Ereignisanalyse),
    IDS-Regel zum fehlenden Folgeverkehr.
    """
    raise NotImplementedError


def f2_konfigurationstest(aufnahmen: list[Aufnahme]) -> list[dict]:
    """F2: welche Groessen verraten die Konfiguration statt des Ereignisses?

    Vergleicht die Kennzahlen je Run aus Z1 bis Z4, E1 bis E3, T und KR
    zwischen den Konfigurationen A bis D, je Sicht. B-SESSION wird getrennt
    gefuehrt.

    Zu pruefen: unter A2 sollte B wie A und D wie C aussehen, weil der lokale
    Client dort nicht sichtbar ist; der Zigbee-Verkehr sollte von der
    Konfiguration unabhaengig sein.

    Die Aussage ist beschreibend: je Konfiguration liegen ein bis vier kurze
    Aufnahmen vor. Der Vergleich auf Fensterebene folgt mit F1.
    Abnehmer: Merkmalsauswahl, Thesis (Leckage der Aufnahmebedingung).
    """
    raise NotImplementedError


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


# =============================================================================
# DURCHLAUF
# =============================================================================

# Ausfuehrungsreihenfolge: (Kuerzel, Schritt, Ausgabedatei oder None).
# Begruendung der Reihenfolge im Kopf der Datei.
SCHRITTE = [
    ("S3", s3_sonderintervalle,         "baseline_sonderintervalle.csv"),
    ("V1", v1_zigbee_frames_einordnen,  None),
    ("V2", v2_eth_pfade_einordnen,      None),
    ("Z1", z1_zusammensetzung,          "baseline_zigbee_zusammensetzung.csv"),
    ("Z2", z2_knoten_und_takte,         "baseline_zigbee_knoten.csv"),
    ("Z3", z3_laengen,                  "baseline_zigbee_laengen.csv"),
    ("Z4", z4_zaehlerkontinuitaet,      "baseline_zigbee_zaehler.csv"),
    ("E1", e1_dienste_und_gegenstellen, "baseline_eth_pfade.csv"),
    ("E2", e2_blockstruktur,            "baseline_eth_bloecke.csv"),
    ("E3", e3_verbindungsverhalten,     "baseline_eth_verbindungen.csv"),
    ("T",  t_taktkatalog,               "baseline_takte.csv"),
    ("KR", kr_kandidatenrate,           "baseline_kandidaten.csv"),
    ("K1", k1_kanalkopplung,            "baseline_koinzidenz.csv"),
    ("F2", f2_konfigurationstest,       "baseline_konfiguration.csv"),
]


def main() -> None:
    aufnahmen = lade_baselines()

    fehler = pruefe(aufnahmen)
    try:
        fehler += s2_ereignisfreiheit(aufnahmen)
    except NotImplementedError:
        print("HINWEIS: S2 (Ereignisfreiheit) ist noch nicht umgesetzt.\n")
    if fehler:
        print("ABBRUCH, Eingabe verletzt Annahmen:")
        for f in fehler:
            print(f"   {f}")
        sys.exit(1)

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

    print("\nAnalyseschritte in Ausfuehrungsreihenfolge:")
    for kuerzel, schritt, datei in SCHRITTE:
        try:
            ergebnis = schritt(aufnahmen)
        except NotImplementedError:
            print(f"   {kuerzel:<4}{schritt.__name__:<30}offen")
            continue
        if datei and ergebnis:
            schreibe_csv(OUT_DIR / datei, ergebnis)
            print(f"   {kuerzel:<4}{schritt.__name__:<30}{OUT_DIR / datei}")
        else:
            print(f"   {kuerzel:<4}{schritt.__name__:<30}fertig")


if __name__ == "__main__":
    main()
