#!/usr/bin/env python3
"""Problem B, Live: Abgleich eines Funktionstests (Protokoll gegen Entscheidungen).

Stellt die protokollierten Handlungen (gt_protokoll.csv, live_gt.py) neben
die Entscheidungen des Trackers (entscheidungen.csv). KEINE Evaluation: die
Zeit im Protokoll ist die Ansage, von Hand ausgefuehrt, und es sind wenige
Handlungen. Die Ausgabe zeigt, ob die Kette technisch funktioniert. Nach
diesen Ergebnissen wird nichts an Merkmalen, Regeln oder Modell geaendert
(docs/problem_b_freeze.md).

    python3 problem_b/live_auswertung.py [--log-dir <Ordner>]

ZUORDNUNG: einer Handlung gehoeren die Entscheidungen, deren Kandidat
zwischen ZUORDNUNG_VOR_S vor und ZUORDNUNG_NACH_S nach der Ansage liegt. Die
Spanne deckt die Reaktionszeit der Hand; sie ist kuerzer als der Abstand zur
Rueckstellung einer Erschuetterung (rund 30 s) und als der kleinste Abstand
zwischen zwei Handlungen (90 s), so dass nichts doppelt zugeordnet wird.
Alles andere erscheint unter "ohne Handlung" (erwartet: Rueckstellungen rund
30 s nach einer Erschuetterung, der 2-h-Bericht, ungeplante Bewegung).

Ausgabe: Terminal und abgleich.csv im Log-Ordner.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from live_gt import neuester_ordner

ZUORDNUNG_VOR_S = 2.0
ZUORDNUNG_NACH_S = 10.0


def lies(pfad: Path) -> list[dict]:
    if not pfad.exists():
        raise SystemExit(f"{pfad} fehlt")
    with open(pfad, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--log-dir", type=Path)
    ordner = parser.parse_args().log_dir or neuester_ordner()
    gt = lies(ordner / "gt_protokoll.csv")
    entscheidungen = lies(ordner / "entscheidungen.csv")
    vergeben: set[int] = set()
    zeilen = []
    print(f"Abgleich {ordner.name}: {len(gt)} Handlungen, {len(entscheidungen)} Entscheidungen "
          f"(Funktionstest, keine Evaluation)\n")
    print(f"{'nr':>3} {'Handlung':<13} {'Zeit':<13} {'Versatz':>8}  {'Modell':<13} "
          f"{'B0':<13} {'B1_trigger':<13} Latenz")
    for g in gt:
        t = int(g["epoch_ns"])
        treffer = [(i, e) for i, e in enumerate(entscheidungen) if i not in vergeben
                   and -ZUORDNUNG_VOR_S <= (int(e["timestamp_candidate"]) - t) / 1e9
                   <= ZUORDNUNG_NACH_S]
        if not treffer:
            print(f"{g['nr']:>3} {g['aktion']:<13} {g['zeit_lokal'][11:]:<13} "
                  f"{'-':>8}  KEINE ENTSCHEIDUNG in der Spanne")
            zeilen.append({"nr": g["nr"], "handlung": g["aktion"], "zeit_handlung": g["zeit_lokal"]})
        for i, e in treffer:
            vergeben.add(i)
            versatz = round((int(e["timestamp_candidate"]) - t) / 1e9, 2)
            print(f"{g['nr']:>3} {g['aktion']:<13} {g['zeit_lokal'][11:]:<13} {versatz:>7}s  "
                  f"{e['raw_prediction']:<13} {e['B0_output'] or '-':<13} "
                  f"{e['B1_output'] or '-':<13} {e['decision_latency_s']} s")
            zeilen.append({"nr": g["nr"], "handlung": g["aktion"],
                           "zeit_handlung": g["zeit_lokal"], "versatz_s": versatz,
                           "zeit_candidate": e["zeit_candidate"],
                           "knoten_im_run": e["knoten_im_run"],
                           "raw_prediction": e["raw_prediction"], "B0_output": e["B0_output"],
                           "B1_output": e["B1_output"],
                           "decision_latency_s": e["decision_latency_s"]})
    rest = [e for i, e in enumerate(entscheidungen) if i not in vergeben]
    print(f"\nEntscheidungen ohne Handlung: {len(rest)}")
    for e in rest:
        print(f"    {e['zeit_candidate'][11:]} {e['knoten_im_run']} modell={e['raw_prediction']} "
              f"B0={e['B0_output'] or '-'} B1={e['B1_output'] or '-'}")
        zeilen.append({"handlung": "(ohne Handlung)", "zeit_candidate": e["zeit_candidate"],
                       "knoten_im_run": e["knoten_im_run"],
                       "raw_prediction": e["raw_prediction"], "B0_output": e["B0_output"],
                       "B1_output": e["B1_output"],
                       "decision_latency_s": e["decision_latency_s"]})
    spalten = ["nr", "handlung", "zeit_handlung", "versatz_s", "zeit_candidate", "knoten_im_run",
               "raw_prediction", "B0_output", "B1_output", "decision_latency_s"]
    with open(ordner / "abgleich.csv", "w", newline="", encoding="utf-8") as fh:
        schreiber = csv.DictWriter(fh, fieldnames=spalten)
        schreiber.writeheader()
        schreiber.writerows(zeilen)
    print(f"\n{ordner / 'abgleich.csv'}")


if __name__ == "__main__":
    main()
