#!/usr/bin/env python3
"""Gemeinsame Hilfen der FF1-Nachauswertungen (P0-1 bis P0-3, 19.10.2026).

Alle Skripte dieses Ordners LESEN nur eingefrorene Ausgaben der Pipeline und
die Referenzdateien; sie trainieren nichts, aendern keine Regel und schreiben
ausschliesslich nach pipeline_output/evaluation/ff1/. GEN und COMBI werden in
jeder Eingabe ausgeschlossen und das Ausschliessen wird geprueft.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "NEW_analysis_captures"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "problem_b"))
from utils.configs import ANALYSIS_NEW_DIR, FF2_BEDINGUNGEN, EVALUATION_DIR, PREPARED_DIR, PREPARED_ZIGBEE_DIR, PROBLEM_B_DIR  # noqa: E402
from utils import configs as _configs  # noqa: E402
from analyse_kern import KOPPLUNG_TOLERANZ_S, MAC_DATA_REQUEST, lade_kanal  # noqa: E402

AUS_DIR = EVALUATION_DIR / "ff1"
GT_DIR = PREPARED_DIR / "ground_truth"
NICHT_ENTWICKLUNG = ("E-W-B-GEN", "E-COMBI") + tuple(sorted(FF2_BEDINGUNGEN))  # FF2-Bestaetigungslaeufe E7/E1/EU (R3 Option A, 21.10.2026; E1 und EU 01.11.2026)
assert set(NICHT_ENTWICKLUNG) == set(_configs.NICHT_ENTWICKLUNG), "Datensatzrollen weichen von utils/configs.py ab"
ZIELKLASSEN = ["window_open", "window_close", "motion", "shock"]
MODELLE = ["d7", "lr", "rf"]
SCHEMA = "pooled"
# Regelkonstanten der eingefrorenen Pipeline (nur gelesen, nie geaendert)
D6_TOLERANZ_S = KOPPLUNG_TOLERANZ_S           # 0,5 s
REGELN_PY = Path(__file__).resolve().parents[1] / "problem_b" / "regeln.py"

# Eingaben (eingefroren)
KANDIDATEN_GT = PROBLEM_B_DIR / "kandidaten_gt.csv"
KANDIDATEN_RECALL = PROBLEM_B_DIR / "kandidaten_recall.csv"
KANDIDATEN_RUNS = PROBLEM_B_DIR / "kandidaten_runs.csv"
VORHERSAGEN = PROBLEM_B_DIR / "klassifikation" / "vorhersagen.csv"
MELDUNGEN = PROBLEM_B_DIR / "dedup" / "meldungen.csv"
DEDUP_KLASSEN = PROBLEM_B_DIR / "dedup" / "klassen.csv"
DEDUP_FEHLALARME = PROBLEM_B_DIR / "dedup" / "fehlalarme.csv"
ZIGBEE_EVENTS = GT_DIR / "zigbee_events.csv"
EVENTS_LABELS = GT_DIR / "events.csv"
PRIMAERSIGNATUR = ANALYSIS_NEW_DIR / "events" / "events_primaersignatur.csv"
FOLGEVERKEHR = ANALYSIS_NEW_DIR / "events" / "events_folgeverkehr.csv"
FUSION_A1A3 = PROBLEM_B_DIR / "fusion_a1a3" / "zusammenfassung.csv"
FUSION_A1A3_LATENZ = PROBLEM_B_DIR / "fusion_a1a3" / "latenz.csv"
FUSION_A1A2 = PROBLEM_B_DIR / "fusion_a1a2" / "zusammenfassung.csv"
A2_ZUSAMMENFASSUNG = PROBLEM_B_DIR / "a2" / "zusammenfassung.csv"
A3_ZUSAMMENFASSUNG = PROBLEM_B_DIR / "a3" / "zusammenfassung.csv"
PROBLEM_A_KLASSE = EVALUATION_DIR / "problem_a" / "ablation_kern+abstand" / "metriken_klasse.csv"
EVAL_EVENTS = GT_DIR / "eval_events.csv"                       # Ereignis-IDs <-> Label-Trial
A3_ALERTS = PROBLEM_B_DIR / "a3" / "alerts.csv"
A3_RUNS = PROBLEM_B_DIR / "a3" / "kandidaten_runs.csv"
A3_KANDIDATEN_GT = PROBLEM_B_DIR / "a3" / "kandidaten_gt.csv"
FUSION_A1A3_ROOTS = PROBLEM_B_DIR / "fusion_a1a3" / "roots.csv"
LIVE_MODELL_PARAMETER = PROBLEM_B_DIR / "live_modell" / "lr_kern_abstand_parameter.json"


def frames_pfad(condition: str, run: str) -> Path:
    """Aufbereitete Zigbee-Frames eines Runs (prepared/zigbee/<cond>/<run>/...)."""
    return PREPARED_ZIGBEE_DIR / condition / run / f"{condition}_{run}_ZIGBEE.csv"


def polls_des_knotens(frames: pd.DataFrame, knoten: str):
    """Zeiten (ns, sortiert) der MAC Data Requests eines Knotens; dieselbe
    Definition wie in features/build_features.py (Funkverkehr.polls)."""
    p = frames[(frames["wpan_frame_type"] == "0x0003") & (frames["wpan_cmd"] == MAC_DATA_REQUEST)
               & (frames["wpan_src16"] == knoten)]
    return p["epoch_ns"].to_numpy()


def nur_entwicklung(df: pd.DataFrame, name: str) -> pd.DataFrame:
    """Holdout und Stresstest ausschliessen und melden, falls sie vorkamen."""
    if "condition" not in df.columns:
        return df
    drin = set(df["condition"]) & set(NICHT_ENTWICKLUNG)
    if drin:
        print(f"   Hinweis: {name} enthaelt {sorted(drin)}; Zeilen werden ausgeschlossen")
    return df[~df["condition"].isin(NICHT_ENTWICKLUNG)].copy()


def pruefe_ohne_holdout(df: pd.DataFrame, name: str) -> None:
    if "condition" in df.columns and set(df["condition"]) & set(NICHT_ENTWICKLUNG):
        raise ValueError(f"{name}: Holdout/Stresstest in der Ausgabe")


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    """95-%-Wilson-Intervall. NUR deskriptiv: Ereignisse eines Runs sind nicht
    unabhaengig (festes Raster, ein Bediener)."""
    if n == 0:
        return (math.nan, math.nan)
    p = k / n
    mitte = (p + z * z / (2 * n)) / (1 + z * z / n)
    halb = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (round(max(0.0, mitte - halb), 4), round(min(1.0, mitte + halb), 4))


def run_streuung(df: pd.DataFrame, richtig: str) -> tuple[float, float, int]:
    """Kleinster und groesster Anteil 'richtig' ueber Runs mit mindestens einem
    Ereignis; dazu die Zahl der Runs. Ergaenzt das Wilson-Intervall um die
    Run-Ebene (Abhaengigkeit innerhalb eines Runs)."""
    if df.empty:
        return (math.nan, math.nan, 0)
    je_run = df.groupby(["condition", "run"])[richtig].mean()
    return (round(float(je_run.min()), 4), round(float(je_run.max()), 4), int(len(je_run)))


def schreibe(pfad: Path, df: pd.DataFrame) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(pfad, index=False, encoding="utf-8", lineterminator="\n")
    print(f"   geschrieben: {pfad.relative_to(EVALUATION_DIR.parent.parent)} ({len(df)} Zeilen)")
