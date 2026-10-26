#!/usr/bin/env python3
"""Tests fuer G1 (Path-only-/Ablationsvergleich) und G2 (Populationsbilanz) auf E0 (python tests/test_g1g2.py).

Prueft die Nenner gegen die eingefrorenen E0-Zahlen, die Disjunktheit und die einheitliche
A3+-Definition der Vierfeldertafel (synthetisch und auf E0), Anker = Root, die Ueberein-
stimmung der G1-Zeitanteile mit e0_indikatoren.csv (Spalten zeit_*), die Episodenursachen
(nur Fehlercode -32001 belegt den Verfall), die Phasenkennzahlen bei grenzueberschreitenden
Episoden, die getrennte IDS0/IDS1-Darstellung und die byteidentische Wiederholung beider Skripte.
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
from ids import g1, g2, konfig  # noqa: E402

OUT = konfig.OUTPUT_DIR
G1, G2 = OUT / "g1", OUT / "g2"
NS = 1_000_000_000


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_g2_kette_und_nenner():
    b = pd.read_csv(G2 / "g2_bilanz_ziele.csv", keep_default_na=False)
    g = b[b["condition"] == "alle"].iloc[0]
    assert g["handlungen"] == 120 and g["sensormeldungen_ziel"] == 120 and g["anker_ok"] == 117 and g["anker_zeitunsicher"] == 3
    assert g["anker_kein_zigbee"] == 0 and g["kandidaten_ziel"] == 117 and g["kandidaten_ziel_followup"] == 0
    assert g["roots_ziel"] == 117 and g["roots_ziel_unterdrueckt"] == 2 and g["roots_ziel_idle"] == 0 and g["alerts_ziel"] == 115
    assert g["alerts_gesamt"] == 143 and g["alerts_nichtziel"] == 28 and g["entscheidungen_ziel"] == 115
    assert g["ziel_konsistent"] == 113 and g["ziel_alarm"] == 2
    assert g["ziel_klassenkonflikt"] == 18   # 16 bei konsistenten Entscheidungen + 2 bei unknown-Bloecken (1785 B, 1818 B; Fehlerbilanz: a3_nur_unknown)
    je_run = b[b["condition"] != "alle"]
    for s in ("handlungen", "anker_ok", "alerts_gesamt", "entscheidungen_ziel"):
        assert int(je_run[s].sum()) == int(g[s]), s
    h = pd.read_csv(G2 / "g2_alerts_herkunft.csv", keep_default_na=False)
    lr = h[h["zelle"] == "classifier_lrxdetektor"].set_index("herkunft")
    assert lr["entscheidungen"].sum() == 143 and lr.loc["ziel", "entscheidungen"] == 115
    assert lr.loc["bericht_2h", "IDS0_alarm"] == 12 and lr.loc["ohne_referenz", "IDS0_alarm"] == 2 and lr.loc["folge_restore", "IDS0_konsistent"] == 11
    assert lr.loc["ziel", "IDS0_alarm"] == 2   # 1785 B und (out of fold) 1818 B: kein A1-Fehlalarm, sondern A3-Signatur unknown am Ziel
    # Tabellen tragen dieselben Nenner wie die CSV
    kette = pd.read_csv(G2 / "g2_kette.csv", keep_default_na=False)
    assert list(kette["anzahl"]) == [120, 120, 117, 117, 117, 115, 115, 143]
    tex = (OUT / "thesis" / "tab_g2_kette.tex").read_text(encoding="utf-8")
    assert "& 120 &" in tex and "& 117 &" in tex and "& 115 &" in tex and "& 143 &" in tex


def test_g2_vierfelder_e0():
    v = pd.read_csv(G2 / "g2_vierfelder.csv", keep_default_na=False).set_index("zelle")
    assert (v["summe"] == 117).all() and (v["sensormeldungen"] == 117).all()
    assert (v["ids0_abweichung"] == 0).all(), "IDS0 'konsistent' muss bei A1+ genau A3+ entsprechen"
    assert (v["anker_root_abstand_max_s"] == 0).all(), "Anker und A1-Root sind auf E0 derselbe Frame"
    assert (v["A1-_nur_unknown_im_fenster"] == 0).all()
    assert v.loc["oraclexoracle", "A1+A3+"] == 117 and v.loc["oraclexoracle", "a3_plus_bedeutet"] == "klartext_zustellung"
    assert v.loc["classifier_lrxdetektor", "a3_plus_bedeutet"] == "metadatensignatur"
    assert v.loc["classifier_lrxdetektor", "A1+A3+"] == 113 and v.loc["classifier_lrxdetektor", "A1+A3-"] == 2
    assert v.loc["classifier_lrxdetektor", "A3+A1-"] == 2 and v.loc["classifier_lrxdetektor", "A1-_unterdrueckt"] == 2
    assert v.loc["classifier_lrxdetektor", "A1+A3-_unknown"] == 2 and v.loc["classifier_lrxdetektor", "A1+A3+_klassenkonflikt"] == 16
    assert v.loc["oraclexdetektor", "A1+A3-"] == 2 and v.loc["classifier_lrxoracle", "A3+A1-"] == 2
    d = pd.read_csv(G2 / "g2_vierfelder_detail.csv", keep_default_na=False)
    assert len(d) == 4 * 117 and d.groupby("zelle")["event_id"].nunique().eq(117).all()
    # A3+ ist in allen Feldern derselbe Begriff: tabellenbekannter Eintrag im Fenster
    assert (d[d["feld"].isin(["A1+A3+", "A3+A1-"])]["a3_plus"]).all() and (~d[d["feld"].isin(["A1+A3-", "A1-A3-"])]["a3_plus"]).all()
    unk = d[(d["zelle"] == "classifier_lrxdetektor") & (d["feld"] == "A1+A3-")].set_index("event_id")
    assert set(unk.index) == {"E-W-B_run01_0001", "E-M-B_run01_0001"}
    assert unk["a3_irgendein_im_fenster"].all() and (unk["a3_meldungsarten_im_fenster"] == "unknown").all()
    assert (unk["ausgang_IDS0"] == "alarm").all() and unk.loc["E-W-B_run01_0001", "ausgang_IDS1"] == "alarm"
    assert unk.loc["E-M-B_run01_0001", "ausgang_IDS1"] == "nicht_entscheidbar"   # 1818 B out of fold unknown, Counter-Luecke am Knoten
    u = pd.read_csv(G2 / "g2_a3_ohne_a1.csv", keep_default_na=False)
    assert u["anzahl"].sum() == 314 - 129   # 129 gepaarte A3-Eintraege: 127 konsistent + 2 unknown (1785 B, 1818 B)
    assert u[(u["gt_typ"].str.startswith("ziel:"))]["anzahl"].sum() == 2   # die beiden unterdrueckten Ziele
    tex = (OUT / "thesis" / "tab_g2_vierfelder.tex").read_text(encoding="utf-8")
    assert "classifier\\_lrxdetektor & 113 & 2 & 2 & 0 & 2 & 0 & 2 & 16" in tex and "unknown-Eintr" in tex


def test_g2_vierfelder_synthetisch():
    """Unknown-only im Fenster ist in keinem Feld A3+; bekannt im Fenster ohne Alert ist A3+A1-;
    IDS0-Abweichung wird erkannt; Anker-Root-Abstand wird ausgewiesen."""
    t0 = 1_000 * NS
    anker = pd.DataFrame([
        {"event_id": "S_r1_0001", "condition": "S", "run": "r1", "anker_ns": t0, "klasse": "shock"},              # Alert, bekannt -> A1+A3+
        {"event_id": "S_r1_0002", "condition": "S", "run": "r1", "anker_ns": t0 + 100 * NS, "klasse": "shock"},   # Alert, nur unknown -> A1+A3- (unknown)
        {"event_id": "S_r1_0003", "condition": "S", "run": "r1", "anker_ns": t0 + 200 * NS, "klasse": "shock"},   # kein Alert (unterdrueckt), bekannt -> A3+A1-
        {"event_id": "S_r1_0004", "condition": "S", "run": "r1", "anker_ns": t0 + 300 * NS, "klasse": "shock"},   # kein Alert, nur unknown -> A1-A3- + nur_unknown
        {"event_id": "S_r1_0005", "condition": "S", "run": "r1", "anker_ns": t0 + 400 * NS, "klasse": "shock"},   # Alert, bekannt erst 3 s spaeter -> A1+A3- ausserhalb
        {"event_id": "S_r1_0006", "condition": "S", "run": "r1", "anker_ns": t0 + 500 * NS, "klasse": "shock"},   # Alert, IDS0 sagt konsistent, aber kein Eintrag -> Abweichung
    ])
    a3 = pd.DataFrame([
        {"condition": "S", "run": "r1", "a3_ns": t0 + 1 * NS, "meldungsart": "shock"},
        {"condition": "S", "run": "r1", "a3_ns": t0 + 101 * NS, "meldungsart": "unknown"},
        {"condition": "S", "run": "r1", "a3_ns": t0 + 201 * NS, "meldungsart": "restore"},
        {"condition": "S", "run": "r1", "a3_ns": t0 + 301 * NS, "meldungsart": "unknown"},
        {"condition": "S", "run": "r1", "a3_ns": t0 + 403 * NS, "meldungsart": "shock"},
    ])

    def ent_zeile(eid, root_ns, ids0, kk="nein"):
        return {"zelle": "classifier_lrxdetektor", "gt_typ": "ziel:shock", "gt_primaer_id": eid, "a1_alert": True, "root_ns": root_ns,
                "IDS0": ids0, "IDS1": ids0, "klassenkonflikt": kk, "a3_meldungsart": ""}
    ent = pd.DataFrame([ent_zeile("S_r1_0001", t0, "konsistent", "ja"), ent_zeile("S_r1_0002", t0 + 100 * NS, "alarm"),
                        ent_zeile("S_r1_0005", t0 + 400 * NS + NS // 10, "alarm"), ent_zeile("S_r1_0006", t0 + 500 * NS, "konsistent")])
    roots = pd.DataFrame([{"gt_typ": "ziel:shock", "gt_primaer_id": "S_r1_0003", "root_ns": t0 + 200 * NS, "unterdrueckt": True},
                          {"gt_typ": "ziel:shock", "gt_primaer_id": "S_r1_0004", "root_ns": t0 + 300 * NS, "unterdrueckt": False}])
    g2.ZELLEN_SICHERUNG = list(g2.ZELLEN)
    try:
        g2.ZELLEN = ["classifier_lrxdetektor"]
        v, d = g2.vierfelder(ent, anker, {"detektor": a3}, roots)
    finally:
        g2.ZELLEN = g2.ZELLEN_SICHERUNG
    z = v.iloc[0]
    assert z["A1+A3+"] == 1 and z["A1+A3-"] == 3 and z["A3+A1-"] == 1 and z["A1-A3-"] == 1 and z["summe"] == 6
    assert z["A1+A3-_unknown"] == 1 and z["A1+A3-_ausserhalb"] == 1 and z["A1+A3-_kein_eintrag"] == 1
    assert z["A1-_nur_unknown_im_fenster"] == 1 and z["A1-_unterdrueckt"] == 1 and z["A1-_idle"] == 1
    assert z["ids0_abweichung"] == 1 and z["A1+A3+_klassenkonflikt"] == 1
    assert abs(z["anker_root_abstand_max_s"] - 0.1) < 1e-9
    dd = d.set_index("event_id")
    assert dd.loc["S_r1_0004", "feld"] == "A1-A3-" and "nur_unknown" in dd.loc["S_r1_0004", "zerlegung"] and not dd.loc["S_r1_0004", "a3_plus"]
    assert dd.loc["S_r1_0003", "feld"] == "A3+A1-" and bool(dd.loc["S_r1_0006", "ids0_abweichung"]) and dd.loc["S_r1_0006", "zerlegung"] == "kein_eintrag"
    assert int(dd["ids0_abweichung"].astype(bool).sum()) == 1


def test_g1_zeitanteile_gleich_e0():
    z = pd.read_csv(G1 / "g1_zeitanteile.csv", keep_default_na=False).set_index(["condition", "run"])
    e = pd.read_csv(OUT / "e0_indikatoren.csv", keep_default_na=False).set_index(["condition", "run"])
    assert set(z.index) == set(e.index) and len(z) == 27
    for key in z.index:
        assert abs(z.loc[key, "zeit_inaktiv_s"] - e.loc[key, "zeit_a3_inaktiv_s"]) <= 0.2, key
        assert abs(z.loc[key, "zeit_fehlerschleife_s"] - e.loc[key, "zeit_fehlerschleife_s"]) <= 0.2, key
        assert abs(z.loc[key, "zeit_eth0_still_s"] - e.loc[key, "zeit_eth0_still_s"]) <= 0.2, key
    ep = pd.read_csv(G1 / "g1_episoden.csv", keep_default_na=False)
    betrieb = ep[ep["lage"] == "betrieb"]
    assert set(zip(betrieb["condition"], betrieb["run"])) == {("B-LONG", "run01"), ("E-W-B", "run01")}
    bl = betrieb[betrieb["condition"] == "B-LONG"].iloc[0]
    assert bl["ursache"] == "verfall_fehlerantworten_im_log" and bl["fehlerantworten_code_im_intervall"] > 0
    ew = betrieb[betrieb["condition"] == "E-W-B"].iloc[0]
    assert ew["ursache"] == "syn_burst_koinzident_zustellungen" and ew["fehlerantworten_code_im_intervall"] == 0 and ew["zustellungen_10s_davor"] >= 2
    lat = pd.read_csv(G1 / "g1_latenz.csv", keep_default_na=False)
    assert len(lat) == 1 and lat["condition"].iloc[0] == "B-LONG" and bool(lat["erreicht"].iloc[0]) and 0 < float(lat["latenz_s"].iloc[0]) <= 10


def test_g1_ereignisbezug_getrennt():
    eb = pd.read_csv(G1 / "g1_ereignisbezug.csv", keep_default_na=False)
    assert len(eb) == 143 and (eb["pfadmonitor_bei_t_dec"] == "aktiv").all()
    assert int((eb["IDS0"] == "alarm").sum()) == 16 and int((eb["IDS1"] == "alarm").sum()) == 15 and int((eb["IDS1"] == "nicht_entscheidbar").sum()) == 1
    assert {"abgleich_IDS0", "abgleich_IDS1", "a3_signatur", "ref_zustellung", "alarmursache_IDS0"} <= set(eb.columns)
    assert "Zustellnachweis" not in " ".join(eb["abgleich_IDS0"].unique()) and "Zustellnachweis" not in " ".join(eb["a3_signatur"].unique())
    al = eb[eb["IDS0"] == "alarm"]
    assert al["alarmursache_IDS0"].value_counts().to_dict() == {"a1_fehlalarm_bericht_2h": 12, "a1_fehlalarm_ohne_referenz": 2,
                                                                 "ziel_a3_signatur_unknown_im_fenster": 2}
    # Empfangsreferenz getrennt: die 14 A1-Fehlalarme haben keine Zustellung, die unknown-Faelle (1785 B, 1818 B) haben eine
    assert (al[al["gt_typ"].str.startswith("ziel")]["ref_zustellung"] == "ja").all() and (al[~al["gt_typ"].str.startswith("ziel")]["ref_zustellung"] == "nein").all()
    zus = pd.read_csv(G1 / "g1_zusammenfassung.csv", keep_default_na=False).set_index("kennzahl")["wert"]
    assert zus["IDS0-Alarme bei aktivem Pfad (nur Ereignisaussage)"] == "16"
    assert zus["davon A1-Fehlalarme (2-h-Bericht, ohne Referenz)"] == "14"
    assert zus["davon am referenzierten Ziel mit A3-Signatur unknown (Nutzlast nicht in der Tabelle der Testfalte)"] == "2"
    tex = (OUT / "thesis" / "tab_g1_pfadmonitor.tex").read_text(encoding="utf-8")
    assert "Ablationsvergleich" in tex and "& 16 \\\\" in tex and "& 14 \\\\" in tex


def test_g1_episoden_fehlercode_und_phasen_synthetisch():
    t0 = 2_000 * NS
    verlauf = [(t0, t0 + 100 * NS, "aktiv"), (t0 + 100 * NS, t0 + 130 * NS, "fehlerschleife"), (t0 + 130 * NS, t0 + 300 * NS, "aktiv")]
    # Fehlerantworten mit fremdem Code belegen keinen Verfall
    zyk_fremd = pd.DataFrame({"t_ns": [t0 + 105 * NS, t0 + 110 * NS], "fehlerantwort": [True, True], "fehlercode": [-32603, -32603]})
    ep = g1.episoden(verlauf, t0, zyk_fremd, None, "S", "r1")
    assert len(ep) == 1 and ep[0]["ursache"] == "unbelegt" and ep[0]["fehlerantworten_code_im_intervall"] == 0
    zyk_ok = pd.DataFrame({"t_ns": [t0 + 105 * NS], "fehlerantwort": [True], "fehlercode": [konfig.E7_FEHLERCODE]})
    assert g1.episoden(verlauf, t0, zyk_ok, None, "S", "r1")[0]["ursache"] == "verfall_fehlerantworten_im_log"
    # Koinzidenz mit Zustellungen nur ohne passende Fehlerantworten und bei >= 2 Zustellungen in den 10 s davor
    api = pd.Series([t0 + 92 * NS, t0 + 95 * NS]).to_numpy(dtype="int64")
    assert g1.episoden(verlauf, t0, zyk_fremd, api, "S", "r1")[0]["ursache"] == "syn_burst_koinzident_zustellungen"
    assert g1.episoden(verlauf, t0, zyk_ok, api, "S", "r1")[0]["ursache"] == "verfall_fehlerantworten_im_log"
    assert g1.episoden(verlauf, t0, zyk_fremd, api[:1], "S", "r1")[0]["ursache"] == "unbelegt"
    # Phasengrenze bei t0+120 s teilt die Episode 100..130: 20 s in Phase A, 10 s in Phase B
    phasen = [("A", t0, t0 + 120 * NS), ("B", t0 + 120 * NS, t0 + 300 * NS)]
    pk = {p["phase"]: p for p in g1.phasenkennzahlen(verlauf, [], g1.episoden(verlauf, t0, zyk_ok, None, "S", "r1"), phasen)}
    assert pk["A"]["zeit_fehlerschleife_s"] == 20.0 and pk["B"]["zeit_fehlerschleife_s"] == 10.0
    assert pk["A"]["zeit_aktiv_s"] == 100.0 and pk["B"]["zeit_aktiv_s"] == 170.0
    assert pk["A"]["episoden_beginnend"] == 1 and pk["B"]["episoden_beginnend"] == 0
    assert pk["A"]["episoden_ueberlappend"] == 1 and pk["B"]["episoden_ueberlappend"] == 1
    assert pk["A"]["episoden_grenzueberschreitend"] == 1 and pk["B"]["episoden_grenzueberschreitend"] == 1
    assert sum(p["zeit_fehlerschleife_s"] for p in pk.values()) == 30.0


def test_reproduzierbar():
    vorher = {p: sha(p) for d in (G1, G2) for p in sorted(d.glob("*.csv"))}
    for skript in ("g2_abdeckung.py", "g1_pfadbaseline.py"):
        r = subprocess.run([sys.executable, str(HIER.parent / "scripts" / skript)], capture_output=True, text=True, cwd=str(HIER.parent),
                           env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        assert r.returncode == 0, r.stderr[-1500:]
    assert {p: sha(p) for d in (G1, G2) for p in sorted(d.glob("*.csv"))} == vorher, "G1/G2-Ausgaben nicht byteidentisch"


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
