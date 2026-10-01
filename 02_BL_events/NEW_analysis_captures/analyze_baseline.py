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
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")           # nur Dateien schreiben, kein Fenster
import matplotlib.pyplot as plt  # noqa: E402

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
ZIGBEE_RUN_GT_CSV = GT_DIR / "zigbee_run_gt.csv"
RUN_GT_CSV = GT_DIR / "run_gt.csv"
BASELINE_ROHDATEN = DATASET_ROOT / "baselines"
LONGPOLL_DATEI = "longpoll_events_baseline.jsonl"

OUT_DIR = OUTPUT_ROOT / "analysis_new" / "baseline"
BASELINE_RUNS_CSV = OUT_DIR / "baseline_runs.csv"
ZIGBEE_INVENTAR_CSV = OUT_DIR / "zigbee_inventar.csv"
ETH_INVENTAR_CSV = OUT_DIR / "eth_inventar.csv"
ZEITVERLAUF_DIR = OUT_DIR / "zeitverlauf"
ZEITVERLAUF_UEBERSICHT_CSV = ZEITVERLAUF_DIR / "zeitverlauf_uebersicht.csv"
AUFFAELLIGKEITEN_CSV = OUT_DIR / "auffaelligkeiten.csv"
KONFIGURATION_RUNS_CSV = OUT_DIR / "baseline_konfiguration_runs.csv"

# Ergebnisse der Schritte dieses Laufs, damit F2 sie vergleichen kann, ohne die
# eigenen Ausgabedateien wieder einzulesen (eine alte Datei eines frueheren
# Laufs koennte sonst unbemerkt in den Vergleich geraten). Schluessel ist das
# Kuerzel des Schritts bzw. der Name der Teiltabelle.
ERGEBNISSE: dict[str, list[dict]] = {}
POLLFOLGEN_CSV = OUT_DIR / "baseline_zigbee_pollfolgen.csv"
AUSTAUSCH_CSV = OUT_DIR / "baseline_zigbee_austausch.csv"
WIEDERHOLUNGEN_CSV = OUT_DIR / "baseline_zigbee_wiederholungen.csv"
ETH_BLOECKE_CSV = OUT_DIR / "baseline_eth_bloecke.csv"
KANDIDATEN_ZEITPUNKTE_CSV = OUT_DIR / "baseline_kandidaten_zeitpunkte.csv"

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

# Kennungen des Testbeds. Sie dienen nur der Einordnung der Pakete (U1)
# und erscheinen in keiner Ausgabe als Merkmal: Adressen sind
# installationsspezifisch.
CONTROLLER_MAC = "64:da:a0:41:89:d0"
CONTROLLER_IP = "192.168.4.25"
GATEWAY_IP = "192.168.4.1"
KOORDINATOR = "0x0000"          # in der Zigbee-Spezifikation festgelegt

# Geraete des Funknetzes, erkannt an der EUI-64 im Sicherheitsheader (dieselben
# wie in prepare/build_zigbee_ground_truth.py). Die EUI-64 ist fest mit dem
# Geraet verbunden, die Kurzadresse nicht.
ZIGBEE_GERAETE = {
    "f0:82:c0:ff:fe:25:21:17": "koordinator",
    "00:0d:6f:00:13:66:cb:e4": "bewegung",
    "18:fc:26:00:00:0e:1c:50": "kontakt",
}

# Rahmenart aus dem Frame-Typ der MAC-Schicht (IEEE 802.15.4). MAC-Kommandos
# werden weiter nach wpan_cmd getrennt, siehe u1_zigbee_einordnen.
RAHMENART = {"0x0000": "beacon", "0x0001": "daten", "0x0002": "ack",
             "0x0003": "mac_kommando"}
MAC_DATA_REQUEST = "0x04"

# Dienste des eth0-Verkehrs und ihre Sichtbarkeit (Entscheidung A2/A3).
# True = unter A2 sichtbar; A3 sieht alle Dienste dieser Tabelle. Feiner als
# noetig wird hier nicht getrennt; was genau in nicht_ip und sonstige steckt,
# steht in der Spalte protokoll.
#   tcp_443      Zentrale <-> externe Gegenstelle (Cloud)
#   dns_53       Zentrale <-> Gateway
#   ntp_123      Zentrale <-> externe Gegenstelle
#   nicht_ip     kein IPv4: ARP und IPv6. Die Extraktion liest nur IPv4-Felder,
#                deshalb hat auch IPv6 hier keine Adresse
#   sonstige     IPv4 der Zentrale ausserhalb der vier Dienste (mDNS, DHCP,
#                IGMP, ICMP, weitere Ports). Wird je Protokoll gemeldet und
#                darf nicht still in einem der vier Dienste landen
#   tcp_8444     Zentrale <-> lokaler Client, nur unter A3 sichtbar
DIENSTE_A2 = {
    "tcp_443": True, "dns_53": True, "ntp_123": True,
    "nicht_ip": True, "sonstige": True,
    "tcp_8444": False,
}
# Keiner Sicht zugeordnet und getrennt berichtet:
#   messrechner  Pakete ohne Beteiligung der Zentrale. Der Pi sendet auf eth0
#                auch eigenen Verkehr (mDNS, IPv6-Router-Anfragen); das ist
#                eine Eigenschaft des Testbeds, kein Verkehr des
#                Smart-Home-Systems.

# Zeitraster des Zeitverlaufs (U1 Teil 3), ganzzahlig in ns. Kurze Runs
# (15 min) in 10-s-Abschnitten, Langzeitaufnahmen in 60-s-Abschnitten: bei
# 24 h ergaeben 10 s ueber 8600 Punkte je Reihe, die kein Bild mehr aufloest.
BIN_KURZ_NS = 10 * 10**9
BIN_LANG_NS = 60 * 10**9

# Schwellen der Auffaelligkeitsliste (U1 Teil 4). Es sind Suchparameter, keine
# Ergebnisse: sie entscheiden nur, was aufgelistet wird, und stehen in der
# Spalte bezug jeder Zeile.
SPITZE_QUANTIL = 0.99           # Abschnitt liegt ueber diesem Quantil seiner Reihe

## warum 1h?:  der Wert liegt in der Lücke zwischen 0,5 und 2,25
SELTEN_PRO_H = 1.0              # Rahmenlaenge seltener als so oft je Stunde
STUNDE_NS = 3600 * 10**9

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
PRUEF_RAND_NS = 60 * 10**9

# Counter-Luecken (S3). True: die Luecke wird auf die Stelle eingegrenzt, an
# der die MAC-Sequenznummer des Knotens springt, sofern das eindeutig ist.
# False: immer die ganze Spanne zwischen den beiden gesicherten Frames, wie in
# prepare/build_busy_intervals.py.
LUECKE_EINGRENZEN = True
GT_ROLLE = {"motion": "bewegung", "contact_vibration": "kontakt"}

# Jede Kennzahl ab Z2 wird zweimal ausgewiesen (Spalte umfang).
UMFAENGE = ("alles", "ohne_sonderintervalle")

# Poll-Verhalten der Knoten (Z2). Suchparameter, keine Ergebnisse:
#   POLL_SCHNELL_ANTEIL  ein Pollabstand gilt als kurz, wenn er unter diesem
#                        Anteil des Takts liegt. Die Abstaende sind zweigipflig
#                        (rund 0,5 s gegen 7,5 bzw. 15 s), dazwischen liegt
#                        fast nichts; die genaue Lage der Schwelle ist deshalb
#                        unkritisch
#   FOLGE_MIN_ABSTAENDE  ab so vielen kurzen Abstaenden in Folge zaehlt es als
#                        schnelle Pollfolge. Ein oder zwei kurze Abstaende sind
#                        das doppelte Nachfragen bei anstehenden Daten
#   FOLGE_UMFELD_NS      in diesem Abstand um eine Folge werden die Datenframes
#                        des Knotens gesucht, die sie begleiten
POLL_SCHNELL_ANTEIL = 0.5
FOLGE_MIN_ABSTAENDE = 3
FOLGE_UMFELD_NS = 1 * 10**9

# Austausch zwischen Knoten und Koordinator (Z3): Datenframes, die hoechstens
# so weit auseinanderliegen, gehoeren zu einem Austausch. Gemessen liegen die
# Abstaende innerhalb eines Austauschs unter 0,6 s und zwischen zwei
# Austauschen ueber 5 s; die Schwelle liegt in der Luecke dazwischen.
AUSTAUSCH_LUECKE_NS = 2 * 10**9

# Wiederholung auf der Netzwerkschicht (Z4): dieselbe NWK-Sequenznummer
# desselben Senders gilt als Wiederholung, wenn sie hoechstens so lange
# zurueckliegt. Die Nummer hat nur 8 Bit und kehrt deshalb regelmaessig
# wieder; gemessen liegen echte Wiederholungen unter 0,5 s und die
# Wiederkehr nach einem vollen Umlauf ueber 600 s. Die Schwelle liegt in der
# Luecke dazwischen.
NWK_WDH_FENSTER_NS = 10 * 10**9

# Bloecke auf eth0 (E2). Die Pause, die zwei Bloecke trennt, wird je Dienst aus
# der Verteilung der Paketabstaende bestimmt (bestimme_luecke). Vorgegeben ist
# nur, wie die Verteilung betrachtet wird:
#   TAL_KANTEN   Klassen der Abstaende, logarithmisch, vier je Zehnerpotenz
#                von 0,1 ms bis 1000 s
#   TAL_ANTEIL   eine Klasse gilt als leer, wenn weniger als dieser Anteil
#                der Abstaende hineinfaellt
TAL_KANTEN = 10.0 ** np.arange(-4, 3.01, 0.25)
TAL_ANTEIL = 0.001

# Taktkatalog (T). Suchparameter und Betrachtungsweise, keine Ergebnisse:
#   FENSTERLAENGEN_S     fuer diese Fensterlaengen wird gemessen, wie oft ein
#                        zufaellig gelegtes Fenster einen Mechanismus enthaelt.
#                        Eine Liste, weil die Fensterlaenge noch nicht
#                        entschieden ist (D1 im Arbeitsplan); sie soll die
#                        diskutierten Laengen von wenigen Sekunden bis zu den
#                        frueheren 40 s umfassen
#   TAKT_MIN_EREIGNISSE  ab so vielen Ereignissen in einem Run kommt eine Reihe
#                        in den Katalog (drei Ereignisse = zwei Abstaende)
#   TAKT_STREUUNG_MAX    eine Reihe gilt als taktfest, wenn der Quartilsabstand
#                        ihrer Abstaende hoechstens diesen Anteil des Medians
#                        ausmacht
#   TAKT_VERB_MIN_ANTEIL die Periode wird nur dann innerhalb der Verbindung
#                        gemessen, wenn mindestens dieser Anteil der Ereignisse
#                        einen Vorgaenger in derselben Verbindung hat. Sonst
#                        truegen wenige Abstaende die Aussage fuer eine Reihe,
#                        die ueberwiegend aus Einzelbloecken je Verbindung
#                        besteht. Gemessen liegen echte Verbindungstakte bei
#                        0,9 und hoeher, die Zweifelsfaelle bei 0,67 bis 0,75
FENSTERLAENGEN_S = (2, 5, 10, 20, 40, 60)
TAKT_MIN_EREIGNISSE = 3
TAKT_STREUUNG_MAX = 0.05
TAKT_VERB_MIN_ANTEIL = 0.8

# Kandidatengenerator der Funkseite (KR): Laenge eines Ereignisframes in Byte.
# Der Wert stammt nicht aus der Baseline, sondern aus der Referenz der
# Ereignisaufnahmen: alle 388 Referenzframes des Entwicklungssatzes (ohne
# E-W-B-GEN und E-COMBI) haben 52 B, fuer jede Meldungsart. Die Ereignis-
# analyse muss ihn als Messung ausweisen; hier ist er Parameter.
KANDIDAT_LAENGEN_B = (52,)

# Kanalkopplung (K1): innerhalb dieser Zeit nach einem Anker auf der Funkseite
# muss ein Block auf eth0 beginnen, damit er als Folgeverkehr zaehlt. Eine
# Liste, weil die Toleranz noch nicht entschieden ist (D6 im Arbeitsplan nennt
# 1 bis 2 s). Die kleinste liegt ueber der Abweichung der beiden Uhren, die
# sich ueber einen Run auf 0,1 bis 0,3 s aufsummiert.
KOPPLUNG_TOLERANZEN_S = (0.5, 1, 2, 5)

# Konfigurationstest (F2): eine Kenngroesse gilt nur dann als trennend, wenn
# sich die Mediane beider Seiten um mindestens diesen Anteil unterscheiden.
# Ohne diese Grenze meldet der Vergleich der Wertebereiche auch Unterschiede,
# die nur aus dem Zaehlen entstehen: ein Block mehr oder weniger in einem
# 15-Minuten-Run aendert eine Rate von 89 Bloecken schon um 1,1 %.
F2_MIN_UNTERSCHIED = 0.05

# Robuste Blockklasse (E2): Nutzlast je Richtung in Byte. Zwei Bloecke gelten
# als dieselbe Klasse, wenn sich ihre Nutzlast in jeder Richtung um hoechstens
# so viele Byte unterscheidet. Gemessen schwankt derselbe Vorgang um 1 B
# (ein TLS-Record der Gegenstelle mit 561 oder 562 B, bzw. 5704 bis 5706 B
# Nutzlast); der naechste echte Unterschied liegt bei ueber 50 B.
NUTZLAST_TOLERANZ_B = 1

# Inhaltstypen eines TLS-Records (E3), wie sie ohne Entschluesselung im
# Record-Kopf stehen. Unter TLS 1.3 traegt fast alles nach dem Handshake den
# Typ 23, auch Alarme; die Zahlen beschreiben also den sichtbaren Kopf, nicht
# den Inhalt.
TLS_TYPEN = {"20": "tls_change_cipher_spec", "21": "tls_alert", "22": "tls_handshake",
             "23": "tls_application_data"}

# Verbindungen auf tcp_443 ausserhalb des Takts (S3). Alles Suchparameter:
#   DNS_VORLAUF_NS     so kurz vor dem SYN muss die DNS-Anfrage liegen, damit
#                      ihr Name der Verbindung zugeordnet wird (gemessen:
#                      Median 25 ms, Maximum 2,2 s)
#   AUFBAU_PAUSE_NS    die Aufbauphase einer Verbindung endet mit der ersten
#                      Pause, die laenger ist. Danach folgt bei
#                      Dauerverbindungen nur noch das Lebenszeichen alle 10 s
#   EPISODE_LUECKE_NS  Auf- und Abbauten, die naeher beieinander liegen,
#                      gehoeren zu einem Vorgang
#   KETTE_TOL_NS       endet eine Verbindung so knapp vor dem Beginn einer
#                      Takt-Verbindung, ist sie deren Vorgaengerin
DNS_VORLAUF_NS = 5 * 10**9
AUFBAU_PAUSE_NS = 5 * 10**9
EPISODE_LUECKE_NS = 30 * 10**9
KETTE_TOL_NS = 1 * 10**9

# Feste Reihenfolge und Farben der Reihen in Tabellen und Bildern, damit
# dieselbe Rolle bzw. derselbe Dienst in jedem Bild gleich aussieht. Farben
# nach Okabe und Ito (2008), fuer Farbfehlsichtigkeit unterscheidbar.
ZIGBEE_ROLLEN = ["koordinator", "bewegung", "kontakt", "unbekannt", "ack"]
DIENSTE = list(DIENSTE_A2) + ["messrechner"]
FARBEN = {
    "koordinator": "#0072B2", "bewegung": "#E69F00", "kontakt": "#009E73",
    "unbekannt": "#CC79A7", "ack": "#999999",
    "tcp_443": "#0072B2", "tcp_8444": "#D55E00", "dns_53": "#009E73",
    "ntp_123": "#CC79A7", "nicht_ip": "#E69F00", "sonstige": "#56B4E9",
    "messrechner": "#999999",
}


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
    # Von U1 gefuellt: Befunde beim Einordnen und die Tabelle des Zeitverlaufs.
    befunde: list[str] = field(default_factory=list)
    zeitverlauf: pd.DataFrame | None = None
    # Von Z3 gefuellt: eine Zeile je Austausch zwischen Knoten und Koordinator.
    austausch: pd.DataFrame | None = None
    # Von E2 gefuellt: eine Zeile je Block auf eth0.
    bloecke: pd.DataFrame | None = None
    # Von T gefuellt: die Zeilen des Taktkatalogs dieser Aufnahme.
    takte: pd.DataFrame | None = None
    # Von KR gefuellt: eine Zeile je Kandidat.
    kandidaten: pd.DataFrame | None = None
    # Von S3 gefuellt: Nummern (tcp_stream) der Verbindungen des 300-s-Takts
    # auf tcp_443, erkannt am DNS-Namen (verbindungen_ausser_takt).
    takt_verbindungen: set = field(default_factory=set)

    @property
    def rasterbreite_ns(self) -> int:
        return BIN_LANG_NS if self.rolle == "lang" else BIN_KURZ_NS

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


def abgleich_traffic_volume(aufnahmen: list[Aufnahme]) -> list[str]:
    """Paketzahlen gegen traffic_volume.csv (Analyse Teil 1) abgleichen.

    Beide Skripte lesen dieselben Dateien; stimmen die Zahlen nicht ueberein,
    liest eines davon etwas anderes ein, als es glaubt. Das ist eine
    Konsistenzpruefung, keine unabhaengige Bestaetigung.
    """
    if not TRAFFIC_VOLUME_CSV.exists():
        return ["traffic_volume.csv fehlt - Abgleich uebersprungen"]
    with TRAFFIC_VOLUME_CSV.open(encoding="utf-8", newline="") as fh:
        referenz = {(r["condition"], r["run"], r["channel"]): (int(r["window_packets"]), float(r["window_rate_per_s"]))
                    for r in csv.DictReader(fh)}
    ## check auf gleiche länge und bytes /s
    abweichungen = []
    for a in aufnahmen:
        for kanal, df in (("ZIGBEE", a.zigbee), ("ETH0", a.eth)):
            soll_len = referenz.get((a.condition, a.run, kanal))[0]
            soll_bytes = referenz.get((a.condition, a.run, kanal))[1]
            if soll_len != len(df):
                abweichungen.append(f"{a.name} {kanal}: hier {len(df)}, "
                                    f"traffic_volume {soll_len}")
            if soll_bytes != round(len(df) / a.dauer_s, 4):
                abweichungen.append(f"{a.name} {kanal}: hier {len(df)/a.dauer_s}, "
                                    f"traffic_volume {soll_bytes}")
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
# Plan und Begruendung:
#   docs/feature_sets_event_classifier_ids_aktualisiert_v3.md, Phase 1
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
# Schritt 1: U1 Ueberblick
# -----------------------------------------------------------------------------

def u1_ueberblick(aufnahmen: list[Aufnahme]) -> list[dict]:
    """U1: was liegt in jeder Baseline vor, bevor irgendetwas gedeutet wird?

    Ersetzt die frueheren Schritte Z1 (Zusammensetzung Zigbee) und E1
    (Dienste und Gegenstellen eth0). Der Ueberblick steht vor S3, weil die
    Sonderintervalle erst festgelegt werden koennen, wenn man gesehen hat,
    was in den Aufnahmen liegt. Er beschreibt deshalb die ganze Aufnahme
    und filtert nichts weg.

    Vier Teile, je Run:
        1  Zigbee-Inventar   Rolle des Senders x Rahmenart x Laenge: Anzahl,
                             Anteil, Rate; Wiederholungen getrennt
        2  eth0-Inventar     Pakete der Zentrale je Dienst: Pakete, Bytes,
                             Rate, Zahl der Gegenstellen, Richtung
        3  Zeitverlauf       Frames je Rolle und Bytes je Dienst in festen
                             Zeitabschnitten, als Tabelle und als Bild
        4  Auffaelligkeiten  Unbekanntes, Spitzen und Pausen, automatisch
                             aufgelistet

    Vor den vier Teilen ordnet U1 jeden Frame und jedes Paket ein
    (u1_zigbee_einordnen, u1_eth_einordnen). Das waren frueher die eigenen
    Schritte V1 und V2. Die ergaenzten Spalten bleiben an der Aufnahme
    haengen; alle spaeteren Schritte benutzen sie, statt selbst einzuordnen.

    Gegenstellen werden gezaehlt, nicht benannt. Die Zuordnung der Rollen
    ueber die EUI-64 dient der Beschreibung und ist kein Merkmal.

    Schreibt seine Dateien selbst nach OUT_DIR, weil es mehrere sind.
    Abnehmer: S3 (Grenzen der Sonderintervalle), Thesis (Zusammensetzung des
    Ruhezustands), Merkmale (Anteile der Rahmenarten), F2, und mit den
    ergaenzten Spalten alle Schritte ab Z2.

    Solange ein Teil noch Platzhalter ist, meldet der Durchlauf U1 als offen.
    """
    teile = [
        ("Teil 1  Zigbee-Inventar", u1_zigbee_inventar, ZIGBEE_INVENTAR_CSV),
        ("Teil 2  eth0-Inventar", u1_eth_inventar, ETH_INVENTAR_CSV),
        ("Teil 3  Zeitverlauf", u1_zeitverlauf, None),
        ("Teil 4  Auffaelligkeiten", u1_auffaelligkeiten, AUFFAELLIGKEITEN_CSV),
    ]
    offen = []
    for titel, teil, datei in teile:
        try:
            zeilen = teil(aufnahmen)
        except NotImplementedError:
            offen.append(titel)
            print(f"\n   U1 {titel}: offen")
            continue
        if datei and zeilen:
            schreibe_csv(datei, zeilen)
            print(f"\n   {datei}")
            ERGEBNISSE[datei.stem] = zeilen
    if offen:
        raise NotImplementedError(", ".join(offen))
    return []


def lerne_kurzadressen(zigbee: pd.DataFrame) -> dict[str, set[str]]:
    """Kurzadresse -> EUI-64, aus den Frames, die beides tragen.

    Die Werte sind Mengen: eine Kurzadresse mit zwei EUI-64 waere ein Befund
    (Rejoin oder Adresskonflikt) und darf nicht still ueberschrieben werden.
    """
    beides = zigbee[(zigbee["wpan_src16"] != "") & (zigbee["zbee_sec_src64"] != "")]
    return {kurz: set(gruppe) for kurz, gruppe
            in beides.groupby("wpan_src16")["zbee_sec_src64"]}


def u1_zigbee_einordnen(a: Aufnahme,
                        rueckfall: dict[str, set[str]] | None = None) -> list[str]:
    """U1, Einordnen Zigbee (frueher V1): jedem Frame Senderrolle und
    Rahmenart zuordnen.

    Ergaenzt in a.zigbee die Spalten:
        sender_rolle  koordinator | bewegung | kontakt | unbekannt | ack
        rahmenart     ack | data_request | mac_kommando | daten | beacon,
                      aus wpan_frame_type und wpan_cmd
        gesichert     Sicherheitsheader der Netzwerkschicht vorhanden.
                      wpan_security ist dafuer ungeeignet: die MAC-Schicht
                      ist in diesem Netz nie gesichert

    Die Rolle haengt am Geraet, also an der EUI-64 (zbee_sec_src64). Die
    steht aber nur in gesicherten Frames; Data Requests tragen allein die
    Kurzadresse (wpan_src16). Deshalb wird je Run aus den Frames, die beides
    tragen, die Zuordnung Kurzadresse -> EUI-64 gelernt und auf alle Frames
    der Kurzadresse angewendet. Je Run, weil die Kurzadresse beim Beitritt
    vergeben wird und sich nach einem Rejoin aendern kann.

    In einem kurzen Run kann ein Knoten nur gepollt und nie einen
    gesicherten Frame gesendet haben. Dann laesst sich seine Rolle aus diesem
    Run allein nicht bestimmen. Fuer diesen Fall gibt es rueckfall: die
    Zuordnung aus allen geladenen Aufnahmen. Sie wird nur benutzt, wenn sie
    eindeutig ist, und die Spalte rolle_quelle sagt, woher die Rolle stammt:
        run           aus diesem Run gelernt
        andere_runs   aus rueckfall uebernommen
        spezifikation Kurzadresse 0x0000 ist immer der Koordinator
        keine         nicht bestimmbar, sender_rolle = unbekannt
        (leer)        ACK

    ACKs tragen keine Adresse, ihre Richtung ist nicht beobachtbar; sie
    bekommen die Rolle ack.

    zbee_nwk_cmd_id wird nicht verwendet: die Spalte ist ohne Schluessel leer.
    Netzwerkkommandos sind fuer den Beobachter nur ueber ihre Laenge
    unterscheidbar.

    Rueckgabe: Befunde als Text, z. B. eine unbekannte Kurzadresse, eine
    Kurzadresse mit zwei EUI-64 oder eine zweite PAN-ID. Sie gehen in Teil 4
    (Auffaelligkeiten) ein.
    """
    z = a.zigbee
    befunde = []

    # Rahmenart
    rahmenart = z["wpan_frame_type"].map(RAHMENART).fillna("unbekannt")
    rahmenart = rahmenart.mask((z["wpan_frame_type"] == "0x0003")
                               & (z["wpan_cmd"] == MAC_DATA_REQUEST), "data_request")
    z["rahmenart"] = rahmenart
    for typ in sorted(set(z.loc[rahmenart == "unbekannt", "wpan_frame_type"])):
        befunde.append(f"{a.name}: unbekannter Frame-Typ {typ!r}")

    z["gesichert"] = z["zbee_sec_src64"] != ""

    # Rolle je Kurzadresse
    im_run = lerne_kurzadressen(z)
    rolle_von, quelle_von = {}, {}
    for kurz in sorted(set(z["wpan_src16"]) - {""}):
        euis, quelle = im_run.get(kurz, set()), "run"
        if not euis and rueckfall and len(rueckfall.get(kurz, ())) == 1:
            euis, quelle = rueckfall[kurz], "andere_runs"
            befunde.append(f"{a.name}: {kurz} ohne gesicherten Frame, "
                           f"Rolle aus anderen Runs uebernommen")
        if len(euis) > 1:
            befunde.append(f"{a.name}: {kurz} mit {len(euis)} EUI-64")
        rollen = {ZIGBEE_GERAETE.get(e, "unbekannt") for e in euis}
        if kurz == KOORDINATOR:
            if rollen - {"koordinator"}:
                befunde.append(f"{a.name}: {kurz} traegt eine fremde EUI-64")
            rolle_von[kurz] = "koordinator"
            quelle_von[kurz] = quelle if euis else "spezifikation"
        elif len(rollen) == 1 and rollen != {"unbekannt"}:
            rolle_von[kurz], quelle_von[kurz] = rollen.pop(), quelle
        else:
            rolle_von[kurz], quelle_von[kurz] = "unbekannt", "keine"
            befunde.append(f"{a.name}: Sender {kurz} nicht zuordenbar "
                           f"({len(euis)} EUI-64, davon bekannt: "
                           f"{len(euis & set(ZIGBEE_GERAETE))})")

    z["sender_rolle"] = z["wpan_src16"].map(rolle_von).fillna("unbekannt")
    z["rolle_quelle"] = z["wpan_src16"].map(quelle_von).fillna("keine")
    ist_ack = (z["rahmenart"] == "ack") & (z["wpan_src16"] == "")
    z.loc[ist_ack, "sender_rolle"] = "ack"
    z.loc[ist_ack, "rolle_quelle"] = ""

    ohne_adresse = int(((z["wpan_src16"] == "") & ~ist_ack).sum())
    if ohne_adresse:
        befunde.append(f"{a.name}: {ohne_adresse} Frames ohne Absender, die "
                       f"keine ACKs sind")

    # Die PAN-ID wird nicht vorgegeben: gemeldet wird, wenn es mehr als eine gibt.
    pans = sorted(set(z["wpan_dst_pan"]) - {""})
    if len(pans) > 1:
        befunde.append(f"{a.name}: {len(pans)} PAN-IDs")
    return befunde


def u1_zigbee_inventar(aufnahmen: list[Aufnahme]) -> list[dict]:
    """U1 Teil 1: welche Frames sendet wer, wie oft?

    Je Run eine Zeile je Kombination aus Senderrolle, Frame-Typ, MAC-Kommando
    und Laenge. Das ist die feinste Aufteilung, die ein Beobachter ohne
    Schluessel treffen kann; alle groeberen Sichten (nur Rolle, nur Laenge)
    lassen sich daraus summieren.

        anzahl               Frames der Kombination
        anteil               an allen Frames des Runs
        rate_pro_h           bezogen auf die Dauer des Gueltigkeitsfensters,
                             nicht auf die Spanne der Frames (wie in
                             analyze_traffic.py)
        davon_wiederholung   is_retransmission == True. Wiederholungen bleiben
                             in anzahl enthalten und werden hier nur
                             zusaetzlich ausgewiesen

    Es wird nicht ueber Runs summiert. Die Zusammenfassung auf der Konsole
    zeigt die Runs nebeneinander.
    """
    rueckfall: dict[str, set[str]] = {}
    for a in aufnahmen:
        for kurz, euis in lerne_kurzadressen(a.zigbee).items():
            rueckfall.setdefault(kurz, set()).update(euis)

    zeilen, befunde = [], []
    for a in aufnahmen:
        a.befunde += (neu := u1_zigbee_einordnen(a, rueckfall))
        befunde += neu
        z = a.zigbee
        spalten = ["sender_rolle", "rahmenart", "wpan_frame_type", "wpan_cmd",
                   "frame_len"]
        gruppen = z.groupby(spalten, sort=True).agg(
            anzahl=("frame_len", "size"),
            davon_wiederholung=("is_retransmission", lambda s: int((s == "True").sum())),
            rolle_quelle=("rolle_quelle", "first"),
        ).reset_index()
        
        for g in gruppen.itertuples(index=False):
            zeilen.append({
                "condition": a.condition,
                "run": a.run,
                "konfiguration": a.konfiguration,
                "rolle": a.rolle,
                "sender_rolle": g.sender_rolle,
                "rolle_quelle": g.rolle_quelle,
                "rahmenart": g.rahmenart,
                "wpan_frame_type": g.wpan_frame_type,
                "wpan_cmd": g.wpan_cmd,
                "frame_len": int(g.frame_len),
                "anzahl": int(g.anzahl),
                "anteil": round(g.anzahl / len(z), 6),
                "rate_pro_h": round(g.anzahl / a.dauer_s * 3600, 3),
                "davon_wiederholung": int(g.davon_wiederholung),
            })
        if sum(zl["anzahl"] for zl in zeilen
               if (zl["condition"], zl["run"]) == (a.condition, a.run)) != len(z):
            raise ValueError(f"{a.name}: Inventar zaehlt nicht alle Frames")

    drucke_zigbee_inventar(aufnahmen, zeilen, befunde)
    return zeilen


def drucke_zigbee_inventar(aufnahmen: list[Aufnahme], zeilen: list[dict],
                           befunde: list[str]) -> None:
    """Zusammenfassung von Teil 1 auf der Konsole. Rechnet nichts Neues,
    sondern summiert die Zeilen des Inventars."""
    inv = pd.DataFrame(zeilen)
    inv["aufnahme"] = inv["condition"] + "/" + inv["run"]
    reihenfolge = [a.name for a in aufnahmen]

    print("\n   U1 Teil 1  Zigbee-Inventar")
    print("\n   Anteil an allen Frames des Runs in %, je Senderrolle und Rahmenart")
    inv["spalte"] = inv["sender_rolle"] + " " + inv["rahmenart"]
    inv.loc[inv["sender_rolle"] == "ack", "spalte"] = "ack"
    anteile = (inv.pivot_table(index="aufnahme", columns="spalte", values="anteil",
                               aggfunc="sum", fill_value=0.0)
               .reindex(reihenfolge) * 100)
    wdh = inv.groupby("aufnahme")["davon_wiederholung"].sum().reindex(reihenfolge)
    anteile["Wdh."] = wdh
    print(anteile.to_string(float_format=lambda x: f"{x:.1f}",
                            formatters={"Wdh.": lambda x: f"{int(x)}"})
          .replace("\n", "\n   ").join(["   ", ""]))

    print("\n   Laengen der Datenframes je Senderrolle: Frames je Stunde")
    print("   (kurz = Median ueber die kurzen Runs und die Session-Runs, "
          "n = Runs mit Beleg)")
    daten = inv[inv["rahmenart"] == "daten"]
    je_run = (daten.pivot_table(index=["sender_rolle", "frame_len"],
                                columns="aufnahme", values="rate_pro_h",
                                aggfunc="sum", fill_value=0.0)
              .reindex(columns=reihenfolge, fill_value=0.0))
    anzahl = (daten.pivot_table(index=["sender_rolle", "frame_len"],
                                columns="aufnahme", values="anzahl",
                                aggfunc="sum", fill_value=0)
              .reindex(columns=reihenfolge, fill_value=0))
    kurze = [a.name for a in aufnahmen if a.rolle != "lang"]
    lange = [a.name for a in aufnahmen if a.rolle == "lang"]
    tabelle = pd.DataFrame({
        "kurz /h": je_run[kurze].median(axis=1),
        "n": (anzahl[kurze] > 0).sum(axis=1).astype(str) + f"/{len(kurze)}",
    })
    for name in lange:
        tabelle[f"{name} /h"] = je_run[name]
        tabelle[f"{name} n"] = anzahl[name]
    print(tabelle.to_string(float_format=lambda x: f"{x:.2f}")
          .replace("\n", "\n   ").join(["   ", ""]))

    print(f"\n   Befunde beim Einordnen: {len(befunde)}")
    for b in befunde:
        print(f"      {b}")


def u1_eth_einordnen(a: Aufnahme) -> list[str]:
    """U1, Einordnen eth0 (frueher V2): jedem Paket Dienst, Richtung, Sicht
    und Gegenstelle zuordnen.

    Setzt die Entscheidung A2/A3 um. Getrennt wird nach Dienst, nicht nach
    dem IP-Paar: DNS und der lokale Client laufen beide zwischen Zentrale und
    Gateway.

    Ergaenzt in a.eth die Spalten:
        protokoll    arp | ipv6 | tcp | udp | dns | ntp | mdns | dhcp | igmp |
                     icmp | ip_<nr>, nur zur Beschreibung
        dienst       tcp_443 | tcp_8444 | dns_53 | ntp_123 | nicht_ip |
                     sonstige | messrechner
        richtung     vom_controller | zum_controller | ohne_controller
        gegenstelle  die andere Seite: IPv4-Adresse, sonst MAC-Adresse. Nur
                     zum Zaehlen, erscheint in keiner Ausgabe
        sicht_a2     True, wenn das Paket unter A2 sichtbar ist (DIENSTE_A2)
        sicht_a3     True fuer jedes Paket mit Beteiligung der Zentrale

    Die Beteiligung der Zentrale wird an der MAC-Adresse festgemacht, nicht
    an der IP-Adresse: ARP und IPv6 haben in den extrahierten Spalten keine.

    Jedes TCP-Segment traegt seine Ports, auch SYN, FIN, RST und reine
    Bestaetigungen. Ein RST gehoert damit immer zu genau einem Dienst; eine
    Vererbung ueber tcp_stream ist nicht noetig.

    Ein ICMP-Paket zitiert den Kopf des Pakets, auf das es antwortet. tshark
    liefert dann zwei Protokollnummern ('1|6') und die Ports des zitierten
    Pakets, ebenso zwei Adresspaare. Es zaehlt als icmp unter sonstige, nicht
    zum zitierten Dienst; als Adresse gilt die aeussere, also die erste.

    Rueckgabe: Befunde als Text. Sie gehen in Teil 4 (Auffaelligkeiten) ein.
    """
    e = a.eth
    befunde = []

    vom = e["eth_src"] == CONTROLLER_MAC
    zum = e["eth_dst"] == CONTROLLER_MAC
    e["richtung"] = "ohne_controller"
    e.loc[zum, "richtung"] = "zum_controller"
    e.loc[vom, "richtung"] = "vom_controller"
    beteiligt = vom | zum

    ipv4 = e["eth_type"] == "0x0800"
    tcp = ipv4 & (e["ip_proto"] == "6")
    udp = ipv4 & (e["ip_proto"] == "17")

    def port(spalte_src: str, spalte_dst: str, nummer: str) -> pd.Series:
        return (e[spalte_src] == nummer) | (e[spalte_dst] == nummer)

    protokoll = pd.Series("ip_" + e["ip_proto"], index=e.index)
    protokoll[e["eth_type"] == "0x0806"] = "arp"
    protokoll[e["eth_type"] == "0x86dd"] = "ipv6"
    protokoll[~ipv4 & ~e["eth_type"].isin(["0x0806", "0x86dd"])] = "eth_" + e["eth_type"]
    protokoll[tcp] = "tcp"
    protokoll[udp] = "udp"
    protokoll[udp & port("udp_srcport", "udp_dstport", "53")] = "dns"
    protokoll[udp & port("udp_srcport", "udp_dstport", "123")] = "ntp"
    protokoll[udp & port("udp_srcport", "udp_dstport", "5353")] = "mdns"
    protokoll[udp & (port("udp_srcport", "udp_dstport", "67")
                     | port("udp_srcport", "udp_dstport", "68"))] = "dhcp"
    protokoll[ipv4 & (e["ip_proto"] == "2")] = "igmp"
    protokoll[ipv4 & e["ip_proto"].str.split("|").str[0].eq("1")] = "icmp"
    e["protokoll"] = protokoll

    dienst = pd.Series("sonstige", index=e.index)
    dienst[~ipv4] = "nicht_ip"
    dienst[tcp & port("tcp_srcport", "tcp_dstport", "443")] = "tcp_443"
    dienst[tcp & port("tcp_srcport", "tcp_dstport", "8444")] = "tcp_8444"
    dienst[protokoll == "dns"] = "dns_53"
    dienst[protokoll == "ntp"] = "ntp_123"
    dienst[~beteiligt] = "messrechner"
    e["dienst"] = dienst

    e["sicht_a3"] = beteiligt
    e["sicht_a2"] = beteiligt & e["dienst"].map(DIENSTE_A2).fillna(False).astype(bool)

    ip_src = e["ip_src"].str.split("|").str[0]
    ip_dst = e["ip_dst"].str.split("|").str[0]
    gegen_ip = ip_dst.where(vom, ip_src)
    gegen_mac = e["eth_dst"].where(vom, e["eth_src"])
    e["gegenstelle"] = gegen_ip.where(gegen_ip != "", gegen_mac)
    e.loc[~beteiligt, "gegenstelle"] = ""

    # Befunde: alles, was nicht zu den vier Diensten gehoert, wird benannt.
    rest = e[e["dienst"] == "sonstige"].groupby("protokoll").size()
    for name, n in rest.items():
        befunde.append(f"{a.name}: sonstige, {name}: {n} Pakete")
    beides = int((tcp & port("tcp_srcport", "tcp_dstport", "443")
                  & port("tcp_srcport", "tcp_dstport", "8444")).sum())
    if beides:
        befunde.append(f"{a.name}: {beides} Pakete zwischen Port 443 und 8444")
    fremd = int((beteiligt & ipv4 & (ip_src != CONTROLLER_IP)
                 & (ip_dst != CONTROLLER_IP)).sum())
    if fremd:
        befunde.append(f"{a.name}: {fremd} Pakete mit der MAC der Zentrale, "
                       f"aber anderer IP-Adresse")
    return befunde


def u1_eth_inventar(aufnahmen: list[Aufnahme]) -> list[dict]:
    """U1 Teil 2: welche Dienste nutzt die Zentrale, und wie viel Verkehr
    tragen sie?

    Je Run eine Zeile je Dienst, Protokoll und Richtung:

        pakete, bytes          Anzahl und Summe von frame_len
        anteil_pakete,         an allen Paketen bzw. Bytes des Runs,
        anteil_bytes           einschliesslich messrechner
        pakete_pro_h,          bezogen auf die Dauer des Gueltigkeitsfensters
        bytes_pro_h
        gegenstellen           verschiedene Gegenstellen in dieser Zeile
        gegenstellen_dienst    verschiedene Gegenstellen des Dienstes, beide
                               Richtungen zusammen

    Gegenstellen werden gezaehlt, nicht benannt: keine Adresse in der
    Ausgabe. Pakete ohne Beteiligung der Zentrale stehen als dienst
    messrechner in der Tabelle, damit die Summe je Run aufgeht; sie sind
    Verkehr des Testbeds, nicht des Smart-Home-Systems.

    Es wird nicht ueber Runs summiert.
    """
    zeilen, befunde = [], []
    for a in aufnahmen:
        a.befunde += (neu := u1_eth_einordnen(a))
        befunde += neu
        e = a.eth
        je_dienst = e.groupby("dienst")["gegenstelle"].nunique()
        gruppen = e.groupby(["dienst", "protokoll", "richtung"], sort=True).agg(
            pakete=("frame_len", "size"),
            bytes=("frame_len", "sum"),
            gegenstellen=("gegenstelle", "nunique"),
        ).reset_index()
        gesamt_bytes = int(e["frame_len"].sum())
        for g in gruppen.itertuples(index=False):
            ohne = g.dienst == "messrechner"
            zeilen.append({
                "condition": a.condition,
                "run": a.run,
                "konfiguration": a.konfiguration,
                "rolle": a.rolle,
                "dienst": g.dienst,
                "protokoll": g.protokoll,
                "richtung": g.richtung,
                "sicht_a2": bool(DIENSTE_A2.get(g.dienst, False)),
                "sicht_a3": not ohne,
                "pakete": int(g.pakete),
                "bytes": int(g.bytes),
                "anteil_pakete": round(g.pakete / len(e), 6),
                "anteil_bytes": round(g.bytes / gesamt_bytes, 6),
                "pakete_pro_h": round(g.pakete / a.dauer_s * 3600, 3),
                "bytes_pro_h": round(g.bytes / a.dauer_s * 3600, 1),
                "gegenstellen": 0 if ohne else int(g.gegenstellen),
                "gegenstellen_dienst": 0 if ohne else int(je_dienst[g.dienst]),
            })
        eigene = [zl for zl in zeilen if (zl["condition"], zl["run"]) == (a.condition, a.run)]
        if (sum(zl["pakete"] for zl in eigene) != len(e)
                or sum(zl["bytes"] for zl in eigene) != gesamt_bytes):
            raise ValueError(f"{a.name}: Inventar zaehlt nicht alle Pakete")

    drucke_eth_inventar(aufnahmen, zeilen, befunde)
    return zeilen


def drucke_eth_inventar(aufnahmen: list[Aufnahme], zeilen: list[dict],
                        befunde: list[str]) -> None:
    """Zusammenfassung von Teil 2 auf der Konsole. Rechnet nichts Neues,
    sondern summiert die Zeilen des Inventars."""
    inv = pd.DataFrame(zeilen)
    inv["aufnahme"] = inv["condition"] + "/" + inv["run"]
    reihenfolge = [a.name for a in aufnahmen]
    dienste = [d for d in list(DIENSTE_A2) + ["messrechner"]
               if d in set(inv["dienst"])]

    def tabelle(groesse: str) -> pd.DataFrame:
        return (inv.pivot_table(index="aufnahme", columns="dienst", values=groesse,
                                aggfunc="sum", fill_value=0.0)
                .reindex(index=reihenfolge, columns=dienste, fill_value=0.0))

    def drucke(t: pd.DataFrame, fmt: str) -> None:
        print(t.to_string(float_format=lambda x: format(x, fmt))
              .replace("\n", "\n   ").join(["   ", ""]))

    print("\n   U1 Teil 2  eth0-Inventar")
    print("\n   Pakete je Stunde, je Dienst")
    drucke(tabelle("pakete_pro_h"), ".0f")

    print("\n   kB je Stunde, je Dienst; A2 = Summe der unter A2 sichtbaren Dienste")
    kb = tabelle("bytes_pro_h") / 1000
    kb["A2"] = kb[[d for d in dienste if DIENSTE_A2.get(d)]].sum(axis=1)
    drucke(kb, ".1f")

    print("\n   Anteil der Richtung vom_controller an den Bytes des Dienstes in %")
    vom = (inv[inv["richtung"] == "vom_controller"]
           .pivot_table(index="aufnahme", columns="dienst", values="bytes",
                        aggfunc="sum", fill_value=0)
           .reindex(index=reihenfolge, columns=dienste, fill_value=0))
    alle = (inv.pivot_table(index="aufnahme", columns="dienst", values="bytes",
                            aggfunc="sum", fill_value=0)
            .reindex(index=reihenfolge, columns=dienste, fill_value=0))
    drucke((vom / alle.where(alle > 0) * 100).drop(columns="messrechner",
                                                   errors="ignore"), ".1f")

    print("\n   Zahl der Gegenstellen je Dienst")
    gegen = (inv.pivot_table(index="aufnahme", columns="dienst",
                             values="gegenstellen_dienst", aggfunc="max",
                             fill_value=0)
             .reindex(index=reihenfolge, columns=dienste, fill_value=0)
             .drop(columns="messrechner", errors="ignore"))
    drucke(gegen, ".0f")

    print(f"\n   Befunde beim Einordnen: {len(befunde)}")
    for b in befunde:
        print(f"      {b}")


def u1_zeitverlauf(aufnahmen: list[Aufnahme]) -> list[dict]:
    """U1 Teil 3: wie verteilt sich der Verkehr ueber die Aufnahme?

    Je Run eine Tabelle mit einer Zeile je Zeitabschnitt (BIN_KURZ_NS bzw.
    BIN_LANG_NS ab Beginn des Gueltigkeitsfensters):
        zb_<rolle>         Zigbee-Frames je Senderrolle
        eth_bytes_<dienst> eth0-Bytes je Dienst
    Der letzte Abschnitt ist meist kuerzer als die Rasterbreite; t_bis_s
    zeigt sein wahres Ende.

    Dazu ein Bild je Run (zwei Achsen, oben Zigbee, unten eth0, x in Minuten
    ab Beginn) und eine Uebersicht je Run: wo liegt das Maximum jeder
    Hauptreihe? Die Uebersicht ist keine Auffaelligkeitsliste, das macht
    Teil 4; sie sagt nur, wohin man im Bild zuerst schaut.

    Ausgabe unter ZEITVERLAUF_DIR: <condition>_<run>_zeitverlauf.csv,
    <condition>_<run>_zeitverlauf.png, zeitverlauf_uebersicht.csv.
    Abnehmer: S3 (Lage der Sonderintervalle), Teil 4, T (Takte), Thesis.
    """
    ZEITVERLAUF_DIR.mkdir(parents=True, exist_ok=True)
    uebersicht = []
    for a in aufnahmen:
        breite_ns = a.rasterbreite_ns
        tab = a.zeitverlauf = zeitverlauf_tabelle(a, breite_ns)
        pfad = ZEITVERLAUF_DIR / f"{a.condition}_{a.run}_zeitverlauf"
        tab.to_csv(pfad.with_suffix(".csv"), index=False, lineterminator="\n")
        zeichne_zeitverlauf(a, tab, breite_ns, pfad.with_suffix(".png"))

        zeile = {"condition": a.condition, "run": a.run, "bin_s": breite_ns // 10**9,
                 "bins": len(tab)}
        for name, spalte, faktor in (("zigbee", "zb_gesamt", 1),
                                     ("tcp_443_kb", "eth_bytes_tcp_443", 1e-3),
                                     ("tcp_8444_kb", "eth_bytes_tcp_8444", 1e-3)):
            i = int(tab[spalte].idxmax())
            zeile[f"{name}_median"] = round(float(tab[spalte].median()) * faktor, 2)
            zeile[f"{name}_max"] = round(float(tab.loc[i, spalte]) * faktor, 2)
            zeile[f"{name}_max_bei_min"] = round(float(tab.loc[i, "t_von_s"]) / 60, 1)
        uebersicht.append(zeile)

    schreibe_csv(ZEITVERLAUF_UEBERSICHT_CSV, uebersicht)
    drucke_zeitverlauf(uebersicht)
    return []


def zeitverlauf_tabelle(a: Aufnahme, breite_ns: int) -> pd.DataFrame:
    """Eine Zeile je Zeitabschnitt; Abschnittsnummer = (t - Beginn) // Breite,
    ganzzahlig in ns gerechnet."""
    n = -(-(a.valid_to_ns - a.valid_from_ns) // breite_ns)     # aufgerundet
    bins = range(n)
    tab = pd.DataFrame({"condition": a.condition, "run": a.run, "bin": list(bins)})
    tab["t_von_s"] = tab["bin"] * breite_ns / 1e9
    tab["t_bis_s"] = ((tab["bin"] + 1) * breite_ns).clip(upper=a.valid_to_ns
                                                          - a.valid_from_ns) / 1e9

    zb = a.zigbee
    zb_bin = (zb["epoch_ns"] - a.valid_from_ns) // breite_ns
    for rolle in ZIGBEE_ROLLEN:
        tab[f"zb_{rolle}"] = (zb_bin[zb["sender_rolle"] == rolle].value_counts()
                              .reindex(bins, fill_value=0).to_numpy())
    tab["zb_gesamt"] = tab[[f"zb_{r}" for r in ZIGBEE_ROLLEN]].sum(axis=1)

    e = a.eth
    e_bin = (e["epoch_ns"] - a.valid_from_ns) // breite_ns
    for dienst in DIENSTE:
        tab[f"eth_bytes_{dienst}"] = (e.loc[e["dienst"] == dienst, "frame_len"]
                                      .groupby(e_bin[e["dienst"] == dienst]).sum()
                                      .reindex(bins, fill_value=0).to_numpy())
    tab["eth_bytes_gesamt"] = tab[[f"eth_bytes_{d}" for d in DIENSTE]].sum(axis=1)

    if tab["zb_gesamt"].sum() != len(zb) or tab["eth_bytes_gesamt"].sum() != e["frame_len"].sum():
        raise ValueError(f"{a.name}: Zeitverlauf zaehlt nicht alles")
    return tab


def zeichne_zeitverlauf(a: Aufnahme, tab: pd.DataFrame, breite_ns: int,
                        pfad: Path) -> None:
    """Zwei Achsen uebereinander, gleiche Zeitachse. Reihen ohne Verkehr
    werden weggelassen, damit die Legende nur zeigt, was im Bild ist."""
    minuten = tab["t_von_s"] / 60
    breite_s = breite_ns // 10**9
    fig, (oben, unten) = plt.subplots(2, 1, sharex=True, figsize=(12, 6.5),
                                      constrained_layout=True)
    for ax in (oben, unten):
        ax.grid(True, color="#e0e0e0", linewidth=0.6)
        ax.set_axisbelow(True)
        for seite in ("top", "right"):
            ax.spines[seite].set_visible(False)

    for rolle in ZIGBEE_ROLLEN:
        y = tab[f"zb_{rolle}"]
        if y.sum():
            oben.plot(minuten, y, color=FARBEN[rolle], linewidth=1.2, label=rolle)
    oben.set_ylabel(f"Zigbee-Frames je {breite_s} s")
    oben.legend(loc="upper right", ncol=5, fontsize=8, frameon=False)

    for dienst in DIENSTE:
        y = tab[f"eth_bytes_{dienst}"] / 1000
        if y.sum():
            unten.plot(minuten, y, color=FARBEN[dienst], linewidth=1.2, label=dienst)
    unten.set_ylabel(f"eth0-kB je {breite_s} s")
    unten.set_xlabel("Minuten ab Beginn des Gueltigkeitsfensters")
    unten.legend(loc="upper right", ncol=7, fontsize=8, frameon=False)

    fig.suptitle(f"{a.name}   Konfiguration {a.konfiguration}, {a.rolle}, "
                 f"{a.dauer_s / 60:.0f} min", fontsize=11)
    fig.savefig(pfad, dpi=110)
    plt.close(fig)


def drucke_zeitverlauf(uebersicht: list[dict]) -> None:
    print("\n   U1 Teil 3  Zeitverlauf")
    print("\n   Median und Maximum je Abschnitt; 'bei' = Minute ab Beginn")
    print(f"   {'Aufnahme':<17}{'Bin s':>6}{'Zigbee med':>11}{'max':>6}{'bei':>8}"
          f"{'443 kB med':>12}{'max':>9}{'bei':>8}{'8444 kB med':>13}{'max':>7}{'bei':>8}")
    for z in uebersicht:
        print(f"   {z['condition'] + '/' + z['run']:<17}{z['bin_s']:>6}"
              f"{z['zigbee_median']:>11.0f}{z['zigbee_max']:>6.0f}{z['zigbee_max_bei_min']:>8.1f}"
              f"{z['tcp_443_kb_median']:>12.1f}{z['tcp_443_kb_max']:>9.1f}{z['tcp_443_kb_max_bei_min']:>8.1f}"
              f"{z['tcp_8444_kb_median']:>13.1f}{z['tcp_8444_kb_max']:>7.1f}{z['tcp_8444_kb_max_bei_min']:>8.1f}")
    print(f"\n   {ZEITVERLAUF_DIR}")


def utc(ns: int) -> str:
    """Zeitpunkt in ns als lesbare UTC-Zeit, nur fuer die Ausgabe."""
    return pd.Timestamp(int(ns), unit="ns", tz="UTC").isoformat(timespec="milliseconds")


def u1_auffaelligkeiten(aufnahmen: list[Aufnahme]) -> list[dict]:
    """U1 Teil 4: alles auflisten, was aus dem Rahmen faellt.

    Nichts wird gefiltert oder gedeutet. Die Liste sagt, wo man nachsehen
    muss; ob eine Zeile ein Sonderintervall, ein Hard Negative oder schlicht
    Normalverkehr ist, entscheiden S3 und die folgenden Schritte.

    Arten (Spalte art):
        einordnen              Befunde aus u1_zigbee_einordnen und
                               u1_eth_einordnen
        unbekannter_sender     Zigbee-Frames, deren Absender keine Rolle hat
        unbekannte_rahmenart   Zigbee-Frames ausser ACK, Data Request, Daten
        unbekannte_laenge      Kombination Rolle x Rahmenart x Laenge, die in
                               keiner Langzeitaufnahme vorkommt; je Frame
        seltene_laenge         Kombination, die in jeder Langzeitaufnahme
                               seltener als SELTEN_PRO_H vorkommt; je Frame
        sonstiger_verkehr      eth0-Pakete der Zentrale ausserhalb der vier
                               Dienste, je Protokoll und Portpaar
        gegenstelle_nur_hier   Gegenstelle, die in keiner anderen geladenen
                               Aufnahme vorkommt; gezaehlt, nicht benannt
        spitze                 Abschnitt des Zeitverlaufs ueber dem
                               SPITZE_QUANTIL seiner Reihe
        stunde_ohne_frames     volle Stunde ohne einen Frame eines Knotens

    Was "selten" und "unbekannt" heisst, wird an den Langzeitaufnahmen
    gemessen, nicht vorgegeben: nur sie sind lang genug, um langsame Takte zu
    enthalten. Ohne Langzeitaufnahme entfallen diese beiden Arten.

    Zur Quantilregel: sie meldet per Bauart rund 1 % der Abschnitte jeder
    Reihe, also auch in einer voellig unauffaelligen Aufnahme den groessten.
    In einem kurzen Run (90 Abschnitte) ist das hoechstens einer je Reihe;
    eine Phase von mehreren Minuten zeigt sie dort nur an ihrer Spitze.

    Zusaetzlich zu den Reihen des Zeitverlaufs wird die Zahl der
    Verbindungsaufbauten auf tcp_443 je Abschnitt geprueft (SYN der Zentrale):
    ein Neuaufbau der Cloud-Verbindung faellt dort auf, auch wenn er wenig
    Bytes traegt.

    Ausgabe je Zeile: condition, run, art, kanal, reihe, t_von_s, t_bis_s,
    utc_von, wert, einheit, bezug, hinweis.
    Abnehmer: S3, Z3 und KR (Zeitpunkte seltener Laengen), E3.
    """
    for a in aufnahmen:
        if "sender_rolle" not in a.zigbee or "dienst" not in a.eth:
            raise ValueError(f"{a.name}: Teil 4 braucht die Spalten aus Teil 1 und 2")
        if a.zeitverlauf is None:
            a.zeitverlauf = zeitverlauf_tabelle(a, a.rasterbreite_ns)

    zeilen = []

    def melde(a: Aufnahme, art: str, kanal: str, reihe: str, von_ns, bis_ns,
              wert, einheit: str, bezug: str = "", hinweis: str = "") -> None:
        zeilen.append({
            "condition": a.condition, "run": a.run, "art": art, "kanal": kanal,
            "reihe": reihe,
            "t_von_s": "" if von_ns is None else round((int(von_ns) - a.valid_from_ns) / 1e9, 3),
            "t_bis_s": "" if bis_ns is None else round((int(bis_ns) - a.valid_from_ns) / 1e9, 3),
            "utc_von": "" if von_ns is None else utc(von_ns),
            "wert": wert, "einheit": einheit, "bezug": bezug, "hinweis": hinweis,
        })

    # Bezug fuer seltene und unbekannte Laengen: Rate je Stunde in den
    # Langzeitaufnahmen, je Kombination das Maximum ueber diese Aufnahmen.

    ##was als „eine Sorte Frame" gilt
    kombi = ["sender_rolle", "rahmenart", "frame_len"]
    lange = [a for a in aufnahmen if a.rolle == "lang"]
    ##rate_lang merkt sich je Sorte die höhere der beiden Raten
    rate_lang: dict[tuple, float] = {}
    ##Die Schleife zählt je Langzeitaufnahme, wie oft jede Sorte vorkommt, 
    ## und rechnet das in eine Rate pro Stunde um.
    
    for a in lange:
        for schluessel, n in a.zigbee.groupby(kombi).size().items():
            rate = n / a.dauer_s * 3600
            rate_lang[schluessel] = max(rate, rate_lang.get(schluessel, 0.0))

    # In wie vielen Aufnahmen kommt eine Gegenstelle vor?
    gegen_runs: dict[tuple, int] = {}
    for a in aufnahmen:
        ##nur die Pakete mit Beteiligung der Zentrale
        e = a.eth[a.eth["sicht_a3"]]
        for paar in set(zip(e["dienst"], e["gegenstelle"])):
            gegen_runs[paar] = gegen_runs.get(paar, 0) + 1

    for a in aufnahmen:
        z, e = a.zigbee, a.eth

        for text in a.befunde:
            melde(a, "einordnen", "", "", None, None, "", "",
                  hinweis=text.split(": ", 1)[-1])

        # --- Zigbee: unbekannte Sender und Rahmenarten ---
        ## nimmt alle Zigbee-Frames, denen Teil 1 keine Rolle zuordnen konnte
        for kurz, g in z[z["sender_rolle"] == "unbekannt"].groupby("wpan_src16"):
            melde(a, "unbekannter_sender", "zigbee", "sender", g["epoch_ns"].min(),
                  g["epoch_ns"].max(), len(g), "frames",
                  hinweis=f"Kurzadresse {kurz or '(keine)'}")
        ## bekannt sind die drei Rahmenarten, aus denen der Ruhezustand besteht: ACK, Data Request, Daten
        bekannt = {"ack", "data_request", "daten"}
        for art, g in z[~z["rahmenart"].isin(bekannt)].groupby("rahmenart"):
            melde(a, "unbekannte_rahmenart", "zigbee", art, g["epoch_ns"].min(),
                  g["epoch_ns"].max(), len(g), "frames")

        # --- Zigbee: seltene und unbekannte Laengen, je Frame ---
        if lange:
            ##Für jeden Frame wird seine Sorte gebildet
            schluessel = list(zip(z["sender_rolle"], z["rahmenart"], z["frame_len"]))
            
            ##Für jeden Frame wird die Rate seiner Sorte aus der Vergleichstabelle geholt. Steht die Sorte dort nicht, 
            ## liefert .get nichts, und in der Reihe steht NaN („keine Zahl").
            rate = pd.Series([rate_lang.get(k) for k in schluessel], index=z.index,
                             dtype="float64")
            ##Auswahl der Frames, die gemeldet werden: Rate fehlt (isna) oder Rate unter 1 pro Stunde. 
            ##Alle anderen Frames werden übersprungen.
            for i in z.index[rate.isna() | (rate < SELTEN_PRO_H)]:
                rolle, rahmenart, laenge = schluessel[z.index.get_loc(i)]
                unbekannt = pd.isna(rate[i])
                ##zb BB 1 weil der 3 frames hat, die in langzeit aufnahmen selten sind, 
                ### selten: kleiner als SELTEN_PRO_H (ist hier 1x pro stunde)
                melde(a, "unbekannte_laenge" if unbekannt else "seltene_laenge",
                      "zigbee", f"{rolle} {rahmenart} {laenge} B",
                      z.at[i, "epoch_ns"], z.at[i, "epoch_ns"], int(laenge), "B",
                      bezug=("in keiner Langzeitaufnahme" if unbekannt else
                             f"{rate[i]:.2f}/h in Langzeitaufnahmen, Schwelle {SELTEN_PRO_H}/h"),
                      hinweis="Wiederholung" if z.at[i, "is_retransmission"] == "True" else "")

        # --- eth0: Verkehr der Zentrale ausserhalb der vier Dienste ---
        ##Hier werden alle Pakete der Zentrale aufgelistet, die zu keinem der vier bekannten 
        ##Dienste gehören (443, 8444, DNS, NTP), gruppiert nach Protokoll und Portpaar.
        rest = e[e["dienst"] == "sonstige"]
        ports = (rest["tcp_srcport"].where(rest["tcp_srcport"] != "", rest["udp_srcport"])
                 + ">" + rest["tcp_dstport"].where(rest["tcp_dstport"] != "", rest["udp_dstport"]))
        for (protokoll, port), g in rest.groupby([rest["protokoll"], ports]):
            melde(a, "sonstiger_verkehr", "eth0", protokoll, g["epoch_ns"].min(),
                  g["epoch_ns"].max(), len(g), "pakete",
                  hinweis=f"Ports {port}, {int(g['frame_len'].sum())} B"
                  if port != ">" else f"{int(g['frame_len'].sum())} B")

        # --- eth0: Gegenstellen, die nur diese Aufnahme kennt ---
        ##Hier wird für die aktuelle Aufnahme jede Gegenstelle gemeldet, 
        ## die in keiner anderen Aufnahme vorkommt.
        ## ob je aufnahme die ip nur einmal angerufen wird 
        eigene = e[e["sicht_a3"]]
        for (dienst, gegen), g in eigene.groupby(["dienst", "gegenstelle"]):
            ###Schlägt in der Tabelle von vorhin nach, in wie vielen Aufnahmen das Paar vorkommt.
            ##Steht dort 1, kennt nur diese Aufnahme die Gegenstelle → melden.
            if gegen_runs[(dienst, gegen)] == 1 and len(aufnahmen) > 1:
                melde(a, "gegenstelle_nur_hier", "eth0", dienst, g["epoch_ns"].min(),
                      g["epoch_ns"].max(), len(g), "pakete",
                      bezug=f"in 1 von {len(aufnahmen)} Aufnahmen",
                      hinweis=f"{int(g['frame_len'].sum())} B")

        # --- Spitzen im Zeitverlauf ---
        tab = a.zeitverlauf.copy()
        ##10 s bei kurzen Runs, 60 s bei langen.
        breite_ns = a.rasterbreite_ns
        ##Sucht die Pakete heraus, mit denen die Zentrale eine neue Verbindung 
        # zur Cloud beginnt. Drei Bedingungen zusammen, 
        # dienst tcp 443, syn, und zentrale ist absender :
        syn = e[(e["dienst"] == "tcp_443") & (e["tcp_flags"] == "0x0002")
                & (e["richtung"] == "vom_controller")]
        ###Zählt, wie viele solcher SYN-Pakete in jeden Abschnitt fallen, und hängt das als neue Spalte an.
        tab["eth_syn_tcp_443"] = ((syn["epoch_ns"] - a.valid_from_ns) // breite_ns
                                  ).value_counts().reindex(tab["bin"], fill_value=0).to_numpy()
        reihen = ([(f"zb_{r}", "zigbee", "frames") for r in ZIGBEE_ROLLEN + ["gesamt"]]
                  + [(f"eth_bytes_{d}", "eth0", "bytes") for d in DIENSTE + ["gesamt"]]
                  + [("eth_syn_tcp_443", "eth0", "syn")])
        
        ##Geht die 15 Spalten nacheinander durch, zum Beispiel erst „Zigbee-Frames des Bewegungsmelders", 
        # dann „Bytes auf 443" und so weiter.
        for spalte, kanal, einheit in reihen:
            ##Rechnet für diese Spalte die Grenze aus: den Wert, unter dem 99 % aller Abschnitte liegen. 
            # Nur das oberste 1 % liegt darüber.
            ##Ab wie vielen Punkten gehört man zum besten 1 %?" Das ist die Schwelle.
            schwelle = float(tab[spalte].quantile(SPITZE_QUANTIL))
            ## Nimmt alle Abschnitte, deren Wert über dieser Grenze liegt. 
            # r ist jeweils ein solcher Abschnitt.
            ##Übertragen: Die Schüler sind die Zeitabschnitte, die Fächer sind die Spalten, 
            # die Punkte sind Frames oder Bytes.
            for r in tab[tab[spalte] > schwelle].itertuples(index=False):
                ## bsp: 
                #Ein echtes Beispiel
                #B-B run02, Spalte „Bytes auf 443", 90 Abschnitte zu je 10 s:
                #    Wert
                #typischer Abschnitt (Median)	594 Bytes
                #Grenze (99 %)	15 168 Bytes
                #gemeldeter Abschnitt bei Minute 11,5	30 544 Bytes
                melde(a, "spitze", kanal, spalte,
                      a.valid_from_ns + r.bin * breite_ns,
                      a.valid_from_ns + int(round(r.t_bis_s * 1e9)),
                      int(getattr(r, spalte)), einheit,
                      bezug=f"q{SPITZE_QUANTIL:.2f} = {schwelle:g}, "
                            f"Median = {float(tab[spalte].median()):g}, "
                            f"Abschnitt {breite_ns // 10**9} s")

        # --- volle Stunden ohne Frame eines Knotens ---
        stunden = (a.valid_to_ns - a.valid_from_ns) // STUNDE_NS
        for rolle in ("koordinator", "bewegung", "kontakt"):
            belegt = set(((z.loc[z["sender_rolle"] == rolle, "epoch_ns"]
                           - a.valid_from_ns) // STUNDE_NS).unique())
            for h in range(int(stunden)):
                if h not in belegt:
                    melde(a, "stunde_ohne_frames", "zigbee", rolle,
                          a.valid_from_ns + h * STUNDE_NS,
                          a.valid_from_ns + (h + 1) * STUNDE_NS, 0, "frames")

    drucke_auffaelligkeiten(aufnahmen, zeilen)
    return zeilen


def drucke_auffaelligkeiten(aufnahmen: list[Aufnahme], zeilen: list[dict]) -> None:
    """Zusammenfassung von Teil 4 auf der Konsole: erst die Zahl der Zeilen je
    Art und Aufnahme, dann je Art das Wesentliche."""
    auf = pd.DataFrame(zeilen)
    auf["aufnahme"] = auf["condition"] + "/" + auf["run"]
    reihenfolge = [a.name for a in aufnahmen]

    def drucke(t: pd.DataFrame | pd.Series, **kw) -> None:
        print(t.to_string(**kw).replace("\n", "\n   ").join(["   ", ""]))

    print("\n   U1 Teil 4  Auffaelligkeiten")
    print(f"\n   Zeilen je Art und Aufnahme ({len(auf)} gesamt)")
    drucke(pd.crosstab(auf["aufnahme"], auf["art"]).reindex(reihenfolge, fill_value=0))

    volle = sum(int((a.valid_to_ns - a.valid_from_ns) // STUNDE_NS) for a in aufnahmen)
    ohne = auf[auf["art"] == "stunde_ohne_frames"]
    print(f"\n   Stunden ohne Frames eines Knotens: {len(ohne)} "
          f"(geprueft: {volle} volle Stunden je Knoten, nur in Aufnahmen ab 1 h)")

    laengen = auf[auf["art"].isin(["seltene_laenge", "unbekannte_laenge"])]
    if len(laengen):
        print("\n   Seltene und unbekannte Laengen: Frames je Aufnahme")
        drucke(pd.crosstab(laengen["reihe"], laengen["aufnahme"])
               .reindex(columns=[n for n in reihenfolge if n in set(laengen["aufnahme"])]))

    rest = auf[auf["art"].isin(["sonstiger_verkehr", "gegenstelle_nur_hier",
                                "unbekannter_sender", "unbekannte_rahmenart"])]
    if len(rest):
        print("\n   Sonstiger Verkehr, einmalige Gegenstellen, Unbekanntes")
        drucke(rest[["aufnahme", "art", "reihe", "t_von_s", "t_bis_s", "wert",
                     "einheit", "hinweis"]], index=False)

    spitzen = auf[auf["art"] == "spitze"].copy()
    print("\n   Spitzen: je Aufnahme und Reihe die Zahl der gemeldeten Abschnitte,")
    print("   der groesste Wert und wann er auftrat (nur Hauptreihen)")
    haupt = ["zb_gesamt", "zb_bewegung", "zb_kontakt", "eth_bytes_tcp_443",
             "eth_bytes_tcp_8444", "eth_syn_tcp_443"]
    spitzen = spitzen[spitzen["reihe"].isin(haupt)]
    spitzen["wert"] = spitzen["wert"].astype(int)
    oben = spitzen.loc[spitzen.groupby(["aufnahme", "reihe"])["wert"].idxmax()]
    anzahl = spitzen.groupby(["aufnahme", "reihe"]).size().rename("abschnitte")
    oben = oben.set_index(["aufnahme", "reihe"]).join(anzahl)
    oben["min"] = (oben["t_von_s"].astype(float) / 60).round(1)
    oben = oben.reindex(pd.MultiIndex.from_product([reihenfolge, haupt])).dropna(subset=["wert"])
    oben["wert"] = oben["wert"].astype(int)
    oben["abschnitte"] = oben["abschnitte"].astype(int)
    drucke(oben[["abschnitte", "wert", "einheit", "min", "utc_von", "bezug"]])


# -----------------------------------------------------------------------------
# S2 Ereignisfreiheit (laeuft als Pruefung in main(), nicht ueber SCHRITTE)
# -----------------------------------------------------------------------------

def lies_tabelle(pfad: Path) -> list[dict]:
    """Eine kleine Tabelle der Pipeline als Liste von Zeilen lesen, alles als
    Text. Fuer die Paketdaten ist lade_kanal() da."""
    with pfad.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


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


def grenze_luecke(a: Aufnahme, luecke: dict) -> list[tuple[int, int, str]]:
    """Wo in einer Counter-Luecke ging der Frame verloren?

    zigbee_counter_gaps.csv nennt die beiden gesicherten Frames, zwischen
    denen der Security-Counter springt. Gesicherte Frames eines Sensorknotens
    sind selten (der Bewegungsmelder sendet sie alle 7 bis 9 Minuten), die
    Spanne kann deshalb Minuten lang sein, obwohl nur ein Frame fehlt.

    Jeder Frame eines Knotens traegt aber auch eine MAC-Sequenznummer, die
    mit jedem Frame um eins steigt - auch mit jedem Data Request, also alle
    paar Sekunden. Springt sie in der Spanne an genau so vielen Stellen, wie
    Frames fehlen, dann liegt der Verlust zwischen den beiden Frames an der
    Sprungstelle. Das ist ohne Schluessel beobachtbar.

    Nicht eindeutig ist es, wenn mehr Sequenznummern fehlen als gesicherte
    Frames: dann ging zusaetzlich ein Data Request verloren, und welche der
    Stellen den gesicherten Frame betrifft, ist nicht zu entscheiden. In
    diesem Fall bleibt es bei der ganzen Spanne.

    Rueckgabe: Liste aus (von_ns, bis_ns, Beschreibung).
    """
    von_ns, bis_ns = int(luecke["t_vorher_ns"]), int(luecke["t_nachher_ns"])
    spanne = f"Spanne der Counter-Luecke {(bis_ns - von_ns) / 1e9:.1f} s"
    if not LUECKE_EINGRENZEN:
        return [(von_ns, bis_ns, "ganze Spanne")]

    z = a.zigbee
    k = z[(z["sender_rolle"] == GT_ROLLE.get(luecke["device_role"]))
          & (z["epoch_ns"] >= von_ns) & (z["epoch_ns"] <= bis_ns)]
    zeiten = k["epoch_ns"].to_numpy()
    spruenge = (k["wpan_seq_no"].astype(int).diff().dropna().astype(int) % 256).to_numpy()
    fehlend = int(sum(d - 1 for d in spruenge if d > 1))
    if len(k) < 2 or fehlend != int(luecke["n_fehlend"]):
        return [(von_ns, bis_ns,
                 f"ganze Spanne, weil nicht eindeutig: in der MAC-Sequenznummer "
                 f"fehlen {fehlend}")]
    return [(int(zeiten[i]), int(zeiten[i + 1]),
             f"eingegrenzt ueber die MAC-Sequenznummer; {spanne}")
            for i, d in enumerate(spruenge) if d > 1]


def verbindungen_ausser_takt(a: Aufnahme) -> list[tuple[str, int, int, str]]:
    """Vorgaenge auf tcp_443, die nicht zum regelmaessigen Takt gehoeren.

    DER TAKT. Die Zentrale baut alle rund 300 s eine Verbindung auf, tauscht
    in den ersten Sekunden rund 13 kB aus und haelt sie bis zum naechsten
    Aufbau offen. Vor jedem dieser Aufbauten fragt sie denselben Namen per DNS
    ab. Daran wird der Takt erkannt: Takt-Verbindung ist jede, deren SYN
    unmittelbar auf eine DNS-Anfrage nach dem haeufigsten Namen der Aufnahme
    folgt. Der Name wird gemessen, nicht vorgegeben. An der Dauer laesst sich
    der Takt nicht erkennen: am Anfang und Ende der Aufnahme sind die
    Verbindungen abgeschnitten, und mit TCP-Wiederholungen dauern sie laenger.

    WAS GEMELDET WIRD. Fuer jede andere Verbindung eines von drei Dingen:
        Aufbau    SYN mit Antwort. Gemeldet wird nur die Aufbauphase, vom
                  ersten Paket bis zur ersten Pause ueber AUFBAU_PAUSE_NS.
                  Die Verbindung selbst kann danach viele Stunden bestehen;
                  das ist dann wieder Ruhezustand
        Versuch   SYN ohne Antwort, mit allen Wiederholungen
        Abbau     FIN oder RST einer Verbindung, deren Aufbau nicht im
                  Mitschnitt liegt. Ausgenommen sind die Vorgaengerinnen der
                  Takt-Verbindungen (KETTE_TOL_NS)

    Auf- und Abbauten, die hoechstens EPISODE_LUECKE_NS auseinanderliegen,
    bilden einen Vorgang. Enthaelt er beides, heisst er cloud_neuaufbau,
    sonst verbindung_ausser_takt. Jeder Versuch ist ein eigenes Intervall.

    Nicht erfasst: der Abbau einer Verbindung, deren Aufbau im Mitschnitt
    liegt. Bei kurzlebigen Verbindungen ist das der normale Abschluss.

    Die DNS-Namen stehen zur Beschreibung im Hinweis; Adressen nicht.
    Rueckgabe: Liste aus (art, von_ns, bis_ns, hinweis).
    """
    e = a.eth
    dns = e[(e["dienst"] == "dns_53") & (e["richtung"] == "vom_controller")
            & (e["dns_qry_name"] != "")]
    dns_zeit, dns_name = dns["epoch_ns"].to_numpy(), dns["dns_qry_name"].to_numpy()
    taktname = dns["dns_qry_name"].value_counts().idxmax() if len(dns) else None

    x = e[e["dienst"] == "tcp_443"]
    flags = x["tcp_flags"].map(lambda f: int(f, 16) if f else 0)
    syn = ((flags & 0x12) == 0x02) & (x["richtung"] == "vom_controller")
    synack = (flags & 0x12) == 0x12
    abbau = (flags & 0x05) != 0                 # FIN oder RST

    verbindungen = []
    for nummer, g in x.groupby("tcp_stream", sort=False):
        zeiten = g["epoch_ns"].to_numpy()
        name = ""
        if syn[g.index].any():
            i = int(dns_zeit.searchsorted(zeiten[0], side="right")) - 1
            if i >= 0 and zeiten[0] - dns_zeit[i] <= DNS_VORLAUF_NS:
                name = dns_name[i]
        verbindungen.append({
            "nummer": nummer, "zeiten": zeiten, "name": name,
            "syn": bool(syn[g.index].any()), "synack": bool(synack[g.index].any()),
            "abbau_ab": int(g.loc[abbau[g.index], "epoch_ns"].min())
            if abbau[g.index].any() else None,
        })
    ist_takt = [v["syn"] and taktname is not None and v["name"] == taktname
                for v in verbindungen]
    takt_beginne = [int(v["zeiten"][0]) for v, t in zip(verbindungen, ist_takt) if t]
    a.takt_verbindungen = {v["nummer"] for v, t in zip(verbindungen, ist_takt) if t}

    ergebnis, ereignisse = [], []            # ereignisse: (von, bis, typ, name)
    for v, takt in zip(verbindungen, ist_takt):
        zeiten = v["zeiten"]
        if takt:
            continue
        if v["syn"] and not v["synack"]:
            ergebnis.append(("verbindungsversuch", int(zeiten[0]), int(zeiten[-1]),
                             f"{len(zeiten)} SYN ohne Antwort; DNS davor: "
                             f"{v['name'] or 'keine Anfrage'}"))
        elif v["syn"]:
            pausen = (zeiten[1:] - zeiten[:-1]) > AUFBAU_PAUSE_NS
            ende = zeiten[pausen.argmax()] if pausen.any() else zeiten[-1]
            ereignisse.append((int(zeiten[0]), int(ende), "aufbau",
                               v["name"] or "ohne DNS-Anfrage"))
        elif v["abbau_ab"] is not None:
            if any(abs(b - int(zeiten[-1])) <= KETTE_TOL_NS for b in takt_beginne):
                continue                     # Vorgaengerin einer Takt-Verbindung
            ereignisse.append((v["abbau_ab"], int(zeiten[-1]), "abbau", ""))

    vorgaenge: list[list[tuple]] = []
    for ereignis in sorted(ereignisse):
        if vorgaenge and ereignis[0] - max(x[1] for x in vorgaenge[-1]) <= EPISODE_LUECKE_NS:
            vorgaenge[-1].append(ereignis)
        else:
            vorgaenge.append([ereignis])
    for vorgang in vorgaenge:
        auf = [x for x in vorgang if x[2] == "aufbau"]
        ab = [x for x in vorgang if x[2] == "abbau"]
        teile = []
        if auf:
            teile.append(f"{len(auf)} Aufbau: " + ", ".join(dict.fromkeys(x[3] for x in auf)))
        if ab:
            teile.append(f"{len(ab)} Abbau")
        ergebnis.append(("cloud_neuaufbau" if auf and ab else "verbindung_ausser_takt",
                         min(x[0] for x in vorgang), max(x[1] for x in vorgang),
                         "; ".join(teile)))
    return ergebnis


def fehlerfolgen(datei: Path) -> list[dict]:
    """Zusammenhaengende Folgen von Fehlerantworten im Long-Poll-Mitschnitt.

    Jede Zeile des Mitschnitts ist eine Antwort der Zentrale mit der
    Empfangszeit des Clients. Eine Fehlerantwort traegt ein Feld 'error'.
    Eine Folge endet mit der ersten Antwort ohne Fehler.

    Die Empfangszeit steht dort als Gleitkommazahl in Sekunden; die
    Umrechnung in ns ist deshalb nur auf rund eine Mikrosekunde genau. Fuer
    die Grenze eines Sonderintervalls reicht das.
    """
    folgen, aktuell = [], None
    with datei.open(encoding="utf-8") as fh:
        for zeile in fh:
            if not zeile.strip():
                continue
            eintrag = json.loads(zeile)
            antwort = eintrag["response"]
            teile = antwort if isinstance(antwort, list) else [antwort]
            codes = {t["error"].get("code") for t in teile
                     if isinstance(t, dict) and isinstance(t.get("error"), dict)}
            if not codes:
                aktuell = None
                continue
            if aktuell is None:
                aktuell = {"zeiten": [], "codes": set()}
                folgen.append(aktuell)
            aktuell["zeiten"].append(int(round(eintrag["received_epoch"] * 1e9)))
            aktuell["codes"] |= codes
    for f in folgen:
        f["codes"] = ", ".join(str(c) for c in sorted(f["codes"], key=str))
    return folgen


def vereinige(intervalle: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Ueberlappende Intervalle zusammenlegen, damit keine Zeit doppelt
    zaehlt (eine Systemmeldung liegt z. B. im Update-Intervall)."""
    ergebnis: list[tuple[int, int]] = []
    for von, bis in sorted(intervalle):
        if ergebnis and von <= ergebnis[-1][1]:
            ergebnis[-1] = (ergebnis[-1][0], max(bis, ergebnis[-1][1]))
        else:
            ergebnis.append((von, bis))
    return ergebnis


def gegenprobe(a: Aufnahme, kanal: str, dienst: str, von_ns: int, bis_ns: int) -> dict:
    """Die Pruefreihe im Intervall, im Rand davor und danach und im Rest der
    Aufnahme, jeweils als Rate je Minute (eth0: kB, Zigbee: Frames).

    Der Rest ist die Aufnahme ohne alle Sonderintervalle, nicht nur ohne
    dieses. Ein Rand, der ueber das Gueltigkeitsfenster hinausreicht, wird
    dort abgeschnitten; bleibt nichts uebrig, ist der Wert leer.
    """
    if kanal == "eth":
        df = a.eth[a.eth["dienst"] == dienst]
        zeiten, gewicht, einheit = df["epoch_ns"], df["frame_len"] / 1000, "kB/min"
    else:
        zeiten, gewicht, einheit = a.zigbee["epoch_ns"], None, "frames/min"

    def menge(von: int, bis: int) -> float:
        maske = (zeiten >= von) & (zeiten <= bis)
        return float(maske.sum() if gewicht is None else gewicht[maske].sum())

    def rate(von: int, bis: int) -> float | str:
        von, bis = max(von, a.valid_from_ns), min(bis, a.valid_to_ns)
        return round(menge(von, bis) / (bis - von) * 60e9, 2) if bis > von else ""

    alle = vereinige([(i["von_ns"], i["bis_ns"]) for i in a.sonderintervalle])
    rest_ns = (a.valid_to_ns - a.valid_from_ns) - sum(b - v for v, b in alle)
    rest_menge = menge(a.valid_from_ns, a.valid_to_ns) - sum(menge(v, b) for v, b in alle)
    return {
        "pruef_reihe": f"{kanal} {dienst}".strip(),
        "einheit": einheit,
        "rate_innen": rate(von_ns, bis_ns),
        "rate_davor": rate(von_ns - PRUEF_RAND_NS, von_ns - 1),
        "rate_danach": rate(bis_ns + 1, bis_ns + PRUEF_RAND_NS),
        "rate_rest": round(rest_menge / rest_ns * 60e9, 2) if rest_ns > 0 else "",
    }


def ausserhalb_sonderintervalle(a: Aufnahme, df: pd.DataFrame) -> pd.Series:
    """Hilfsfunktion: Maske der Zeilen von df, die in keinem Sonderintervall
    von a liegen. Grundlage der Spalte umfang in allen Schritten. Die Grenzen
    zaehlen zum Intervall."""
    maske = pd.Series(True, index=df.index)
    for von, bis in vereinige([(i["von_ns"], i["bis_ns"]) for i in a.sonderintervalle]):
        maske &= ~((df["epoch_ns"] >= von) & (df["epoch_ns"] <= bis))
    return maske


def drucke_sonderintervalle(aufnahmen: list[Aufnahme], zeilen: list[dict],
                            ausserhalb: list[str]) -> None:
    print(f"\n   S3  Sonderintervalle: {len(zeilen)}")
    print(f"\n   Gegenprobe je Minute: innen, {PRUEF_RAND_NS // 10**9} s davor, "
          f"{PRUEF_RAND_NS // 10**9} s danach, Rest der Aufnahme")
    print(f"   {'Aufnahme':<17}{'Art':<24}{'von s':>10}{'bis s':>10}{'Dauer s':>9}"
          f"  {'Pruefreihe':<13}{'innen':>10}{'davor':>9}{'danach':>9}{'Rest':>8}  Einheit")

    def f(wert, breite: int) -> str:
        return f"{'-':>{breite}}" if wert == "" else f"{wert:>{breite}.1f}"

    for z in zeilen:
        print(f"   {z['condition'] + '/' + z['run']:<17}{z['art']:<24}"
              f"{z['t_rel_von_s']:>10.1f}{z['t_rel_bis_s']:>10.1f}{z['dauer_s']:>9.1f}"
              f"  {z['pruef_reihe']:<13}{f(z['rate_innen'], 10)}{f(z['rate_davor'], 9)}"
              f"{f(z['rate_danach'], 9)}{f(z['rate_rest'], 8)}  {z['einheit']}")

    print("\n   Markierte Zeit je Aufnahme (ueberlappende Intervalle einmal gezaehlt)")
    for a in aufnahmen:
        if not a.sonderintervalle:
            continue
        ns = sum(b - v for v, b in vereinige([(i["von_ns"], i["bis_ns"])
                                              for i in a.sonderintervalle]))
        zb = int((~ausserhalb_sonderintervalle(a, a.zigbee)).sum())
        eth = int((~ausserhalb_sonderintervalle(a, a.eth)).sum())
        print(f"      {a.name:<17}{ns / 1e9:>9.1f} s = {ns / (a.valid_to_ns - a.valid_from_ns) * 100:>5.2f} %"
              f"   darin {zb} von {len(a.zigbee)} Zigbee-Frames, {eth} von {len(a.eth)} eth0-Paketen")
    ohne = [a.name for a in aufnahmen if not a.sonderintervalle]
    print(f"      ohne Sonderintervall: {', '.join(ohne)}")
    for text in ausserhalb:
        print(f"      ganz ausserhalb des Gueltigkeitsfensters, nicht aufgenommen: {text}")


# -----------------------------------------------------------------------------
# Hilfsfunktionen fuer die Schritte ab Z2
# -----------------------------------------------------------------------------

def zerlege_in_bloecke(zeiten_ns: pd.Series, luecke_s: float | None,
                       gruppe: pd.Series | None = None) -> pd.Series:
    """Hilfsfunktion: Blocknummer je Paket. Eine Pause ueber luecke_s beginnt
    einen neuen Block.

    Mit gruppe (z. B. der Verbindung) wird je Gruppe getrennt gezaehlt: die
    Pause wird dann innerhalb der Gruppe gemessen, und die Nummer beginnt in
    jeder Gruppe bei 0. Ohne Schwelle (None) ist jede Gruppe ein Block.

    Die Schwelle wird je Kanal und Dienst aus der Verteilung der Paketabstaende
    bestimmt und mit ausgegeben, nicht stillschweigend gesetzt
    (bestimme_luecke).
    """
    if luecke_s is None:
        return pd.Series(0, index=zeiten_ns.index)
    abstand = zeiten_ns.diff() if gruppe is None else zeiten_ns.groupby(gruppe).diff()
    neu = (abstand > luecke_s * 1e9).astype("int64")
    return neu.cumsum() if gruppe is None else neu.groupby(gruppe).cumsum()


def bestimme_luecke(abstaende_je_run: list[np.ndarray]) -> tuple[float | None, str]:
    """Die Pause, die zwei Bloecke trennt, aus der Verteilung der Abstaende.

    Paketabstaende sind zweigipflig: innerhalb eines Blocks Millisekunden,
    zwischen zwei Bloecken Sekunden. Dazwischen liegt ein Tal. Gesucht wird
    die breiteste zusammenhaengende Folge leerer Klassen (TAL_KANTEN,
    TAL_ANTEIL), die auf beiden Seiten von besetzten Klassen begrenzt ist;
    die Schwelle ist ihre Mitte auf der logarithmischen Skala.

    Die Verteilung wird je Run in Anteile umgerechnet und dann ueber die Runs
    gemittelt. So bestimmen nicht die Langzeitaufnahmen allein die Schwelle,
    und alle Runs werden mit derselben Schwelle zerlegt.

    Rueckgabe: Schwelle in s (None, wenn es kein Tal gibt) und eine
    Beschreibung des Tals fuer die Ausgabe.
    """
    profile = []
    for d in abstaende_je_run:
        if len(d):
            h, _ = np.histogram(np.clip(d, TAL_KANTEN[0], TAL_KANTEN[-1] * 0.999), TAL_KANTEN)
            profile.append(h / h.sum())
    if not profile:
        return None, "keine Abstaende"
    leer = np.mean(profile, axis=0) < TAL_ANTEIL
    besetzt = np.flatnonzero(~leer)
    bestes = None                                   # (Breite, erste Klasse, letzte Klasse)
    start = None
    for i in range(besetzt[0], besetzt[-1] + 1):
        if leer[i] and start is None:
            start = i
        if not leer[i] and start is not None:
            if bestes is None or i - start > bestes[0]:
                bestes = (i - start, start, i - 1)
            start = None
    if bestes is None:
        return None, "kein Tal in der Verteilung"
    unten, oben = TAL_KANTEN[bestes[1]], TAL_KANTEN[bestes[2] + 1]
    return float(np.sqrt(unten * oben)), f"Tal von {unten:.3g} bis {oben:.3g} s"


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

def abstaende_ns(zeiten: np.ndarray, sperren: list[tuple[int, int]]
                 ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Abstaende einer Zeitreihe, ohne ueber Sonderintervalle hinwegzumessen.

    Wer Frames in Sonderintervallen einfach weglaesst, erzeugt an jeder
    Auslassung einen kuenstlich langen Abstand. Deshalb drei Rueckgaben:
        zeiten    die Zeitpunkte ausserhalb der Sperren
        abstand   Abstand jedes Zeitpunkts zum vorigen, in ns
        gueltig   False, wenn zwischen den beiden eine Sperre liegt

    Ohne Sperren sind alle Abstaende gueltig.
    """
    zeiten = np.asarray(zeiten, dtype="int64")
    abschnitt = np.zeros(len(zeiten), dtype="int64")
    if sperren:
        von = np.array([v for v, _ in sperren], dtype="int64")
        bis = np.array([b for _, b in sperren], dtype="int64")
        davor = np.searchsorted(von, zeiten, side="right") - 1     # letzte Sperre, die vor t beginnt
        innen = (davor >= 0) & (zeiten <= bis[np.clip(davor, 0, None)])
        zeiten = zeiten[~innen]
        abschnitt = np.searchsorted(von, zeiten, side="right")
    return zeiten, np.diff(zeiten), abschnitt[1:] == abschnitt[:-1]


def z2_knoten_und_takte(aufnahmen: list[Aufnahme]) -> list[dict]:
    """Z2: wie verhaelt sich jeder Knoten zeitlich?

    Je Run, Knoten und Umfang (alles | ohne_sonderintervalle):

        takt_s               Poll-Takt: Median der regulaeren Abstaende
                             zwischen zwei Data Requests. Regulaer ist ein
                             Abstand ab POLL_SCHNELL_ANTEIL des oberen
                             Quartils aller Abstaende. Das obere Quartil und
                             nicht der Median dient als Bezug, weil in einem
                             kurzen Run mit vielen Pollfolgen die kurzen
                             Abstaende in der Mehrheit sein koennen
        takt_q25_s,          Streuung der regulaeren Abstaende
        takt_q75_s
        anteil_kurz          Anteil der kurzen an allen Pollabstaenden
        kurz_median_s,       die kurzen Abstaende selbst: Median, Quartile,
        kurz_q25_s,          kleinster und groesster. "Poll-Abstand um 0,5 s"
        kurz_q75_s,          ist als Merkmal direkter als "unter der Haelfte
        kurz_min_s,          des Takts"; dafuer muss der Wert gemessen sein
        kurz_max_s
        laengster_poll_s     laengster Abstand zwischen zwei Data Requests
        groesste_pause_s     laengste Zeit ohne irgendeinen Frame des Knotens,
                             mit Zeitpunkt (groesste_pause_bei_s)
        folgen, folgen_pro_h schnelle Pollfolgen: mindestens
                             FOLGE_MIN_ABSTAENDE kurze Abstaende hintereinander
        folge_polls_median,  Zahl der Data Requests und Dauer einer Folge
        folge_dauer_median_s
        kurz_einzeln         kuerzere Haeufungen (unter FOLGE_MIN_ABSTAENDE)

    Raten beziehen sich auf die Dauer des Umfangs: beim Umfang
    ohne_sonderintervalle auf die Aufnahme abzueglich der Sonderintervalle.
    Der Koordinator sendet keine Data Requests; fuer ihn gibt es nur Frames
    und groesste Pause.

    Zusaetzlich schreibt der Schritt POLLFOLGEN_CSV: eine Zeile je schneller
    Pollfolge der ganzen Aufnahme, mit Zeitpunkt, den Laengen der Datenframes
    des Knotens in ihrem Umfeld und der Angabe, ob sie in einem
    Sonderintervall liegt. In der Baseline ist keine dieser Folgen von einem
    Ereignis ausgeloest. Dazu die Abstaende innerhalb der Folge in ms
    (abstaende_ms, in Reihenfolge) und der regulaere Abstand unmittelbar
    davor und danach: so ist ablesbar, ob alle kurzen Abstaende gleich sind
    oder der erste oder letzte abweicht, und ob der Takt nach einer Folge
    neu beginnt.

    Abnehmer: T (Takte), Hard Negatives und KR (Zeitpunkte der Pollfolgen),
    IDS (laengste legitime Pause als Grenze fuer den Ausfall eines Knotens).
    """
    zeilen, folgen_zeilen = [], []
    for a in aufnahmen:
        if "sender_rolle" not in a.zigbee:
            raise ValueError(f"{a.name}: Z2 braucht die Spalten aus U1")
        z = a.zigbee
        alle_sperren = vereinige([(i["von_ns"], i["bis_ns"]) for i in a.sonderintervalle])
        fenster_ns = a.valid_to_ns - a.valid_from_ns
        rollen = [r for r in ZIGBEE_ROLLEN if r != "ack" and (z["sender_rolle"] == r).any()]
        for rolle in rollen:
            k = z[z["sender_rolle"] == rolle]
            polls = k.loc[k["rahmenart"] == "data_request", "epoch_ns"].to_numpy()
            daten = k[k["rahmenart"] == "daten"]
            for umfang in UMFAENGE:
                sperren = alle_sperren if umfang == "ohne_sonderintervalle" else []
                dauer_s = (fenster_ns - sum(b - v for v, b in sperren)) / 1e9

                frames, pause, pause_ok = abstaende_ns(k["epoch_ns"].to_numpy(), sperren)
                zeile = {
                    "condition": a.condition, "run": a.run,
                    "konfiguration": a.konfiguration, "rolle": a.rolle,
                    "sender_rolle": rolle, "umfang": umfang,
                    "dauer_s": round(dauer_s, 3), "frames": len(frames),
                }
                if pause_ok.any():
                    i = int(np.where(pause_ok, pause, -1).argmax())
                    zeile["groesste_pause_s"] = round(pause[i] / 1e9, 3)
                    zeile["groesste_pause_bei_s"] = round((frames[i] - a.valid_from_ns) / 1e9, 1)
                else:
                    zeile["groesste_pause_s"] = zeile["groesste_pause_bei_s"] = ""

                t, d, ok = abstaende_ns(polls, sperren)
                zeile["data_requests"] = len(t)
                leer = dict.fromkeys(
                    ["takt_s", "takt_q25_s", "takt_q75_s", "anteil_kurz", "kurz_median_s",
                     "kurz_q25_s", "kurz_q75_s", "kurz_min_s", "kurz_max_s",
                     "laengster_poll_s", "folgen", "folgen_pro_h", "folge_polls_median",
                     "folge_dauer_median_s", "kurz_einzeln"], "")
                if not ok.any():
                    zeilen.append(zeile | leer)
                    continue
                d_s = d / 1e9
                schwelle_s = POLL_SCHNELL_ANTEIL * float(np.quantile(d_s[ok], 0.75))
                kurz = ok & (d_s < schwelle_s)
                regulaer = d_s[ok & ~kurz]

                # Haeufungen: aufeinanderfolgende kurze Abstaende. Ein
                # ungueltiger Abstand (Sperre dazwischen) beendet die Haeufung.
                haeufungen, start = [], None
                for j, ist_kurz in enumerate(kurz):
                    if ist_kurz and start is None:
                        start = j
                    if start is not None and (not ist_kurz or j == len(kurz) - 1):
                        ende = j if ist_kurz else j - 1         # letzter kurzer Abstand
                        haeufungen.append((start, ende + 1))    # Index erster, letzter Poll
                        start = None
                echte = [(i0, i1) for i0, i1 in haeufungen if i1 - i0 >= FOLGE_MIN_ABSTAENDE]

                zeilen.append(zeile | {
                    "takt_s": round(float(np.median(regulaer)), 3),
                    "takt_q25_s": round(float(np.quantile(regulaer, 0.25)), 3),
                    "takt_q75_s": round(float(np.quantile(regulaer, 0.75)), 3),
                    "anteil_kurz": round(float(kurz.sum() / ok.sum()), 4),
                    **({
                        "kurz_median_s": round(float(np.median(d_s[kurz])), 4),
                        "kurz_q25_s": round(float(np.quantile(d_s[kurz], 0.25)), 4),
                        "kurz_q75_s": round(float(np.quantile(d_s[kurz], 0.75)), 4),
                        "kurz_min_s": round(float(d_s[kurz].min()), 4),
                        "kurz_max_s": round(float(d_s[kurz].max()), 4),
                    } if kurz.any() else dict.fromkeys(
                        ["kurz_median_s", "kurz_q25_s", "kurz_q75_s", "kurz_min_s",
                         "kurz_max_s"], "")),
                    "laengster_poll_s": round(float(d_s[ok].max()), 3),
                    "folgen": len(echte),
                    "folgen_pro_h": round(len(echte) / dauer_s * 3600, 2),
                    "folge_polls_median": float(np.median([i1 - i0 + 1 for i0, i1 in echte]))
                    if echte else "",
                    "folge_dauer_median_s": round(float(np.median(
                        [(t[i1] - t[i0]) / 1e9 for i0, i1 in echte])), 3) if echte else "",
                    "kurz_einzeln": len(haeufungen) - len(echte),
                })

                if umfang != "alles":
                    continue
                frei = ausserhalb_sonderintervalle(a, pd.DataFrame({"epoch_ns": t}))
                for i0, i1 in echte:
                    umfeld = daten[(daten["epoch_ns"] >= t[i0] - FOLGE_UMFELD_NS)
                                   & (daten["epoch_ns"] <= t[i1] + FOLGE_UMFELD_NS)]
                    folgen_zeilen.append({
                        "condition": a.condition, "run": a.run,
                        "konfiguration": a.konfiguration, "rolle": a.rolle,
                        "sender_rolle": rolle,
                        "von_ns": int(t[i0]), "bis_ns": int(t[i1]),
                        "t_rel_s": round((t[i0] - a.valid_from_ns) / 1e9, 3),
                        "dauer_s": round((t[i1] - t[i0]) / 1e9, 3),
                        "polls": i1 - i0 + 1,
                        "abstaende_ms": "|".join(str(int(round(x * 1000)))
                                                 for x in d_s[i0:i1]),
                        "abstand_davor_s": round(float(d_s[i0 - 1]), 3)
                        if i0 > 0 and ok[i0 - 1] else "",
                        "abstand_danach_s": round(float(d_s[i1]), 3)
                        if i1 < len(d_s) and ok[i1] else "",
                        "datenframes_knoten": len(umfeld),
                        "laengen": "|".join(str(n) for n in umfeld["frame_len"]),
                        "im_sonderintervall": not bool(frei.iloc[i0] and frei.iloc[i1]),
                    })

    if folgen_zeilen:
        schreibe_csv(POLLFOLGEN_CSV, folgen_zeilen)
    drucke_knoten(aufnahmen, zeilen, folgen_zeilen)
    return zeilen


def drucke_knoten(aufnahmen: list[Aufnahme], zeilen: list[dict],
                  folgen_zeilen: list[dict]) -> None:
    """Zusammenfassung von Z2: je Knoten die Runs untereinander, dann die
    Gruppen (Rolle der Aufnahme und Konfiguration) und die Art der Folgen."""
    kn = pd.DataFrame(zeilen)
    kn["aufnahme"] = kn["condition"] + "/" + kn["run"]
    zahl = ["takt_s", "takt_q25_s", "takt_q75_s", "anteil_kurz", "laengster_poll_s",
            "groesste_pause_s", "folgen", "folgen_pro_h", "folge_polls_median",
            "folge_dauer_median_s", "kurz_median_s", "kurz_q25_s", "kurz_q75_s",
            "kurz_min_s", "kurz_max_s"]
    kn[zahl] = kn[zahl].apply(pd.to_numeric, errors="coerce")
    reihenfolge = [a.name for a in aufnahmen]

    def drucke(t: pd.DataFrame) -> None:
        print(t.to_string(float_format=lambda x: f"{x:.2f}", na_rep="-")
              .replace("\n", "\n   ").join(["   ", ""]))

    print("\n   Z2  Knoten und Takte")
    alles = kn[kn["umfang"] == "alles"].set_index(["sender_rolle", "aufnahme"])
    ohne = kn[kn["umfang"] == "ohne_sonderintervalle"].set_index(["sender_rolle", "aufnahme"])
    for rolle in [r for r in ZIGBEE_ROLLEN if r in set(kn["sender_rolle"])]:
        print(f"\n   {rolle}: je Run (Umfang alles; letzte Spalten ohne Sonderintervalle)")
        t = alles.loc[rolle].reindex(reihenfolge)[
            ["frames", "takt_s", "takt_q25_s", "takt_q75_s", "anteil_kurz",
             "groesste_pause_s", "folgen", "folgen_pro_h", "folge_polls_median",
             "folge_dauer_median_s"]].copy()
        o = ohne.loc[rolle].reindex(reihenfolge)
        t["pause_ohne"] = o["groesste_pause_s"]
        t["folgen/h_ohne"] = o["folgen_pro_h"]
        drucke(t.dropna(axis=1, how="all"))

    print("\n   Je Gruppe: Median ueber die Runs (Umfang ohne_sonderintervalle), "
          "groesste Pause als Maximum")
    gruppe = (kn[kn["umfang"] == "ohne_sonderintervalle"]
              .groupby(["sender_rolle", "rolle", "konfiguration"])
              .agg(runs=("run", "size"), takt_s=("takt_s", "median"),
                   anteil_kurz=("anteil_kurz", "median"),
                   folgen_pro_h=("folgen_pro_h", "median"),
                   groesste_pause_s=("groesste_pause_s", "max")))
    drucke(gruppe)

    print("\n   Die kurzen Pollabstaende selbst, je Run (Umfang alles), in s")
    drucke(alles.loc[[r for r in ("bewegung", "kontakt") if r in set(kn["sender_rolle"])]]
           [["kurz_min_s", "kurz_q25_s", "kurz_median_s", "kurz_q75_s", "kurz_max_s"]])

    if folgen_zeilen:
        fo = pd.DataFrame(folgen_zeilen)
        print("\n   Abstaende innerhalb der Folgen nach Stelle: Median in ms ueber alle "
              "Folgen\n   (Stelle 1 = erster Abstand; 'n' = Folgen, die so lang sind; "
              "nur die ersten 12 Stellen)")
        stellen = (fo.assign(ms=fo["abstaende_ms"].str.split("|")).explode("ms")
                   .assign(ms=lambda x: x["ms"].astype(int),
                           stelle=lambda x: x.groupby(level=0).cumcount() + 1))
        drucke(stellen[stellen["stelle"] <= 12].groupby(["sender_rolle", "stelle"])["ms"]
               .agg(n="size", min="min", median="median", max="max").astype(int)
               .unstack("stelle").stack(0, future_stack=True))
        rand = fo.assign(davor=pd.to_numeric(fo["abstand_davor_s"], errors="coerce"),
                         danach=pd.to_numeric(fo["abstand_danach_s"], errors="coerce"))
        print("\n   Regulaerer Abstand unmittelbar vor und nach einer Folge, in s")
        drucke(rand.groupby("sender_rolle")[["davor", "danach"]]
               .agg(["min", "median", "max"]))
        print(f"\n   Schnelle Pollfolgen: {len(fo)} in allen Aufnahmen, davon "
              f"{int(fo['im_sonderintervall'].sum())} in einem Sonderintervall")
        print("   Welche Datenframes des Knotens begleiten eine Folge? (Laengen, Anzahl Folgen)")
        drucke(fo.assign(laengen=fo["laengen"].replace("", "(keine)"))
               .groupby(["sender_rolle", "laengen"]).size().rename("folgen")
               .sort_values(ascending=False).groupby(level=0).head(8).sort_index().to_frame())
        print(f"\n   {POLLFOLGEN_CSV}")


def abstand_kennzahlen(zeiten: np.ndarray, sperren: list[tuple[int, int]]) -> dict:
    """Kennzahlen der Abstaende einer Zeitreihe in s: Anzahl, Median,
    Quartile, kleinster und groesster. Leer, wenn es keinen gueltigen Abstand
    gibt (siehe abstaende_ns)."""
    _, d, ok = abstaende_ns(zeiten, sperren)
    d = d[ok] / 1e9
    if len(d) == 0:
        return dict.fromkeys(["abstaende", "abstand_median_s", "abstand_q25_s",
                              "abstand_q75_s", "abstand_min_s", "abstand_max_s"], "") | {
                                  "abstaende": 0}
    return {
        "abstaende": len(d),
        "abstand_median_s": round(float(np.median(d)), 3),
        "abstand_q25_s": round(float(np.quantile(d, 0.25)), 3),
        "abstand_q75_s": round(float(np.quantile(d, 0.75)), 3),
        "abstand_min_s": round(float(d.min()), 3),
        "abstand_max_s": round(float(d.max()), 3),
    }


def z3_laengen(aufnahmen: list[Aufnahme]) -> list[dict]:
    """Z3: welche Framelaengen treten auf, wie regelmaessig, und in welcher
    Gesellschaft?

    Teil 1, Laengen. Je Run, Umfang, Sender, Ziel, Rahmenart und Laenge:
    Anzahl, Rate je Stunde, Wiederholungen und die Abstaende zwischen zwei
    Frames dieser Sorte. An den Abstaenden sieht man, ob eine Laenge einem
    Takt folgt (Quartile eng beieinander) oder unregelmaessig kommt.

    Das Ziel ist neu gegenueber U1: der Koordinator sendet dieselbe Laenge
    als Rundruf an alle und gezielt an einen Knoten, und nur das Zweite
    gehoert zu einem Austausch mit dem Knoten. Ziel und Sender sind Rollen,
    keine Adressen (Spalte ziel_rolle, hier an a.zigbee ergaenzt).

    Teil 2, Austausch. Ein Frame kommt selten allein: der Knoten sendet,
    fragt nach, der Koordinator antwortet. Alle Datenframes zwischen einem
    Knoten und dem Koordinator, die hoechstens AUSTAUSCH_LUECKE_NS
    auseinanderliegen, bilden einen Austausch; seine Signatur ist die Folge
    aus Richtung und Laenge, z. B. 'K>C:46 C>K:43 C>K:49 K>C:43' (K = Knoten,
    C = Koordinator). Data Requests und ACKs stehen nicht in der Signatur:
    ihre Zahl schwankt, und sie sind in Z2 beschrieben. Je Run, Umfang,
    Knoten und Signatur: Anzahl, Rate je Stunde, Abstaende, Dauer.

    Die Signatur ist das, was ein Beobachter ohne Schluessel von einem
    Vorgang sieht. In der Baseline ist keine von einem Ereignis ausgeloest;
    jede Signatur, die auch bei Ereignissen vorkommt, ist ein Hard Negative.

    Die einzelnen Austausche bleiben mit Zeitpunkt an Aufnahme.austausch
    haengen und gehen an KR weiter. Geschrieben werden zwei Dateien: die
    Laengen (Rueckgabe) und AUSTAUSCH_CSV.
    Abnehmer: Hard-Negative-Katalog, KR, T (Takte), Thesis, Merkmale
    (Sequenzen aus Richtung und Laenge).
    """
    zeilen, austausch_zeilen = [], []
    for a in aufnahmen:
        if "sender_rolle" not in a.zigbee:
            raise ValueError(f"{a.name}: Z3 braucht die Spalten aus U1")
        z = a.zigbee
        rolle_von = dict(z.loc[z["wpan_src16"] != "", ["wpan_src16", "sender_rolle"]]
                         .drop_duplicates().to_numpy())
        z["ziel_rolle"] = z["wpan_dst16"].map(
            lambda ziel: "" if ziel == "" else "broadcast" if ziel == "0xffff"
            else rolle_von.get(ziel, "unbekannt"))

        alle_sperren = vereinige([(i["von_ns"], i["bis_ns"]) for i in a.sonderintervalle])
        fenster_ns = a.valid_to_ns - a.valid_from_ns
        kopf = {"condition": a.condition, "run": a.run,
                "konfiguration": a.konfiguration, "rolle": a.rolle}

        # --- Austausche je Knoten finden (einmal, fuer die ganze Aufnahme) ---
        teile = []
        for knoten in [r for r in ("bewegung", "kontakt", "unbekannt")
                       if (z["sender_rolle"] == r).any()]:
            m = z[(z["rahmenart"] == "daten")
                  & ((z["sender_rolle"] == knoten)
                     | ((z["sender_rolle"] == "koordinator") & (z["ziel_rolle"] == knoten)))]
            if m.empty:
                continue
            nummer = (m["epoch_ns"].diff() > AUSTAUSCH_LUECKE_NS).cumsum()
            marke = (np.where(m["sender_rolle"] == knoten, "K>C:", "C>K:")
                     + m["frame_len"].astype(str))
            g = pd.DataFrame({"nummer": nummer, "marke": marke, "t": m["epoch_ns"],
                              "vom_knoten": m["sender_rolle"] == knoten}).groupby("nummer")
            teile.append(pd.DataFrame({
                "knoten": knoten,
                "von_ns": g["t"].min(), "bis_ns": g["t"].max(),
                "signatur": g["marke"].agg(" ".join),
                "frames_knoten": g["vom_knoten"].sum(),
            }))
        a.austausch = (pd.concat(teile, ignore_index=True) if teile else
                       pd.DataFrame(columns=["knoten", "von_ns", "bis_ns", "signatur",
                                             "frames_knoten"]))
        frei = ausserhalb_sonderintervalle(
            a, a.austausch.rename(columns={"von_ns": "epoch_ns"}))
        a.austausch["im_sonderintervall"] = ~frei.to_numpy()

        for umfang in UMFAENGE:
            sperren = alle_sperren if umfang == "ohne_sonderintervalle" else []
            dauer_s = (fenster_ns - sum(b - v for v, b in sperren)) / 1e9

            # --- Teil 1: Laengen ---
            zz = z[ausserhalb_sonderintervalle(a, z)] if sperren else z
            for schluessel, g in zz.groupby(["sender_rolle", "ziel_rolle", "rahmenart",
                                             "frame_len"], sort=True):
                zeilen.append(kopf | {
                    "umfang": umfang, "sender_rolle": schluessel[0],
                    "ziel_rolle": schluessel[1], "rahmenart": schluessel[2],
                    "frame_len": int(schluessel[3]), "anzahl": len(g),
                    "rate_pro_h": round(len(g) / dauer_s * 3600, 3),
                    "davon_wiederholung": int((g["is_retransmission"] == "True").sum()),
                } | abstand_kennzahlen(g["epoch_ns"].to_numpy(), sperren))

            # --- Teil 2: Austausch ---
            au = a.austausch[~a.austausch["im_sonderintervall"]] if sperren else a.austausch
            for (knoten, signatur), g in au.groupby(["knoten", "signatur"], sort=True):
                austausch_zeilen.append(kopf | {
                    "umfang": umfang, "knoten": knoten, "signatur": signatur,
                    "frames": len(signatur.split()),
                    "anzahl": len(g),
                    "rate_pro_h": round(len(g) / dauer_s * 3600, 3),
                    "dauer_median_s": round(float(((g["bis_ns"] - g["von_ns"]) / 1e9).median()), 3),
                } | abstand_kennzahlen(g["von_ns"].to_numpy(), sperren))

    if austausch_zeilen:
        schreibe_csv(AUSTAUSCH_CSV, austausch_zeilen)
    drucke_laengen(aufnahmen, zeilen, austausch_zeilen)
    return zeilen


def drucke_laengen(aufnahmen: list[Aufnahme], zeilen: list[dict],
                   austausch_zeilen: list[dict]) -> None:
    """Zusammenfassung von Z3. Seltene Sorten sind nur in den
    Langzeitaufnahmen belastbar; die kurzen Runs stehen als Zahl der Runs mit
    Beleg und als Median der Rate daneben."""
    def drucke(t: pd.DataFrame) -> None:
        print(t.to_string(float_format=lambda x: f"{x:.2f}", na_rep="-")
              .replace("\n", "\n   ").join(["   ", ""]))

    lange = [a.name for a in aufnahmen if a.rolle == "lang"]
    kurze = [a.name for a in aufnahmen if a.rolle != "lang"]

    def uebersicht(df: pd.DataFrame, schluessel: list[str]) -> pd.DataFrame:
        df = df[df["umfang"] == "ohne_sonderintervalle"].copy()
        df["aufnahme"] = df["condition"] + "/" + df["run"]
        for spalte in ("abstand_median_s", "abstand_q25_s", "abstand_q75_s"):
            df[spalte] = pd.to_numeric(df[spalte], errors="coerce")
        rate = (df.pivot_table(index=schluessel, columns="aufnahme", values="rate_pro_h",
                               aggfunc="sum", fill_value=0.0)
                .reindex(columns=kurze + lange, fill_value=0.0))
        t = pd.DataFrame({
            "kurz /h": rate[kurze].median(axis=1),
            "n": (rate[kurze] > 0).sum(axis=1).astype(str) + f"/{len(kurze)}",
        })
        for name in lange:
            d = df[df["aufnahme"] == name].set_index(schluessel)
            kurzname = name.split("/")[0]
            t[f"{kurzname} n"] = d["anzahl"].reindex(t.index).fillna(0).astype(int)
            t[f"{kurzname} /h"] = rate[name]
            t[f"{kurzname} Abstand s"] = d["abstand_median_s"].reindex(t.index)
            t[f"{kurzname} q25-q75"] = (
                d["abstand_q25_s"].reindex(t.index).map(lambda x: f"{x:.0f}", na_action="ignore")
                + "-" + d["abstand_q75_s"].reindex(t.index).map(lambda x: f"{x:.0f}",
                                                                na_action="ignore"))
        return t

    print("\n   Z3  Laengen (Umfang ohne_sonderintervalle)")
    la = pd.DataFrame(zeilen)
    print("\n   Datenframes je Sender, Ziel und Laenge: Rate und Abstand zwischen zwei "
          "Frames der Sorte")
    drucke(uebersicht(la[la["rahmenart"] == "daten"],
                      ["sender_rolle", "ziel_rolle", "frame_len"]))

    if austausch_zeilen:
        au = pd.DataFrame(austausch_zeilen)
        alle = au[au["umfang"] == "alles"].copy()
        alle["aufnahme"] = alle["condition"] + "/" + alle["run"]
        alle["abstand_median_s"] = pd.to_numeric(alle["abstand_median_s"], errors="coerce")
        t = alle.groupby(["knoten", "signatur"]).agg(runs=("run", "size"),
                                                     anzahl=("anzahl", "sum"))
        for name in lange:
            d = alle[alle["aufnahme"] == name].set_index(["knoten", "signatur"])
            kurzname = name.split("/")[0]
            t[f"{kurzname} n"] = d["anzahl"].reindex(t.index).fillna(0).astype(int)
            t[f"{kurzname} Abstand s"] = d["abstand_median_s"].reindex(t.index)
        t = t.sort_values(["knoten", "anzahl"], ascending=[True, False])
        haeufig = t[t["anzahl"] >= 3]
        print("\n   Austausch je Knoten (Umfang alles): Signatur (K = Knoten, "
              "C = Koordinator),\n   Runs mit Beleg, Anzahl in allen Aufnahmen, je "
              "Langzeitaufnahme Anzahl und Abstand.\n   Nur Signaturen, die mindestens "
              "dreimal vorkommen.")
        drucke(haeufig)
        rest = t[t["anzahl"] < 3].groupby("knoten")["anzahl"].agg(["size", "sum"])
        for knoten, r in rest.iterrows():
            print(f"   {knoten}: dazu {r['size']} seltene Signaturen mit zusammen "
                  f"{r['sum']} Austauschen")
        print(f"\n   {int(t['anzahl'].sum())} Austausche, {len(t)} verschiedene Signaturen")
        print(f"   {AUSTAUSCH_CSV}")


def z4_zaehlerkontinuitaet(aufnahmen: list[Aufnahme]) -> list[dict]:
    """Z4: wie laufen Zaehler und Sequenznummern im Normalbetrieb?

    Drei Zaehler sind ohne Schluessel lesbar, und jeder zaehlt etwas anderes:
        security_counter  je Geraet, steigt mit jedem gesicherten Frame um
                          eins und laeuft nicht um
        mac_sequenz       je Sender, steigt mit jedem Frame um eins, auch mit
                          jedem Data Request; 8 Bit, laeuft also um
        nwk_sequenz       je Sender, steigt mit jedem neuen Frame der
                          Netzwerkschicht; 8 Bit

    DIE NWK-SEQUENZ IST FUER DAS IDS UNGEEIGNET (Pruefung 01.10.2026). In der
    Reihenfolge, in der die Frames in der Luft erscheinen, laeuft sie beim
    Koordinator scheinbar rueckwaerts und springt. Das ist kein Verhalten des
    Zaehlers, sondern der Reihenfolge:
        - Rundrufe werden mehrfach gesendet, und dazwischen liegen schon
          neuere Frames (n, n+1, wieder n).
        - Frames an einen schlafenden Knoten bekommen ihre Nummer, wenn sie
          entstehen, und werden erst gesendet, wenn der Knoten nachfragt.
          Rundrufe mit hoeheren Nummern sind dann schon vorbei.
    Der Beleg steht in zwei zusaetzlichen Zeilen der Tabelle: nwk_rundruf
    und nwk_gezielt zaehlen nur die Erstsendungen, getrennt nach Ziel. Dort
    gibt es keinen Rueckwaertsschritt. Die Spruenge nach vorn bleiben, weil
    die jeweils andere Sorte Nummern verbraucht; sie sind kein Verlust.
    Fuer das IDS bringt die NWK-Sequenz nichts, was der Security-Counter
    nicht besser kann: der laeuft nicht um, braucht keine Trennung nach Ziel
    und zaehlt bei jeder Sendung weiter. Die Zeile nwk_sequenz bleibt als
    Beschreibung stehen; schritt_groesser, fehlend und rueckwaerts sind dort
    nicht als Verlust oder Fehler zu lesen.

    Teil 1, Fortschritt. Je Run, Umfang, Sender und Zaehler die Schritte von
    einem Frame zum naechsten:
        schritt_0         derselbe Wert noch einmal
        schritt_1         der Normalfall
        schritt_groesser  Sprung nach vorn; fehlend = uebersprungene Werte
        rueckwaerts       kleinerer Wert als davor. Bei den 8-Bit-Zaehlern
                          gilt ein Schritt ab 128 als rueckwaerts
    Ein Sprung im Security-Counter oder in der MAC-Sequenz heisst, dass der
    Sniffer einen Frame nicht empfangen hat; es ist kein Verhalten des
    Geraets.

    Teil 2, Wiederholungen. Zwei Arten, die man auseinanderhalten muss:
        mac_wiederholung  dieselbe MAC-Sequenznummer wie der vorige Frame des
                          Senders: der Frame wurde nicht bestaetigt und noch
                          einmal gesendet. Security-Counter und NWK-Sequenz
                          sind dabei ebenfalls gleich
        nwk_wiederholung  dieselbe NWK-Sequenznummer wie ein Frame desselben
                          Senders in den letzten NWK_WDH_FENSTER_NS, aber
                          eine neue MAC-Sequenznummer: die Netzwerkschicht
                          sendet einen Rundruf mehrfach. Der Security-Counter
                          zaehlt dabei weiter
    Je Art: Anzahl, Rate, Abstand zum Original und die laengste Kette.

    Fuer das IDS ist der Abstand die entscheidende Groesse: eine legitime
    Wiederholung kommt nach Millisekunden bzw. Zehntelsekunden. Ein bekannter
    Security-Counter nach laengerer Zeit kommt im Normalbetrieb nicht vor.

    Die Pipeline markiert Wiederholungen ueber den Security-Counter
    (is_retransmission). Das erfasst nur gesicherte Frames; wiederholte Data
    Requests tragen keinen Counter. Die Zahl wird zum Abgleich mitgefuehrt.

    Geschrieben werden zwei Dateien: der Fortschritt (Rueckgabe) und
    WIEDERHOLUNGEN_CSV.
    Abnehmer: IDS (Abgrenzung Wiederholung gegen Replay, legitime Luecken),
    Thesis (ersetzt die uebernommenen Werte zum Wiederholungsabstand).
    """
    zeilen, wdh_zeilen = [], []
    for a in aufnahmen:
        if "sender_rolle" not in a.zigbee:
            raise ValueError(f"{a.name}: Z4 braucht die Spalten aus U1")
        z = a.zigbee
        alle_sperren = vereinige([(i["von_ns"], i["bis_ns"]) for i in a.sonderintervalle])
        fenster_ns = a.valid_to_ns - a.valid_from_ns
        kopf = {"condition": a.condition, "run": a.run,
                "konfiguration": a.konfiguration, "rolle": a.rolle}

        for rolle in [r for r in ZIGBEE_ROLLEN if r != "ack" and (z["sender_rolle"] == r).any()]:
            sender = z[z["sender_rolle"] == rolle]

            # NWK-Wiederholungen einmal fuer die ganze Aufnahme bestimmen: je
            # Frame der Abstand zum letzten Frame mit derselben NWK-Sequenz.
            nwk = sender[sender["zbee_nwk_seqno"] != ""]
            abstand_nwk = nwk.groupby("zbee_nwk_seqno")["epoch_ns"].diff()
            vorige_mac = nwk.groupby("zbee_nwk_seqno")["wpan_seq_no"].shift()
            ist_nwk_wdh = ((abstand_nwk <= NWK_WDH_FENSTER_NS)
                           & (vorige_mac != nwk["wpan_seq_no"]))

            for umfang in UMFAENGE:
                sperren = alle_sperren if umfang == "ohne_sonderintervalle" else []
                dauer_s = (fenster_ns - sum(b - v for v, b in sperren)) / 1e9
                k = sender[ausserhalb_sonderintervalle(a, sender)] if sperren else sender
                basis = kopf | {"umfang": umfang, "sender_rolle": rolle}

                # --- Teil 1: Fortschritt je Zaehler ---
                erstsendung = ~(abstand_nwk <= NWK_WDH_FENSTER_NS).reindex(k.index,
                                                                           fill_value=False)
                rundruf = k["wpan_dst16"] == "0xffff"
                for name, spalte, umlauf, auswahl in (
                        ("security_counter", "zbee_sec_counter", None, None),
                        ("mac_sequenz", "wpan_seq_no", 256, None),
                        ("nwk_sequenz", "zbee_nwk_seqno", 256, None),
                        ("nwk_rundruf", "zbee_nwk_seqno", 256, erstsendung & rundruf),
                        ("nwk_gezielt", "zbee_nwk_seqno", 256, erstsendung & ~rundruf)):
                    f = k[k[spalte] != ""] if auswahl is None else k[(k[spalte] != "") & auswahl]
                    if auswahl is not None and f.empty:
                        continue
                    werte = f[spalte].astype("int64").to_numpy()
                    _, _, ok = abstaende_ns(f["epoch_ns"].to_numpy(), sperren)
                    schritt = np.diff(werte)[ok] if len(werte) > 1 else np.array([], dtype="int64")
                    if umlauf:
                        schritt = schritt % umlauf
                        rueck = schritt >= umlauf // 2
                    else:
                        rueck = schritt < 0
                    vor = (schritt > 1) & ~rueck
                    zeilen.append(basis | {
                        "zaehler": name, "frames": len(f), "schritte": len(schritt),
                        "schritt_0": int((schritt == 0).sum()),
                        "schritt_1": int((schritt == 1).sum()),
                        "schritt_groesser": int(vor.sum()),
                        "fehlend": int((schritt[vor] - 1).sum()),
                        "groesster_schritt": int(schritt[vor].max()) if vor.any() else "",
                        "rueckwaerts": int(rueck.sum()),
                        "fortschritt_pro_h": round(float(schritt[~rueck].sum()) / dauer_s * 3600, 2),
                    })

                # --- Teil 2: Wiederholungen ---
                zeit = k["epoch_ns"].to_numpy()
                _, abstand, ok = abstaende_ns(zeit, sperren)
                mac = k["wpan_seq_no"].astype(int).to_numpy()
                ist_mac_wdh = np.zeros(len(k), dtype=bool)
                if len(k) > 1:
                    ist_mac_wdh[1:] = ok & (np.diff(mac) % 256 == 0)
                abstand_ms = np.zeros(len(k))
                abstand_ms[1:] = abstand / 1e6

                nwk_im_umfang = ist_nwk_wdh.reindex(k.index, fill_value=False).to_numpy()
                nwk_ms = (abstand_nwk.reindex(k.index) / 1e6).to_numpy()
                for art, maske, ms in (("mac_wiederholung", ist_mac_wdh, abstand_ms),
                                       ("nwk_wiederholung", nwk_im_umfang, nwk_ms)):
                    treffer = k[maske]
                    kette = laengste = 0
                    for m in maske:
                        kette = kette + 1 if m else 0
                        laengste = max(laengste, kette)
                    d = ms[maske]
                    wdh_zeilen.append(basis | {
                        "art": art, "frames_sender": len(k), "anzahl": int(maske.sum()),
                        "rate_pro_h": round(maske.sum() / dauer_s * 3600, 3),
                        "anteil": round(float(maske.sum() / len(k)), 5) if len(k) else "",
                        "abstand_median_ms": round(float(np.median(d)), 2) if len(d) else "",
                        "abstand_min_ms": round(float(d.min()), 2) if len(d) else "",
                        "abstand_max_ms": round(float(d.max()), 2) if len(d) else "",
                        "laengste_kette": laengste,
                        "davon_daten": int((treffer["rahmenart"] == "daten").sum()),
                        "davon_data_request": int((treffer["rahmenart"] == "data_request").sum()),
                        "davon_broadcast": int((treffer["wpan_dst16"] == "0xffff").sum()),
                        "is_retransmission_pipeline": int((k["is_retransmission"] == "True").sum())
                        if art == "mac_wiederholung" else "",
                    })

    if wdh_zeilen:
        schreibe_csv(WIEDERHOLUNGEN_CSV, wdh_zeilen)
        ERGEBNISSE["Z4 wiederholungen"] = wdh_zeilen
    drucke_zaehler(aufnahmen, zeilen, wdh_zeilen)
    return zeilen


def drucke_zaehler(aufnahmen: list[Aufnahme], zeilen: list[dict],
                   wdh_zeilen: list[dict]) -> None:
    """Zusammenfassung von Z4. Die elf kurzen Runs werden hier addiert, weil
    es um seltene Einzelfaelle geht (Spruenge, Wiederholungen) und nicht um
    eine Rate; die Langzeitaufnahmen stehen einzeln daneben."""
    def drucke(t: pd.DataFrame) -> None:
        print(t.to_string(float_format=lambda x: f"{x:.2f}", na_rep="-")
              .replace("\n", "\n   ").join(["   ", ""]))

    def gruppe(df: pd.DataFrame) -> pd.Series:
        return df["condition"].where(df["rolle"] == "lang",
                                     "kurz+session (" + str(sum(
                                         a.rolle != "lang" for a in aufnahmen)) + " Runs)")

    print("\n   Z4  Zaehler und Sequenznummern (Umfang alles)")
    za = pd.DataFrame(zeilen)
    za = za[za["umfang"] == "alles"].assign(gruppe=gruppe)
    print("\n   Schritte von Frame zu Frame je Sender und Zaehler")
    drucke(za.groupby(["sender_rolle", "zaehler", "gruppe"])
           [["schritte", "schritt_0", "schritt_1", "schritt_groesser", "fehlend", "rueckwaerts"]]
           .sum())

    wd = pd.DataFrame(wdh_zeilen)
    wd = wd[wd["umfang"] == "alles"].assign(gruppe=gruppe)
    for spalte in ("abstand_median_ms", "abstand_min_ms", "abstand_max_ms"):
        wd[spalte] = pd.to_numeric(wd[spalte], errors="coerce")
    print("\n   Wiederholungen je Sender und Art; Abstand zum Original in ms "
          "(Median der Run-Mediane, kleinster und groesster ueberhaupt)")
    t = wd.groupby(["sender_rolle", "art", "gruppe"]).agg(
        anzahl=("anzahl", "sum"), frames=("frames_sender", "sum"),
        median_ms=("abstand_median_ms", "median"), min_ms=("abstand_min_ms", "min"),
        max_ms=("abstand_max_ms", "max"), laengste_kette=("laengste_kette", "max"),
        daten=("davon_daten", "sum"), data_request=("davon_data_request", "sum"),
        broadcast=("davon_broadcast", "sum"))
    drucke(t[t["anzahl"] > 0])

    mac = wd[wd["art"] == "mac_wiederholung"]
    print(f"\n   Abgleich mit der Pipeline: is_retransmission markiert "
          f"{int(pd.to_numeric(mac['is_retransmission_pipeline']).sum())} Frames, "
          f"MAC-Wiederholungen von Datenframes hier: {int(mac['davon_daten'].sum())}")
    print(f"   {WIEDERHOLUNGEN_CSV}")


# -----------------------------------------------------------------------------
# Schritt 4: eth0, je Sicht
# -----------------------------------------------------------------------------

def e2_blockstruktur(aufnahmen: list[Aufnahme]) -> list[dict]:
    """E2: in welchen Bloecken laeuft der Verkehr je Dienst?

    Ein Block ist eine Folge von Paketen ohne laengere Pause. Bei TCP wird
    die Pause innerhalb der Verbindung gemessen: mehrere Verbindungen laufen
    nebeneinander, und ihre Pakete duerfen sich nicht gegenseitig zu einem
    Block verbinden. Bei den uebrigen Diensten gibt es keine Verbindung; dort
    wird im Dienst gemessen. Die trennende Pause wird je Dienst aus den Daten
    bestimmt (bestimme_luecke) und steht in jeder Zeile.

    TEIL 1, BLOECKE (ETH_BLOECKE_CSV und Aufnahme.bloecke). Eine Zeile je
    Block mit Beginn, Dauer, Paketen UND Bytes je Richtung; beide Groessen
    sind noetig, weil ein Takt nach Bytes eindeutig und nach Paketzahl
    unsichtbar sein kann. Dazu:
        mit_syn, mit_ende    Verbindungsaufbau bzw. -abbau (FIN, RST) im Block
        nutzlast_*           TCP-Nutzlast je Richtung, ohne wiederholte Pakete
        wiederholungen,      von tshark als TCP-Wiederholung erkannte Pakete;
        nur_wiederholung     True, wenn der Block nur aus solchen besteht. Das
                             sind die immer selteneren Wiederholungen eines
                             unbeantworteten SYN oder FIN (1, 2, 4, 8, 16,
                             32 s): jede liegt weiter weg als die Blockpause
                             und bildet deshalb einen eigenen Block
        mit_handshake        der Block enthaelt einen TLS-Handshake-Record
        takt_verbindung      der Block gehoert zu einer Verbindung des
                             300-s-Takts auf tcp_443 (am DNS-Namen erkannt,
                             siehe verbindungen_ausser_takt). Daran haengt
                             der Vorgang, nicht an der Groesse: der Transfer
                             hat mehrere Groessenformen
        angeschnitten        der Block liegt naeher am Rand des
                             Gueltigkeitsfensters als die Blockpause; sein
                             Rest kann ausserhalb liegen. Die Regel ist
                             vorsichtig: sie trifft auch Bloecke, die
                             vollstaendig im Fenster liegen und nur zufaellig
                             nah am Rand sind. Ob ein Block vollstaendig ist,
                             laesst sich am Rand nicht entscheiden
        tls23_bytes          Summe der Laengen aller TLS-Records mit
                             Inhaltstyp 23, wie sie im Record-Kopf stehen
        tls_ohne_record      Nutzlast nach dem letzten Handshake-Record des
                             Blocks, die tshark keinem Record zuordnet. Die
                             Extraktion setzt TCP-Segmente nicht zusammen;
                             ein Record, der ueber mehrere Pakete reicht, ist
                             dann nicht sichtbar. Das ist eine grobe
                             Obergrenze dafuer, wie viel tls23_bytes zu klein
                             sein kann, und nur ausserhalb des Handshakes so
                             zu lesen: in einem Block mit Handshake stehen
                             hier vor allem die grossen Handshake-Nachrichten
                             selbst (Deutung: Zertifikate), also sicher keine
                             Anwendungsdaten. Deshalb mit_handshake beachten

    TEIL 2, BLOCKKLASSEN (Rueckgabe). Zwei Arten von Klasse (Spalte
    klassenart):
        exakt    'Pakete|Bytes vom Controller|Bytes zum Controller'. Bytegenau
                 und deshalb empfindlich: ein reines ACK (66 B) oder RST (54 B)
                 mehr oder weniger ergibt eine neue Klasse
        robust   'Nutzlast vom Controller|Nutzlast zum Controller'. Pakete
                 ohne Nutzlast fallen heraus, und Klassen, die sich um
                 hoechstens NUTZLAST_TOLERANZ_B unterscheiden, werden
                 zusammengelegt (zur haeufigeren). Fuer Dienste ohne TCP
                 gleich der exakten Klasse. Ein Block ganz ohne Nutzlast
                 haette die Klasse 0|0, in der alles Verschiedene
                 zusammenfiele (leere Bestaetigungen, einzelne SYN, FIN,
                 RST); er behaelt deshalb seine exakte Klasse mit dem
                 Vorsatz 'leer'
    Je Run, Umfang, Dienst, Klassenart und Klasse: Anzahl, Rate, Anteile,
    Dauer und zwei Abstaende. abstand_* misst von Block zu Block der Klasse,
    gleich in welcher Verbindung: das ist die Rate, mit der die Klasse im
    Verkehr erscheint. abstand_verb_* misst nur innerhalb derselben
    Verbindung: das ist der Takt des Mechanismus. Bei mehreren parallelen
    Dauerverbindungen sind die beiden sehr verschieden.

    Angeschnittene Bloecke und Bloecke, die nur aus Wiederholungen bestehen,
    zaehlen nicht in die Klassen; sie bleiben in Teil 1 stehen.

    Fuer tcp_8444 zusaetzlich der Zyklus: die Folge der Blockklassen einer
    Verbindung (einheit = zyklus). Das ist der Leerlaufzyklus des Long-Polls;
    jede Abfrage ist eine eigene Verbindung. Ein Zyklus ist angeschnitten,
    wenn Aufbau oder Abbau der Verbindung nicht im Mitschnitt liegen.

    Ein Block gehoert zu einem Sonderintervall, sobald er es beruehrt, nicht
    erst, wenn er darin beginnt.

    Abnehmer: T (Takte), KR (Leerlaufmuster als Bezug), Merkmale.
    """
    for a in aufnahmen:
        if "dienst" not in a.eth:
            raise ValueError(f"{a.name}: E2 braucht die Spalten aus U1")

    # --- Schwelle je Dienst, aus allen Aufnahmen ---
    luecke: dict[str, tuple[float | None, str]] = {}
    for dienst in [d for d in DIENSTE if d != "messrechner"]:
        je_run = []
        for a in aufnahmen:
            x = a.eth[a.eth["dienst"] == dienst]
            d = (x.groupby("tcp_stream")["epoch_ns"].diff() if dienst.startswith("tcp_")
                 else x["epoch_ns"].diff())
            je_run.append(d.dropna().to_numpy() / 1e9)
        luecke[dienst] = bestimme_luecke(je_run)

    # --- Durchgang 1: Bloecke je Aufnahme ---
    for a in aufnahmen:
        e = a.eth
        sperren = vereinige([(i["von_ns"], i["bis_ns"]) for i in a.sonderintervalle])
        flags = e["tcp_flags"].map(lambda f: int(f, 16) if f else 0)
        nutzlast = pd.to_numeric(e["tcp_len"], errors="coerce").fillna(0).astype("int64")
        wdh = e["tcp_analysis_retransmission"] == "1"
        typen = e["tls_record_content_type"].str.split("|")
        laengen = e["tls_record_length"].str.split("|")
        hat_record = e["tls_record_length"] != ""
        tls23 = pd.Series(0, index=e.index, dtype="int64")
        record_bytes = pd.Series(0, index=e.index, dtype="int64")      # je Record 5 B Kopf
        tls23[hat_record] = [sum(int(n) for t, n in zip(tt, ll) if t == "23")
                             for tt, ll in zip(typen[hat_record], laengen[hat_record])]
        record_bytes[hat_record] = [sum(int(n) + 5 for n in ll) for ll in laengen[hat_record]]
        hat_handshake = pd.Series(False, index=e.index)
        hat_handshake[hat_record] = ["22" in tt for tt in typen[hat_record]]

        teile = []
        for dienst, (schwelle, _) in luecke.items():
            x = e[e["dienst"] == dienst]
            if x.empty:
                continue
            tcp = dienst.startswith("tcp_")
            verbindung = x["tcp_stream"] if tcp else pd.Series("", index=x.index)
            nummer = zerlege_in_bloecke(x["epoch_ns"], schwelle, verbindung if tcp else None)
            vom = x["richtung"] == "vom_controller"
            gilt = ~wdh[x.index]                    # wiederholte Pakete tragen dieselbe Nutzlast noch einmal
            lage = pd.Series(np.arange(len(x)), index=x.index)
            schluessel = [verbindung, nummer]
            letzter_handshake = lage.where(hat_handshake[x.index]).groupby(
                schluessel, sort=False).transform("max").fillna(-1)
            danach = lage > letzter_handshake
            g = pd.DataFrame({
                "verbindung": verbindung, "block": nummer, "t": x["epoch_ns"],
                "bytes": x["frame_len"],
                "vom": x["frame_len"].where(vom, 0), "zum": x["frame_len"].where(~vom, 0),
                "nvom": nutzlast[x.index].where(vom & gilt, 0),
                "nzum": nutzlast[x.index].where(~vom & gilt, 0),
                "syn": (flags[x.index] & 0x12) == 0x02,
                "ende": (flags[x.index] & 0x05) != 0,
                "wdh": wdh[x.index],
                "hs": hat_handshake[x.index],
                "tls23": tls23[x.index],
                "ohne_record": (nutzlast[x.index].where(gilt, 0) - record_bytes[x.index])
                .where(danach, 0),
            }).groupby(["verbindung", "block"], sort=False)
            t = pd.DataFrame({
                "von_ns": g["t"].min(), "bis_ns": g["t"].max(), "pakete": g.size(),
                "bytes": g["bytes"].sum(), "bytes_vom_controller": g["vom"].sum(),
                "bytes_zum_controller": g["zum"].sum(),
                "nutzlast_vom_controller": g["nvom"].sum(),
                "nutzlast_zum_controller": g["nzum"].sum(),
                "mit_syn": g["syn"].any(), "mit_ende": g["ende"].any(),
                "wiederholungen": g["wdh"].sum(), "nur_wiederholung": g["wdh"].all(),
                "mit_handshake": g["hs"].any(),
                "tls23_bytes": g["tls23"].sum(), "tls_ohne_record": g["ohne_record"].sum(),
            }).reset_index()
            t.insert(0, "dienst", dienst)
            rand_ns = 0 if schwelle is None else int(schwelle * 1e9)
            t["angeschnitten"] = ((t["von_ns"] - a.valid_from_ns < rand_ns)
                                  | (a.valid_to_ns - t["bis_ns"] < rand_ns))
            teile.append(t)
        bl = pd.concat(teile, ignore_index=True).sort_values(["von_ns", "dienst"],
                                                            ignore_index=True)
        bl["klasse"] = (bl["pakete"].astype(str) + "|" + bl["bytes_vom_controller"].astype(str)
                        + "|" + bl["bytes_zum_controller"].astype(str))
        beruehrt = pd.Series(False, index=bl.index)
        for von, bis in sperren:
            beruehrt |= (bl["von_ns"] <= bis) & (bl["bis_ns"] >= von)
        bl["im_sonderintervall"] = beruehrt
        bl["takt_verbindung"] = ((bl["dienst"] == "tcp_443")
                                 & bl["verbindung"].isin(a.takt_verbindungen))
        a.bloecke = bl

    # --- robuste Klasse: Nutzlast je Richtung, mit Toleranz, ueber alle Aufnahmen ---
    vertreter: dict[str, dict[tuple[int, int], tuple[int, int]]] = {}
    for dienst in [d for d in luecke if d.startswith("tcp_")]:
        paare = pd.concat([a.bloecke.loc[a.bloecke["dienst"] == dienst,
                                         ["nutzlast_vom_controller", "nutzlast_zum_controller"]]
                           for a in aufnahmen])
        zaehlung = paare.value_counts()             # haeufigste zuerst
        gewaehlt: list[tuple[int, int]] = []
        zuordnung = {}
        for paar in zaehlung.index:
            treffer = next((v for v in gewaehlt
                            if abs(v[0] - paar[0]) <= NUTZLAST_TOLERANZ_B
                            and abs(v[1] - paar[1]) <= NUTZLAST_TOLERANZ_B), None)
            if treffer is None:
                gewaehlt.append(paar)
                treffer = paar
            zuordnung[paar] = treffer
        vertreter[dienst] = zuordnung

    zeilen, block_zeilen = [], []
    for a in aufnahmen:
        bl = a.bloecke
        robust = bl["klasse"].copy()
        for dienst, zuordnung in vertreter.items():
            m = bl["dienst"] == dienst
            robust[m] = [f"{v[0]}|{v[1]}" for v in (
                zuordnung[paar] for paar in zip(bl.loc[m, "nutzlast_vom_controller"],
                                                bl.loc[m, "nutzlast_zum_controller"]))]
            leer = m & (bl["nutzlast_vom_controller"] == 0) & (bl["nutzlast_zum_controller"] == 0)
            robust[leer] = "leer " + bl.loc[leer, "klasse"]
        bl["klasse_robust"] = robust

        alle_sperren = vereinige([(i["von_ns"], i["bis_ns"]) for i in a.sonderintervalle])
        fenster_ns = a.valid_to_ns - a.valid_from_ns
        kopf = {"condition": a.condition, "run": a.run,
                "konfiguration": a.konfiguration, "rolle": a.rolle}
        for r in bl.itertuples(index=False):
            tcp = r.dienst.startswith("tcp_")
            block_zeilen.append({
                "condition": a.condition, "run": a.run, "dienst": r.dienst,
                "verbindung": r.verbindung, "block": r.block, "von_ns": r.von_ns,
                "t_rel_s": round((r.von_ns - a.valid_from_ns) / 1e9, 4),
                "dauer_s": round((r.bis_ns - r.von_ns) / 1e9, 4),
                "pakete": r.pakete, "bytes": r.bytes,
                "bytes_vom_controller": r.bytes_vom_controller,
                "bytes_zum_controller": r.bytes_zum_controller,
                "nutzlast_vom_controller": r.nutzlast_vom_controller if tcp else "",
                "nutzlast_zum_controller": r.nutzlast_zum_controller if tcp else "",
                "mit_syn": r.mit_syn, "mit_ende": r.mit_ende,
                "mit_handshake": r.mit_handshake, "takt_verbindung": r.takt_verbindung,
                "wiederholungen": r.wiederholungen, "nur_wiederholung": r.nur_wiederholung,
                "angeschnitten": r.angeschnitten,
                "tls23_bytes": r.tls23_bytes if tcp else "",
                "tls_ohne_record": r.tls_ohne_record if tcp else "",
                "klasse": r.klasse, "klasse_robust": r.klasse_robust,
                "im_sonderintervall": r.im_sonderintervall,
            })

        # Zyklus des Long-Polls: Folge der Blockklassen je Verbindung
        lp = bl[bl["dienst"] == "tcp_8444"]
        zyklen = lp.groupby("verbindung", sort=False).agg(
            von_ns=("von_ns", "min"), bis_ns=("bis_ns", "max"), pakete=("pakete", "sum"),
            bytes=("bytes", "sum"), bytes_vom_controller=("bytes_vom_controller", "sum"),
            bytes_zum_controller=("bytes_zum_controller", "sum"),
            klasse=("klasse", " > ".join), klasse_robust=("klasse_robust", " > ".join),
            mit_syn=("mit_syn", "any"), mit_ende=("mit_ende", "any"),
            nur_wiederholung=("nur_wiederholung", "all"),
            im_sonderintervall=("im_sonderintervall", "any")).reset_index()
        zyklen["dienst"] = "tcp_8444"
        zyklen["angeschnitten"] = ~(zyklen["mit_syn"] & zyklen["mit_ende"]) \
            if len(zyklen) else pd.Series(dtype=bool)

        for umfang in UMFAENGE:
            sperren = alle_sperren if umfang == "ohne_sonderintervalle" else []
            dauer_s = (fenster_ns - sum(b - v for v, b in sperren)) / 1e9
            for einheit, tabelle in (("block", bl), ("zyklus", zyklen)):
                tab = tabelle[~tabelle["angeschnitten"] & ~tabelle["nur_wiederholung"]]
                if sperren:
                    tab = tab[~tab["im_sonderintervall"]]
                for dienst, je_dienst in tab.groupby("dienst", sort=False):
                    schwelle, tal = luecke[dienst]
                    arten = (("exakt", "klasse"), ("robust", "klasse_robust")) \
                        if dienst.startswith("tcp_") else (("exakt", "klasse"),)
                    for klassenart, spalte in arten:
                        for klasse, g in je_dienst.groupby(spalte, sort=False):
                            dauer = (g["bis_ns"] - g["von_ns"]) / 1e9
                            in_verb = [abstand_kennzahlen(v["von_ns"].to_numpy(), sperren)
                                       for _, v in g.groupby("verbindung", sort=False)
                                       if len(v) > 1] if einheit == "block" else []
                            # Abstaende innerhalb der Verbindung: alle gueltigen zusammen
                            d_verb = np.concatenate(
                                [(lambda z, d, ok: d[ok] / 1e9)(*abstaende_ns(
                                    v["von_ns"].to_numpy(), sperren))
                                 for _, v in g.groupby("verbindung", sort=False)]
                            ) if einheit == "block" and in_verb else np.array([])
                            zeilen.append(kopf | {
                                "umfang": umfang, "dienst": dienst, "einheit": einheit,
                                "klassenart": klassenart, "klasse": klasse,
                                "anzahl": len(g),
                                "rate_pro_h": round(len(g) / dauer_s * 3600, 3),
                                "anteil_anzahl": round(len(g) / len(je_dienst), 5),
                                "anteil_bytes": round(float(g["bytes"].sum()
                                                            / je_dienst["bytes"].sum()), 5),
                                "pakete_median": float(g["pakete"].median()),
                                "bytes_median": float(g["bytes"].median()),
                                "dauer_median_s": round(float(dauer.median()), 4),
                                "dauer_max_s": round(float(dauer.max()), 4),
                            } | abstand_kennzahlen(g["von_ns"].to_numpy(), sperren) | {
                                "abstaende_verb": len(d_verb),
                                "abstand_verb_median_s": round(float(np.median(d_verb)), 3)
                                if len(d_verb) else "",
                                "abstand_verb_q25_s": round(float(np.quantile(d_verb, 0.25)), 3)
                                if len(d_verb) else "",
                                "abstand_verb_q75_s": round(float(np.quantile(d_verb, 0.75)), 3)
                                if len(d_verb) else "",
                                "luecke_s": "" if schwelle is None else round(schwelle, 4),
                            })

    schreibe_csv(ETH_BLOECKE_CSV, block_zeilen)
    drucke_bloecke(aufnahmen, zeilen, luecke, len(block_zeilen))
    return zeilen


def drucke_bloecke(aufnahmen: list[Aufnahme], zeilen: list[dict],
                   luecke: dict[str, tuple[float | None, str]], bloecke: int) -> None:
    """Zusammenfassung von E2: die Schwellen, was nicht in die Klassen zaehlt,
    die Zahl der Klassen je Art und je Dienst die haeufigsten robusten
    Klassen. Kurze Runs als Median der Rate und Zahl der Runs mit Beleg, die
    Langzeitaufnahmen einzeln mit beiden Abstaenden."""
    def drucke(t: pd.DataFrame) -> None:
        print(t.to_string(float_format=lambda x: f"{x:.2f}", na_rep="-")
              .replace("\n", "\n   ").join(["   ", ""]))

    print("\n   E2  Blockstruktur eth0")
    print("\n   Trennende Pause je Dienst, aus der Verteilung der Abstaende")
    for dienst, (schwelle, tal) in luecke.items():
        wo = "innerhalb der Verbindung" if dienst.startswith("tcp_") else "im Dienst"
        print(f"      {dienst:<10}{'-' if schwelle is None else f'{schwelle:.2f} s':>9}   "
              f"{tal}, gemessen {wo}")

    print("\n   Bloecke, die nicht in die Klassen zaehlen (tcp_443 / tcp_8444 / uebrige);")
    print("   'Klasse auch sonst' = angeschnittene Bloecke, deren exakte Klasse im Run auch "
          "abseits des Rands vorkommt, die also vermutlich vollstaendig sind")
    print(f"   {'Aufnahme':<17}{'Bloecke':>9}{'angeschnitten':>24}{'Klasse auch sonst':>19}"
          f"{'nur Wiederholung':>24}{'mit Wiederholung':>20}")
    for a in aufnahmen:
        bl = a.bloecke
        teil = [bl[bl["dienst"] == "tcp_443"], bl[bl["dienst"] == "tcp_8444"],
                bl[~bl["dienst"].isin(["tcp_443", "tcp_8444"])]]
        def drei(spalte):
            return " / ".join(str(int(t[spalte].sum())) for t in teil)
        rand, rest = bl[bl["angeschnitten"]], bl[~bl["angeschnitten"]]
        bekannt = set(zip(rest["dienst"], rest["klasse"]))
        auch_sonst = sum((d, k) in bekannt for d, k in zip(rand["dienst"], rand["klasse"]))
        print(f"   {a.name:<17}{len(bl):>9}{drei('angeschnitten'):>24}{auch_sonst:>19}"
              f"{drei('nur_wiederholung'):>24}"
              f"{' / '.join(str(int((t['wiederholungen'] > 0).sum())) for t in teil):>20}")

    kl = pd.DataFrame(zeilen)
    alles = kl[(kl["umfang"] == "alles") & (kl["einheit"] == "block")]
    print("\n   Zahl der Blockklassen (Umfang alles): ueber alle Runs und in den "
          "Langzeitaufnahmen")
    zahl = pd.DataFrame({
        "alle Runs": alles.groupby(["dienst", "klassenart"])["klasse"].nunique()})
    for a in aufnahmen:
        if a.rolle == "lang":
            d = alles[(alles["condition"] == a.condition) & (alles["run"] == a.run)]
            zahl[a.condition] = d.groupby(["dienst", "klassenart"])["klasse"].nunique()
    drucke(zahl[zahl.index.get_level_values("dienst").str.startswith("tcp_")]
           .fillna(0).astype(int))

    kl = kl[(kl["umfang"] == "ohne_sonderintervalle")
            & ((kl["klassenart"] == "robust") | ~kl["dienst"].str.startswith("tcp_"))].copy()
    kl["aufnahme"] = kl["condition"] + "/" + kl["run"]
    for spalte in ("abstand_median_s", "abstand_verb_median_s"):
        kl[spalte] = pd.to_numeric(kl[spalte], errors="coerce")
    lange = [a.name for a in aufnahmen if a.rolle == "lang"]
    kurze = {k: [a.name for a in aufnahmen if a.rolle != "lang" and a.konfiguration in k]
             for k in ("AB", "CD")}

    for (dienst, einheit), d in kl.groupby(["dienst", "einheit"], sort=False):
        if dienst in ("ntp_123", "nicht_ip", "sonstige"):
            continue
        rate = (d.pivot_table(index="klasse", columns="aufnahme", values="rate_pro_h",
                              aggfunc="sum", fill_value=0.0)
                .reindex(columns=[a.name for a in aufnahmen], fill_value=0.0))
        t = pd.DataFrame({"anzahl": d.groupby("klasse")["anzahl"].sum()})
        for name, runs in kurze.items():
            t[f"kurz {name} /h"] = rate[runs].median(axis=1)
            t[f"n {name}"] = (rate[runs] > 0).sum(axis=1).astype(str) + f"/{len(runs)}"
        for name in lange:
            x = d[d["aufnahme"] == name].set_index("klasse")
            kurzname = name.split("/")[0]
            t[f"{kurzname} /h"] = rate[name]
            t[f"{kurzname} Abst."] = x["abstand_median_s"].reindex(t.index)
            if einheit == "block" and dienst.startswith("tcp_"):
                t[f"{kurzname} Abst. Verb."] = x["abstand_verb_median_s"].reindex(t.index)
        t = t.sort_values("anzahl", ascending=False)
        art = ("robust: Nutzlast vom Controller|zum Controller" if dienst.startswith("tcp_")
               else "exakt: Pakete|Bytes vom Controller|Bytes zum Controller")
        print(f"\n   {dienst}, {einheit} (Umfang ohne_sonderintervalle; {art});\n   "
              f"{len(t)} Klassen, die gezeigten decken "
              f"{t['anzahl'].head(10).sum() / t['anzahl'].sum():.1%}. "
              f"Abst. = von Block zu Block, Abst. Verb. = in derselben Verbindung, in s")
        drucke(t.head(10))

    # Anwendungsdaten in den Bloecken mit Verbindungsaufbau auf tcp_443
    print("\n   tcp_443, Bloecke mit Verbindungsaufbau: Bytes mit TLS-Inhaltstyp 23 laut "
          "Record-Kopf\n   und Nutzlast ohne erkennbaren Record (Median je Aufnahme und "
          "robuster Klasse, ab 3 Bloecken)")
    teile = []
    for a in aufnahmen:
        bl = a.bloecke
        m = bl[(bl["dienst"] == "tcp_443") & bl["mit_syn"] & ~bl["angeschnitten"]
               & ~bl["nur_wiederholung"] & (bl["nutzlast_zum_controller"] > 0)]
        teile.append(m.assign(aufnahme=a.name))
    m = pd.concat(teile)
    t = m.groupby(["aufnahme", "klasse_robust"], sort=False).agg(
        bloecke=("bytes", "size"), takt=("takt_verbindung", "sum"),
        bytes=("bytes", "median"), tls23=("tls23_bytes", "median"),
        ohne_record=("tls_ohne_record", "median"))
    t["tls23 %"] = t["tls23"] / t["bytes"] * 100
    t["mit ohne_record %"] = (t["tls23"] + t["ohne_record"]) / t["bytes"] * 100
    drucke(t[t["bloecke"] >= 3])

    print(f"\n   {bloecke} Bloecke in {ETH_BLOECKE_CSV}")


def e3_verbindungsverhalten(aufnahmen: list[Aufnahme]) -> list[dict]:
    """E3: wie verhalten sich die Verbindungen je Dienst?

    Je Run, Umfang und TCP-Dienst. Gezaehlt wird auf zwei Ebenen:

    Verbindungen (eine Verbindung zaehlt zum Umfang, wenn ihr erstes Paket
    ausserhalb der Sonderintervalle liegt):
        verbindungen       alle, von denen mindestens ein Paket vorliegt
        mit_aufbau         mit SYN im Mitschnitt; aufbau_durch_controller und
                           aufbau_durch_gegenstelle sagen, wer die Verbindung
                           oeffnet. Auf tcp_443 ist das die Zentrale, auf
                           tcp_8444 der lokale Client: dort ist die Zentrale
                           der Server
        ohne_antwort       SYN ohne SYN-ACK
        durchgehend        weder Aufbau noch Abbau im Mitschnitt: die
                           Verbindung bestand vorher und danach
        vollstaendig       Aufbau und Abbau im Mitschnitt; nur fuer diese gibt
                           es eine Dauer (dauer_*_s)
        nur_aufbau         Aufbau im Mitschnitt, Abbau nicht (laeuft am Ende
                           der Aufnahme noch)
        nur_abbau          Abbau im Mitschnitt, Aufbau nicht (bestand schon
                           am Anfang)
                           Die vier Sorten zusammen ergeben verbindungen;
                           das wird geprueft
        ende_<art>_<wer>   wie der Abbau beginnt: mit FIN oder RST, vom
                           Controller oder von der Gegenstelle. Das erste
                           FIN- oder RST-Paket der Verbindung entscheidet
        mit_rst,           Verbindungen mit mindestens einem RST und die Zahl
        rst_je_verbindung  der RST je solcher Verbindung (Median, kleinste,
                           groesste). Auf tcp_8444 beginnt der Abbau mit
                           einem FIN des Clients; die RST folgen darauf, und
                           ihre Zahl haengt davon ab, wie viele Pakete der
                           Zentrale noch eintreffen, nachdem der Client
                           geschlossen hat. RST je Stunde misst deshalb zum
                           Teil Zeitverhalten; die Zahl der Verbindungen mit
                           RST ist die stabilere Groesse

    Pakete (ein Paket zaehlt zum Umfang, wenn es selbst ausserhalb liegt):
        syn_pakete, syn_wiederholt    SYN und davon Wiederholungen
        fin_*, rst_*                  je Absender
        tcp_wiederholungen            von tshark als Wiederholung erkannt
        tls_*                         Records je Inhaltstyp (TLS_TYPEN); ein
                                      Paket kann mehrere Records tragen.
                                      Die Zaehlung ist eine UNTERGRENZE: die
                                      Extraktion setzt TCP-Segmente nicht
                                      zusammen, und ein Record, der ueber
                                      mehrere Pakete reicht oder mitten in
                                      einem Paket beginnt, wird nicht
                                      gezaehlt (z. B. grosse Handshake-
                                      Nachrichten). Selten liest tshark ein
                                      Folgepaket als Record mit sinnlosem Typ
                                      (tls_sonstige)
        nutzlast_pakete,              Pakete mit TCP-Nutzlast und davon die
        ohne_record_kopf              ohne erkennbaren Record-Kopf: das Mass
                                      dafuer, wie viel der TLS-Zaehlung fehlt

    Zu den wichtigsten Groessen steht die Rate je Stunde dabei; alle anderen
    lassen sich mit dauer_s umrechnen.

    Ein RST wird immer seinem Dienst zugerechnet. Das ist wichtig, weil die
    RST auf tcp_8444 vom lokalen Client stammen, also vom Messinstrument, und
    unter A2 nicht sichtbar sind.

    Abnehmer: Merkmale je Sicht, IDS-Normalbasis, F2.
    """
    zeilen = []
    for a in aufnahmen:
        if "dienst" not in a.eth:
            raise ValueError(f"{a.name}: E3 braucht die Spalten aus U1")
        e = a.eth
        alle_sperren = vereinige([(i["von_ns"], i["bis_ns"]) for i in a.sonderintervalle])
        fenster_ns = a.valid_to_ns - a.valid_from_ns
        flags = e["tcp_flags"].map(lambda f: int(f, 16) if f else 0)

        for dienst in [d for d in DIENSTE if d.startswith("tcp_")]:
            x = e[e["dienst"] == dienst]
            if x.empty:
                continue
            fl = flags[x.index]
            vom = x["richtung"] == "vom_controller"
            ist_syn = (fl & 0x12) == 0x02
            ist_synack = (fl & 0x12) == 0x12
            ist_fin = (fl & 0x01) != 0
            ist_rst = (fl & 0x04) != 0

            # --- je Verbindung ---
            g = x.groupby("tcp_stream", sort=False)
            v = pd.DataFrame({
                "von_ns": g["epoch_ns"].min(), "bis_ns": g["epoch_ns"].max(),
                "syn": ist_syn.groupby(x["tcp_stream"], sort=False).any(),
                "syn_vom_controller": (ist_syn & vom).groupby(x["tcp_stream"], sort=False).any(),
                "synack": ist_synack.groupby(x["tcp_stream"], sort=False).any(),
            })
            abbau = x[ist_fin | ist_rst]
            erstes = abbau.groupby("tcp_stream", sort=False).head(1)
            art = pd.Series(np.where((fl[erstes.index] & 0x04) != 0, "rst", "fin"),
                            index=erstes["tcp_stream"].to_numpy())
            wer = pd.Series(np.where(erstes["richtung"] == "vom_controller", "controller",
                                     "gegenstelle"), index=erstes["tcp_stream"].to_numpy())
            v["ende"] = (art + "_" + wer).reindex(v.index).fillna("")
            v["im_sonderintervall"] = ~ausserhalb_sonderintervalle(
                a, v.rename(columns={"von_ns": "epoch_ns"})).to_numpy()
            v["rst"] = ist_rst.groupby(x["tcp_stream"], sort=False).sum()
            hat_nutzlast = pd.to_numeric(x["tcp_len"], errors="coerce").fillna(0) > 0

            for umfang in UMFAENGE:
                sperren = alle_sperren if umfang == "ohne_sonderintervalle" else []
                dauer_s = (fenster_ns - sum(b - v_ for v_, b in sperren)) / 1e9
                je_h = 3600 / dauer_s
                vv = v[~v["im_sonderintervall"]] if sperren else v
                frei = ausserhalb_sonderintervalle(a, x) if sperren else pd.Series(True, x.index)
                xx = x[frei]
                voll = vv[vv["syn"] & (vv["ende"] != "")]
                dauer = (voll["bis_ns"] - voll["von_ns"]) / 1e9

                zeile = {
                    "condition": a.condition, "run": a.run,
                    "konfiguration": a.konfiguration, "rolle": a.rolle,
                    "umfang": umfang, "dienst": dienst, "dauer_s": round(dauer_s, 3),
                    "pakete": len(xx),
                    "verbindungen": len(vv),
                    "mit_aufbau": int(vv["syn"].sum()),
                    "aufbau_durch_controller": int(vv["syn_vom_controller"].sum()),
                    "aufbau_durch_gegenstelle": int((vv["syn"] & ~vv["syn_vom_controller"]).sum()),
                    "aufbau_pro_h": round(float(vv["syn"].sum() * je_h), 2),
                    "ohne_antwort": int((vv["syn"] & ~vv["synack"]).sum()),
                    "durchgehend": int((~vv["syn"] & (vv["ende"] == "")).sum()),
                    "vollstaendig": len(voll),
                    "nur_aufbau": int((vv["syn"] & (vv["ende"] == "")).sum()),
                    "nur_abbau": int((~vv["syn"] & (vv["ende"] != "")).sum()),
                    "dauer_median_s": round(float(dauer.median()), 3) if len(voll) else "",
                    "dauer_q25_s": round(float(dauer.quantile(0.25)), 3) if len(voll) else "",
                    "dauer_q75_s": round(float(dauer.quantile(0.75)), 3) if len(voll) else "",
                    "dauer_max_s": round(float(dauer.max()), 3) if len(voll) else "",
                }
                if (zeile["durchgehend"] + zeile["vollstaendig"] + zeile["nur_aufbau"]
                        + zeile["nur_abbau"]) != zeile["verbindungen"]:
                    raise ValueError(f"{a.name} {dienst}: Sorten der Verbindungen gehen nicht auf")
                for art in ("fin_controller", "fin_gegenstelle", "rst_controller",
                            "rst_gegenstelle"):
                    zeile[f"ende_{art}"] = int((vv["ende"] == art).sum())
                mit_rst = vv.loc[vv["rst"] > 0, "rst"]
                zeile |= {
                    "mit_rst": len(mit_rst),
                    "rst_je_verbindung_median": float(mit_rst.median()) if len(mit_rst) else "",
                    "rst_je_verbindung_min": int(mit_rst.min()) if len(mit_rst) else "",
                    "rst_je_verbindung_max": int(mit_rst.max()) if len(mit_rst) else "",
                }

                syn_pakete = int(ist_syn[frei].sum())
                zeile |= {
                    "syn_pakete": syn_pakete,
                    "syn_wiederholt": syn_pakete - int(ist_syn[frei].groupby(
                        xx["tcp_stream"]).any().sum()),
                    "fin_pakete_controller": int((ist_fin & vom)[frei].sum()),
                    "fin_pakete_gegenstelle": int((ist_fin & ~vom)[frei].sum()),
                    "rst_pakete_controller": int((ist_rst & vom)[frei].sum()),
                    "rst_pakete_gegenstelle": int((ist_rst & ~vom)[frei].sum()),
                    "rst_controller_pro_h": round(float((ist_rst & vom)[frei].sum() * je_h), 2),
                    "rst_gegenstelle_pro_h": round(float((ist_rst & ~vom)[frei].sum() * je_h), 2),
                    "tcp_wiederholungen": int((xx["tcp_analysis_retransmission"] == "1").sum()),
                }
                zeile["tcp_wiederholungen_pro_h"] = round(zeile["tcp_wiederholungen"] * je_h, 2)
                zeile["anteil_wiederholungen"] = round(zeile["tcp_wiederholungen"] / len(xx), 5) \
                    if len(xx) else ""

                records = xx.loc[xx["tls_record_content_type"] != "",
                                 "tls_record_content_type"].str.split("|").explode()
                zaehlung = records.value_counts()
                zeile["tls_records"] = int(len(records))
                for typ, name in TLS_TYPEN.items():
                    zeile[name] = int(zaehlung.get(typ, 0))
                zeile["tls_sonstige"] = int(len(records) - sum(zeile[n] for n in TLS_TYPEN.values()))
                zeile["nutzlast_pakete"] = int(hat_nutzlast[frei].sum())
                zeile["ohne_record_kopf"] = int((hat_nutzlast[frei]
                                                 & (xx["tls_record_content_type"] == "")).sum())
                zeile["anteil_ohne_record_kopf"] = round(
                    zeile["ohne_record_kopf"] / zeile["nutzlast_pakete"], 4) \
                    if zeile["nutzlast_pakete"] else ""
                zeile["tls_alert_pro_h"] = round(zeile["tls_alert"] * je_h, 2)
                zeile["tls_application_data_pro_h"] = round(zeile["tls_application_data"] * je_h, 2)
                zeilen.append(zeile)

    drucke_verbindungen(aufnahmen, zeilen)
    return zeilen


def drucke_verbindungen(aufnahmen: list[Aufnahme], zeilen: list[dict]) -> None:
    """Zusammenfassung von E3: je Dienst die Runs untereinander."""
    def drucke(t: pd.DataFrame) -> None:
        print(t.to_string(float_format=lambda x: f"{x:.1f}", na_rep="-")
              .replace("\n", "\n   ").join(["   ", ""]))

    vb = pd.DataFrame(zeilen)
    vb = vb[vb["umfang"] == "ohne_sonderintervalle"].copy()
    vb["aufnahme"] = vb["condition"] + "/" + vb["run"]
    vb["dauer_median_s"] = pd.to_numeric(vb["dauer_median_s"], errors="coerce")
    reihenfolge = [a.name for a in aufnahmen]
    print("\n   E3  Verbindungsverhalten (Umfang ohne_sonderintervalle; Raten je Stunde)")
    for dienst, d in vb.groupby("dienst", sort=False):
        d = d.set_index("aufnahme").reindex([n for n in reihenfolge if n in set(d["aufnahme"])])
        t = pd.DataFrame({
            "Konf.": d["konfiguration"],
            "Verb.": d["verbindungen"],
            "durchg.": d["durchgehend"],
            "Aufbau/h": d["aufbau_pro_h"],
            "durch C": d["aufbau_durch_controller"],
            "durch G": d["aufbau_durch_gegenstelle"],
            "ohne Antw.": d["ohne_antwort"],
            "nur Auf": d["nur_aufbau"],
            "nur Ab": d["nur_abbau"],
            "Dauer med s": d["dauer_median_s"],
            "Ende FIN C": d["ende_fin_controller"],
            "FIN G": d["ende_fin_gegenstelle"],
            "RST C": d["ende_rst_controller"],
            "RST G": d["ende_rst_gegenstelle"],
            "RST/h G": d["rst_gegenstelle_pro_h"],
            "mit RST": d["mit_rst"],
            "RST/Verb.": d["rst_je_verbindung_median"].astype(str) + " (" + d[
                "rst_je_verbindung_min"].astype(str) + "-" + d[
                "rst_je_verbindung_max"].astype(str) + ")",
            "TCP-Wdh/h": d["tcp_wiederholungen_pro_h"],
            "TLS-Alert/h": d["tls_alert_pro_h"],
            "TLS-Daten/h": d["tls_application_data_pro_h"],
            "ohne Kopf": d["anteil_ohne_record_kopf"],
        })
        print(f"\n   {dienst}   (C = Controller, G = Gegenstelle; 'Ende' = womit der Abbau "
              f"einer Verbindung beginnt)")
        drucke(t)


# -----------------------------------------------------------------------------
# Schritt 5 bis 8: Takte, Kandidaten, Koinzidenz, Konfiguration
# -----------------------------------------------------------------------------

def schneide(erste: list[tuple[int, int]], zweite: list[tuple[int, int]]
             ) -> list[tuple[int, int]]:
    """Schnittmenge zweier Listen von Intervallen. Beide muessen sortiert und
    in sich ueberlappungsfrei sein (siehe vereinige)."""
    ergebnis, i, j = [], 0, 0
    while i < len(erste) and j < len(zweite):
        von, bis = max(erste[i][0], zweite[j][0]), min(erste[i][1], zweite[j][1])
        if von < bis:
            ergebnis.append((von, bis))
        if erste[i][1] < zweite[j][1]:
            i += 1
        else:
            j += 1
    return ergebnis


def fenster_anteil(zeiten: np.ndarray, frei: list[tuple[int, int]], laenge_ns: int
                   ) -> float | str:
    """Anteil der zufaellig gelegten Fenster einer Laenge, die mindestens ein
    Ereignis enthalten.

    Gemessen, nicht aus der Periode gerechnet: ein Fenster, das bei s beginnt,
    enthaelt das Ereignis t genau dann, wenn s zwischen t - Laenge und t
    liegt. Der Anteil ist also die Laenge aller dieser Bereiche zusammen,
    geteilt durch die Laenge aller erlaubten Anfangszeitpunkte. Erlaubt ist
    ein Anfang, wenn das ganze Fenster in einem freien Abschnitt liegt (frei
    = Gueltigkeitsfenster ohne Sonderintervalle, je nach Umfang).

    Leer, wenn kein freier Abschnitt so lang ist wie das Fenster.
    """
    erlaubt = [(von, bis - laenge_ns) for von, bis in frei if bis - von > laenge_ns]
    if not erlaubt:
        return ""
    treffer = vereinige([(int(t) - laenge_ns, int(t)) for t in zeiten])
    return round(sum(b - v for v, b in schneide(erlaubt, treffer))
                 / sum(b - v for v, b in erlaubt), 4)


def t_taktkatalog(aufnahmen: list[Aufnahme]) -> list[dict]:
    """T: alle wiederkehrenden Mechanismen beider Kanaele in einer Tabelle.

    Fuehrt die Reihen aus Z2, Z3 und E2 zusammen. Eine Reihe ist eine Folge
    von Zeitpunkten gleicher Art in einem Run:

        zigbee  poll <knoten>          Data Requests eines Knotens
        zigbee  austausch <signatur>   Austausch zwischen Knoten und
                                       Koordinator (Aufnahme.austausch, Z3)
        zigbee  rundruf <laenge>       Rundrufe des Koordinators, nur
                                       Erstsendungen (ohne die Wiederholungen
                                       der Netzwerkschicht, siehe Z4)
        eth0    block <klasse>         Bloecke einer robusten Klasse
                                       (Aufnahme.bloecke, E2), ohne
                                       angeschnittene und reine
                                       Wiederholungsbloecke
        eth0    aufbau takt-verbindung der Verbindungsaufbau des 300-s-Takts
                                       auf tcp_443, am Mechanismus
                                       festgemacht (DNS-Name vor dem SYN) und
                                       nicht an der Groesse

    EIN VORGANG, MEHRERE ZEILEN. Der Aufbau der Takt-Verbindung hat mehrere
    Groessenformen (in B-LONG drei robuste Klassen, die nach dem Update-
    Download wechseln). Jede Klasse fuer sich unterschaetzt, wie oft der
    Vorgang in einem Fenster liegt; die Reihe aufbau takt-verbindung zaehlt
    ihn einmal. Die Spalte anteil_takt_aufbau sagt je Blockklasse, welcher
    Anteil ihrer Bloecke ein solcher Aufbau ist. Fuer KR heisst das: was zu
    einer Takt-Verbindung gehoert, ist Hintergrund, gleich wie gross es ist.

    MEHRERE VERBINDUNGEN, EIN TAKT. Laeuft derselbe Takt auf mehreren
    Verbindungen (Spalte verbindungen), dann haengt der Fensteranteil davon
    ab, wie die Verbindungen gegeneinander versetzt sind, und das ist Zufall
    des Verbindungsaufbaus. Die Periode gilt je Verbindung, der Fensteranteil
    nur fuer diese Aufnahme. Das betrifft vor allem die leeren Bestaetigungen
    (leer 2|66|66) auf tcp_443.

    In den Katalog kommt jede Reihe mit mindestens TAKT_MIN_EREIGNISSE
    Ereignissen im Run. Je Reihe und Umfang:

        periode_s, q25, q75   Median und Quartile der Abstaende
        streuung_rel          Quartilsabstand geteilt durch Median
        taktfest              streuung_rel hoechstens TAKT_STREUUNG_MAX
        bezug                 worauf sich die Periode bezieht:
                              'reihe'      von Ereignis zu Ereignis
                              'verbindung' nur innerhalb derselben TCP-
                                           Verbindung. Das ist der Takt des
                                           Mechanismus, wenn mehrere
                                           Verbindungen nebeneinander laufen;
                                           er wird genommen, wenn genug
                                           Ereignisse einen Vorgaenger in
                                           derselben Verbindung haben
                                           (TAKT_VERB_MIN_ANTEIL)
                              'regulaer'   beim Poll nur die Abstaende im
                                           Takt, ohne die schnellen Folgen
                                           (wie in Z2)
        p_fenster_<n>s        Anteil der zufaellig gelegten Fenster von n s,
                              die die Reihe enthalten (fenster_anteil)

    Die Fensterspalten sind Entscheidungsgrundlage fuer die Fensterlaenge,
    nicht deren Folge: sie zeigen, welcher Hintergrund in einem Fenster
    praktisch immer, manchmal oder fast nie vorkommt.

    WELCHER UMFANG FUER DIE PERIODE GILT. Im Umfang ohne_sonderintervalle
    zaehlt ein Abstand nicht, wenn ein Sonderintervall zwischen den beiden
    Ereignissen liegt. Fuer schnelle Reihen ist das richtig, fuer langsame zu
    streng: liegt die Periode ueber dem typischen Abstand zwischen zwei
    Sonderintervallen, bleibt kaum ein Abstand uebrig, und Periode wie
    Taktfestigkeit fehlen oder stuetzen sich auf sehr wenige Werte. Fuer
    solche Reihen gilt die Periode aus dem Umfang alles. Die Fensteranteile
    sind in beiden Umfaengen gueltig, weil sie an den Zeitpunkten gemessen
    werden und nicht an den Abstaenden. (Eine genauere Regel - Abstand nur
    dann ungueltig, wenn in der Sperre dazwischen ein Ereignis derselben
    Reihe liegt - ist zurueckgestellt.)

    Langsame Takte sind nur in den Langzeitaufnahmen belegbar; in einem
    15-Minuten-Run kommt ein 27-Minuten-Takt hoechstens einmal vor und fehlt
    deshalb im Katalog dieses Runs.
    Abnehmer: Hard Negatives, IDS-Regeln, Fensterentscheidung.
    """
    zeilen = []
    for a in aufnahmen:
        if a.austausch is None or a.bloecke is None:
            raise ValueError(f"{a.name}: T braucht Aufnahme.austausch (Z3) und "
                             f"Aufnahme.bloecke (E2)")
        z = a.zigbee

        # --- Reihen sammeln: (kanal, traeger, mechanismus, zeiten, gruppe, bezug,
        #     anteil_takt_aufbau) ---
        reihen = []
        for knoten in ("bewegung", "kontakt", "unbekannt"):
            polls = z.loc[(z["sender_rolle"] == knoten) & (z["rahmenart"] == "data_request"),
                          "epoch_ns"].to_numpy()
            if len(polls):
                reihen.append(("zigbee", knoten, "poll", polls, None, "regulaer", ""))
        for (knoten, signatur), g in a.austausch.groupby(["knoten", "signatur"], sort=False):
            reihen.append(("zigbee", knoten, f"austausch {signatur}",
                           g["von_ns"].to_numpy(), None, "reihe", ""))
        rund = z[(z["sender_rolle"] == "koordinator") & (z["wpan_dst16"] == "0xffff")
                 & (z["zbee_nwk_seqno"] != "")]
        erst = ~(rund.groupby("zbee_nwk_seqno")["epoch_ns"].diff() <= NWK_WDH_FENSTER_NS)
        for laenge, g in rund[erst].groupby("frame_len", sort=True):
            reihen.append(("zigbee", "koordinator", f"rundruf {laenge} B",
                           g["epoch_ns"].to_numpy(), None, "reihe", ""))
        bl = a.bloecke[~a.bloecke["angeschnitten"] & ~a.bloecke["nur_wiederholung"]]
        for (dienst, klasse), g in bl.groupby(["dienst", "klasse_robust"], sort=False):
            reihen.append(("eth0", dienst, f"block {klasse}", g["von_ns"].to_numpy(),
                           g["verbindung"].to_numpy() if dienst.startswith("tcp_") else None,
                           "reihe",
                           round(float((g["mit_syn"] & g["takt_verbindung"]).mean()), 4)))
        aufbau = bl[bl["mit_syn"] & bl["takt_verbindung"]]
        if len(aufbau):
            reihen.append(("eth0", "tcp_443", "aufbau takt-verbindung",
                           aufbau["von_ns"].to_numpy(), None, "reihe", 1.0))

        alle_sperren = vereinige([(i["von_ns"], i["bis_ns"]) for i in a.sonderintervalle])
        for umfang in UMFAENGE:
            sperren = alle_sperren if umfang == "ohne_sonderintervalle" else []
            # freie Abschnitte = Gueltigkeitsfenster ohne Sperren
            frei, beginn = [], a.valid_from_ns
            for von, bis in sperren:
                if von > beginn:
                    frei.append((beginn, von))
                beginn = max(beginn, bis)
            if beginn < a.valid_to_ns:
                frei.append((beginn, a.valid_to_ns))
            dauer_s = sum(b - v for v, b in frei) / 1e9

            for kanal, traeger, mechanismus, zeiten, gruppe, bezug, takt_aufbau in reihen:
                t, d, ok = abstaende_ns(zeiten, sperren)
                if len(t) < TAKT_MIN_EREIGNISSE:
                    continue
                d_s = d[ok] / 1e9
                if bezug == "regulaer" and len(d_s):
                    d_s = d_s[d_s >= POLL_SCHNELL_ANTEIL * np.quantile(d_s, 0.75)]
                if gruppe is not None:
                    # Abstaende innerhalb derselben Verbindung, wo es sie gibt
                    in_verb = [dv[okv] / 1e9 for _, dv, okv in (
                        abstaende_ns(zeiten[gruppe == v], sperren)
                        for v in pd.unique(gruppe))]
                    in_verb = np.concatenate(in_verb) if in_verb else np.array([])
                    if (len(in_verb) >= TAKT_MIN_EREIGNISSE - 1
                            and len(in_verb) >= TAKT_VERB_MIN_ANTEIL * len(t)):
                        d_s, bezug_hier = in_verb, "verbindung"
                    else:
                        bezug_hier = bezug
                else:
                    bezug_hier = bezug
                zeile = {
                    "condition": a.condition, "run": a.run,
                    "konfiguration": a.konfiguration, "rolle": a.rolle,
                    "umfang": umfang, "kanal": kanal, "traeger": traeger,
                    "mechanismus": mechanismus, "ereignisse": len(t),
                    "verbindungen": len(pd.unique(gruppe)) if gruppe is not None else "",
                    "anteil_takt_aufbau": takt_aufbau,
                    "rate_pro_h": round(len(t) / dauer_s * 3600, 3),
                    "bezug": bezug_hier, "abstaende": len(d_s),
                }
                if len(d_s):
                    median = float(np.median(d_s))
                    q25, q75 = (float(np.quantile(d_s, q)) for q in (0.25, 0.75))
                    streuung = (q75 - q25) / median if median > 0 else float("nan")
                    zeile |= {"periode_s": round(median, 3), "periode_q25_s": round(q25, 3),
                              "periode_q75_s": round(q75, 3),
                              "streuung_rel": round(streuung, 4),
                              "taktfest": bool(streuung <= TAKT_STREUUNG_MAX)}
                else:
                    zeile |= dict.fromkeys(["periode_s", "periode_q25_s", "periode_q75_s",
                                            "streuung_rel"], "") | {"taktfest": False}
                for n in FENSTERLAENGEN_S:
                    zeile[f"p_fenster_{n}s"] = fenster_anteil(t, frei, n * 10**9)
                zeilen.append(zeile)

    katalog = pd.DataFrame(zeilen)
    for a in aufnahmen:
        a.takte = katalog[(katalog["condition"] == a.condition) & (katalog["run"] == a.run)]
    drucke_takte(aufnahmen, zeilen)
    return zeilen


def drucke_takte(aufnahmen: list[Aufnahme], zeilen: list[dict]) -> None:
    """Zusammenfassung von T: je Mechanismus eine Zeile ueber alle Runs.
    Periode und Fensteranteile als Median ueber die Runs mit Beleg; die
    Langzeitaufnahmen bestimmen das nicht allein, weil jede Aufnahme eine
    Stimme hat."""
    def drucke(t: pd.DataFrame) -> None:
        print(t.to_string(float_format=lambda x: f"{x:.2f}", na_rep="-")
              .replace("\n", "\n   ").join(["   ", ""]))

    tk = pd.DataFrame(zeilen)
    tk = tk[tk["umfang"] == "ohne_sonderintervalle"].copy()
    fenster = [f"p_fenster_{n}s" for n in FENSTERLAENGEN_S]
    for spalte in ["periode_s", "streuung_rel"] + fenster:
        tk[spalte] = pd.to_numeric(tk[spalte], errors="coerce")
    n_runs = len(aufnahmen)
    t = tk.groupby(["kanal", "traeger", "mechanismus"], sort=False).agg(
        runs=("run", "size"), taktfest=("taktfest", "sum"),
        bezug=("bezug", lambda x: x.mode().iloc[0]),
        verb=("verbindungen", lambda x: pd.to_numeric(x, errors="coerce").median()),
        periode_s=("periode_s", "median"), streuung=("streuung_rel", "median"),
        **{f"P{n}s": (f"p_fenster_{n}s", "median") for n in FENSTERLAENGEN_S})
    t["runs"] = t["runs"].astype(str) + f"/{n_runs}"

    print("\n   T  Taktkatalog (Umfang ohne_sonderintervalle)")
    print(f"   {len(t)} Reihen in mindestens einem Run; taktfest = Zahl der Runs mit "
          f"Streuung bis {TAKT_STREUUNG_MAX:.0%};")
    print("   Periode, Streuung und Fensteranteile als Median ueber die Runs mit Beleg.")
    fest = t[t["taktfest"] > 0].sort_values(["kanal", "periode_s"], ascending=[False, True])
    print(f"\n   Taktfeste Mechanismen ({len(fest)}), nach Periode sortiert; "
          f"P<n>s = Anteil der Fenster von n s, die den Mechanismus enthalten")
    drucke(fest)
    rest = t[t["taktfest"] == 0]
    print(f"\n   Nicht taktfest in irgendeinem Run: {len(rest)} Reihen. Die haeufigsten "
          f"(nach Fensteranteil bei {FENSTERLAENGEN_S[-1]} s):")
    drucke(rest.sort_values(f"P{FENSTERLAENGEN_S[-1]}s", ascending=False).head(12))


def wiederkehrende_klassen(aufnahmen: list[Aufnahme]) -> tuple[set[tuple[str, str]], str]:
    """Bezugsliste fuer KR: welche Blockklassen auf eth0 gehoeren zum
    wiederkehrenden Hintergrund?

    Eine Klasse (Dienst, robuste Klasse) steht auf der Liste, wenn sie in
    mindestens einer Aufnahme taktfest ist. Mindestens eine und nicht jede,
    weil ein kurzer Run einen langsamen Takt gar nicht belegen kann.

    Aus welchem Umfang taktfest gelesen wird, haengt von der Reihe ab (siehe
    t_taktkatalog): fuer schnelle Reihen aus ohne_sonderintervalle, damit ein
    Sonderfall wie die Fehlerschleife des Clients (taktfest mit 1,25 s, aber
    nur innerhalb ihres Sonderintervalls) nicht zum Hintergrund wird. Fuer
    langsame Reihen aus alles: langsam ist eine Reihe, deren Periode im
    Umfang alles laenger ist als der typische Abstand zwischen zwei
    Sonderintervallen der Aufnahme (Median der freien Abschnitte; ohne
    Sonderintervalle die ganze Aufnahme).

    Rueckgabe: die Liste und ein Satz dazu fuer die Ausgabe.
    """
    liste, langsam = set(), 0
    for a in aufnahmen:
        if a.takte is None:
            raise ValueError(f"{a.name}: KR braucht den Taktkatalog (T)")
        sperren = vereinige([(i["von_ns"], i["bis_ns"]) for i in a.sonderintervalle])
        frei, beginn = [], a.valid_from_ns
        for von, bis in sperren:
            if von > beginn:
                frei.append(von - beginn)
            beginn = max(beginn, bis)
        frei.append(a.valid_to_ns - beginn)
        typisch_s = float(np.median(frei)) / 1e9

        t = a.takte[(a.takte["kanal"] == "eth0")
                    & a.takte["mechanismus"].str.startswith("block ")]
        alles = t[t["umfang"] == "alles"].set_index(["traeger", "mechanismus"])
        ohne = t[t["umfang"] == "ohne_sonderintervalle"].set_index(["traeger", "mechanismus"])
        for schluessel, zeile in alles.iterrows():
            periode = pd.to_numeric(zeile["periode_s"], errors="coerce")
            ist_langsam = bool(periode > typisch_s)
            quelle = zeile if ist_langsam else (ohne.loc[schluessel]
                                                if schluessel in ohne.index else None)
            if quelle is not None and bool(quelle["taktfest"]):
                liste.add((schluessel[0], schluessel[1].removeprefix("block ")))
                langsam += ist_langsam
    return liste, (f"{len(liste)} Blockklassen, taktfest in mindestens einer Aufnahme; "
                   f"{langsam} Eintraege je Aufnahme aus dem Umfang alles, weil ihre Periode "
                   f"ueber dem typischen Abstand der Sonderintervalle liegt")


def kr_kandidatenrate(aufnahmen: list[Aufnahme]) -> list[dict]:
    """KR: wie oft schlaegt ein Kandidatengenerator ohne Ereignis an?

    In der Baseline ist jeder Kandidat ein Fehlkandidat. Je Generator, Run
    und Umfang: Kandidaten und Kandidaten je Stunde.

    Generatoren je Sicht:
        A1  zigbee_laenge   Datenframe eines Sensorknotens (jeder Sender
                            ausser dem Koordinator) mit der Laenge eines
                            Ereignisframes (KANDIDAT_LAENGEN_B)
        A3  lp_zyklus       Verbindung auf tcp_8444, deren Folge der robusten
                            Blockklassen nicht der Leerlaufzyklus ist. Der
                            Leerlaufzyklus ist die haeufigste Folge ueber alle
                            Aufnahmen; angeschnittene Verbindungen zaehlen
                            nicht. Verankert wird am ersten Block, der vom
                            Leerlaufzyklus abweicht, nicht am Beginn der
                            Verbindung: die Abweichung ist das, was ein
                            Beobachter als Erstes sieht, und bei einer
                            Meldung liegt sie rund 30 s nach dem Aufbau
        A2  cloud_block     Block auf tcp_443 ausserhalb des wiederkehrenden
                            Hintergrunds; findet sich keiner, ist das selbst
                            ein Ergebnis. Hintergrund ist
                              - jeder Block einer Takt-Verbindung (Spalte
                                takt_verbindung), gleich welcher Groesse: der
                                Aufbau der Takt-Verbindung hat mehrere
                                Formen, und keine davon ist ein Kandidat
                              - jeder Block, dessen robuste Klasse auf der
                                Bezugsliste steht (wiederkehrende_klassen)
                              - Bloecke ohne Nutzlast, angeschnittene und
                                reine Wiederholungsbloecke

    BEZUGSLISTE. Sie stammt aus dem Taktkatalog aller geladenen Aufnahmen.
    taktfest wird fuer schnelle Reihen aus dem Umfang ohne_sonderintervalle
    gelesen, fuer langsame aus dem Umfang alles; die Grenze und der Grund
    stehen in wiederkehrende_klassen.

    Die Zeitpunkte der Kandidaten sind die an Frames bzw. Bloecken
    verankerten Hard Negatives: gleiche Verankerung wie die Ereignisfenster.
    Sie stehen mit einer Beschreibung in KANDIDATEN_ZEITPUNKTE_CSV und an
    Aufnahme.kandidaten. Bei A1 ist die Beschreibung die Signatur des
    Austauschs, zu dem der Frame gehoert (Z3).

    Kandidaten in Sonderintervallen zaehlen im Umfang alles mit und sind in
    der Zeitpunkt-Datei gekennzeichnet.
    Abnehmer: Problem B, Negativklasse.
    """
    bezug, bezug_text = wiederkehrende_klassen(aufnahmen)
    zyklen_alle = []
    for a in aufnahmen:
        if a.bloecke is None or a.austausch is None:
            raise ValueError(f"{a.name}: KR braucht Aufnahme.bloecke (E2) und "
                             f"Aufnahme.austausch (Z3)")
        lp = a.bloecke[a.bloecke["dienst"] == "tcp_8444"]
        z = lp.groupby("verbindung", sort=False).agg(
            von_ns=("von_ns", "min"), folge=("klasse_robust", " > ".join),
            klassen=("klasse_robust", list), beginne=("von_ns", list),
            mit_syn=("mit_syn", "any"), mit_ende=("mit_ende", "any"),
            im_sonderintervall=("im_sonderintervall", "any"))
        zyklen_alle.append(z[z["mit_syn"] & z["mit_ende"]])
    alle = pd.concat(zyklen_alle)
    leerlauf = alle["folge"].value_counts().idxmax() if len(alle) else None

    zeilen, zeitpunkte = [], []
    for a, zyklen in zip(aufnahmen, zyklen_alle):
        z = a.zigbee
        arten = {}                      # Sonderintervall-Arten je Zeitpunkt, fuer die Ausgabe

        def art_bei(t_ns: int) -> str:
            return "|".join(sorted({i["art"] for i in a.sonderintervalle
                                    if i["von_ns"] <= t_ns <= i["bis_ns"]}))

        teile = []
        # --- A1 ---
        f = z[(z["rahmenart"] == "daten") & (z["sender_rolle"] != "koordinator")
              & z["frame_len"].isin(KANDIDAT_LAENGEN_B)]
        signatur = []
        for t_ns, rolle in zip(f["epoch_ns"], f["sender_rolle"]):
            treffer = a.austausch[(a.austausch["knoten"] == rolle)
                                  & (a.austausch["von_ns"] <= t_ns)
                                  & (a.austausch["bis_ns"] >= t_ns)]
            signatur.append(treffer["signatur"].iloc[0] if len(treffer) else "")
        teile.append(pd.DataFrame({
            "generator": "zigbee_laenge", "sicht": "A1", "von_ns": f["epoch_ns"].to_numpy(),
            "beschreibung": [f"{l} B, {s}" for l, s in zip(f["frame_len"], signatur)]}))
        # --- A3 ---
        ab = zyklen[zyklen["folge"] != leerlauf]
        soll = leerlauf.split(" > ") if leerlauf else []
        anker = []
        for klassen, beginne in zip(ab["klassen"], ab["beginne"]):
            stelle = next((i for i, k in enumerate(klassen)
                           if i >= len(soll) or k != soll[i]), len(klassen) - 1)
            anker.append(int(beginne[stelle]))
        teile.append(pd.DataFrame({
            "generator": "lp_zyklus", "sicht": "A3", "von_ns": np.array(anker, dtype="int64"),
            "beschreibung": ab["folge"].to_numpy()}))
        # --- A2 ---
        bl = a.bloecke
        c = bl[(bl["dienst"] == "tcp_443") & ~bl["takt_verbindung"] & ~bl["angeschnitten"]
               & ~bl["nur_wiederholung"]
               & ((bl["nutzlast_vom_controller"] + bl["nutzlast_zum_controller"]) > 0)]
        c = c[[("tcp_443", k) not in bezug for k in c["klasse_robust"]]]
        teile.append(pd.DataFrame({
            "generator": "cloud_block", "sicht": "A2", "von_ns": c["von_ns"].to_numpy(),
            "beschreibung": c["klasse_robust"].to_numpy()}))

        kand = pd.concat(teile, ignore_index=True).sort_values("von_ns", ignore_index=True)
        kand["sonderintervall"] = [art_bei(int(t)) for t in kand["von_ns"]]
        a.kandidaten = kand
        for r in kand.itertuples(index=False):
            zeitpunkte.append({
                "condition": a.condition, "run": a.run, "konfiguration": a.konfiguration,
                "generator": r.generator, "sicht": r.sicht, "von_ns": int(r.von_ns),
                "t_rel_s": round((int(r.von_ns) - a.valid_from_ns) / 1e9, 3),
                "utc": utc(r.von_ns), "beschreibung": r.beschreibung,
                "sonderintervall": r.sonderintervall,
            })

        alle_sperren = vereinige([(i["von_ns"], i["bis_ns"]) for i in a.sonderintervalle])
        fenster_ns = a.valid_to_ns - a.valid_from_ns
        hat_lp = bool((a.eth["dienst"] == "tcp_8444").any())
        for umfang in UMFAENGE:
            sperren = alle_sperren if umfang == "ohne_sonderintervalle" else []
            dauer_s = (fenster_ns - sum(b - v for v, b in sperren)) / 1e9
            k = kand[kand["sonderintervall"] == ""] if sperren else kand
            for generator, sicht in (("zigbee_laenge", "A1"), ("cloud_block", "A2"),
                                     ("lp_zyklus", "A3")):
                if generator == "lp_zyklus" and not hat_lp:
                    continue                 # Sicht A3 gibt es ohne lokalen Client nicht
                n = int((k["generator"] == generator).sum())
                zeilen.append({
                    "condition": a.condition, "run": a.run,
                    "konfiguration": a.konfiguration, "rolle": a.rolle,
                    "umfang": umfang, "generator": generator, "sicht": sicht,
                    "dauer_s": round(dauer_s, 3), "kandidaten": n,
                    "kandidaten_pro_h": round(n / dauer_s * 3600, 3),
                })

    if zeitpunkte:
        schreibe_csv(KANDIDATEN_ZEITPUNKTE_CSV, zeitpunkte)
    drucke_kandidaten(aufnahmen, zeilen, zeitpunkte, bezug, bezug_text, leerlauf)
    return zeilen


def drucke_kandidaten(aufnahmen: list[Aufnahme], zeilen: list[dict], zeitpunkte: list[dict],
                      bezug: set[tuple[str, str]], bezug_text: str, leerlauf: str | None
                      ) -> None:
    def drucke(t: pd.DataFrame) -> None:
        print(t.to_string(float_format=lambda x: f"{x:.2f}", na_rep="-")
              .replace("\n", "\n   ").join(["   ", ""]))

    print("\n   KR  Kandidatenrate")
    print(f"   A1: Laenge {', '.join(str(l) for l in KANDIDAT_LAENGEN_B)} B von einem "
          f"Sensorknoten")
    print(f"   A3: Leerlaufzyklus auf tcp_8444 = {leerlauf}")
    print(f"   A2: Bezugsliste aus dem Taktkatalog: {bezug_text}")
    print("       auf tcp_443: " + ", ".join(sorted(k for d, k in bezug if d == "tcp_443")))

    kr = pd.DataFrame(zeilen)
    kr["aufnahme"] = kr["condition"] + "/" + kr["run"]
    reihenfolge = [a.name for a in aufnahmen]
    kr["zelle"] = (kr["kandidaten"].astype(str) + " ("
                   + kr["kandidaten_pro_h"].map(lambda x: f"{x:.2f}") + ")")
    kr["spalte"] = kr["sicht"] + " " + kr["generator"] + ", " + kr["umfang"].str.replace(
        "ohne_sonderintervalle", "ohne S.")
    t = (kr.pivot(index="aufnahme", columns="spalte", values="zelle")
         .reindex(reihenfolge).fillna("-"))
    t.insert(0, "Konf.", [a.konfiguration for a in aufnahmen])
    print("\n   Kandidaten (je Stunde), je Generator und Umfang; '-' = die Sicht gibt es "
          "in der Konfiguration nicht")
    drucke(t)

    zp = pd.DataFrame(zeitpunkte)
    if len(zp):
        zp["aufnahme"] = zp["condition"] + "/" + zp["run"]
        zp["wo"] = np.where(zp["sonderintervall"] == "", "frei", zp["sonderintervall"])
        for generator, g in zp.groupby("generator", sort=False):
            print(f"\n   {generator}: was die Kandidaten sind (Beschreibung, Lage, Anzahl je "
                  f"Konfiguration); die 12 haeufigsten")
            drucke(pd.crosstab([g["beschreibung"], g["wo"]], g["konfiguration"])
                   .assign(gesamt=lambda x: x.sum(axis=1))
                   .sort_values("gesamt", ascending=False).head(12))
    print(f"\n   {len(zp)} Kandidaten in {KANDIDATEN_ZEITPUNKTE_CSV}")


def k1_kanalkopplung(aufnahmen: list[Aufnahme]) -> list[dict]:
    """K1: wie oft folgt auf einen Zigbee-Zeitpunkt zufaellig eth0-Verkehr?

    In der Baseline gibt es kein Ereignis. Folgt auf einen Funkframe trotzdem
    Verkehr auf eth0, ist das Zufall oder ein Mechanismus des Ruhezustands.
    Beides muss bekannt sein, bevor "Funkframe mit Folgeverkehr" als Merkmal
    oder "Funkframe ohne Folgeverkehr" als IDS-Regel etwas bedeutet.

    ANKER auf der Funkseite:
        zufall            ein beliebiger Zeitpunkt. Wird nicht ausgewuerfelt,
                          sondern exakt gerechnet (fenster_anteil): der
                          Anteil aller Zeitpunkte, auf die innerhalb der
                          Toleranz ein Block folgt
        kandidat          die Zigbee-Kandidaten aus KR (Laenge eines
                          Ereignisframes)
        austausch_<knoten> jeder Austausch eines Sensorknotens mit dem
                          Koordinator (Z3), verankert an seinem ersten Frame.
                          Das sind die Hard Negatives der Funkseite; sie
                          kommen oft genug vor, um eine Rate zu tragen

    FOLGE auf eth0, je Sicht (gezaehlt wird der Beginn eines Blocks aus E2):
        a2_jeder          irgendein Block eines unter A2 sichtbaren Dienstes
        a2_kandidat       ein Kandidat des Generators cloud_block aus KR
        a3_jeder          irgendein Block auf tcp_8444
        a3_kandidat       ein Kandidat des Generators lp_zyklus aus KR
    Die Sicht A3 gibt es nur in Aufnahmen mit lokalem Client.

    Je Run, Umfang, Anker, Folge und Toleranz (KOPPLUNG_TOLERANZEN_S): Zahl
    der Anker, Zahl der Anker mit Folge, Rate. Die Rate des Ankers zufall ist
    der Vergleichswert: liegt ein anderer Anker deutlich darueber, koppeln die
    Kanaele schon im Ruhezustand.

    Verglichen wird nur innerhalb einer Aufnahme und nahe am Anker: die Uhren
    beider Kanaele laufen auseinander. Gezaehlt wird nur Verkehr NACH dem
    Anker. Ausgegeben wird eine Rate, kein Latenzwert.
    Abnehmer: Cross-Layer-Merkmale (Vergleichswert fuer die Ereignisanalyse),
    IDS-Regel zum fehlenden Folgeverkehr.
    """
    zeilen = []
    for a in aufnahmen:
        if a.kandidaten is None or a.bloecke is None or a.austausch is None:
            raise ValueError(f"{a.name}: K1 braucht Aufnahme.kandidaten (KR), "
                             f"Aufnahme.bloecke (E2) und Aufnahme.austausch (Z3)")
        bl, kand = a.bloecke, a.kandidaten
        folgen = {
            "a2_jeder": bl.loc[bl["dienst"].map(DIENSTE_A2).fillna(False).astype(bool),
                               "von_ns"],
            "a2_kandidat": kand.loc[kand["generator"] == "cloud_block", "von_ns"],
        }
        if (bl["dienst"] == "tcp_8444").any():
            folgen["a3_jeder"] = bl.loc[bl["dienst"] == "tcp_8444", "von_ns"]
            folgen["a3_kandidat"] = kand.loc[kand["generator"] == "lp_zyklus", "von_ns"]
        folgen = {name: np.sort(z.to_numpy(dtype="int64")) for name, z in folgen.items()}

        anker = {"kandidat": kand.loc[kand["generator"] == "zigbee_laenge", "von_ns"]}
        for knoten, g in a.austausch.groupby("knoten", sort=False):
            anker[f"austausch_{knoten}"] = g["von_ns"]
        anker = {name: z.to_numpy(dtype="int64") for name, z in anker.items()}

        alle_sperren = vereinige([(i["von_ns"], i["bis_ns"]) for i in a.sonderintervalle])
        for umfang in UMFAENGE:
            sperren = alle_sperren if umfang == "ohne_sonderintervalle" else []
            frei, beginn = [], a.valid_from_ns
            for von, bis in sperren:
                if von > beginn:
                    frei.append((beginn, von))
                beginn = max(beginn, bis)
            if beginn < a.valid_to_ns:
                frei.append((beginn, a.valid_to_ns))

            def im_umfang(zeiten: np.ndarray) -> np.ndarray:
                if not sperren or not len(zeiten):
                    return zeiten
                return zeiten[ausserhalb_sonderintervalle(
                    a, pd.DataFrame({"epoch_ns": zeiten})).to_numpy()]

            for folge, b_zeiten in folgen.items():
                b_frei = im_umfang(b_zeiten)
                for toleranz in KOPPLUNG_TOLERANZEN_S:
                    tol_ns = int(toleranz * 1e9)
                    basis = {"condition": a.condition, "run": a.run,
                             "konfiguration": a.konfiguration, "rolle": a.rolle,
                             "umfang": umfang, "folge": folge, "toleranz_s": toleranz}
                    zeilen.append(basis | {
                        "anker": "zufall", "anker_n": "", "mit_folge": "",
                        "rate": fenster_anteil(b_frei, frei, tol_ns)})
                    for name, zeiten in anker.items():
                        t = im_umfang(zeiten)
                        # Folge, wenn ein Block in (t, t + Toleranz] beginnt
                        treffer = (np.searchsorted(b_frei, t + tol_ns, side="right")
                                   > np.searchsorted(b_frei, t, side="right"))
                        zeilen.append(basis | {
                            "anker": name, "anker_n": len(t), "mit_folge": int(treffer.sum()),
                            "rate": round(float(treffer.mean()), 4) if len(t) else ""})

    drucke_kopplung(aufnahmen, zeilen)
    return zeilen


def drucke_kopplung(aufnahmen: list[Aufnahme], zeilen: list[dict]) -> None:
    """Zusammenfassung von K1 je Konfiguration. Zufall: Median der Raten ueber
    die Runs. Andere Anker: Treffer und Anker ueber die Runs der Konfiguration
    addiert, weil ein kurzer Run nur eine Handvoll Anker hat; die Rate eines
    einzelnen Runs waere dort 0 oder 1."""
    def drucke(t: pd.DataFrame) -> None:
        print(t.to_string(float_format=lambda x: f"{x:.3f}", na_rep="-")
              .replace("\n", "\n   ").join(["   ", ""]))

    k = pd.DataFrame(zeilen)
    k = k[k["umfang"] == "ohne_sonderintervalle"].copy()
    k["rate"] = pd.to_numeric(k["rate"], errors="coerce")
    for spalte in ("anker_n", "mit_folge"):
        k[spalte] = pd.to_numeric(k[spalte], errors="coerce")
    print("\n   K1  Kanalkopplung (Umfang ohne_sonderintervalle)")
    print("   Anteil der Anker, auf die innerhalb der Toleranz ein Block auf eth0 folgt. "
          "zufall = Vergleichswert.")
    for folge, f in k.groupby("folge", sort=False):
        zufall = (f[f["anker"] == "zufall"]
                  .pivot_table(index="toleranz_s", columns="konfiguration", values="rate",
                               aggfunc="median"))
        zufall.columns = [f"zufall {c}" for c in zufall.columns]
        rest = f[f["anker"] != "zufall"].groupby(["toleranz_s", "anker"])[
            ["mit_folge", "anker_n"]].sum()
        rest["rate"] = rest["mit_folge"] / rest["anker_n"]
        rest["zelle"] = (rest["rate"].map(lambda x: f"{x:.3f}") + " ("
                         + rest["mit_folge"].astype(int).astype(str) + "/"
                         + rest["anker_n"].astype(int).astype(str) + ")")
        tabelle = zufall.join(rest["zelle"].unstack("anker"))
        print(f"\n   Folge {folge}: Zufall je Konfiguration (Median ueber die Runs); "
              f"Anker ueber alle Runs (Treffer/Anker)")
        drucke(tabelle)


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
        ("A2", "zufallsfolge 2 s, jeder block", "Anteil", "K1", zufall("a2_jeder", 2)),
        ("A2", "zufallsfolge 2 s, kandidat", "Anteil", "K1", zufall("a2_kandidat", 2)),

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
        ("A3", "zufallsfolge 2 s, jeder block", "Anteil", "K1", zufall("a3_jeder", 2)),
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


if __name__ == "__main__":
    main()
