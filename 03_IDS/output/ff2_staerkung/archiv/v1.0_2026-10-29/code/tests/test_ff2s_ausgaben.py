#!/usr/bin/env python3
"""Tests der Ausgaben der FF2-Staerkung (python tests/test_ff2s_ausgaben.py; nach den vier ff2s-Skripten).

Prueft: Praeregistrierung unveraendert (SHA), jede Alert-Entscheidung genau einmal bewertet, Ursachenklassen
disjunkt und vollstaendig, Fehlerzahlen T2 = Protokoll v2 fuer IDS0 und IDS1 in allen E0- und Pilot-Zellen,
Regel M auf E0 bis auf den zeitunsicheren Anker E-W-B run04 0004, Wiederverwendung 96/96 gleich, Selbsttest
der Messluecke in allen Runs bestanden und die Fallakte mit den eingefrorenen Erwartungen.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from ids import konfig  # noqa: E402
import ff2s_gemeinsam as gm  # noqa: E402

EMP = gm.FF2S / "empirisch"
ML = gm.FF2S / "kontrafaktisch" / "messluecke"


def lies(p: Path) -> pd.DataFrame:
    return pd.read_csv(p, keep_default_na=False)


def test_praeregistrierung():
    assert gm.pruefe_praeregistrierung().startswith("235ec4e4")


def test_vollstaendig_und_disjunkt():
    for satz, tab in (("e0", konfig.OUTPUT_DIR / "e0_entscheidungen.csv"), ("e7", konfig.OUTPUT_DIR / "e7" / "E-V-B" / "e7_entscheidungen.csv"),
                      ("pilot", konfig.OUTPUT_DIR / "pilot_e1" / "pilot_entscheidungen.csv")):
        e = lies(tab)
        r = lies(EMP / f"referenzstatus_{satz}.csv")
        assert len(r) == int((e["IDS0"] != "keine_entscheidung").sum())
        assert not r.duplicated(["zelle", "root_id"]).any()
        assert set(r["U"]) <= {"U0", "U1", "U2", "U3", "U4", "U5"}
        assert (r[~r["ref_sensormeldung"].isin(["ja", "unsicher"])]["U"] == "U0").all()


def test_fehlerzahlen_wie_protokoll_v2():
    z = lies(EMP / "zielgroessen.csv")
    for _, x in z[z["satz"].isin(["E0", "Pilot"]) & z["variante"].isin(["IDS0", "IDS1"])].iterrows():
        assert int(x["T2_fehler"]) == int(x["v2_fehler_entschieden"]), (x["satz"], x["zelle"], x["variante"])
    e7 = z[(z["satz"] == "E7") & (z["zelle"] == "classifier_lrxdetektor")].set_index("variante")
    assert int(e7.loc["IDS0_naiv", "T2_fehler"]) == 3 and int(e7.loc["IDS0_naiv", "v2_fehler_entschieden"]) == 4   # k00015 jetzt U5


def test_regel_m_auf_e0():
    v = lies(EMP / "verknuepfung_pruefung.csv")
    abw = v[v["gleich"].astype(str) != "True"]
    assert list(abw["event_id"]) == ["E-W-B_run04_0004"]


def test_wiederverwendung():
    w = lies(gm.FF2S / "wiederverwendung.csv")
    assert len(w) == 96 and (w["status"] == "gleich").all()


def test_selbsttest_messluecke():
    s = lies(ML / "selbsttest.csv")
    assert len(s) == 19 and (s["bestanden"].astype(str) == "True").all()


def test_fallakte():
    f = lies(EMP / "fallakte.csv").set_index("fall")
    assert f.loc["F1", "U"] == "U1" and f.loc["F1", "OxD_V1"] == "nachgewiesen" and f.loc["F1", "OxD_T3b_IDS1"] == "nicht_ursaechlich"
    assert list(f.loc[["F2", "F3", "F4"], "U"]) == ["U3"] * 3 and f.loc["F5", "U"] == "U5"
    assert f.loc["F6", "U"] == "U3" and f.loc["K1", "U"] == "U3" and f.loc["K1", "OxD_T3c_IDS1"] == "keine_reaktion"
    assert f.loc["K1", "R1_zusatz"] == "in_beendete_verbindung_gesendet"
    assert f.loc["K2", "OxD_T2_IDS1"] == "fehlalarm_typ2" and f.loc["K2", "OxD_beobachtungsstatus"] == "ungeprueft"


if __name__ == "__main__":
    fehler = 0
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            try:
                f()
                print(f"ok    {name}")
            except AssertionError as ex:
                fehler += 1
                print(f"FEHLER {name}: {ex}")
    sys.exit(1 if fehler else 0)
