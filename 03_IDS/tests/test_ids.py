#!/usr/bin/env python3
"""Tests des FF2-IDS (laeuft direkt: python tests/test_ids.py; pytest-kompatibel).

Prueft Population und Nenner gegen die eingefrorenen FF1-Ausgaben, die kausale
Paarung gegen regeln_fusion.paare_kausal, die Nullergebnisse auf E0, den
Ausschluss von GEN/COMBI und die byteidentische Reproduktion aller Ausgaben.
"""
from __future__ import annotations

import hashlib
import os
import random
import subprocess
import sys
from pathlib import Path

import pandas as pd

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent))
from ids import konfig  # noqa: E402
from ids.eingaben import a1_classifier, a1_oracle, a3_detektor, a3_oof_zuordnung, a3_oracle, anker, eingabedateien, runs  # noqa: E402
from ids.entscheider import paare_kausal_fenster  # noqa: E402
from regeln_fusion import paare_kausal  # noqa: E402

OUT = konfig.OUTPUT_DIR
AUSGABEN = ["e0_entscheidungen.csv", "e0_zusammenfassung.csv", "e0_fehlerbilanz.csv", "e0_indikatoren.csv",
            "e0_counter_spruenge.csv", "e0_population.csv", "manifest.json"]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_population():
    r = runs()
    assert len(r) == 27 and set(r["konfiguration"]) == {"B", "D"}
    assert not set(r["condition"]) & set(konfig.NICHT_ENTWICKLUNG)
    c = a1_classifier(r, "lr")
    assert len(c) == 205 and int(c["alert"].sum()) == 143
    assert c[c["alert"]]["herkunft"].value_counts().to_dict() == {"ziel": 115, "bericht_2h": 12, "folge_restore": 11, "ziel_unsicher": 3, "ohne_referenz": 2}
    o = a1_oracle(r)
    assert int(o["alert"].sum()) == 117 and o[o["alert"]]["klasse"].value_counts().to_dict() == {"shock": 30, "window_open": 29, "window_close": 29, "motion": 29}
    d = a3_detektor(r)   # Protokoll v2: Out-of-fold-Meldungsart (Tabelle der Testfalte)
    assert len(d) == 314 and int((d["meldungsart"] == "unknown").sum()) == 82
    di = a3_detektor(r, "in_sample")   # Diagnose: finale Tabelle aus denselben Runs, 1818 B dort bekannt
    assert len(di) == 314 and int((di["meldungsart"] == "unknown").sum()) == 81
    m = d.merge(di, on="a3_id")
    assert list(m[m["meldungsart_x"] != m["meldungsart_y"]]["a3_id"]) == ["E-M-B_run01_a3_0001"]
    z = a3_oof_zuordnung(r)   # bricht bei Leakage ab
    assert len(z) == 27 and z["leakage_geprueft"].all() and set(z["falte"]) == {1, 2}
    api = a3_oracle(r)
    assert len(api) == 234
    a = anker(r)
    assert int(((a["anchor_status"] == "ok") & (a["ereignisart"] == "primaer")).sum()) == 117


def test_paarung_selbsttest():
    rnd = random.Random(20261019)
    for _ in range(200):
        roots = sorted(rnd.sample(range(0, 10_000_000_000, 100_000), rnd.randint(1, 12)))
        a3 = sorted(rnd.sample(range(0, 10_000_000_000, 100_000), rnd.randint(0, 12)))
        tol = 500_000_000
        assert paare_kausal_fenster(roots, a3, tol, tol) == paare_kausal(roots, a3, tol)


def test_e0_null_unterschied():
    e = pd.read_csv(OUT / "e0_entscheidungen.csv", keep_default_na=False)
    assert not set(e["condition"]) & set(konfig.NICHT_ENTWICKLUNG)
    ent = e[e["IDS0"] != "keine_entscheidung"]
    assert (ent["a3_pfad"] == "aktiv").all()
    oof = ent["zelle"].str.endswith("xdetektor")       # primaere Detektorzellen (Out-of-fold, Protokoll v2)
    ins = ent["zelle"].str.endswith("xdetektor_insample")
    # IDS0 = IDS1 ueberall ausser an genau einem Root je OOF-Detektorzelle: E-M-B run01 Bewegung, Block 1818 B
    # (= 1037 + 781 B) ist nur in der Tabelle der anderen Falte bekannt -> unknown; am Knoten liegt eine
    # Counter-Luecke (a1_funk = luecke) -> IDS1 enthaelt sich (funk:luecke), Zustellung vorhanden
    abw = ent[ent["IDS0"] != ent["IDS1"]]
    assert set(abw["root_ns"]) == {1786900855472512000} and set(abw["zelle"]) == set(ent[oof]["zelle"])
    assert (abw["IDS1_grund"] == "funk:luecke").all() and (abw["bewertung_IDS1"] == "enthaltung_unbegruendet").all()
    assert (ent.loc[~ent.index.isin(abw.index), "IDS1_grund"] == "").all()
    # IDS0 (tabellenbekannt) und IDS0_naiv: in-sample genau E-W-B run01 Oeffnen (1785 B, 1,11 s nach dem Root);
    # out of fold zusaetzlich der 1818-B-Block
    diff = ent[ent["IDS0"] != ent["IDS0_naiv"]]
    assert set(diff[diff["zelle"].isin(ent[ins]["zelle"])]["root_ns"]) == {1787584549562367000}
    assert set(diff[diff["zelle"].isin(ent[oof]["zelle"])]["root_ns"]) == {1787584549562367000, 1786900855472512000}
    assert (diff["a3_meldungsart"] == "unknown").all()
    assert (diff["bewertung_IDS0"] == "unbegruendet_zustellung_vorhanden").all() and (diff["bewertung_IDS0_naiv"] == "richtig").all()
    cd = ent[ent["zelle"] == "classifier_lrxdetektor"]
    assert len(cd) == 143 and int((cd["IDS0"] == "alarm").sum()) == 16 and int((cd["IDS0_naiv"] == "alarm").sum()) == 14
    assert cd[cd["IDS0"] == "alarm"]["bewertung_IDS0"].value_counts().to_dict() == {"unbegruendet_a1_fehlalarm": 14, "unbegruendet_zustellung_vorhanden": 2}
    assert int((cd["bewertung_IDS0"] == "richtig").sum()) == 127
    ci = ent[ent["zelle"] == "classifier_lrxdetektor_insample"]   # Diagnose: Stand vor Protokoll v2
    assert len(ci) == 143 and int((ci["IDS0"] == "alarm").sum()) == 15 and int((ci["bewertung_IDS0"] == "richtig").sum()) == 128
    assert (ci["IDS0"] == ci["IDS1"]).all()
    oo = ent[ent["zelle"] == "oraclexoracle"]
    assert len(oo) == 117 and (oo["IDS0"] == "konsistent").all() and (oo["bewertung_IDS0"] == "richtig").all()
    od = ent[ent["zelle"] == "oraclexdetektor"]
    assert len(od) == 117 and int((od["IDS0"] == "alarm").sum()) == 2 and (od["IDS0_naiv"] == "konsistent").all()
    oi = ent[ent["zelle"] == "oraclexdetektor_insample"]
    assert len(oi) == 117 and int((oi["IDS0"] == "alarm").sum()) == 1
    co = ent[ent["zelle"] == "classifier_lrxoracle"]
    assert int((co["IDS0"] == "alarm").sum()) == 14 and (co["IDS0"] == co["IDS0_naiv"]).all()
    # Referenzen: keine reale Nichtzustellung, alle Pfade verfuegbar
    assert (ent["ref_pfad"] == "verfuegbar").all()
    assert int(((ent["ref_sensormeldung"] == "ja") & (ent["ref_zustellung"] == "nein")).sum()) == 0


def test_e0_fehlerbilanz_und_fehlen():
    z = pd.read_csv(OUT / "e0_zusammenfassung.csv").set_index(["zelle", "variante"])
    assert z.loc[("classifier_lrxdetektor", "IDS0"), "a1_fehlen"] == 2
    # Klassenkonflikte (Spalte zaehlt auch unknown): 16 Zielverwechslungen + 2 Ziele mit unknown-Block (1785 B, 1818 B)
    # + 11 Rueckstellungen als shock/open + 1 unsicher; in-sample (Diagnose) 29
    assert z.loc[("classifier_lrxdetektor", "IDS0"), "klassenkonflikt"] == 30
    assert z.loc[("classifier_lrxdetektor_insample", "IDS0"), "klassenkonflikt"] == 29
    assert z.loc[("oraclexoracle", "IDS0"), "unbegruendete_alarme"] == 0
    assert abs(z.loc[("classifier_lrxdetektor", "IDS0"), "exposition_h"] - 31.1) < 0.2
    b = pd.read_csv(OUT / "e0_fehlerbilanz.csv")
    cd = b[b["zelle"] == "classifier_lrxdetektor"]
    assert len(cd) == 117 and cd["stufe"].value_counts().to_dict() == {"ok": 97, "a1_klasse_falsch": 16, "a1_fehlen": 2, "a3_nur_unknown": 2}
    ci = b[b["zelle"] == "classifier_lrxdetektor_insample"]
    assert ci["stufe"].value_counts().to_dict() == {"ok": 98, "a1_klasse_falsch": 16, "a1_fehlen": 2, "a3_nur_unknown": 1}
    oo = b[b["zelle"] == "oraclexoracle"]
    assert (oo["stufe"] == "ok").all()


def test_indikatoren_normalbetrieb():
    i = pd.read_csv(OUT / "e0_indikatoren.csv").set_index(["condition", "run"])
    assert (i["a3_inaktiv_episoden"] == 0).all() and (i["eth0_still_episoden"] == 0).all() and (i["a2_luecke_episoden"] == 0).all()
    assert int(i["fehlerschleife_fenster10s"].sum()) == i.loc[("B-LONG", "run01"), "fehlerschleife_fenster10s"] == 10
    assert i["syn8444_luecke_max_s"].max() < 40
    # Zeitanteile ueber die gesamte Laufzeit: inaktiv nur in der Startphase (vor dem ersten Aufbau);
    # Fehlerschleife in B-LONG (Verfall) und einmal in E-W-B run01 (Zustellburst: 4 Aufbauten in 7 s = Fehlausloesung)
    assert (i["zeit_a3_inaktiv_nach_startphase_s"] == 0).all()
    assert i["zeit_a3_inaktiv_startphase_s"].max() <= 31.6
    fs = i[i["zeit_fehlerschleife_s"] > 0]
    assert set(fs.index) == {("B-LONG", "run01"), ("E-W-B", "run01")} and fs.loc[("E-W-B", "run01"), "zeit_fehlerschleife_s"] < 30
    assert i["zeit_eth0_still_s"].max() < 10 and i["zeit_a2_luecke_s"].max() < 10   # nur Startphase vor dem ersten Paket
    s = pd.read_csv(OUT / "e0_counter_spruenge.csv")
    assert len(s) == 11 and int(((s["condition"] == "E-W-D") & (s["run"] == "run01") & (s["knoten"] == "0x748c")).sum()) == 1
    # passiv erkannte Spruenge decken sich mit den GT-Luecken (zigbee_counter_gaps.csv ohne E-COMBI)
    gt = pd.read_csv(konfig.PREPARED_DIR / "ground_truth" / "zigbee_counter_gaps.csv")
    gt = gt[~gt["condition"].isin(konfig.NICHT_ENTWICKLUNG)]
    assert sorted(gt["t_nachher_ns"].astype("int64")) == sorted(s["t_sichtbar_ns"].astype("int64"))


def test_reproduzierbar_und_nur_lesend():
    vorher_in = {p: sha(p) for p in eingabedateien()}
    vorher_out = {a: sha(OUT / a) for a in AUSGABEN}
    r = subprocess.run([sys.executable, str(HIER.parent / "scripts" / "run_e0_ff23.py")], capture_output=True, text=True,
                       cwd=str(HIER.parent), env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert r.returncode == 0, r.stderr[-2000:]
    assert {p: sha(p) for p in eingabedateien()} == vorher_in, "Eingaben veraendert"
    assert {a: sha(OUT / a) for a in AUSGABEN} == vorher_out, "Ausgaben nicht byteidentisch"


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
