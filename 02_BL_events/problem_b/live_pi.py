#!/usr/bin/env python3
"""Problem B, Live: Anbindung des Trackers an den Zigbee-Sniffer (Raspberry Pi).

Liest Zeilen von tshark (Standardeingabe), gibt sie Frame fuer Frame an den
Streaming-Kern (live_tracker.py) und schreibt Entscheidungen und Diagnose.
Methodisch entscheidet hier nichts: Kandidat, R1, Kontext, Merkmale, Modell,
B0 und B1_trigger sind die eingefrorenen aus docs/problem_b_freeze.md.

AUFRUFE
    Selbsttest ohne Hardware (auf dem Pi zuerst):
        python3 problem_b/live_pi.py --selbsttest
    Derselbe Test, aber die Zeilen kommen vom installierten tshark, das drei
    Aufnahmen des Entwicklungssatzes liest (prueft Version und Feldformat):
        python3 problem_b/live_pi.py --selbsttest --mit-tshark
    Live (wird von problem_b/live_start.sh so gestartet):
        tshark -l -n -i <FIFO> -T fields <TSHARK_OPTIONEN> -e <Feld> ... \\
          | python3 problem_b/live_pi.py --log-dir <Ordner>
    Aufnahme nachspielen, Zeit nur aus den Frames:
        tshark -r <pcap> -T fields <TSHARK_OPTIONEN> -e <Feld> ... \\
          | python3 problem_b/live_pi.py --log-dir <Ordner> --ohne-uhr

EINGABE: eine Zeile je Frame, neun Felder in der Reihenfolge TSHARK_FELDER,
getrennt durch Komma, Werte in doppelten Anfuehrungszeichen oder leer
(tshark -E separator=, -E quote=d). Ein Wireshark-Profil oder der
Netzwerkschluessel werden nicht gebraucht: alle neun Felder stehen
unverschluesselt im Frame.

    Feld               Pflicht  leer erlaubt bei           akzeptierte Schreibweisen
    frame.time_epoch   ja       nie                        Sekunden mit Nachkommastellen
    frame.len          ja       nie                        dezimal
    wpan.frame_type    nein     nicht erkanntem Frame      0x0001 | 0x1 | 1
    wpan.cmd           nein     allem ausser MAC-Kommando  0x04 | 0x4 | 4
    wpan.seq_no        nein     Frame ohne Sequenznummer   dezimal | 0x..
    wpan.pending       nein     nicht erkanntem Frame      True/False | true/false | 1/0
    wpan.src16         nein     ACK, lange Adresse         0x1a2b | 0x1A2B | dezimal
    wpan.dst16         nein     ACK, lange Adresse         wie src16
    zbee.sec.counter   nein     Frame ohne Security-Header dezimal | 0x..
    parse_zeile bringt alles auf die Schreibweise der aufbereiteten Dateien
    (0x0001, 0x04, True/False, 0x1a2b, dezimal). Eine Zeile mit anderer
    Feldzahl oder nicht lesbarem Wert ist ein Parserfehler: sie wird gezaehlt,
    protokolliert (ohne Adressen) und uebersprungen.

WAS LIVE ANDERS IST ALS IM REPLAY
    Funkwiederholung  bestimmt der Tracker aus (Quelle, Frame-Counter) seit
                      dem Start. Ein Frame, dessen Original vor dem Start lag,
                      gilt als Erstsendung
    Knoten im Lauf    k1, k2 ... nach erstem Auftreten seit dem Start; die
                      Nummern gelten nur fuer diesen Lauf
    Zeit              ein Root-Kandidat wird entschieden, wenn ein spaeterer
                      Frame zeigt, dass sein Kontext vorbei ist - oder, wenn
                      kein Frame kommt, durch die Uhr. Frames erreichen den
                      Tracker verzoegert (Sniffer, FIFO, tshark). Die Uhr
                      laeuft deshalb um TRANSPORT_RESERVE_S nach, damit sie
                      nicht entscheidet, bevor die Frames des Kontexts da
                      sind. Der Verzug je Frame (Systemzeit minus
                      Frame-Zeitstempel) wird gemessen und protokolliert

ZWEI ZEITEN JE FRAME
    Zigbee-Zeit          der Zeitstempel des Sniffers (frame.time_epoch). Auf
                         ihr rechnet A1 vollstaendig: Kandidat, R1, Kontext,
                         Merkmale, B1
    Ankunftszeit         die Systemzeit des Pi, zu der die Zeile den Tracker
                         erreicht (ankunft_systemzeit_ns). Sie wird NUR
                         geloggt und NICHT an den Tracker gegeben. Zweck: ein
                         spaeterer Live-Abgleich mit eth0 oder der API, die
                         auf Systemzeit liegen - die Zigbee-Zeit laeuft der
                         Systemzeit um rund -165 ppm voraus
                         (docs/clock_drift_qc.md). Beim Nachspielen
                         (--ohne-uhr) bleibt die Spalte leer

AUSGABE im Ordner --log-dir
    entscheidungen.csv   eine Zeile je Root-Kandidat (ENTSCHEIDUNG_SPALTEN und
                         die 13 Merkmale)
    kandidaten.csv       eine Zeile je Kandidat, auch immediate_followup
    frames_ankunft.csv   eine Zeile je Frame in der Reihenfolge der Aufnahme:
                         Zigbee-Zeit und Ankunftszeit (keine Adresse)
    diagnose.csv         alle DIAGNOSE_TAKT_S Sekunden ein Stand
    parserfehler.log     die ersten PARSERFEHLER_IM_LOG Fehler, Adressen maskiert
    zusammenfassung.json Zaehler und Befund am Ende
    Keine Adresse in irgendeiner Ausgabe.

FEHLERKLASSEN in Meldungen und zusammenfassung.json
    [A] Hardware/Sniffer   [B] tshark/Feldformat   [C] Parser
    [D] Streaming/Puffer   [E] Modell/Pipeline/Umgebung

Nicht enthalten: D8 (Fensterzustand), A2, A3, Schwellen auf
Wahrscheinlichkeiten.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import signal
import subprocess
import sys
import threading
import time
import traceback
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

TSHARK_FELDER = ["frame.time_epoch", "frame.len", "wpan.frame_type", "wpan.cmd",
                 "wpan.seq_no", "wpan.pending", "wpan.src16", "wpan.dst16", "zbee.sec.counter"]
# Dieselben Ausgabeoptionen wie in der Aufbereitung (extract_fields/extract_packets.py)
TSHARK_OPTIONEN = ["-E", "separator=,", "-E", "quote=d", "-E", "occurrence=a",
                   "-E", "aggregator=|"]
ADRESSFELDER = ("wpan.src16", "wpan.dst16")

# Spalten des Replay-Logs (replay_test.py); im Live-Log um Zeitangaben erweitert
LOG_SPALTEN = ["timestamp_candidate", "knoten_im_run", "raw_prediction", "B0_output",
               "B1_output", "zweiter_52_vorhanden", "candidate_to_prediction_latency_s",
               "B1_unterdrueckt", "shock_active_davor", "kontext_vollstaendig"]
ENTSCHEIDUNG_SPALTEN = ["zeit_candidate", "timestamp_candidate", "ankunft_systemzeit_ns",
                        "knoten_im_run", "r1_rolle",
                        "raw_prediction", "B0_output", "B1_output", "B1_unterdrueckt",
                        "shock_active_davor", "state_trigger_ns", "zweiter_52_vorhanden",
                        "timestamp_prediction", "decision_latency_s",
                        "candidate_to_prediction_latency_s", "kontext_vollstaendig"]
KANDIDAT_SPALTEN = ["zeit_candidate", "timestamp_candidate", "ankunft_systemzeit_ns",
                    "knoten_im_run", "r1_rolle"]
FRAME_SPALTEN = ["frame_nr", "zeitstempel_frame_ns", "ankunft_systemzeit_ns"]
DIAGNOSE_SPALTEN = ["zeit", "laufzeit_s", "zeilen", "frames", "parserfehler", "leere_zeilen",
                    "ausser_folge", "kandidaten", "roots", "immediate_followup",
                    "entscheidungen", "puffer_frames", "offene_roots", "verzug_median_s",
                    "verzug_max_s", "frames_spaeter_als_reserve", "rss_mb", "cpu_s"]

# --- technische Parameter der Anbindung (keine Methode, keine Schwelle am Modell) ---
TAKT_S = 0.2                 # so oft schaut die Uhr nach faelligen Entscheidungen
# Die Uhr laeuft um diese Reserve nach. Sie muss groesser sein als der Verzug
# zwischen Funkframe und Ankunft im Tracker (Sniffer, FIFO, dumpcap, tshark).
# 2 s ist eine Annahme mit Abstand zu den Aktualisierungstakten von dumpcap
# und tshark (Bruchteile einer Sekunde); der Smoke-Test misst den Verzug, und
# jeder Frame, der spaeter kommt, wird gezaehlt (frames_spaeter_als_reserve).
# Die Reserve verlaengert nur die Wartezeit bei Funkstille, sie aendert kein
# Merkmal: der Kontext bleibt -0,5 bis +4,5 s um den Kandidaten.
TRANSPORT_RESERVE_S = 2.0
DIAGNOSE_TAKT_S = 10.0       # Abstand der Zeilen in diagnose.csv und im Terminal
KEINE_FRAMES_WARNUNG_S = 20  # die Sensoren fragen alle paar Sekunden ab; so lange
#                              ohne jeden Frame heisst: Sniffer, Kanal oder tshark
PRUEFE_NACH_ZEILEN = 50      # nach so vielen Zeilen wird das Feldformat beurteilt ...
PARSERFEHLER_ANTEIL_ABBRUCH = 0.5   # ... und bei mehr als diesem Fehleranteil abgebrochen
PARSERFEHLER_IM_LOG = 200
FEHLER_KEINE_FRAMES, FEHLER_FORMAT, FEHLER_UMGEBUNG, FEHLER_STREAMING = 4, 3, 2, 5

# Selbsttest: drei Entwicklungsruns (Fenster, Erschuetterung, Bewegung; mit
# R1-Folgekandidaten und B1-Unterdrueckungen). Kein Ergebnis, nur die Pruefung,
# dass diese Umgebung dieselben Entscheidungen liefert wie der Replay-Test.
SELBSTTEST_RUNS = [("E-W-B", "run02"), ("E-S-D", "run02"), ("E-M-B", "run03")]
SELBSTTEST_SPALTEN = ["timestamp_candidate", "knoten_im_run", "raw_prediction", "B0_output",
                      "B1_output", "B1_unterdrueckt"]
MERKMAL_TOLERANZ = 1e-9      # Vergleich der Merkmale im Selbsttest (Rundung beim Schreiben)


class ParserFehler(ValueError):
    """Eine tshark-Zeile laesst sich nicht in einen Frame wandeln."""


class FormatAbbruch(Exception):
    """Die ersten Zeilen sind ueberwiegend nicht lesbar; der Lauf endet."""


def _zahl(text: str, feld: str) -> int:
    try:
        return int(text, 16) if text.lower().startswith("0x") else int(text, 10)
    except ValueError:
        raise ParserFehler(f"{feld}: keine Zahl") from None


def _hex(text: str, stellen: int, feld: str) -> str:
    """'1', '0x1', '0x0001' -> '0x0001' (bei stellen = 4); leer bleibt leer."""
    return "" if text == "" else f"0x{_zahl(text, feld):0{stellen}x}"


def parse_zeile(zeile: str) -> dict:
    """Eine tshark-Zeile (Felder in der Reihenfolge TSHARK_FELDER) in einen
    Frame fuer den Tracker wandeln. Schreibweisen siehe Modulkopf."""
    try:
        werte = next(csv.reader([zeile]))
    except (csv.Error, StopIteration):
        raise ParserFehler("Zeile nicht als CSV lesbar") from None
    if len(werte) != len(TSHARK_FELDER):
        raise ParserFehler(f"{len(werte)} statt {len(TSHARK_FELDER)} Felder")
    w = dict(zip(TSHARK_FELDER, (x.strip() for x in werte)))
    try:
        epoch_ns = int(Decimal(w["frame.time_epoch"]) * 10**9)
    except (InvalidOperation, ValueError):
        raise ParserFehler("frame.time_epoch: keine Zeit in Sekunden") from None
    if w["frame.len"] == "":
        raise ParserFehler("frame.len: leer")
    pending = w["wpan.pending"].lower()
    if pending not in ("", "true", "false", "1", "0"):
        raise ParserFehler("wpan.pending: weder True/False noch 1/0")
    counter = w["zbee.sec.counter"]
    return {
        "epoch_ns": epoch_ns,
        "frame_len": _zahl(w["frame.len"], "frame.len"),
        "wpan_frame_type": _hex(w["wpan.frame_type"], 4, "wpan.frame_type"),
        "wpan_cmd": _hex(w["wpan.cmd"], 2, "wpan.cmd"),
        "wpan_seq_no": str(_zahl(w["wpan.seq_no"], "wpan.seq_no")) if w["wpan.seq_no"] else "",
        "wpan_pending": "" if pending == "" else "True" if pending in ("true", "1") else "False",
        "wpan_src16": _hex(w["wpan.src16"], 4, "wpan.src16"),
        "wpan_dst16": _hex(w["wpan.dst16"], 4, "wpan.dst16"),
        # mehrere Counter in einem Frame ("a|b") bleiben wie in der Aufbereitung stehen
        "zbee_sec_counter": (counter if counter == "" or "|" in counter
                             else str(_zahl(counter, "zbee.sec.counter"))),
    }


def tshark_zeile(frame: dict) -> str:
    """Ein aufbereiteter Frame als Zeile, wie tshark sie schreibt (leere Felder
    ohne Anfuehrungszeichen). Fuer Selbsttest und Replay-Test."""
    t = int(frame["epoch_ns"])
    werte = [f"{t // 10**9}.{t % 10**9:09d}", frame["frame_len"], frame["wpan_frame_type"],
             frame["wpan_cmd"], frame["wpan_seq_no"], frame["wpan_pending"],
             frame["wpan_src16"], frame["wpan_dst16"], frame["zbee_sec_counter"]]
    return ",".join(f'"{v}"' if str(v) != "" else "" for v in werte)


def maskiert(zeile: str) -> str:
    """Die Zeile fuer das Fehlerprotokoll: Adressfelder ersetzt. Laesst sich
    die Zeile nicht in neun Felder teilen, bleiben nur Laenge und Feldzahl."""
    try:
        werte = next(csv.reader([zeile]))
    except (csv.Error, StopIteration):
        werte = []
    if len(werte) != len(TSHARK_FELDER):
        return f"<{len(zeile.rstrip())} Zeichen, {len(werte)} Felder>"
    return ",".join("<adr>" if n in ADRESSFELDER and v else v
                    for n, v in zip(TSHARK_FELDER, werte))


def iso(ns: int) -> str:
    return datetime.fromtimestamp(ns / 1e9).isoformat(timespec="milliseconds")


def lade_pipeline():
    """Tracker und Modell laden. Jeder Fehler hier ist Klasse [E]: Umgebung,
    Dateien oder Modell - nicht Sniffer und nicht tshark."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from live_modell import PARAMETER_JSON, LiveModell
        from live_tracker import LiveTracker
    except ImportError as fehler:
        raise SystemExit(
            f"[E] Umgebung: {fehler}\n    Es fehlt ein Python-Paket oder eine Datei des "
            f"Repos. Gebraucht werden numpy, pandas und matplotlib (fuer analyse_kern); "
            f"scikit-learn wird NICHT gebraucht. Siehe docs/problem_b_live_pi_anleitung.md, "
            f"Schritt 3.") from None
    try:
        modell = LiveModell()
    except (OSError, ValueError, KeyError) as fehler:
        raise SystemExit(f"[E] Modell: {PARAMETER_JSON} nicht lesbar ({fehler}). "
                         f"git pull vollstaendig?") from None
    return LiveTracker, modell


def versionen() -> dict:
    import numpy
    import pandas
    return {"python": platform.python_version(), "numpy": numpy.__version__,
            "pandas": pandas.__version__, "plattform": platform.platform()}


# ---------------------------------------------------------------- Selbsttest
def lies_frames(cond: str, run: str) -> list[dict]:
    """Die aufbereiteten Frames eines Entwicklungsruns, nur die Felder des Trackers."""
    from live_tracker import FRAME_FELDER
    from utils.configs import PREPARED_ZIGBEE_DIR
    with open(PREPARED_ZIGBEE_DIR / cond / run / f"{cond}_{run}_ZIGBEE.csv", newline="",
              encoding="utf-8") as fh:
        return [{s: zeile[s] for s in FRAME_FELDER} for zeile in csv.DictReader(fh)]


def tshark_zeilen_pcap(pcap: Path) -> list[str]:
    """Die Zeilen, die das installierte tshark fuer eine gespeicherte
    Zigbee-Aufnahme schreibt - mit denselben Optionen und Feldern wie live."""
    befehl = ["tshark", "-r", str(pcap), "-n", "-T", "fields", *TSHARK_OPTIONEN]
    for feld in TSHARK_FELDER:
        befehl += ["-e", feld]
    try:
        lauf = subprocess.run(befehl, capture_output=True, text=True)
    except OSError as fehler:
        raise SystemExit(f"[B] tshark laesst sich nicht starten: {fehler}") from None
    if lauf.returncode != 0:
        raise SystemExit(f"[B] tshark bricht ab: {lauf.stderr.strip()[:300]}")
    return lauf.stdout.splitlines()


def tshark_zeilen(cond: str, run: str) -> list[str]:
    """Die tshark-Zeilen der Aufnahme eines Entwicklungsruns."""
    from utils.configs import DATASET_ROOT
    art = "baselines" if cond.startswith("B-") else "events"
    pcap = DATASET_ROOT / art / cond / run / f"{cond}_{run}_ZIGBEE.pcap"
    if not pcap.exists():
        raise SystemExit(f"[E] Aufnahme fehlt: {pcap}")
    return tshark_zeilen_pcap(pcap)


def selbsttest_entscheidungen(cond: str, run: str, LiveTracker, modell,
                              mit_tshark: bool = False) -> list[dict]:
    """Ein Run durch Parser, Tracker und Modell; Zeit nur aus den Frames."""
    zeilen = (tshark_zeilen(cond, run) if mit_tshark
              else [tshark_zeile(frame) for frame in lies_frames(cond, run)])
    tracker = LiveTracker(modell.sage, modell.merkmale)
    for nr, zeile in enumerate(zeilen, 1):
        try:
            tracker.frame(parse_zeile(zeile))
        except ParserFehler as fehler:
            raise SystemExit(f"[B] tshark-Feldformat: Zeile {nr} von {cond}/{run} nicht "
                             f"lesbar ({fehler}): {maskiert(zeile)}") from None
    tracker.abschluss()
    return tracker.entscheidungen


def selbsttest(mit_tshark: bool = False) -> None:
    """Prueft ohne Hardware, dass DIESE Umgebung (Python, numpy, pandas - und
    mit_tshark auch das installierte tshark) fuer drei Entwicklungsruns genau
    die Entscheidungen des Replay-Tests liefert."""
    LiveTracker, modell = lade_pipeline()
    from live_modell import PARAMETER_JSON
    erwartung_csv = PARAMETER_JSON.with_name("selbsttest_erwartung.csv")
    print(f"Selbsttest (ohne Hardware{', Zeilen von tshark' if mit_tshark else ''})   "
          f"{versionen()}")
    try:
        with open(erwartung_csv, newline="", encoding="utf-8") as fh:
            erwartung = list(csv.DictReader(fh))
    except OSError as fehler:
        raise SystemExit(f"[E] {erwartung_csv} fehlt ({fehler}). git pull vollstaendig?")
    fehler_gesamt = 0
    for cond, run in SELBSTTEST_RUNS:
        soll = [z for z in erwartung if (z["condition"], z["run"]) == (cond, run)]
        try:
            ist = selbsttest_entscheidungen(cond, run, LiveTracker, modell, mit_tshark)
        except Exception:
            traceback.print_exc()
            raise SystemExit(f"[E] Pipeline: Absturz in {cond}/{run}. Die Bibliotheken dieser "
                             f"Umgebung verhalten sich anders als bei der Entwicklung.")
        fehler = 0 if len(ist) == len(soll) else 1
        for e, s in zip(ist, soll):
            fehler += sum(str(e[n]) != s[n] for n in SELBSTTEST_SPALTEN)
            for m in modell.merkmale:
                a, b = float(e[m]), float(s[m]) if s[m] != "" else float("nan")
                fehler += not ((a != a and b != b) or abs(a - b) <= MERKMAL_TOLERANZ)
        fehler_gesamt += fehler
        print(f"   {cond}/{run}: {len(ist)} Entscheidungen (erwartet {len(soll)}), "
              f"{fehler} Abweichungen")
    if fehler_gesamt:
        raise SystemExit(f"[{'B' if mit_tshark else 'E'}] SELBSTTEST FEHLGESCHLAGEN: diese "
                         f"Umgebung liefert andere Entscheidungen als der Replay-Test. Nicht "
                         f"live starten; die Ausgabe oben zurueckschicken.")
    print(f"SELBSTTEST OK: {'tshark, ' if mit_tshark else ''}Parser, Tracker und Modell liefern "
          f"auf diesem Rechner dieselben Entscheidungen wie der Replay-Test.")


# ------------------------------------------------------------------- Live
class Lauf:
    """Ein Live-Lauf: Zeilen lesen, Tracker fuettern, protokollieren."""

    def __init__(self, log_dir: Path, mit_uhr: bool) -> None:
        LiveTracker, self.modell = lade_pipeline()
        self.log_dir, self.mit_uhr = log_dir, mit_uhr
        log_dir.mkdir(parents=True, exist_ok=True)
        self.sperre = threading.Lock()
        self.start_ns = time.time_ns()
        self.z = dict.fromkeys(["zeilen", "frames", "parserfehler", "leere_zeilen",
                                "ausser_folge", "frames_spaeter_als_reserve"], 0)
        self.rahmenarten: dict[str, int] = {}
        self.laengen_52 = 0
        self.verzug: list[float] = []            # seit der letzten Diagnosezeile
        self.verzug_gesamt = {"n": 0, "min": None, "max": None}
        self.kandidaten_geschrieben = 0
        self.letzte_diagnose = time.monotonic()
        self.abbruch: str | None = None          # Fehlermeldung aus dem Uhr-Faden
        self.beenden = False
        self.signal_gesehen = False
        self.befund: list[str] = []

        self.dateien = []
        self.entscheidungen = self._csv("entscheidungen.csv", ENTSCHEIDUNG_SPALTEN + [
            m for m in self.modell.merkmale if m not in ENTSCHEIDUNG_SPALTEN])
        self.kandidaten = self._csv("kandidaten.csv", KANDIDAT_SPALTEN)
        self.diagnose = self._csv("diagnose.csv", DIAGNOSE_SPALTEN)
        self.frames = self._csv("frames_ankunft.csv", FRAME_SPALTEN)
        # Ankunftszeit je Kandidat, nur fuer das Log (nie im Tracker)
        self.ankunft_kandidat: dict[tuple[int, str], int | str] = {}
        self.fehlerlog = open(log_dir / "parserfehler.log", "w", encoding="utf-8")
        self.terminal = open(log_dir / "terminal.log", "w", encoding="utf-8")
        self.dateien += [self.fehlerlog, self.terminal]
        self.tracker = LiveTracker(self.modell.sage, self.modell.merkmale, self._entscheidung)

    def _csv(self, name: str, spalten: list[str]) -> csv.DictWriter:
        fh = open(self.log_dir / name, "w", newline="", encoding="utf-8")
        self.dateien.append(fh)
        schreiber = csv.DictWriter(fh, fieldnames=spalten, extrasaction="ignore")
        schreiber.writeheader()
        fh.flush()
        schreiber.fh = fh
        return schreiber

    def melde(self, text: str) -> None:
        """Auf das Terminal und in terminal.log (dieselbe Ausgabe zum Zurueckschicken)."""
        print(text, flush=True)
        if not self.terminal.closed:
            self.terminal.write(text + "\n")
            self.terminal.flush()

    def jetzt_ns(self) -> int:
        """Die Zeit, zu der eine Entscheidung faellt: live die Systemzeit, beim
        Nachspielen die Zeit des Trackers."""
        return time.time_ns() if self.mit_uhr else self.tracker.jetzt_ns

    # ----------------------------------------------------------- Ausgaben
    def _entscheidung(self, e: dict) -> None:
        jetzt = self.jetzt_ns()
        zeile = dict(e) | {
            "zeit_candidate": iso(e["timestamp_candidate"]), "r1_rolle": "root",
            "ankunft_systemzeit_ns": self.ankunft_kandidat.get(
                (e["timestamp_candidate"], e["knoten_im_run"]), ""),
            "timestamp_prediction": jetzt,
            "decision_latency_s": round((jetzt - e["timestamp_candidate"]) / 1e9, 3)}
        self.entscheidungen.writerow(zeile)
        self.entscheidungen.fh.flush()
        self.melde(f"[entscheidung] {zeile['zeit_candidate']} {e['knoten_im_run']} "
              f"modell={e['raw_prediction']} B0={e['B0_output'] or '-'} "
              f"B1={e['B1_output'] or '-'} zweiter_52={e['zweiter_52_vorhanden']} "
              f"latenz={zeile['decision_latency_s']} s")

    def _neue_kandidaten(self, ankunft_ns: int | str = "") -> None:
        """Neue Kandidaten ins Log. ankunft_ns: Ankunftszeit des Frames, der
        sie ausgeloest hat (nur Log)."""
        while self.kandidaten_geschrieben < len(self.tracker.kandidaten):
            k = self.tracker.kandidaten[self.kandidaten_geschrieben]
            self.kandidaten_geschrieben += 1
            self.ankunft_kandidat[(k["kandidat_ns"], k["knoten_im_run"])] = ankunft_ns
            zeile = {"zeit_candidate": iso(k["kandidat_ns"]),
                     "timestamp_candidate": k["kandidat_ns"],
                     "ankunft_systemzeit_ns": ankunft_ns,
                     "knoten_im_run": k["knoten_im_run"], "r1_rolle": k["r1_rolle"]}
            self.kandidaten.writerow(zeile)
            self.kandidaten.fh.flush()
            self.melde(f"[kandidat]     {zeile['zeit_candidate']} {k['knoten_im_run']} "
                  f"{k['r1_rolle']}")

    def _stand(self) -> dict:
        rollen = [k["r1_rolle"] for k in self.tracker.kandidaten]
        v = sorted(self.verzug)
        return {
            "zeit": iso(time.time_ns()),
            "laufzeit_s": round((time.time_ns() - self.start_ns) / 1e9, 1),
            **self.z,
            "kandidaten": len(rollen), "roots": rollen.count("root"),
            "immediate_followup": rollen.count("immediate_followup"),
            "entscheidungen": len(self.tracker.entscheidungen),
            "puffer_frames": len(self.tracker.puffer), "offene_roots": len(self.tracker.offen),
            "verzug_median_s": round(v[len(v) // 2], 3) if v else "",
            "verzug_max_s": round(v[-1], 3) if v else "",
            "rss_mb": rss_mb(), "cpu_s": round(time.process_time(), 2)}

    def _diagnosezeile(self) -> None:
        s = self._stand()
        self.verzug.clear()
        self.diagnose.writerow(s)
        self.diagnose.fh.flush()
        self.frames.fh.flush()
        self.melde(f"[status] {s['laufzeit_s']:>6} s  frames={s['frames']} "
              f"parserfehler={s['parserfehler']} kandidaten={s['kandidaten']} "
              f"(roots={s['roots']}) entscheidungen={s['entscheidungen']} "
              f"puffer={s['puffer_frames']} offen={s['offene_roots']} "
              f"verzug_median={s['verzug_median_s']} s rss={s['rss_mb']} MB")
        if s["frames"] == 0 and s["laufzeit_s"] >= KEINE_FRAMES_WARNUNG_S:
            self.melde(f"[A/B] WARNUNG: seit {s['laufzeit_s']} s kein Frame. Laeuft der Sniffer "
                  f"(sniffer.log), stimmt der Kanal, liefert tshark Zeilen (tshark.log)?")

    # ------------------------------------------------------------- Eingang
    def zeile(self, text: str) -> None:
        self.z["zeilen"] += 1
        if not text.strip():
            self.z["leere_zeilen"] += 1
            return
        try:
            frame = parse_zeile(text)
        except ParserFehler as fehler:
            self.z["parserfehler"] += 1
            if self.z["parserfehler"] <= PARSERFEHLER_IM_LOG:
                self.fehlerlog.write(f"Zeile {self.z['zeilen']}: {fehler}: {maskiert(text)}\n")
                self.fehlerlog.flush()
            if self.z["parserfehler"] <= 3:
                self.melde(f"[B/C] Parserfehler in Zeile {self.z['zeilen']}: {fehler}: "
                      f"{maskiert(text)}")
            self._pruefe_format()
            return
        ankunft_ns: int | str = ""
        if self.mit_uhr:
            ankunft_ns = time.time_ns()
            verzug = (ankunft_ns - frame["epoch_ns"]) / 1e9
            self.verzug.append(verzug)
            g = self.verzug_gesamt
            g["n"] += 1
            g["min"] = verzug if g["min"] is None else min(g["min"], verzug)
            g["max"] = verzug if g["max"] is None else max(g["max"], verzug)
            self.z["frames_spaeter_als_reserve"] += verzug > TRANSPORT_RESERVE_S
        try:
            self.tracker.frame(frame)
        except ValueError as fehler:
            if "zeitlicher Folge" not in str(fehler):
                raise
            self.z["ausser_folge"] += 1
            return
        self.z["frames"] += 1
        art = frame["wpan_frame_type"] or "leer"
        self.rahmenarten[art] = self.rahmenarten.get(art, 0) + 1
        self.laengen_52 += frame["frame_len"] == 52 and art == "0x0001"
        self.frames.writerow({"frame_nr": self.z["zeilen"],
                              "zeitstempel_frame_ns": frame["epoch_ns"],
                              "ankunft_systemzeit_ns": ankunft_ns})
        self._neue_kandidaten(ankunft_ns)
        self._pruefe_format()

    def _pruefe_format(self) -> None:
        """Nach den ersten Zeilen: liefert tshark das erwartete Format?"""
        if self.z["zeilen"] != PRUEFE_NACH_ZEILEN:
            return
        anteil = self.z["parserfehler"] / self.z["zeilen"]
        if anteil > PARSERFEHLER_ANTEIL_ABBRUCH:
            self.abbruch = (
                f"[B] tshark-Feldformat: {self.z['parserfehler']} der ersten "
                f"{self.z['zeilen']} Zeilen sind nicht lesbar. Stimmen die tshark-Optionen "
                f"und die neun Felder in dieser Reihenfolge? Beispiele in parserfehler.log.")
            raise FormatAbbruch

    # ---------------------------------------------------------------- Uhr
    def uhr(self) -> None:
        reserve_ns = int(TRANSPORT_RESERVE_S * 1e9)
        try:
            while not self.beenden:
                time.sleep(TAKT_S)
                with self.sperre:
                    if self.beenden:
                        break
                    if self.mit_uhr:
                        self.tracker.zeit(time.time_ns() - reserve_ns)
                    if time.monotonic() - self.letzte_diagnose >= DIAGNOSE_TAKT_S:
                        self.letzte_diagnose = time.monotonic()
                        self._diagnosezeile()
        except Exception:
            self.abbruch = ("[D/E] Absturz bei einer Entscheidung im Uhr-Faden:\n"
                            + traceback.format_exc())
            import _thread
            _thread.interrupt_main()

    def signal(self, nummer, _rahmen) -> None:
        """Strg+C oder SIGTERM: der Sniffer und tshark enden ebenfalls, danach
        ist die Eingabe zu Ende und der Lauf schliesst sauber ab. Ein zweites
        Signal bricht sofort ab."""
        if self.abbruch or self.signal_gesehen:
            raise KeyboardInterrupt
        self.signal_gesehen = True
        self.melde("\n[ende] Signal erhalten; warte auf das Ende des Stroms "
              "(noch einmal Strg+C bricht sofort ab)")

    # --------------------------------------------------------------- Lauf
    def laufe(self, eingabe) -> int:
        signal.signal(signal.SIGINT, self.signal)
        signal.signal(signal.SIGTERM, self.signal)
        self.melde(f"Live-Tracker Problem B (A1)   Log: {self.log_dir}\n"
              f"Modell sha256(joblib) {self.modell.sha256_joblib[:16]}...   {versionen()}\n"
              f"Uhr: {'Systemzeit, Reserve ' + str(TRANSPORT_RESERVE_S) + ' s' if self.mit_uhr else 'nur Frame-Zeit (--ohne-uhr)'}"
              f"\nWarte auf Frames ...")
        faden = threading.Thread(target=self.uhr, daemon=True)
        faden.start()
        abgebrochen = False
        try:
            for text in eingabe:
                with self.sperre:
                    self.zeile(text)
        except KeyboardInterrupt:
            abgebrochen = True
        except FormatAbbruch:
            pass
        except Exception:
            self.abbruch = "[D/E] Absturz bei der Verarbeitung:\n" + traceback.format_exc()
        with self.sperre:
            self.beenden = True
            if self.abbruch is None:
                try:
                    self.tracker.abschluss()
                    self._neue_kandidaten()
                except Exception:
                    self.abbruch = "[D/E] Absturz beim Abschluss:\n" + traceback.format_exc()
            return self._abschluss(abgebrochen)

    def _abschluss(self, abgebrochen: bool) -> int:
        s = self._stand()
        code = 0
        if self.abbruch:
            self.befund.append(self.abbruch)
            code = FEHLER_FORMAT if self.abbruch.startswith("[B]") else FEHLER_STREAMING
        elif s["frames"] == 0 and s["parserfehler"] == 0:
            self.befund.append(
                "[A/B] Kein einziger Frame angekommen. [A] sniffer.log: Geraet gefunden, "
                "pyserial installiert, Kanal richtig, Sensoren in Reichweite? "
                "[B] tshark.log: darf tshark vom FIFO lesen (dumpcap, Gruppe wireshark)?")
            code = FEHLER_KEINE_FRAMES
        else:
            if s["parserfehler"]:
                self.befund.append(f"[B/C] {s['parserfehler']} Parserfehler bei {s['zeilen']} "
                                   f"Zeilen; siehe parserfehler.log")
            if s["ausser_folge"]:
                self.befund.append(f"[D] {s['ausser_folge']} Frames ausserhalb der zeitlichen "
                                   f"Folge verworfen")
            if s["frames_spaeter_als_reserve"]:
                self.befund.append(
                    f"[D] {s['frames_spaeter_als_reserve']} Frames kamen spaeter als die "
                    f"Reserve von {TRANSPORT_RESERVE_S} s; eine Entscheidung kann ohne sie "
                    f"gefallen sein")
            if not self.rahmenarten.get("0x0003"):
                self.befund.append("[A/B] Kein MAC-Kommando (Data Request) gesehen: falscher "
                                   "Kanal, oder wpan.frame_type kommt nicht wie erwartet")
            if s["frames"] and not self.tracker.knoten:
                self.befund.append("[A/B] Kein Datenframe eines Sensorknotens an den "
                                   "Koordinator gesehen")
        unvollstaendig = sum(not e["kontext_vollstaendig"] for e in self.tracker.entscheidungen)
        g = self.verzug_gesamt
        zusammenfassung = {
            "start": iso(self.start_ns), "ende": iso(time.time_ns()),
            "abgebrochen_durch_signal": abgebrochen, "exit_code": code,
            "versionen": versionen(), "modell_sha256_joblib": self.modell.sha256_joblib,
            "uhr": "systemzeit" if self.mit_uhr else "frame_zeit",
            "transport_reserve_s": TRANSPORT_RESERVE_S,
            "zaehler": {k: s[k] for k in DIAGNOSE_SPALTEN if k in self.z or k in (
                "kandidaten", "roots", "immediate_followup", "entscheidungen",
                "puffer_frames", "offene_roots")},
            "frames_je_rahmenart": dict(sorted(self.rahmenarten.items())),
            "datenframes_52_b": int(self.laengen_52),
            "sensorknoten_gesehen": len(self.tracker.knoten),
            "entscheidungen_je_klasse": zaehle(e["raw_prediction"]
                                               for e in self.tracker.entscheidungen),
            "meldungen_b0": zaehle(e["B0_output"] for e in self.tracker.entscheidungen
                                   if e["B0_output"]),
            "meldungen_b1_trigger": zaehle(e["B1_output"] for e in self.tracker.entscheidungen
                                           if e["B1_output"]),
            "entscheidungen_beim_abschluss_mit_unvollstaendigem_kontext": unvollstaendig,
            "verzug_frame_bis_tracker_s": {k: (round(v, 3) if isinstance(v, float) else v)
                                           for k, v in g.items()},
            "rss_mb": s["rss_mb"], "cpu_s": s["cpu_s"],
            "befund": self.befund or ["kein technischer Befund"],
        }
        self.diagnose.writerow(s)
        (self.log_dir / "zusammenfassung.json").write_text(
            json.dumps(zusammenfassung, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        self.melde(f"\n===== Ende: {s['frames']} Frames, {s['parserfehler']} Parserfehler, "
              f"{s['kandidaten']} Kandidaten ({s['roots']} Roots), "
              f"{s['entscheidungen']} Entscheidungen =====")
        for b in zusammenfassung["befund"]:
            self.melde(f"  {b}")
        self.melde(f"  Logs: {self.log_dir}")
        for fh in self.dateien:
            fh.close()
        return code


def zaehle(werte) -> dict:
    zahl: dict[str, int] = {}
    for w in werte:
        zahl[w] = zahl.get(w, 0) + 1
    return dict(sorted(zahl.items()))


def rss_mb():
    """Arbeitsspeicher des Prozesses in MB (Linux); sonst leer."""
    try:
        with open("/proc/self/statm", encoding="ascii") as fh:
            return round(int(fh.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 2**20, 1)
    except (OSError, ValueError, AttributeError):
        return ""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--selbsttest", action="store_true",
                        help="ohne Hardware pruefen, dass diese Umgebung richtig rechnet")
    parser.add_argument("--mit-tshark", action="store_true",
                        help="Selbsttest mit Zeilen des installierten tshark")
    parser.add_argument("--log-dir", type=Path, help="Ordner fuer die Logs des Laufs")
    parser.add_argument("--ohne-uhr", action="store_true",
                        help="Zeit nur aus den Frames (Aufnahme nachspielen)")
    argumente = parser.parse_args()
    if argumente.selbsttest:
        selbsttest(argumente.mit_tshark)
        return
    if argumente.log_dir is None:
        parser.error("--log-dir fehlt (oder --selbsttest)")
    sys.exit(Lauf(argumente.log_dir, mit_uhr=not argumente.ohne_uhr).laufe(sys.stdin))


if __name__ == "__main__":
    main()
