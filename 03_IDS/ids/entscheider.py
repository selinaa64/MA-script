#!/usr/bin/env python3
"""Kausale Paarung A1-Root <-> A3-Ereignis und die Entscheider IDS0, IDS0_naiv, IDS1.

PAARUNG (paare_kausal_fenster)
    Roots in Zeitfolge. Fuer einen Root zaehlen nur A3-Eintraege mit Beginn in
    [root - 0,5 s; root + 1,5 s], die noch keinem frueheren Root zugeordnet sind
    (eins zu eins). Gewaehlt wird der zeitlich naechste. Entscheidungszeit
    t_dec = max(root + 4,6 s, entscheidbar_ns des gepaarten Eintrags); Zustands-
    indikatoren werden bei t_dec nur aus Daten <= t_dec bestimmt (zustand.py).
    Selbsttest: mit symmetrischem Fenster +-0,5 s und ohne entscheidbar_ns
    liefert die Funktion dieselbe Zuordnung wie regeln_fusion.paare_kausal.

ZUSTELLNACHWEIS
    IDS0, IDS1:  gepaarter Eintrag mit tabellenbekannter Meldungsart
                 (window_open, window_close, motion, shock, restore)
    IDS0_naiv:   jeder gepaarte Eintrag, auch 'unknown' (Negativbeispiel; zeigt
                 in E7, dass Verkehr allein kein Zustellnachweis ist)
    A3-Oracle-Eingabe: jede Klartext-Zustellung ist tabellenbekannt.

AUSGAENGE
    konsistent          Zustellnachweis vorhanden
    alarm               kein Zustellnachweis (IDS0, IDS0_naiv immer; IDS1 nur bei
                        tragfaehigem Pfad)
    nicht_entscheidbar  IDS1: kein Zustellnachweis und a3_pfad != aktiv oder
                        eth0_still (Grund 'pfad') oder a1_funk == luecke (Grund 'funk')
    Klassenkonflikt wird als Spalte mitgefuehrt (klassenbewusster Abgleich nur Zusatz).

E2 (synthetische Nichtbeobachtung): entferne_a3() loescht Detektor-Eintraege aus
der Eingabe S; die Referenz R bleibt unveraendert; die entfernten IDs werden in
der Entscheidung als 'e2_entfernt' markiert.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .konfig import ENTSCHEIDUNG_NACH_NS, FENSTER_NACH_NS, FENSTER_VOR_NS, ZIELKLASSEN
from .zustand import Zustand

BEKANNT = set(ZIELKLASSEN) | {"restore"}


def paare_kausal_fenster(root_ns: list[int], a3_ns: list[int], von_ns: int, nach_ns: int) -> dict[int, int]:
    """Index des Roots -> Index des A3-Eintrags; Roots in Zeitfolge, eins zu eins,
    naechster freier Eintrag im asymmetrischen Fenster [root - von; root + nach]."""
    frei = set(range(len(a3_ns)))
    aus: dict[int, int] = {}
    for i in sorted(range(len(root_ns)), key=lambda k: (root_ns[k], k)):
        r = root_ns[i]
        kand = [j for j in frei if r - von_ns <= a3_ns[j] <= r + nach_ns]
        if not kand:
            continue
        j = min(kand, key=lambda k: (abs(a3_ns[k] - r), k))
        frei.discard(j)
        aus[i] = j
    return aus


def entferne_a3(a3: pd.DataFrame, ids: set[str]) -> pd.DataFrame:
    return a3[~a3["a3_id"].isin(ids)].copy()


def entscheide(roots: pd.DataFrame, a3: pd.DataFrame, zustand: Zustand | None, knoten_je_root: dict[str, str],
               e2_entfernt: set[str] | None = None) -> pd.DataFrame:
    """Alle drei Varianten fuer die Roots EINES Runs (alle Roots, auch solche ohne
    Alert, damit Fehlen/Unterdrueckung in der Population bleibt)."""
    roots = roots.sort_values("root_ns").reset_index(drop=True)
    a3 = a3.sort_values("a3_ns").reset_index(drop=True)
    alerts = roots[roots["alert"]]
    zu = paare_kausal_fenster(alerts["root_ns"].tolist(), a3["a3_ns"].tolist(), FENSTER_VOR_NS, FENSTER_NACH_NS)
    idx = {k: v for k, v in zip(alerts.index, range(len(alerts)))}
    zeilen = []
    for i, r in roots.iterrows():
        root = int(r["root_ns"])
        z = {"condition": r["condition"], "run": r["run"], "root_id": r["root_id"], "root_ns": root, "a1_klasse": r["klasse"],
             "a1_alert": bool(r["alert"]), "herkunft": r["herkunft"], "gt_typ": r["gt_typ"], "gt_klasse": r["gt_klasse"],
             "gt_primaer_id": r["gt_primaer_id"], "knoten": knoten_je_root.get(r["root_id"], "")}
        if not r["alert"]:
            z |= {"a3_id": "", "a3_ns": pd.NA, "a3_meldungsart": "", "a3_versatz_s": np.nan, "t_dec_ns": root + ENTSCHEIDUNG_NACH_NS,
                  "a3_pfad": "", "eth0_still": "", "a2_luecke": "", "a1_funk": "",
                  "IDS0": "keine_entscheidung", "IDS0_naiv": "keine_entscheidung", "IDS1": "keine_entscheidung", "IDS1_grund": "",
                  "klassenkonflikt": "", "e2_entfernt": False}
            zeilen.append(z)
            continue
        k = a3.loc[zu[idx[i]]] if idx[i] in zu else None
        t_dec = root + ENTSCHEIDUNG_NACH_NS
        if k is not None:
            t_dec = max(t_dec, int(k["entscheidbar_ns"]))
        st = zustand.at(t_dec, z["knoten"]) if zustand is not None else {"a3_pfad": "aktiv", "eth0_still": False, "a2_luecke": False, "a1_funk": "ok"}
        bekannt = k is not None and k["meldungsart"] in BEKANNT
        irgendein = k is not None
        ids0 = "konsistent" if bekannt else "alarm"
        ids0n = "konsistent" if irgendein else "alarm"
        if bekannt:
            ids1, grund = "konsistent", ""
        elif st["a3_pfad"] != "aktiv" or st["eth0_still"]:
            ids1, grund = "nicht_entscheidbar", "pfad:" + ("eth0_still" if st["eth0_still"] else st["a3_pfad"])
        elif st["a1_funk"] == "luecke":
            ids1, grund = "nicht_entscheidbar", "funk:luecke"
        else:
            ids1, grund = "alarm", ""
        konflikt = "" if k is None else ("nein" if (k["meldungsart"] == r["klasse"]) else "ja")
        z |= {"a3_id": k["a3_id"] if k is not None else "", "a3_ns": int(k["a3_ns"]) if k is not None else pd.NA,
              "a3_meldungsart": k["meldungsart"] if k is not None else "",
              "a3_versatz_s": round((int(k["a3_ns"]) - root) / 1e9, 4) if k is not None else np.nan, "t_dec_ns": int(t_dec),
              **st, "IDS0": ids0, "IDS0_naiv": ids0n, "IDS1": ids1, "IDS1_grund": grund, "klassenkonflikt": konflikt,
              "e2_entfernt": bool(e2_entfernt and r["root_id"] in e2_entfernt)}
        zeilen.append(z)
    return pd.DataFrame(zeilen)
