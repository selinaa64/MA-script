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
    """Stand v1.1 (Berichtigung 2): gleich wie Protokoll v2 in den Oracle-Zellen und im Pilot; in den
    Classifier-Zellen von E0 genau ein Fehler mehr in jeder Variante, der einzige U4-Fall E-W-B run04 k00004
    (zeitunsicherer Anker, API-Empfang 2,38 s vor dem Funkrahmen)."""
    z = lies(EMP / "zielgroessen.csv")
    for _, x in z[z["satz"].isin(["E0", "Pilot"])].iterrows():
        mehr = 1 if (x["satz"] == "E0" and x["zelle"].startswith("classifier")) else 0
        soll = int(x["v2_fehler_entschieden"]) + mehr if x["variante"] != "IDS0_naiv" else None
        if soll is not None:
            assert int(x["T2_fehler"]) == soll, (x["satz"], x["zelle"], x["variante"])
    r = lies(EMP / "referenzstatus_e0.csv")
    u4 = r[r["U"] == "U4"]
    assert set(u4["root_id"]) == {"E-W-B_run04_k00004"} and set(u4["meldung_event_id"]) == {"E-W-B_run04_0004"}
    assert (u4["meldung_mehrdeutig"].astype(str) == "True").all()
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


PA = gm.FF2S / "pruefung_a"


def test_pruefung_a_nebenwirkungen():
    """A1: jede Nebenwirkung verschwindet, wenn die Verbindung des betroffenen Blocks erhalten bleibt; beim
    Verlust des Verbindungsanfangs reproduziert schon das Entfernen allein des Client-SYN die Entscheidung."""
    d = lies(PA / "nebenwirkungen" / "nebenwirkungen_eingriffe.csv")
    assert len(d) == 597
    m = d[d["mechanismus"].isin(["eigener_block_in_luecke", "verbindungsanfang_in_luecke"])]
    assert len(m) == 596 and (m["i_verbindung_behalten_wie_vorher"].astype(str) == "True").all()
    v = m[m["mechanismus"] == "verbindungsanfang_in_luecke"]
    assert (v["ii_nur_anfang_entfernt_wie_luecke"].astype(str) == "True").all() and (v["iii_nur_syn_entfernt_wie_luecke"].astype(str) == "True").all()


def test_pruefung_a_zeitstempel_und_selbsttest():
    z = lies(PA / "zeitstempel" / "zeitstempel_unterschiede.csv")
    assert set(z["spalte"]) <= {"V4", "V4_beleg", "T1_IDS0", "T1_IDS0_naiv", "T1_IDS1"} and set(z["satz"]) == {"E0"}
    b = lies(PA / "zeitstempel" / "zeitstempel_bloecke.csv")
    assert (b["antworten_innerhalb_1us"].astype(int) == 1).all()
    s = lies(PA / "selbsttest_l0" / "selbsttest.csv")
    assert len(s) == 19 and (s["bestanden"].astype(str) == "True").all()


PK = gm.FF2S / "pruefung_kausal"


def test_praefix_kausal():
    """Praefixlauf: jede Entscheidung entsteht auch mit eth0/Zigbee nur bis t_dec; Lauf 1 = Lauf 2."""
    s = lies(PK / "lauf1" / "selbsttest_volle_laenge.csv")
    assert len(s) == 21 and (s["bestanden"].astype(str) == "True").all()
    e = lies(PK / "lauf1" / "praefix_entscheidungen.csv")
    assert e.drop_duplicates(["satz", "condition", "run", "root_ns"]).shape[0] == 168
    assert len(e) == 832 and (e["gleich"].astype(str) == "True").all()
    k = lies(PK / "lauf1" / "praefix_kandidaten_abweichungen.csv")
    assert set(k["art"]) <= {"bei_schnitt_noch_nicht_entscheidbar_gleich"}
    r = lies(PK / "reproduzierbarkeit.csv")
    assert (r["gleich"].astype(str) == "True").all()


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
