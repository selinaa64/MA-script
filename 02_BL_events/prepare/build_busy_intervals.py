#!/usr/bin/env python3
"""Stufe 2, Teil A5: Sperrintervalle fuer die Nullverteilung.

Negativbeispiele werden als zufaellige Zeitfenster aus den Aufnahmen gezogen.
Faellt ein solches Fenster auf ein echtes Ereignis, lernt das Modell
Ereignisverkehr als Normalzustand - und die gemessene Fehlalarmrate ist falsch.

Diese Datei sagt, wo NICHT gezogen werden darf. Wer alle Zeilen als gesperrt
behandelt, ist auf der sicheren Seite; die Spalte `reason` erlaubt eine
weniger konservative Auswahl.

Zwei Arten von Sperrintervall:

    sensor_report      um jede Meldung aus eval_events.csv
    no_api_reference   der GANZE Run, wenn er gelabelte Ereignisse hat, aber
                       keine Long-Poll-Referenz. Dort ist zwar bekannt, WANN
                       gelabelt wurde, aber nicht, ob der Sensor zusaetzlich
                       ungelabelt ausgeloest hat (vgl. K26). "Keine Ereignisse
                       bekannt" ist nicht dasselbe wie "keine vorhanden".

Ausgabe: pipeline_output/prepared/ground_truth/busy_intervals.csv

WICHTIG: Ausschliesslich fuer die Zusammenstellung der Datensaetze. Der
Detektor darf diese Datei nicht lesen.
"""

from __future__ import annotations

import collections
import csv
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import PREPARED_DIR, ensure_dirs

NS = 1_000_000_000

RUN_INDEX_CSV = PREPARED_DIR / "run_index.csv"
GT_DIR = PREPARED_DIR / "ground_truth"
EVAL_EVENTS_CSV = GT_DIR / "eval_events.csv"
RUN_GT_CSV = GT_DIR / "run_gt.csv"
BUSY_INTERVALS_CSV = GT_DIR / "busy_intervals.csv"

# Rand um jede Meldung.
#
# PRE_ROLL entspricht der Fensterbreite: ein Merkmalsfenster, das 60 s vor
# seinem Anker beginnt, darf nicht in ein Ereignis hineinreichen.
#
# POST_ROLL ist bewusst grosszuegiger. Es deckt die Fensterbreite ab und
# zusaetzlich Verkehr, der nach einer Meldung nachlaeuft und selbst keine
# eigene Meldung erzeugt - etwa die Ereignisframes ohne API-Entsprechung aus
# K30. Die Rueckstellung des Erschuetterungssensors braucht es NICHT
# abzudecken, denn sie ist eine eigene Meldung mit eigenem Sperrintervall.
#
# Der Preis ist gering: die Baselines liefern rund 28 Stunden freie Zeit,
# davon 24 aus B-LONG allein. Es lohnt nicht, Nullflaeche aus den Event-Runs
# zusammenzukratzen und dafuer Kontamination zu riskieren.
PRE_ROLL_S = 60.0
POST_ROLL_S = 150.0


def utc_text(ns: int) -> str:
    return datetime.fromtimestamp(ns / NS, tz=timezone.utc).isoformat(
        timespec="milliseconds")


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def load_windows() -> dict[tuple[str, str], tuple[int, int]]:
    """(condition, run) -> (valid_from_ns, valid_to_ns) fuer auswertbare Runs."""
    return {(r["condition"], r["run"]): (int(r["valid_from_ns"]), int(r["valid_to_ns"]))
            for r in read_csv(RUN_INDEX_CSV)
            if str(r["usable"]).strip().lower() == "true"}


def build() -> list[dict]:
    windows = load_windows()
    events = read_csv(EVAL_EVENTS_CSV)
    run_gt = {(r["condition"], r["run"]): r for r in read_csv(RUN_GT_CSV)}

    je_run = collections.defaultdict(list)
    for e in events:
        je_run[(e["condition"], e["run"])].append(e)

    zeilen = []
    for key in sorted(windows):
        valid_from, valid_to = windows[key]
        lfd = 0

        def anfuegen(von: int, bis: int, grund: str,
                     event_id: str = "", event_class: str = "") -> None:
            """Ein Sperrintervall, auf das Gueltigkeitsfenster beschnitten."""
            nonlocal lfd
            von, bis = max(von, valid_from), min(bis, valid_to)
            if bis <= von:
                return
            lfd += 1
            zeilen.append({
                "condition": key[0], "run": key[1],
                "interval_id": f"{key[0]}_{key[1]}_b{lfd:04d}",
                "from_ns": von, "to_ns": bis,
                "from_utc": utc_text(von), "to_utc": utc_text(bis),
                "duration_s": round((bis - von) / NS, 3),
                "reason": grund,
                "source_event_id": event_id,
                "source_event_class": event_class,
            })

        # 1. Um jede bekannte Meldung.
        for e in sorted(je_run.get(key, []), key=lambda e: int(e["event_epoch_ns"])):
            t = int(e["event_epoch_ns"])
            anfuegen(t - int(PRE_ROLL_S * NS),   # 1. Anfang  = Ereigniszeit − 60 s
                    t + int(POST_ROLL_S * NS),  # 2. Ende    = Ereigniszeit + 150 s
                    "sensor_report",            # 3. warum gesperrt
                    e["event_id"],              # 4. welches Ereignis
                    e["event_class"])           # 5. welche Klasse

        # 2. Ganzer Run, wenn Ereignisse gelabelt sind, aber die Referenz fehlt.
        gt = run_gt.get(key)
        if (gt and int(gt["n_sensor_events"]) > 0
                and str(gt["has_longpoll_gt"]).strip().lower() != "true"):
            anfuegen(valid_from, valid_to, "no_api_reference")

    return zeilen


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    ensure_dirs()
    GT_DIR.mkdir(parents=True, exist_ok=True)
    rows = build()
    write_csv(BUSY_INTERVALS_CSV, rows)

    print(f"{BUSY_INTERVALS_CSV}: {len(rows)} Sperrintervalle")
    per_grund = collections.Counter(r["reason"] for r in rows)
    for grund, n in sorted(per_grund.items()):
        print(f"   {grund:<20}{n:>5}")
    print(f"\n   Rand je Meldung: -{PRE_ROLL_S:.0f} s bis +{POST_ROLL_S:.0f} s")


if __name__ == "__main__":
    main()
