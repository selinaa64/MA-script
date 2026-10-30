#!/usr/bin/env python3
"""FF1: Wirkung der Blockpausen-Sensitivitaet (R-5) auf Bloecke, Kandidaten und Zuordnungen (27.10.2026).

Die Faltenstabilitaet (ff1_faltenstabilitaet.py, R-5) zeigt, dass die gelernte TCP-Blockpause von den
Parametern des Histogramms abhaengt (Kanten je Dekade 3/4/5, Talanteil 0,05/0,1/0,2 %). Ihre bisherige
"Wirkung" zaehlt nur Paketabstaende PORTWEIT zwischen kleinster und groesster gelernter Pause (15 217 auf
tcp_443, 7 auf tcp_8444). Das ist eine Zahl von Abstaenden, keine Zahl geaenderter Bloecke, Kandidaten oder
Zuordnungen. Dieses Skript rechnet die Wirkung durch: je Parameterpaar wird der Bezug auf den 13 Baselines
NEU GELERNT (U1-Einordnen, S3, Z3, E2, T, KR wie in analyze_baseline.main) und auf den 30 Entwicklungs-
Ereignisruns NUR ANGEWENDET (U1-Einordnen, S, A, Z3, E2, KR, F wie in analyze_events.main). Weggelassen
sind nur Schritte, deren Ergebnis keiner der gebrauchten Schritte liest (U1-Inventar/Zeitverlauf/
Auffaelligkeiten, Z2, Z4, E3, K1, F2, P, N, V; nachgeprueft an den Zugriffen auf Aufnahme.* und ANKER).

Je Variante und Dienst (tcp_443, tcp_8444), getrennt fuer Baselines und Ereignisruns, gegenueber dem
eingefrorenen Stand (pipeline_output/analysis_new/): gelernte Blockpause, Zahl der Bloecke, neue und
fehlende Blockgrenzen (Menge (condition, run, dienst, verbindung, von_ns)), Bloecke mit robuster Klasse
'neu ...', Kandidaten je Generator und hinzugekommene/weggefallene Kandidatenzeitpunkte, Baseline-
Kandidatenrate (beide Umfaenge), A3-Paarung je Run (1:1-Pruefung aus f_folgeverkehr; ein Fehlschlag ist
hier ein Befund, kein Abbruch), A3-Koinzidenz (|a3_ref_versatz_s| <= 0,5 s, eingefroren 225 von 228),
a3_naechster_richtig, A2-Koinzidenz in C/D (eigener Kandidat, |a2_versatz_s| <= 0,5 s, eingefroren 130 von
153) und in A/B (0 von 231), Nutzlastklassen A3 je event_class.

Selbsttest: das eingefrorene Paar (4 Kanten je Dekade, 0,1 %) laeuft zuerst; sein Bezug muss
baseline_bezug.json exakt entsprechen, und Bloecke, Kandidatenzeitpunkte und Folgeverkehr muessen den
eingefrorenen Dateien inhaltlich gleichen. Sonst Abbruch.

Keine eingefrorene Datei wird veraendert: alle Kern-Ausgaben gehen ueber analyse_kern.setze_ausgabe in ein
Arbeitsverzeichnis, das am Ende geloescht wird; Modul-Konstanten (TAL_KANTEN, TAL_ANTEIL, BEZUG, GELERNT,
ANKER, BEOBACHTUNGEN, BEOBACHTUNGEN_CSV, drucke_folgeverkehr) werden nur im laufenden Prozess gesetzt und
danach zurueckgesetzt. Problem-B-Kandidaten, Fenster und Modelle werden NICHT neu gerechnet: die Wirkung
endet auf der Analyseebene (analysis_new).

Ausgaben unter pipeline_output/evaluation/ff1/:
    ff1_blockpause_wirkung.csv           eine Zeile je Variante x Dienst x Ebene x Kennzahl (Langformat)
    ff1_blockpause_wirkung_paarung.csv   A3-Paarungsbilanz je Variante und Run mit lokalem Client
    ff1_blockpause_wirkung_nutzlast.csv  Verteilung a3_ref_nutzlast_vom je Variante und event_class
Aufruf aus 02_BL_events/:  python ff1_auswertung/ff1_blockpause_wirkung.py
"""
from __future__ import annotations

import contextlib
import io
import json
import re
import shutil
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ff1_gemeinsam import AUS_DIR, NICHT_ENTWICKLUNG, schreibe  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "NEW_analysis_captures"))
import analyse_kern as kern  # noqa: E402
import analyze_baseline as ab  # noqa: E402
import analyze_events as ae  # noqa: E402
from utils.configs import ANALYSIS_NEW_DIR  # noqa: E402

BASELINE_DIR = ANALYSIS_NEW_DIR / "baseline"
EVENTS_DIR = ANALYSIS_NEW_DIR / "events"
BEZUG_JSON = BASELINE_DIR / "baseline_bezug.json"
EINGEFROREN = {
    "bezug": BEZUG_JSON,
    "baseline_bloecke": BASELINE_DIR / "baseline_eth_bloecke.csv",
    "baseline_kandidaten": BASELINE_DIR / "baseline_kandidaten.csv",
    "baseline_zeitpunkte": BASELINE_DIR / "baseline_kandidaten_zeitpunkte.csv",
    "events_bloecke": EVENTS_DIR / "events_eth_bloecke.csv",
    "events_zeitpunkte": EVENTS_DIR / "events_kandidaten_zeitpunkte.csv",
    "events_folgeverkehr": EVENTS_DIR / "events_folgeverkehr.csv",
}
WIRKUNG_CSV = AUS_DIR / "ff1_blockpause_wirkung.csv"
PAARUNG_CSV = AUS_DIR / "ff1_blockpause_wirkung_paarung.csv"
NUTZLAST_CSV = AUS_DIR / "ff1_blockpause_wirkung_nutzlast.csv"
ARBEIT = AUS_DIR / "arbeit_blockpause"
VARIANTEN = [(4, 0.001)] + [(k, t) for k in (3, 4, 5) for t in (0.0005, 0.001, 0.002) if (k, t) != (4, 0.001)]
EINGEFRORENES_PAAR = (4, 0.001)
DIENSTE = ("tcp_443", "tcp_8444")
GENERATOR_DIENST = {"cloud_block": "tcp_443", "lp_zyklus": "tcp_8444", "zigbee_laenge": "zigbee"}
TOL = kern.KOPPLUNG_TOLERANZ_S
BLOCK_SCHLUESSEL = ["condition", "run", "dienst", "verbindung", "von_ns"]
KAND_SCHLUESSEL = ["condition", "run", "generator", "von_ns"]
F_VERGLEICH = ["event_id", "anchor_status", "a3_sicht_vorhanden", "a3_versatz_s", "a3_eigener", "a3_nutzlast_vom",
               "a2_sicht_vorhanden", "a2_versatz_s", "a2_eigener", "a2_nutzlast_vom", "a3_ref_versatz_s",
               "a3_ref_nutzlast_vom", "a3_naechster_richtig"]


def still(f, *a):
    with contextlib.redirect_stdout(io.StringIO()):
        return f(*a)


def aufraeumen(pfad: Path) -> None:
    """Arbeitsverzeichnis loeschen. OneDrive haelt den Ordner nach dem Loeschen der Dateien kurz offen
    (PermissionError auf dem leeren Ordner); deshalb mehrere Versuche, und am Ende bleibt hoechstens ein
    leerer Ordner stehen."""
    for _ in range(10):
        shutil.rmtree(pfad, ignore_errors=True)
        if not pfad.exists():
            return
        time.sleep(1)


def variante_name(je_dekade: int, anteil: float) -> str:
    return f"{je_dekade} je Dekade, {anteil * 100:g} %"


# ----------------------------------------------------------------------------- Rohdaten einmal lesen
def lade_roh() -> tuple[list[kern.Aufnahme], list[kern.Aufnahme]]:
    """Baselines und Ereignisruns einmal von der Platte; je Variante werden daraus frische Objekte
    mit Kopien der unveraenderten Rohtabellen gebaut (keine Spalte einer vorigen Variante bleibt uebrig)."""
    b = still(ab.lade_baselines)
    e = still(ae.lade_ereignisse)
    assert len(b) == 13, f"{len(b)} Baselines statt 13"
    assert len(e) == 30, f"{len(e)} Ereignisruns statt 30"
    assert not {x.condition for x in e} & set(NICHT_ENTWICKLUNG)
    fehler = ab.pruefe(b) + ae.pruefe(e)
    if fehler:
        raise ValueError("Eingabe verletzt Annahmen: " + "; ".join(fehler))
    return b, e


def frisch(roh: list[kern.Aufnahme]) -> list[kern.Aufnahme]:
    return [kern.Aufnahme(condition=a.condition, run=a.run, konfiguration=a.konfiguration, rolle=a.rolle,
                          valid_from_ns=a.valid_from_ns, valid_to_ns=a.valid_to_ns,
                          zigbee=a.zigbee.copy(deep=True), eth=a.eth.copy(deep=True)) for a in roh]


def einordnen(aufnahmen: list[kern.Aufnahme]) -> None:
    """U1, nur das Einordnen (wie u1_ueberblick -> u1_zigbee_inventar/u1_eth_inventar es tun)."""
    rueck: dict[str, set[str]] = {}
    for a in aufnahmen:
        for k, e in kern.lerne_kurzadressen(a.zigbee).items():
            rueck.setdefault(k, set()).update(e)
    for a in aufnahmen:
        a.befunde += kern.u1_zigbee_einordnen(a, rueck)
        a.befunde += kern.u1_eth_einordnen(a)


# ----------------------------------------------------------------------------- A2 ohne Referenz (Rueckfall)
def a2_naechster(a: kern.Aufnahme) -> list[dict]:
    """Die Spalten der Sicht A2 aus f_folgeverkehr fuer einen Run, dessen A3-Paarung nicht 1:1 aufgeht.
    f_folgeverkehr bricht dort vor der Zeile ab; die A2-Zuordnung (naechster cloud_block-Kandidat in
    F_SUCHE_NS) haengt nicht an der Paarung und wird hier mit derselben Regel nachgerechnet."""
    alle = ae.ANKER[a.name]
    anker = alle[alle["anker_ns"] != ""]
    anker_zeiten = anker["anker_ns"].to_numpy(dtype="int64")
    kand = a.kandidaten[a.kandidaten["generator"] == "cloud_block"]
    bloecke = a.bloecke[a.bloecke["dienst"] == "tcp_443"].drop_duplicates("von_ns").set_index("von_ns")
    t = kand["von_ns"].to_numpy(dtype="int64")
    hat_lp = bool((a.eth["dienst"] == "tcp_8444").any())
    zeilen = []
    for r in anker.itertuples(index=False):
        t0 = int(r.anker_ns)
        z = {"condition": a.condition, "run": a.run, "konfiguration": a.konfiguration, "event_id": r.event_id,
             "event_class": r.event_class, "event_role": r.event_role, "ereignisart": r.ereignisart,
             "anchor_status": r.anchor_status}
        z |= dict.fromkeys([f"a3_{x}" for x in ("versatz_s", "eigener", "klasse", "nutzlast_vom", "nutzlast_zum")], "")
        z["a3_sicht_vorhanden"] = hat_lp
        z |= dict.fromkeys([f"a2_{x}" for x in ("versatz_s", "eigener", "klasse", "nutzlast_vom", "nutzlast_zum")], "")
        z["a2_sicht_vorhanden"] = True
        if len(t):
            i = int(np.abs(t - t0).argmin())
            if abs(int(t[i]) - t0) <= ae.F_SUCHE_NS:
                block = bloecke.loc[int(t[i])]
                z |= {"a2_versatz_s": round((int(t[i]) - t0) / 1e9, 4),
                      "a2_eigener": bool(np.abs(anker_zeiten - t[i]).min() == abs(int(t[i]) - t0)),
                      "a2_klasse": block["klasse_robust"], "a2_nutzlast_vom": int(block["nutzlast_vom_controller"]),
                      "a2_nutzlast_zum": int(block["nutzlast_zum_controller"])}
        z |= dict.fromkeys(["a3_ref_versatz_s", "a3_ref_nutzlast_vom", "a3_ref_klasse", "a3_ref_folge",
                            "a3_ref_minus_api_s", "a3_naechster_richtig"], "")
        zeilen.append(z)
    return zeilen


# ----------------------------------------------------------------------------- eine Variante
def laufe_variante(je_dekade: int, anteil: float, roh_b: list, roh_e: list) -> dict:
    """Bezug mit diesem Parameterpaar auf den Baselines lernen, dann auf die Ereignisruns anwenden.
    Setzt die Modul-Konstanten nur fuer die Dauer des Aufrufs; der Aufrufer stellt sie wieder her."""
    kern.TAL_KANTEN = 10.0 ** np.arange(-4, 3.01, 1 / je_dekade)
    kern.TAL_ANTEIL = anteil
    kern.BEZUG = None
    kern.GELERNT.clear()
    ae.ANKER.clear()
    ae.BEOBACHTUNGEN.clear()
    aus: dict = {}

    # --- Baselines: lernen ---
    kern.setze_ausgabe(ARBEIT, "bl_")
    b = frisch(roh_b)
    still(einordnen, b)
    still(ab.s3_sonderintervalle, b)
    still(kern.z3_laengen, b)
    still(kern.e2_blockstruktur, b)
    still(kern.t_taktkatalog, b)
    kr_b = still(kern.kr_kandidatenrate, b)
    bezug = {f: kern.GELERNT[f] for f in kern.BEZUG_FELDER}
    bezug["parameter"] = kern.bezug_parameter()
    bezug["blockpause_tal"] = kern.GELERNT["blockpause_tal"]
    aus["bezug"] = json.loads(json.dumps(bezug))          # wie aus der Datei gelesen (Listen statt Tupel)
    aus["baseline_bloecke"] = pd.concat([a.bloecke.assign(condition=a.condition, run=a.run) for a in b], ignore_index=True)
    aus["baseline_kandidaten"] = pd.concat([a.kandidaten.assign(condition=a.condition, run=a.run) for a in b], ignore_index=True)
    aus["baseline_kr"] = pd.DataFrame(kr_b)
    aus["baseline_dateien"] = {"bloecke": kern.ETH_BLOECKE_CSV, "zeitpunkte": kern.KANDIDATEN_ZEITPUNKTE_CSV}
    del b

    # --- Ereignisruns: anwenden ---
    kern.BEZUG = aus["bezug"]
    kern.GELERNT.clear()
    kern.setze_ausgabe(ARBEIT, "ev_")
    e = frisch(roh_e)
    still(einordnen, e)
    still(ae.s_stoerintervalle, e)
    still(ae.a_ankertabelle, e)
    still(kern.z3_laengen, e)
    still(kern.e2_blockstruktur, e)
    still(kern.kr_kandidatenrate, e)
    f_zeilen, paarung, fehlgeschlagen = [], [], {}
    for a in e:                                   # F ist je Run unabhaengig; so bleibt ein Fehlschlag auf den Run beschraenkt
        gesammelt: list[dict] = []
        ae.drucke_folgeverkehr = lambda z, fr, p, q, _g=gesammelt: _g.extend(p)
        try:
            f_zeilen += still(ae.f_folgeverkehr, [a])
            paarung += gesammelt
        except ValueError as ex:
            m = re.search(r"Kandidaten auf A3 \((\d+)\) und API-Meldungen \((\d+)\) .* \((\d+) Paare\)", str(ex))
            if m is None:
                raise
            n_k, n_api, n_p = (int(x) for x in m.groups())
            paarung.append({"aufnahme": a.name, "kandidaten": n_k, "api": n_api, "gepaart": n_p})
            fehlgeschlagen[a.name] = str(ex)
            f_zeilen += a2_naechster(a)
    kern.schreibe_csv(ARBEIT / "ev_folgeverkehr.csv", f_zeilen)
    aus["events_bloecke"] = pd.concat([a.bloecke.assign(condition=a.condition, run=a.run) for a in e], ignore_index=True)
    aus["events_kandidaten"] = pd.concat([a.kandidaten.assign(condition=a.condition, run=a.run) for a in e], ignore_index=True)
    aus["events_f"] = pd.DataFrame(f_zeilen)
    aus["paarung"] = paarung
    aus["fehlgeschlagen"] = fehlgeschlagen
    aus["events_dateien"] = {"bloecke": kern.ETH_BLOECKE_CSV, "zeitpunkte": kern.KANDIDATEN_ZEITPUNKTE_CSV,
                             "folgeverkehr": ARBEIT / "ev_folgeverkehr.csv"}
    return aus


# ----------------------------------------------------------------------------- Selbsttest am eingefrorenen Paar
def lies(pfad: Path) -> pd.DataFrame:
    return pd.read_csv(pfad, dtype=str, keep_default_na=False)


def gleich(a: pd.DataFrame, b: pd.DataFrame, schluessel: list[str], spalten: list[str], name: str) -> None:
    a = a[spalten].astype(str).sort_values(schluessel, kind="stable").reset_index(drop=True)
    b = b[spalten].astype(str).sort_values(schluessel, kind="stable").reset_index(drop=True)
    if len(a) != len(b):
        raise ValueError(f"Selbsttest {name}: {len(a)} Zeilen in der Variante, {len(b)} eingefroren")
    ungleich = (a != b).any(axis=1)
    if ungleich.any():
        i = int(np.flatnonzero(ungleich)[0])
        raise ValueError(f"Selbsttest {name}: {int(ungleich.sum())} Zeilen weichen ab, erste:\n"
                          f"   Variante:    {a.iloc[i].to_dict()}\n   eingefroren: {b.iloc[i].to_dict()}")


def selbsttest(v: dict) -> None:
    ref = json.loads(BEZUG_JSON.read_text(encoding="utf-8"))
    bz = v["bezug"]
    for d, w in ref["blockpause_s"].items():
        if not (w is None and bz["blockpause_s"][d] is None) and not np.isclose(w, bz["blockpause_s"][d], atol=1e-9, rtol=0):
            raise ValueError(f"Selbsttest Bezug: blockpause_s[{d}] {bz['blockpause_s'][d]} statt {w}")
    for feld in ("klassen_vertreter", "wiederkehrende_klassen", "leerlauf_zyklus"):
        if bz[feld] != ref[feld]:
            raise ValueError(f"Selbsttest Bezug: {feld} weicht vom eingefrorenen Bezug ab")
    if bz["parameter"] != ref["parameter"]:
        raise ValueError("Selbsttest Bezug: parameter weicht ab")
    if v["fehlgeschlagen"]:
        raise ValueError(f"Selbsttest: A3-Paarung schlaegt beim eingefrorenen Paar fehl: {v['fehlgeschlagen']}")
    bl_spalten = BLOCK_SCHLUESSEL + ["klasse", "klasse_robust", "nutzlast_vom_controller", "nutzlast_zum_controller",
                                     "angeschnitten", "nur_wiederholung", "takt_verbindung", "im_sonderintervall"]
    gleich(lies(v["baseline_dateien"]["bloecke"]), lies(EINGEFROREN["baseline_bloecke"]), BLOCK_SCHLUESSEL, bl_spalten, "baseline_eth_bloecke")
    gleich(lies(v["events_dateien"]["bloecke"]), lies(EINGEFROREN["events_bloecke"]), BLOCK_SCHLUESSEL, bl_spalten, "events_eth_bloecke")
    kd_spalten = KAND_SCHLUESSEL + ["beschreibung", "sonderintervall"]
    gleich(lies(v["baseline_dateien"]["zeitpunkte"]), lies(EINGEFROREN["baseline_zeitpunkte"]), KAND_SCHLUESSEL, kd_spalten, "baseline_kandidaten_zeitpunkte")
    gleich(lies(v["events_dateien"]["zeitpunkte"]), lies(EINGEFROREN["events_zeitpunkte"]), KAND_SCHLUESSEL, kd_spalten, "events_kandidaten_zeitpunkte")
    gleich(lies(v["events_dateien"]["folgeverkehr"]), lies(EINGEFROREN["events_folgeverkehr"]), ["event_id"], F_VERGLEICH, "events_folgeverkehr")
    kr = lies(EINGEFROREN["baseline_kandidaten"])
    kr_v = v["baseline_kr"].astype(str)
    gleich(kr_v, kr, ["condition", "run", "umfang", "generator"], ["condition", "run", "umfang", "generator", "kandidaten", "dauer_s"],
           "baseline_kandidaten")


# ----------------------------------------------------------------------------- Kennzahlen
def eingefrorener_stand() -> dict:
    ref = json.loads(BEZUG_JSON.read_text(encoding="utf-8"))
    return {"bezug": ref,
            "baseline_bloecke": lies(EINGEFROREN["baseline_bloecke"]),
            "events_bloecke": lies(EINGEFROREN["events_bloecke"]),
            "baseline_kandidaten": lies(EINGEFROREN["baseline_zeitpunkte"]),
            "events_kandidaten": lies(EINGEFROREN["events_zeitpunkte"]),
            "baseline_kr": lies(EINGEFROREN["baseline_kandidaten"]),
            "events_f": lies(EINGEFROREN["events_folgeverkehr"])}


def block_menge(bl: pd.DataFrame, dienst: str) -> set[tuple]:
    x = bl[bl["dienst"] == dienst]
    return set(zip(x["condition"], x["run"], x["dienst"], x["verbindung"].astype(str), x["von_ns"].astype(str)))


def kand_menge(k: pd.DataFrame, generator: str) -> set[tuple]:
    x = k[k["generator"] == generator]
    return set(zip(x["condition"], x["run"], x["generator"], x["von_ns"].astype(str)))


def f_kennzahlen(f: pd.DataFrame) -> dict:
    """Koinzidenzen und Nutzlasten aus einer Folgeverkehr-Tabelle (Spalten als Text oder Wert)."""
    f = f.astype(str)
    ok = f[f["anchor_status"] == "ok"]
    a3 = ok[ok["a3_sicht_vorhanden"] == "True"]
    v3 = pd.to_numeric(a3["a3_ref_versatz_s"], errors="coerce")
    cd = ok[ok["konfiguration"].isin(["C", "D"])]
    abk = ok[ok["konfiguration"].isin(["A", "B"])]
    v_cd = pd.to_numeric(cd["a2_versatz_s"], errors="coerce")
    v_ab = pd.to_numeric(abk["a2_versatz_s"], errors="coerce")
    nutz = a3[a3["a3_ref_nutzlast_vom"] != ""]
    return {"a3_anker_ok_mit_sicht": len(a3),
            "a3_anker_mit_referenzblock": int(v3.notna().sum()),
            f"a3_koinzidenz_{TOL:g}s": int((v3.abs() <= TOL + 1e-9).sum()),
            "a3_naechster_richtig": int((a3["a3_naechster_richtig"] == "True").sum()),
            "a3_naechster_falsch": int((a3["a3_naechster_richtig"] == "False").sum()),
            "a2_anker_ok_cd": len(cd),
            f"a2_koinzidenz_cd_eigener_{TOL:g}s": int(((v_cd.abs() <= TOL + 1e-9) & (cd["a2_eigener"] == "True")).sum()),
            "a2_anker_ok_ab": len(abk),
            f"a2_koinzidenz_ab_eigener_{TOL:g}s": int(((v_ab.abs() <= TOL + 1e-9) & (abk["a2_eigener"] == "True")).sum()),
            "_nutzlast": nutz.groupby(["event_class", "a3_ref_nutzlast_vom"]).size(),
            "_a3_je_anker": dict(zip(a3["event_id"], a3["a3_ref_nutzlast_vom"])),
            "_a3_versatz_je_anker": dict(zip(a3["event_id"], a3["a3_ref_versatz_s"])),
            "_a2_je_anker": dict(zip(cd["event_id"], zip(cd["a2_versatz_s"], cd["a2_nutzlast_vom"], cd["a2_eigener"])))}


def kennzahlen(je_dekade: int, anteil: float, v: dict, ref: dict) -> tuple[list[dict], list[dict], list[dict]]:
    kopf = {"variante": variante_name(je_dekade, anteil), "kanten_je_dekade": je_dekade, "talanteil": anteil}
    zeilen, nutz_zeilen = [], []

    def merke(dienst: str, ebene: str, kennzahl: str, ein, wert, anmerkung: str = "") -> None:
        diff = "" if ein == "" or wert == "" or ein is None or wert is None else round(float(wert) - float(ein), 6)
        zeilen.append(kopf | {"dienst": dienst, "ebene": ebene, "kennzahl": kennzahl, "eingefroren": ein,
                              "variante_wert": wert, "differenz": diff, "anmerkung": anmerkung})

    # Blockpause (je Dienst, Bezug) und Bloecke je Ebene
    for d in DIENSTE:
        p_ref, p_var = ref["bezug"]["blockpause_s"].get(d), v["bezug"]["blockpause_s"].get(d)
        merke(d, "bezug", "blockpause_s", "" if p_ref is None else round(p_ref, 6), "" if p_var is None else round(p_var, 6),
              v["bezug"]["blockpause_tal"][d])
        for ebene, bl_v, bl_r in (("baseline", v["baseline_bloecke"], ref["baseline_bloecke"]),
                                  ("ereignis", v["events_bloecke"], ref["events_bloecke"])):
            mv, mr = block_menge(bl_v, d), block_menge(bl_r, d)
            merke(d, ebene, "bloecke", len(mr), len(mv))
            merke(d, ebene, "blockgrenzen_neu", 0, len(mv - mr), "Bloecke (condition, run, dienst, verbindung, von_ns), die eingefroren nicht beginnen")
            merke(d, ebene, "blockgrenzen_fehlend", 0, len(mr - mv), "eingefrorene Blockbeginne, die in der Variante fehlen")
            runs_geaendert = len({(x[0], x[1]) for x in (mv ^ mr)})
            merke(d, ebene, "runs_mit_geaenderten_blockgrenzen", 0, runs_geaendert)
            n_neu_v = int(bl_v.loc[bl_v["dienst"] == d, "klasse_robust"].astype(str).str.startswith("neu ").sum())
            n_neu_r = int(bl_r.loc[bl_r["dienst"] == d, "klasse_robust"].astype(str).str.startswith("neu ").sum())
            merke(d, ebene, "bloecke_klasse_neu", n_neu_r, n_neu_v, "robuste Klasse 'neu ...' (kein Vertreter des Bezugs)")
    # Vertreter und Bezugsliste
    for d in DIENSTE:
        merke(d, "bezug", "klassen_vertreter", len(ref["bezug"]["klassen_vertreter"].get(d, [])),
              len(v["bezug"]["klassen_vertreter"].get(d, [])))
        merke(d, "bezug", "wiederkehrende_klassen", sum(1 for x in ref["bezug"]["wiederkehrende_klassen"] if x[0] == d),
              sum(1 for x in v["bezug"]["wiederkehrende_klassen"] if x[0] == d),
              "; ".join(sorted(k for dd, k in v["bezug"]["wiederkehrende_klassen"] if dd == d)))
    merke("tcp_8444", "bezug", "leerlauf_zyklus_gleich", 1, int(v["bezug"]["leerlauf_zyklus"] == ref["bezug"]["leerlauf_zyklus"]),
          v["bezug"]["leerlauf_zyklus"])
    # Kandidaten je Generator und Ebene
    for g, d in GENERATOR_DIENST.items():
        for ebene, k_v, k_r in (("baseline", v["baseline_kandidaten"], ref["baseline_kandidaten"]),
                                ("ereignis", v["events_kandidaten"], ref["events_kandidaten"])):
            mv, mr = kand_menge(k_v, g), kand_menge(k_r, g)
            merke(d, ebene, f"kandidaten_{g}", len(mr), len(mv), "Kontrolle, muss unveraendert sein" if g == "zigbee_laenge" else "")
            merke(d, ebene, f"kandidaten_{g}_neu", 0, len(mv - mr))
            merke(d, ebene, f"kandidaten_{g}_weggefallen", 0, len(mr - mv))
    # Baseline-Kandidatenrate (wie baseline_kandidaten.csv), beide Umfaenge
    kr_v, kr_r = v["baseline_kr"], ref["baseline_kr"]
    for g in ("lp_zyklus", "cloud_block"):
        for umfang in kern.UMFAENGE:
            xv = kr_v[(kr_v["generator"] == g) & (kr_v["umfang"] == umfang)]
            xr = kr_r[(kr_r["generator"] == g) & (kr_r["umfang"] == umfang)]
            n_v, n_r = int(xv["kandidaten"].astype(int).sum()), int(xr["kandidaten"].astype(int).sum())
            h_v, h_r = xv["dauer_s"].astype(float).sum() / 3600, xr["dauer_s"].astype(float).sum() / 3600
            merke(GENERATOR_DIENST[g], "baseline", f"kandidatenrate_{g}_{umfang}_kandidaten", n_r, n_v, f"{len(xr)} Baselines mit der Sicht")
            merke(GENERATOR_DIENST[g], "baseline", f"kandidatenrate_{g}_{umfang}_pro_h", round(n_r / h_r, 4), round(n_v / h_v, 4),
                  f"{h_v:.2f} h")
    # A3-Paarung
    p = pd.DataFrame(v["paarung"])
    bestanden = int(((p["kandidaten"] == p["api"]) & (p["api"] == p["gepaart"])).sum())
    merke("tcp_8444", "ereignis", "a3_paarung_runs", len(p), len(p), "Runs mit lokalem Client (B, D)")
    merke("tcp_8444", "ereignis", "a3_paarung_runs_1zu1", len(p), bestanden,
          "" if not v["fehlgeschlagen"] else "fehlgeschlagen: " + "; ".join(sorted(v["fehlgeschlagen"])))
    merke("tcp_8444", "ereignis", "a3_paarung_kandidaten", int(ref["events_kandidaten"]["generator"].eq("lp_zyklus").sum()),
          int(p["kandidaten"].sum()))
    merke("tcp_8444", "ereignis", "a3_paarung_gepaart", int(ref["events_kandidaten"]["generator"].eq("lp_zyklus").sum()),
          int(p["gepaart"].sum()), "eingefroren: alle Kandidaten gepaart (1:1 in jedem Run)")
    # Koinzidenzen
    kv, kr_ = f_kennzahlen(v["events_f"]), f_kennzahlen(ref["events_f"])
    ohne_f = sorted(v["fehlgeschlagen"])
    for k in [x for x in kv if not x.startswith("_")]:
        d = "tcp_8444" if k.startswith("a3") else "tcp_443"
        merke(d, "ereignis", k, kr_[k], kv[k], f"ohne A3-Referenz (Paarung nicht 1:1): {', '.join(ohne_f)}" if ohne_f and k.startswith("a3") else "")
    # Nutzlast je Anker: geaendert gegenueber eingefroren
    r3, v3 = kr_["_a3_je_anker"], kv["_a3_je_anker"]
    geaendert = sum(1 for e_id, n in r3.items() if e_id in v3 and v3[e_id] != n)
    fehlend = sum(1 for e_id in r3 if e_id not in v3)
    merke("tcp_8444", "ereignis", "a3_ref_nutzlast_geaendert", 0, geaendert, f"{len(r3)} ok-Anker mit A3-Sicht eingefroren")
    merke("tcp_8444", "ereignis", "a3_anker_ohne_referenz_in_variante", 0, fehlend, "Anker, deren Run in der Variante keine 1:1-Paarung hat")
    rv3, vv3 = kr_["_a3_versatz_je_anker"], kv["_a3_versatz_je_anker"]
    merke("tcp_8444", "ereignis", "a3_ref_versatz_geaendert", 0,
          sum(1 for e_id, x in rv3.items() if e_id in vv3 and vv3[e_id] != x), "a3_ref_versatz_s je Anker gegenueber eingefroren")
    r2, v2 = kr_["_a2_je_anker"], kv["_a2_je_anker"]
    merke("tcp_443", "ereignis", "a2_zuordnung_cd_geaendert", 0,
          sum(1 for e_id, x in r2.items() if v2.get(e_id) != x), f"(a2_versatz_s, a2_nutzlast_vom, a2_eigener) je ok-Anker in C/D ({len(r2)})")
    # Nutzlastverteilung
    nv, nr = kv["_nutzlast"], kr_["_nutzlast"]
    for (klasse, nutz) in sorted(set(nv.index) | set(nr.index), key=lambda x: (x[0], int(float(x[1])))):
        nutz_zeilen.append(kopf | {"event_class": klasse, "a3_ref_nutzlast_vom": nutz,
                                   "eingefroren": int(nr.get((klasse, nutz), 0)), "variante_wert": int(nv.get((klasse, nutz), 0))})
    # Paarung je Run
    ein_k = ref["events_kandidaten"][ref["events_kandidaten"]["generator"] == "lp_zyklus"].groupby(["condition", "run"]).size()
    paar_zeilen = []
    for z in sorted(v["paarung"], key=lambda z: z["aufnahme"]):
        c, ru = z["aufnahme"].split("/")
        paar_zeilen.append(kopf | {"condition": c, "run": ru, "kandidaten": z["kandidaten"], "api_meldungen": z["api"],
                                   "gepaart": z["gepaart"], "eins_zu_eins": bool(z["kandidaten"] == z["api"] == z["gepaart"]),
                                   "eingefroren_kandidaten": int(ein_k.get((c, ru), 0)),
                                   "fehler": v["fehlgeschlagen"].get(z["aufnahme"], "")})
    return zeilen, paar_zeilen, nutz_zeilen


# ----------------------------------------------------------------------------- Hauptteil
def main(varianten: list[tuple[int, float]] | None = None, schreiben: bool = True) -> pd.DataFrame:
    varianten = list(VARIANTEN if varianten is None else varianten)
    if varianten[0] != EINGEFRORENES_PAAR:
        raise ValueError("Das eingefrorene Paar (4, 0.001) muss als Selbsttest zuerst laufen")
    t_start = time.time()
    alt = (kern.TAL_KANTEN, kern.TAL_ANTEIL, kern.BEZUG, dict(kern.GELERNT), kern.OUT_DIR,
           ae.BEOBACHTUNGEN_CSV, ae.drucke_folgeverkehr, dict(ae.ANKER), dict(ae.BEOBACHTUNGEN))
    aufraeumen(ARBEIT)
    ARBEIT.mkdir(parents=True, exist_ok=True)
    ae.BEOBACHTUNGEN_CSV = ARBEIT / "ev_beobachtungen.csv"     # a_ankertabelle schreibt sonst in die eingefrorene Datei
    ref = eingefrorener_stand()
    print(f"Rohdaten lesen ...")
    roh_b, roh_e = lade_roh()
    print(f"   13 Baselines, 30 Ereignisruns ({time.time() - t_start:.0f} s)")
    zeilen, paar, nutz = [], [], []
    try:
        for i, (je_dekade, anteil) in enumerate(varianten):
            t0 = time.time()
            v = laufe_variante(je_dekade, anteil, roh_b, roh_e)
            if (je_dekade, anteil) == EINGEFRORENES_PAAR:
                selbsttest(v)
                print(f"   Selbsttest bestanden: Bezug, Bloecke, Kandidatenzeitpunkte, Folgeverkehr und Kandidatenrate "
                      f"gleichen dem eingefrorenen Stand")
            z, p, n = kennzahlen(je_dekade, anteil, v, ref)
            zeilen += z
            paar += p
            nutz += n
            bp = v["bezug"]["blockpause_s"]
            print(f"   {i + 1}/{len(varianten)} {variante_name(je_dekade, anteil):<22} tcp_443 {bp['tcp_443']!s:>8.8} s  "
                  f"tcp_8444 {bp['tcp_8444']!s:>8.8} s  Paarung 1:1 in "
                  f"{sum(1 for x in p if x['eins_zu_eins'])}/{len(p)} Runs  ({time.time() - t0:.0f} s)")
    finally:
        (kern.TAL_KANTEN, kern.TAL_ANTEIL, kern.BEZUG, gelernt, out_dir, ae.BEOBACHTUNGEN_CSV, ae.drucke_folgeverkehr,
         anker, beob) = alt
        kern.GELERNT.clear()
        kern.GELERNT.update(gelernt)
        ae.ANKER.clear()
        ae.ANKER.update(anker)
        ae.BEOBACHTUNGEN.clear()
        ae.BEOBACHTUNGEN.update(beob)
        if out_dir is not None:
            kern.setze_ausgabe(out_dir, "events_" if out_dir == ae.OUT_DIR else "baseline_")
        aufraeumen(ARBEIT)
    w = pd.DataFrame(zeilen, columns=["variante", "kanten_je_dekade", "talanteil", "dienst", "ebene", "kennzahl",
                                      "eingefroren", "variante_wert", "differenz", "anmerkung"])
    p = pd.DataFrame(paar, columns=["variante", "kanten_je_dekade", "talanteil", "condition", "run", "kandidaten",
                                    "api_meldungen", "gepaart", "eins_zu_eins", "eingefroren_kandidaten", "fehler"])
    n = pd.DataFrame(nutz, columns=["variante", "kanten_je_dekade", "talanteil", "event_class", "a3_ref_nutzlast_vom",
                                    "eingefroren", "variante_wert"])
    if schreiben:
        schreibe(WIRKUNG_CSV, w)
        schreibe(PAARUNG_CSV, p)
        schreibe(NUTZLAST_CSV, n)
    pd.set_option("display.width", 250)
    wichtig = ["blockpause_s", "bloecke", "blockgrenzen_neu", "blockgrenzen_fehlend", "bloecke_klasse_neu",
               "kandidaten_cloud_block", "kandidaten_lp_zyklus", "a3_paarung_runs_1zu1", f"a3_koinzidenz_{TOL:g}s",
               "a3_naechster_richtig", f"a2_koinzidenz_cd_eigener_{TOL:g}s", f"a2_koinzidenz_ab_eigener_{TOL:g}s",
               "a3_ref_nutzlast_geaendert", "a2_zuordnung_cd_geaendert"]
    t = w[w["kennzahl"].isin(wichtig)].pivot_table(index=["ebene", "dienst", "kennzahl"], columns="variante",
                                                    values="variante_wert", aggfunc="first", sort=False)
    print("\nKernzahlen je Variante (Spalten) und Kennzahl:")
    print(t.to_string())
    print(f"\nLaufzeit {time.time() - t_start:.0f} s")
    return w


if __name__ == "__main__":
    main()
