#!/usr/bin/env python3
"""Bewertung jeder IDS-Entscheidung gegen die echten Referenzen (Schicht R).

Je Entscheidung werden drei Referenzgroessen bestimmt, unabhaengig von den
IDS-Eingaben und -Indikatoren (Nichtzirkularitaet):
    sensormeldung   ja        Root entspricht einer Sensormeldung einer Zielklasse
                              mit sicherem Anker (gt_typ 'ziel:*')
                    restore   Root ist eine Rueckstellung (folge_restore)
                    unsicher  Zielklasse, Anker zeitunsicher
                    nein      kein Statuswechsel (2-h-Bericht, Statusreport ohne
                              Wechsel = 'ohne_referenz')
    zustellung      ja        Klartext-Zustellung eines Sensordienstes an den
                              Client in [root - 0,5; root + 1,5] s
                    verspaetet  erst in (root + 1,5; root + 60] s
                    nein      keine in [-0,5; +60] s
    pfad            verfuegbar     Client-Log: Zyklus ohne Fehlerantwort in den
                                   40 s vor t_dec
                    unzuverlaessig Zyklen vorhanden, aber Fehlerantworten in den 40 s
                    gestoppt       kein Zyklus in den 40 s vor t_dec
                    unbekannt      kein Client-Log fuer den Run
Bewertungskategorien folgen der Matrix D.3 (FF2_KRITISCHE_GEGENPRUEFUNG…):
    konsistent  & zustellung ja                      -> richtig
    konsistent  & zustellung nein & sensormeldung ja -> uebersehen            (nur E7/E2)
    alarm       & sensormeldung nein                 -> unbegruendet_a1_fehlalarm
    alarm       & sensormeldung restore              -> unbegruendet_a1_fehlalarm (Rueckstellung gemeldet)
    alarm       & zustellung ja                      -> unbegruendet_zustellung_vorhanden (Zuordnung/Nutzlast/Detektor)
    alarm       & zustellung nein & pfad gestoppt    -> alarm_bei_nicht_verfuegbarem_pfad
    alarm       & zustellung nein & pfad sonst       -> begruendet
    nicht_entscheidbar & pfad gestoppt|unzuverlaessig & zustellung nein -> enthaltung_korrekt
    nicht_entscheidbar & zustellung nein & sensormeldung ja & pfad verfuegbar -> uebersehen_durch_enthaltung
    nicht_entscheidbar & sonst                       -> enthaltung_unbegruendet
    keine_entscheidung (Root ohne Alert, Oracle: Folge/Restore; Classifier: unterdrueckt) -> a1_fehlen bzw. folgeereignis
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .konfig import CLIENTLOG_VERFUEGBAR_NS, FENSTER_NACH_NS, FENSTER_VOR_NS, ZUSTELL_NACHLAUF_NS


def _sensormeldung(gt_typ: str) -> str:
    if gt_typ.startswith("ziel:"):
        return "ja"
    if gt_typ.startswith("ziel_unsicher"):
        return "unsicher"
    if gt_typ in ("folge_restore", "folge_induziert"):
        return gt_typ.replace("folge_", "")
    return "nein"


def _zustellung(api_ns: np.ndarray, root: int) -> str:
    im = api_ns[(api_ns >= root - FENSTER_VOR_NS) & (api_ns <= root + FENSTER_NACH_NS)]
    if len(im):
        return "ja"
    sp = api_ns[(api_ns > root + FENSTER_NACH_NS) & (api_ns <= root + ZUSTELL_NACHLAUF_NS)]
    return "verspaetet" if len(sp) else "nein"


def _pfad(zyk: pd.DataFrame | None, t_dec: int) -> str:
    if zyk is None or zyk.empty:
        return "unbekannt"
    g = zyk[(zyk["t_ns"] <= t_dec) & (zyk["t_ns"] > t_dec - CLIENTLOG_VERFUEGBAR_NS)]
    if g.empty:
        return "gestoppt"
    return "unzuverlaessig" if g["fehlerantwort"].any() else "verfuegbar"


def kategorie(ausgang: str, sm: str, zu: str, pf: str) -> str:
    if ausgang == "keine_entscheidung":
        return "a1_fehlen" if sm in ("ja", "unsicher") else "folgeereignis_ohne_alert"
    if ausgang == "konsistent":
        return "richtig" if zu in ("ja", "verspaetet") else ("uebersehen" if sm == "ja" else "konsistent_ohne_referenz")
    if ausgang == "alarm":
        if sm == "nein":
            return "unbegruendet_a1_fehlalarm"
        if sm == "restore":
            return "unbegruendet_a1_fehlalarm_rueckstellung"
        if zu in ("ja", "verspaetet"):
            return "unbegruendet_zustellung_vorhanden"
        if pf == "gestoppt":
            return "alarm_bei_nicht_verfuegbarem_pfad"
        return "begruendet" if sm in ("ja", "unsicher") else "unbegruendet_a1_fehlalarm"
    # nicht_entscheidbar
    if zu in ("ja", "verspaetet"):
        return "enthaltung_unbegruendet"
    if pf in ("gestoppt", "unzuverlaessig"):
        return "enthaltung_korrekt"
    return "uebersehen_durch_enthaltung" if sm in ("ja", "unsicher") else "enthaltung_bei_a1_fehlalarm"


def bewerte(ent: pd.DataFrame, api: pd.DataFrame, zyklen: pd.DataFrame) -> pd.DataFrame:
    """ent: Entscheidungen eines Runs (alle Varianten als Spalten)."""
    if ent.empty:
        return ent
    c, run = ent["condition"].iloc[0], ent["run"].iloc[0]
    api_ns = api[(api["condition"] == c) & (api["run"] == run)]["a3_ns"].to_numpy(dtype="int64")
    zyk = zyklen[(zyklen["condition"] == c) & (zyklen["run"] == run)]
    ent = ent.copy()
    ent["ref_sensormeldung"] = [_sensormeldung(str(g)) for g in ent["gt_typ"]]
    ent["ref_zustellung"] = [_zustellung(api_ns, int(r)) for r in ent["root_ns"]]
    ent["ref_pfad"] = [_pfad(zyk, int(t)) for t in ent["t_dec_ns"]]
    for v in ("IDS0", "IDS0_naiv", "IDS1"):
        ent[f"bewertung_{v}"] = [kategorie(a, s, z, p) for a, s, z, p in
                                 zip(ent[v], ent["ref_sensormeldung"], ent["ref_zustellung"], ent["ref_pfad"])]
    return ent
