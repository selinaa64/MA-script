#!/usr/bin/env python3
"""Tests fuer ids/referenzstatus.py (FF2-Staerkung, Praeregistrierung 1.0) mit konstruierten Faellen
(python tests/test_ff2s_referenzstatus.py).

Prueft die Lokalisierungsregel (Klammer ganz im Fenster / schneidend / Fenster ausserhalb der
Aufnahme), P-a (Bytelucke, durch Wiederholung geschlossene Luecke), P-b am Aufnahmerand und bei
offener Abfrage, die Zuordnung Antwort -> Strom und P-c, die fuenf V3-Regeln einschliesslich
Selbstbezug (eigene Zustellung vor dem Root), Abdeckung und R1, Regel M, den Entscheidungsbaum
U0-U5 (disjunkt, vollstaendig) und die T2-Tabelle.
"""
from __future__ import annotations

import itertools
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ids import referenzstatus as rs  # noqa: E402
from ids.konfig import CLIENT_IP, CONTROLLER_IP  # noqa: E402

NS = 1_000_000_000
T0 = 1_000_000 * NS
LEER = pd.DataFrame({"t_ns": pd.Series(dtype="int64"), "art": pd.Series(dtype=str)})


def pkt(t, strom, c2s, flags, seq, laenge):
    return {"epoch_ns": T0 + int(t * NS), "tcp_stream": str(strom), "ip_src": CLIENT_IP if c2s else CONTROLLER_IP,
            "ip_dst": CONTROLLER_IP if c2s else CLIENT_IP, "tcp_srcport": "50000" if c2s else "8444",
            "tcp_dstport": "8444" if c2s else "50000", "tcp_flags": flags, "tcp_seq": str(seq), "tcp_len": str(laenge)}


def abfrage(t, strom, antwort=True, ende=True, syn=True, luecke=False):
    """Eine Long-Poll-Verbindung: SYN, Anfrage, (Antwort ab t+1 s), FIN."""
    p = []
    if syn:
        p.append(pkt(t, strom, True, "0x0002", 0, 0))
    p.append(pkt(t + 0.01, strom, True, "0x0018", 1, 100))
    if antwort:
        p.append(pkt(t + 1.0, strom, False, "0x0018", 1, 500))
        if not luecke:
            p.append(pkt(t + 1.001, strom, False, "0x0018", 501, 500))
        p.append(pkt(t + 1.002, strom, False, "0x0018", 1001, 10))
    if ende:
        p.append(pkt(t + 1.01, strom, True, "0x0011", 101, 0))
    return p


def test_fensterstatus():
    auf = (0, 100)
    assert rs.fensterstatus([(20, 30)], 10, 40, auf) == rs.NACHGEWIESEN
    assert rs.fensterstatus([(5, 15)], 10, 40, auf) == rs.NICHT_PRUEFBAR          # schneidet den Rand
    assert rs.fensterstatus([(50, 60)], 10, 40, auf) == rs.OHNE_BEFUND
    assert rs.fensterstatus([], -5, 40, auf) == rs.NICHT_PRUEFBAR                 # vor Aufnahmebeginn
    assert rs.fensterstatus([(5, 15), (20, 30)], 10, 40, auf) == rs.NACHGEWIESEN   # Nachweis geht vor
    assert rs.fensterstatus([(25, 25)], 10, 40, auf) == rs.NACHGEWIESEN            # Punktklammer (F-c)
    assert rs.fensterstatus([], 10, 40, None) == rs.NICHT_PRUEFBAR


def test_v2_raender_offene_abfrage_und_luecke():
    # Strom 0 ohne SYN (am Anfang), 1..3 normal, 4 offen am Ende -> kein Befund
    p = abfrage(0, 0, syn=False) + abfrage(10, 1) + abfrage(20, 2) + abfrage(30, 3) + abfrage(40, 4, antwort=False, ende=False)
    eth = pd.DataFrame(p)
    antw = pd.Series([T0 + int((t + 1.003) * NS) for t in (0, 10, 20, 30)], dtype="int64").to_numpy()
    eb, st, zu, _ = rs.eth_befunde(eth, antw)
    assert eb.empty, eb
    assert len(zu) == 4 and set(zu.values()) == {"0", "1", "2", "3"}
    # Luecke im Antwortstrom 2 und fehlendes Ende von Strom 1
    p = abfrage(0, 0, syn=False) + abfrage(10, 1, ende=False) + abfrage(20, 2, luecke=True) + abfrage(30, 3)
    eb, _, _, _ = rs.eth_befunde(pd.DataFrame(p), antw)
    arten = sorted(eb["art"])
    assert arten == ["P-a", "P-b_ende"], arten
    pa = eb[eb["art"] == "P-a"].iloc[0]
    assert pa["t_a"] == T0 + 21 * NS and pa["t_b"] == T0 + int(21.002 * NS)


def test_v2_wiederholung_schliesst_luecke():
    p = abfrage(0, 0, luecke=True) + [pkt(1.5, 0, False, "0x0018", 501, 500)]
    eb, _, _, _ = rs.eth_befunde(pd.DataFrame(p), pd.Series([T0 + 2 * NS], dtype="int64").to_numpy())
    assert (eb["art"] == "P-a").sum() == 0


def test_p_c_antwort_ohne_strom():
    p = abfrage(0, 0) + abfrage(20, 2)                  # Strom der Antwort bei ~11 s fehlt im Mitschnitt
    antw = pd.Series([T0 + int(1.003 * NS), T0 + int(11.003 * NS), T0 + int(21.003 * NS)], dtype="int64").to_numpy()
    eb, _, zu, _ = rs.eth_befunde(pd.DataFrame(p), antw)
    assert list(eb["art"]) == ["P-c"] and 1 not in zu and zu[2] == "2"
    assert eb.iloc[0]["t_a"] == antw[0] and eb.iloc[0]["t_b"] == antw[1]


def zyk(zeiten, fehler=(), datei="longpoll_events.jsonl"):
    return pd.DataFrame({"datei": datei, "t_ns": [T0 + int(t * NS) for t in zeiten], "fehlerantwort": [t in fehler for t in zeiten]})


def test_v3_regeln():
    root = T0 + 100 * NS
    z = zyk([0, 31, 62, 93, 124])
    assert rs.v3_status(root, z, LEER, T0 + 1000 * NS) == ("bereit", "R3")
    assert rs.v3_status(root, None, LEER, None)[0] == "unbestimmt"
    assert rs.v3_status(root, zyk([0, 31, 62, 93, 100.5]), LEER, T0 + 1000 * NS)[0] == "bereit"
    assert rs.v3_status(root, zyk([0, 31, 62, 93, 101], fehler=(101,)), LEER, T0 + 1000 * NS) == ("nicht_bereit", "R2_fehlerantwort")
    # Selbstbezug: die eigene Zustellung bei root - 0,3 s ist allein kein Bereitschaftsbeleg
    assert rs.v3_status(root, zyk([0, 20, 99.7]), LEER, T0 + 1000 * NS) == ("nicht_bereit", "R4_keine_antwort")
    assert rs.v3_status(root, zyk([99.7, 130]), LEER, T0 + 1000 * NS) == ("unbestimmt", "R5")
    assert rs.v3_status(root, zyk([70, 99.7]), LEER, T0 + 1000 * NS) == ("unbestimmt", "R3b_luecke_danach")
    # Stoppmarke ohne Wiederbereitschaft
    m = pd.DataFrame({"t_ns": [T0 + 80 * NS], "art": ["stopp"]})
    assert rs.v3_status(root, z, m, T0 + 1000 * NS) == ("nicht_bereit", "R2_stoppmarke")
    m = pd.DataFrame({"t_ns": [T0 + 50 * NS, T0 + 55 * NS], "art": ["stopp", "neustart"]})
    assert rs.v3_status(root, z, m, T0 + 1000 * NS)[0] == "bereit"
    # Luecke danach (> 40 s ohne Antwort, Aufnahme laeuft) stuft herab
    assert rs.v3_status(root, zyk([0, 31, 62, 93]), LEER, T0 + 1000 * NS) == ("unbestimmt", "R3b_luecke_danach")
    assert rs.v3_status(root, zyk([0, 31, 62, 93]), LEER, T0 + 120 * NS) == ("bereit", "R3")


def test_abdeckung():
    z = pd.concat([zyk([0, 31, 62]), zyk([200, 231], datei="b.jsonl")])
    m = pd.DataFrame({"t_ns": [T0 + 70 * NS, T0 + 190 * NS], "art": ["stopp", "neustart"]})
    iv = rs.abdeckung(z, m)
    assert rs.abgedeckt(T0 + 10 * NS, T0 + 60 * NS, iv)
    assert not rs.abgedeckt(T0 + 60 * NS, T0 + 75 * NS, iv)       # zwischen letzter Antwort und Stopp
    assert rs.abgedeckt(T0 + 80 * NS, T0 + 185 * NS, iv)          # Client nachweislich gestoppt
    assert not rs.abgedeckt(T0 + 185 * NS, T0 + 205 * NS, iv)     # Neustart bis erste Antwort


def test_regel_m():
    anker = pd.DataFrame({"event_id": ["a", "b"], "anker_ns": [T0, T0 + int(0.1 * NS)], "service": ["ShutterContact"] * 2,
                          "meldungsart": ["window_open", "window_open"]})
    api = pd.DataFrame({"t_ns": [T0 + int(0.2 * NS), T0 + int(0.3 * NS), T0 + 100 * NS], "service": ["ShutterContact"] * 3,
                        "meldungsart": ["window_open"] * 3})
    assert rs.verknuepfe_m(anker, api) == {"a": 0, "b": 1}
    assert rs.verknuepfe_m(anker.assign(anker_ns=[T0, T0 + 5 * NS]), api) == {"a": 0}


def test_ursachenbaum_disjunkt_vollstaendig():
    for sm, r1, v3 in itertools.product(["ja", "unsicher", "nein", "restore", "induziert"],
                                        ["im_fenster", "verspaetet", "nicht_uebertragen", "unbestimmt"],
                                        ["bereit", "nicht_bereit", "unbestimmt"]):
        u = rs.ursachenklasse(sm, r1, v3)
        assert u in ("U0", "U1", "U2", "U3", "U4", "U5")
        if sm not in ("ja", "unsicher"):
            assert u == "U0"


def test_t2_tabelle():
    assert rs.t2("alarm", "U0", "-") == "fehlalarm_typ1"
    assert rs.t2("alarm", "U1", "-") == "fehlalarm_typ2"
    assert rs.t2("alarm", "U2", "-") == "zutreffend_frist"
    assert rs.t2("alarm", "U3", "-") == "zutreffend_erklaert"
    assert rs.t2("konsistent", "U4", "-") == "uebersehen"
    assert rs.t2("nicht_entscheidbar", "U4", "ohne_anlass") == "uebersehen_durch_enthaltung"
    assert rs.t2("nicht_entscheidbar", "U4", "anlass_nicht_pruefbar") == "nicht_bewertet"
    assert rs.t2("nicht_entscheidbar", "U3", "ohne_anlass") == "enthaltung_begruendet"
    assert rs.t2("nicht_entscheidbar", "U1", "begruendet") == "enthaltung_kostet_abdeckung"
    assert {rs.t2(a, "U5", "begruendet") for a in ("konsistent", "alarm", "nicht_entscheidbar")} == {"nicht_bewertet"}
    assert rs.t1("alarm", "", "im_fenster") == "falsch" and rs.t1("alarm", "", "verspaetet") == "richtig"
    assert rs.t1("konsistent", "gleiche_handlung_andere_meldung", "im_fenster") == "falsch"
    assert rs.t3c("alarm", "", rs.NACHGEWIESEN, rs.OHNE_BEFUND, "bereit") == "keine_reaktion"
    assert rs.t3c("nicht_entscheidbar", "funk:luecke", rs.NACHGEWIESEN, rs.OHNE_BEFUND, "bereit") == "passende_komponente"
    assert rs.t3c("nicht_entscheidbar", "pfad:inaktiv", rs.OHNE_BEFUND, rs.NACHGEWIESEN, "bereit") == "andere_komponente"


def test_eigene_meldung_bei_gemeinsamem_rahmen():
    """Berichtigung 2: zwei Funkmeldungen im selben Rahmen; die Referenz der Entscheidung waehlt."""
    anker = pd.DataFrame({"event_id": ["s", "i"], "anker_ns": [T0, T0], "service": ["ShutterContact", "VibrationSensor"],
                          "meldungsart": ["window_close", "shock"], "ereignisart": ["primaer", "folge_induziert"],
                          "primaer_event_id": ["s", "s"]})
    api = pd.DataFrame({"t_ns": pd.Series(dtype="int64"), "service": pd.Series(dtype=str), "meldungsart": pd.Series(dtype=str),
                        "geraet": pd.Series(dtype=str), "event_id": pd.Series(dtype=str)})
    l = rs.Lauf("C", "r", anker.assign(empfang_ns=pd.array([pd.NA, pd.NA], dtype="Int64")), api, None, LEER, None, None)
    assert l.eigene_meldung(T0, "k1", "ziel_unsicher:window_close", "s")[0]["event_id"] == "s"
    assert l.eigene_meldung(T0, "k1", "folge_induziert", "s")[0]["event_id"] == "i"
    assert l.eigene_meldung(T0, "i")[0]["event_id"] == "i"
    m, mehrdeutig = l.eigene_meldung(T0 + 1)
    assert m is None and not mehrdeutig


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
