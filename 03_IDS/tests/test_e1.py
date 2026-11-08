#!/usr/bin/env python3
"""Offline-Tests der E1-Auswertung (python tests/test_e1.py; pytest-kompatibel).

Prueft die eingefrorenen Ausgaben von scripts/run_e1.py (output/e1/E-C-B/, Aufnahme 02.11.2026,
drei Laeufe: run01/run02 SIGTERM, run03 SIGKILL) gegen die vor der Aufnahme festgelegten
Hypothesen (docs/e1_hypothesen.csv) und gegen die am 02.11.2026 privat (Kopie ausserhalb des
Repos) ermittelten Zahlen: Readiness 31/31; Stoppphase 9 Nichtzustellungen, IDS0/naiv 9 Alarm,
IDS1 9 Enthaltung; a3_pfad inaktiv 13,0-13,5 s nach dem Stopp (40,4 s nach dem letzten SYN);
TERM und KILL an eth0 identisch (1 FIN, 2 RST); ausserhalb des Stopps Fehlalarm Typ 2 in den
Detektorzellen, weil alle 8444-Nutzlasten 27 B kleiner sind als die eingefrorene A3-Tabelle
(Controller-Neustart/Update zwischen 29.10. und 02.11.2026). Ohne E1-Ausgaben: Tests uebersprungen.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent))
from ids import konfig  # noqa: E402

sys.path.insert(0, str(konfig.BL_ROOT / "models"))
from utils.configs import E1_BEDINGUNGEN  # noqa: E402

OUT = konfig.OUTPUT_DIR
E1 = OUT / "e1" / "E-C-B"
DETEKTOR = ("oraclexdetektor", "classifier_lrxdetektor")
ORACLE_A3 = ("oraclexoracle", "classifier_lrxoracle")
TABELLE = {1004, 1006, 1037, 1054, 1060, 1818, 1835, 1841}


def _lies(name: str) -> pd.DataFrame:
    return pd.read_csv(E1 / name, keep_default_na=False)


def _vorhanden() -> bool:
    return (E1 / "e1_entscheidungen.csv").exists()


def test_e1_bedingung_ausgeschlossen():
    assert E1_BEDINGUNGEN == {"E-C-B"} and E1_BEDINGUNGEN <= set(konfig.NICHT_ENTWICKLUNG)
    for name in ("e0_entscheidungen.csv", "e0_population.csv", "e0_indikatoren.csv"):
        assert not set(pd.read_csv(OUT / name, keep_default_na=False)["condition"]) & E1_BEDINGUNGEN
    for p in (konfig.MELDUNGEN, konfig.A3_KANDIDATEN_ROH, konfig.A3_RUNS, konfig.EVENTS_ANKER):
        assert not set(pd.read_csv(p, keep_default_na=False, usecols=["condition"])["condition"]) & E1_BEDINGUNGEN, p.name
    assert json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))["runs"] == 27


def test_readiness_und_manifest():
    if not _vorhanden():
        return
    r = _lies("e1_readiness.csv")
    assert len(r) == 31 and r["bestanden"].astype(str).eq("True").all()
    m = json.loads((E1 / "manifest.json").read_text(encoding="utf-8"))
    assert m["runs"] == ["run01", "run02", "run03"] and m["stoppsignal_je_run"] == {"run01": "TERM", "run02": "TERM", "run03": "KILL"}
    assert m["spezifikation"].startswith("v1") and m["stopp_min_s"] == 240.0
    ph = _lies("e1_phasen.csv")
    assert set(ph["phase"]) == {"vor_stopp", "gestoppt", "nach_neustart"} and len(ph) == 9
    assert ph.loc[ph["phase"] == "gestoppt", "dauer_s"].between(300, 310).all()


def test_stoppphase_wie_vorhergesagt():
    """H1-b/H1-c: 3 Ziele je Lauf im Stopp; IDS0 und naiv Alarm, IDS1 Enthaltung; keine Enthaltung ausserhalb."""
    if not _vorhanden():
        return
    e = _lies("e1_entscheidungen.csv")
    assert set(e["run"]) == {"run01", "run02", "run03"} and set(e["zelle"]) == set(DETEKTOR) | set(ORACLE_A3)
    for zelle, g in e.groupby("zelle"):
        s = g[(g["phase"] == "gestoppt") & (g["IDS0"] != "keine_entscheidung")]
        assert len(s) == 9 and set(s["a3_pfad"]) == {"inaktiv"}, zelle
        assert set(s["IDS0"]) == {"alarm"} and set(s["bewertung_IDS0"]) == {"alarm_bei_nicht_verfuegbarem_pfad"}
        assert set(s["IDS0_naiv"]) == {"alarm"}
        assert set(s["IDS1"]) == {"nicht_entscheidbar"} and set(s["IDS1_grund"]) <= {"pfad:inaktiv", "pfad:eth0_still"}
        assert set(s["bewertung_IDS1"]) == {"enthaltung_korrekt"} and set(s["ref_subscription_beleg"]) == {"belegt"}
        assert set(s["ref_zustellung"]) == {"nein"} and set(s["ref_subscription"]) == {"nein_client_gestoppt"}
        aussen = g[(g["phase"] != "gestoppt") & (g["IDS1"] != "keine_entscheidung")]
        assert len(aussen) == 12 and not (aussen["IDS1"] == "nicht_entscheidbar").any(), zelle
    k = _lies("e1_enthaltung.csv")
    assert (k["nichtzustellung_durch_stopp_mit_alert"] == 9).all()
    assert (k.loc[k["variante"] == "IDS1", "anteil_enthaltung"] == 1.0).all()
    assert (k.loc[k["variante"] != "IDS1", "anteil_alarm"] == 1.0).all()
    assert (k["zielmeldungen_im_stopp_ohne_alert"] == 0).all()


def test_latenz_und_stoppsignatur():
    """H1-a: inaktiv 31-40 s nach dem letzten SYN (Raster 0,5 s), aktiv beim ersten Aufbau; H1-d: TERM = KILL an eth0."""
    if not _vorhanden():
        return
    la = _lies("e1_indikator_latenz.csv")
    st = la[la["marke"] == "client_stop_completed"]
    assert len(st) == 3 and st["erreicht"].astype(str).eq("True").all() and st["latenz_s"].between(12.5, 14.0).all()
    re_ = la[la["marke"] == "client_restart_ready"]
    assert len(re_) == 3 and (re_["latenz_s"] == 0.0).all() and set(re_["zielzustand"]) == {"aktiv"}
    s = _lies("e1_stopp_signatur.csv")
    assert list(s["stoppsignal"]) == ["TERM", "TERM", "KILL"]
    assert (s["n_fin_client_nach_signal"] == 1).all() and (s["n_rst_client_nach_signal"] == 2).all()
    assert s["latenz_inaktiv_seit_letztem_syn_s"].between(40.0, 40.5).all()
    assert s["letzter_syn_vor_stopp_s"].between(26, 27).all() and (s["sendungen_controller_im_stopp"] == 21).all()


def test_tabellenverschiebung_ausserhalb_des_stopps():
    """Befund 02.11.2026: alle 8444-Bloecke 27 B kleiner als die A3-Tabelle -> Detektorzellen Fehlalarm Typ 2
    bei vorhandener Zustellung; Oracle-A3-Zellen und naiver Abgleich konsistent."""
    if not _vorhanden():
        return
    e = _lies("e1_entscheidungen.csv")
    ziel = e[(e["phase"] != "gestoppt") & (e["gt_typ"].astype(str).str.startswith("ziel")) & (e["IDS0"] != "keine_entscheidung")]
    for zelle in DETEKTOR:
        g = ziel[ziel["zelle"] == zelle]
        assert len(g) == 12 and set(g["a3_meldungsart"]) == {"unknown"} and set(g["ref_zustellung"]) == {"ja"}, zelle
        assert set(g["IDS0"]) == {"alarm"} and set(g["bewertung_IDS0"]) == {"unbegruendet_zustellung_vorhanden"}
        assert set(g["IDS0_naiv"]) == {"konsistent"} and set(g["IDS1"]) == {"alarm"}
    for zelle in ORACLE_A3:
        g = ziel[ziel["zelle"] == zelle]
        assert len(g) == 12 and set(g["IDS0"]) == {"konsistent"} and set(g["IDS1"]) == {"konsistent"}, zelle
    a3 = pd.read_csv(E1 / "holdoutpfad" / "a3_kandidaten.csv", keep_default_na=False)
    groessen = set(a3.loc[a3["gt_klasse"].isin(["window_open", "window_close", "folge_restore", "folge_induziert"]), "nutzlast_vom"].astype(int))
    assert groessen == {977, 979, 1030, 1036} and not (groessen & TABELLE)
    assert {g + 27 for g in groessen} == {1004, 1006, 1057, 1063}   # E7 run01/run03: 1004/1006 (Tabelle), 1057/1063 (unknown, Folgen)
    assert set(a3["meldungsart"]) == {"unknown"}
    # Zusatzbefund: 443-Hintergrundverkehr nicht mehr im 10-s-Takt -> a2_luecke (Kontext) an 8/12 Entscheidungen ausserhalb des Stopps
    lr = e[(e["zelle"] == "classifier_lrxdetektor") & (e["IDS0"] != "keine_entscheidung")]
    assert int(lr.loc[lr["phase"] != "gestoppt", "a2_luecke"].astype(str).eq("True").sum()) == 8
    g1 = pd.read_csv(OUT / "g1" / "g1_e1_phasen.csv", keep_default_na=False)
    assert g1.loc[g1["phase"] == "gestoppt", "zeit_eth0_still_s"].astype(float).between(80, 100).all()


def test_hypothesen_und_ff22_ff23():
    if not _vorhanden():
        return
    h = _lies("e1_hypothesen_pruefung.csv")
    k = h[~h["phasenrand"].astype(str).eq("True")]
    assert len(k) == 216 and int(k["treffer_ausgang"].astype(str).eq("True").sum()) == 168
    fehl = k[~k["treffer_ausgang"].astype(str).eq("True")]
    assert set(fehl["zelle"]) == set(DETEKTOR) and not (fehl["phase"] == "gestoppt").any() and set(fehl["variante"]) == {"IDS0", "IDS1"}
    z = pd.read_csv(OUT / "ff22" / "ff22_e1_zaehlungen.csv", keep_default_na=False).set_index(["zelle", "variante"])
    assert int(z.loc[("classifier_lrxdetektor", "IDS0"), "fehlalarm_typ2"]) == 12
    assert int(z.loc[("classifier_lrxdetektor", "IDS0"), "fehlende_korrespondenz_korrekt_pfad_gestoppt"]) == 9
    assert int(z.loc[("classifier_lrxdetektor", "IDS1"), "ne_bei_pfadstoerung"]) == 9
    assert int(z.loc[("oraclexoracle", "IDS0"), "korrekt_konsistent_a1_korrekt"]) == 12 and int(z.loc[("oraclexoracle", "IDS0"), "fehlalarme"]) == 0
    u = pd.read_csv(OUT / "ff23" / "ff23_e1_zusammenfassung.csv", keep_default_na=False).set_index("zelle")
    assert int(u.loc["classifier_lrxdetektor", "a3_unknown"]) == 12 and int(u.loc["oraclexoracle", "a3_korrekt"]) == 12
    assert int(u.loc["classifier_lrxdetektor", "kette_inkonsistent_real"]) == 9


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
