#!/usr/bin/env python3
"""Kennzahlen je Zelle (A1-Quelle x A3-Quelle) und Variante, mit festen Nennern.

Nenner (Spezifikation v1):
    entscheidungen        Roots mit A1-Alert (Classifier) bzw. Oracle-Roots der
                          Zielklassen (Oracle)
    sensormeldungen       Zielklassen mit sicherem Anker in den Runs (R), gleich
                          fuer alle Zellen
    exposition_h          Summe der Gueltigkeitsdauer aller Runs der Population
                          (Baseline + Ereignisruns); daneben nur Baselines
Fehlerbilanz je Sensormeldung (disjunkt, Prioritaet in dieser Reihenfolge):
    a1_fehlen > a1_klasse_falsch > a3_fehlt > a3_nur_unknown > a3_ausserhalb_fenster > ok
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .konfig import VARIANTEN

KATEGORIEN = ["richtig", "begruendet", "uebersehen", "uebersehen_durch_enthaltung", "unbegruendet_a1_fehlalarm",
              "unbegruendet_a1_fehlalarm_rueckstellung", "unbegruendet_zustellung_vorhanden", "alarm_bei_nicht_verfuegbarem_pfad",
              "enthaltung_korrekt", "enthaltung_unbegruendet", "enthaltung_bei_a1_fehlalarm", "konsistent_ohne_referenz",
              "a1_fehlen", "folgeereignis_ohne_alert"]


def zusammenfassung(ent: pd.DataFrame, zelle: str, exposition_h: float, baseline_h: float) -> list[dict]:
    aus = []
    for v in VARIANTEN:
        e = ent[ent[v] != "keine_entscheidung"]
        b = ent[f"bewertung_{v}"]
        z = {"zelle": zelle, "variante": v, "roots": len(ent), "entscheidungen": len(e),
             "konsistent": int((e[v] == "konsistent").sum()), "alarm": int((e[v] == "alarm").sum()),
             "nicht_entscheidbar": int((e[v] == "nicht_entscheidbar").sum()),
             **{k: int((b == k).sum()) for k in KATEGORIEN},
             "klassenkonflikt": int((ent["klassenkonflikt"] == "ja").sum()),
             "exposition_h": round(exposition_h, 2), "baseline_h": round(baseline_h, 2)}
        unbegr = z["unbegruendet_a1_fehlalarm"] + z["unbegruendet_a1_fehlalarm_rueckstellung"] + z["unbegruendet_zustellung_vorhanden"]
        z["unbegruendete_alarme"] = unbegr
        z["unbegruendete_alarme_je_h"] = round(unbegr / exposition_h, 3) if exposition_h else np.nan
        bas = ent[ent["aufnahmeart"] == "baseline"] if "aufnahmeart" in ent else ent.iloc[0:0]
        bb = bas[f"bewertung_{v}"] if len(bas) else pd.Series(dtype=object)
        z["unbegruendete_alarme_baseline"] = int(bb.str.startswith("unbegruendet").sum()) if len(bb) else 0
        z["unbegruendete_alarme_baseline_je_h"] = round(z["unbegruendete_alarme_baseline"] / baseline_h, 3) if baseline_h else np.nan
        z["anteil_nicht_entscheidbar"] = round(z["nicht_entscheidbar"] / len(e), 4) if len(e) else np.nan
        aus.append(z)
    return aus


def fehlerbilanz(ent: pd.DataFrame, a1_quelle: pd.DataFrame, a3_eintraege: pd.DataFrame, anker_ok: pd.DataFrame, zelle: str) -> pd.DataFrame:
    """Eine Zeile je Sensormeldung der Zielklassen (R): wie ist sie durch die
    Kette gelaufen? Disjunkte Prioritaet, keine Doppelzaehlung."""
    zeilen = []
    ent_idx = ent.set_index("gt_primaer_id") if "gt_primaer_id" in ent else None
    for _, a in anker_ok.iterrows():
        eid = a["event_id"]
        # nur der Root des Zielereignisses selbst (Rueckstellungen tragen dieselbe gt_primaer_id)
        e = ent[(ent["gt_primaer_id"] == eid) & (ent["a1_alert"]) & ent["gt_typ"].astype(str).str.startswith("ziel")] if ent_idx is not None else ent.iloc[0:0]
        z = {"zelle": zelle, "condition": a["condition"], "run": a["run"], "event_id": eid, "klasse": a["klasse"]}
        if e.empty:
            z |= {"stufe": "a1_fehlen", "a1_klasse": "", "ausgang_IDS0": "", "ausgang_IDS1": ""}
            zeilen.append(z)
            continue
        e = e.iloc[0]
        if e["a1_klasse"] != a["klasse"]:
            stufe = "a1_klasse_falsch"
        elif e["a3_id"] == "":
            # gab es einen Eintrag ausserhalb des Fensters oder gar keinen?
            g = a3_eintraege[(a3_eintraege["condition"] == a["condition"]) & (a3_eintraege["run"] == a["run"])]
            d = (g["a3_ns"].to_numpy(dtype="int64") - int(e["root_ns"])) / 1e9
            stufe = "a3_ausserhalb_fenster" if ((d > -5) & (d < 5)).any() else "a3_fehlt"
        elif e["a3_meldungsart"] == "unknown":
            stufe = "a3_nur_unknown"
        else:
            stufe = "ok"
        z |= {"stufe": stufe, "a1_klasse": e["a1_klasse"], "ausgang_IDS0": e["IDS0"], "ausgang_IDS1": e["IDS1"],
              "bewertung_IDS0": e["bewertung_IDS0"], "bewertung_IDS1": e["bewertung_IDS1"]}
        zeilen.append(z)
    return pd.DataFrame(zeilen)
