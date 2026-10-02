#!/usr/bin/env python3
"""Problem B, Live: Protokoll der Handlungen fuer den manuellen Funktionstest.

Sagt jede Handlung mit Countdown an und schreibt den Zeitpunkt der Ansage
"JETZT" (Systemzeit des Pi) in gt_protokoll.csv. Laeuft in einem zweiten
Terminal neben live_start.sh. Der Tracker sieht dieses Protokoll nie; es
dient nur dem Abgleich danach (live_auswertung.py).

    python3 problem_b/live_gt.py                 # Standardfolge, neuester Log-Ordner
    python3 problem_b/live_gt.py --folge o,c,s   # eigene Folge
    python3 problem_b/live_gt.py --manuell       # ohne Plan: Buchstabe + Enter im Moment der Handlung

Kuerzel: o = window_open, c = window_close, s = shock, m = motion.

ABSTAENDE (WARTE_DAVOR_S) wie bei den Aufnahmen (capture_event_final.sh),
keine neue Festlegung: Fenster 90 s; Erschuetterung 90 s, damit die
Rueckstellung (30 s nach der Erschuetterung) und ihr Kontext vorbei sind;
Bewegung 220 s, weil der Melder nach einer Bewegung rund 180 s sperrt.
Die Zeit ist der Zeitpunkt der Ansage, nicht der des Funkframes: die Hand
braucht ein bis zwei Sekunden. Fuer einen Funktionstest reicht das; als
Referenz fuer Kennzahlen taugt es nicht.

Format gt_protokoll.csv: nr, aktion, epoch_ns, zeit_lokal
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from datetime import datetime
from pathlib import Path

AKTION = {"o": "window_open", "c": "window_close", "s": "shock", "m": "motion"}
ANWEISUNG = {
    "window_open": "Fenster OEFFNEN (Kontakt trennen)",
    "window_close": "Fenster SCHLIESSEN (Kontakt zusammenfuehren)",
    "shock": "Kontaktsensor ERSCHUETTERN (klopfen), Fenster bleibt zu",
    "motion": "VOR den Bewegungsmelder treten, dann wieder aus dem Sichtfeld",
}
WARTE_DAVOR_S = {"window_open": 90, "window_close": 90, "shock": 90, "motion": 220}
STANDARDFOLGE = "o,c,o,c,o,c,s,s,s,m,m"
NACHLAUF_S = 60          # nach der letzten Handlung: Rueckstellung und Entscheidung abwarten
COUNTDOWN_AB_S = 10
LOG_WURZEL = Path(__file__).resolve().parents[1] / "live_logs"


def neuester_ordner() -> Path:
    ordner = sorted(p for p in LOG_WURZEL.glob("*") if p.is_dir())
    if not ordner:
        raise SystemExit(f"Kein Log-Ordner in {LOG_WURZEL}. Erst live_start.sh starten.")
    return ordner[-1]


def warte(sekunden: int, text: str) -> None:
    ende = time.monotonic() + sekunden
    while True:
        rest = ende - time.monotonic()
        if rest <= 0:
            break
        if rest <= COUNTDOWN_AB_S:
            print(f"\r   {text} in {rest:4.0f} s   ", end="", flush=True)
        else:
            print(f"\r   naechste Handlung ({text}) in {rest:4.0f} s - nichts tun   ",
                  end="", flush=True)
        time.sleep(min(1.0, rest))
    print()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--log-dir", type=Path, help="Ordner des Live-Laufs (sonst der neueste)")
    parser.add_argument("--folge", default=STANDARDFOLGE)
    parser.add_argument("--manuell", action="store_true")
    argumente = parser.parse_args()
    ordner = argumente.log_dir or neuester_ordner()
    kuerzel = [k.strip() for k in argumente.folge.split(",") if k.strip()]
    if any(k not in AKTION for k in kuerzel):
        raise SystemExit(f"Unbekanntes Kuerzel in --folge; erlaubt: {AKTION}")

    ziel = ordner / "gt_protokoll.csv"
    if ziel.exists():
        raise SystemExit(f"{ziel} gibt es schon; nicht ueberschrieben.")
    with open(ziel, "w", newline="", encoding="utf-8") as fh:
        schreiber = csv.writer(fh)
        schreiber.writerow(["nr", "aktion", "epoch_ns", "zeit_lokal"])
        fh.flush()

        def notiere(nr: int, aktion: str) -> None:
            t = time.time_ns()
            zeit = datetime.fromtimestamp(t / 1e9).isoformat(timespec="milliseconds")
            schreiber.writerow([nr, aktion, t, zeit])
            fh.flush()
            print(f"   notiert: {nr} {aktion} {zeit}")

        print(f"Protokoll: {ziel}")
        if argumente.manuell:
            print("Buchstabe tippen (o/c/s/m), im Moment der Handlung Enter; q beendet.")
            nr = 0
            for zeile in sys.stdin:
                k = zeile.strip().lower()
                if k == "q":
                    break
                if k in AKTION:
                    nr += 1
                    notiere(nr, AKTION[k])
                else:
                    print("   unbekannt; o, c, s, m oder q")
            return

        dauer = sum(WARTE_DAVOR_S[AKTION[k]] for k in kuerzel) + NACHLAUF_S
        print(f"{len(kuerzel)} Handlungen, Dauer rund {dauer / 60:.0f} min. "
              f"Zwischen den Ansagen nichts an den Sensoren tun.")
        for nr, k in enumerate(kuerzel, 1):
            aktion = AKTION[k]
            warte(WARTE_DAVOR_S[aktion], aktion)
            print(f"\a>>> JETZT ({nr}/{len(kuerzel)}): {ANWEISUNG[aktion]}")
            notiere(nr, aktion)
        warte(NACHLAUF_S, "Ende")
        print("Fertig. Der Live-Lauf endet von selbst oder mit Strg+C im ersten Terminal.")


if __name__ == "__main__":
    main()
