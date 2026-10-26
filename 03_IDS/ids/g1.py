#!/usr/bin/env python3
"""G1: Path-only-Vergleich als Informations-/Ablationsvergleich. Zwei getrennte Aufgaben,
keine gemeinsame Accuracy.

Freigabe 21.10.2026, Revision 21.10.2026 (Punkte 2-4 der Pruefung). Nur lesend; dieselben
Indikatoren und Schwellen wie Spezifikation v1 (ids/zustand.py), keine neue Regel.

EINORDNUNG: Der 'Pfadmonitor' ist kein unabhaengiger Konkurrenzdetektor. Er besteht aus
genau den Pfadindikatoren (a3_pfad, eth0_still), die IDS1 als Qualitaetsarm verwendet.
G1 ist deshalb eine Ablation: Was weiss man aus den Pfadindikatoren allein (Aufgabe 1), und
was fuegt der A1-getriggerte Abgleich (IDS0) bzw. der Abgleich mit Qualitaetsarm (IDS1)
auf denselben Zeitpunkten hinzu (Aufgabe 2)? Die beiden Aufgaben haben verschiedene
Referenzen und werden nie in eine gemeinsame Kennzahl verrechnet.

AUFGABE 1, Pfadstoerung erkennen (ereignisunabhaengig): Der Pfadmonitor ist der Zustand
a3_pfad (aktiv / fehlerschleife / inaktiv) und eth0_still, ausgewertet ueber die ganze
Laufzeit. Je Run: Zeit je Zustand, Episoden ausserhalb 'aktiv' mit Dauer, Lage
(Startphase vor dem ersten 8444-Aufbau oder Betrieb) und Ursache, soweit aus der
Referenz belegbar:
    verfall_fehlerantworten_im_log  Fehlerantworten mit Code E7_FEHLERCODE (-32001, 'No
                                    subscription with id') im Client-Log waehrend der
                                    Episode (Verfall belegt; andere Fehlercodes zaehlen
                                    nicht, sie wuerden als 'unbelegt' gefuehrt)
    syn_burst_koinzident_zustellungen  die Fehlerschleife ist per Definition ein SYN-Burst
                                    (>= 4 Aufbauten in 10 s); in den 10 s davor liegen >= 2
                                    Klartext-Zustellungen. Das ist eine zeitliche
                                    KOINZIDENZ, keine bewiesene Kausalitaet: der Client
                                    baut nach jeder Antwort neu auf, der Zusammenhang ist
                                    plausibel, aber nicht aus der Referenz belegt.
    unbelegt                        keine der beiden Beobachtungen
Latenz: Zeit von der Referenzmarke (erste Fehlerantwort, Clientstopp, Neustart) bis zum
ersten passenden Zustand, nur innerhalb der Phase (E0: nur B-LONG, Verfall).

AUFGABE 2, ereignisbezogene Zuordnung: Nur der A1-getriggerte Abgleich kann einer
konkreten Sensormeldung einen fehlenden Zustellnachweis zuordnen. Je Entscheidung wird
der Pfadzustand bei t_dec neben die Ausgaenge IDS0 und IDS1 (getrennt) gestellt: was der
Pfadmonitor zur selben Zeit sagt ('Pfad gestoert seit t' oder nichts) und was der Abgleich
zusaetzlich sagt. Die Abgleichaussage benennt das beobachtete Metadatenmuster, nicht einen
Empfang: in den Detektor-Zellen 'tabellenbekannte A3-Signatur im Fenster' bzw. 'keine
tabellenbekannte A3-Signatur im Fenster'; nur in den Oracle-Zellen (A3 = api_events) ist
es eine 'Klartext-Zustellung im Fenster'. Der tatsaechliche Clientempfang steht getrennt
in ref_zustellung (Referenz R, nie Merkmal). Auf E0 ist der Pfad an allen 143
Entscheidungszeitpunkten der LR-x-Detektor-Zelle aktiv; die IDS0-Alarme sind damit
reine Ereignisaussagen: 14 A1-Fehlalarme (12 2-h-Berichte, 2 ohne Referenz) und die Faelle am
referenzierten Ziel mit A3-Signatur 'unknown' (Zustellung vorhanden): mit Out-of-fold-Tabelle
(Protokoll v2) 2 (1785 B und 1818 B), mit der finalen Tabelle (nur Diagnose) 1 (1785 B).

Phasen (E7) werden als Intervallliste uebergeben; auf E0 gibt es eine Phase 'normal'.
Episoden, die eine Phasengrenze ueberschreiten, gehen mit ihrem Zeitanteil in beide Phasen
ein (zeit_*), werden bei 'episoden_beginnend' nur der Phase ihres Beginns und bei
'episoden_ueberlappend' jeder beruehrten Phase zugerechnet.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .konfig import A3_PFAD_INAKTIV_NS, E7_FEHLERCODE, ETH0_STILL_NS, FEHLERSCHLEIFE_FENSTER_NS, VARIANTEN
from .zustand import Zustand

NS = 1_000_000_000
ZUSTAENDE = ("aktiv", "fehlerschleife", "inaktiv")


def verlauf_a3_pfad(z: Zustand, von: int, bis: int) -> list[tuple[int, int, str]]:
    """Stueckweise konstanter Verlauf von a3_pfad in [von, bis]: Stuetzstellen sind die
    SYN-Zeiten und ihre Ablaufzeitpunkte (+10 s Fehlerschleifenfenster, +40 s Inaktivitaet)."""
    s = z.syn8444
    st = np.unique(np.concatenate([[von, bis], s, s + FEHLERSCHLEIFE_FENSTER_NS, s + A3_PFAD_INAKTIV_NS]))
    st = st[(st >= von) & (st <= bis)]
    aus = []
    for a, b in zip(st[:-1], st[1:]):
        if b <= a:
            continue
        zustand = z.a3_pfad(int(a) + 1)
        if aus and aus[-1][2] == zustand and aus[-1][1] == a:
            aus[-1] = (aus[-1][0], int(b), zustand)
        else:
            aus.append((int(a), int(b), zustand))
    return aus


def verlauf_eth0_still(z: Zustand, von: int, bis: int) -> list[tuple[int, int]]:
    """Intervalle mit eth0_still (kein Paket seit 30 s) in [von, bis]."""
    t = z.t_eth[(z.t_eth >= von) & (z.t_eth <= bis)]
    aus = []
    vorher = None
    for x in t:
        if vorher is None:
            if x > von:
                aus.append((von, int(x)))   # vor dem ersten Paket gilt eth0_still (Zustand.eth0_still: a is None)
        elif x - vorher > ETH0_STILL_NS:
            aus.append((int(vorher + ETH0_STILL_NS), int(x)))
        vorher = int(x)
    if vorher is None:
        aus.append((von, bis))
    elif bis - vorher > ETH0_STILL_NS:
        aus.append((int(vorher + ETH0_STILL_NS), bis))
    return aus


def episoden(verlauf: list[tuple[int, int, str]], von: int, zyklen: pd.DataFrame | None, api_ns: np.ndarray | None,
             condition: str, run: str, fehlercode: int = E7_FEHLERCODE) -> list[dict]:
    """Episoden ausserhalb 'aktiv' mit Lage und belegbarer Ursache (siehe Modulkopf).
    'verfall_fehlerantworten_im_log' verlangt Fehlerantworten mit genau `fehlercode`."""
    aus = []
    for a, b, zustand in verlauf:
        if zustand == "aktiv":
            continue
        lage = "startphase" if a <= von else "betrieb"
        ursache = "startphase_vor_erstem_aufbau" if lage == "startphase" else "unbelegt"
        n_fehler, n_zustell = 0, 0
        if lage == "betrieb" and zustand == "fehlerschleife":
            if zyklen is not None and len(zyklen) and "fehlercode" in zyklen:
                f = zyklen[(zyklen["t_ns"] >= a - FEHLERSCHLEIFE_FENSTER_NS) & (zyklen["t_ns"] <= b) & zyklen["fehlerantwort"].astype(bool)]
                n_fehler = int((pd.to_numeric(f["fehlercode"], errors="coerce") == fehlercode).sum())
            if api_ns is not None:
                n_zustell = int(((api_ns >= a - FEHLERSCHLEIFE_FENSTER_NS) & (api_ns <= a)).sum())
            ursache = "verfall_fehlerantworten_im_log" if n_fehler else ("syn_burst_koinzident_zustellungen" if n_zustell >= 2 else "unbelegt")
        aus.append({"condition": condition, "run": run, "zustand": zustand, "lage": lage, "von_ns": a, "bis_ns": b,
                    "dauer_s": round((b - a) / NS, 1), "ursache": ursache,
                    "fehlerantworten_code_im_intervall": n_fehler, "zustellungen_10s_davor": n_zustell})
    return aus


def zeitanteile(verlauf: list[tuple[int, int, str]], still: list[tuple[int, int]], von: int, bis: int) -> dict:
    d = {f"zeit_{s}_s": 0.0 for s in ZUSTAENDE}
    for a, b, zustand in verlauf:
        d[f"zeit_{zustand}_s"] += (b - a) / NS
    d = {k: round(v, 1) for k, v in d.items()}
    d["zeit_eth0_still_s"] = round(sum((b - a) / NS for a, b in still), 1)
    d["dauer_s"] = round((bis - von) / NS, 1)
    return d


def phasenkennzahlen(verlauf: list[tuple[int, int, str]], still: list[tuple[int, int]], ep: list[dict],
                     phasen: list[tuple[str, int, int]]) -> list[dict]:
    """Zeit je Zustand und Episoden je Phase (E0: eine Phase 'normal'; E7: gueltig/verfallen/...)."""
    aus = []
    for name, pv, pb in phasen:
        d = {"phase": name, "von_ns": pv, "bis_ns": pb, "dauer_s": round((pb - pv) / NS, 1)}
        for s in ZUSTAENDE:
            d[f"zeit_{s}_s"] = round(sum((min(b, pb) - max(a, pv)) / NS for a, b, zs in verlauf if zs == s and min(b, pb) > max(a, pv)), 1)
        d["zeit_eth0_still_s"] = round(sum((min(b, pb) - max(a, pv)) / NS for a, b in still if min(b, pb) > max(a, pv)), 1)
        d["episoden_beginnend"] = int(sum(1 for e in ep if pv <= e["von_ns"] < pb))
        d["episoden_ueberlappend"] = int(sum(1 for e in ep if min(e["bis_ns"], pb) > max(e["von_ns"], pv)))
        d["episoden_betrieb_beginnend"] = int(sum(1 for e in ep if pv <= e["von_ns"] < pb and e["lage"] == "betrieb"))
        d["episoden_betrieb_ueberlappend"] = int(sum(1 for e in ep if min(e["bis_ns"], pb) > max(e["von_ns"], pv) and e["lage"] == "betrieb"))
        d["episoden_grenzueberschreitend"] = int(sum(1 for e in ep if e["von_ns"] < pv < e["bis_ns"] or e["von_ns"] < pb < e["bis_ns"]))
        aus.append(d)
    return aus


def latenz_verfall(z: Zustand, zyklen: pd.DataFrame, von: int, bis: int) -> dict:
    """E0-Referenzfall B-LONG: erste Fehlerantwort -32001 im Client-Log -> erste 'fehlerschleife'."""
    if zyklen is None or zyklen.empty:
        return {"t_referenz_ns": None, "latenz_s": np.nan, "erreicht": False}
    f = zyklen[zyklen["fehlerantwort"] & (zyklen["fehlercode"] == E7_FEHLERCODE) & (zyklen["t_ns"] >= von) & (zyklen["t_ns"] <= bis)]
    if f.empty:
        return {"t_referenz_ns": None, "latenz_s": np.nan, "erreicht": False}
    t0 = int(f["t_ns"].min())
    t = t0
    while t <= min(bis, t0 + 600 * NS):
        if z.a3_pfad(t) == "fehlerschleife":
            return {"t_referenz_ns": t0, "latenz_s": round((t - t0) / NS, 1), "erreicht": True}
        t += NS // 2
    return {"t_referenz_ns": t0, "latenz_s": np.nan, "erreicht": False}


def _a3_signatur(meldungsart: str, a3_quelle: str) -> str:
    """Beobachtetes A3-Muster im Fenster, ohne Empfangsbehauptung."""
    m = str(meldungsart)
    if m == "":
        return "keine_a3_signatur_im_fenster" if a3_quelle == "detektor" else "keine_klartext_zustellung_im_fenster"
    if m == "unknown":
        return "a3_signatur_unknown_im_fenster"
    return "a3_signatur_bekannt_im_fenster" if a3_quelle == "detektor" else "klartext_zustellung_im_fenster"


def _abgleich_aussage(ausgang: str, signatur: str) -> str:
    if ausgang == "nicht_entscheidbar":
        return "Enthaltung"
    if ausgang == "alarm":
        return "Alarm: " + signatur
    return "konsistent: " + signatur


def ereignisbezug(ent: pd.DataFrame, zustaende: dict, zelle: str = "classifier_lrxdetektor") -> pd.DataFrame:
    """Je Entscheidung: Pfadzustand bei t_dec (Aufgabe 1) neben IDS0 und IDS1 (Aufgabe 2, getrennt)
    und der unabhaengigen Empfangsreferenz ref_zustellung (R, nie Merkmal)."""
    e = ent[(ent["zelle"] == zelle) & (ent["IDS0"] != "keine_entscheidung")].copy()
    a3_quelle = zelle.split("x")[1]
    pfad, seit = [], []
    for _, x in e.iterrows():
        z = zustaende[(x["condition"], x["run"])]
        t = int(x["t_dec_ns"])
        p = z.a3_pfad(t)
        pfad.append(p)
        if p == "aktiv":
            seit.append(np.nan)
        else:
            a = int(t)
            while a > t - 3600 * NS and z.a3_pfad(a - NS) == p:
                a -= NS
            seit.append(round((t - a) / NS, 0))
    e["pfadmonitor_bei_t_dec"] = pfad
    e["pfadmonitor_seit_s"] = seit
    e["pfadmonitor_aussage"] = ["keine (Pfad aktiv)" if p == "aktiv" else f"Pfad {p}" for p in pfad]
    e["a3_signatur"] = [_a3_signatur(m, a3_quelle) for m in e["a3_meldungsart"]]
    e["abgleich_IDS0"] = [_abgleich_aussage(a, s) for a, s in zip(e["IDS0"], e["a3_signatur"])]
    e["abgleich_IDS1"] = [_abgleich_aussage(a, s) for a, s in zip(e["IDS1"], e["a3_signatur"])]
    e["alarmursache_IDS0"] = ["" if a != "alarm" else ("a1_fehlalarm_" + str(h) if not str(g).startswith("ziel") else "ziel_" + str(s))
                              for a, h, g, s in zip(e["IDS0"], e["herkunft"], e["gt_typ"], e["a3_signatur"])]
    spalten = ["zelle", "condition", "run", "root_id", "a1_klasse", "herkunft", "gt_typ", "t_dec_ns", "pfadmonitor_bei_t_dec", "pfadmonitor_seit_s",
               "pfadmonitor_aussage", "a3_meldungsart", "a3_signatur", "IDS0", "IDS1", "IDS1_grund", "abgleich_IDS0", "abgleich_IDS1",
               "alarmursache_IDS0", "ref_zustellung", "bewertung_IDS0", "bewertung_IDS1"]
    return e[[s for s in spalten if s in e.columns]]


def ereignisbezug_zusammenfassung(eb: pd.DataFrame) -> pd.DataFrame:
    """Kreuztabelle Pfadzustand x A3-Signatur x IDS0 x IDS1 x Herkunft x Empfangsreferenz. Keine Accuracy."""
    g = eb.groupby(["pfadmonitor_bei_t_dec", "a3_signatur", "IDS0", "IDS1", "herkunft", "ref_zustellung"]).size().reset_index(name="entscheidungen")
    return g.sort_values(["pfadmonitor_bei_t_dec", "IDS0", "herkunft"]).reset_index(drop=True)


E7_VERGLEICH_SPALTEN = ["zelle", "condition", "run", "root_id", "phase", "phase_bei_t_dec", "phasenrand", "t_dec_ns",
                        "pfadmonitor_bei_t_dec", "pfadmonitor_seit_s", "pfadmonitor_aussage",
                        "a1_klasse", "herkunft", "gt_typ", "a3_meldungsart", "a3_signatur",
                        "IDS0", "IDS1", "IDS1_grund", "abgleich_IDS0", "abgleich_IDS1",
                        "ref_zustellung", "ref_subscription", "ref_subscription_beleg", "log_verlaesslich", "nichtzustellung_bestaetigt",
                        "befund", "potenziell_nachgeliefert", "bewertung_IDS0", "bewertung_IDS1"]


def ereignisbezug_e7(e7_ent: pd.DataFrame, zustaende: dict) -> pd.DataFrame:
    """E7, Aufgabe 2 je Phase: auf denselben Entscheidungszeitpunkten nebeneinander (1) Pfadzustand
    des einfachen Monitors, (2) erkannte A1-Sensormeldung, (3) vorhandene/fehlende A3-Metadaten-
    signatur, (4) IDS0, (5) IDS1, (6) getrennte Empfangsreferenz (ref_zustellung aus Klartext;
    ref_subscription aus der Phase; nichtzustellung_bestaetigt). Alle vier Zellen, keine Accuracy.
    Vorbereitet; wird erst mit output/e7/E-V-B/e7_entscheidungen.csv gerechnet."""
    teile = []
    for zelle in sorted(e7_ent["zelle"].unique()):
        eb = ereignisbezug(e7_ent, zustaende, zelle)
        teile.append(eb.merge(e7_ent[["zelle", "root_id", "phase", "phase_bei_t_dec", "phasenrand", "ref_subscription", "ref_subscription_beleg",
                                      "log_verlaesslich", "nichtzustellung_bestaetigt", "befund", "potenziell_nachgeliefert"]],
                              on=["zelle", "root_id"], how="left"))
    e = pd.concat(teile, ignore_index=True) if teile else pd.DataFrame(columns=E7_VERGLEICH_SPALTEN)
    return e[[s for s in E7_VERGLEICH_SPALTEN if s in e.columns]]


def ereignisbezug_e7_zusammenfassung(eb: pd.DataFrame) -> pd.DataFrame:
    """Je Zelle und Phase: Pfadzustand x A3-Signatur x IDS0 x IDS1 x Empfangsreferenz. Keine Accuracy."""
    if eb.empty:
        return pd.DataFrame()
    g = eb.groupby(["zelle", "phase", "pfadmonitor_bei_t_dec", "a3_signatur", "IDS0", "IDS1", "ref_zustellung", "nichtzustellung_bestaetigt"]).size()
    return g.reset_index(name="entscheidungen")
