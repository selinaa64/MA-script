#!/usr/bin/env python3
"""Tests fuer FF2.2, Kennzahlen nach Protokoll v2 (python tests/test_ff22.py).

Prueft die Zuordnung Ausgang + Referenz -> Berichtsbegriff (synthetisch, alle Zweige), die Vollstaendigkeit
gegenueber den v1-Kategorien (keine Abweichung auf E0 und E7, Summen gleich e0_zusammenfassung.csv), die
Wilson-Grenzen, die E0- und E7-Befunde und die byteidentische Wiederholung bei unveraenderten Eingaben.
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent))
from ids import konfig  # noqa: E402
from ids.kennzahlen_v2 import BEGRIFFE, abweichung_v1, begriff, wilson  # noqa: E402

OUT = konfig.OUTPUT_DIR
FF22 = OUT / "ff22"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_begriffe_synthetisch():
    f = [  # (ausgang, sensormeldung, zustellung, pfad, a1, gt) -> begriff, v1-Kategorie
        (("konsistent", "ja", "ja", "verfuegbar", "motion", "motion"), "korrekt_konsistent_a1_korrekt", "richtig"),
        (("konsistent", "unsicher", "verspaetet", "verfuegbar", "shock", "window_close"), "korrekt_konsistent_a1_klasse_falsch", "richtig"),
        (("konsistent", "restore", "ja", "verfuegbar", "shock", "folge_restore"), "korrekt_konsistent_a1_fehlalarm_folgemeldung", "richtig"),
        (("konsistent", "ja", "nein", "unzuverlaessig", "shock", "shock"), "uebersehen", "uebersehen"),
        (("konsistent", "nein", "nein", "verfuegbar", "shock", "bericht_2h"), "konsistent_ohne_zustellreferenz", "konsistent_ohne_referenz"),
        (("alarm", "nein", "nein", "verfuegbar", "shock", "bericht_2h"), "fehlalarm_typ1", "unbegruendet_a1_fehlalarm"),
        (("alarm", "restore", "ja", "verfuegbar", "shock", "folge_restore"), "fehlalarm_typ1", "unbegruendet_a1_fehlalarm_rueckstellung"),
        (("alarm", "induziert", "ja", "verfuegbar", "shock", "folge_induziert"), "fehlalarm_typ1", "unbegruendet_zustellung_vorhanden"),
        (("alarm", "ja", "ja", "verfuegbar", "motion", "motion"), "fehlalarm_typ2", "unbegruendet_zustellung_vorhanden"),
        (("alarm", "ja", "nein", "unzuverlaessig", "motion", "motion"), "fehlende_korrespondenz_korrekt", "begruendet"),
        (("alarm", "ja", "nein", "gestoppt", "motion", "motion"), "fehlende_korrespondenz_korrekt_pfad_gestoppt", "alarm_bei_nicht_verfuegbarem_pfad"),
        (("nicht_entscheidbar", "nein", "nein", "gestoppt", "shock", "bericht_2h"), "ne_bei_a1_fehlalarm", "enthaltung_korrekt"),
        (("nicht_entscheidbar", "ja", "ja", "verfuegbar", "motion", "motion"), "ne_bei_zustellung", "enthaltung_unbegruendet"),
        (("nicht_entscheidbar", "ja", "nein", "unzuverlaessig", "motion", "motion"), "ne_bei_pfadstoerung", "enthaltung_korrekt"),
        (("nicht_entscheidbar", "unsicher", "nein", "verfuegbar", "motion", "motion"), "ne_bei_verfuegbarem_pfad", "uebersehen_durch_enthaltung"),
    ]
    for arg, soll, v1 in f:
        assert begriff(*arg) == soll, (arg, begriff(*arg))
        # erlaubte Abweichung zu v1 nur: Typ 1 bei induzierter Erschuetterung mit Zustellung
        assert abweichung_v1(soll, v1) == (arg[1] == "induziert"), arg
    assert {s for _, s, _ in f} == set(BEGRIFFE)
    assert begriff("keine_entscheidung", "ja", "ja", "verfuegbar", "x", "x") == "-"


def test_wilson():
    assert wilson(0, 117) == (0.0, 0.0318)
    lo, hi = wilson(16, 143)
    assert 0.07 < lo < 0.0702 and 0.1739 < hi < 0.1741
    assert all(x != x for x in wilson(0, 0))


def test_e0_vollstaendig_gegen_v1():
    k = pd.read_csv(FF22 / "ff22_e0_kennzahlen.csv").set_index(["zelle", "variante"])
    z = pd.read_csv(OUT / "e0_zusammenfassung.csv").set_index(["zelle", "variante"])
    b = pd.read_csv(FF22 / "ff22_e0_begriffe.csv", keep_default_na=False)
    assert set(k.index) == set(z.index)
    assert (k["abweichung_v1"] == 0).all()
    for i, r in k.iterrows():
        s = z.loc[i]
        assert r["entscheidungen"] == s["entscheidungen"] == r["konsistent"] + r["alarm"] + r["nicht_entscheidbar"], i
        assert sum(r[c] for c in BEGRIFFE) == r["entscheidungen"], i
        assert r["korrekt_konsistent"] == s["richtig"] and r["uebersehen"] == s["uebersehen"], i
        assert r["fehlalarme"] == s["unbegruendete_alarme"], i
        assert r["fehlende_korrespondenz_korrekt_gesamt"] == s["begruendet"] + s["alarm_bei_nicht_verfuegbarem_pfad"], i
        assert r["ne_bei_pfadstoerung"] + r["ne_bei_a1_fehlalarm"] == s["enthaltung_korrekt"] + s["enthaltung_bei_a1_fehlalarm"], i
        assert r["ne_bei_zustellung"] == s["enthaltung_unbegruendet"] and r["ne_bei_verfuegbarem_pfad"] == s["uebersehen_durch_enthaltung"], i
    assert len(b) == int(k.xs("IDS0", level="variante")["entscheidungen"].sum())


def test_e0_befunde():
    k = pd.read_csv(FF22 / "ff22_e0_kennzahlen.csv").set_index(["zelle", "variante"])
    # E0 enthaelt keine reale Nichtzustellung: keine Erkennung, nichts uebersehen
    assert (k["fehlende_korrespondenz_korrekt_gesamt"] == 0).all() and (k["uebersehen"] == 0).all()
    assert (k["ne_bei_pfadstoerung"] == 0).all() and (k["konsistent_ohne_zustellreferenz"] == 0).all()
    lr0, lr1 = k.loc[("classifier_lrxdetektor", "IDS0")], k.loc[("classifier_lrxdetektor", "IDS1")]
    assert (lr0["korrekt_konsistent"], lr0["fehlalarm_typ1"], lr0["fehlalarm_typ2"], lr0["abdeckung"]) == (127, 14, 2, 1.0)
    assert (lr1["fehlalarm_typ2"], lr1["ne_bei_zustellung"], lr1["nicht_entscheidbar"]) == (1, 1, 1)
    assert lr0["fehlerrate_entschieden"] == round(16 / 143, 4) and lr1["fehlerrate_entschieden"] == round(15 / 142, 4)
    assert lr0["fehlalarme_baseline"] == 12 and lr0["runs_mit_fehlalarm"] == 5
    assert (k.xs("oraclexoracle", level="zelle")["fehler_entschieden"] == 0).all()
    assert (k.xs("classifier_lrxoracle", level="zelle")["fehlalarm_typ2"] == 0).all()
    assert k.loc[("classifier_lrxdetektor_insample", "IDS1"), "nicht_entscheidbar"] == 0


def test_e7_fallstudie():
    """E7 mit zwei Laeufen (run01 22.10., run03 29.10. mit nachgetragenen Kontaktwechseln, 01.11.2026)."""
    p = FF22 / "ff22_e7_ereignisse.csv"
    if not p.exists():
        return
    e = pd.read_csv(p, keep_default_na=False)
    assert not e[[c for c in e if c.startswith("abweichung_v1")]].any().any()
    assert set(e["zelle"]) == {"oraclexoracle", "oraclexdetektor", "classifier_lrxoracle", "classifier_lrxdetektor"}
    assert set(e["run"]) == {"run01", "run03"}
    ziele_verfallen = {"run01": {"oracle": [7, 10, 13, 15], "classifier": [7, 10, 13, 15]},
                       "run03": {"oracle": [7, 10, 13, 14, 15, 17], "classifier": [7, 10, 13, 17]}}
    beleg = {"run01": ["rand", "streng", "streng", "unbelegt"], "run03": None}   # run03: alle streng
    for (run, zelle), g in e.groupby(["run", "zelle"]):
        a1 = "oracle" if zelle.startswith("oracle") else "classifier"
        v = g[(g["phase"] == "verfallen") & (g["gt_klasse"] != "folge_restore")].sort_values("root_ns")
        assert [int(x[-4:]) for x in v["root_id"]] == ziele_verfallen[run][a1], (run, zelle)
        assert list(v["belegstufe"]) == (beleg[run] or ["streng"] * len(v)), (run, zelle)
        assert set(v["begriff_IDS0"]) == {"fehlende_korrespondenz_korrekt"}
        assert set(v["begriff_IDS1"]) == {"ne_bei_pfadstoerung"}
        assert set(v["begriff_IDS0_naiv"]) == ({"uebersehen"} if zelle.endswith("detektor") else {"fehlende_korrespondenz_korrekt"})
        rest = g[(g["phase"] != "verfallen")]
        assert all(set(rest[f"begriff_{x}"]) == {"korrekt_konsistent_a1_korrekt"} for x in konfig.VARIANTEN), (run, zelle)
        # run03 k00016: Rueckstellung mit A1-Alert im Verfall, nur in den Classifier-Zellen
        r16 = g[g["gt_klasse"] == "folge_restore"]
        if run == "run03" and a1 == "classifier":
            assert list(r16["root_id"].str[-6:]) == ["k00016"] and set(r16["begriff_IDS0"]) == {"fehlalarm_typ1"}                 and set(r16["begriff_IDS1"]) == {"ne_bei_a1_fehlalarm"}
        else:
            assert r16.empty
    je_run = e.groupby(["run", "zelle"]).size()
    assert all(je_run[("run01", z)] == 8 for z in set(e["zelle"]))
    assert je_run[("run03", "oraclexoracle")] == 10 and je_run[("run03", "classifier_lrxdetektor")] == 9
    z = pd.read_csv(FF22 / "ff22_e7_zaehlungen.csv")
    assert not any(c in z for c in ("abdeckung", "fehlerrate_entschieden", "fehlerrate_wilson_unten")), "E7 ohne Raten"
    assert set(z["laeufe"]) == {"run01, run03"}
    lr = z[(z["zelle"] == "classifier_lrxdetektor")].set_index("variante")
    assert int(lr.loc["IDS0", "fehlende_korrespondenz_korrekt"]) == 8 and int(lr.loc["IDS0_naiv", "uebersehen"]) == 8         and int(lr.loc["IDS1", "ne_bei_pfadstoerung"]) == 8 and int(lr.loc["IDS0", "fehlalarm_typ1"]) == 1


def test_reproduzierbar_und_eingaben_unveraendert():
    eingaben = [OUT / "e0_entscheidungen.csv", OUT / "e0_zusammenfassung.csv"]
    vorher_e = {p: sha(p) for p in eingaben}
    th = [OUT / "thesis" / f for f in ("tab_ff22_e0.tex", "tab_ff22_e0_haupt.tex", "tab_ff22_e7.tex")]
    vorher = {p: sha(p) for p in sorted(FF22.glob("*.csv")) + th if p.exists()}
    r = subprocess.run([sys.executable, str(HIER.parent / "scripts" / "ff22_kennzahlen.py")], capture_output=True, text=True,
                       cwd=str(HIER.parent), env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"})
    assert r.returncode == 0, r.stderr[-1500:]
    assert {p: sha(p) for p in vorher} == vorher, "FF2.2-Ausgaben nicht byteidentisch"
    assert {p: sha(p) for p in eingaben} == vorher_e, "Eingaben veraendert"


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
