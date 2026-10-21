#!/usr/bin/env python3
"""E7 (Abonnementverfall): Phasen, erweiterte Referenz, Zusatzkennzahl, Referenzbilanz,
Hypothesenabgleich.

Freigabe 21.10.2026 (Arbeitspaket 1), Korrekturen 22.10.2026 (P0/P1 der Gegenpruefung).
KEINE Aenderung an Spezifikation v1: Paarung, Entscheidungszeit, Indikatoren, Ausgaenge
und die 14 Bewertungskategorien bleiben (entscheider.py, referenz.py, metriken.py).

PHASEN je Run, aus Zeitlinie (e7_timeline.csv), Prozessprotokoll des Clients
(longpoll_prozess*.log, vom Wrapper mit Zeitstempel geschrieben) und Client-Log
(longpoll_events*.jsonl):
    gueltig                  ab Aufnahmebeginn bis zur ersten Fehlerantwort -32001
    verfallen                ab erster Fehlerantwort bis zum BESTAETIGTEN Ende des Clients
    gestoppt                 vom bestaetigten Stopp bis zum Neustart
    erneuert                 ab Neustart, NUR wenn im erneuerten Prozessprotokoll eine
                             Subscription ID steht (erneuerung_bestaetigt)
    erneuerung_unbestaetigt  Neustart ohne nachgewiesene Subscription
    Ein fehlgeschlagener Stopp (client_stop_failed) beendet die Phase 'verfallen'
    nicht. Der Verfall wird aus dem Client-Log bestimmt (Referenz), nicht aus dem
    Indikator (Eingabe).

GETRENNTE AUSSAGEN je Entscheidung:
    a3_meldungsart / Ausgang   Metadatennachweis vorhanden oder nicht (IDS-Eingabe)
    ref_zustellung             Klartext-Empfang (api_events) in [-0,5; +60] s
    log_verlaesslich           das Client-Log haette einen Empfang aufzeichnen koennen
                               (mindestens ein Zyklus in den 60 s nach dem Ereignis,
                               kein Parse-Fehler im Fenster, nach einem CLIENT_EXIT im
                               Fenster folgt noch ein Zyklus)
    nichtzustellung_bestaetigt ref_zustellung = nein UND log_verlaesslich; nur so
                               gilt 'nicht empfangen' als belegt
    ref_subscription           Zustellungserwartung aus der Phase
    ref_subscription_beleg     ob die Phase am Ereignis selbst belegt ist: in
                               'gueltig' ein fehlerfreier Zyklus in den 40 s davor
                               und root < Subscribe + 24 h; in 'verfallen' eine
                               Fehlerantwort in den 40 s davor; in 'gestoppt' kein Zyklus seit
                               dem bestaetigten Stopp; in 'erneuert' ein
                               fehlerfreier Zyklus des erneuerten Clients davor
    phasenrand                 root naeher als RAND_NS an einer Phasengrenze; wird
                               im Hypothesenabgleich getrennt ausgewiesen
    potenziell_nachgeliefert   Klartext-Empfang DERSELBEN MELDUNGSART nach der
                               bestaetigten Erneuerung (<= 120 s) ohne eigenen
                               Funkframe. Die Ereignisidentitaet ist aus dem
                               Klartext nicht beweisbar (keine Ereignis-ID in der
                               Meldung); deshalb 'potenziell', nie eine Zustellung
                               des Ereignisses

ZUSATZKENNZAHL (K-1): enthaltung_bei_nichtzustellung
    Nenner  Entscheidungen mit nichtzustellung_bestaetigt (Zielmeldung mit A1-Alert,
            kein Klartext-Empfang, Log verlaesslich)
    Zaehler je Variante: nicht_entscheidbar, alarm, konsistent
    Daneben: nichtzustellung_mit_alert_unbelegt (Log nicht verlaesslich),
    nichtzustellung_ohne_alert (Roots ohne Alert) und die REFERENZBILANZ
    (referenzbilanz): Labels -> Zigbee-Meldungen -> sichere Anker -> A1-Roots ->
    Alerts -> Entscheidungen je Run und Phase, damit Ereignisse ohne jeden A1-Root
    nicht aus der Bilanz fallen.

HYPOTHESEN (docs/e7_hypothesen.csv, vor der Aufnahme eingefroren, SHA-256 im Manifest)
werden je Entscheidung ausserhalb des Phasenrands mit dem Ausgang verglichen;
Abweichungen werden berichtet, nicht korrigiert.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .konfig import (API_EVENTS, CLIENTLOG_VERFUEGBAR_NS, DATASET_ROOT, E7_CLIENTLOG, E7_FEHLERCODE, E7_PHASEN,
                     E7_PROZESSLOG, E7_PROZESSLOG_ERNEUERT, E7_VERFALL_SOLL_NS, E7_VERFALL_TOLERANZ_NS, E7_ZEITLINIE,
                     FENSTER_NACH_NS, FENSTER_VOR_NS, NACHLIEFER_FENSTER_NS, SENSORDIENSTE, VARIANTEN, ZIELKLASSEN,
                     ZUSTELL_NACHLAUF_NS)

NS = 1_000_000_000
RAND_NS = 60 * NS
ZEITLINIE_SPALTEN = ["id", "run", "phase", "action", "epoch", "notes"]
PHASEN_ALLE = tuple(E7_PHASEN) + ("erneuerung_unbestaetigt",)
LABEL_KLASSE = {"window_open": "window_open", "window_close": "window_close", "motion": "motion", "shock": "shock"}


# ----------------------------------------------------------------------------- Rohdaten lesen

def run_verzeichnis(condition: str, run: str) -> Path:
    treffer = sorted(p for p in DATASET_ROOT.glob(f"*/{condition}/{run}") if p.is_dir())
    if len(treffer) != 1:
        raise ValueError(f"{condition}/{run}: {len(treffer)} Ordner im Datensatz statt genau einem")
    return treffer[0]


def lies_zeitlinie(run_dir: Path) -> pd.DataFrame:
    p = run_dir / E7_ZEITLINIE
    if not p.exists():
        return pd.DataFrame(columns=ZEITLINIE_SPALTEN + ["epoch_ns"])
    z = pd.read_csv(p, keep_default_na=False, dtype=str)
    fehlend = set(ZEITLINIE_SPALTEN) - set(z.columns)
    if fehlend:
        raise ValueError(f"{p}: Spalten fehlen {sorted(fehlend)}")
    z["epoch_ns"] = [int(round(float(e) * NS)) for e in z["epoch"]]
    return z.sort_values("epoch_ns").reset_index(drop=True)


def lies_labels(run_dir: Path) -> pd.DataFrame:
    p = run_dir / "labels.csv"
    if not p.exists():
        return pd.DataFrame(columns=["action", "epoch_ns", "trial"])
    la = pd.read_csv(p, keep_default_na=False, dtype=str)
    la["epoch_ns"] = [int(round(float(e) * NS)) for e in la["epoch"]]
    return la


def lies_prozesslog(pfad: Path) -> dict:
    """Zeilen '<epoch> <text>' des Wrappers (scripts/pi/e7_lib.sh)."""
    aus = {"vorhanden": pfad.exists(), "start_ns": None, "subscribe_ns": None, "subscription_id_vorhanden": False,
           "exit_ns": None, "exit_code": None, "zeilen": 0}
    if not pfad.exists():
        return aus
    for zeile in pfad.read_text(encoding="utf-8", errors="replace").splitlines():
        teile = zeile.strip().split(" ", 1)
        if len(teile) < 2:
            continue
        try:
            t = int(round(float(teile[0]) * NS))
        except ValueError:
            continue
        text = teile[1]
        aus["zeilen"] += 1
        if aus["start_ns"] is None:
            aus["start_ns"] = t
        if "Subscription ID:" in text and aus["subscribe_ns"] is None:
            kennung = text.split("Subscription ID:", 1)[1].strip()
            if kennung:
                aus["subscribe_ns"] = t
                aus["subscription_id_vorhanden"] = True
        if text.startswith("CLIENT_EXIT"):
            aus["exit_ns"] = t
            try:
                aus["exit_code"] = int(text.split("code=", 1)[1].split()[0])
            except (IndexError, ValueError):
                aus["exit_code"] = -1
    return aus


def lies_clientlog(run_dir: Path) -> pd.DataFrame:
    """Jede Antwortzeile aller longpoll_events*.jsonl des Runs (Referenz des Clientzustands)."""
    zeilen = []
    for p in sorted(run_dir.glob("longpoll_events*.jsonl")):
        with p.open(encoding="utf-8") as fh:
            for line in fh:
                try:
                    d = json.loads(line)
                except json.JSONDecodeError:
                    continue
                resp = d.get("response")
                fehlercode = np.nan
                if isinstance(resp, list):
                    fehler = [x["error"] for x in resp if isinstance(x, dict) and "error" in x]
                    if fehler and isinstance(fehler[0], dict):
                        fehlercode = fehler[0].get("code", np.nan)
                    fehlerantwort = bool(fehler)
                    ergebnis = any(isinstance(x, dict) and x.get("result") for x in resp)
                    parse = False
                else:
                    fehlerantwort, ergebnis, parse = False, False, "error" in d
                zeilen.append({"datei": p.name, "t_ns": int(round(float(d["received_epoch"]) * NS)),
                               "fehlerantwort": fehlerantwort, "fehlercode": fehlercode, "mit_ergebnis": ergebnis,
                               "parse_fehler": bool(parse)})
    if not zeilen:
        return pd.DataFrame(columns=["datei", "t_ns", "fehlerantwort", "fehlercode", "mit_ergebnis", "parse_fehler"])
    return pd.DataFrame(zeilen).sort_values("t_ns").reset_index(drop=True)


def api_zustellungen(condition: str, run: str) -> pd.DataFrame:
    """Klartext-Zustellungen (api_events.csv) in der Form von eingaben.a3_oracle, ohne den
    Entwicklungsfilter (E7-Bedingungen stehen in NICHT_ENTWICKLUNG)."""
    a = pd.read_csv(API_EVENTS, keep_default_na=False)
    a = a[(a["condition"] == condition) & (a["run"] == run) & (a["kind"] == "sensor_report")
          & a["service"].isin(SENSORDIENSTE)].copy()
    art = np.where(a["service"] == "LatestMotion", "motion",
                   np.where(a["service"] == "ShutterContact", np.where(a["state_value"] == "OPEN", "window_open", "window_close"),
                            np.where(a["state_value"] == "VIBRATION_DETECTED", "shock", "restore")))
    aus = pd.DataFrame({"quelle": "oracle", "condition": a["condition"], "run": a["run"],
                        "a3_id": a["condition"] + "_" + a["run"] + "_api_" + a["received_epoch_ns"].astype(str),
                        "a3_ns": a["received_epoch_ns"].astype("int64"), "entscheidbar_ns": a["received_epoch_ns"].astype("int64"),
                        "nutzlast": -1, "meldungsart": art, "sonderintervall": ""})
    return aus.sort_values("a3_ns").reset_index(drop=True)


# ----------------------------------------------------------------------------- Zeitpunkte und Phasen

def zeitpunkte(run_dir: Path, zeitlinie: pd.DataFrame, valid_from_ns: int, valid_to_ns: int,
               zyklen: pd.DataFrame | None = None) -> dict:
    """Alle Zeitmarken eines E7-Laufs mit Herkunft; None, wo eine Marke fehlt oder nicht belegt ist."""
    proz = lies_prozesslog(run_dir / E7_PROZESSLOG)
    proz2 = lies_prozesslog(run_dir / E7_PROZESSLOG_ERNEUERT)
    zyk = lies_clientlog(run_dir) if zyklen is None else zyklen

    def marke(action: str):
        m = zeitlinie[zeitlinie["action"] == action] if len(zeitlinie) else zeitlinie
        return int(m["epoch_ns"].iloc[0]) if len(m) else None

    erste = zyk[(zyk["fehlerantwort"]) & (zyk["fehlercode"] == E7_FEHLERCODE) & (zyk["datei"] == E7_CLIENTLOG)]
    verfall_log = int(erste["t_ns"].min()) if len(erste) else None
    stop_fehlgeschlagen = marke("client_stop_failed") is not None
    t_stop_completed = None if stop_fehlgeschlagen else marke("client_stop_completed")
    erneuerung_bestaetigt = bool(proz2["subscription_id_vorhanden"]) and marke("client_restart_failed") is None
    z = {"valid_from_ns": int(valid_from_ns), "valid_to_ns": int(valid_to_ns),
         "capture_start_ns": marke("capture_start") or int(valid_from_ns),
         "capture_end_ns": marke("capture_end") or int(valid_to_ns),
         # Subscription nur aus dem Prozessprotokoll (Subscription ID), kein Rueckfall auf die Zeitlinie
         "t_subscribe_ns": proz["subscribe_ns"], "subscription_belegt": bool(proz["subscription_id_vorhanden"]),
         "t_verfall_beobachtet_ns": verfall_log if verfall_log is not None else marke("verfall_beobachtet"),
         "verfall_quelle": "clientlog" if verfall_log is not None else ("zeitlinie" if marke("verfall_beobachtet") else ""),
         "t_stop_requested_ns": marke("client_stop_requested"), "t_stop_completed_ns": t_stop_completed,
         "stop_fehlgeschlagen": stop_fehlgeschlagen,
         "t_restart_requested_ns": marke("client_restart_requested"), "t_restart_ready_ns": marke("client_restart_ready"),
         "t_resubscribe_ns": proz2["subscribe_ns"], "erneuerung_bestaetigt": erneuerung_bestaetigt,
         "client_exit_ns": proz["exit_ns"], "client_exit_code": proz["exit_code"],
         "client2_exit_ns": proz2["exit_ns"],
         "prozesslog_vorhanden": proz["vorhanden"], "subscription_id_protokolliert": proz["subscription_id_vorhanden"],
         "fehlerantworten": int(zyk["fehlerantwort"].sum()) if len(zyk) else 0,
         "fehlerantworten_erneuert": int(zyk[zyk["datei"] != E7_CLIENTLOG]["fehlerantwort"].sum()) if len(zyk) else 0,
         "parse_fehler": int(zyk["parse_fehler"].sum()) if len(zyk) else 0,
         "zyklen": int(len(zyk)), "zyklen_erneuert": int((zyk["datei"] != E7_CLIENTLOG).sum()) if len(zyk) else 0}
    z["t_verfall_erwartet_ns"] = z["t_subscribe_ns"] + E7_VERFALL_SOLL_NS if z["t_subscribe_ns"] else None
    z["h7a_abweichung_s"] = (round((z["t_verfall_beobachtet_ns"] - z["t_verfall_erwartet_ns"]) / NS, 1)
                             if z["t_verfall_beobachtet_ns"] and z["t_verfall_erwartet_ns"] else np.nan)
    z["h7a_im_toleranzband"] = (bool(abs(z["t_verfall_beobachtet_ns"] - z["t_verfall_erwartet_ns"]) <= E7_VERFALL_TOLERANZ_NS)
                                if z["t_verfall_beobachtet_ns"] and z["t_verfall_erwartet_ns"] else None)
    # Readiness 6: Der Client darf sich in der Fehlerschleife nicht unbeabsichtigt beenden.
    stop = z["t_stop_requested_ns"]
    z["client_exit_unbeabsichtigt"] = bool(proz["exit_ns"] is not None and (stop is None or proz["exit_ns"] < stop - NS))
    return z


def phasen_intervalle(z: dict) -> list[tuple[str, int, int]]:
    """[(phase, von_ns, bis_ns)] in Zeitfolge; fehlende oder nicht belegte Marken lassen Phasen entfallen."""
    start, ende = z["capture_start_ns"], z["capture_end_ns"]
    marken = [("verfallen", z.get("t_verfall_beobachtet_ns")), ("gestoppt", z.get("t_stop_completed_ns")),
              ("erneuert" if z.get("erneuerung_bestaetigt") else "erneuerung_unbestaetigt", z.get("t_restart_ready_ns"))]
    marken = sorted([(p, t) for p, t in marken if t is not None], key=lambda x: x[1])
    aus, phase, von = [], "gueltig", start
    for p, t in marken:
        t = max(min(t, ende), start)
        if t > von:
            aus.append((phase, von, t))
        phase, von = p, t
    if ende > von:
        aus.append((phase, von, ende))
    return aus


def phase_von(t_ns: int, intervalle: list[tuple[str, int, int]]) -> str:
    for phase, von, bis in intervalle:
        if von <= t_ns < bis or (t_ns == bis and bis == intervalle[-1][2]):
            return phase
    return "unbekannt"


def phasenrand(t_ns: int, intervalle: list[tuple[str, int, int]], rand_ns: int = RAND_NS) -> bool:
    """Root naeher als rand_ns an einer inneren Phasengrenze (nicht Aufnahmeanfang/-ende)."""
    if len(intervalle) < 2:
        return False
    grenzen = [bis for _, _, bis in intervalle[:-1]]
    return any(abs(t_ns - g) < rand_ns for g in grenzen)


def zustellungserwartung(phase: str) -> str:
    return {"gueltig": "ja", "erneuert": "ja", "verfallen": "nein_verfallen", "gestoppt": "nein_client_gestoppt",
            "erneuerung_unbestaetigt": "unbekannt"}.get(phase, "unbekannt")


def befund(a3_meldungsart: str, ids0: str, ref_zustellung: str, ref_subscription: str, log_verlaesslich: bool) -> str:
    if ids0 == "keine_entscheidung":
        return ""
    nachweis = "metadatennachweis" if ids0 == "konsistent" else ("nur_unbekannter_block" if a3_meldungsart == "unknown" else "kein_block")
    if ref_zustellung in ("ja", "verspaetet"):
        empfang = "empfangen"
    else:
        empfang = "nicht_empfangen" if log_verlaesslich else "empfang_unbelegt"
    erwartung = {"ja": "subscription_gueltig", "nein_verfallen": "subscription_verfallen",
                 "nein_client_gestoppt": "client_gestoppt"}.get(ref_subscription, "erwartung_unbekannt")
    return f"{nachweis}|{empfang}|{erwartung}"


def _log_verlaesslich(root: int, zyk: pd.DataFrame, z: dict) -> bool:
    """Das Client-Log haette einen Empfang aufzeichnen koennen: mindestens ein Zyklus in
    (root; root + 60 s] (der naechste Long-Poll nach dem Ereignis), Zyklen im Fenster
    [root - 40 s; root + 60 s] ohne Parse-Fehler, und nach einem CLIENT_EXIT im Fenster
    folgt noch ein Zyklus (erneuerter Client) vor root + 60 s."""
    if zyk is None or zyk.empty:
        return False
    w = zyk[(zyk["t_ns"] >= root - CLIENTLOG_VERFUEGBAR_NS) & (zyk["t_ns"] <= root + ZUSTELL_NACHLAUF_NS)]
    if w.empty or bool(w["parse_fehler"].any()):
        return False
    nach = w[w["t_ns"] > root]
    if nach.empty:
        return False
    for key in ("client_exit_ns", "client2_exit_ns"):
        e = z.get(key)
        if e is not None and root < e <= root + ZUSTELL_NACHLAUF_NS and nach[nach["t_ns"] > e].empty:
            return False
    return True


def _subscription_beleg(root: int, phase: str, zyk: pd.DataFrame, z: dict) -> str:
    if zyk is None or zyk.empty:
        return "unbelegt"
    davor = zyk[(zyk["t_ns"] >= root - CLIENTLOG_VERFUEGBAR_NS) & (zyk["t_ns"] <= root)]
    if phase == "gueltig":
        ok = (not davor.empty) and (not davor["fehlerantwort"].any()) and z.get("t_subscribe_ns") is not None \
            and root < z["t_subscribe_ns"] + E7_VERFALL_SOLL_NS + E7_VERFALL_TOLERANZ_NS
        return "belegt" if ok else "unbelegt"
    if phase == "verfallen":
        return "belegt" if (not davor.empty and (davor["fehlercode"] == E7_FEHLERCODE).any()) else "unbelegt"
    if phase == "gestoppt":
        stop = z.get("t_stop_completed_ns")
        if stop is None:
            return "unbelegt"
        seit_stop = zyk[(zyk["t_ns"] > stop) & (zyk["t_ns"] <= root)]
        return "belegt" if seit_stop.empty else "unbelegt"
    if phase == "erneuert":
        d2 = davor[davor["datei"] != E7_CLIENTLOG]
        return "belegt" if (z.get("erneuerung_bestaetigt") and not d2.empty and not d2["fehlerantwort"].any()) else "unbelegt"
    return "unbelegt"


def ergaenze_phasen(ent: pd.DataFrame, intervalle: list[tuple[str, int, int]], zyk: pd.DataFrame | None = None,
                    z: dict | None = None) -> pd.DataFrame:
    z = z or {}
    ent = ent.copy()
    ent["phase"] = [phase_von(int(t), intervalle) for t in ent["root_ns"]]
    ent["phase_bei_t_dec"] = [phase_von(int(t), intervalle) for t in ent["t_dec_ns"]]
    ent["phasenrand"] = [phasenrand(int(t), intervalle) for t in ent["root_ns"]]
    ent["ref_subscription"] = [zustellungserwartung(p) for p in ent["phase"]]
    ent["ref_subscription_beleg"] = [_subscription_beleg(int(t), p, zyk, z) for t, p in zip(ent["root_ns"], ent["phase"])]
    ent["log_verlaesslich"] = [_log_verlaesslich(int(t), zyk, z) for t in ent["root_ns"]]
    ent["nichtzustellung_bestaetigt"] = (ent["ref_zustellung"].astype(str) == "nein") & ent["log_verlaesslich"]
    ent["befund"] = [befund(str(m), str(i), str(zu), str(s), bool(lv)) for m, i, zu, s, lv in
                     zip(ent["a3_meldungsart"], ent["IDS0"], ent["ref_zustellung"], ent["ref_subscription"], ent["log_verlaesslich"])]
    return ent


# ----------------------------------------------------------------------------- Nachlieferung (potenziell)

def nachlieferung(ent: pd.DataFrame, api: pd.DataFrame, anker: pd.DataFrame, z: dict) -> pd.DataFrame:
    """Je Entscheidung ohne Zustellung: kam DIESELBE MELDUNGSART nach der bestaetigten
    Erneuerung im Klartext an, ohne eigenen Funkframe dieser Art in der Naehe?
    Das ist eine POTENZIELLE Nachlieferung: die Meldung traegt keine Ereignis-ID, die
    Zuordnung zum Ereignis ist nicht beweisbar; nie eine Zustellung des Ereignisses."""
    spalten = ["root_id", "potenziell_nachgeliefert", "t_potenzielle_nachlieferung_ns", "potenzielle_nachlieferung_verzug_s"]
    restart = z.get("t_restart_ready_ns") if z.get("erneuerung_bestaetigt") else None
    aus = []
    frames = anker[anker["anker_ns"].astype(str) != ""] if len(anker) else anker
    for _, e in ent.iterrows():
        row = {"root_id": e["root_id"], "potenziell_nachgeliefert": False, "t_potenzielle_nachlieferung_ns": pd.NA,
               "potenzielle_nachlieferung_verzug_s": np.nan}
        klasse = str(e.get("gt_klasse", ""))
        if restart is None or e["IDS0"] == "keine_entscheidung" or str(e["ref_zustellung"]) != "nein" or klasse not in ZIELKLASSEN:
            aus.append(row)
            continue
        root = int(e["root_ns"])
        k = api[(api["meldungsart"] == klasse) & (api["a3_ns"] >= restart) & (api["a3_ns"] <= restart + NACHLIEFER_FENSTER_NS)
                & (api["a3_ns"] > root + ZUSTELL_NACHLAUF_NS)]
        for t in k["a3_ns"].astype("int64"):
            eigene = frames[(frames["klasse"].astype(str) == klasse) & (frames["anker_ns"].astype("int64") >= t - FENSTER_NACH_NS)
                            & (frames["anker_ns"].astype("int64") <= t + FENSTER_VOR_NS)] if len(frames) else frames
            if len(eigene):
                continue  # Zustellung eines neuen Ereignisses derselben Art
            row.update({"potenziell_nachgeliefert": True, "t_potenzielle_nachlieferung_ns": int(t),
                        "potenzielle_nachlieferung_verzug_s": round((int(t) - root) / NS, 1)})
            break
        aus.append(row)
    return pd.DataFrame(aus, columns=spalten)


# ----------------------------------------------------------------------------- Kennzahlen

def enthaltung_bilanz(ent: pd.DataFrame, zelle: str) -> list[dict]:
    """Zusatzkennzahl K-1 je Phase und Variante. Nenner: Entscheidungen mit
    nichtzustellung_bestaetigt (ref_sensormeldung = ja, ref_zustellung = nein, Log verlaesslich)."""
    aus = []
    phasen = ["alle"] + [p for p in PHASEN_ALLE if (ent["phase"] == p).any()]
    sm = ent["ref_sensormeldung"].astype(str) == "ja"
    zu_nein = ent["ref_zustellung"].astype(str) == "nein"
    best = ent["nichtzustellung_bestaetigt"].astype(bool)
    for phase in phasen:
        m = pd.Series(True, index=ent.index) if phase == "alle" else (ent["phase"] == phase)
        ohne_alert = ent[m & (ent["IDS0"] == "keine_entscheidung") & sm & zu_nein]
        for v in VARIANTEN:
            d = ent[m & (ent[v] != "keine_entscheidung")]
            nz = d[(d["ref_sensormeldung"].astype(str) == "ja") & (d["ref_zustellung"].astype(str) == "nein") & d["nichtzustellung_bestaetigt"].astype(bool)]
            unbelegt = d[(d["ref_sensormeldung"].astype(str) == "ja") & (d["ref_zustellung"].astype(str) == "nein") & ~d["nichtzustellung_bestaetigt"].astype(bool)]
            n = len(nz)
            z = {"zelle": zelle, "phase": phase, "variante": v, "entscheidungen": len(d),
                 "sensormeldungen_mit_alert": int((d["ref_sensormeldung"].astype(str) == "ja").sum()),
                 "nichtzustellung_mit_alert": n, "nichtzustellung_mit_alert_unbelegt": int(len(unbelegt)),
                 "enthaltung_bei_nichtzustellung": int((nz[v] == "nicht_entscheidbar").sum()),
                 "alarm_bei_nichtzustellung": int((nz[v] == "alarm").sum()),
                 "konsistent_bei_nichtzustellung": int((nz[v] == "konsistent").sum()),
                 "nichtzustellung_ohne_alert": int(len(ohne_alert)),
                 "potenziell_nachgeliefert": int(nz["potenziell_nachgeliefert"].astype(bool).sum()) if "potenziell_nachgeliefert" in nz else 0}
            z["anteil_enthaltung_bei_nichtzustellung"] = round(z["enthaltung_bei_nichtzustellung"] / n, 4) if n else np.nan
            z["anteil_alarm_bei_nichtzustellung"] = round(z["alarm_bei_nichtzustellung"] / n, 4) if n else np.nan
            aus.append(z)
    _ = best
    return aus


def referenzbilanz(labels: pd.DataFrame, anker: pd.DataFrame, roots: pd.DataFrame, ent: pd.DataFrame,
                   intervalle: list[tuple[str, int, int]], condition: str, run: str) -> list[dict]:
    """Vollstaendige Referenzbilanz je Phase: Handlungslabels -> Zigbee-Meldungen (Ankertabelle)
    -> sichere Anker -> A1-Roots an Zielen -> Alerts -> Entscheidungen -> ohne Zustellung.
    Ereignisse ohne jeden A1-Root (kein Frame) erscheinen als labels_ohne_zigbee."""
    la = labels[labels["action"].isin(LABEL_KLASSE)].copy() if len(labels) else labels
    a = anker[(anker["condition"] == condition) & (anker["run"] == run) & (anker["ereignisart"] == "primaer")].copy()
    a = a[a["event_class"].replace({"shock_standalone": "shock"}).isin(ZIELKLASSEN)]
    a["anker_ns_int"] = pd.to_numeric(a["anker_ns"], errors="coerce")
    rz = roots[roots["gt_typ"].astype(str).str.startswith("ziel")] if len(roots) else roots
    ez = ent[ent["gt_typ"].astype(str).str.startswith("ziel:") & ent["a1_alert"].astype(bool)] if len(ent) else ent
    aus = []
    for phase in ["alle"] + [p for p, _, _ in intervalle]:
        def im(ts):
            return [True] * len(ts) if phase == "alle" else [phase_von(int(t), intervalle) == phase for t in ts]
        l_ = la[im(la["epoch_ns"])] if len(la) else la
        a_ = a[im(a["anker_ns_int"].fillna(-1).astype("int64"))] if len(a) else a
        r_ = rz[im(rz["root_ns"])] if len(rz) else rz
        e_ = ez[im(ez["root_ns"])] if len(ez) else ez
        aus.append({"condition": condition, "run": run, "phase": phase,
                    "labels_ziel": int(len(l_)),
                    "zigbee_meldungen_ziel": int(len(a_)),
                    "anker_ok": int((a_["anchor_status"] == "ok").sum()) if len(a_) else 0,
                    "anker_zeitunsicher": int((a_["anchor_status"] == "zeit_unsicher").sum()) if len(a_) else 0,
                    "labels_ohne_zigbee": int(max(len(l_) - len(a_), 0)),
                    "a1_roots_ziel": int(len(r_)),
                    "a1_alerts_ziel": int(r_["alert"].astype(bool).sum()) if len(r_) else 0,
                    "entscheidungen_ziel": int(len(e_)),
                    "ziel_ohne_zustellung": int((e_["ref_zustellung"].astype(str) == "nein").sum()) if len(e_) else 0,
                    "ziel_ohne_zustellung_bestaetigt": int(e_["nichtzustellung_bestaetigt"].astype(bool).sum()) if len(e_) else 0,
                    "ziel_ohne_alert": int(len(r_) - r_["alert"].astype(bool).sum()) if len(r_) else 0})
    return aus


def indikator_latenz(zustand, z: dict, intervalle: list[tuple[str, int, int]] | None = None, horizont_s: float = 600.0,
                     schritt_s: float = 0.5) -> list[dict]:
    """Zeit von einer Referenzmarke bis zum ersten Indikatorzustand (passiv, kausal), gesucht nur
    bis zum Ende der zugehoerigen Phase (Verfall -> fehlerschleife in 'verfallen', Stopp -> inaktiv
    in 'gestoppt', Neustart -> aktiv in 'erneuert'). Ist die Phase kuerzer als die Indikatorlatenz
    (z. B. Stopp von 7 s gegen die 40-s-Regel), steht erreicht = False mit phase_dauer_s."""
    faelle = [("verfall_beobachtet", z.get("t_verfall_beobachtet_ns"), "fehlerschleife", "verfallen"),
              ("client_stop_completed", z.get("t_stop_completed_ns"), "inaktiv", "gestoppt"),
              ("client_restart_ready", z.get("t_restart_ready_ns") if z.get("erneuerung_bestaetigt") else None, "aktiv", "erneuert")]
    aus = []
    for name, t0, ziel, phase in faelle:
        row = {"marke": name, "t_marke_ns": t0, "zielzustand": ziel, "phase": phase, "phase_dauer_s": np.nan, "zustand_vor_marke": "",
               "latenz_s": np.nan, "erreicht": False}
        if t0 is None:
            aus.append(row)
            continue
        ende = int(t0) + int(horizont_s * NS)
        if intervalle:
            for p, von, bis in intervalle:
                if p == phase and von <= int(t0) <= bis:
                    ende = min(ende, int(bis))
                    row["phase_dauer_s"] = round((bis - von) / NS, 1)
        row["zustand_vor_marke"] = zustand.a3_pfad(int(t0) - NS)
        t = int(t0)
        while t <= ende:
            if zustand.a3_pfad(t) == ziel:
                row["latenz_s"], row["erreicht"] = round((t - int(t0)) / NS, 1), True
                break
            t += int(schritt_s * NS)
        aus.append(row)
    return aus


def knoten_adressen(zig: pd.DataFrame, root_ns: list[int]) -> dict[int, str]:
    d = zig[(zig["wpan_frame_type"] == "0x0001") & (zig["frame_len"] == 52)]
    je_t = dict(zip(d["epoch_ns"].astype("int64"), d["wpan_src16"]))
    return {t: je_t.get(t, "") for t in root_ns}


# ----------------------------------------------------------------------------- Hypothesen

def lies_hypothesen(pfad: Path) -> pd.DataFrame:
    h = pd.read_csv(pfad, keep_default_na=False, dtype=str)
    for s in ("phase", "variante", "erwarteter_ausgang", "erwartete_bewertung"):
        if s not in h.columns:
            raise ValueError(f"{pfad}: Spalte {s} fehlt")
    return h


def hypothesen_pruefung(ent: pd.DataFrame, hyp: pd.DataFrame, zelle: str) -> pd.DataFrame:
    """Je Entscheidung und Variante: erwarteter gegen beobachteten Ausgang. Entscheidungen am
    Phasenrand werden mitgefuehrt (phasenrand = True), aber getrennt ausgewiesen."""
    tab = {(r["phase"], r["variante"]): r for _, r in hyp.iterrows()}
    spalten = ["zelle", "condition", "run", "root_id", "phase", "phasenrand", "ref_subscription_beleg", "variante", "ausgang",
               "erwarteter_ausgang", "bewertung", "erwartete_bewertung", "treffer_ausgang", "treffer_bewertung"]
    aus = []
    for _, e in ent.iterrows():
        for v in VARIANTEN:
            if e[v] == "keine_entscheidung":
                continue
            h = tab.get((e["phase"], v))
            if h is None:
                continue
            ausg, bew = e[v], e[f"bewertung_{v}"]
            erw_a = [x for x in str(h["erwarteter_ausgang"]).split("|") if x]
            erw_b = [x for x in str(h["erwartete_bewertung"]).split("|") if x]
            aus.append({"zelle": zelle, "condition": e["condition"], "run": e["run"], "root_id": e["root_id"], "phase": e["phase"],
                        "phasenrand": bool(e.get("phasenrand", False)), "ref_subscription_beleg": e.get("ref_subscription_beleg", ""),
                        "variante": v, "ausgang": ausg, "erwarteter_ausgang": h["erwarteter_ausgang"], "bewertung": bew,
                        "erwartete_bewertung": h["erwartete_bewertung"], "treffer_ausgang": ausg in erw_a,
                        "treffer_bewertung": (bew in erw_b) if erw_b else True})
    return pd.DataFrame(aus, columns=spalten)


# ----------------------------------------------------------------------------- Eingaben aus dem Holdout-Pfad

def roots_aus_holdout(a1_roots: pd.DataFrame, modell: str = "lr", variante: str = "primary") -> pd.DataFrame:
    """A1-Alerts der finalen Artefakte (eval_holdout.werte_aus) in der Form von eingaben.a1_classifier."""
    m = a1_roots[(a1_roots["sicht"] == "A1") & (a1_roots["variante"] == variante) & (a1_roots["modell"] == modell)].copy()
    gemeldet = m["B1_trigger"].astype(str) != ""
    aus = pd.DataFrame({
        "quelle": "classifier_" + modell, "condition": m["condition"], "run": m["run"], "root_id": m["kandidat_id"],
        "root_ns": m["kandidat_ns"].astype("int64"), "klasse": m["vorhersage"], "alert": gemeldet.to_numpy(),
        "unterdrueckt": m["b1_unterdrueckt"].astype(str).str.lower().eq("true").to_numpy(), "knoten_im_run": m["knoten_im_run"],
        "herkunft": m["herkunft"], "gt_typ": m["gt_typ"], "gt_klasse": m["gt_klasse"], "gt_primaer_id": m["gt_primaer_id"]})
    return aus.sort_values(["condition", "run", "root_ns"]).reset_index(drop=True)


def oracle_aus_anker(anker: pd.DataFrame) -> pd.DataFrame:
    """A1-Oracle-Roots wie eingaben.a1_oracle, aus der Ankertabelle des Holdout-Pfads."""
    a = anker[(anker["anker_ns"].astype(str) != "") & (anker["anchor_status"] == "ok")].copy()
    a["anker_ns"] = a["anker_ns"].astype("int64")
    klasse = a["event_class"].replace({"shock_standalone": "shock", "shock_from_open": "shock", "shock_from_close": "shock"})
    alert = (a["ereignisart"] == "primaer") & klasse.isin(ZIELKLASSEN)
    aus = pd.DataFrame({
        "quelle": "oracle", "condition": a["condition"], "run": a["run"], "root_id": a["event_id"], "root_ns": a["anker_ns"],
        "klasse": np.where(a["ereignisart"] == "folge_restore", "restore", klasse), "alert": alert.to_numpy(),
        "unterdrueckt": (~alert).to_numpy(), "knoten_im_run": "", "herkunft": np.where(alert, "ziel", a["ereignisart"]),
        "gt_typ": np.where(alert, "ziel:" + klasse, a["ereignisart"]), "gt_klasse": klasse, "gt_primaer_id": a["primaer_event_id"]})
    return aus.sort_values(["condition", "run", "root_ns"]).reset_index(drop=True)


def a3_aus_holdout(a3_kandidaten: pd.DataFrame, variante: str = "primary") -> pd.DataFrame:
    """A3-Detektor-Eintraege wie eingaben.a3_detektor (Meldungsart aus der finalen Tabelle)."""
    k = a3_kandidaten[a3_kandidaten["variante"] == variante].copy()
    aus = pd.DataFrame({
        "quelle": "detektor", "condition": k["condition"], "run": k["run"], "a3_id": k["kandidat_id"],
        "a3_ns": k["kandidat_ns"].astype("int64"), "entscheidbar_ns": k["entscheidbar_ns"].astype("int64"),
        "nutzlast": k["nutzlast_vom"].astype(int), "meldungsart": k["meldungsart"].astype(str), "sonderintervall": k["sonderintervall"]})
    return aus.sort_values(["condition", "run", "a3_ns"]).reset_index(drop=True)


def anker_ziele(anker: pd.DataFrame) -> pd.DataFrame:
    a = anker[(anker["anchor_status"] == "ok") & (anker["ereignisart"] == "primaer")].copy()
    a["klasse"] = a["event_class"].replace({"shock_standalone": "shock"})
    return a
