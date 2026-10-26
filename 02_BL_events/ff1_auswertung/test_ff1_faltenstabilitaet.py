#!/usr/bin/env python3
"""Tests der Faltenstabilitaetspruefung (python ff1_auswertung/test_ff1_faltenstabilitaet.py [--schnell]).

Prueft die Regelfunktionen synthetisch (Rundung und Margen wie spezifiziert), die Ausgaben (beide Falten,
Leave-one-run-out, kein GEN/COMBI), den Selbsttest der Blockpause (eingefrorene Parameter = Bezug der
Falte), R-1 (52 B, Candidate Recall der Testziele), und die byteidentische Wiederholung bei
unveraenderten Eingaben einschliesslich regeln.py und analyse_kern.py.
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
import io, contextlib  # noqa: E401,E402
with contextlib.redirect_stdout(io.StringIO()):
    from ff1_faltenstabilitaet import WERTE_CSV, WIRKUNG_CSV, regel_r1, regel_r2, regel_r3, regel_r4  # noqa: E402
from ff1_gemeinsam import NICHT_ENTWICKLUNG, REGELN_PY  # noqa: E402

KERN_PY = HIER.parent / "NEW_analysis_captures" / "analyse_kern.py"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_regeln_synthetisch():
    assert regel_r1(pd.DataFrame({"frame_len": [52] * 97 + [51] * 3}), 0.05) == "52"
    assert regel_r1(pd.DataFrame({"frame_len": [52] * 97 + [51] * 3}), 0.01) == "51;52"
    assert regel_r2(pd.Series([1.7, 2.4, 3.89]), 0.5) == 4.5 and regel_r2(pd.Series([3.89]), 0.0) == 4.0
    assert regel_r2(pd.Series([4.0]), 0.5) == 4.5 and regel_r2(pd.Series([4.01]), 0.5) == 5.0
    assert regel_r3(pd.Series([0.1] * 98 + [0.9, -1.1]), 0.98) == 0.1
    assert regel_r3(pd.Series([-0.36] * 97 + [0.45, 1.0, 1.1]), 0.98) == 0.5
    assert regel_r4(pd.Series([30.00, 33.52]), 0.05) == (29.9, 33.6)
    assert regel_r4(pd.Series([30.00, 33.52]), 0.0) == (30.0, 33.6)


def test_ausgaben_vollstaendig():
    w = pd.read_csv(WERTE_CSV, keep_default_na=False)
    for regel in ("R-1", "R-2", "R-3", "R-4 von", "R-4 bis", "R-6 Austauschluecke", "R-6 Nachlaufkette", "R-6 ACK-Frist"):
        ebenen = set(w.loc[w["regel"] == regel, "ebene"])
        assert {"falte_1", "falte_2", "alle"} <= ebenen, regel
    r5 = w[w["regel"].str.startswith("R-5")]
    assert len(r5) == 2 * 9 * r5["regel"].nunique()
    std = r5[r5["variante"] == "4 je Dekade, 0.1 %"]
    assert std["gleich"].astype(str).eq("True").all(), "Selbsttest Blockpause"
    wi = pd.read_csv(WIRKUNG_CSV, keep_default_na=False)
    assert "condition" not in wi.columns or not set(wi["condition"]) & set(NICHT_ENTWICKLUNG)


def test_r1_kandidatenlaenge():
    w = pd.read_csv(WERTE_CSV, keep_default_na=False, dtype=str)
    r1 = w[w["regel"] == "R-1"]
    assert set(r1["wert"].astype(str)) == {"52"}
    wi = pd.read_csv(WIRKUNG_CSV, keep_default_na=False)
    cr = wi[(wi["regel"] == "R-1") & (wi["kennzahl"] == "candidate_recall_testziele")]
    assert len(cr) == 2 and (cr["falten_ergebnis"].astype(float) == 1.0).all()


def test_reproduzierbar_und_eingaben_unveraendert():
    eingaben = [REGELN_PY, KERN_PY]
    vorher_e = {p: sha(p) for p in eingaben}
    vorher = {p: sha(p) for p in (WERTE_CSV, WIRKUNG_CSV)}
    r = subprocess.run([sys.executable, str(HIER / "ff1_faltenstabilitaet.py")], capture_output=True, text=True, cwd=str(HIER.parent),
                       env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"})
    assert r.returncode == 0, r.stderr[-1500:]
    assert {p: sha(p) for p in vorher} == vorher, "Ausgaben nicht byteidentisch"
    assert {p: sha(p) for p in eingaben} == vorher_e, "Eingaben veraendert"


if __name__ == "__main__":
    schnell = "--schnell" in sys.argv
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)
             and not (schnell and k == "test_reproduzierbar_und_eingaben_unveraendert")]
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
