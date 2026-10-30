#!/usr/bin/env python3
"""Tests fuer scripts/ff2s_haltprobe.py (Halt-Probelauf, Nachtrag 1.1) (python tests/test_ff2s_haltprobe.py).

Prueft mit konstruierten Daten: Auswertung des Monitorprotokolls (Prozesszustaende im Halt und danach,
Verbindungszustaende), Go/No-Go-Zweige nach Nachtrag 1.1, eingefrorener Nachtrag (SHA), und das Ergebnis des
Pipeline-Selbsttests am Pilot (Entscheidungen und Kandidaten bitgleich, Praefix = Gesamtauswertung).
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import ff2s_haltprobe as hp  # noqa: E402
import ff2s_gemeinsam as gm  # noqa: E402

NS = 1_000_000_000
T0 = 1_800_000_000


def probe_mit_monitor(zeilen: list[str]) -> SimpleNamespace:
    d = Path(tempfile.mkdtemp())
    (d / "monitor.log").write_text("\n".join(zeilen) + "\n", encoding="utf-8")
    eth = pd.DataFrame({"epoch_ns": pd.Series([], dtype="int64"), "tcp_stream": [], "ip_src": [], "ip_dst": [], "tcp_srcport": [],
                        "tcp_dstport": [], "tcp_flags": [], "tcp_seq": [], "tcp_len": []})
    zyk = pd.DataFrame({"t_ns": [(T0 + 70) * NS, (T0 + 71) * NS], "fehlerantwort": [False, False]})
    return SimpleNamespace(d=d, zyk=zyk, zeitlinie=pd.DataFrame({"action": ["client_halt", "client_continue"]}), eth=eth)


def marken() -> pd.DataFrame:
    return pd.DataFrame({"t_ns": [T0 * NS, (T0 + 65) * NS], "art": ["halt", "fortsetzung"]})


def test_monitor_halt_greift():
    z = [f"{T0 + s} PS 101 100 T bash" for s in range(1, 65)] + [f"{T0 + s} PS 101 100 S bash" for s in range(66, 70)]
    z += [f"{T0 + s} SS ESTAB 0 0 192.168.4.1:5000 192.168.4.25:8444" for s in range(1, 65)]
    t = hp.technik(probe_mit_monitor(z), marken())
    assert t["im_halt_nicht_T"] == 0 and t["monitor_zeilen_im_halt"] > 0 and t["nach_fortsetzung_T"] == 0
    assert t["verbindungszustaende_im_halt"] == "ESTAB" and t["antworten_nach_fortsetzung"] == 2


def test_monitor_halt_greift_nicht():
    z = [f"{T0 + s} PS 101 100 S bash" for s in range(1, 65)]
    t = hp.technik(probe_mit_monitor(z), marken())
    assert t["im_halt_nicht_T"] > 0


def kette(e1_offen=True, e1_ueb=0.1, e1_app_s=57.0, e2_offen=False, e2_zuordnung="regel_m"):
    return pd.DataFrame([
        {"phase": "halt", "meldungsart": "motion", "ereignisart": "primaer", "abfrage_offen_beim_ereignis": e1_offen,
         "uebertragung_nach_anker_s": e1_ueb, "anker_ns": T0 * NS, "anwendung_ns": int((T0 + e1_app_s) * NS), "zuordnung": "regel_m"},
        {"phase": "halt", "meldungsart": "shock", "ereignisart": "primaer", "abfrage_offen_beim_ereignis": e2_offen,
         "uebertragung_nach_anker_s": 21.0, "anker_ns": (T0 + 37) * NS, "anwendung_ns": int((T0 + 58) * NS), "zuordnung": e2_zuordnung}])


TECH_OK = {"im_halt_nicht_T": 0, "monitor_zeilen_im_halt": 60, "nach_fortsetzung_T": 0, "fehlerantworten": 0,
           "client_exit_unbeabsichtigt": False, "halt_marke": True, "fortsetzung_marke": True}
KONTROLLE_OK = pd.DataFrame({"wie_tabelle": [True, True, True]})


def zweig(*a, **k) -> str:
    g = hp.go_nogo(*a, **k)
    return g.loc[g["kriterium"] == "zweig", "erfuellt"].iloc[0]


def test_go_nogo_zweige():
    assert zweig(TECH_OK, KONTROLLE_OK, kette(), True) == "GO"
    assert zweig(TECH_OK, pd.DataFrame({"wie_tabelle": [True, False]}), kette(), True) == "eingeschraenkt_a"
    assert zweig(TECH_OK, KONTROLLE_OK, kette(e2_zuordnung="naechste_unverknuepfte_gleicher_art"), True) == "eingeschraenkt_b"
    assert zweig(TECH_OK | {"im_halt_nicht_T": 3}, KONTROLLE_OK, kette(), True) == "NO_GO"
    assert zweig(TECH_OK, KONTROLLE_OK, kette(e1_offen=False, e2_offen=True), True) == "NO_GO"
    assert zweig(TECH_OK, KONTROLLE_OK, kette(), False) == "wiederholen"
    assert zweig(TECH_OK, KONTROLLE_OK, kette(e1_app_s=5.0), True) == "nicht_geregelt"   # nur G3 verletzt: im Nachtrag nicht vorgesehen
    g = hp.go_nogo(TECH_OK, KONTROLLE_OK, kette(e1_app_s=5.0), True).set_index("kriterium")["erfuellt"]
    assert not g["G3_transport"]
    assert zweig(TECH_OK, pd.DataFrame({"wie_tabelle": [False]}), kette(e2_zuordnung="x"), True) == "nicht_geregelt"


def test_nachtrag_eingefroren():
    assert hp.pruefe_nachtrag().startswith("c21f90ab")


def test_selbsttest_pilot():
    m = json.loads((gm.FF2S / "real" / "selbsttest_pilot" / "run01" / "manifest.json").read_text(encoding="utf-8"))
    s = m["selbsttest_pilot"]
    assert s["bestanden"] and s["entscheidungswerte_abweichend"] == 0 and s["kandidaten_gleich"]
    assert s["praefix_gleich_rueckblickend"] == s["praefix_entscheidungen"] == 24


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
