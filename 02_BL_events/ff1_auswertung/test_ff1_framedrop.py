#!/usr/bin/env python3
"""Tests der Frame-Drop-Ablation FF1.1 (python ff1_auswertung/test_ff1_framedrop.py).

Prueft die Ausgangsklassen synthetisch, die Typzuordnung der Frames gegen die eingefrorenen Merkmale
(kandidaten_gt.csv: n_k2c_52, n_polls, ... je Ereignis), den Ausschluss von GEN/COMBI/E7, die
Vollstaendigkeit (jedes Ziel-Ereignis, jeder Frame je Typ einzeln), innere Konsistenz der Aggregate und
die byteidentische Wiederholung bei unveraenderten Eingaben. Die Basisgleichheit mit dem vollen Replay
und den eingefrorenen Vorhersagen prueft das Skript selbst (Abbruch bei Abweichung).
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
from ff1_framedrop import AGG_CSV, EREIGNIS_CSV, MANIP_CSV, MODELLE, TYPEN, ZEIT_BURSTS_S, ausgang  # noqa: E402
from ff1_gemeinsam import KANDIDATEN_GT, MELDUNGEN, NICHT_ENTWICKLUNG, REGELN_PY, VORHERSAGEN  # noqa: E402


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def ziele() -> pd.DataFrame:
    g = pd.read_csv(KANDIDATEN_GT, keep_default_na=False)
    return g[~g["condition"].isin(NICHT_ENTWICKLUNG) & g["gt_typ"].str.startswith("ziel:")]


def test_ausgang_synthetisch():
    b = {"root_ns": 1, "b1": "shock"}
    assert ausgang(b, {"root_ns": 1, "b1": "shock"}) == "unveraendert"
    assert ausgang(b, {"root_ns": 2, "b1": "shock"}) == "gleich_anderer_frame"
    assert ausgang(b, {"root_ns": 1, "b1": "motion"}) == "klasse_geaendert"
    assert ausgang(b, {"root_ns": None, "b1": ""}) == "meldung_verloren"
    assert ausgang({"root_ns": 1, "b1": ""}, {"root_ns": 1, "b1": "shock"}) == "meldung_neu"
    assert ausgang({"root_ns": 1, "b1": ""}, {"root_ns": None, "b1": ""}) == "gleich_anderer_frame"


def test_vollstaendig_und_ohne_holdout():
    ea = pd.read_csv(EREIGNIS_CSV, keep_default_na=False)
    ma = pd.read_csv(MANIP_CSV, keep_default_na=False)
    z = ziele()
    assert tuple(ea["modell"].unique()) == MODELLE and tuple(ma["modell"].unique()) == MODELLE
    assert not (set(ea["condition"]) | set(ma["condition"])) & set(NICHT_ENTWICKLUNG)
    for modell in MODELLE:
        e, m = ea[ea["modell"] == modell], ma[ma["modell"] == modell]
        assert sorted(e["kandidat_id"]) == sorted(z["kandidat_id"]) and len(e) == 197, modell
        ein = m[m["szenario"] == "einzel"].groupby(["kandidat_id", "typ"]).size()
        for _, r in e.iterrows():
            for ty in TYPEN:
                assert ein.get((r["kandidat_id"], ty), 0) == r[f"n_{ty}"], (modell, r["kandidat_id"], ty)
        assert (e["n_primaer_52"] == 1).all()
        zb = m[m["szenario"] == "zeit_burst"].groupby("kandidat_id").size()
        assert (zb == len(ZEIT_BURSTS_S)).all()
    # dieselben Manipulationen fuer jedes Modell
    schl = ["kandidat_id", "szenario", "typ", "weg_rel_s"]
    assert all(ma[ma["modell"] == mo][schl].reset_index(drop=True).equals(ma[ma["modell"] == "lr"][schl].reset_index(drop=True)) for mo in MODELLE)


def test_typen_gleich_eingefrorenen_merkmalen():
    """Frames je Typ = Zaehlmerkmale des Ereignisses im Kontext (kandidaten_gt.csv)."""
    e = pd.read_csv(EREIGNIS_CSV, keep_default_na=False)
    e = e[e["modell"] == "lr"].set_index("kandidat_id")
    z = ziele().set_index("kandidat_id")
    z = z.loc[e.index]
    assert (e["n_primaer_52"] + e["n_weitere_52"] == z["n_k2c_52"].astype(int)).all()
    assert (e["n_sensor_daten_sonst"] == z["n_k2c_51"].astype(int) + z["n_k2c_43"].astype(int) + z["n_k2c_sonst"].astype(int)).all()
    assert (e["n_koordinator_daten"] == z["n_c2k_43"].astype(int) + z["n_c2k_48"].astype(int) + z["n_c2k_sonst"].astype(int)).all()
    assert (e["n_data_requests"] == z["n_polls"].astype(int)).all()


def test_basis_gleich_eingefroren():
    ea = pd.read_csv(EREIGNIS_CSV, keep_default_na=False)
    mel_a = pd.read_csv(MELDUNGEN)
    for modell in MODELLE:
        e = ea[ea["modell"] == modell].set_index("kandidat_id")
        mel = mel_a[(mel_a["schema"] == "pooled") & (mel_a["modell"] == modell) & (mel_a["variante"] == "B1_trigger")].set_index("kandidat_id")
        assert ((e["basis_b1"] != "") == mel.loc[e.index, "gemeldet"].astype(bool)).all(), modell


def test_aggregate_konsistent():
    a = pd.read_csv(AGG_CSV, keep_default_na=False)
    anteile = [c for c in a if c.startswith("anteil_") and c not in ("anteil_meldung_geaendert", "anteil_richtig_nachher")]
    assert ((a[anteile].sum(axis=1) - 1).abs() < 1e-3).all()
    g = a[a["klasse"] == "alle"]
    for modell in MODELLE:
        assert set(zip(g.loc[g["modell"] == modell, "szenario"], g.loc[g["modell"] == modell, "typ"])) >= {("einzel", t) for t in TYPEN}
    # Klassen summieren sich zu "alle", je Modell
    for (mo, s_, t), x in a[a["klasse"] != "alle"].groupby(["modell", "szenario", "typ"]):
        assert x["manipulationen"].sum() == g[(g["modell"] == mo) & (g["szenario"] == s_) & (g["typ"] == t)]["manipulationen"].iloc[0]


def test_befunde():
    aa = pd.read_csv(AGG_CSV, keep_default_na=False)
    a = aa[aa["modell"] == "lr"]
    g = a[a["klasse"] == "alle"].set_index(["szenario", "typ"])
    assert g["manipulationen"].sum() == 6898 and g.loc[("einzel", "primaer_52"), "richtig_vorher"] == 168
    # Verlust des Kandidaten: nie dieselbe Entscheidung vom selben Frame; Erschuetterung meist ganz verloren
    assert g.loc[("einzel", "primaer_52"), "anteil_unveraendert"] == 0
    s = a[(a["szenario"] == "einzel") & (a["typ"] == "primaer_52") & (a["klasse"] == "shock")].iloc[0]
    assert s["anteil_meldung_verloren"] >= 0.9
    # 52-B-Frames tragen die Klasse, andere Sensordaten einzeln nie
    assert g.loc[("einzel", "weitere_52"), "anteil_meldung_geaendert"] > 0.75
    assert g.loc[("einzel", "sensor_daten_sonst"), "anteil_meldung_geaendert"] == 0
    for ty in ("koordinator_daten", "data_requests", "acks_data_requests"):
        assert g.loc[("einzel", ty), "anteil_meldung_geaendert"] < 0.12, ty
    # Sniffer-Ausfall nach dem Kandidaten: 0,25 s fast folgenlos, ab 0,5 s deutlich
    zb = [g.loc[("zeit_burst", f"{d:g}s"), "anteil_meldung_geaendert"] for d in ZEIT_BURSTS_S]
    assert zb[0] < 0.02 and zb[1] > 0.3 and zb[0] < zb[1] < zb[2] < zb[3]


def test_befunde_modellvergleich():
    """RF und D7 (Erweiterung 25.10.2026): Basis richtig 159 bzw. 144; der Kandidat traegt bei allen Modellen,
    einzelne MAC-Frames sind fuer RF und D7 nahezu folgenlos, D7 haengt an den uebrigen Sensordatenframes."""
    aa = pd.read_csv(AGG_CSV, keep_default_na=False)
    g = aa[aa["klasse"] == "alle"].set_index(["modell", "szenario", "typ"])
    assert g.loc[("rf", "einzel", "primaer_52"), "richtig_vorher"] == 159 and g.loc[("d7", "einzel", "primaer_52"), "richtig_vorher"] == 144
    for mo in MODELLE:
        assert g.loc[(mo, "einzel", "primaer_52"), "anteil_unveraendert"] == 0
        assert g.loc[(mo, "einzel", "primaer_52"), "anteil_meldung_geaendert"] > 0.7
    for ty in ("koordinator_daten", "acks_data_requests"):
        assert g.loc[("rf", "einzel", ty), "anteil_meldung_geaendert"] < 0.01 and g.loc[("d7", "einzel", ty), "anteil_meldung_geaendert"] == 0
    assert g.loc[("d7", "einzel", "data_requests"), "anteil_meldung_geaendert"] == 0
    assert g.loc[("d7", "typ_burst", "sensor_daten_sonst"), "anteil_meldung_geaendert"] > 0.95
    assert g.loc[("lr", "einzel", "weitere_52"), "anteil_meldung_geaendert"] > g.loc[("d7", "einzel", "weitere_52"), "anteil_meldung_geaendert"] > g.loc[("rf", "einzel", "weitere_52"), "anteil_meldung_geaendert"]


def test_reproduzierbar_und_eingaben_unveraendert():
    eingaben = [KANDIDATEN_GT, VORHERSAGEN, MELDUNGEN, REGELN_PY, HIER.parents[0] / "problem_b" / "live_tracker.py"]
    vorher_e = {p: sha(p) for p in eingaben}
    vorher = {p: sha(p) for p in (MANIP_CSV, AGG_CSV, EREIGNIS_CSV)}
    r = subprocess.run([sys.executable, str(HIER / "ff1_framedrop.py")], capture_output=True, text=True, cwd=str(HIER.parent),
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
