#!/usr/bin/env python3
"""Live-Tracker: der Angreifer-Erkennungspfad als Strom-Zustandsmaschine.

Wendet den EINGEFRORENEN Stand (Git-Tag `freeze-angreifer-v1`) auf einen
laufenden Zigbee-Frame-Strom an: kandidatenbasierte Segmentierung,
Heartbeat-Filter mit gelernter Phase, Merkmalsfenster [Anker-5 s, Anker+35 s],
finales Modell `event_classifier_A-ZB.joblib`. Keine Labels, kein Schluessel,
kein API-Zugang - nur die fuenf Metadatenfelder je Frame:

    frame.time_epoch, frame.len, wpan.src16, wpan.frame_type, zbee.sec.counter

ABLAUF JE FRAME (statt rueckblickender Batch-Auswertung):
    1. Frame in den Ringpuffer (~120 s) aufnehmen.
    2. Faellige Anker klassifizieren: sobald der Strom die Marke
       Anker+35 s ueberschreitet, ist das Merkmalsfenster vollstaendig ->
       Merkmale aus dem Puffer -> Modellvorhersage -> Ausgabezeile.
    3. Ist der Frame 52 Byte lang: inkrementelle Kandidatenregel je
       Quellknoten (Begleitframe <= 4,5 s; einmal konsumierbares
       Rueckstellband [28; 38,5] s je Onset) -> neuer Anker ->
       Heartbeat-Pruefung (Abstand ~ n * 7201,35 s zu frueheren Ankern)
       -> sofortige "Aktivitaet erkannt"-Meldung, Klassifikation folgt
       ~35 s spaeter.

LATENZ: Die Typaussage kommt systembedingt ~35 s nach dem Ereignis. Bei
Funkstille verzoegert sie sich um bis zu ~10 s zusaetzlich, weil erst der
naechste eintreffende Frame die Fenstervollstaendigkeit signalisiert
(laengste gemessene Stille: 9,88 s).

EINGABEN:
    -                   Feldzeilen von stdin (Live-Betrieb): eine Zeile je
                        Frame, komma-getrennt, Reihenfolge wie oben, ohne
                        Kopfzeile - exakt das, was die tshark-Pipeline vom
                        Raspberry liefert.
    <datei.csv>         Replay: aufbereitete Zigbee-CSV aus prepared/
                        (Kopfzeile wird erkannt) oder Feldzeilen-Datei.

LIVE-QUELLE AUF DEM RASPBERRY (ein Leser am Sniffer, Strom verzweigt):

    dumpcap -i nrf802154 -w - \
      | tee /home/raspi/capture/LIVE_ZIGBEE.pcap \
      | tshark -i - -l -T fields -E separator=, \
          -e frame.time_epoch -e frame.len -e wpan.src16 \
          -e wpan.frame_type -e zbee.sec.counter

    und auf dem Auswertungsrechner:
    ssh pi@192.168.4.1 '<obige Pipeline>' | python models/live_tracker.py -

Aufruf-Beispiele:
    python models/live_tracker.py pipeline_output/prepared/zigbee/E-W-B/run01/E-W-B_run01_ZIGBEE.csv
    python models/live_tracker.py - --log pipeline_output/evaluation/live_log.jsonl
    python models/live_tracker.py <datei> --echtzeit     # Replay im Originaltempo
"""
from __future__ import annotations

import argparse
import collections
import csv
import io
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import joblib

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import MODELS_DIR
from features.zigbee_merkmale import EVENT_FRAME_LEN, A_ZB_SPALTEN, merkmalsvektor
from models.online_klassifikator import (MERGE_KURZ_S, RESTORE_LO_S,
                                         RESTORE_HI_S, RETRANS_S,
                                         ist_status, PRE, POST)

FELDER = ["frame_time_epoch", "frame_len", "wpan_src16",
          "wpan_frame_type", "zbee_sec_counter"]
PUFFER_S = 120.0        # >> PRE+POST; haelt alle Frames offener Fenster vor


class KandidatenStrom:
    """Inkrementelle Fassung von online_klassifikator.finde_anker_kandidaten.

    MUSS dieselben Anker liefern wie die Batch-Funktion - abgesichert durch
    test_live_tracker_strom_gleich_batch in tests/test_invarianten.py.
    """

    def __init__(self) -> None:
        self.kandidat: dict[str, dict] = {}
        self.onsets: dict[str, list[float]] = {}
        self.zuletzt: dict[tuple[str, str], float] = {}

    def frame(self, t: float, node: str, counter: str = "") -> bool:
        """True, wenn dieser 52-B-Frame ein neuer Ereigniskandidat ist."""
        # K29-Dedup (freeze v2): identischer (Knoten, Sicherheitszaehler)
        # kurz hintereinander = MAC-Retransmission, kein Ereignis.
        if counter:
            schluessel = (node, str(counter))
            if (schluessel in self.zuletzt
                    and t - self.zuletzt[schluessel] <= RETRANS_S):
                return False
            self.zuletzt[schluessel] = t
        self.onsets[node] = [o for o in self.onsets.get(node, [])
                             if t - o <= RESTORE_HI_S]
        c = self.kandidat.get(node)
        if c is not None and t - c["start"] <= MERGE_KURZ_S:
            if c["start"] in self.onsets[node]:
                self.onsets[node].remove(c["start"])
            self.onsets[node].append(t)
            return False
        treffer = next((o for o in self.onsets[node]
                        if RESTORE_LO_S <= t - o <= RESTORE_HI_S), None)
        if treffer is not None:
            self.onsets[node].remove(treffer)
            return False
        self.kandidat[node] = {"start": t}
        self.onsets[node].append(t)
        return True


class LiveTracker:
    def __init__(self, modell_datei: Path, log_datei: Path | None) -> None:
        art = joblib.load(modell_datei)
        self.model = art["model"]
        self.cols = art["columns"]
        if self.cols != A_ZB_SPALTEN:
            raise SystemExit("Modellspalten weichen von A_ZB_SPALTEN ab - "
                             "Modell und Code passen nicht zusammen.")
        self.segment = KandidatenStrom()
        self.puffer: collections.deque[dict] = collections.deque()
        self.anker_hist: list[float] = []   # alle Kandidaten (fuer Heartbeat)
        self.wartend: list[float] = []      # Anker, deren Fenster noch fuellt
        self.n_klassifiziert = 0
        self.n_status = 0
        self.log = log_datei.open("a", encoding="utf-8") if log_datei else None
        print(f"Live-Tracker  Modell={modell_datei.name}  "
              f"Merkmale={len(self.cols)}  Segmentierung=kandidaten (eingefroren)")
        print(f"{'Zeit (UTC)':>12}  Meldung")

    # ------------------------------------------------------------------ intern
    @staticmethod
    def _uhr(t: float) -> str:
        return datetime.fromtimestamp(t, timezone.utc).strftime("%H:%M:%S")

    def _melde(self, art: str, **daten) -> None:
        if self.log:
            self.log.write(json.dumps({"art": art, **daten},
                                      ensure_ascii=False) + "\n")
            self.log.flush()

    def _klassifiziere(self, a: float, unvollstaendig: bool = False) -> None:
        fenster = [r for r in self.puffer
                   if a - PRE <= float(r["frame_time_epoch"]) <= a + POST]
        x = np.array([merkmalsvektor(fenster, PRE + POST, self.cols)])
        klasse = self.model.predict(x)[0]
        zusatz = "  (Fenster unvollstaendig)" if unvollstaendig else ""
        print(f"{self._uhr(a):>12}  EREIGNIS: {klasse}{zusatz}")
        self.n_klassifiziert += 1
        self._melde("ereignis", epoch=a, klasse=str(klasse),
                    unvollstaendig=unvollstaendig)

    def _finalisiere(self, strom_t: float) -> None:
        faellig = [a for a in self.wartend if strom_t > a + POST]
        for a in faellig:
            self.wartend.remove(a)
            self._klassifiziere(a)

    # ------------------------------------------------------------------ API
    def frame(self, r: dict) -> None:
        t = float(r["frame_time_epoch"])
        self.puffer.append(r)
        while self.puffer and t - float(self.puffer[0]["frame_time_epoch"]) > PUFFER_S:
            self.puffer.popleft()
        self._finalisiere(t)

        if int(r["frame_len"]) != EVENT_FRAME_LEN:
            return
        if not self.segment.frame(t, r.get("wpan_src16") or "",
                                  r.get("zbee_sec_counter") or ""):
            return
        status = ist_status(t, self.anker_hist)
        self.anker_hist.append(t)
        if status:
            self.n_status += 1
            print(f"{self._uhr(t):>12}  (2-h-Statustakt gefiltert)")
            self._melde("statustakt", epoch=t)
            return
        self.wartend.append(t)
        print(f"{self._uhr(t):>12}  Aktivitaet erkannt - Klassifikation in ~{POST:.0f} s ...")
        self._melde("aktivitaet", epoch=t)

    def ende(self) -> None:
        for a in list(self.wartend):
            letzte = float(self.puffer[-1]["frame_time_epoch"]) if self.puffer else a
            self._klassifiziere(a, unvollstaendig=letzte < a + POST)
        self.wartend.clear()
        print(f"\nStrom beendet: {self.n_klassifiziert} Ereignisse klassifiziert, "
              f"{self.n_status} Statustakte gefiltert.")
        if self.log:
            self.log.close()


# ---------------------------------------------------------------------- Quellen

def feldzeile(zeile: str) -> dict | None:
    teile = [x.strip().strip('"') for x in zeile.rstrip("\n").split(",")]
    if len(teile) < len(FELDER):
        return None
    r = dict(zip(FELDER, teile))
    try:
        float(r["frame_time_epoch"]); int(r["frame_len"])
    except ValueError:
        return None
    return r


def frames_aus(quelle: str):
    """Generator ueber Frames: stdin-Feldzeilen, prepared-CSV oder Feldzeilen-Datei."""
    if quelle == "-":
        for zeile in sys.stdin:
            r = feldzeile(zeile)
            if r:
                yield r
        return
    with open(quelle, encoding="utf-8") as fh:
        erste = fh.readline()
        if "frame_time_epoch" in erste:            # prepared-CSV mit Kopfzeile
            leser = csv.DictReader(io.StringIO(erste + fh.read()))
            rows = sorted(leser, key=lambda r: float(r["frame_time_epoch"]))
            yield from rows
        else:                                       # Feldzeilen-Datei
            for zeile in [erste] + fh.readlines():
                r = feldzeile(zeile)
                if r:
                    yield r


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("quelle", help="'-' fuer stdin (Live) oder Pfad einer Aufnahme (Replay)")
    ap.add_argument("--modell", type=Path,
                    default=MODELS_DIR / "event_classifier_A-ZB.joblib")
    ap.add_argument("--log", type=Path, default=None,
                    help="JSONL-Protokoll aller Meldungen (fuer die spaetere Bewertung)")
    ap.add_argument("--echtzeit", action="store_true",
                    help="Replay im Originaltempo der Zeitstempel")
    args = ap.parse_args()

    tracker = LiveTracker(args.modell, args.log)
    vorher: float | None = None
    try:
        for r in frames_aus(args.quelle):
            if args.echtzeit and vorher is not None:
                pause = float(r["frame_time_epoch"]) - vorher
                if 0 < pause < 30:
                    time.sleep(pause)
            vorher = float(r["frame_time_epoch"])
            tracker.frame(r)
    except KeyboardInterrupt:
        print("\n[abgebrochen]")
    tracker.ende()


if __name__ == "__main__":
    main()
