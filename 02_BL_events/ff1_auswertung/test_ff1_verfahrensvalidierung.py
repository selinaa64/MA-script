#!/usr/bin/env python3
"""Tests der FF1-Verfahrensvalidierung (python ff1_auswertung/test_ff1_verfahrensvalidierung.py [--schnell]).

Prueft die Bausteine synthetisch (R-4'-Rundung, Gleichstandsregel, Macro-F1 aus Zaehlern = dedup_eval),
die 24 Teilungen (vollstaendig, verschieden, ausgewogen, T00 = folds.csv), die Ausgaben (kein Holdout,
S0 auf T00 = eingefrorene 0,807) und die byteidentische Wiederholung von --nur-eingefroren bei
unveraenderten Eingaben einschliesslich regeln.py.
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER))
import contextlib, io  # noqa: E401,E402
with contextlib.redirect_stdout(io.StringIO()):
    from ff1_verfahrensvalidierung import (FALTEN_CSV, KONFIGURATIONEN, MELDUNGEN_CSV, TEILUNGEN_CSV,  # noqa: E402
                                           ZUSAMMENFASSUNG_CSV, b1_regel, ereignis_kennzahlen, lade,
                                           macro_aus_zaehlern, runs_tabelle, teilungen, waehle,
                                           zaehler_je_run)
from ff1_gemeinsam import NICHT_ENTWICKLUNG, REGELN_PY  # noqa: E402


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_bausteine_synthetisch():
    r = pd.DataFrame({"herkunft": ["folge_restore", "folge_restore", "ziel"], "dt_root_1_s": [30.0, 33.52, 5.0]})
    assert b1_regel(r) == (29.9, 33.6)
    r = pd.DataFrame({"herkunft": ["folge_restore", "folge_restore"], "dt_root_1_s": [30.04, 32.82]})
    assert b1_regel(r) == (29.9, 32.9)
    werte = {k: 0.5 for k in KONFIGURATIONEN}
    assert waehle(werte) == KONFIGURATIONEN[0]
    werte[KONFIGURATIONEN[2]] = 0.6
    assert waehle(werte) == KONFIGURATIONEN[2]
    m = pd.DataFrame({"condition": ["E-W-A"] * 5 + ["E-M-A"] * 2, "run": ["run01"] * 7,
                      "herkunft": ["ziel", "ziel", "folge_restore", "ziel", "ziel_unsicher", "ziel", "bericht_2h"],
                      "gt_klasse": ["window_open", "window_close", None, "shock", "window_open", "motion", None],
                      "vorhersage": ["window_open", "window_open", "shock", "shock", "window_open", "motion", "window_open"],
                      "gemeldet": [True, True, True, True, True, True, False],
                      "unterdrueckt": [False] * 7})
    soll = ereignis_kennzahlen(m)["macro_f1"]
    ist = round(macro_aus_zaehlern(zaehler_je_run(m).sum()), 4)
    assert abs(soll - ist) < 1e-4, (soll, ist)


def test_teilungen():
    fenster, _, _ = lade()
    runs = runs_tabelle(fenster)
    alle = teilungen(runs)
    assert len(alle) == 24
    assert len({tuple(sorted(t.items())) for t in alle}) == 24
    ereignis = runs[~runs["ist_baseline"]]
    for t in alle:
        assert set(t) == set(zip(runs["condition"], runs["run"])) and set(t.values()) == {1, 2}
        for konf in "ABCD":
            e = ereignis[ereignis["konfiguration"] == konf]
            falten = [t[(c, r)] for c, r in zip(e["condition"], e["run"])]
            assert falten.count(1) == falten.count(2), konf
        for c in ("E-W-B", "E-M-B", "E-S-B"):
            assert t[(c, "run01")] == 1
    f = pd.read_csv(HIER.parent / "pipeline_output" / "features" / "_folds" / "folds.csv")
    f = f[(f["schema"] == "pooled") & (f["rolle"] == "test")]
    assert alle[0] == {(c, r): int(x) for c, r, x in zip(f["condition"], f["run"], f["falte"])}


def test_ausgaben():
    for p in (FALTEN_CSV, TEILUNGEN_CSV, MELDUNGEN_CSV):
        df = pd.read_csv(p)
        assert "condition" not in df.columns or not set(df["condition"]) & set(NICHT_ENTWICKLUNG), p
    z = pd.read_csv(ZUSAMMENFASSUNG_CSV).set_index("system")
    assert {"S0", "S1", "S2a", "S2b"} <= set(z.index)
    assert abs(z.loc["S0", "t00_macro_f1"] - 0.807) < 5e-4
    assert int(z.loc["S0", "teilungen"]) == 24
    assert z.loc["S2a", "entscheidung"] in ("Aussage unveraendert", "eingefrorene Zahl optimistisch, S2a berichten")


def test_reproduzierbar_t00():
    ausgaben = [p.with_name(p.stem + "_t00.csv") for p in (ZUSAMMENFASSUNG_CSV, TEILUNGEN_CSV, FALTEN_CSV,
                                                            MELDUNGEN_CSV)]
    vorher = {p: sha(p) for p in ausgaben if p.exists()}
    regeln_vorher = sha(REGELN_PY)
    r = subprocess.run([sys.executable, str(HIER / "ff1_verfahrensvalidierung.py"), "--nur-eingefroren"],
                       capture_output=True, text=True, cwd=str(HIER.parent),
                       env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"})
    assert r.returncode == 0, r.stderr[-1500:]
    assert "Selbsttests bestanden" in r.stdout
    if vorher:
        assert {p: sha(p) for p in vorher} == vorher, "Ausgaben nicht byteidentisch"
    assert sha(REGELN_PY) == regeln_vorher, "regeln.py veraendert"


if __name__ == "__main__":
    schnell = "--schnell" in sys.argv
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)
             and not (schnell and k == "test_reproduzierbar_t00")]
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
