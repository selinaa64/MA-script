#!/usr/bin/env python3
"""Gemeinsame Pruefschritte der FF2-Staerkung (Praeregistrierung 1.0, output/ff2_staerkung/).

    pruefe_praeregistrierung()  bricht ab, wenn praeregistrierung.json nicht mehr den eingefrorenen
                                SHA-256 aus praeregistrierung.sha256 hat
    schnappschuss() / pruefe_unveraendert()
                                SHA-256 aller Dateien unter 02_BL_events/pipeline_output und
                                03_IDS/output ausserhalb von ff2_staerkung, vor und nach jedem Lauf;
                                jede Abweichung bricht ab (Rohdaten und Ergebnisse bleiben unberuehrt)
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ids import konfig  # noqa: E402

FF2S = konfig.OUTPUT_DIR / "ff2_staerkung"
PRAEREG = FF2S / "praeregistrierung.json"
PRAEREG_SHA = FF2S / "praeregistrierung.sha256"
GESCHUETZT = (konfig.BL_ROOT / "pipeline_output", konfig.OUTPUT_DIR)


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def pruefe_praeregistrierung() -> str:
    soll = PRAEREG_SHA.read_text(encoding="utf-8").split()[0]
    ist = sha(PRAEREG)
    if ist != soll:
        raise SystemExit(f"ABBRUCH: praeregistrierung.json wurde nach dem Einfrieren veraendert ({ist} != {soll})")
    return ist


def schnappschuss() -> dict[str, str]:
    aus = {}
    for wurzel in GESCHUETZT:
        for p in sorted(wurzel.rglob("*")):
            if p.is_file() and FF2S not in p.parents:
                aus[str(p.relative_to(konfig.BL_ROOT.parent))] = sha(p)
    return aus


def pruefe_unveraendert(vorher: dict[str, str]) -> None:
    nachher = schnappschuss()
    if nachher != vorher:
        neu = sorted(set(nachher) - set(vorher))
        weg = sorted(set(vorher) - set(nachher))
        anders = sorted(k for k in set(vorher) & set(nachher) if vorher[k] != nachher[k])
        raise SystemExit(f"ABBRUCH: geschuetzte Ausgaben veraendert: neu {neu[:5]}, fehlend {weg[:5]}, geaendert {anders[:5]}")


def schreibe(ordner: Path, name: str, df: pd.DataFrame) -> None:
    ordner.mkdir(parents=True, exist_ok=True)
    df.to_csv(ordner / name, index=False, encoding="utf-8", lineterminator="\n")
    print(f"   geschrieben: {ordner.relative_to(konfig.OUTPUT_DIR)}/{name} ({len(df)} Zeilen)")


def schreibe_manifest(ordner: Path, inhalt: dict, name: str = "manifest.json") -> None:
    ordner.mkdir(parents=True, exist_ok=True)
    (ordner / name).write_text(json.dumps(inhalt, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"   geschrieben: {ordner.relative_to(konfig.OUTPUT_DIR)}/{name}")
