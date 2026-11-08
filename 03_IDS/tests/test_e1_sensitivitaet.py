#!/usr/bin/env python3
"""Offline-Tests der E1-Sensitivitaetsauswertung (python tests/test_e1_sensitivitaet.py; pytest-kompatibel).

Prueft output/e1_sensitivitaet/E-C-B/ (scripts/e1_sensitivitaet_tabelle.py, 02.11.2026): Versatz 27 B
an run01 kalibriert, Versatztabelle = Tabelle v1 minus 27, Hauptauswertung output/e1/E-C-B/ unberuehrt;
mit der Versatztabelle sind die 12 Zielentscheidungen ausserhalb des Stopps in allen Zellen und
Varianten konsistent (auch in den out-of-sample-Laeufen run02/run03), die Stoppphase ist identisch zur
Hauptauswertung (9 Alarm / 9 Enthaltung), Hypothesen 216/216. Ohne Ausgaben: Tests uebersprungen.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent))
from ids import konfig  # noqa: E402

OUT = konfig.OUTPUT_DIR
E1 = OUT / "e1" / "E-C-B"
E1S = OUT / "e1_sensitivitaet" / "E-C-B"
ZELLEN = ("oraclexoracle", "classifier_lrxoracle", "oraclexdetektor", "classifier_lrxdetektor")


def _lies(name: str) -> pd.DataFrame:
    return pd.read_csv(E1S / name, keep_default_na=False)


def _vorhanden() -> bool:
    return (E1S / "e1s_entscheidungen.csv").exists() and (E1 / "e1_entscheidungen.csv").exists()


def test_versatztabelle_und_kalibrierung():
    if not _vorhanden():
        return
    v1 = pd.read_csv(konfig.A3_TABELLE)
    tv = _lies("a3_tabelle_versatz.csv")
    assert set(tv["versatz"]) == {27} and len(tv) == len(v1)
    assert dict(zip(tv["nutzlast_v1"], tv["meldungsart"])) == dict(zip(v1["nutzlast_vom"], v1["meldungsart"]))
    assert (tv["nutzlast_vom"] == tv["nutzlast_v1"] - 27).all()
    kal = _lies("e1s_kalibrierung.csv")
    assert set(kal["run"]) == {"run01"} and len(kal) == 4 and set(kal["versatz"]) == {27}
    assert set(zip(kal["gt_klasse"], kal["nutzlast_beobachtet"])) == {("window_open", 977), ("window_close", 979)}
    m = json.loads((E1S / "manifest.json").read_text(encoding="utf-8"))
    assert m["sensitivitaet"]["versatz_b"] == 27 and m["sensitivitaet"]["kalibrierungslauf"] == "run01"
    assert m["sensitivitaet"]["tabelle_v1_sha256"] == hashlib.sha256(konfig.A3_TABELLE.read_bytes()).hexdigest()
    # Tabelle v1 selbst unveraendert (Werte der Praeregistrierung)
    assert dict(zip(v1["nutzlast_vom"], v1["meldungsart"])) == {1004: "window_open", 1006: "window_close", 1037: "motion", 1054: "restore",
                                                                 1060: "shock", 1818: "motion", 1835: "restore", 1841: "shock"}


def test_ausserhalb_des_stopps_konsistent_auch_out_of_sample():
    if not _vorhanden():
        return
    e = _lies("e1s_entscheidungen.csv")
    assert set(e["run"]) == {"run01", "run02", "run03"} and set(e["zelle"]) == set(ZELLEN)
    assert set(e.loc[e["kalibrierungslauf"].astype(str) == "True", "run"]) == {"run01"}
    ziel = e[(e["phase"] != "gestoppt") & (e["gt_typ"].astype(str).str.startswith("ziel")) & (e["IDS0"] != "keine_entscheidung")]
    for zelle in ZELLEN:
        g = ziel[ziel["zelle"] == zelle]
        assert len(g) == 12, zelle
        for v in konfig.VARIANTEN:
            assert set(g[v]) == {"konsistent"} and set(g[f"bewertung_{v}"]) == {"richtig"}, (zelle, v)
        if zelle.endswith("detektor"):
            assert set(g["a3_meldungsart"]) == {"window_open", "window_close"}
    oos = ziel[(ziel["run"] != "run01") & (ziel["zelle"] == "classifier_lrxdetektor")]
    assert len(oos) == 8 and set(oos["IDS0"]) == {"konsistent"}


def test_stoppphase_identisch_zur_hauptauswertung():
    if not _vorhanden():
        return
    s = _lies("e1s_entscheidungen.csv")
    h = pd.read_csv(E1 / "e1_entscheidungen.csv", keep_default_na=False)
    sp = ["zelle", "run", "root_id", "phase", "IDS0", "IDS0_naiv", "IDS1", "IDS1_grund", "bewertung_IDS0", "bewertung_IDS1", "a3_pfad"]
    a = s[s["phase"] == "gestoppt"][sp].sort_values(["zelle", "run", "root_id"]).reset_index(drop=True)
    b = h[h["phase"] == "gestoppt"][sp].sort_values(["zelle", "run", "root_id"]).reset_index(drop=True)
    assert a.equals(b)
    k = _lies("e1s_enthaltung.csv")
    assert (k["nichtzustellung_durch_stopp_mit_alert"] == 9).all() and (k.loc[k["variante"] == "IDS1", "anteil_enthaltung"] == 1.0).all()
    hy = _lies("e1s_hypothesen_pruefung.csv")
    kk = hy[~hy["phasenrand"].astype(str).eq("True")]
    assert len(kk) == 216 and kk["treffer_ausgang"].astype(str).eq("True").all() and kk["treffer_bewertung"].astype(str).eq("True").all()
    la = _lies("e1s_indikator_latenz.csv")
    assert la.equals(pd.read_csv(E1 / "e1_indikator_latenz.csv", keep_default_na=False))


def test_ff22_ff23_e1s():
    if not _vorhanden() or not (OUT / "ff22" / "ff22_e1s_zaehlungen.csv").exists():
        return
    z = pd.read_csv(OUT / "ff22" / "ff22_e1s_zaehlungen.csv", keep_default_na=False).set_index(["zelle", "variante"])
    assert int(z.loc[("classifier_lrxdetektor", "IDS0"), "fehlalarm_typ2"]) == 0
    assert int(z.loc[("classifier_lrxdetektor", "IDS0"), "korrekt_konsistent_a1_korrekt"]) == 11
    assert int(z.loc[("classifier_lrxdetektor", "IDS0"), "korrekt_konsistent_a1_klasse_falsch"]) == 1
    assert int(z.loc[("classifier_lrxdetektor", "IDS0"), "fehlende_korrespondenz_korrekt_pfad_gestoppt"]) == 9
    assert int(z.loc[("classifier_lrxdetektor", "IDS1"), "ne_bei_pfadstoerung"]) == 9
    u = pd.read_csv(OUT / "ff23" / "ff23_e1s_zusammenfassung.csv", keep_default_na=False).set_index("zelle")
    assert int(u.loc["classifier_lrxdetektor", "a3_korrekt"]) == 12 and int(u.loc["classifier_lrxdetektor", "a3_unknown"]) == 0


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
