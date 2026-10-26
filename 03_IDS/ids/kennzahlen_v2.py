#!/usr/bin/env python3
"""FF2.2: Berichtskennzahlen nach Protokoll v2 (FF2_EVALUATIONSPROTOKOLL.md, Abschnitt 14.2/14.3).

Jede Entscheidung einer Variante (IDS0, IDS0_naiv, IDS1) bekommt genau einen Berichtsbegriff, abgeleitet
nur aus dem Ausgang und den Referenzspalten (ref_sensormeldung, ref_zustellung, ref_pfad, a1_klasse,
gt_klasse). Keine Regel, kein Fenster, keine Schwelle und keine v1-Kategorie wird geaendert.

    Ausgang      Referenz                                                  Berichtsbegriff
    konsistent   Zustellung ja/verspaetet, Sensormeldung ja/unsicher, Klasse = korrekt_konsistent_a1_korrekt
                 Zustellung ja/verspaetet, Sensormeldung ja/unsicher, Klasse != korrekt_konsistent_a1_klasse_falsch
                 Zustellung ja/verspaetet, kein physisches Zielereignis     korrekt_konsistent_a1_fehlalarm_folgemeldung
                 keine Zustellung, Sensormeldung ja/unsicher                uebersehen
                 keine Zustellung, kein Zielereignis                        konsistent_ohne_zustellreferenz (*)
    alarm        kein Zielereignis (nein/restore/induziert)                 fehlalarm_typ1
                 Zielereignis, Zustellung ja/verspaetet                     fehlalarm_typ2
                 Zielereignis, keine Zustellung, Pfad gestoppt              fehlende_korrespondenz_korrekt_pfad_gestoppt
                 Zielereignis, keine Zustellung, sonst                      fehlende_korrespondenz_korrekt
    nicht_entsch. kein Zielereignis                                         ne_bei_a1_fehlalarm
                 Zustellung ja/verspaetet                                   ne_bei_zustellung
                 keine Zustellung, Pfad gestoppt/unzuverlaessig             ne_bei_pfadstoerung (Kosten, Zaehler von K-1)
                 keine Zustellung, Pfad verfuegbar/unbekannt                ne_bei_verfuegbarem_pfad
(*) in 14.2 nicht vorgesehen; getrennt gezaehlt, nicht in der Fehlerrate.
"Zielereignis" = ref_sensormeldung ja oder unsicher (Protokoll 14.2, Typ 1: "kein physisches Zielereignis";
damit zaehlt eine induzierte Erschuetterung auch bei Zustellung als Typ 1, abweichend von v1 -> Spalte
abweichung_v1).

Abdeckung = (konsistent + alarm) / Entscheidungen; Fehlerrate auf entschiedenen Faellen =
(Typ 1 + Typ 2 + uebersehen) / (konsistent + alarm). Wilson-Intervalle nur deskriptiv (Protokoll 9);
Ereignisse eines Runs sind abhaengig. E7 wird nicht als Rate berichtet (Protokoll 14.4).
"""
from __future__ import annotations

import math

import pandas as pd

from .konfig import VARIANTEN

ZIEL = ("ja", "unsicher")
ZUGESTELLT = ("ja", "verspaetet")
BEGRIFFE = ["korrekt_konsistent_a1_korrekt", "korrekt_konsistent_a1_klasse_falsch", "korrekt_konsistent_a1_fehlalarm_folgemeldung",
            "uebersehen", "konsistent_ohne_zustellreferenz", "fehlalarm_typ1", "fehlalarm_typ2",
            "fehlende_korrespondenz_korrekt", "fehlende_korrespondenz_korrekt_pfad_gestoppt",
            "ne_bei_a1_fehlalarm", "ne_bei_zustellung", "ne_bei_pfadstoerung", "ne_bei_verfuegbarem_pfad"]
# Zuordnung zu den v1-Kategorien (ids/referenz.py), zur Pruefung der Vollstaendigkeit
V1 = {"korrekt_konsistent_a1_korrekt": "richtig", "korrekt_konsistent_a1_klasse_falsch": "richtig",
      "korrekt_konsistent_a1_fehlalarm_folgemeldung": "richtig", "uebersehen": "uebersehen",
      "konsistent_ohne_zustellreferenz": "konsistent_ohne_referenz", "fehlalarm_typ2": "unbegruendet_zustellung_vorhanden",
      "fehlende_korrespondenz_korrekt": "begruendet", "fehlende_korrespondenz_korrekt_pfad_gestoppt": "alarm_bei_nicht_verfuegbarem_pfad",
      "ne_bei_zustellung": "enthaltung_unbegruendet", "ne_bei_verfuegbarem_pfad": "uebersehen_durch_enthaltung"}


def begriff(ausgang: str, sm: str, zu: str, pf: str, a1_klasse: str, gt_klasse: str) -> str:
    if ausgang == "keine_entscheidung":
        return "-"
    ziel, zug = sm in ZIEL, zu in ZUGESTELLT
    if ausgang == "konsistent":
        if zug:
            if not ziel:
                return "korrekt_konsistent_a1_fehlalarm_folgemeldung"
            return "korrekt_konsistent_a1_korrekt" if a1_klasse == gt_klasse else "korrekt_konsistent_a1_klasse_falsch"
        return "uebersehen" if ziel else "konsistent_ohne_zustellreferenz"
    if ausgang == "alarm":
        if not ziel:
            return "fehlalarm_typ1"
        if zug:
            return "fehlalarm_typ2"
        return "fehlende_korrespondenz_korrekt_pfad_gestoppt" if pf == "gestoppt" else "fehlende_korrespondenz_korrekt"
    if not ziel:
        return "ne_bei_a1_fehlalarm"
    if zug:
        return "ne_bei_zustellung"
    return "ne_bei_pfadstoerung" if pf in ("gestoppt", "unzuverlaessig") else "ne_bei_verfuegbarem_pfad"


def abweichung_v1(b: str, kategorie_v1: str) -> bool:
    """True, wenn der Berichtsbegriff nicht aus der v1-Kategorie folgt. Gewollt verschieden (Protokoll 14.2) sind
    nur: Typ 1 bei induzierter Erschuetterung mit Zustellung (v1: Zustellung vorhanden) -> True, und Enthaltung
    bei A1-Fehlalarm mit gestoertem Pfad (v1: enthaltung_korrekt) -> zulaessig, False."""
    if b == "-":
        return False
    if b == "fehlalarm_typ1":
        return kategorie_v1 not in ("unbegruendet_a1_fehlalarm", "unbegruendet_a1_fehlalarm_rueckstellung")
    if b == "ne_bei_a1_fehlalarm":
        return kategorie_v1 not in ("enthaltung_bei_a1_fehlalarm", "enthaltung_korrekt")
    if b == "ne_bei_pfadstoerung":
        return kategorie_v1 != "enthaltung_korrekt"
    return V1[b] != kategorie_v1


def begriffe(ent: pd.DataFrame) -> pd.DataFrame:
    """Haengt je Variante v die Spalten begriff_v und abweichung_v1_v an."""
    e = ent.copy()
    for v in VARIANTEN:
        e[f"begriff_{v}"] = [begriff(str(a), str(s), str(z), str(p), str(k), str(g)) for a, s, z, p, k, g in
                             zip(e[v], e["ref_sensormeldung"], e["ref_zustellung"], e["ref_pfad"], e["a1_klasse"], e["gt_klasse"])]
        e[f"abweichung_v1_{v}"] = [abweichung_v1(b, str(k)) for b, k in zip(e[f"begriff_{v}"], e[f"bewertung_{v}"])]
    return e


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (math.nan, math.nan)
    p = k / n
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    return (round(c - m, 4), round(c + m, 4))


def kennzahlen(e: pd.DataFrame, zelle: str, exposition_h: float | None = None, baseline_h: float | None = None,
               raten: bool = True) -> list[dict]:
    """Eine Zeile je Variante. e: Ausgabe von begriffe() fuer eine Zelle."""
    zeilen = []
    for v in VARIANTEN:
        d = e[e[v] != "keine_entscheidung"]
        b = d[f"begriff_{v}"]
        z = {"zelle": zelle, "variante": v, "entscheidungen": len(d), "konsistent": int((d[v] == "konsistent").sum()),
             "alarm": int((d[v] == "alarm").sum()), "nicht_entscheidbar": int((d[v] == "nicht_entscheidbar").sum()),
             **{k: int((b == k).sum()) for k in BEGRIFFE}}
        z["korrekt_konsistent"] = z["korrekt_konsistent_a1_korrekt"] + z["korrekt_konsistent_a1_klasse_falsch"] + z["korrekt_konsistent_a1_fehlalarm_folgemeldung"]
        z["fehlende_korrespondenz_korrekt_gesamt"] = z["fehlende_korrespondenz_korrekt"] + z["fehlende_korrespondenz_korrekt_pfad_gestoppt"]
        z["fehlalarme"] = z["fehlalarm_typ1"] + z["fehlalarm_typ2"]
        z["fehler_entschieden"] = z["fehlalarme"] + z["uebersehen"]
        z["abweichung_v1"] = int(d[f"abweichung_v1_{v}"].sum())
        entsch = z["konsistent"] + z["alarm"]
        if raten:
            z["abdeckung"] = round(entsch / len(d), 4) if len(d) else math.nan
            z["fehlerrate_entschieden"] = round(z["fehler_entschieden"] / entsch, 4) if entsch else math.nan
            z["fehlerrate_wilson_unten"], z["fehlerrate_wilson_oben"] = wilson(z["fehler_entschieden"], entsch)
            if exposition_h:
                z["fehlalarme_je_h"] = round(z["fehlalarme"] / exposition_h, 3)
            if "aufnahmeart" in d and baseline_h:
                bas = d[d["aufnahmeart"] == "baseline"][f"begriff_{v}"]
                z["fehlalarme_baseline"] = int(bas.isin(["fehlalarm_typ1", "fehlalarm_typ2"]).sum())
                z["fehlalarme_baseline_je_h"] = round(z["fehlalarme_baseline"] / baseline_h, 3)
            je_run = d.assign(f=b.isin(["fehlalarm_typ1", "fehlalarm_typ2"])).groupby(["condition", "run"])["f"].sum()
            z["runs"] = int(e.groupby(["condition", "run"]).ngroups)
            z["runs_mit_fehlalarm"] = int((je_run > 0).sum())
            z["fehlalarme_max_je_run"] = int(je_run.max()) if len(je_run) else 0
        zeilen.append(z)
    return zeilen


def belegstufe(r: pd.Series) -> str:
    """Protokoll v2, 14.4 (nur E7)."""
    if not bool(r.get("log_verlaesslich", True)):
        return "unbelegt"
    if bool(r.get("nichtzustellung_bestaetigt", False)):
        return "rand" if bool(r.get("phasenrand", False)) else "streng"
    return "-"
