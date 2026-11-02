#!/usr/bin/env python3
"""Tests fuer FF2.3, Konflikt- und Fehlerursachenanalyse (python tests/test_ff23.py).

Prueft den A3-Status gegen die zugestellte Meldung (synthetisch, inkl. spaeter Zustellung und
Fehlerantwortblock), die Trennung "A1 falsch" vs. "Kette inkonsistent" und die Prioritaet der
Ursachen, die Uebereinstimmung mit den eingefrorenen E0-Entscheidungen (Nenner, Alarme = A3 ohne
tabellenbekannten Eintrag), die E0- und E7-Befunde und die byteidentische Wiederholung, ohne dass
die Eingaben veraendert werden.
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
from ids.ursachen import analysiere, ursache, zugestellt  # noqa: E402

OUT = konfig.OUTPUT_DIR
FF23 = OUT / "ff23"
NS = 1_000_000_000


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _zeile(**kw) -> dict:
    z = {"zelle": "classifier_lrxdetektor", "condition": "C", "run": "run01", "root_id": "C_run01_k1", "root_ns": 100 * NS,
         "gt_typ": "ziel:window_open", "gt_klasse": "window_open", "a1_klasse": "window_open", "a3_id": "C_run01_a3_1",
         "a3_meldungsart": "window_open", "a3_ns": 100 * NS, "a1_funk": "ok", "ref_sensormeldung": "ja", "ref_zustellung": "ja", "ref_pfad": "verfuegbar",
         "IDS0": "konsistent", "IDS0_naiv": "konsistent", "IDS1": "konsistent", "IDS1_grund": "",
         "bewertung_IDS0": "richtig", "bewertung_IDS1": "richtig"}
    z.update(kw)
    return z


def test_a3_status_synthetisch():
    api = pd.DataFrame({"condition": "C", "run": "run01", "a3_ns": [100 * NS + NS // 2, 100 * NS + NS // 2, 300 * NS + 3 * NS],
                        "meldungsart": ["window_close", "shock", "motion"]})
    f = [_zeile(a3_meldungsart="shock", gt_typ="ziel:window_close", gt_klasse="window_close", a1_klasse="window_close"),  # zwei Zustellungen
         _zeile(root_id="k2", root_ns=200 * NS, ref_zustellung="nein", ref_sensormeldung="ja", a3_meldungsart="unknown",
                IDS0="alarm"),                                                                       # Fehlerantwortblock
         _zeile(root_id="k3", root_ns=200 * NS, a3_meldungsart="unknown", IDS0="alarm"),             # Zustellung, aber unknown
         _zeile(root_id="k4", root_ns=300 * NS, ref_zustellung="verspaetet", a3_meldungsart="motion"),  # spaete Zustellung
         _zeile(root_id="k5", root_ns=300 * NS, ref_zustellung="verspaetet", a3_meldungsart="window_open"),
         _zeile(root_id="k6", root_ns=200 * NS, gt_typ="ohne_referenz", ref_sensormeldung="nein", ref_zustellung="nein",
                a3_meldungsart="restore"),                                                           # Block gehoert zu anderem Root
         _zeile(root_id="k7", a3_id="", IDS0="alarm"),
         _zeile(root_id="k8", IDS0="keine_entscheidung", a3_id="")]
    u = analysiere(pd.DataFrame(f), {}, api).set_index("root_id")
    assert zugestellt(pd.Series(f[0]), api) == "shock+window_close"
    assert u.loc["C_run01_k1", "a3"] == "korrekt" and u.loc["C_run01_k1", "klassenkonflikt_art"] == "bekannt"
    assert u.loc["k2", "a3"] == "korrekt_kein_nachweis" and u.loc["k2", "ursache"] == "kette_fehlende_korrespondenz_real"
    assert u.loc["k3", "a3"] == "unknown" and u.loc["k3", "ursache"] == "a3_unknown"
    assert u.loc["k4", "a3"] == "korrekt" and u.loc["k5", "a3"] == "falsch"
    assert u.loc["k6", "a3"] == "fremder_block" and u.loc["k6", "a1"] == "fehlalarm"
    assert u.loc["k7", "a3"] == "kein_eintrag" and u.loc["k8", "a3"] == "-" and u.loc["k8", "a1"] == "fehlen"
    o = analysiere(pd.DataFrame([_zeile(zelle="oraclexoracle")]), {}, api)
    assert o.loc[0, "a3"] == "klartext"


def test_kette_und_ursachen_prioritaet():
    def u(**kw):
        z = _zeile(**kw)
        r = pd.Series(z)
        r["a1"], r["a3"] = kw.pop("a1", "korrekt"), kw.pop("a3", "korrekt")
        r["kette_konsistent"] = not (z["ref_sensormeldung"] in ("ja", "unsicher") and z["ref_zustellung"] == "nein")
        return r
    # A1 falsch bei zugestellter Meldung: Kette konsistent, Ursache A1
    r = u(a1="klasse_falsch", a1_klasse="shock")
    assert r["kette_konsistent"] and ursache(r) == "a1_klassenverwechslung"
    # reale fehlende Korrespondenz hat Vorrang vor A1- und A3-Befunden
    r = u(ref_zustellung="nein", a1="klasse_falsch", a3="unknown")
    assert not r["kette_konsistent"] and ursache(r) == "kette_fehlende_korrespondenz_real"
    # Nicht-Ziel ohne Zustellung ist keine Kettenabweichung
    r = u(gt_typ="bericht_2h", ref_sensormeldung="nein", ref_zustellung="nein", a1="fehlalarm")
    assert r["kette_konsistent"] and ursache(r) == "a1_fehlalarm_statusbericht"
    assert ursache(u(gt_typ="ziel_unsicher:window_close", ref_sensormeldung="unsicher", a3="falsch")) == "referenz_zeitunsicher"
    assert ursache(u(IDS1="nicht_entscheidbar")) == "ids1_enthaltung"
    assert ursache(u()) == "keine"


def test_e0_gegen_entscheidungen():
    e = pd.read_csv(OUT / "e0_entscheidungen.csv", keep_default_na=False)
    u = pd.read_csv(FF23 / "ff23_e0_ursachen.csv", keep_default_na=False)
    z = pd.read_csv(FF23 / "ff23_e0_zusammenfassung.csv", keep_default_na=False).set_index("zelle")
    assert set(z.index) == set(e["zelle"])
    for zelle, g in e.groupby("zelle"):
        d = g[g["IDS0"] != "keine_entscheidung"]
        ud = u[(u["zelle"] == zelle) & (u["IDS0"] != "keine_entscheidung")]
        assert z.loc[zelle, "entscheidungen"] == len(d) == len(ud)
        assert z.loc[zelle, "a1_fehlen"] == (g["bewertung_IDS0"] == "a1_fehlen").sum()
        assert z.loc[zelle, "ids1_nicht_entscheidbar"] == (d["IDS1"] == "nicht_entscheidbar").sum()
        # IDS0-Alarm genau dann, wenn kein tabellenbekannter Block gepaart ist
        ohne = ud["a3"].isin(["kein_eintrag", "unknown", "korrekt_kein_nachweis"])
        assert ((ud["IDS0"] == "alarm") == ohne).all(), zelle
        # Zerlegung des E0-Kennzeichens klassenkonflikt = ja in bekannt + unknown
        assert ud["klassenkonflikt_art"].isin(["bekannt", "unknown"]).sum() == (d["klassenkonflikt"] == "ja").sum(), zelle
    assert set(u.loc[u["rolle"] == "diagnose", "zelle"]) == {"oraclexdetektor_insample", "classifier_lrxdetektor_insample"}


def test_e0_befunde():
    z = pd.read_csv(FF23 / "ff23_e0_zusammenfassung.csv", keep_default_na=False).set_index("zelle")
    u = pd.read_csv(FF23 / "ff23_e0_ursachen.csv", keep_default_na=False)
    assert (z["kette_inkonsistent_real"] == 0).all() and (z["a3_falsch"] == 0).all() and (z["a3_fremder_block"] == 0).all()
    assert (z["konflikt_bekannt"] == z["konflikt_bekannt_bei_konsistenter_kette"]).all()
    assert (z["konflikt_bekannt"] == z["konflikt_bekannt_a1_falsch_a3_korrekt"] + z["konflikt_bekannt_a1_a3_korrekt"]
            + z["konflikt_bekannt_referenz_unsicher"]).all()
    assert (z["konflikt_bekannt_a1_a3_korrekt"] == 0).all()
    lr = z.loc["classifier_lrxdetektor"]
    assert (lr["entscheidungen"], lr["a1_korrekt"], lr["a1_klasse_falsch"], lr["a1_fehlalarm"], lr["a1_fehlen"]) == (143, 102, 16, 25, 2)
    assert (lr["a3_unknown"], lr["konflikt_bekannt"], lr["konflikt_bekannt_a1_falsch_a3_korrekt"], lr["konflikt_unknown"]) == (2, 28, 27, 2)
    assert z.loc["classifier_lrxdetektor_insample", "a3_unknown"] == 1 and z.loc["oraclexoracle", "konflikt_bekannt"] == 0
    unsicher = u[(u["zelle"] == "classifier_lrxdetektor") & (u["klassenkonflikt_art"] == "bekannt") & u["gt_typ"].str.startswith("ziel_unsicher")]
    assert list(unsicher["root_id"]) == ["E-W-B_run04_k00004"] and unsicher.iloc[0]["a3_meldungsart"] == "shock"
    unk = u[(u["zelle"] == "classifier_lrxdetektor") & (u["a3"] == "unknown")]
    assert sorted(unk["root_id"]) == ["E-M-B_run01_k00001", "E-W-B_run01_k00001"]
    # a1_funk nur beschreibend: 6 Roots mit Counter-Sprung (LR), davon 4 mit A1-Abweichung oder unsicherer Referenz
    assert (lr["funkluecke"], lr["funkluecke_a1_abweichend_oder_unsicher"]) == (6, 4)
    f = u[(u["zelle"] == "classifier_lrxdetektor") & (u["a1_funk"] == "luecke")]
    assert "E-W-B_run04_k00004" in set(f["root_id"]) and set(f.loc[f["root_id"] == "E-W-B_run04_k00004", "IDS1"]) == {"konsistent"}


def test_blockdistanz():
    """Absicherung des A3-Massstabs (Protokoll v2, 14.2): Jeder als korrekt gewertete Detektorblock
    liegt hoechstens 0,5 s neben einer Klartextzustellung derselben Meldungsart (E0 und E7)."""
    from ids.e7 import api_zustellungen
    from ids.eingaben import a3_oracle, runs
    teile = [(pd.read_csv(FF23 / "ff23_e0_ursachen.csv", keep_default_na=False), a3_oracle(runs()))]
    p7 = FF23 / "ff23_e7_ursachen.csv"
    if p7.exists():
        u7 = pd.read_csv(p7, keep_default_na=False)
        teile.append((u7, pd.concat([api_zustellungen(c, r) for c, r in u7[["condition", "run"]].drop_duplicates().itertuples(index=False)])))
    n = 0
    for u, api in teile:
        k = u[u["zelle"].str.contains("detektor") & (u["a3"] == "korrekt")]
        for r in k.itertuples():
            a = api[(api["condition"] == r.condition) & (api["run"] == r.run) & (api["meldungsart"] == r.a3_meldungsart)]
            abst = (a["a3_ns"] - int(r.a3_ns)).abs().min() / NS
            assert abst <= 0.5, f"{r.zelle} {r.root_id}: {abst:.3f} s"
            n += 1
    assert n > 600, n


def test_e7_befunde():
    p = FF23 / "ff23_e7_ursachen.csv"
    if not p.exists():
        return
    u = pd.read_csv(p, keep_default_na=False)
    d = u[u["IDS0"] != "keine_entscheidung"]
    # zwei Laeufe (run01, run03) seit 01.11.2026; run03 mit zwei nachgetragenen Kontaktwechseln (nur Oracle-A1-Zellen als Ziele)
    # und einer Rueckstellung mit A1-Alert im Verfall (k00016, nur Classifier-Zellen)
    for zelle, g in d.groupby("zelle"):
        real = g[g["ursache"] == "kette_fehlende_korrespondenz_real"]
        roots = sorted(real["run"] + "/" + real["root_id"].str[-6:])
        if zelle.startswith("classifier"):
            assert roots == ["run01/k00007", "run01/k00010", "run01/k00013", "run01/k00015",
                             "run03/k00007", "run03/k00010", "run03/k00013", "run03/k00017"], zelle
            assert set(g.loc[g["ursache"] != "kette_fehlende_korrespondenz_real", "ursache"]) == {"keine", "a1_fehlalarm_rueckstellung"}
        else:
            assert len(real) == 10 and set(g.loc[g["ursache"] != "kette_fehlende_korrespondenz_real", "ursache"]) == {"keine"}, zelle
        assert set(real["phase"]) == {"verfallen"}
        if zelle.endswith("detektor"):
            assert set(real["a3"]) == {"korrekt_kein_nachweis"} and set(real["klassenkonflikt_art"]) == {"unknown"}


def test_reproduzierbar_und_eingaben_unveraendert():
    eingaben = [OUT / "e0_entscheidungen.csv", konfig.A3_KANDIDATEN_GT]
    vorher_e = {p: sha(p) for p in eingaben}
    vorher = {p: sha(p) for p in sorted(FF23.glob("*.csv"))} | {OUT / "thesis" / "tab_ff23_ursachen.tex": sha(OUT / "thesis" / "tab_ff23_ursachen.tex")}
    r = subprocess.run([sys.executable, str(HIER.parent / "scripts" / "ff23_ursachen.py")], capture_output=True, text=True,
                       cwd=str(HIER.parent), env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"})
    assert r.returncode == 0, r.stderr[-1500:]
    assert {p: sha(p) for p in vorher} == vorher, "FF2.3-Ausgaben nicht byteidentisch"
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
