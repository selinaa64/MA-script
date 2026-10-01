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

STAND: Grundgeruest. Einlesen, Einordnen, Pruefen der Eingabe und Inventar
sind fertig. Alle uebrigen Schritte sind Platzhalter mit festgelegter Aufgabe,
Ausgabe und Reihenfolge; sie loesen NotImplementedError aus, und der Durchlauf
meldet sie als "offen". features/ und models/ duerfen nach dieser Analyse
angepasst werden - die Ergebnisse sind echte Entwurfsgrundlage, keine
Nachbegruendung.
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
POLLFOLGEN_CSV = OUT_DIR / "baseline_zigbee_pollfolgen.csv"
AUSTAUSCH_CSV = OUT_DIR / "baseline_zigbee_austausch.csv"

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
            "zeiten": zeiten, "name": name,
            "syn": bool(syn[g.index].any()), "synack": bool(synack[g.index].any()),
            "abbau_ab": int(g.loc[abbau[g.index], "epoch_ns"].min())
            if abbau[g.index].any() else None,
        })
    ist_takt = [v["syn"] and taktname is not None and v["name"] == taktname
                for v in verbindungen]
    takt_beginne = [int(v["zeiten"][0]) for v, t in zip(verbindungen, ist_takt) if t]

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

def zerlege_in_bloecke(zeiten_ns: pd.Series, luecke_s: float) -> pd.Series:
    """Hilfsfunktion: Blocknummer je Paket. Eine Pause ueber luecke_s beginnt
    einen neuen Block.

    Die Schwelle wird je Kanal und Dienst aus der Verteilung der Paketabstaende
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

def e2_blockstruktur(aufnahmen: list[Aufnahme]) -> list[dict]:
    """E2: in welchen Bloecken laeuft der Verkehr je Dienst?

    Je Run und Dienst die Bloecke mit Beginn, Dauer, Paketen UND Bytes. Beide
    Groessen sind noetig: ein Takt kann nach Bytes eindeutig und nach
    Paketzahl unsichtbar sein.

    Daraus je Dienst:
        tcp_8444  Leerlaufzyklus des Long-Polls: Laenge, Pakete, Bytes
        tcp_443   wiederkehrende Bloecke und ihre Groessenklassen

    Abnehmer: T (Takte), KR (Leerlaufmuster als Bezug), Merkmale.
    """
    raise NotImplementedError


def e3_verbindungsverhalten(aufnahmen: list[Aufnahme]) -> list[dict]:
    """E3: wie verhalten sich die Verbindungen je Dienst?

    Je Run und Dienst, bezogen auf die Stunde: neue Verbindungen (SYN),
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

    Fuehrt die Takte aus Z2, Z3 und E2 zusammen. Je Mechanismus: Kanal, Dienst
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
        A3  Transaktion auf tcp_8444 ausserhalb des Leerlaufmusters
        A2  Block auf tcp_443 ausserhalb der wiederkehrenden Bloecke;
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

    Vergleicht die Kennzahlen je Run aus U1, Z2 bis Z4, E2, E3, T und KR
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
        if datei and ergebnis:
            schreibe_csv(OUT_DIR / datei, ergebnis)
            print(f"   {kuerzel:<4}{schritt.__name__:<30}{OUT_DIR / datei}")
        else:
            print(f"   {kuerzel:<4}{schritt.__name__:<30}fertig")


if __name__ == "__main__":
    main()
