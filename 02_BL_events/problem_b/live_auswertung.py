#!/usr/bin/env python3
"""Problem B, Live: Gegenueberstellung eines Live-Tests (Protokoll gegen Tracker).

Stellt die protokollierten Handlungen (gt_protokoll.csv, live_gt.py) neben
die Kandidaten und Entscheidungen des Trackers. KEINE Evaluation und keine
Deutung: die Zeit im Protokoll ist die Ansage, von Hand ausgefuehrt, und es
sind wenige Handlungen. Nach diesen Ergebnissen wird nichts an Merkmalen,
Regeln oder Modell geaendert (docs/problem_b_freeze.md).

    python3 problem_b/live_auswertung.py [--log-dir <Ordner>]

ZWEI DARSTELLUNGEN, je Block des Protokolls
    je Handlung   wenn alle Handlungen des Blocks mindestens ZUORDNUNG_VOR_S +
                  ZUORDNUNG_NACH_S auseinanderliegen: einer Handlung gehoeren
                  die Entscheidungen, deren Kandidat zwischen ZUORDNUNG_VOR_S
                  vor und ZUORDNUNG_NACH_S nach der Ansage liegt. Die Spanne
                  deckt die Reaktionszeit der Hand und ist kuerzer als der
                  Abstand zur Rueckstellung einer Erschuetterung (rund 30 s)
    als Folge     bei kuerzeren Abstaenden (Stressbloecke) ist die Zuordnung
                  je Handlung nicht eindeutig. Dann stehen die Handlungsfolge
                  und die Folge ALLER Kandidaten des Blocks (auch
                  immediate_followup) untereinander, ohne Zuordnung. Der Block
                  reicht von ZUORDNUNG_VOR_S vor seiner ersten Ansage bis
                  FOLGE_NACHLAUF_S nach seiner letzten (die Rueckstellung
                  einer Erschuetterung kommt rund 30 s spaeter)

ZEITBASIS DES ABGLEICHS: Protokoll und Ankunftszeit des Frames liegen beide
auf der Systemzeit des Pi (ankunft_systemzeit_ns). Fehlt die Ankunftszeit
(aeltere Laeufe), wird der Zeitstempel des Sniffers genommen; der laeuft der
Systemzeit um rund 0,6 s je Stunde voraus.

shock_lock_planned stammt aus dem Protokoll. shock_lock_observed wird hier
NICHT erzeugt.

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
FOLGE_NACHLAUF_S = 40.0
SPALTEN = ["darstellung", "block", "nr", "handlung", "sanft", "warte_davor_s",
           "shock_lock_planned", "zeit_handlung", "versatz_s", "zeit_candidate", "knoten_im_run",
           "r1_rolle", "zweiter_52_vorhanden", "raw_prediction", "B0_output", "B1_output",
           "B1_unterdrueckt", "decision_latency_s"]


def lies(pfad: Path) -> list[dict]:
    if not pfad.exists():
        raise SystemExit(f"{pfad} fehlt")
    with open(pfad, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def zeit_ns(zeile: dict) -> int:
    """Systemzeit der Ankunft, sonst der Zeitstempel des Sniffers."""
    return int(zeile.get("ankunft_systemzeit_ns") or zeile["timestamp_candidate"])


def aus_entscheidung(e: dict | None) -> dict:
    if e is None:
        return {}
    return {s: e.get(s, "") for s in ("zweiter_52_vorhanden", "raw_prediction", "B0_output",
                                      "B1_output", "B1_unterdrueckt", "decision_latency_s")}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--log-dir", type=Path)
    ordner = parser.parse_args().log_dir or neuester_ordner()
    gt = lies(ordner / "gt_protokoll.csv")
    entscheidungen = lies(ordner / "entscheidungen.csv")
    kandidaten = lies(ordner / "kandidaten.csv")
    je_kandidat = {(e["timestamp_candidate"], e["knoten_im_run"]): e for e in entscheidungen}
    for g in gt:
        g.setdefault("block", "")
    print(f"Gegenueberstellung {ordner.name}: {len(gt)} Handlungen, {len(kandidaten)} Kandidaten, "
          f"{len(entscheidungen)} Entscheidungen (Live-Test, keine Evaluation)")

    bloecke: dict[str, list[dict]] = {}
    for g in gt:
        bloecke.setdefault(g["block"], []).append(g)
    vergeben: set[tuple[str, str]] = set()
    zeilen = []
    for block, handlungen in bloecke.items():
        zeiten = [int(g["epoch_ns"]) for g in handlungen]
        eng = any((b - a) / 1e9 < ZUORDNUNG_VOR_S + ZUORDNUNG_NACH_S
                  for a, b in zip(zeiten, zeiten[1:]))
        kopf = {"block": block}
        if not eng:
            print(f"\nBlock '{block}' - je Handlung")
            print(f"{'nr':>3} {'Handlung':<13} {'sanft':<6} {'Zeit':<13} {'Versatz':>8}  "
                  f"{'zw.52':<6} {'Modell':<13} {'B0':<13} {'B1_trigger':<13} Latenz")
            for g in handlungen:
                t = int(g["epoch_ns"])
                basis = kopf | {"darstellung": "je_handlung", "nr": g["nr"],
                                "handlung": g["aktion"], "sanft": g.get("sanft", ""),
                                "warte_davor_s": g.get("warte_davor_s", ""),
                                "shock_lock_planned": g.get("shock_lock_planned", ""),
                                "zeit_handlung": g["zeit_lokal"]}
                treffer = [e for e in entscheidungen
                           if (e["timestamp_candidate"], e["knoten_im_run"]) not in vergeben
                           and -ZUORDNUNG_VOR_S <= (zeit_ns(e) - t) / 1e9 <= ZUORDNUNG_NACH_S]
                if not treffer:
                    print(f"{g['nr']:>3} {g['aktion']:<13} {str(g.get('sanft', '')):<6} "
                          f"{g['zeit_lokal'][11:]:<13} {'-':>8}  keine Entscheidung in der Spanne")
                    zeilen.append(basis)
                for e in treffer:
                    vergeben.add((e["timestamp_candidate"], e["knoten_im_run"]))
                    versatz = round((zeit_ns(e) - t) / 1e9, 2)
                    print(f"{g['nr']:>3} {g['aktion']:<13} {str(g.get('sanft', '')):<6} "
                          f"{g['zeit_lokal'][11:]:<13} {versatz:>7}s  "
                          f"{e['zweiter_52_vorhanden']:<6} {e['raw_prediction']:<13} "
                          f"{e['B0_output'] or '-':<13} {e['B1_output'] or '-':<13} "
                          f"{e['decision_latency_s']} s")
                    zeilen.append(basis | {"versatz_s": versatz,
                                           "zeit_candidate": e["zeit_candidate"],
                                           "knoten_im_run": e["knoten_im_run"],
                                           "r1_rolle": "root"} | aus_entscheidung(e))
            continue

        print(f"\nBlock '{block}' - als Folge (Abstaende zu kurz fuer eine Zuordnung je Handlung)")
        print("   Handlungen:")
        for g in handlungen:
            print(f"      {g['zeit_lokal'][11:]}  {g['aktion']:<13} warte {g.get('warte_davor_s', '')} s"
                  f"  shock_lock_planned={g.get('shock_lock_planned', '')}")
            zeilen.append(kopf | {"darstellung": "folge_handlung", "nr": g["nr"],
                                  "handlung": g["aktion"], "sanft": g.get("sanft", ""),
                                  "warte_davor_s": g.get("warte_davor_s", ""),
                                  "shock_lock_planned": g.get("shock_lock_planned", ""),
                                  "zeit_handlung": g["zeit_lokal"]})
        von, bis = zeiten[0] - ZUORDNUNG_VOR_S * 1e9, zeiten[-1] + FOLGE_NACHLAUF_S * 1e9
        print("   Kandidaten (Zeit seit der ersten Ansage des Blocks):")
        for k in kandidaten:
            if not von <= zeit_ns(k) <= bis:
                continue
            e = je_kandidat.get((k["timestamp_candidate"], k["knoten_im_run"]))
            if e is not None:
                vergeben.add((k["timestamp_candidate"], k["knoten_im_run"]))
            seit = round((zeit_ns(k) - zeiten[0]) / 1e9, 2)
            text = (f"zw.52={e['zweiter_52_vorhanden']} modell={e['raw_prediction']} "
                    f"B0={e['B0_output'] or '-'} B1={e['B1_output'] or '-'}" if e else "")
            print(f"      {k['zeit_candidate'][11:]}  +{seit:>6} s  {k['knoten_im_run']} "
                  f"{k['r1_rolle']:<19} {text}")
            zeilen.append(kopf | {"darstellung": "folge_kandidat", "versatz_s": seit,
                                  "zeit_candidate": k["zeit_candidate"],
                                  "knoten_im_run": k["knoten_im_run"],
                                  "r1_rolle": k["r1_rolle"]} | aus_entscheidung(e))

    rest = [e for e in entscheidungen
            if (e["timestamp_candidate"], e["knoten_im_run"]) not in vergeben]
    print(f"\nEntscheidungen ausserhalb aller Bloecke bzw. Spannen: {len(rest)}")
    for e in rest:
        print(f"    {e['zeit_candidate'][11:]} {e['knoten_im_run']} zw.52={e['zweiter_52_vorhanden']} "
              f"modell={e['raw_prediction']} B0={e['B0_output'] or '-'} B1={e['B1_output'] or '-'}")
        zeilen.append({"darstellung": "ohne_handlung", "zeit_candidate": e["zeit_candidate"],
                       "knoten_im_run": e["knoten_im_run"], "r1_rolle": "root"}
                      | aus_entscheidung(e))
    with open(ordner / "abgleich.csv", "w", newline="", encoding="utf-8") as fh:
        schreiber = csv.DictWriter(fh, fieldnames=SPALTEN)
        schreiber.writeheader()
        schreiber.writerows(zeilen)
    print(f"\n{ordner / 'abgleich.csv'}")


if __name__ == "__main__":
    main()
