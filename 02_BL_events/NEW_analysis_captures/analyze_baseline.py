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
import sys
from dataclasses import dataclass, field
from pathlib import Path

import matplotlib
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

OUT_DIR = OUTPUT_ROOT / "analysis_new" / "baseline"
BASELINE_RUNS_CSV = OUT_DIR / "baseline_runs.csv"
ZIGBEE_INVENTAR_CSV = OUT_DIR / "zigbee_inventar.csv"
ETH_INVENTAR_CSV = OUT_DIR / "eth_inventar.csv"
ZEITVERLAUF_DIR = OUT_DIR / "zeitverlauf"
ZEITVERLAUF_UEBERSICHT_CSV = ZEITVERLAUF_DIR / "zeitverlauf_uebersicht.csv"

# Zeitraster des Zeitverlaufs (U1 Teil 3), ganzzahlig in ns. Kurze Runs
# (15 min) in 10-s-Abschnitten, Langzeitaufnahmen in 60-s-Abschnitten: bei
# 24 h ergaeben 10 s ueber 8600 Punkte je Reihe, die kein Bild mehr aufloest.
BIN_KURZ_NS = 10 * 10**9
BIN_LANG_NS = 60 * 10**9

# Feste Reihenfolge und Farben der Reihen in Tabellen und Bildern, damit
# dieselbe Rolle bzw. derselbe Dienst in jedem Bild gleich aussieht. Farben
# nach Okabe und Ito (2008), fuer Farbfehlsichtigkeit unterscheidbar.
ZIGBEE_ROLLEN = ["koordinator", "bewegung", "kontakt", "unbekannt", "ack"]
DIENSTE = ["tcp_443", "dns_53", "ntp_123", "nicht_ip", "sonstige", "tcp_8444",
           "messrechner"]   # = DIENSTE_A2 (steht weiter unten) plus messrechner
FARBEN = {
    "koordinator": "#0072B2", "bewegung": "#E69F00", "kontakt": "#009E73",
    "unbekannt": "#CC79A7", "ack": "#999999",
    "tcp_443": "#0072B2", "tcp_8444": "#D55E00", "dns_53": "#009E73",
    "ntp_123": "#CC79A7", "nicht_ip": "#E69F00", "sonstige": "#56B4E9",
    "messrechner": "#999999",
}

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

# Dienste des eth0-Inventars (U1) und ihre Sichtbarkeit unter A2. Feiner als
# noetig wird hier nicht getrennt; was genau in nicht_ip und sonstige steckt,
# steht in der Spalte protokoll.
#   nicht_ip     kein IPv4: ARP und IPv6. Die Extraktion liest nur IPv4-Felder,
#                deshalb hat auch IPv6 hier keine Adresse
#   sonstige     IPv4 der Zentrale ausserhalb der vier Dienste (mDNS, DHCP,
#                IGMP, ICMP, weitere Ports)
#   messrechner  ohne Beteiligung der Zentrale, keiner Sicht zugeordnet
DIENSTE_A2 = {
    "tcp_443": True, "dns_53": True, "ntp_123": True,
    "nicht_ip": True, "sonstige": True,
    "tcp_8444": False,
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
        ("Teil 4  Auffaelligkeiten", u1_auffaelligkeiten, None),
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
        befunde += u1_zigbee_einordnen(a, rueckfall)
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
        befunde += u1_eth_einordnen(a)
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
        breite_ns = BIN_LANG_NS if a.rolle == "lang" else BIN_KURZ_NS
        tab = zeitverlauf_tabelle(a, breite_ns)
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


def u1_auffaelligkeiten(aufnahmen: list[Aufnahme]) -> list[dict]:
    """U1 Teil 4: Auffaelligkeiten sammeln. Platzhalter."""
    raise NotImplementedError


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
    Abnehmer: Negativklasse, alle Schritte ab Z2.

    Die Uebernahme in die Pipeline (Sperre oder Sampling-Regel) ist ein
    eigener Schritt in prepare/. Dieses Skript schreibt nur nach analysis_new/.
    """
    raise NotImplementedError


def ausserhalb_sonderintervalle(a: Aufnahme, df: pd.DataFrame) -> pd.Series:
    """Hilfsfunktion: Maske der Zeilen von df, die in keinem Sonderintervall
    von a liegen. Grundlage der Spalte umfang in allen Schritten."""
    raise NotImplementedError


# -----------------------------------------------------------------------------
# Hilfsfunktionen fuer die Schritte ab Z2
# -----------------------------------------------------------------------------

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
