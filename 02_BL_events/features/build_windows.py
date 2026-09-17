#!/usr/bin/env python3
"""Stufe 3, Teil A: Fensterliste.

Erzeugt die Zeitintervalle, ueber die spaeter Merkmale gerechnet werden.
Diese Stufe ist bewusst UNABHAENGIG vom Feature-Set: sie legt nur fest,
WELCHE Intervalle es gibt und WAS darin passiert ist. Die Auswahl (welche
Configs, welche Runs, welches Label) faellt erst in Stufe C.

Der Grund fuer die Trennung: alle sechs Feature-Sets muessen dieselbe
Fensterdefinition benutzen. Sonst vergleicht `A-ZB` gegen `B-ZB` nicht den
Datenzugang, sondern die Fensterung.

ANKER: das manuelle Label, nicht der Zigbee-Ereignisframe.
    Ein Anker aus dem Zigbee-Kanal wuerde die Fensterlage von einem Kanal
    abhaengig machen, den der eth0-Angreifer gar nicht hat - die eth0-
    Merkmale laegen dann in einem Intervall, das jemand mit Funkzugang
    praezise gelegt hat. Das Label ist kanalneutral.
    Nebeneffekt, erwuenscht: der Versatz Label -> Sensormeldung schwankt
    (bei Erschuetterung bis 3,2 s), das Ereignis sitzt also an einer
    jitternden Position im Fenster. Bei einem Zigbee-Anker laege es immer
    exakt gleich und das Modell koennte "schau an Position X" lernen.

FENSTER: [Label - 5 s, Label + 35 s], also 40 s. Hergeleitet aus:
    laengster Abstand Label -> Rueckstellung   33,6 s  (E-S-B run04)
    ETH-Block beginnt vor dem Label            bis 3,6 s
    kleinster Abstand Label zum Gueltigkeitsrand 37,8 s (E-W-B run04)
    Kuerzer schneidet die Rueckstellung der Erschuetterung ab, laenger
    wuerde in zwei Runs Fenster abschneiden.

BEIDE LABELRAEUME stehen nebeneinander in der Ausgabe:
    event_class   Angreifer:  window_open | window_close | motion | shock | none
    is_attack     Betreiber:  0 | 1

Ausgabe: pipeline_output/features/_windows/windows.csv
"""

from __future__ import annotations

import collections
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import PREPARED_DIR, FEATURES_DIR, ensure_dirs

NS = 1_000_000_000

PRE_S = 5.0
POST_S = 35.0
WIN_NS = int((PRE_S + POST_S) * NS)

RUN_INDEX_CSV = PREPARED_DIR / "run_index.csv"
GT_DIR = PREPARED_DIR / "ground_truth"
EVENTS_CSV = GT_DIR / "events.csv"
BUSY_INTERVALS_CSV = GT_DIR / "busy_intervals.csv"

WINDOWS_DIR = FEATURES_DIR / "_windows"
WINDOWS_CSV = WINDOWS_DIR / "windows.csv"

COLUMNS = [
    "group", "condition", "run", "config",
    "start_ns", "end_ns", "anchor_ns",
    "event_class", "trial", "is_attack", "kind",
]


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def config_of(condition: str) -> str:
    """Config A/B/C/D aus dem Bedingungsnamen.

    B-LONG, B-SESSION und E-COMBI wurden in Config B aufgenommen
    (App zu, API-Client an); ihr Name traegt den Buchstaben nicht.

    Unbekannte Namen sind ein Fehler (Audit P3-3): frueher fiel alles
    Unbekannte still auf "B" - ein Tippfehler im Bedingungsnamen haette
    Fenster der falschen Config zugeordnet, ohne aufzufallen.
    """
    if condition in ("B-LONG", "B-SESSION", "E-COMBI"):
        return "B"
    if condition.endswith("-GEN"):
        condition = condition[:-4]
    last = condition.split("-")[-1]
    if last not in ("A", "B", "C", "D"):
        raise ValueError(f"Unbekannte Bedingung, Config nicht ableitbar: {condition!r}")
    return last


def positive_windows(run_index: dict, events: list[dict]) -> tuple[list[dict], list[str]]:
    """Ein Fenster je gelabeltem Sensorereignis, verankert am Label."""
    rows, skipped = [], []
    for e in events:
        key = (e["condition"], e["run"])
        if key not in run_index:
            continue
        valid_from = int(run_index[key]["valid_from_ns"])
        valid_to = int(run_index[key]["valid_to_ns"])
        anchor = int(e["epoch_ns"])
        start = anchor - int(PRE_S * NS)
        end = anchor + int(POST_S * NS)
        if start < valid_from or end > valid_to:
            skipped.append(f"{key[0]}/{key[1]} {e['action']} trial {e['trial']}")
            continue
        rows.append({
            "group": e["group"],
            "condition": e["condition"],
            "run": e["run"],
            "config": config_of(e["condition"]),
            "start_ns": start,
            "end_ns": end,
            "anchor_ns": anchor,
            "event_class": e["action"],
            "trial": e["trial"],
            "is_attack": 0,
            "kind": "positiv",
        })
    return rows, skipped


def free_intervals(valid_from: int, valid_to: int,
                   busy: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Gueltigkeitsfenster minus aller Sperrintervalle."""
    clipped = sorted((max(a, valid_from), min(b, valid_to)) for a, b in busy)
    merged: list[tuple[int, int]] = []
    for a, b in clipped:
        if b <= a:
            continue
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    free, cursor = [], valid_from
    for a, b in merged:
        if a > cursor:
            free.append((cursor, a))
        cursor = max(cursor, b)
    if cursor < valid_to:
        free.append((cursor, valid_to))
    return free


def negative_windows(run_index: dict,
                     busy: dict[tuple[str, str], list[tuple[int, int]]]) -> list[dict]:
    """ALLE Kandidaten: nicht ueberlappende Fenster ueber die freie Zeit.

    Die Auswahl daraus - Zeitschnitt je Langzeitaufnahme, Deckelung je Run,
    Schichtung nach Config - trifft Stufe C. Hier wird nichts weggeworfen,
    damit jede spaetere Regel dieselbe Grundmenge sieht.
    """
    rows = []
    for key, r in run_index.items():
        valid_from = int(r["valid_from_ns"])
        valid_to = int(r["valid_to_ns"])
        for a, b in free_intervals(valid_from, valid_to, busy.get(key, [])):
            start = a
            while start + WIN_NS <= b:
                rows.append({
                    "group": "baselines" if key[0].startswith("B-") else "events",
                    "condition": key[0],
                    "run": key[1],
                    "config": config_of(key[0]),
                    "start_ns": start,
                    "end_ns": start + WIN_NS,
                    "anchor_ns": start + int(PRE_S * NS),
                    "event_class": "none",
                    "trial": "",
                    "is_attack": 0,
                    "kind": "negativ",
                })
                start += WIN_NS
    return rows


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    ensure_dirs()

    run_index = {(r["condition"], r["run"]): r for r in read_csv(RUN_INDEX_CSV)}
    events = [r for r in read_csv(EVENTS_CSV) if r["kind"] == "sensor_event"]

    busy: dict[tuple[str, str], list[tuple[int, int]]] = collections.defaultdict(list)
    for r in read_csv(BUSY_INTERVALS_CSV):
        busy[(r["condition"], r["run"])].append((int(r["from_ns"]), int(r["to_ns"])))

    pos, skipped = positive_windows(run_index, events)
    neg = negative_windows(run_index, busy)
    rows = pos + neg
    write_csv(WINDOWS_CSV, rows)

    print(f"{WINDOWS_CSV}: {len(rows)} Fenster")
    print(f"   Fenster        [-{PRE_S:.0f} s, +{POST_S:.0f} s] = {PRE_S + POST_S:.0f} s")
    print(f"   positiv        {len(pos)}")
    print(f"   negativ        {len(neg)}")
    print(f"   Runs           {len({(r['condition'], r['run']) for r in rows})}")

    print("\n   Klassen:")
    for k, n in sorted(collections.Counter(r["event_class"] for r in rows).items()):
        print(f"      {k:<14}{n:>6}")

    print("\n   Config:")
    for k, n in sorted(collections.Counter(r["config"] for r in rows).items()):
        print(f"      {k:<14}{n:>6}")

    print("\n   Positivfenster je Klasse und Config:")
    tab = collections.Counter((r["event_class"], r["config"]) for r in pos)
    for k in sorted(tab):
        print(f"      {k[0]:<14}{k[1]}  {tab[k]:>4}")

    if skipped:
        print(f"\n   WARNUNG: {len(skipped)} Ereignisse zu nah am Rand des "
              f"Gueltigkeitsfensters, Fenster nicht gebildet:")
        for s in skipped:
            print(f"      {s}")


if __name__ == "__main__":
    main()
