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

AUSGABE
    pipeline_output/analysis_new/baseline/baseline_runs.csv

STAND: Grundgeruest. Einlesen, Einordnen und Pruefen (S1) sind fertig; die
uebrigen Schritte sind als leere Funktionen angelegt und werden gemeinsam
gefuellt. features/ und models/ duerfen nach dieser Analyse angepasst
werden - die Ergebnisse sind echte Entwurfsgrundlage, keine Nachbegruendung.
"""

from __future__ import annotations

import csv
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import OUTPUT_ROOT, PREPARED_DIR, PREPARED_ETH_DIR, PREPARED_ZIGBEE_DIR

RUN_INDEX_CSV = PREPARED_DIR / "run_index.csv"
TRAFFIC_VOLUME_CSV = OUTPUT_ROOT / "analysis" / "traffic_volume.csv"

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
# ANALYSESCHRITTE - werden gemeinsam gefuellt
# =============================================================================
# Reihenfolge und Begruendung siehe KONZEPT.md in diesem Ordner.
# Jeder Schritt bekommt dieselbe Signatur, damit die Ereignisanalyse ihn
# spaeter unveraendert auf Ereignisaufnahmen anwenden kann.

def s2_ereignisfreiheit(aufnahmen: list[Aufnahme]) -> None:
    """Sind die Baselines wirklich ereignisfrei? API (B/D/LONG/SESSION) bzw.
    52-B-Frames ausserhalb des 2-h-Rasters (A/C/LONG-A)."""


def s3_sonderintervalle(aufnahmen: list[Aufnahme]) -> None:
    """Update-Download und Client-Fehlerschleife in B-LONG, App-Phase in
    B-SESSION: markieren, nicht loeschen."""


def s4_zeitliche_stabilitaet(aufnahmen: list[Aufnahme]) -> None:
    """August gegen September: B-A (14.08.) gegen B-LONG-A (16.09.)."""


def t_taktkatalog(aufnahmen: list[Aufnahme]) -> None:
    """Alle periodischen Mechanismen beider Kanaele mit Periode, Streuung und
    Wahrscheinlichkeit, in ein 40-s-Fenster zu fallen."""


def z1_zusammensetzung(aufnahmen: list[Aufnahme]) -> None:
    """Zigbee: Anteile der Rahmentypen und Kommandos je Run."""


def z2_knoten_und_takte(aufnahmen: list[Aufnahme]) -> None:
    """Zigbee: Sender, Poll-Takte und groesste Pause je Knoten."""


def z3_laengen(aufnahmen: list[Aufnahme]) -> None:
    """Zigbee: Laengeninventar, 52-B-Frames ohne Ereignis."""


def z4_zaehlerkontinuitaet(aufnahmen: list[Aufnahme]) -> None:
    """Zigbee: Frame-Counter je Quellgeraet, Luecken, Wiederholungen."""


def e1_dienste_und_gegenstellen(aufnahmen: list[Aufnahme]) -> None:
    """eth0: Protokolle, Ports, Gegenstellen je Konfiguration."""


def e2_blockstruktur(aufnahmen: list[Aufnahme]) -> None:
    """eth0: Bloecke je Port nach Bytes UND Paketen (korrigiert [3])."""


def e3_verbindungsverhalten(aufnahmen: list[Aufnahme]) -> None:
    """eth0: Handshakes, RST/SYN, TCP-Wiederholungen je Stunde."""


def k1_kanalkopplung(aufnahmen: list[Aufnahme]) -> None:
    """Beide Kanaele: gibt es in der Baseline eine Kopplung?"""


def f1_fensterprofil(aufnahmen: list[Aufnahme]) -> None:
    """Merkmalsverteilung in 40-s-Fenstern, Referenz fuer Ereignisse und IDS."""


def f2_konfigurationstest(aufnahmen: list[Aufnahme]) -> None:
    """Welche Merkmale verraten die Konfiguration statt des Ereignisses?"""


# =============================================================================
# DURCHLAUF
# =============================================================================

def main() -> None:
    aufnahmen = lade_baselines()

    fehler = pruefe(aufnahmen)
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


if __name__ == "__main__":
    main()
