#!/usr/bin/env python3
"""Tests fuer scripts/sensitivitaet_paarungsfenster.py (python tests/test_sensitivitaet_fenster.py).

Prueft: der Referenzfall +1,5 s reproduziert e0_entscheidungen.csv exakt (Manifest und eigener Vergleich);
keine produktive Ausgabe (e0_*, manifest.json, g1/, g2/, thesis/, phase2/) wird durch den Lauf veraendert;
die Modulkonstante entscheider.FENSTER_NACH_NS ist nach dem Lauf unveraendert; die Kennzahlen bei +1,5 s
stimmen mit e0_zusammenfassung.csv ueberein; die Paarungsmechanik verhaelt sich im synthetischen Fall
erwartungsgemaess (Fenstererweiterung paart den naechsten Eintrag, Eins-zu-eins bleibt); das Raster ist
das vorab festgelegte; die bekannten E0-Befunde (0 fremde Paarungen, Mehrdeutigkeit nur bei groesseren
Fenstern, keine Aenderung ab +1,5 s) stehen in den Ausgaben.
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
from ids import entscheider, konfig  # noqa: E402

OUT = konfig.OUTPUT_DIR
SENS = OUT / "sensitivitaet_fenster"
SKRIPT = HIER.parent / "scripts" / "sensitivitaet_paarungsfenster.py"
PRODUKTIV = [OUT / "e0_entscheidungen.csv", OUT / "e0_zusammenfassung.csv", OUT / "e0_fehlerbilanz.csv", OUT / "e0_indikatoren.csv",
             OUT / "e0_counter_spruenge.csv", OUT / "e0_population.csv", OUT / "manifest.json"]
FENSTER_SOLL = [0.5, 1.0, 1.25, 1.5, 1.75, 2.0]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _hashes() -> dict:
    dateien = list(PRODUKTIV) + [p for d in ("g1", "g2", "thesis", "phase2") for p in sorted((OUT / d).glob("*")) if p.is_file()]
    return {str(p): sha(p) for p in dateien if p.exists()}


def test_lauf_reproduziert_und_laesst_produktives_unveraendert():
    vorher = _hashes()
    konst = entscheider.FENSTER_NACH_NS
    r = subprocess.run([sys.executable, str(SKRIPT)], capture_output=True, text=True, cwd=str(HIER.parent),
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    assert _hashes() == vorher, "produktive Ausgaben veraendert"
    assert entscheider.FENSTER_NACH_NS == konst == konfig.FENSTER_NACH_NS
    m = json.loads((SENS / "manifest.json").read_text(encoding="utf-8"))
    assert m["fenster_nach_s"] == FENSTER_SOLL and m["referenzfall_s"] == 1.5 and m["fenster_vor_s"] == 0.5
    assert m["reproduktion_referenzfall"]["exakt"] is True and m["reproduktion_referenzfall"]["entscheidungen"] == 866
    assert m["referenz_entscheidungen_sha256"] == sha(OUT / "e0_entscheidungen.csv")
    assert m["spezifikation"] == konfig.SPEZIFIKATION_VERSION


def test_referenzfall_gleich_e0():
    e = pd.read_csv(SENS / "sens_entscheidungen.csv", keep_default_na=False)
    e15 = e[e["fenster_nach_s"] == 1.5].set_index(["zelle", "root_id"]).sort_index()
    ref = pd.read_csv(OUT / "e0_entscheidungen.csv", keep_default_na=False)
    ref = ref[ref["zelle"].isin(e15.index.get_level_values(0).unique())].set_index(["zelle", "root_id"]).sort_index()
    assert e15.index.equals(ref.index)
    for s in ("a3_id", "a3_meldungsart", "t_dec_ns", "IDS0", "IDS0_naiv", "IDS1", "bewertung_IDS0", "bewertung_IDS1", "ref_zustellung"):
        assert (e15[s].astype(str).values == ref[s].astype(str).values).all(), s
    z = pd.read_csv(SENS / "sens_zusammenfassung.csv", keep_default_na=False)
    z15 = z[(z["fenster_nach_s"] == 1.5) & (z["phase"] == "alle")].set_index(["zelle", "variante"])
    ez = pd.read_csv(OUT / "e0_zusammenfassung.csv", keep_default_na=False).set_index(["zelle", "variante"])
    for key in z15.index:
        for s in ("entscheidungen", "konsistent", "alarm", "nicht_entscheidbar", "unbegruendete_alarme", "richtig", "a1_fehlen"):
            assert int(z15.loc[key, s]) == int(ez.loc[key, s]), (key, s)
    assert (z15["geaendert_paarung"] == 0).all() and (z15["geaendert_ausgang"] == 0).all()


def test_e0_befunde():
    z = pd.read_csv(SENS / "sens_zusammenfassung.csv", keep_default_na=False)
    z = z[z["phase"] == "alle"]
    lr0 = z[(z["zelle"] == "classifier_lrxdetektor") & (z["variante"] == "IDS0")].set_index("fenster_nach_s")
    assert (lr0["paarungen_fremd"] == 0).all(), "fremde Paarungen auf E0"
    assert (lr0.loc[[1.5, 1.75, 2.0], "geaendert_ausgang"] == 0).all() and (lr0.loc[[1.5, 1.75, 2.0], "geaendert_paarung"] == 0).all()
    assert lr0.loc[0.5, "konsistent"] == 126 and lr0.loc[0.5, "alarm"] == 17 and lr0.loc[1.0, "alarm"] == 16   # Detektor out of fold (Protokoll v2)
    assert lr0.loc[1.5, "roots_mehrdeutig"] == 3 and lr0.loc[2.0, "roots_mehrdeutig"] == 22
    assert (lr0["t_dec_durch_entscheidbar"] == 0).all()
    oo = z[(z["zelle"] == "oraclexoracle") & (z["variante"] == "IDS0")].set_index("fenster_nach_s")
    assert oo.loc[0.5, "alarm"] == 4 and oo.loc[1.0, "alarm"] == 2 and oo.loc[1.25, "alarm"] == 1 and oo.loc[1.5, "alarm"] == 0
    a = pd.read_csv(SENS / "sens_aenderungen.csv", keep_default_na=False)
    assert set(a["fenster_nach_s"]) == {0.5, 1.0, 1.25}
    assert set(a[a["zelle"] == "classifier_lrxdetektor"]["root_id"]) == {"E-S-D_run01_k00007", "E-W-B_run01_k00001"}
    assert (a["paarung_fremd"].astype(str) == "False").all()
    # alle geaenderten Alarme haben laut Referenz eine Zustellung (verspaetete Klartext-Zustellung oder +781-B-Block)
    al = a[(a["IDS0"] == "alarm") & (a["ref_IDS0"] == "konsistent")]
    assert (al["ref_zustellung"] == "ja").all() and (al["bewertung_IDS0"].str.startswith("unbegruendet")).all()
    tex = (SENS / "thesis" / "tab_sens_fenster.tex").read_text(encoding="utf-8")
    assert "LR x Detektor & [-0,5; +1,5] s & 143 & 129 & 127 & 16 & 1 & 16 & 3 & 0 & 0 & 0" in tex


def test_paarung_synthetisch():
    """Fenstererweiterung paart den naechsten freien Eintrag; eins zu eins bleibt; ein spaeterer Root bekommt den naechsten Rest."""
    f = entscheider.paare_kausal_fenster
    roots = [1_000_000_000, 3_000_000_000]
    a3 = [1_600_000_000, 2_100_000_000, 3_050_000_000]      # +0,6 s, +1,1 s zum ersten Root; +0,05 s zum zweiten
    assert f(roots, a3, 500_000_000, 500_000_000) == {1: 2}                       # +0,5 s: erster Root ohne Paarung
    assert f(roots, a3, 500_000_000, 1_000_000_000) == {0: 0, 1: 2}               # +1,0 s: naechster Eintrag (0,6 s)
    assert f(roots, a3, 500_000_000, 2_000_000_000) == {0: 0, 1: 2}               # +2,0 s: zwei Kandidaten, weiterhin der naechste
    assert f([1_000_000_000], [2_100_000_000], 500_000_000, 1_500_000_000) == {0: 0}   # +1,1 s liegt in +1,5 s
    assert f([1_000_000_000], [2_100_000_000], 500_000_000, 1_000_000_000) == {}       # und nicht in +1,0 s
    assert f([1_000_000_000], [2_500_000_001], 500_000_000, 1_500_000_000) == {}       # Grenze inklusiv: 1 ns darueber -> keine Paarung
    assert f([1_000_000_000], [2_500_000_000], 500_000_000, 1_500_000_000) == {0: 0}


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
