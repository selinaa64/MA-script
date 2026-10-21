#!/usr/bin/env python3
"""E7 (Abonnementverfall): Phasen, erweiterte Referenz, Zusatzkennzahl, Hypothesenabgleich.

Freigabe 21.10.2026 (Arbeitspaket 1). KEINE Aenderung an Spezifikation v1: Paarung,
Entscheidungszeit, Indikatoren, Ausgaenge und die 14 Bewertungskategorien bleiben
(entscheider.py, referenz.py, metriken.py). Hier kommen nur hinzu:

PHASEN je Run, aus Zeitlinie (e7_timeline.csv), Prozessprotokoll des Clients
(longpoll_prozess*.log, vom Wrapper mit Zeitstempel geschrieben) und Client-Log
(longpoll_events*.jsonl):
    gueltig     ab Aufnahmebeginn bis zur ersten Fehlerantwort -32001 (Verfall)
    verfallen   ab erster Fehlerantwort bis zum Ende des Clientprozesses
    gestoppt    vom Ende des Clientprozesses bis zur erneuten Subscription (Neustart)
    erneuert    ab Neustart bis Aufnahmeende
    Fehlt eine Marke, entfaellt die Phase; die Zuordnung bleibt nachvollziehbar
    (e7_phasen.csv). Der Verfall wird aus dem Client-Log bestimmt (Referenz), nicht
    aus dem Indikator (Eingabe).

GETRENNTE AUSSAGEN je Entscheidung (Readiness-Punkt 5):
    a3_meldungsart / IDS-Ausgang   fehlender oder vorhandener METADATENNACHWEIS
    ref_zustellung                 Klartext-Empfang durch den Client (api_events)
    ref_subscription               Zustellungserwartung: ja (gueltig, erneuert),
                                   nein_verfallen, nein_client_gestoppt
    befund                         Kombination der drei, als Text
    nachgeliefert                  Klartext-Empfang derselben Meldungsart erst nach
                                   der erneuten Subscription, ohne eigenen Funkframe
                                   (gilt nicht als Zustellung des Ereignisses)

ZUSATZKENNZAHL (K-1, Freigabe 21.10.): enthaltung_bei_nichtzustellung
    Nenner  Entscheidungen mit ref_sensormeldung = ja und ref_zustellung = nein
            (bestaetigte Nichtzustellung einer Zielmeldung mit A1-Alert)
    Zaehler je Variante: Ausgang nicht_entscheidbar (Enthaltung), alarm, konsistent
    Daneben: Zielmeldungen ohne Zustellung, die keinen A1-Alert hatten (ausserhalb
    der Entscheidungsmenge). Die v1-Kategorie der Enthaltung (enthaltung_korrekt)
    bleibt unveraendert; die Kennzahl macht ihre Kosten sichtbar.

HYPOTHESEN (docs/e7_hypothesen.csv, vor der Aufnahme eingefroren) werden je
Entscheidung mit dem Ausgang verglichen; Abweichungen werden berichtet, nicht
korrigiert. Keine Schwelle wird an E7 angepasst.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .konfig import (A3_PFAD_INAKTIV_NS, API_EVENTS, DATASET_ROOT, E7_CLIENTLOG, E7_FEHLERCODE, E7_PHASEN,
                     E7_PROZESSLOG, E7_PROZESSLOG_ERNEUERT, E7_VERFALL_SOLL_NS, E7_ZEITLINIE, FENSTER_NACH_NS,
                     FENSTER_VOR_NS, NACHLIEFER_FENSTER_NS, SENSORDIENSTE, VARIANTEN, ZIELKLASSEN,
                     ZUSTELL_NACHLAUF_NS)

NS = 1_000_000_000
ZEITLINIE_SPALTEN = ["id", "run", "phase", "action", "epoch", "notes"]
MARKEN = ("capture_start", "capture_end", "client_start_requested", "client_start_ready", "verfall_beobachtet",
          "client_stop_requested", "client_stop_completed", "client_restart_requested", "client_restart_ready")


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


def lies_prozesslog(pfad: Path) -> dict:
    """Zeilen '<epoch> <text>' des Wrappers (scripts/pi/e7_start_client.sh)."""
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
            aus["subscribe_ns"] = t
            aus["subscription_id_vorhanden"] = len(text.split("Subscription ID:", 1)[1].strip()) > 0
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
    """Alle Zeitmarken eines E7-Laufs mit Herkunft; None, wo eine Marke fehlt."""
    proz = lies_prozesslog(run_dir / E7_PROZESSLOG)
    proz2 = lies_prozesslog(run_dir / E7_PROZESSLOG_ERNEUERT)
    zyk = lies_clientlog(run_dir) if zyklen is None else zyklen

    def marke(action: str):
        m = zeitlinie[zeitlinie["action"] == action] if len(zeitlinie) else zeitlinie
        return int(m["epoch_ns"].iloc[0]) if len(m) else None

    erste = zyk[(zyk["fehlerantwort"]) & (zyk["fehlercode"] == E7_FEHLERCODE) & (zyk["datei"] == E7_CLIENTLOG)]
    verfall_log = int(erste["t_ns"].min()) if len(erste) else None
    z = {"valid_from_ns": int(valid_from_ns), "valid_to_ns": int(valid_to_ns),
         "capture_start_ns": marke("capture_start") or int(valid_from_ns),
         "capture_end_ns": marke("capture_end") or int(valid_to_ns),
         "t_subscribe_ns": proz["subscribe_ns"] or marke("client_start_ready"),
         "subscribe_quelle": "prozesslog" if proz["subscribe_ns"] else ("zeitlinie" if marke("client_start_ready") else ""),
         "t_verfall_beobachtet_ns": verfall_log if verfall_log is not None else marke("verfall_beobachtet"),
         "verfall_quelle": "clientlog" if verfall_log is not None else ("zeitlinie" if marke("verfall_beobachtet") else ""),
         "t_stop_requested_ns": marke("client_stop_requested"), "t_stop_completed_ns": marke("client_stop_completed"),
         "t_restart_requested_ns": marke("client_restart_requested"), "t_restart_ready_ns": marke("client_restart_ready"),
         "t_resubscribe_ns": proz2["subscribe_ns"] or marke("client_restart_ready"),
         "client_exit_ns": proz["exit_ns"], "client_exit_code": proz["exit_code"],
         "prozesslog_vorhanden": proz["vorhanden"], "subscription_id_protokolliert": proz["subscription_id_vorhanden"],
         "fehlerantworten": int(zyk["fehlerantwort"].sum()) if len(zyk) else 0,
         "fehlerantworten_erneuert": int(zyk[zyk["datei"] != E7_CLIENTLOG]["fehlerantwort"].sum()) if len(zyk) else 0,
         "parse_fehler": int(zyk["parse_fehler"].sum()) if len(zyk) else 0,
         "zyklen": int(len(zyk))}
    z["t_verfall_erwartet_ns"] = z["t_subscribe_ns"] + E7_VERFALL_SOLL_NS if z["t_subscribe_ns"] else None
    z["h7a_abweichung_s"] = (round((z["t_verfall_beobachtet_ns"] - z["t_verfall_erwartet_ns"]) / NS, 1)
                             if z["t_verfall_beobachtet_ns"] and z["t_verfall_erwartet_ns"] else np.nan)
    # Readiness 6: Der Client darf sich in der Fehlerschleife nicht unbeabsichtigt beenden.
    stop = z["t_stop_requested_ns"]
    z["client_exit_unbeabsichtigt"] = bool(proz["exit_ns"] is not None and (stop is None or proz["exit_ns"] < stop - NS))
    return z


def phasen_intervalle(z: dict) -> list[tuple[str, int, int]]:
    """[(phase, von_ns, bis_ns)] in Zeitfolge; fehlende Marken lassen Phasen entfallen."""
    start, ende = z["capture_start_ns"], z["capture_end_ns"]
    marken = [(p, t) for p, t in (("verfallen", z.get("t_verfall_beobachtet_ns")), ("gestoppt", z.get("t_stop_completed_ns")),
                                  ("erneuert", z.get("t_restart_ready_ns"))) if t is not None]
    marken.sort(key=lambda x: x[1])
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


def zustellungserwartung(phase: str) -> str:
    return {"gueltig": "ja", "erneuert": "ja", "verfallen": "nein_verfallen", "gestoppt": "nein_client_gestoppt"}.get(phase, "unbekannt")


def befund(a3_meldungsart: str, ids0: str, ref_zustellung: str, ref_subscription: str) -> str:
    """Drei getrennte Aussagen in einem Text (Readiness-Punkt 5)."""
    if ids0 == "keine_entscheidung":
        return ""
    nachweis = "metadatennachweis" if ids0 == "konsistent" else ("nur_unbekannter_block" if a3_meldungsart == "unknown" else "kein_block")
    empfang = "empfangen" if ref_zustellung in ("ja", "verspaetet") else "nicht_empfangen"
    erwartung = {"ja": "subscription_gueltig", "nein_verfallen": "subscription_verfallen",
                 "nein_client_gestoppt": "client_gestoppt"}.get(ref_subscription, "erwartung_unbekannt")
    return f"{nachweis}|{empfang}|{erwartung}"


def ergaenze_phasen(ent: pd.DataFrame, intervalle: list[tuple[str, int, int]]) -> pd.DataFrame:
    ent = ent.copy()
    ent["phase"] = [phase_von(int(t), intervalle) for t in ent["root_ns"]]
    ent["phase_bei_t_dec"] = [phase_von(int(t), intervalle) for t in ent["t_dec_ns"]]
    ent["ref_subscription"] = [zustellungserwartung(p) for p in ent["phase"]]
    ent["befund"] = [befund(str(m), str(i), str(zu), str(s)) for m, i, zu, s in
                     zip(ent["a3_meldungsart"], ent["IDS0"], ent["ref_zustellung"], ent["ref_subscription"])]
    return ent


# ----------------------------------------------------------------------------- Nachlieferung

def nachlieferung(ent: pd.DataFrame, api: pd.DataFrame, anker: pd.DataFrame, z: dict) -> pd.DataFrame:
    """Je Entscheidung ohne Zustellung: kam dieselbe Meldungsart nach der erneuten
    Subscription im Klartext an, ohne dass ein eigener Funkframe dieser Art in der
    Naehe liegt? Das ist eine NACHLIEFERUNG, keine Zustellung des Ereignisses."""
    spalten = ["root_id", "nachgeliefert", "t_nachlieferung_ns", "nachlieferung_verzug_s"]
    restart = z.get("t_restart_ready_ns")
    aus = []
    frames = anker[anker["anker_ns"].astype(str) != ""] if len(anker) else anker
    for _, e in ent.iterrows():
        row = {"root_id": e["root_id"], "nachgeliefert": False, "t_nachlieferung_ns": pd.NA, "nachlieferung_verzug_s": np.nan}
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
                continue  # Zustellung eines neuen Ereignisses derselben Art, keine Nachlieferung
            row.update({"nachgeliefert": True, "t_nachlieferung_ns": int(t), "nachlieferung_verzug_s": round((int(t) - root) / NS, 1)})
            break
        aus.append(row)
    return pd.DataFrame(aus, columns=spalten)


# ----------------------------------------------------------------------------- Kennzahlen

def enthaltung_bilanz(ent: pd.DataFrame, zelle: str) -> list[dict]:
    """Zusatzkennzahl K-1 je Phase und Variante. Nenner: Entscheidungen mit
    ref_sensormeldung = ja und ref_zustellung = nein."""
    aus = []
    phasen = ["alle"] + [p for p in E7_PHASEN if (ent["phase"] == p).any()]
    for phase in phasen:
        e = ent if phase == "alle" else ent[ent["phase"] == phase]
        ohne_alert = e[(e["IDS0"] == "keine_entscheidung") & (e["ref_sensormeldung"] == "ja") & (e["ref_zustellung"] == "nein")]
        for v in VARIANTEN:
            d = e[(e[v] != "keine_entscheidung")]
            nz = d[(d["ref_sensormeldung"] == "ja") & (d["ref_zustellung"] == "nein")]
            n = len(nz)
            z = {"zelle": zelle, "phase": phase, "variante": v, "entscheidungen": len(d),
                 "sensormeldungen_mit_alert": int((d["ref_sensormeldung"] == "ja").sum()),
                 "nichtzustellung_mit_alert": n,
                 "enthaltung_bei_nichtzustellung": int((nz[v] == "nicht_entscheidbar").sum()),
                 "alarm_bei_nichtzustellung": int((nz[v] == "alarm").sum()),
                 "konsistent_bei_nichtzustellung": int((nz[v] == "konsistent").sum()),
                 "nichtzustellung_ohne_alert": int(len(ohne_alert)),
                 "nachgeliefert": int(nz["nachgeliefert"].astype(bool).sum()) if "nachgeliefert" in nz else 0}
            z["anteil_enthaltung_bei_nichtzustellung"] = round(z["enthaltung_bei_nichtzustellung"] / n, 4) if n else np.nan
            z["anteil_alarm_bei_nichtzustellung"] = round(z["alarm_bei_nichtzustellung"] / n, 4) if n else np.nan
            aus.append(z)
    return aus


def indikator_latenz(zustand, z: dict, knoten: str = "", horizont_s: float = 600.0, schritt_s: float = 0.5) -> list[dict]:
    """Zeit von einer Referenzmarke bis zum ersten Indikatorzustand (passiv, kausal)."""
    faelle = [("verfall_beobachtet", z.get("t_verfall_beobachtet_ns"), "fehlerschleife"),
              ("client_stop_completed", z.get("t_stop_completed_ns"), "inaktiv"),
              ("client_restart_ready", z.get("t_restart_ready_ns"), "aktiv")]
    aus = []
    for name, t0, ziel in faelle:
        row = {"marke": name, "t_marke_ns": t0, "zielzustand": ziel, "zustand_vor_marke": "", "latenz_s": np.nan, "erreicht": False}
        if t0 is not None:
            row["zustand_vor_marke"] = zustand.a3_pfad(int(t0) - NS)
            if zustand.a3_pfad(int(t0)) == ziel and name == "client_restart_ready":
                row["latenz_s"], row["erreicht"] = 0.0, True
            else:
                t = int(t0)
                ende = int(t0) + int(horizont_s * NS)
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
    """Je Entscheidung und Variante: erwarteter gegen beobachteten Ausgang."""
    tab = {(r["phase"], r["variante"]): r for _, r in hyp.iterrows()}
    aus = []
    for _, e in ent.iterrows():
        for v in VARIANTEN:
            if e[v] == "keine_entscheidung":
                continue
            h = tab.get((e["phase"], v))
            if h is None:
                continue
            ausg = e[v]
            bew = e[f"bewertung_{v}"]
            erw_a = [x for x in str(h["erwarteter_ausgang"]).split("|") if x]
            erw_b = [x for x in str(h["erwartete_bewertung"]).split("|") if x]
            aus.append({"zelle": zelle, "condition": e["condition"], "run": e["run"], "root_id": e["root_id"],
                        "phase": e["phase"], "variante": v, "ausgang": ausg, "erwarteter_ausgang": h["erwarteter_ausgang"],
                        "bewertung": bew, "erwartete_bewertung": h["erwartete_bewertung"],
                        "treffer_ausgang": ausg in erw_a, "treffer_bewertung": (bew in erw_b) if erw_b else True})
    return pd.DataFrame(aus, columns=["zelle", "condition", "run", "root_id", "phase", "variante", "ausgang", "erwarteter_ausgang",
                                      "bewertung", "erwartete_bewertung", "treffer_ausgang", "treffer_bewertung"])


# ----------------------------------------------------------------------------- Eingaben aus dem Holdout-Pfad

def roots_aus_holdout(a1_roots: pd.DataFrame, modell: str = "lr", variante: str = "primary") -> pd.DataFrame:
    """A1-Alerts der finalen Artefakte (eval_holdout.werte_aus) in der Form von
    eingaben.a1_classifier: Roots mit Vorhersage != idle, B1_trigger-Unterdrueckung."""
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
