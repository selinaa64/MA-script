#!/usr/bin/env python3
"""Tests fuer die Ergaenzungen der Pruefung vom 27.10.2026 (python ff1_auswertung/test_ff1_bilanz_kontrolle.py).

Geprueft werden ff1_a3_paarung.py, ff1_referenzbilanz.py, ff1_kontrollverschiebung.py,
ff1_zeitstabilitaet.py (Kernzahlen gegen die eingefrorenen Ausgaben, Konsistenz untereinander,
Wiederholung byteidentisch), die zentrale Datensatzdefinition (utils/configs.py gegen
ff1_gemeinsam.py, 03_IDS/ids/konfig.py und zahlen.tex) und die korrigierte Rueckstellspur
(03_IDS/output/phase2/sr_zusammenfassung.csv).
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
sys.path.insert(0, str(HIER.parent))
from ff1_gemeinsam import AUS_DIR, NICHT_ENTWICKLUNG  # noqa: E402
from utils import configs  # noqa: E402
from utils.configs import PREPARED_DIR, THESIS_DIR  # noqa: E402

SKRIPTE = ("ff1_a3_paarung.py", "ff1_referenzbilanz.py", "ff1_kontrollverschiebung.py", "ff1_zeitstabilitaet.py")
AUSGABEN = ("ff1_a3_paarung.csv", "ff1_a3_paarung_api.csv", "ff1_a3_paarung_runs.csv", "ff1_a3_paarung_zusammenfassung.csv",
            "ff1_referenzbilanz_runs.csv", "ff1_referenzbilanz_meldungen.csv", "ff1_referenzbilanz_quoten.csv",
            "ff1_kontrollverschiebung.csv", "ff1_kontrollverschiebung_deltas.csv", "ff1_kontrollverschiebung_gepoolt.csv",
            "ff1_zeitstabilitaet_runs.csv", "ff1_zeitstabilitaet_tage.csv", "ff1_zeitstabilitaet_segmente.csv")
PHASE2 = HIER.parents[1] / "03_IDS" / "output" / "phase2"


def lies(name: str) -> pd.DataFrame:
    return pd.read_csv(AUS_DIR / name, keep_default_na=False)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_datensatzrollen_zentral():
    import importlib
    konfig = importlib.import_module("ids.konfig") if str(HIER.parents[1] / "03_IDS") in sys.path else None
    if konfig is None:
        sys.path.insert(0, str(HIER.parents[1] / "03_IDS"))
        konfig = importlib.import_module("ids.konfig")
    assert set(NICHT_ENTWICKLUNG) == set(configs.NICHT_ENTWICKLUNG) == set(konfig.NICHT_ENTWICKLUNG)
    # E-C-B (E1, Client-Stopp) und E-U-B (EU, Uplink-Trennung) seit 01.11.2026 vorbereitet; E7 run03 seit 01.11.2026 im Run-Index
    assert configs.NICHT_ENTWICKLUNG == {"E-W-B-GEN", "E-COMBI", "E-V-B", "E-V-B-PROBE", "E-C-B", "E-U-B"}
    ri = pd.read_csv(PREPARED_DIR / "run_index.csv")
    rollen = ri["condition"].map(configs.datensatzrolle).value_counts().to_dict()
    assert rollen == {"entwicklung_ereignis": 30, "entwicklung_baseline": 13, "holdout": 1, "stresstest": 1, "e7": 2, "e1": 3}, rollen
    assert sum(ri["condition"].map(configs.ist_entwicklung)) == 43
    tex = (THESIS_DIR / "zahlen.tex").read_text(encoding="utf-8")
    for makro in (r"\newcommand{\NRunsEntwicklung}{43\xspace}", r"\newcommand{\NRunsHoldout}{1\xspace}",
                  r"\newcommand{\NRunsStresstest}{1\xspace}", r"\newcommand{\NSensorereignisseEntwicklung}{200\xspace}",
                  r"\newcommand{\RateZigbeeEreignisMedian}{1,05\xspace}"):
        assert makro in tex, makro


def test_a3_paarung():
    z = lies("ff1_a3_paarung_zusammenfassung.csv").iloc[0]
    assert int(z["ereignisruns_mit_a3"]) == 18 == int(z["ereignisruns_eins_zu_eins"])
    assert int(z["kandidaten_ereignis"]) == int(z["api_ereignis"]) == int(z["paare_ereignis"]) == 235
    assert int(z["paare_mit_funkanker_in_folgeverkehr"]) == 232 and int(z["gegenprobe_folgeverkehr_abweichungen"]) == 0
    assert float(z["naechste_max_s"]) <= 0.5 and float(z["zweitnaechste_min_s"]) >= 1.0
    assert int(z["paare_verloren_bei_grenze_0.5s"]) == 0 and int(z["paare_zweitnaechste_innerhalb_1s"]) == 0
    assert int(z["kandidaten_baseline_ohne_partner"]) == 74 and int(z["baselineruns_eins_zu_eins"]) == 1
    k = lies("ff1_a3_paarung.csv")
    e = k[(k["aufnahmeart"] == "ereignis")]
    assert (e["status"] == "gepaart").all()
    assert not e.duplicated(["condition", "run", "api_ns"]).any()          # eins zu eins
    assert set(e["condition"]).isdisjoint(NICHT_ENTWICKLUNG)


def test_referenzbilanz():
    q = lies("ff1_referenzbilanz_quoten.csv").set_index("quote")
    # Nenner seit 02.11.2026 mit E-V-B run01/run03 (47 Runs, run03 mit 10 Labels nach Nachtrag) und E-C-B run01-run03 (50 Runs; E1: 21 Labels, 60 Referenzmeldungen)
    soll = {"runs_entwicklung": (43, 50), "labels_physisch_entwicklung": (200, 261), "referenzmeldungen_entwicklung": (390, 536),
            "anker_vorhanden": (388, 390), "anker_zeitlich_belastbar": (384, 390), "frames_eindeutig": (387, 388),
            "anker_mit_startannahme": (29, 388), "zielereignisse_ok": (197, 200), "a3_koinzidenz_05": (225, 228),
            "a3_referenzblock_vorhanden": (228, 228), "a2_koinzidenz_05_eigener": (130, 153), "a2_koinzidenz_05_ohne_app": (0, 231)}
    for name, (z, n) in soll.items():
        assert (int(q.loc[name, "zaehler"]), int(q.loc[name, "nenner"])) == (z, n), (name, q.loc[name].to_dict())
    m = lies("ff1_referenzbilanz_meldungen.csv")
    assert len(m) == 390 and int(m["in_a3_quote_228"].sum()) == 228 and int(m["frame_geteilt"].astype(str).eq("True").sum()) == 2
    assert set(m.loc[m["frame_geteilt"].astype(str) == "True", "event_id"]) == {"E-W-B_run04_0004", "E-W-B_run04_0005"}
    r = lies("ff1_referenzbilanz_runs.csv")
    assert len(r) == 50 and int(r["entwicklung"].astype(str).eq("True").sum()) == 43
    e = r[r["entwicklung"].astype(str) == "True"]
    n = lambda sp: int(pd.to_numeric(e[sp], errors="coerce").fillna(0).sum())  # noqa: E731
    assert n("referenzmeldungen") == 390 and n("labels_physisch") == 200
    assert n("kandidaten_a3") == 235 + 79 and n("api_meldungen") == 235 + 6


def test_kontrollverschiebung():
    p = lies("ff1_kontrollverschiebung_gepoolt.csv").set_index(["folge", "gruppe", "toleranz_s"])
    a3 = p.loc[("a3_kandidat", "B+D", 0.5)]
    assert (int(a3["anker_ok"]), int(a3["echt_mit_folge"]), int(a3["verschoben_mit_folge_summe"])) == (228, 226, 0)
    assert int(a3["verschoben_anker_summe"]) > 1000
    a2 = p.loc[("a2_kandidat", "C+D", 0.5)]
    assert (int(a2["anker_ok"]), int(a2["echt_mit_folge"])) == (153, 130) and float(a2["verschoben_rate_gepoolt"]) < 0.1
    ab = p.loc[("a2_kandidat", "A+B", 0.5)]
    assert int(ab["echt_mit_folge"]) == 0 and int(ab["verschoben_mit_folge_summe"]) == 0
    # Kontrolle fuer "irgendein Block" ohne App: echte Rate und verschobene Rate in derselben Groessenordnung
    j = p.loc[("a2_jeder", "A+B", 0.5)]
    assert abs(float(j["echt_rate"]) - float(j["verschoben_rate_gepoolt"])) < 0.05
    r = lies("ff1_kontrollverschiebung.csv")
    x = r[(r["toleranz_s"] == 0.5) & r["folge"].isin(["a3_kandidat", "a2_kandidat"]) & (r["folgeverkehr_naechster_kandidat_in_tol"] != "")]
    assert (x["echt_mit_folge"].astype(int) == x["folgeverkehr_naechster_kandidat_in_tol"].astype(int)).all()   # wie Schritt F
    d = lies("ff1_kontrollverschiebung_deltas.csv")
    assert (d["ausgeschlossen_nachlauf"].astype(int) >= 0).all() and set(d["delta_s"].astype(float).abs()) == {47, 73, 97, 131, 167, 211, 263, 311}


def test_zeitstabilitaet():
    r = lies("ff1_zeitstabilitaet_runs.csv")
    assert set(r["gruppe"]) == {"funk", "takt", "nutzlast", "versatz"} and set(r["condition"]).isdisjoint(NICHT_ENTWICKLUNG)
    assert (r.loc[r["groesse"] == "anteil_anker_52B", "wert"].astype(float) == 1.0).all()
    pk = r.loc[r["groesse"] == "poll_takt_kontakt_s", "wert"].astype(float)
    assert len(pk) == 43 and (pk.sub(7.502).abs() < 0.01).all()
    t = lies("ff1_zeitstabilitaet_tage.csv")
    assert set(t["ebene"]) == {"tag_x_konfiguration", "ueber_tage"}
    s = lies("ff1_zeitstabilitaet_segmente.csv")
    lz = s[(s["condition"] == "B-LONG") & (s["groesse"] == "longpoll_zyklus_s")]
    assert len(lz) == 24 and lz["median"].astype(float).between(31.29, 31.33).all()


def test_rueckstellspur_korrigiert():
    z = pd.read_csv(PHASE2 / "sr_zusammenfassung.csv").iloc[0]
    assert int(z["shock_alerts"]) == int(z["shock_alerts_sender_kontakt"]) == int(z["shock_alerts_nachlauf_ausreichend"]) == 197
    assert (int(z["shock_alerts_ziel_shock"]), int(z["shock_alerts_ziel_shock_mit_rueckstellung"])) == (46, 46)
    assert (int(z["shock_alerts_ziel_window_close"]), int(z["shock_alerts_ziel_window_close_mit_rueckstellung"])) == (17, 17)
    assert (int(z["shock_alerts_ziel_window_open"]), int(z["shock_alerts_ziel_window_open_mit_rueckstellung"])) == (4, 3)
    assert (int(z["shock_alerts_ohne_zugeordneten_wechsel"]), int(z["shock_alerts_ohne_zugeordneten_wechsel_mit_rueckstellung"])) == (20, 0)
    sp = pd.read_csv(PHASE2 / "sr_rueckstellspur.csv", keep_default_na=False)
    assert {"knoten", "sender_geprueft", "nachlauf_ausreichend", "weitere_52b_vor_29s", "frame_29_35s_mit_wechsel"} <= set(sp.columns)
    assert (sp["sender_geprueft"].astype(str) == "True").all()


def test_wiederholung_byteidentisch():
    vorher = {n: sha(AUS_DIR / n) for n in AUSGABEN}
    for s in SKRIPTE:
        r = subprocess.run([sys.executable, str(HIER / s)], capture_output=True, text=True, cwd=str(HIER.parent),
                           env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        assert r.returncode == 0, s + "\n" + r.stdout[-1500:] + r.stderr[-1500:]
    assert {n: sha(AUS_DIR / n) for n in AUSGABEN} == vorher, "Wiederholung nicht byteidentisch"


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
