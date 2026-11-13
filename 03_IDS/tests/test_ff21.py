#!/usr/bin/env python3
"""Tests fuer FF2.1, Beobachtbarkeitsmatrix (python tests/test_ff21.py).

Prueft die nachgerechneten Funkverlust-Groessen (Counter-Spruenge = e0_counter_spruenge.csv, Orphan-ACKs
und ihre Typisierung, MAC-Sequenzluecken), die eth0-ISB-Werte, die Vollstaendigkeit der Matrix
(jede Zeile mit Belegtyp A/B/C und Quelle), den Ausschluss von GEN/COMBI und die byteidentische
Wiederholung bei unveraenderten Eingaben.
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

OUT = konfig.OUTPUT_DIR
FF21 = OUT / "ff21"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_funkverlust():
    kz = pd.read_csv(FF21 / "ff21_funkverlust.csv")
    spr = pd.read_csv(OUT / "e0_counter_spruenge.csv")
    assert kz["counter_spruenge"].sum() == len(spr) == 11
    je = kz.groupby("knoten")[["mac_luecken", "mac_fehlend"]].sum()
    assert (je.loc["0x748c", "mac_fehlend"], je.loc["0x7995", "mac_fehlend"], je.loc["0x0000", "mac_fehlend"]) == (36, 14, 19)
    assert set(kz["condition"]) <= {c for c in kz["condition"]} and not set(kz["condition"]) & set(konfig.NICHT_ENTWICKLUNG)
    lu = pd.read_csv(FF21 / "ff21_mac_luecken.csv", keep_default_na=False)
    assert len(lu) == int(kz["mac_luecken"].sum())
    ziel = lu[lu["im_kontext_eines_ziels"] != ""]
    assert sorted(ziel["im_kontext_eines_ziels"]) == ["E-M-B_run01_k00001", "E-M-D_run01_k00005", "E-W-D_run01_k00016"]
    # E-W-D run01 k00016: MAC-Luecke 2,0-2,5 s nach dem Kandidaten, also vor der Entscheidung (4,6 s)
    w = ziel[ziel["im_kontext_eines_ziels"] == "E-W-D_run01_k00016"].iloc[0]
    assert w["sichtbar_nach_s"] < 0.6


def test_orphan_acks():
    o = pd.read_csv(FF21 / "ff21_orphan_acks.csv", keep_default_na=False)
    assert len(o) == 45
    assert o["typ"].value_counts().to_dict() == {"mac_kommando_vermutet": 20, "gesicherter_datenframe": 11,
                                                 "absender_bekannt_counter_nicht_pruefbar": 10, "koordinator": 2, "nicht_bestimmbar": 2}
    assert ((o["typ"] == "gesicherter_datenframe") == (o["in_counter_sprung"] != "")).all()


def test_eth0_isb():
    i = pd.read_csv(FF21 / "ff21_eth0_isb.csv")
    # 44 Entwicklungs-/E7-run01-Dateien bis 02.11.2026; seit 10.11.2026 zusaetzlich E-V-B run03, E-C-B run01-03 und E-U-B run01 = 49
    assert len(i) == 49 and not set(i["condition"]) & {"E-W-B-GEN", "E-COMBI"}
    assert (i["ifdrop"].dropna() == 0).all() and i["ifdrop"].notna().sum() == 49


def test_matrix():
    m = pd.read_csv(FF21 / "ff21_matrix.csv", keep_default_na=False)
    assert len(m) == 13 and m["stoerart"].is_unique
    assert all(b[0] in "ABC" for b in m["belegtyp"]) and (m["quelle"] != "").all()
    assert {"A", "B", "C"} <= {b[0] for b in m["belegtyp"]}


def test_einzelunterdrueckung():
    """Schranke statt E2 (Protokoll v2, 15): aus E0 gezaehlt; Maskierung nur durch tabellenbekannte Folgemeldungen."""
    eu = pd.read_csv(FF21 / "ff21_einzelunterdrueckung.csv", keep_default_na=False)
    e = pd.read_csv(OUT / "e0_entscheidungen.csv", keep_default_na=False)
    for zelle in ("classifier_lrxdetektor", "oraclexdetektor"):
        n = ((e["zelle"] == zelle) & (e["IDS0"] == "konsistent") & e["gt_typ"].str.startswith("ziel:")).sum()
        assert (eu["zelle"] == zelle).sum() == n
    lr = eu[eu["zelle"] == "classifier_lrxdetektor"]
    assert (len(lr), int(lr["maskiert_ids0"].sum()), int(lr["maskiert_naiv"].sum()), int(lr["ids1_enthaltung"].sum())) == (113, 3, 3, 2)
    assert set(";".join(lr.loc[lr["maskiert_ids0"], "maskierende_meldung"]).split(";")) == {"shock"}
    assert (lr.loc[lr["ids1_enthaltung"], "ids1_grund"] == "funk:luecke").all()


def test_reproduzierbar_und_eingaben_unveraendert():
    eingaben = [OUT / "e0_indikatoren.csv", OUT / "e0_counter_spruenge.csv", konfig.KANDIDATEN_GT]
    vorher_e = {p: sha(p) for p in eingaben}
    vorher = {p: sha(p) for p in sorted(FF21.glob("ff21_*.csv"))} | {OUT / "thesis" / "tab_ff21_beobachtbarkeit.tex": sha(OUT / "thesis" / "tab_ff21_beobachtbarkeit.tex")}
    r = subprocess.run([sys.executable, str(HIER.parent / "scripts" / "ff21_beobachtbarkeit.py")], capture_output=True, text=True,
                       cwd=str(HIER.parent), env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"})
    assert r.returncode == 0, r.stderr[-1500:]
    assert {p: sha(p) for p in vorher} == vorher, "FF2.1-Ausgaben nicht byteidentisch"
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
