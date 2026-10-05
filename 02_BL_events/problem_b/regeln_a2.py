#!/usr/bin/env python3
"""Problem B, Sicht A2: Historie je Verbindung und die Generatoren G2 und G3.

Alle Groessen hier sind vor der Auswertung festgelegt (Plan vom 05.10.2026)
und werden nicht an Ergebnissen eingestellt.

BLOCKGRUNDMENGE (build_candidates_a2.py)
    Bloecke auf tcp_443, die zu keiner Takt-Verbindung gehoeren, nicht
    angeschnitten sind, nicht nur aus Wiederholungen bestehen und Nutzlast
    tragen. Das ist die Menge, aus der G1 seine Kandidaten nimmt, bevor die
    Bezugsliste angewandt wird.

HISTORIE
    Verbindung = tcp_stream der Aufnahme. Die Historie eines Blocks sind die
    frueheren Bloecke der Grundmenge in derselben Verbindung desselben Runs:
        - hoechstens die letzten HISTORIE_MAX gueltigen Werte
        - berechtigt ist ein Block erst mit mindestens HISTORIE_MIN frueheren
          Abstaenden (also ab dem fuenften Block der Verbindung)
        - nie ein spaeterer Block, nie eine andere Verbindung; eine neue
          Verbindung beginnt mit leerer Historie
    Abstand = Beginn des Blocks minus Beginn des vorigen Blocks der Grundmenge
    in derselben Verbindung.

G2  feste Taktabweichung
    Kandidat, wenn der Block berechtigt ist und
        Abstand / Median der letzten bis zu 5 Abstaende < G2_QUOTIENT.

G3  genau eine binaere logistische Regression (eval_a2.py)
    Sechs relative Merkmale, jeweils Wert des Blocks geteilt durch den Median
    der letzten bis zu 5 frueheren Werte derselben Verbindung:
        rel_abstand        Abstand (Historie: die frueheren Abstaende)
        rel_nutzlast_vom   Nutzlast vom Controller
        rel_nutzlast_zum   Nutzlast zum Controller
        rel_pakete         Paketzahl
        rel_dauer          Blockdauer
        rel_tls23          TLS-Datenbytes (Records vom Typ 23)
    Ist der Median 0, ist das Verhaeltnis nicht definiert (NaN) und wird wie
    jedes fehlende Merkmal je Trainingsfalte mit dem Median imputiert.
    Kandidat, wenn der Block berechtigt ist und p > G3_SCHWELLE.
"""

from __future__ import annotations

import numpy as np

HISTORIE_MAX = 5          # letzte bis zu 5 gueltige Werte (Plan)
HISTORIE_MIN = 3          # mindestens 3 fruehere Abstaende (Plan)
G2_QUOTIENT = 0.95        # fest, nicht optimiert (Plan)
G3_SCHWELLE = 0.5         # fest (Plan)
# Merkmal -> Groesse des Blocks, deren Verhaeltnis zur Historie es ist
G3_GROESSEN = {"rel_abstand": "abstand_s", "rel_nutzlast_vom": "nutzlast_vom",
               "rel_nutzlast_zum": "nutzlast_zum", "rel_pakete": "pakete",
               "rel_dauer": "dauer_s", "rel_tls23": "tls23_bytes"}
G3_MERKMALE = list(G3_GROESSEN)


def historienmedian(werte: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Je Stelle i: Median der letzten bis zu HISTORIE_MAX gueltigen Werte VOR
    i (NaN ohne Historie) und ihre Anzahl. werte: eine Verbindung, in
    zeitlicher Folge; NaN ist kein gueltiger Wert."""
    werte = np.asarray(werte, dtype=float)
    median = np.full(len(werte), np.nan)
    anzahl = np.zeros(len(werte), dtype=int)
    for i in range(len(werte)):
        davor = werte[:i]
        davor = davor[~np.isnan(davor)][-HISTORIE_MAX:]
        anzahl[i] = len(davor)
        if len(davor):
            median[i] = np.median(davor)
    return median, anzahl


def verbindungsmerkmale(von_ns: np.ndarray, groessen: dict[str, np.ndarray]) -> dict:
    """Historienmerkmale fuer die Bloecke EINER Verbindung in zeitlicher
    Folge. groessen: nutzlast_vom, nutzlast_zum, pakete, dauer_s, tls23_bytes.
    Rueckgabe: abstand_s, n_hist (fruehere Abstaende in der Historie),
    berechtigt, die sechs Verhaeltnisse und g2."""
    von_ns = np.asarray(von_ns, dtype="int64")
    if len(von_ns) > 1 and (np.diff(von_ns) < 0).any():
        raise ValueError("Bloecke einer Verbindung nicht in zeitlicher Folge")
    abstand = np.full(len(von_ns), np.nan)
    abstand[1:] = np.diff(von_ns) / 1e9
    werte = {"abstand_s": abstand} | {k: np.asarray(v, dtype=float) for k, v in groessen.items()}
    _, n_hist = historienmedian(abstand)
    berechtigt = n_hist >= HISTORIE_MIN
    aus = {"abstand_s": abstand, "n_hist": n_hist, "berechtigt": berechtigt}
    for merkmal, groesse in G3_GROESSEN.items():
        median, _ = historienmedian(werte[groesse])
        with np.errstate(divide="ignore", invalid="ignore"):
            verhaeltnis = np.where(median > 0, werte[groesse] / median, np.nan)
        aus[merkmal] = np.where(berechtigt, verhaeltnis, np.nan)
    aus["g2"] = berechtigt & (aus["rel_abstand"] < G2_QUOTIENT)
    return aus
