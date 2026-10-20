#!/usr/bin/env python3
"""Plausibilitaets- und Reproduzierbarkeitstests der FF1-Nachauswertungen.

Laeuft direkt (ohne pytest):   python ff1_auswertung/test_ff1_auswertung.py
oder mit pytest, falls installiert. Die Tests lesen die Ausgaben unter
pipeline_output/evaluation/ff1/, pruefen Kernzahlen gegen eingefrorene
Pipeline-Ausgaben und fuehren alle Skripte erneut aus: Eingaben (einschliesslich
problem_b/regeln.py und der Rohframes) muessen unveraendert bleiben (Hash),
Ausgaben byteidentisch sein.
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
from ff1_gemeinsam import (A2_ZUSAMMENFASSUNG, A3_ALERTS, A3_KANDIDATEN_GT, A3_RUNS, A3_ZUSAMMENFASSUNG, AUS_DIR,  # noqa: E402
                           DEDUP_FEHLALARME, DEDUP_KLASSEN, EVAL_EVENTS, EVENTS_LABELS, FOLGEVERKEHR, FUSION_A1A2,
                           FUSION_A1A3, FUSION_A1A3_ROOTS, KANDIDATEN_GT, KANDIDATEN_RECALL, KANDIDATEN_RUNS,
                           LIVE_MODELL_PARAMETER, MELDUNGEN, NICHT_ENTWICKLUNG, PRIMAERSIGNATUR, REGELN_PY,
                           VORHERSAGEN, ZIGBEE_EVENTS, frames_pfad)

EINGABEN = [KANDIDATEN_GT, KANDIDATEN_RECALL, KANDIDATEN_RUNS, VORHERSAGEN, MELDUNGEN, DEDUP_KLASSEN, DEDUP_FEHLALARME,
            ZIGBEE_EVENTS, EVENTS_LABELS, EVAL_EVENTS, PRIMAERSIGNATUR, FOLGEVERKEHR, FUSION_A1A3, FUSION_A1A3_ROOTS,
            FUSION_A1A2, A2_ZUSAMMENFASSUNG, A3_ZUSAMMENFASSUNG, A3_ALERTS, A3_RUNS, A3_KANDIDATEN_GT,
            LIVE_MODELL_PARAMETER, REGELN_PY, REGELN_PY.with_name("regeln_fusion.py")]
AUSGABEN = ["ff1_zustand_haltezeit_roots.csv", "ff1_zustand_haltezeit.csv", "ff1_primaersignatur.csv",
            "ff1_stufen.csv", "ff1_stufen_uebersicht.csv", "ff1_positionen.csv",
            "ff1_sensitivitaet_b1.csv", "ff1_sensitivitaet_d6.csv", "ff1_sensitivitaet_raender.csv",
            "ff1_haltezeit5_roots.csv", "ff1_haltezeit5.csv", "ff1_haltezeit5_spezifitaet.csv"]
SKRIPTE = ["ff1_zustand_haltezeit.py", "ff1_stufen.py", "ff1_positionen.py", "ff1_sensitivitaet.py", "ff1_haltezeit5.py"]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def rohframes() -> list[Path]:
    r = pd.read_csv(AUS_DIR / "ff1_haltezeit5_roots.csv")
    return sorted({frames_pfad(c, ru) for c, ru in zip(r["condition"], r["run"])})


def test_ausgaben_vorhanden():
    for a in AUSGABEN:
        assert (AUS_DIR / a).exists(), a


def test_kein_holdout_in_ausgaben():
    for a in AUSGABEN:
        df = pd.read_csv(AUS_DIR / a)
        if "condition" in df.columns:
            assert not set(df["condition"]) & set(NICHT_ENTWICKLUNG), a


def test_zustand_zweiter_frame():
    d = pd.read_csv(AUS_DIR / "ff1_zustand_haltezeit_roots.csv")
    ok = d[d["anker_status"] == "ok"]
    assert len(ok) == 197 and len(d) == 200
    c = ok[ok["gt_klasse"] == "window_close"]
    assert len(c) == 49
    akt, inakt = c[c["zustand_vibration"] == "aktiv"], c[c["zustand_vibration"] == "inaktiv"]
    assert (len(akt), int((akt["zweiter_52_vorhanden"] == 0).sum())) == (27, 26)
    assert (len(inakt), int((inakt["zweiter_52_vorhanden"] == 1).sum())) == (22, 21)
    assert int(akt["richtig_klasse_lr"].sum()) == 9 and int(inakt["richtig_klasse_lr"].sum()) == 21
    o = ok[ok["gt_klasse"] == "window_open"]
    assert len(o) == 49 and (o["zustand_vibration"] == "inaktiv").all() and int((o["zweiter_52_vorhanden"] == 0).sum()) == 4
    s = ok[ok["gt_klasse"] == "shock"]
    assert len(s) == 50 and (s["zweiter_52_vorhanden"] == 0).all()
    assert s["zustand_vibration"].value_counts().to_dict() == {"inaktiv": 40, "unbekannt": 10}
    assert (ok.loc[ok["gt_klasse"] == "motion", "zustand_vibration"] == "nicht_zutreffend").all()


def test_zustand_beleg():
    """P0-1: kein Zustand ohne Beleg; Ankerframe und Meldungsfolge stimmen ueberein."""
    d = pd.read_csv(AUS_DIR / "ff1_zustand_haltezeit_roots.csv")
    oc = d[d["gt_klasse"].isin(["window_open", "window_close"])]
    assert (oc["zustand_beleg"] == "ankerframe_zone_status").all()
    mit = oc[oc["zustand_vorheriger_report"].notna() & (oc["zustand_vorheriger_report"] != "")]
    ok = mit[mit["anker_status"] == "ok"]
    assert len(ok) == 89 and (ok["zustand_vibration"] == ok["zustand_vorheriger_report"]).all()
    # einziger Widerspruch zwischen Ankerframe und Meldungsfolge: ein Anker mit unsicherer Zeit (nicht in den Aggregaten)
    wider = mit[mit["zustand_vibration"] != mit["zustand_vorheriger_report"]]
    assert list(wider["kandidat_id"]) == ["E-W-B_run04_k00004"] and (wider["anker_status"] == "zeit_unsicher").all()
    s = d[d["gt_klasse"] == "shock"]
    assert ((s["zustand_vibration"] == "unbekannt") == (s["zustand_beleg"] == "keiner")).all()
    assert ((s["zustand_vibration"] == "inaktiv") == (s["zustand_beleg"] == "vorheriger_report")).all()
    assert (d.loc[d["gt_klasse"] == "motion", "zustand_beleg"] == "anderes_geraet").all()
    assert not (d["zustand_vibration"].isin(["aktiv", "inaktiv"]) & (d["zustand_beleg"] == "keiner")).any()


def test_haltezeit_zuordnung():
    """P0-2: Haltezeit ueber Ereignis-ID gleich dem Label-Weg; je Root genau ein close-Label in 15 s."""
    d = pd.read_csv(AUS_DIR / "ff1_zustand_haltezeit_roots.csv")
    c = d[d["gt_klasse"] == "window_close"]
    assert len(c) == 50 and c["haltezeit_s"].notna().all() and c["haltezeit_label_s"].notna().all()
    assert (c["haltezeit_s"] - c["haltezeit_label_s"]).abs().max() <= 0.001
    assert (c["n_close_labels_15s"] == 1).all()
    assert d.loc[d["gt_klasse"] != "window_close", "haltezeit_s"].isna().all()
    ok = c[c["anker_status"] == "ok"]
    assert ok["haltezeit_klasse"].notna().all() and set(ok["haltezeit_klasse"]) == {"~5", "~15", "~28", "~40", "~120"}
    ct = pd.crosstab(ok["haltezeit_klasse"], ok["zustand_vibration"])
    assert ct.loc["~5", "aktiv"] == 10 and ct.loc["~15", "aktiv"] == 10 and "inaktiv" not in ct.columns[ct.loc["~5"] > 0]
    assert ct.loc["~40", "inaktiv"] == 9 and ct.loc["~120", "inaktiv"] == 10
    assert ct.loc["~28", "aktiv"] == 7 and ct.loc["~28", "inaktiv"] == 3
    # Vorhersagen stimmen mit der eingefrorenen Datei ueberein
    v = pd.read_csv(VORHERSAGEN)
    v = v[(v["schema"] == "pooled") & (v["modell"] == "lr")].set_index("kandidat_id")["vorhersage"]
    assert (d.set_index("kandidat_id")["vorhersage_lr"] == v.reindex(d["kandidat_id"]).to_numpy()).all()


def test_aggregat_konsistent():
    a = pd.read_csv(AUS_DIR / "ff1_zustand_haltezeit.csv")
    g = a[(a["modell"] == "lr") & (a["gt_klasse"] == "window_close") & (a["stratum_typ"] == "gesamt") & (a["kennzahl"] == "richtig_klasse")].iloc[0]
    assert (g["n"], g["richtig"]) == (49, 30)
    for klasse, n in (("window_close", 49), ("window_open", 49), ("shock", 50)):
        z = a[(a["modell"] == "lr") & (a["gt_klasse"] == klasse) & (a["stratum_typ"] == "zustand_vibration") & (a["kennzahl"] == "richtig_klasse")]
        assert set(z["stratum"]) == {"aktiv", "inaktiv", "unbekannt"} and z["n"].sum() == n
    z = a[(a["modell"] == "lr") & (a["gt_klasse"] == "shock") & (a["stratum_typ"] == "zustand_vibration") & (a["kennzahl"] == "richtig_klasse")].set_index("stratum")
    assert (z.loc["inaktiv", "n"], z.loc["unbekannt", "n"], z.loc["inaktiv", "richtig"], z.loc["unbekannt", "richtig"]) == (40, 10, 37, 9)
    assert (a["wilson_von"].dropna() <= a["anteil"].dropna().reindex(a["wilson_von"].dropna().index) + 1e-9).all()
    assert (a["wilson_von"].dropna() >= 0).all() and (a["wilson_bis"].dropna() <= 1).all()


def test_primaersignatur():
    s = pd.read_csv(AUS_DIR / "ff1_primaersignatur.csv")
    o = s[s["variante"] == "ohne_wiederholung"]
    r = o[o["signatur"] == "K>C:52 C>K:43"].iloc[0]
    assert (r["n_window_close"], r["n_window_open"], r["n_shock_standalone"], r["n_motion"]) == (49, 49, 49, 0)
    assert r["klassen_mit_vorkommen"] == 3 and int((o["klassen_mit_vorkommen"] > 1).sum()) == 1
    assert o[[c for c in o.columns if c.startswith("n_")]].to_numpy().sum() == 197


def test_stufen_gegen_eingefrorene_ausgaben():
    u = pd.read_csv(AUS_DIR / "ff1_stufen_uebersicht.csv").set_index(["modell", "variante"])
    lr = u.loc[("lr", "B1_trigger")]
    assert (lr["ziele_ok"], lr["roots_gesamt"], lr["stufe2_ziele_richtig"], lr["stufe3_ziele_richtig_gemeldet"]) == (197, 339, 169, 168)
    assert (lr["stufe3_meldungen_restore"], lr["fehlalarme_eng"], lr["fehlalarme_weit"]) == (17, 37, 64)
    assert abs(lr["fehlalarme_baseline_je_h"] - 0.465) < 1e-3 and abs(lr["macro_f1_ereignisebene"] - 0.8071) < 1e-3
    assert u.loc[("lr", "B0")]["stufe3_meldungen_restore"] == 118 and u.loc[("lr", "B0")]["fehlalarme_eng"] == 139
    fa = pd.read_csv(DEDUP_FEHLALARME)
    for (m, var), row in u.iterrows():
        ref = fa[(fa["schema"] == "pooled") & (fa["modell"] == m) & (fa["variante"] == var)].iloc[0]
        assert int(ref["fehlalarme"]) == row["fehlalarme_eng"] and int(ref["baseline_fehlalarme"]) == row["fehlalarme_baseline"]
        assert row["stufe3_ziele_richtig_gemeldet"] + row["stufe3_ziele_falsche_klasse"] + row["stufe3_ziele_unterdrueckt"] == 197
        assert row["stufe3_meldungen"] == (row["stufe3_ziele_richtig_gemeldet"] + row["fehlalarme_weit"])
    lang = pd.read_csv(AUS_DIR / "ff1_stufen.csv")
    cr = lang[lang["kennzahl"] == "candidate_recall"].iloc[0]
    assert cr["zaehler"] == 200 and cr["nenner"] == 200 and "DEFINITORISCH" in cr["definition"]
    assert (lang["quelle"].str.len() > 0).all() and (lang["definition"].str.len() > 0).all()


def test_positionen():
    p = pd.read_csv(AUS_DIR / "ff1_positionen.csv")
    for menge, n in (("D", 39), ("B+D", 117), ("C+D", 79), ("pooled", 197)):
        assert (p[p["ereignismenge"] == menge]["zielereignisse"] == n).all()
    e = p[p["ebene"].str.startswith("Erkennung")]
    d_a1 = e[(e["ereignismenge"] == "D") & (e["pfad"] == "A1")]
    assert len(d_a1) == 1 and abs(d_a1.iloc[0]["macro_f1"] - 0.8148) < 1e-3
    bd = e[e["ereignismenge"] == "B+D"].set_index(["pfad", "variante"])
    assert abs(bd.loc[("A1+A3", "strict"), "macro_f1"] - 0.987) < 1e-3 and bd.loc[("A1+A3", "strict"), "fehlalarme"] == 0
    assert abs(bd.loc[("A1+A3", "fallback"), "macro_f1"] - 0.9527) < 1e-3 and bd.loc[("A1+A3", "fallback"), "fehlalarme"] == 14
    b = p[p["ebene"] == "Beobachtung"]
    assert b[(b["ereignismenge"] == "B+D") & (b["pfad"] == "A3")].iloc[0]["ereignisse_mit_sicht"] == 116
    assert b[(b["ereignismenge"] == "C+D") & (b["pfad"] == "A2")].iloc[0]["ereignisse_mit_sicht"] == 79
    assert b[(b["ereignismenge"] == "pooled") & (b["pfad"] == "A2")].iloc[0]["ereignisse_mit_sicht"] == 79  # A/B: 0 von 118
    assert (p["voraussetzung"].str.len() > 0).all()


def test_sensitivitaet_b1():
    """P1-3: eingefrorenes Fenster reproduziert dedup/*.csv; Raster vollstaendig; Regelkonstanten unveraendert."""
    b = pd.read_csv(AUS_DIR / "ff1_sensitivitaet_b1.csv")
    assert set(b["modell"]) == {"d7", "lr", "rf"} and len(b) == 3 * (1 + 5 * 8)
    e = b[b["variante"] == "eingefroren"].set_index("modell")
    assert (e["von_s"] == 29.9).all() and (e["bis_s"] == 33.6).all()
    lr = e.loc["lr"]
    assert (lr["ziele_richtig_gemeldet"], lr["ziele_unterdrueckt"], lr["restores_unterdrueckt"], lr["restores_gemeldet"],
            lr["fehlalarme_eng"], lr["baseline_fehlalarme"]) == (168, 2, 101, 17, 37, 18)
    assert abs(lr["macro_f1"] - 0.8071) < 1e-9 and abs(lr["baseline_fa_je_h"] - 0.465) < 1e-9
    fa = pd.read_csv(DEDUP_FEHLALARME)
    kl = pd.read_csv(DEDUP_KLASSEN)
    for m in ("d7", "lr", "rf"):
        f = fa[(fa["schema"] == "pooled") & (fa["modell"] == m) & (fa["variante"] == "B1_trigger")].iloc[0]
        k = kl[(kl["schema"] == "pooled") & (kl["modell"] == m) & (kl["variante"] == "B1_trigger")]
        assert int(f["fehlalarme"]) == e.loc[m, "fehlalarme_eng"] and int(f["meldungen"]) == e.loc[m, "meldungen"]
        assert abs(round(float(k["f1"].mean()), 4) - e.loc[m, "macro_f1"]) < 1e-9
    assert (b.loc[b["variante"] == "eingefroren", ["delta_macro_f1", "delta_fehlalarme_eng", "delta_ziele_richtig_gemeldet"]] == 0).all().all()
    # Ergebnisse des Rasters (LR): Verschiebung der unteren Grenze nach oben kostet Rueckstellungen, nach unten Ziele
    l = b[b["modell"] == "lr"].set_index(["variante", "delta_s"])
    assert l.loc[("untere_grenze", 0.2), "restores_gemeldet"] == 58 and abs(l.loc[("untere_grenze", 0.2), "macro_f1"] - 0.7522) < 1e-9
    assert l.loc[("untere_grenze", -1.0), "ziele_unterdrueckt"] == 7
    assert (l.loc[("obere_grenze", 0.5), ["macro_f1", "fehlalarme_eng"]].to_numpy() == l.loc[("eingefroren", 0.0), ["macro_f1", "fehlalarme_eng"]].to_numpy()).all()
    assert l.loc[("obere_grenze", -0.1), "restores_gemeldet"] == 19
    # Vollstaendigkeit der Nenner
    assert (b["ziele"] == 197).all() and (b["restores"] == 118).all()
    assert ((b["ziele_unterdrueckt_window_open"] + b["ziele_unterdrueckt_window_close"] + b["ziele_unterdrueckt_motion"]
             + b["ziele_unterdrueckt_shock"]) == b["ziele_unterdrueckt"]).all()
    assert (b["restores_unterdrueckt"] + b["restores_gemeldet"] <= b["restores"]).all()
    # Regelkonstanten der eingefrorenen Pipeline unveraendert
    sys.path.insert(0, str(REGELN_PY.parent))
    import regeln  # noqa: E402
    assert (regeln.RESTORE_VON_NS, regeln.RESTORE_BIS_NS) == (29_900_000_000, 33_600_000_000)


def test_sensitivitaet_d6():
    d = pd.read_csv(AUS_DIR / "ff1_sensitivitaet_d6.csv")
    assert set(d["toleranz_s"]) == {0.1, 0.2, 0.3, 0.4, 0.45, 0.5, 0.6, 0.75, 1.0, 1.5, 2.0}
    zs = pd.read_csv(FUSION_A1A3).set_index(["auswertung", "ausgang"])
    r5 = d[d["toleranz_s"] == 0.5].set_index(["auswertung", "ausgang"])
    for name in ("B", "D", "B+D combined"):
        for sp in ("strict", "fallback", "A1_B1_trigger"):
            z, r = zs.loc[(name, sp)], r5.loc[(name, sp)]
            assert abs(float(z["macro_f1"]) - r["macro_f1"]) < 1e-9 and int(z["alerts"]) == r["alerts"]
            assert int(z["fehlalarme"]) == r["fehlalarme"] and int(z["ziele_ohne_alert"]) == r["ziele_ohne_alert"]
            assert int(z["zielereignisse"]) == r["zielereignisse"]
    bd = d[(d["auswertung"] == "B+D combined")].set_index(["toleranz_s", "ausgang"])
    assert (bd.loc[[(t, "strict") for t in (0.45, 0.5, 0.6, 0.75)], "zugeordnet"] == 189).all()
    assert bd.loc[(0.4, "strict"), "ziele_ohne_alert"] == 4 and bd.loc[(1.0, "strict"), "ziele_ohne_alert"] == 2
    assert (bd["runs_kausal_abweichend"] == 0).all() and (bd["a3_kandidaten_bei_mehreren_roots"] == 0).all()
    assert (d.loc[d["ausgang"] == "A1_B1_trigger", "delta_macro_f1"] == 0).all()   # A1 haengt nicht an D6
    assert (d["ziele_ohne_alert"] + d["ziele_falsche_klasse"] + d["alerts_richtig"] == d["zielereignisse"]).all()


def test_sensitivitaet_raender():
    r = pd.read_csv(AUS_DIR / "ff1_sensitivitaet_raender.csv").set_index("gruppe")
    rest = r.loc["folge_restore (118 Rueckstellungen)"]
    assert rest["n"] == 118 and rest["min"] >= 29.9 and rest["max"] <= 33.6 and rest["n_im_fenster_29_9_33_6"] == 118
    assert rest["n_unter_30_1"] == 45          # dichter Cluster direkt ueber der unteren Grenze
    c28 = r.loc["ziel:window_close, Haltezeit ~28 s (10)"]
    assert c28["n"] == 10 and c28["n_ueber_29_9"] == 1 and c28["max"] < 30.0
    fus = r.loc["Fusion A1+A3: zugeordnete Paare (alle drei Auswertungen)"]
    assert fus["max"] < 0.45 and fus["n_ueber_0_45"] == 0 and fus["n_ueber_0_4"] == 4
    ohne = r.loc["A3-Kandidaten ohne Referenz in Ereignisruns"]
    assert ohne["min"] >= 0.75 and ohne["n_unter_0_75"] == 0


def test_haltezeit5():
    """P1-4: Poll-Ueberlappung erklaert die Merkmalsunterschiede der 5-s-Stufe; Folgeframe nicht."""
    d = pd.read_csv(AUS_DIR / "ff1_haltezeit5_roots.csv")
    assert len(d) == 148 and (d["polls_im_kontext"] == d["n_polls"]).all()
    a = pd.read_csv(AUS_DIR / "ff1_haltezeit5.csv").set_index("gruppe")
    g5, g15 = a.loc["aktiv|~5"], a.loc["aktiv|~15"]
    assert (g5["n"], g5["lr_richtig"], g5["zweiter_52_ja"], g5["polls_vor_anker_ja"], g5["oeffnen_kette_im_kontext"], g5["ueberlappungsmuster"]) == (10, 9, 0, 10, 10, 10)
    assert (g15["n"], g15["lr_richtig"], g15["zweiter_52_ja"], g15["polls_vor_anker_ja"], g15["oeffnen_kette_im_kontext"], g15["ueberlappungsmuster"]) == (10, 0, 0, 0, 0, 0)
    assert g5["n_polls_min"] == 10 and g15["n_polls_max"] == 8 and g5["erster_poll_s_max"] < 0.5 and g15["erster_poll_s_min"] > 0.48
    assert 6.0 < g5["oeffnen_dt_s_min"] and g5["oeffnen_dt_s_max"] < 7.0 and g5["oeffnen_kette_ende_s_min"] > g5["oeffnen_dt_s_max"]
    assert g15["oeffnen_kette_ende_s_max"] < g15["oeffnen_dt_s_min"]
    assert a.loc["alle", "n"] == 49 and a.loc["alle", "lr_richtig"] == 30
    assert abs(a.loc["alle", "logit_cs_gesamt_mittel"]) > 0 and g5["logit_cs_n_polls_mittel"] > g15["logit_cs_n_polls_mittel"]
    assert g5["logit_cs_erster_poll_s_mittel"] > g15["logit_cs_erster_poll_s_mittel"]
    # Zerlegung: Summe der Beitraege plus Achsenabschnitt = Logit-Differenz
    bt = [c for c in d.columns if c.startswith("logit_cs_") and c not in ("logit_cs_gesamt",)]
    assert ((d[bt].sum(axis=1) - d["logit_cs_gesamt"]).abs() < 0.01).all()
    s = pd.read_csv(AUS_DIR / "ff1_haltezeit5_spezifitaet.csv").set_index("typ")
    assert s.loc["ziel:window_close ~5", "ueberlappungsmuster"] == 10 and s.loc["ziel:window_open", "ueberlappungsmuster"] == 0
    assert s.loc["folge_restore", "ueberlappungsmuster"] == 0 and s.loc["bericht_2h", "ueberlappungsmuster"] == 0
    assert s.loc[[f"ziel:window_close ~{k}" for k in (15, 28, 40, 120)], "ueberlappungsmuster"].sum() == 0
    # die beiden Erschuetterungen mit Ueberlappungsmuster werden als window_close vorhergesagt (LR)
    sh = d[(d["gt_klasse"] == "shock") & (d["ueberlappungsmuster"] == 1)]
    assert len(sh) == 2 and (sh["vorhersage_lr"] == "window_close").all()


def test_reproduzierbar_und_nur_lesend():
    eingaben = EINGABEN + rohframes()
    vorher_in = {p: sha(p) for p in eingaben}
    vorher_out = {a: sha(AUS_DIR / a) for a in AUSGABEN}
    for s in SKRIPTE:
        r = subprocess.run([sys.executable, str(HIER / s)], capture_output=True, text=True, cwd=str(HIER.parent),
                           env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        assert r.returncode == 0, r.stderr[-2000:]
    assert {p: sha(p) for p in eingaben} == vorher_in, "Eingaben veraendert"
    assert {a: sha(AUS_DIR / a) for a in AUSGABEN} == vorher_out, "Ausgaben nicht byteidentisch"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    fehler = 0
    for t in tests:
        try:
            t()
            print(f"  OK    {t.__name__}")
        except AssertionError as e:
            fehler += 1
            print(f"  FEHLT {t.__name__}: {e}")
    print(f"{len(tests) - fehler} von {len(tests)} Tests bestanden")
    sys.exit(1 if fehler else 0)
