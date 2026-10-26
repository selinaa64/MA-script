#!/usr/bin/env python3
"""Tests des E1-Piloten (python tests/test_pilot_e1.py).

Prueft Herkunft (ZIP-SHA), Referenz (jedes Label hat seinen Zigbee-Anker, keine Counter-Luecke),
die Entscheidungen je Phase und Zelle, den Indikatorverlauf, die Beobachtung "Sendung nach
Client-FIN" und die byteidentische Wiederholung, ohne dass eingefrorene Eingaben sich aendern.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent))
from ids import konfig  # noqa: E402

AUS = konfig.OUTPUT_DIR / "pilot_e1"
ZIP_SHA = "c75e58b786dadfd7"  # Anfang, gesetzt nach dem ersten Lauf (siehe manifest.json)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_herkunft_und_referenz():
    m = json.loads((AUS / "manifest.json").read_text(encoding="utf-8"))
    assert m["zip_sha256"].startswith(ZIP_SHA)
    assert round(m["stoppdauer_s"], 1) == 107.1
    lg = pd.read_csv(AUS / "pilot_label_gegenprobe.csv", keep_default_na=False)
    assert len(lg) == 6 and lg["anker_id"].nunique() == 6 and lg["abstand_s"].abs().max() < 0.5
    a = pd.read_csv(AUS / "pilot_anker.csv")
    assert (a["anchor_status"] == "ok").all() and (a["ereignisart"] == "primaer").sum() == 6


def test_entscheidungen_je_phase():
    e = pd.read_csv(AUS / "pilot_entscheidungen.csv", keep_default_na=False)
    d = e[e["IDS0"] != "keine_entscheidung"]
    assert set(d["zelle"]) == {"oraclexoracle", "classifier_lrxoracle", "oraclexdetektor", "classifier_lrxdetektor"}
    for zelle, g in d.groupby("zelle"):
        assert list(g["phase"]) == ["vor_stopp"] * 2 + ["stopp"] * 2 + ["nach_neustart"] * 2, zelle
        aussen = g[g["phase"] != "stopp"]
        assert set(aussen[["IDS0", "IDS0_naiv", "IDS1"]].stack()) == {"konsistent"}, zelle
        s = g[g["phase"] == "stopp"].reset_index(drop=True)
        assert list(s["IDS0"]) == ["alarm", "alarm"] and list(s["IDS0_naiv"]) == ["alarm", "alarm"], zelle
        assert list(s["IDS1"]) == ["alarm", "nicht_entscheidbar"] and list(s["a3_pfad"]) == ["aktiv", "inaktiv"], zelle
        assert list(s["begriff_IDS1"]) == ["fehlende_korrespondenz_korrekt", "ne_bei_pfadstoerung"], zelle
        assert not d[[c for c in d if c.startswith("abweichung_v1")]].any().any()


def test_indikator_und_beobachtung():
    w = pd.read_csv(AUS / "pilot_a3_pfad_wechsel.csv")
    assert list(w["nach"]) == ["aktiv", "inaktiv", "aktiv"]
    m = json.loads((AUS / "manifest.json").read_text(encoding="utf-8"))
    inaktiv_ns = int(w.loc[1, "t_ns"]) - m["t_letzter_syn_vor_stopp_ns"]
    assert 40.0e9 <= inaktiv_ns <= 40.1e9                   # A3_PFAD_INAKTIV_NS, Raster 0,1 s
    assert abs(int(w.loc[2, "t_ns"]) - m["t_neustart_erster_syn_ns"]) <= 0.1e9
    b = pd.read_csv(AUS / "pilot_sendung_nach_fin.csv")
    assert len(b) == 1 and b.loc[0, "nutzlast_nach_fin"] == 1004 and 22 < b.loc[0, "abstand_fin_sendung_s"] < 23
    k = pd.read_csv(AUS / "pilot_a3_kandidaten.csv", keep_default_na=False)
    stopp = k[k["phase"] == "stopp"]
    assert len(stopp) == 1 and stopp.iloc[0]["meldungsart"] == "unknown" and stopp.iloc[0]["t_rel_stopp_s"] < 1


def test_reproduzierbar_und_eingaben_unveraendert():
    sys.path.insert(0, str(konfig.BL_ROOT / "problem_b"))
    eingaben = [konfig.BL_ROOT / "pipeline_output" / "holdout" / "manifest.json", konfig.BL_ROOT / "problem_b" / "regeln.py",
                konfig.RUN_INDEX, konfig.API_EVENTS]
    vorher_e = {p: sha(p) for p in eingaben}
    vorher = {p: sha(p) for p in sorted(AUS.glob("pilot_*.csv"))}
    r = subprocess.run([sys.executable, str(HIER.parent / "scripts" / "pilot_e1.py")], capture_output=True, text=True, cwd=str(HIER.parent),
                       env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"})
    assert r.returncode == 0, r.stderr[-1500:]
    assert {p: sha(p) for p in vorher} == vorher, "Pilot-Ausgaben nicht byteidentisch"
    assert {p: sha(p) for p in eingaben} == vorher_e, "eingefrorene Eingaben veraendert"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    fehler = 0
    for t in tests:
        try:
            t()
            print(f"ok    {t.__name__}")
        except Exception as ex:  # noqa: BLE001
            fehler += 1
            print(f"FEHL  {t.__name__}: {type(ex).__name__}: {ex}")
    print(f"{len(tests) - fehler}/{len(tests)} bestanden")
    sys.exit(1 if fehler else 0)
