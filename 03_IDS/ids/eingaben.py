#!/usr/bin/env python3
"""Loader der FF2-Eingaben und Referenzen. Alles nur lesend aus 02_BL_events.

Drei Schichten (Spezifikation v1, Abschnitt D):
    R  echte Referenz: Sensormeldung (events_anker, Anker ok), Zustellung
       (api_events, Client-Log), Pfadverfuegbarkeit je Zyklus (Client-Log)
    S  passiv geschaetzte IDS-Eingaben: A1-Alerts (meldungen.csv), A1-Oracle-
       Roots (als Eingabevariante aus R), A3-Kandidaten (kandidaten_roh.csv),
       A3-Oracle-Ereignisse (als Eingabevariante aus R), Frames
    I  Interventionen (E2) werden in entscheider.py angewandt, nicht hier.
"""

##Das Wort Oracle bedeutet hier: Wir ersetzen die normalerweise fehleranfällige Rekonstruktion versuchsweise durch das bekannte Referenzergebnis.
##Es bedeutet nicht, dass ein reales IDS solche Informationen besitzen würde.
##Bezug zu FF2.3: Diese Datei ermöglicht es, gezielt Fehler der Zigbee- oder IP-Rekonstruktion auszublenden. 
## Dadurch können wir analysieren, welche Stufe für welche nachgelagerten Fehler verantwortlich ist.
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .konfig import (A1_SCHEMA, A1_VARIANTE, A3_ALERTS_OOF, A3_KANDIDATEN_GT, A3_KANDIDATEN_ROH, A3_RUNS, A3_TABELLE,
                     A3_TABELLE_FALTEN, API_EVENTS, AUSWERTUNG, BL_ROOT, DATASET_ROOT, EVENTS_ANKER, KANDIDATEN_GT, MELDUNGEN,
                     NICHT_ENTWICKLUNG, PREPARED_ETH_DIR, PREPARED_ZIGBEE_DIR, RUN_INDEX, SENSORDIENSTE, ZIELKLASSEN)
from analyse_kern import lade_kanal  # noqa: E402  (Pfad von konfig gesetzt)

#Auswahl der 27 B-/D-Runs
def runs() -> pd.DataFrame:
    """Die 27 Runs mit A3-Sicht (B und D), je Run einmal, mit Gueltigkeitsfenster."""
    r = pd.read_csv(A3_RUNS)
    r = r[(r["auswertung"] == AUSWERTUNG) & (r["rolle"] == "test")]
    r = r[~r["condition"].isin(NICHT_ENTWICKLUNG)]
    ri = pd.read_csv(RUN_INDEX)[["condition", "run", "valid_from_ns", "valid_to_ns", "valid_duration_s", "zigbee_first_ns"]]
    r = r.merge(ri, on=["condition", "run"], validate="one_to_one")
    r["dauer_h"] = r["dauer_s"] / 3600
    assert r.groupby(["condition", "run"]).size().max() == 1
    return r[["condition", "run", "konfiguration", "aufnahmeart", "dauer_h", "valid_from_ns", "valid_to_ns",
              "valid_duration_s", "zigbee_first_ns"]].sort_values(["condition", "run"]).reset_index(drop=True)


def _nur_runs(df: pd.DataFrame, r: pd.DataFrame) -> pd.DataFrame:
    erlaubt = set(zip(r["condition"], r["run"]))
    return df[[x in erlaubt for x in zip(df["condition"], df["run"])]].copy()

#Lädt die tatsächlichen A1-Classifier-Ergebnisse-->	Zigbee-Roots mit gemeldeten und unterdrückten Alerts
def a1_classifier(r: pd.DataFrame, modell: str = "lr") -> pd.DataFrame:
    """A1-Alerts der eingefrorenen Pipeline: Roots mit Vorhersage != idle, nicht
    durch B1_trigger unterdrueckt (dedup/meldungen.csv, Schema pooled)."""
    m = pd.read_csv(MELDUNGEN, keep_default_na=False)
    m = m[(m["schema"] == A1_SCHEMA) & (m["modell"] == modell) & (m["variante"] == A1_VARIANTE)]
    m = _nur_runs(m[~m["condition"].isin(NICHT_ENTWICKLUNG)], r)
    m["gemeldet"] = m["gemeldet"].astype(str) == "True"
    m["unterdrueckt"] = m["unterdrueckt"].astype(str) == "True"
    aus = pd.DataFrame({
        "quelle": "classifier_" + modell, "condition": m["condition"], "run": m["run"], "root_id": m["kandidat_id"],
        "root_ns": m["kandidat_ns"].astype("int64"), "klasse": m["vorhersage"], "alert": m["gemeldet"],
        "unterdrueckt": m["unterdrueckt"], "knoten_im_run": m["knoten_im_run"], "herkunft": m["herkunft"],
        "gt_typ": m["gt_typ"], "gt_klasse": m["gt_klasse"], "gt_primaer_id": m["gt_primaer_id"]})
    return aus.sort_values(["condition", "run", "root_ns"]).reset_index(drop=True)


def anker(r: pd.DataFrame) -> pd.DataFrame:
    """Referenz R: alle Sensormeldungen (entschluesselte Statuswechsel) der B/D-Runs
    mit Ankerstatus, Ereignisart (primaer | folge_induziert | folge_restore)."""
    a = pd.read_csv(EVENTS_ANKER, keep_default_na=False)
    a = _nur_runs(a[~a["condition"].isin(NICHT_ENTWICKLUNG)], r)
    a = a[a["anker_ns"] != ""].copy()
    a["anker_ns"] = a["anker_ns"].astype("int64")
    return a.sort_values(["condition", "run", "anker_ns"]).reset_index(drop=True)

#Erzeugt eine ideale A1-Ereignisfolge aus sicheren Referenzankern	-->Idealisierte Zigbee-Eingabe
def a1_oracle(r: pd.DataFrame) -> pd.DataFrame:
    """A1-Oracle-Roots: Sensormeldungen der vier Zielklassen mit sicherem Anker.
    Induzierte Erschuetterungen (<= 4,5 s nach Fensterbewegung) und Rueckstellungen
    sind keine Alerts (Analog zu R1 bzw. zur bekannten Rueckstellung), werden aber
    als Roots mit alert = False gefuehrt, damit die Population vergleichbar bleibt."""
    a = anker(r)
    a = a[a["anchor_status"] == "ok"].copy()
    klasse = a["event_class"].replace({"shock_standalone": "shock", "shock_from_open": "shock", "shock_from_close": "shock"})
    alert = (a["ereignisart"] == "primaer") & klasse.isin(ZIELKLASSEN)
    aus = pd.DataFrame({
        "quelle": "oracle", "condition": a["condition"], "run": a["run"], "root_id": a["event_id"],
        "root_ns": a["anker_ns"], "klasse": np.where(a["ereignisart"] == "folge_restore", "restore", klasse),
        "alert": alert, "unterdrueckt": ~alert, "knoten_im_run": "", "herkunft": np.where(alert, "ziel", a["ereignisart"]),
        "gt_typ": np.where(alert, "ziel:" + klasse, a["ereignisart"]), "gt_klasse": klasse,
        "gt_primaer_id": a["primaer_event_id"]})
    return aus.sort_values(["condition", "run", "root_ns"]).reset_index(drop=True)


def a3_tabelle() -> dict[int, str]:
    t = pd.read_csv(A3_TABELLE)
    return {int(n): str(k) for n, k in zip(t["nutzlast_vom"], t["meldungsart"])}

#Lädt die IP-Kandidaten und ordnet bekannte Nutzlastlängen zu -->	Tatsächliche A3-Eingabe
def a3_detektor(r: pd.DataFrame, tabelle: str = "oof") -> pd.DataFrame:
    """A3-Kandidaten des Generators lp_zyklus (ohne Referenz), je Run einmal.

    tabelle = "oof" (primaer, Protokoll v2 14.5): Meldungsart aus problem_b/a3/alerts.csv,
              d. h. aus der Tabelle der Falte, in der der Run im Test liegt (nie aus dem Run selbst
              gelernt); vorher prueft a3_oof_zuordnung() die Zuordnung je Run auf Leakage.
    tabelle = "in_sample" (nur Diagnose): Meldungsart aus der finalen Nutzlasttabelle, die aus
              denselben B/D-Entwicklungsruns gelernt wurde; 'unknown' sonst."""
    if tabelle not in ("oof", "in_sample"):
        raise ValueError(f"tabelle muss 'oof' oder 'in_sample' sein, nicht {tabelle!r}")
    k = pd.read_csv(A3_KANDIDATEN_ROH, keep_default_na=False)
    k = k[(k["auswertung"] == AUSWERTUNG) & (k["rolle"] == "test")]
    k = _nur_runs(k[~k["condition"].isin(NICHT_ENTWICKLUNG)], r)
    if tabelle == "in_sample":
        tab = a3_tabelle()
        art = [tab.get(int(n), "unknown") for n in k["nutzlast_vom"]]
    else:
        a3_oof_zuordnung(r)                      # bricht bei jeder Unstimmigkeit ab
        a = pd.read_csv(A3_ALERTS_OOF, keep_default_na=False)
        a = a[(a["auswertung"] == AUSWERTUNG) & (a["rolle"] == "test")]
        je_id = dict(zip(a["kandidat_id"], a["meldungsart"]))
        art = [je_id[i] for i in k["kandidat_id"]]
    aus = pd.DataFrame({
        "quelle": "detektor" if tabelle == "oof" else "detektor_insample", "condition": k["condition"], "run": k["run"],
        "a3_id": k["kandidat_id"], "a3_ns": k["kandidat_ns"].astype("int64"), "entscheidbar_ns": k["entscheidbar_ns"].astype("int64"),
        "nutzlast": k["nutzlast_vom"].astype(int), "meldungsart": art, "sonderintervall": k["sonderintervall"]})
    return aus.sort_values(["condition", "run", "a3_ns"]).reset_index(drop=True)


def a3_oof_zuordnung(r: pd.DataFrame) -> pd.DataFrame:
    """Je E0-Run: Run -> Testfalte -> Trainingsruns -> Tabelle der Falte -> Kandidaten -> OOF-Meldungsart.

    Prueft ohne Toleranz (Abbruch bei jeder Abweichung):
      1. jeder Run liegt im Schema 'B+D combined' in genau einer Falte im Test und ist kein Trainingsrun dieser Falte;
      2. die Tabelle der Falte (tabelle.csv) laesst sich aus den Trainingskandidaten der Falte mit Zielreferenz
         (kandidaten_gt.csv, rolle 'train') exakt nachrechnen, und kein Trainingskandidat stammt aus einem Testrun;
      3. die Testkandidaten in alerts.csv sind genau die Kandidaten des Runs in kandidaten_roh.csv, und ihre
         Meldungsart ist die der Faltentabelle.
    Rueckgabe: eine Zeile je Run (fuer output/e0_a3_oof_zuordnung.csv)."""
    from eval_a3 import ART_AUS_GT                # noqa: E402 (02_BL_events/problem_b, Pfad von konfig gesetzt)
    from regeln_a3 import A3Tabelle               # noqa: E402

    laeufe = pd.read_csv(A3_RUNS)
    laeufe = laeufe[laeufe["auswertung"] == AUSWERTUNG]
    gt = pd.read_csv(A3_KANDIDATEN_GT, keep_default_na=False)
    gt = gt[gt["auswertung"] == AUSWERTUNG]
    tab = pd.read_csv(A3_TABELLE_FALTEN)
    tab = tab[tab["auswertung"] == AUSWERTUNG]
    al = pd.read_csv(A3_ALERTS_OOF, keep_default_na=False)
    al = al[(al["auswertung"] == AUSWERTUNG) & (al["rolle"] == "test")]
    roh = pd.read_csv(A3_KANDIDATEN_ROH, keep_default_na=False)
    roh = roh[(roh["auswertung"] == AUSWERTUNG) & (roh["rolle"] == "test")]
    final = a3_tabelle()

    faltentabelle: dict[int, dict[int, str]] = {}
    for f, g in gt.groupby("falte"):
        train = g[(g["rolle"] == "train") & g["gt_typ"].isin(ART_AUS_GT)]
        testruns = set(zip(laeufe[(laeufe["falte"] == f) & (laeufe["rolle"] == "test")]["condition"],
                           laeufe[(laeufe["falte"] == f) & (laeufe["rolle"] == "test")]["run"]))
        if set(zip(train["condition"], train["run"])) & testruns:
            raise SystemExit(f"LEAKAGE: Trainingskandidaten der Falte {f} stammen aus Testruns")
        neu = A3Tabelle(train["nutzlast_vom"].astype(int).tolist(), train["gt_typ"].map(ART_AUS_GT).tolist()).tabelle
        alt = {int(n): str(a) for n, a in zip(tab[tab["falte"] == f]["nutzlast_vom"], tab[tab["falte"] == f]["meldungsart"])}
        if {int(k): v for k, v in neu.items()} != alt:
            raise SystemExit(f"Faltentabelle {f} laesst sich aus den Trainingskandidaten nicht nachrechnen: {neu} != {alt}")
        faltentabelle[int(f)] = alt

    zeilen = []
    for c, run in zip(r["condition"], r["run"]):
        t = laeufe[(laeufe["condition"] == c) & (laeufe["run"] == run) & (laeufe["rolle"] == "test")]
        if len(t) != 1:
            raise SystemExit(f"{c}/{run}: nicht genau einmal im Test des Schemas {AUSWERTUNG} ({len(t)})")
        f = int(t["falte"].iloc[0])
        train = laeufe[(laeufe["falte"] == f) & (laeufe["rolle"] == "train")]
        if ((train["condition"] == c) & (train["run"] == run)).any():
            raise SystemExit(f"LEAKAGE: {c}/{run} ist Test- und Trainingsrun der Falte {f}")
        k = roh[(roh["condition"] == c) & (roh["run"] == run)]
        a = al[(al["condition"] == c) & (al["run"] == run)]
        if set(k["kandidat_id"]) != set(a["kandidat_id"]) or (a["falte"].astype(int) != f).any():
            raise SystemExit(f"{c}/{run}: OOF-Kandidaten passen nicht zu kandidaten_roh.csv bzw. zur Testfalte")
        soll = [faltentabelle[f].get(int(n), "unknown") for n in a["nutzlast_vom"]]
        if list(a["meldungsart"]) != soll:
            raise SystemExit(f"{c}/{run}: OOF-Meldungsart weicht von der Tabelle der Falte {f} ab")
        abw = [i for i, n, m in zip(a["kandidat_id"], a["nutzlast_vom"], a["meldungsart"]) if final.get(int(n), "unknown") != m]
        zeilen.append({"condition": c, "run": run, "falte": f, "kennung_bezug": t["kennung_bezug"].iloc[0],
                       "trainingsruns": len(train), "trainingsruns_liste": ";".join(sorted(train["condition"] + "/" + train["run"])),
                       "tabelle_falte": ";".join(f"{n}:{m}" for n, m in sorted(faltentabelle[f].items())),
                       "kandidaten": len(a), "unknown_oof": int((a["meldungsart"] == "unknown").sum()),
                       "abweichend_zur_finalen_tabelle": ";".join(abw), "leakage_geprueft": True})
    return pd.DataFrame(zeilen)

#Erzeugt ideale A3-Ereignisse aus Klartextreferenzen -->	Idealisierte IP-Eingabe
def a3_oracle(r: pd.DataFrame) -> pd.DataFrame:
    """Referenz R / Eingabevariante: Klartext-Zustellungen an den Client
    (api_events.csv, nur Sensordienste), Empfangszeit = Pi-Systemzeit."""
    a = pd.read_csv(API_EVENTS, keep_default_na=False)
    a = _nur_runs(a[~a["condition"].isin(NICHT_ENTWICKLUNG)], r)
    a = a[(a["kind"] == "sensor_report") & a["service"].isin(SENSORDIENSTE)].copy()
    art = np.where(a["service"] == "LatestMotion", "motion",
                   np.where(a["service"] == "ShutterContact", np.where(a["state_value"] == "OPEN", "window_open", "window_close"),
                            np.where(a["state_value"] == "VIBRATION_DETECTED", "shock", "restore")))
    aus = pd.DataFrame({
        "quelle": "oracle", "condition": a["condition"], "run": a["run"], "a3_id": a["condition"] + "_" + a["run"] + "_api_" + a["received_epoch_ns"].astype(str),
        "a3_ns": a["received_epoch_ns"].astype("int64"), "entscheidbar_ns": a["received_epoch_ns"].astype("int64"),
        "nutzlast": -1, "meldungsart": art, "sonderintervall": ""})
    return aus.sort_values(["condition", "run", "a3_ns"]).reset_index(drop=True)

#Liest die Antworten des lokalen API-Clients-->	Referenz des Clientzustands
def client_zyklen(r: pd.DataFrame) -> pd.DataFrame:
    """Referenz R fuer die Pfadverfuegbarkeit: jede Long-Poll-Antwort des Clients
    (received_epoch, Pi-Systemzeit) mit Kennzeichen Ergebnis / Fehlerantwort."""
    zeilen = []
    for c, run in zip(r["condition"], r["run"]):
        gruppe = "baselines" if c.startswith("B-") else "events"
        for p in sorted((DATASET_ROOT / gruppe / c / run).glob("longpoll_events*.jsonl")):
            with p.open(encoding="utf-8") as fh:
                for line in fh:
                    try:
                        d = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    resp = d.get("response", [])
                    fehler = any(isinstance(x, dict) and "error" in x for x in resp) if isinstance(resp, list) else "error" in d
                    ergebnis = any(isinstance(x, dict) and x.get("result") for x in resp) if isinstance(resp, list) else False
                    zeilen.append({"condition": c, "run": run, "t_ns": int(round(float(d["received_epoch"]) * 1e9)),
                                   "fehlerantwort": bool(fehler), "mit_ergebnis": bool(ergebnis)})
    return pd.DataFrame(zeilen).sort_values(["condition", "run", "t_ns"]).reset_index(drop=True)

#Lädt Ethernet-Frames eines Runs	Daten für Qualitätsindikatoren
def eth_frames(condition: str, run: str) -> pd.DataFrame:
    return lade_kanal(PREPARED_ETH_DIR / condition / run / f"{condition}_{run}_ETH0.csv")

#Lädt Zigbee-Frames eines Runs	Daten für Qualitätsindikatoren
def zigbee_frames(condition: str, run: str) -> pd.DataFrame:
    return lade_kanal(PREPARED_ZIGBEE_DIR / condition / run / f"{condition}_{run}_ZIGBEE.csv")


def eingabedateien() -> list[Path]:
    return [MELDUNGEN, KANDIDATEN_GT, A3_KANDIDATEN_ROH, A3_RUNS, A3_TABELLE, EVENTS_ANKER, API_EVENTS, RUN_INDEX,
            BL_ROOT / "problem_b" / "regeln_fusion.py", A3_TABELLE_FALTEN, A3_ALERTS_OOF, A3_KANDIDATEN_GT]
