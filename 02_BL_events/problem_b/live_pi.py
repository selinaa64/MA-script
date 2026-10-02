#!/usr/bin/env python3
"""Problem B, Live: Anbindung des Trackers an den Zigbee-Sniffer (Raspberry Pi).

STAND: vorbereitet, an echter Hardware noch NICHT gelaufen. Geprueft ist der
Parser (replay_test.py, Teil 2) und der Tracker dahinter (Teil 1).

AUFRUF (Entwurf; Kanal und Schnittstelle wie in capture_event_final.sh)

    mkfifo /tmp/zb.fifo
    python3 sniffer_file/nrf802154_sniffer.py --extcap-interface <NRF_EXTCAP> \\
        --channel <NRF_CHANNEL> --fifo /tmp/zb.fifo --capture &
    tshark -l -i /tmp/zb.fifo -T fields -E separator=, -E quote=d \\
        -e frame.time_epoch -e frame.len -e wpan.frame_type -e wpan.cmd \\
        -e wpan.seq_no -e wpan.pending -e wpan.src16 -e wpan.dst16 \\
        -e zbee.sec.counter \\
      | python3 problem_b/live_pi.py --log live_log.csv

    -l laesst tshark jede Zeile sofort ausgeben; ohne das kaemen die Frames
    in Bloecken und die Entscheidungen verspaetet. Ein Wireshark-Profil oder
    der Netzwerkschluessel werden nicht gebraucht: alle neun Felder stehen
    unverschluesselt im Frame.

WAS LIVE ANDERS IST ALS IM REPLAY
    Funkwiederholung  bestimmt der Tracker selbst aus (Quelle, Frame-Counter)
                      seit dem Start. Ein Frame, dessen Original vor dem
                      Start lag, gilt als Erstsendung
    Knoten im Lauf    k1, k2 ... nach erstem Auftreten seit dem Start; die
                      Nummern gelten nur fuer diesen Lauf
    Zeit              Entscheidungen haengen an der Uhr, nicht am naechsten
                      Frame: ein Hilfsfaden ruft alle TAKT_S Sekunden
                      tracker.zeit() mit der Systemzeit. Voraussetzung: die
                      Zeitstempel des Sniffers und die Systemzeit stammen
                      von derselben Uhr (auf dem Pi der Fall)
    Puffer            der Tracker haelt nur die Frames des laufenden
                      Kontexts (rund 5 s)
    Schreibweise      tshark-Versionen geben Felder verschieden aus (hex oder
                      dezimal, True oder 1). parse_zeile bringt sie auf die
                      Schreibweise der aufbereiteten Dateien. Vor dem ersten
                      Live-Lauf an einer kurzen Aufnahme pruefen, dass die
                      Version auf dem Pi die Felder so liefert

LOG (CSV, eine Zeile je Root-Kandidat): LOG_SPALTEN. raw_prediction ist die
Klasse des Modells, B0_output und B1_output die Meldung der Variante (leer =
keine Meldung). Keine Adresse im Log.

Nicht enthalten: D8 (Fensterzustand), A2, A3, Schwellen auf
Wahrscheinlichkeiten.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import threading
import time
from decimal import Decimal
from pathlib import Path

TSHARK_FELDER = ["frame.time_epoch", "frame.len", "wpan.frame_type", "wpan.cmd",
                 "wpan.seq_no", "wpan.pending", "wpan.src16", "wpan.dst16", "zbee.sec.counter"]
LOG_SPALTEN = ["timestamp_candidate", "knoten_im_run", "raw_prediction", "B0_output",
               "B1_output", "zweiter_52_vorhanden", "candidate_to_prediction_latency_s",
               "B1_unterdrueckt", "shock_active_davor", "kontext_vollstaendig"]
TAKT_S = 0.2


def _hex(text: str, stellen: int) -> str:
    """'1', '0x1', '0x0001' -> '0x0001' (bei stellen = 4); leer bleibt leer."""
    if text == "":
        return ""
    return f"0x{int(text, 0):0{stellen}x}"


def parse_zeile(zeile: str) -> dict:
    """Eine tshark-Zeile (Felder in der Reihenfolge TSHARK_FELDER, Komma,
    doppelte Anfuehrungszeichen) in einen Frame fuer den Tracker wandeln."""
    werte = next(csv.reader([zeile]))
    if len(werte) != len(TSHARK_FELDER):
        raise ValueError(f"{len(werte)} statt {len(TSHARK_FELDER)} Felder: {zeile!r}")
    w = dict(zip(TSHARK_FELDER, (x.strip() for x in werte)))
    pending = w["wpan.pending"]
    return {
        "epoch_ns": int(Decimal(w["frame.time_epoch"]) * 10**9),
        "frame_len": int(w["frame.len"]),
        "wpan_frame_type": _hex(w["wpan.frame_type"], 4),
        "wpan_cmd": _hex(w["wpan.cmd"], 2),
        "wpan_seq_no": str(int(w["wpan.seq_no"], 0)) if w["wpan.seq_no"] else "",
        "wpan_pending": ("" if pending == "" else
                         "True" if pending.lower() in ("true", "1") else "False"),
        "wpan_src16": _hex(w["wpan.src16"], 4),
        "wpan_dst16": _hex(w["wpan.dst16"], 4),
        "zbee_sec_counter": w["zbee.sec.counter"],
    }


def main() -> None:
    import joblib
    import numpy as np
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from live_tracker import LiveTracker
    from train_final import MANIFEST_JSON, MODELL_JOBLIB, sha256

    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--log", required=True, help="CSV-Datei fuer die Entscheidungen")
    argumente = parser.parse_args()

    manifest = json.loads(MANIFEST_JSON.read_text(encoding="utf-8"))
    if manifest["sha256"] != sha256(MODELL_JOBLIB):
        raise SystemExit("Modellartefakt passt nicht zum Manifest")
    modell = joblib.load(MODELL_JOBLIB)

    sperre = threading.Lock()
    with open(argumente.log, "w", newline="", encoding="utf-8") as fh:
        schreiber = csv.DictWriter(fh, fieldnames=LOG_SPALTEN, extrasaction="ignore")
        schreiber.writeheader()

        def ausgabe(entscheidung: dict) -> None:
            schreiber.writerow(entscheidung)
            fh.flush()
            print(f"{entscheidung['timestamp_candidate'] / 1e9:.3f} "
                  f"{entscheidung['knoten_im_run']} modell={entscheidung['raw_prediction']} "
                  f"B0={entscheidung['B0_output'] or '-'} "
                  f"B1={entscheidung['B1_output'] or '-'} "
                  f"latenz={entscheidung['candidate_to_prediction_latency_s']} s", flush=True)

        tracker = LiveTracker(
            lambda werte: str(modell.predict(np.array([werte], dtype=float))[0]),
            manifest["merkmale"], ausgabe)
        laeuft = True

        def uhr() -> None:
            while laeuft:
                time.sleep(TAKT_S)
                with sperre:
                    tracker.zeit(time.time_ns())

        threading.Thread(target=uhr, daemon=True).start()
        try:
            for zeile in sys.stdin:
                if not zeile.strip():
                    continue
                with sperre:
                    tracker.frame(parse_zeile(zeile))
        finally:
            laeuft = False
            with sperre:
                tracker.abschluss()


if __name__ == "__main__":
    main()
