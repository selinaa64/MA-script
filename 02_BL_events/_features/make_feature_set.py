#!/usr/bin/env python3
"""Stufe 3, Teil C: aus der gemeinsamen Matrix die einzelnen Feature-Sets.

Waehlt Spalten (Kanaele), Zeilen (Config, Runs, Negativauswahl) und setzt das
Label. Rechnet selbst KEIN Merkmal - sonst waeren die Sets nicht vergleichbar.

    Angreifer                                          Betreiber
    A-ZB          Zigbee, alle Configs                 B-ZB   Zigbee, alle Runs
    A-ZB-strikt   Zigbee, nur A/C                      B-ALL  beide + Port 8444
    A-ETH         eth0, nur A/C, ohne 8444 und RST
    A-BOTH        beide, nur A/C, ohne 8444 und RST

Warum der Angreifer auf ALLE Configs darf, der eth0-Angreifer aber nicht:
Zigbee ist config-invariant (die Paketraten je Ereignistyp streuen zwischen
den Configs so stark wie innerhalb), eth0 dagegen vollstaendig config-bestimmt
(vier Byteratenbaender ohne Ueberlappung, Faktor 10 zwischen A und D). Ein
eth0-Modell aus B/D saehe beim Opfer ohne API-Client nie gesehenen Verkehr.

Warum RST beim Angreifer fehlt: gemessen ist er ein reiner Config-Indikator
(A 0-1, C exakt 0, B 1-11, D 2-11). In A/C traegt er nichts (Wichtigkeit
0,0001), fuer den Betreiber ist er der Fingerabdruck des API-Clients.

Aufruf:
    python features/make_feature_set.py            alle Sets
    python features/make_feature_set.py A-ZB B-ZB  nur diese
"""

from __future__ import annotations

import collections
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import FEATURES_DIR, ensure_dirs

VERSION = "v01"

WINDOWS_DIR = FEATURES_DIR / "_windows"
WINDOW_FEATURES_CSV = WINDOWS_DIR / "window_features.csv"

META_COLUMNS = {
    "group", "condition", "run", "config",
    "start_ns", "end_ns", "anchor_ns",
    "event_class", "trial", "is_attack", "kind",
}

# Der Generalisierungsrun ist Holdout und wird GENAU EINMAL ganz am Ende
# angefasst, wenn alle Entscheidungen gefallen sind.
HOLDOUT_CONDITIONS = {"E-W-B-GEN"}

# --- Negativauswahl -----------------------------------------------------
#
# Ohne Regel stammen 2159 von 2476 Negativfenstern aus B-LONG/run01 allein.
# Das waere ein doppelter Confounder: eine Aufnahme und eine Config.
#
# TRAIN_FRACTION  erste zwei Drittel jeder Langzeitaufnahme -> Training,
#                 letztes Drittel -> Fehlalarmmessung
# GUARD_WINDOWS   Schutzabstand dazwischen, damit kein Fenster beide Seiten
#                 beruehrt
# MAX_NEG_PER_RUN Deckelung, damit keine Aufnahme die Klasse dominiert
TRAIN_FRACTION = 2 / 3
GUARD_WINDOWS = 2
MAX_NEG_PER_RUN = 400
LONG_RUN_CONDITIONS = {"B-LONG", "B-LONG-A"}


def columns_of(header: list[str], *prefixes: str) -> list[str]:
    return [c for c in header if c not in META_COLUMNS
            and any(c.startswith(p) for p in prefixes)]


def build_definitions(header: list[str]) -> dict:
    zigbee = columns_of(header, "zb_", "zbREL_", "zbLEN_", "zbEV_")
    zigbee_sw = columns_of(header, "zbSW_")
    eth_all = columns_of(header, "eth_")
    eth_sw = columns_of(header, "ethSW_")

    # zbREL_n_sender ist in allen 2658 Fenstern konstant 3 - keine Information.
    zigbee = [c for c in zigbee if c != "zbREL_n_sender"]
    # Teilfenster auf Zigbee gemessen leicht schaedlich (-0,011), auf eth0
    # deutlich hilfreich (+0,140). Deshalb nur eth.
    eth_attacker = [c for c in eth_all if c not in ("eth_p8444", "eth_rst")] + eth_sw
    eth_operator = eth_all + eth_sw

    return {
        "A-ZB": dict(
            columns=zigbee, configs=None, labels="event_class", negatives=True,
            note="Angreifer, Zigbee, alle Configs (Invarianzannahme)"),
        "A-ZB-strikt": dict(
            columns=zigbee, configs={"A", "C"}, labels="event_class", negatives=True,
            note="Angreifer, Zigbee, nur A/C - Kontrollvariante ohne Invarianzannahme"),
        "A-ETH": dict(
            columns=eth_attacker, configs={"A", "C"}, labels="event_class", negatives=True,
            note="Angreifer, eth0, nur A/C, ohne Port 8444 und ohne RST"),
        "A-BOTH": dict(
            columns=zigbee + eth_attacker, configs={"A", "C"}, labels="event_class",
            negatives=True, note="Angreifer, beide Kanaele, nur A/C"),
        "B-ZB": dict(
            columns=zigbee, configs=None, labels="is_attack", negatives=True,
            note="Betreiber, Zigbee, alle Runs"),
        "B-ALL": dict(
            columns=zigbee + zigbee_sw + eth_operator, configs=None, labels="is_attack",
            negatives=True, note="Betreiber, beide Kanaele inkl. Port-8444-METADATEN "
                                 "(nie Long-Poll-Inhalt)"),
    }


def select_negatives(rows: list[dict]) -> tuple[list[dict], dict]:
    """Zeitschnitt, Schutzabstand, Deckelung. Gibt Auswahl und Protokoll zurueck."""
    by_run: dict[tuple[str, str], list[dict]] = collections.defaultdict(list)
    for r in rows:
        by_run[(r["condition"], r["run"])].append(r)

    train, holdout, log = [], [], {}
    for key, group in sorted(by_run.items()):
        group.sort(key=lambda r: int(r["start_ns"]))
        if key[0] in LONG_RUN_CONDITIONS:
            cut = int(len(group) * TRAIN_FRACTION)
            part_train = group[:cut]
            part_holdout = group[cut + GUARD_WINDOWS:]
        else:
            part_train, part_holdout = group, []
        if len(part_train) > MAX_NEG_PER_RUN:
            step = len(part_train) / MAX_NEG_PER_RUN
            part_train = [part_train[int(i * step)] for i in range(MAX_NEG_PER_RUN)]
        for r in part_train:
            r["_holdout"] = False
        for r in part_holdout:
            r["_holdout"] = True
        train.extend(part_train)
        holdout.extend(part_holdout)
        log[f"{key[0]}/{key[1]}"] = {
            "gesamt": len(group),
            "training": len(part_train),
            "fehlalarmmessung": len(part_holdout),
        }
    return train + holdout, log


def write_set(name: str, spec: dict, rows: list[dict]) -> None:
    keep_meta = ["group", "condition", "run", "config", "start_ns", "end_ns",
                 "anchor_ns", "event_class", "is_attack", "kind", "split"]

    subset = [r for r in rows if r["condition"] not in HOLDOUT_CONDITIONS]
    if spec["configs"] is not None:
        subset = [r for r in subset if r["config"] in spec["configs"]]

    positives = [r for r in subset if r["kind"] == "positiv"]
    negatives_log: dict = {}
    if spec["negatives"]:
        negatives = [r for r in subset if r["kind"] == "negativ"]
        negatives, negatives_log = select_negatives(negatives)
    else:
        negatives = []

    selected = positives + negatives
    for r in selected:
        # Betreiber: Sensorereignisse sind NORMALBETRIEB, nicht Angriff.
        # Die Positivklasse des IDS sind ausschliesslich Angriffe, und die
        # sind noch nicht aufgenommen.
        r["is_attack"] = 0
        r["split"] = "holdout_fp" if r.get("_holdout") else "train"

    out_dir = FEATURES_DIR / f"{name}_{VERSION}"
    out_dir.mkdir(parents=True, exist_ok=True)
    columns = keep_meta + spec["columns"]
    with (out_dir / "features.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(selected)

    manifest = {
        "feature_set": name,
        "version": VERSION,
        "erzeugt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "beschreibung": spec["note"],
        "labelraum": spec["labels"],
        "fenster": {"anker": "manuelles Label", "vor_s": 5.0, "nach_s": 35.0,
                    "laenge_s": 40.0, "identisch_ueber_alle_sets": True},
        "config_filter": sorted(spec["configs"]) if spec["configs"] else "alle",
        "holdout_ausgeschlossen": sorted(HOLDOUT_CONDITIONS),
        "n_fenster": len(selected),
        "n_ereignisfenster": len(positives),
        "n_freie_fenster": len(negatives),
        "runs": sorted({f'{r["condition"]}/{r["run"]}' for r in selected}),
        "merkmalsspalten": spec["columns"],
        "n_merkmale": len(spec["columns"]),
        "negativauswahl": {
            "aktiv": spec["negatives"],
            "train_anteil_langlauf": TRAIN_FRACTION,
            "schutzabstand_fenster": GUARD_WINDOWS,
            "deckelung_je_run": MAX_NEG_PER_RUN,
            "je_run": negatives_log,
        },
        "hinweise": [
            "Port-8444-METADATEN nur in B-ALL; Long-Poll-INHALT nie als Merkmal.",
            "Keine festen Kurzadressen, keine feste IP, keine PAN-ID, kein "
            "entschluesselter Inhalt.",
            "zbLEN_len52 ist keine reine Ereignissignatur: 2-h-Statusbericht, "
            "12 Vorkommen pro Tag ohne Ereignis (K56).",
        ],
    }
    if spec["labels"] == "is_attack":
        manifest["hinweise"].append(
            "Positivklasse leer: Angriffsaufnahmen fehlen noch. Bis dahin nur "
            "als Einklassenmodell auf der Normalklasse verwendbar.")

    with (out_dir / "manifest.json").open("w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2, ensure_ascii=False)

    rolle = "normal" if spec["labels"] == "is_attack" else "positiv"
    print(f"   {name:<14}{len(selected):>6} Fenster  "
          f"{len(positives):>4} Ereignis ({rolle})  {len(negatives):>5} frei  "
          f"{len(spec['columns']):>3} Merkmale")


def main() -> None:
    ensure_dirs()
    with WINDOW_FEATURES_CSV.open(encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        header = list(reader.fieldnames or [])
        rows = list(reader)

    definitions = build_definitions(header)
    wanted = sys.argv[1:] or list(definitions)

    print(f"{WINDOW_FEATURES_CSV}: {len(rows)} Fenster, "
          f"{len(header) - len(META_COLUMNS)} Merkmale\n")
    for name in wanted:
        if name not in definitions:
            print(f"   unbekanntes Set: {name}")
            continue
        write_set(name, definitions[name], rows)
    print(f"\n{FEATURES_DIR}")


if __name__ == "__main__":
    main()
