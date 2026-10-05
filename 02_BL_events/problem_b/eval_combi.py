#!/usr/bin/env python3
"""Problem B: der Auswertungspfad fuer den Stresstest E-COMBI.

Plan und Entscheidungen: docs/problem_b_combi_plan.md (C1 bis C7).

E-COMBI ist ein STRESSTEST, keine Modellwahl. Nichts an Merkmalen, Modellen,
Trainingsdaten, Regeln, D6, R1, B1_trigger, A3-Follow-up, strict/fallback
oder den A2-Generatoren wird aufgrund von COMBI geaendert.

WAS UEBERNOMMEN WIRD
    Der Pfad ist der des Holdouts: eval_holdout.werte_aus (Laden -> Bezug
    aller Baselines -> Stroeme ohne Referenz -> finale Artefakte und Regeln
    -> Zielereignisreferenz -> Kennzahlen), unveraendert importiert.
    eval_holdout.py wird nicht veraendert; der Holdout E-W-B-GEN wird hier
    nicht geladen und nicht neu gerechnet. Die Artefakte sind die des
    Manifests von GEN; hier wird nichts gelernt.

VARIANTEN (C2 bis C4; COMBI liegt in Konfiguration B)
    A1, A1+A2   primary (pooled) und secondary (B); LR, RF, D7; B0, B1_trigger
    A3          primary (Tabelle B+D) und secondary (Tabelle B)
    A1+A3       A1-LR und A3 derselben Variante; strict und fallback
    A2          G1 + RegelA2 primary und secondary; KEIN G2, KEIN G3
    Alle werden berichtet, keine wird ausgewaehlt.

ZUSATZANALYSEN (nur beschreibend; keine Schwelle wird daraus abgeleitet)
    1  Abstand zur unmittelbar vorigen Zielhandlung im Run, unabhaengig vom
       Sensor: < 4,5 s | 4,5 bis 34 s | > 34 s | erste Handlung des Runs.
       R1 selbst bleibt je Knoten und unveraendert
    2  aktiver Vibrationszustand laut Referenz (zwischen dem Beginn einer
       Erschuetterungsmeldung und ihrer Rueckstellung) gegen ausserhalb
    3  R1: Zielereignisse, deren Kandidat immediate_followup ist oder fehlt
    4  B1_trigger: unterdrueckte Zielereignisse, nicht unterdrueckte
       Rueckstellungen, einzeln
    5  A1+A3: Wettbewerb um A3-Kandidaten; kausale gegen gierige Zuordnung
       (nur Bericht; die Auswertung nutzt die eingefrorene gierige)
    6  A3-Follow-up-Regel gegen die Referenz

BETRIEBSARTEN
    --trockenlauf   (Standard) die Entwicklungsruns der Konfiguration B.
                    Prueft: Basistabellen bytegleich mit dem eingefrorenen
                    Trockenlauf des Holdout-Pfads, dessen Pruefungen, die
                    Zusatzanalysen, die Sperren. Keine Evaluation
    --oeffnen       E-COMBI. Nur diese Betriebsart laedt den Stresstest
    --technischer-rerun NAME   nach einem technischen Fehler (E7)

SICHERUNGEN
    - Pruefsummen des Manifests von GEN; COMBI-Protokollmanifest mit den
      Pruefsummen von eval_combi.py und eval_holdout.py: geoeffnet wird nur
      mit genau dem Code, der den Trockenlauf bestanden hat
    - bestandener, bytegleich wiederholter Trockenlauf; sauberer
      Arbeitsstand; Markierung COMBI_TAG auf dem aktuellen Commit
    - vor dem Laden: genau die erwarteten Runs im Run-Index, alle
      Eingabedateien vorhanden, Long-Poll-Mitschnitt im Ordner des Runs
      (lokaler Client). Bei Abweichung Abbruch, keine Anpassung
    - combi/oeffnung.json wird geschrieben, bevor E-COMBI geladen wird
    - nach dem Schreiben der Oeffnung, vor jeder Entscheidung: Verkehr auf
      tcp_8444 vorhanden (lokaler Client). Ob die App geschlossen war, ist am
      Verkehr nicht ohne neue Schwelle pruefbar; Konfiguration B stammt aus
      der Aufnahmedokumentation (C1)

AUSGABE unter pipeline_output/holdout/
    combi_manifest.json     Protokollmanifest (vom Trockenlauf geschrieben)
    combi_trockenlauf/      Trockenlauf: Tabellen, pruefungen.csv, protokoll.json
    combi/                  E-COMBI: oeffnung.json, die neun Tabellen des
                            Pfads und die Zusatztabellen
    Zusatztabellen: ziele.csv, ziel_ausgaenge.csv, zusatz_abstand.csv,
    zusatz_vibration.csv, zusatz_r1.csv, zusatz_b1.csv,
    zusatz_fusion_zuordnung.csv, zusatz_a3_folge.csv
"""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import eval_holdout as eh
from eval_holdout import (FUSIONSVARIANTEN, HAUPTMODELL, PROBLEM_B, REGELN, TOLERANZ_NS, ae, kern,
                          sha256, wilson)
from regeln_fusion import konkurrenz, paare, paare_kausal

COMBI = "E-COMBI"
ERWARTETE_RUNS = ("run01",)               # C1: tatsaechlich aufgenommen wurde nur run01
KONFIGURATION = "B"                       # C1: App geschlossen, lokaler Client aktiv
# Zusatzanalyse 1: feste Grenzen (C6). 4,5 s ist die Kontextlaenge von R1; 34 s
# liegt knapp ueber dem Ende des Rueckstellungsfensters von B1_trigger (33,6 s).
# Nur zur Beschreibung.
ABSTAND_GRENZEN_S = (4.5, 34.0)
ABSTAND_GRUPPEN = ("erste Handlung", "unter 4,5 s", "4,5 bis 34 s", "ueber 34 s")

AUSGABE_WURZEL = eh.HOLDOUT_DIR
COMBI_DIR = AUSGABE_WURZEL / "combi"
TROCKEN_DIR = AUSGABE_WURZEL / "combi_trockenlauf"
PROTOKOLL_JSON = TROCKEN_DIR / "protokoll.json"
OEFFNUNG_JSON = COMBI_DIR / "oeffnung.json"
COMBI_MANIFEST_JSON = AUSGABE_WURZEL / "combi_manifest.json"
EINGEFRORENER_TROCKENLAUF = eh.TROCKEN_DIR / "protokoll.json"
COMBI_TAG = "problem-b-combi-bereit"
CODE = ("eval_combi.py", "eval_holdout.py")
SICHTEN = {
    "A1": {"varianten": ["primary", "secondary"], "modelle": ["lr", "rf", "d7"],
           "ausgaenge": list(REGELN)},
    "A1+A2": {"varianten": ["primary", "secondary"], "modelle": ["lr", "rf", "d7"],
              "ausgaenge": list(REGELN)},
    "A3": {"varianten": ["primary", "secondary"], "modelle": ["regel"], "ausgaenge": ["A3"]},
    "A1+A3": {"varianten": ["primary", "secondary"], "modelle": [HAUPTMODELL],
              "ausgaenge": list(FUSIONSVARIANTEN)},
    "A2": {"varianten": ["primary", "secondary"], "modelle": ["regel"],
           "ausgaenge": ["G1+RegelA2"]},
}
KOPF = ["sicht", "variante", "modell", "ausgang"]


# =============================================================================
# SICHERUNGEN
# =============================================================================

def combi_manifest(basis_sha: str) -> dict:
    """Das Protokollmanifest: was fuer COMBI feststeht, mit den Pruefsummen
    des Codes. Enthaelt keine Zeit, damit es reproduzierbar ist."""
    code_dir = Path(__file__).resolve().parent
    return {
        "zweck": "Stresstest E-COMBI; keine Modellwahl, nichts wird gelernt",
        "basis_manifest_sha256": basis_sha,
        "code_sha256": {datei: sha256(code_dir / datei) for datei in CODE},
        "bedingung": COMBI, "erwartete_runs": list(ERWARTETE_RUNS),
        "konfiguration": KONFIGURATION,
        "abstand_grenzen_s": list(ABSTAND_GRENZEN_S),
        "sichten": SICHTEN,
        "nicht_gerechnet": ["A2: G2", "A2: G3"],
        "markierung": COMBI_TAG,
    }


def hindernisse_oeffnung(aktuell: dict, gespeichert: dict | None, protokoll: dict | None,
                         arbeitsstand_sauber: bool, tags_am_commit: list[str]) -> list[str]:
    """Was dem Oeffnen von E-COMBI entgegensteht (leer = nichts). aktuell:
    das Protokollmanifest aus dem jetzigen Code; gespeichert: das vom
    Trockenlauf geschriebene."""
    aus = []
    if gespeichert is None:
        aus.append("kein COMBI-Protokollmanifest (Trockenlauf fehlt)")
    elif gespeichert != aktuell:
        aus.append("Code, Manifest oder Festlegungen haben sich seit dem Trockenlauf geaendert")
    if protokoll is None:
        aus.append("kein Protokoll eines Trockenlaufs")
    else:
        if not protokoll.get("bestanden"):
            aus.append("der Trockenlauf ist nicht bestanden")
        if protokoll.get("combi_manifest") != aktuell:
            aus.append("der Trockenlauf gehoert zu einem anderen Stand")
        if not protokoll.get("wiederholung_bytegleich"):
            aus.append("der Trockenlauf wurde nicht bytegleich wiederholt")
    if not arbeitsstand_sauber:
        aus.append("der Arbeitsstand ist nicht sauber (uncommittete Aenderungen)")
    if COMBI_TAG not in tags_am_commit:
        aus.append(f"der aktuelle Commit traegt die Markierung {COMBI_TAG} nicht")
    return aus


def vorpruefung() -> list[str]:
    """Vor dem Laden: genau die erwarteten Runs, alle Eingabedateien, lokaler
    Client laut Ordner des Runs. Prueft nur Vorhandensein; liest ausser dem
    Run-Index keinen Inhalt."""
    runs = sorted(r["run"] for r in kern.lies_tabelle(kern.RUN_INDEX_CSV)
                  if r["condition"] == COMBI and r["usable"] == "True")
    if runs != sorted(ERWARTETE_RUNS):
        return [f"{COMBI}: im Run-Index stehen die Runs {runs}, erwartet {list(ERWARTETE_RUNS)}"]
    aus = eh.fehlende_eingaben([COMBI])
    if not aus:
        for run in runs:
            if not list(eh.rohdaten_verzeichnis(COMBI, run).glob("longpoll*.jsonl")):
                aus.append(f"{COMBI}/{run}: kein Long-Poll-Mitschnitt im Ordner des Runs - "
                           f"nicht Konfiguration {KONFIGURATION} (lokaler Client fehlt)")
    return aus


def hat_lokalen_client(condition: str, run: str) -> bool:
    """Verkehr auf tcp_8444 im aufbereiteten eth0-Mitschnitt des Runs."""
    x = kern.lade_kanal(eh.PREPARED_ETH_DIR / condition / run / f"{condition}_{run}_ETH0.csv")
    return bool(((x["tcp_srcport"] == "8444") | (x["tcp_dstport"] == "8444")).any())


# =============================================================================
# ZUSATZANALYSEN
# =============================================================================

def einheiten(t: dict):
    """Je Ergebniszeile (Sicht, Variante, Modell, Ausgang) die Einheiten mit
    der Spalte alert - dieselbe Aufteilung wie in eval_holdout.werte_aus."""
    a1, a3, a1a3, a2 = t["a1_roots"], t["a3_kandidaten"], t["a1a3_roots"], t["a2_kandidaten"]
    for (sicht, variante, modell), g in a1.groupby(["sicht", "variante", "modell"], sort=False):
        for regel in REGELN:
            yield (sicht, variante, modell, regel), g.assign(alert=g[regel])
    for variante in SICHTEN["A3"]["varianten"]:
        yield ("A3", variante, "regel", "A3"), a3[a3["variante"] == variante]
    for variante in SICHTEN["A1+A3"]["varianten"]:
        g = a1a3[a1a3["variante"] == variante]
        for fusion in FUSIONSVARIANTEN:
            yield ("A1+A3", variante, HAUPTMODELL, fusion), g.assign(alert=g[fusion])
    for variante in SICHTEN["A2"]["varianten"]:
        yield ("A2", variante, "regel", "G1+RegelA2"), a2[a2["variante"] == variante]


def zielereignisse(anker: pd.DataFrame) -> pd.DataFrame:
    """Je Zielereignis mit Funkframe: Abstand zur unmittelbar vorigen
    Zielhandlung im Run (gleich welcher Sensor) und Vibrationszustand laut
    Referenz."""
    mit = anker[anker["anker_ns"] != ""].assign(ns=lambda x: x["anker_ns"].astype("int64"))
    zeilen = []
    for (cond, run), g in mit.groupby(["condition", "run"], sort=False):
        ziele = g[g["ist_ziel"]].sort_values("ns")
        erschuetterung = g[g["event_class"].str.startswith("shock")]
        beginn = np.sort(erschuetterung.loc[erschuetterung["event_role"] != "restore", "ns"]
                         .to_numpy())
        ende = np.sort(erschuetterung.loc[erschuetterung["event_role"] == "restore", "ns"]
                       .to_numpy())
        davor = None
        for z in ziele.itertuples():
            abstand = None if davor is None else (z.ns - davor) / 1e9
            gruppe = (ABSTAND_GRUPPEN[0] if abstand is None
                      else ABSTAND_GRUPPEN[1] if abstand < ABSTAND_GRENZEN_S[0]
                      else ABSTAND_GRUPPEN[2] if abstand <= ABSTAND_GRENZEN_S[1]
                      else ABSTAND_GRUPPEN[3])
            letzter_beginn = beginn[beginn < z.ns].max() if (beginn < z.ns).any() else None
            aktiv = bool(letzter_beginn is not None
                         and not ((ende > letzter_beginn) & (ende < z.ns)).any())
            zeilen.append({
                "condition": cond, "run": run, "event_id": z.event_id, "klasse": z.klasse,
                "anchor_status": z.anchor_status, "t_rel_s": z.t_rel_s,
                "abstand_vorige_zielhandlung_s": "" if abstand is None else round(abstand, 3),
                "abstand_gruppe": gruppe, "vibration_aktiv": aktiv,
                "seit_beginn_erschuetterung_s": round((z.ns - letzter_beginn) / 1e9, 3)
                if aktiv else ""})
            davor = z.ns
    return pd.DataFrame(zeilen, columns=[
        "condition", "run", "event_id", "klasse", "anchor_status", "t_rel_s",
        "abstand_vorige_zielhandlung_s", "abstand_gruppe", "vibration_aktiv",
        "seit_beginn_erschuetterung_s"])


def gruppiert(ausgaenge: pd.DataFrame, spalte: str) -> pd.DataFrame:
    zeilen = []
    for schluessel, g in ausgaenge.groupby(KOPF + [spalte], sort=False):
        n, kand, richtig = len(g), int(g["hat_kandidat"].sum()), int(g["richtig"].sum())
        von, bis = wilson(richtig, n)
        zeilen.append(dict(zip(KOPF + [spalte], schluessel)) | {
            "zielereignisse": n, "mit_kandidat": kand, "richtig": richtig,
            "recall": round(richtig / n, 4), "recall_wilson_von": round(von, 4),
            "recall_wilson_bis": round(bis, 4),
            "alert_falsche_klasse": int(((g["alert"] != "") & ~g["richtig"]).sum()),
            "kein_alert": int((g["alert"] == "").sum())})
    return pd.DataFrame(zeilen, columns=KOPF + [
        spalte, "zielereignisse", "mit_kandidat", "richtig", "recall", "recall_wilson_von",
        "recall_wilson_bis", "alert_falsche_klasse", "kein_alert"])


def zusatzanalysen(t: dict) -> dict[str, pd.DataFrame]:
    """Die sechs beschreibenden Zusatzanalysen aus den Tabellen des Pfads."""
    anker = t["anker_voll"]
    ziele = zielereignisse(anker)
    sicher = ziele[ziele["anchor_status"] == "ok"]

    # --- je Ergebniszeile und sicherem Zielereignis: Kandidat, Alert, richtig ---
    teile = []
    for kopf, e in einheiten(t):
        am_ziel = e[e["herkunft"] == "ziel"].drop_duplicates("gt_primaer_id").set_index(
            "gt_primaer_id")["alert"]
        z = sicher[["condition", "run", "event_id", "klasse", "abstand_gruppe",
                    "vibration_aktiv"]].copy()
        z["hat_kandidat"] = z["event_id"].isin(am_ziel.index).to_numpy()
        z["alert"] = z["event_id"].map(am_ziel).fillna("").to_numpy()
        z["richtig"] = (z["alert"] == z["klasse"]).to_numpy()
        for name, wert in zip(reversed(KOPF), reversed(kopf)):
            z.insert(0, name, wert)
        teile.append(z)
    ausgaenge = pd.concat(teile, ignore_index=True)

    # --- 3. R1 ---
    k1 = t["a1_strom"]
    am_frame = {(c, r, int(ns)): rolle for c, r, ns, rolle in zip(
        k1["condition"], k1["run"], k1["kandidat_ns"], k1["r1_rolle"])}
    mit = anker[anker["ist_ziel"] & (anker["anker_ns"] != "")]
    r1 = pd.DataFrame([{
        "condition": z.condition, "run": z.run, "event_id": z.event_id, "klasse": z.klasse,
        "anchor_status": z.anchor_status, "t_rel_s": z.t_rel_s,
        "a1_kandidat_am_anker": (z.condition, z.run, int(z.anker_ns)) in am_frame,
        "r1_rolle": am_frame.get((z.condition, z.run, int(z.anker_ns)), "")}
        for z in mit.itertuples()],
        columns=["condition", "run", "event_id", "klasse", "anchor_status", "t_rel_s",
                 "a1_kandidat_am_anker", "r1_rolle"])

    # --- 4. B1_trigger ---
    a1 = t["a1_roots"]
    b1 = pd.concat([
        a1[(a1["herkunft"] == "ziel") & a1["b1_unterdrueckt"].astype(bool)].assign(
            art="ziel_unterdrueckt"),
        a1[(a1["herkunft"] == "folge_restore") & (a1["B1_trigger"] != "")].assign(
            art="rueckstellung_nicht_unterdrueckt")], ignore_index=True)[
        ["sicht", "variante", "modell", "art", "condition", "run", "kandidat_id", "t_rel_s",
         "vorhersage", "zweiter_52_vorhanden", "gt_typ"]]

    # --- 5. A1+A3: Wettbewerb, kausale gegen gierige Zuordnung ---
    roots, a3 = t["roots"], t["a3_kandidaten"]
    a3 = a3[a3["variante"] == SICHTEN["A3"]["varianten"][0]]
    zeilen = []
    for (cond, run), g in roots.groupby(["condition", "run"], sort=False):
        t_root = sorted(g["kandidat_ns"].astype("int64").tolist())
        t_a3 = sorted(a3.loc[(a3["condition"] == cond) & (a3["run"] == run), "kandidat_ns"]
                      .astype("int64").tolist())
        gierig = paare(t_root, t_a3, TOLERANZ_NS)
        zeilen.append({"condition": cond, "run": run, "roots": len(t_root),
                       "a3_kandidaten": len(t_a3), "zugeordnet": len(gierig)}
                      | konkurrenz(t_root, t_a3, TOLERANZ_NS)
                      | {"kausal_abweichend": paare_kausal(t_root, t_a3, TOLERANZ_NS) != gierig,
                         "kausal_sofort_abweichend": paare_kausal(
                             t_root, t_a3, TOLERANZ_NS, sofort=True) != gierig})
    zuordnung = pd.DataFrame(zeilen, columns=[
        "condition", "run", "roots", "a3_kandidaten", "zugeordnet",
        "a3_kandidaten_bei_mehreren_roots", "roots_im_wettbewerb_um_einen_a3_kandidaten",
        "roots_mit_mehreren_a3_kandidaten", "kausal_abweichend", "kausal_sofort_abweichend"])

    # --- 6. A3-Follow-up-Regel gegen die Referenz ---
    k3 = t["a3_kandidaten"]
    k3 = k3[~k3["gt_typ"].str.startswith("ziel_unsicher")]
    folge = (k3.groupby(["variante", "meldungsart", "gt_typ", "a3_rolle"], sort=True).size()
             .rename("kandidaten").reset_index())

    return {"ziele": ziele, "ziel_ausgaenge": ausgaenge,
            "zusatz_abstand": gruppiert(ausgaenge, "abstand_gruppe"),
            "zusatz_vibration": gruppiert(ausgaenge, "vibration_aktiv"),
            "zusatz_r1": r1, "zusatz_b1": b1, "zusatz_fusion_zuordnung": zuordnung,
            "zusatz_a3_folge": folge}


def werte_aus(bedingungen: list[str], mit_baselines: bool, manifest: dict, aus_dir: Path) -> tuple[dict, dict]:
    """Der eingefrorene Pfad des Holdouts und die Zusatzanalysen."""
    t = eh.werte_aus(bedingungen, mit_baselines, manifest, aus_dir)
    z = zusatzanalysen(t)
    for name, tabelle in z.items():
        tabelle.to_csv(aus_dir / f"{name}.csv", index=False, lineterminator="\n")
    return t, z


# =============================================================================
# TROCKENLAUF
# =============================================================================

def pruefe_trockenlauf(t: dict, z: dict, manifest: dict, aus_dir: Path) -> pd.DataFrame:
    zeilen = []

    def merke(nummer: str, name: str, ok: bool, einzelheit: str) -> None:
        zeilen.append({"pruefung": nummer, "name": name, "bestanden": bool(ok),
                       "einzelheit": einzelheit})

    # K1: derselbe Pfad wie der eingefrorene B-Trockenlauf des Holdouts
    frozen = json.loads(EINGEFRORENER_TROCKENLAUF.read_text(encoding="utf-8"))
    soll = {n: s for n, s in frozen["ausgaben_sha256"].items() if n != "pruefungen.csv"}
    ist = {n: sha256(aus_dir / n) for n in soll}
    merke("K1", "Basistabellen bytegleich mit dem eingefrorenen Trockenlauf des Holdout-Pfads "
                "(Stroeme, Regeln, Artefakte, Vorhersagen, Kennzahlen)",
          ist == soll and frozen["manifest_sha256"] == sha256(eh.MANIFEST_JSON)
          and len(soll) == 9,
          f"{sum(ist[n] == soll[n] for n in soll)} von {len(soll)} Tabellen")
    # K2: die Gleichheitspruefungen des Holdout-Pfads gegen die eingefrorenen Tabellen
    p = eh.pruefe_trockenlauf(t, manifest)
    merke("K2", "Pruefungen des Holdout-Pfads gegen die eingefrorenen Entwicklungstabellen",
          bool(p["bestanden"].all()), f"{int(p['bestanden'].sum())} von {len(p)} bestanden")
    # K3: Zusatz 1 und 2 zerlegen die Kennzahlen vollstaendig
    kz = t["kennzahlen"].set_index(KOPF)
    for nummer, name in (("K3a", "zusatz_abstand"), ("K3b", "zusatz_vibration")):
        s = z[name].groupby(KOPF)[["zielereignisse", "mit_kandidat", "richtig"]].sum()
        s = s.reindex(kz.index)
        ok = ((s["zielereignisse"] == kz["zielereignisse"])
              & (s["mit_kandidat"] == kz["ziele_mit_kandidat"])
              & (s["richtig"] == kz["alerts_richtig"]))
        merke(nummer, f"{name}: Summe ueber die Gruppen = Kennzahlen jeder Ergebniszeile",
              bool(ok.all()), f"{int(ok.sum())} von {len(ok)} Ergebniszeilen")
    ziele = z["ziele"]
    erwartet = ziele["abstand_vorige_zielhandlung_s"].replace("", np.nan).astype(float)
    gruppe = np.where(erwartet.isna(), ABSTAND_GRUPPEN[0],
                      np.where(erwartet < ABSTAND_GRENZEN_S[0], ABSTAND_GRUPPEN[1],
                               np.where(erwartet <= ABSTAND_GRENZEN_S[1], ABSTAND_GRUPPEN[2],
                                        ABSTAND_GRUPPEN[3])))
    je_run = ziele.groupby(["condition", "run"]).cumcount() == 0
    merke("K3c", "Abstand: je Run genau eine erste Handlung, Gruppen nach den festen Grenzen",
          bool((gruppe == ziele["abstand_gruppe"]).all()
               and (je_run == erwartet.isna()).all()),
          f"{len(ziele)} Zielereignisse, Gruppen "
          f"{ziele['abstand_gruppe'].value_counts().to_dict()}")
    # K4: R1 gegen die eingefrorene Tabelle
    laeufe = set(zip(t["laeufe"]["condition"], t["laeufe"]["run"]))
    gt = pd.read_csv(PROBLEM_B / "kandidaten_gt.csv", keep_default_na=False)
    gt = gt[[x in laeufe for x in zip(gt["condition"], gt["run"])]]
    soll_folge = int(((gt["r1_rolle"] == "immediate_followup")
                      & gt["gt_typ"].str.startswith("ziel")).sum())
    r1 = z["zusatz_r1"]
    ist_folge = int((r1["r1_rolle"] == "immediate_followup").sum())
    merke("K4", "R1: Zielereignisse als immediate_followup wie in kandidaten_gt.csv; jedes "
                "Ziel hat einen A1-Kandidaten am Anker",
          ist_folge == soll_folge and bool(r1["a1_kandidat_am_anker"].all()),
          f"immediate_followup {ist_folge} (eingefroren {soll_folge}), ohne Kandidat "
          f"{int((~r1['a1_kandidat_am_anker']).sum())} von {len(r1)}")
    # K5: B1-Liste passt zu den Kennzahlen
    b1 = z["zusatz_b1"]
    n_rest = b1[b1["art"] == "rueckstellung_nicht_unterdrueckt"].groupby(
        ["sicht", "variante", "modell"]).size()
    soll_rest = t["kennzahlen"][t["kennzahlen"]["ausgang"] == "B1_trigger"].set_index(
        ["sicht", "variante", "modell"])["rueckstellungen_gemeldet"]
    ok = (n_rest.reindex(soll_rest.index).fillna(0).astype(int) == soll_rest)
    merke("K5", "B1_trigger: einzeln gelistete nicht unterdrueckte Rueckstellungen = Kennzahlen",
          bool(ok.all()), f"{int(ok.sum())} von {len(ok)} Zeilen; unterdrueckte Ziele gelistet: "
                          f"{int((b1['art'] == 'ziel_unterdrueckt').sum())}")
    # K6: Zuordnungs-QC wie im Freeze von A1+A3
    q = z["zusatz_fusion_zuordnung"]
    qc = pd.read_csv(PROBLEM_B / "fusion_a1a3" / "zuordnung_qc.csv")
    qc = qc[qc["auswertung"] == manifest["holdout"]["konfiguration"]].iloc[0]
    ist = {"runs": len(q), "roots": int(q["roots"].sum()),
           "a3_kandidaten": int(q["a3_kandidaten"].sum()),
           "zugeordnet": int(q["zugeordnet"].sum()),
           "a3_kandidaten_bei_mehreren_roots": int(q["a3_kandidaten_bei_mehreren_roots"].sum()),
           "roots_im_wettbewerb_um_einen_a3_kandidaten": int(
               q["roots_im_wettbewerb_um_einen_a3_kandidaten"].sum()),
           "roots_mit_mehreren_a3_kandidaten": int(q["roots_mit_mehreren_a3_kandidaten"].sum()),
           "runs_kausal_abweichend": int(q["kausal_abweichend"].sum()),
           "runs_kausal_sofort_abweichend": int(q["kausal_sofort_abweichend"].sum())}
    merke("K6", "A1+A3: Wettbewerb und kausale Zuordnung = fusion_a1a3/zuordnung_qc.csv",
          all(int(qc[s]) == v for s, v in ist.items()), json.dumps(ist))
    # K7: Follow-up-Tabelle vollstaendig
    k3 = t["a3_kandidaten"]
    n = int((~k3["gt_typ"].str.startswith("ziel_unsicher")).sum())
    merke("K7", "A3-Follow-up gegen Referenz: jeder Kandidat genau einmal",
          int(z["zusatz_a3_folge"]["kandidaten"].sum()) == n, f"{n} Kandidaten")
    # K8: Sperren
    aktuell = combi_manifest(sha256(eh.MANIFEST_JSON))
    gut = {"bestanden": True, "combi_manifest": aktuell, "wiederholung_bytegleich": True}
    anders = aktuell | {"abstand_grenzen_s": [1.0, 2.0]}
    faelle = {
        "ohne Protokollmanifest": hindernisse_oeffnung(aktuell, None, gut, True, [COMBI_TAG]),
        "geaenderter Stand": hindernisse_oeffnung(aktuell, anders, gut, True, [COMBI_TAG]),
        "ohne Protokoll": hindernisse_oeffnung(aktuell, aktuell, None, True, [COMBI_TAG]),
        "nicht bestanden": hindernisse_oeffnung(aktuell, aktuell, gut | {"bestanden": False},
                                                True, [COMBI_TAG]),
        "Protokoll zu anderem Stand": hindernisse_oeffnung(
            aktuell, aktuell, gut | {"combi_manifest": anders}, True, [COMBI_TAG]),
        "nicht wiederholt": hindernisse_oeffnung(
            aktuell, aktuell, gut | {"wiederholung_bytegleich": False}, True, [COMBI_TAG]),
        "unsauberer Arbeitsstand": hindernisse_oeffnung(aktuell, aktuell, gut, False, [COMBI_TAG]),
        "ohne Markierung": hindernisse_oeffnung(aktuell, aktuell, gut, True, [eh.HOLDOUT_TAG]),
    }
    frei = hindernisse_oeffnung(aktuell, aktuell, gut, True, [COMBI_TAG])
    merke("K8", "Sperren greifen", all(len(h) == 1 for h in faelle.values()) and not frei,
          "; ".join(f"{n}: {'gesperrt' if h else 'OFFEN'}" for n, h in faelle.items())
          + f"; alles erfuellt: {'frei' if not frei else 'gesperrt'}")
    return pd.DataFrame(zeilen)


# =============================================================================
# AUFRUF
# =============================================================================

def ausgaben_summen(verzeichnis: Path) -> dict[str, str]:
    return {p.name: sha256(p) for p in sorted(verzeichnis.glob("*.csv"))}


def drucke(t: dict, z: dict) -> None:
    def zeige(tabelle: pd.DataFrame) -> None:
        print(tabelle.to_string(index=False).replace("\n", "\n   ").join(["   ", ""]))

    zeige(t["kennzahlen"][KOPF + ["zielereignisse", "klassensatz", "candidate_recall", "alerts",
                                  "alerts_richtig", "fehlalarme", "macro_f1_observed"]])
    haupt = z["zusatz_abstand"]
    haupt = haupt[(haupt["variante"] == "primary") & haupt["modell"].isin([HAUPTMODELL, "regel"])
                  & ~haupt["ausgang"].isin(["B0"])]
    print("   Zusatz 1 (primary, Hauptzeilen): richtig / Zielereignisse nach Abstand zur vorigen "
          "Zielhandlung")
    zeige(haupt.assign(zelle=haupt["richtig"].astype(str) + "/"
                       + haupt["zielereignisse"].astype(str))
          .pivot(index=["sicht", "ausgang"], columns="abstand_gruppe", values="zelle")
          .reindex(columns=[g for g in ABSTAND_GRUPPEN if g in set(haupt["abstand_gruppe"])])
          .reset_index())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    gruppe = parser.add_mutually_exclusive_group()
    gruppe.add_argument("--trockenlauf", action="store_true", help="nur Entwicklungsruns (Standard)")
    gruppe.add_argument("--oeffnen", action="store_true", help="E-COMBI auswerten")
    parser.add_argument("--technischer-rerun", metavar="NAME", default="",
                        help="nach einem technischen Fehler (E7): eigene Ausgabe, die "
                             "urspruengliche bleibt")
    argumente = parser.parse_args()
    manifest, basis_sha = eh.pruefe_manifest()
    if manifest["holdout"]["konfiguration"] != KONFIGURATION:
        raise SystemExit("ABBRUCH: Die Artefakte des Manifests gehoeren zu einer anderen "
                         "Konfiguration als der Stresstest.")
    aktuell = combi_manifest(basis_sha)

    if not argumente.oeffnen:
        if argumente.technischer_rerun:
            raise SystemExit("--technischer-rerun gibt es nur mit --oeffnen")
        bedingungen = sorted(c for c in ae.ENTWICKLUNGSSATZ if c.split("-")[-1] == KONFIGURATION)
        if COMBI in bedingungen or set(bedingungen) & set(ae.AUSGESCHLOSSEN):
            raise ValueError("Ausgeschlossene Aufnahme im Trockenlauf")
        print(f"TROCKENLAUF COMBI-Pfad (keine Evaluation): {', '.join(bedingungen)} und die "
              f"Baselines der Konfiguration {KONFIGURATION}\n   Manifest {basis_sha[:16]}",
              flush=True)
        if eh.fehlende_eingaben(bedingungen):
            raise SystemExit("ABBRUCH: " + "; ".join(eh.fehlende_eingaben(bedingungen)))
        t, z = werte_aus(bedingungen, True, manifest, TROCKEN_DIR)
        if set(t["laeufe"]["condition"]) & set(ae.AUSGESCHLOSSEN):
            raise ValueError("Ausgeschlossene Aufnahme geladen")
        pruefungen = pruefe_trockenlauf(t, z, manifest, TROCKEN_DIR)
        pruefungen.to_csv(TROCKEN_DIR / "pruefungen.csv", index=False, lineterminator="\n")
        summen = ausgaben_summen(TROCKEN_DIR)
        vorher = (json.loads(PROTOKOLL_JSON.read_text(encoding="utf-8"))
                  if PROTOKOLL_JSON.exists() else None)
        bestanden = bool(pruefungen["bestanden"].all())
        wiederholt = bool(vorher is not None and vorher.get("bestanden")
                          and vorher.get("combi_manifest") == aktuell
                          and vorher.get("ausgaben_sha256") == summen)
        COMBI_MANIFEST_JSON.write_text(json.dumps(aktuell, indent=2, ensure_ascii=False) + "\n",
                                       encoding="utf-8")
        PROTOKOLL_JSON.write_text(json.dumps({
            "bestanden": bestanden, "combi_manifest": aktuell,
            "wiederholung_bytegleich": wiederholt and bestanden,
            "laeufe": sorted(t["laeufe"]["condition"] + "/" + t["laeufe"]["run"]),
            "ausgaben_sha256": summen,
            "zeit": datetime.datetime.now().isoformat(timespec="seconds"),
        }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"\n{len(t['laeufe'])} Runs. Pruefungen:")
        for p in pruefungen.itertuples():
            print(f"   {'OK  ' if p.bestanden else 'FEHL'} {p.pruefung:<4}{p.name}: "
                  f"{p.einzelheit}")
        print(f"   {'OK  ' if wiederholt else '--  '} K9  zweiter Lauf bytegleich: "
              f"{'ja' if wiederholt else 'noch kein identischer frueherer Lauf zu diesem Stand'}")
        print("\nKennzahlen des Trockenlaufs (die Artefakte haben diese Runs gesehen):")
        drucke(t, z)
        print(f"\n   {TROCKEN_DIR}")
        if not bestanden:
            raise SystemExit(1)
        return

    # ---------------------------------------------------------------- E-COMBI
    gespeichert = (json.loads(COMBI_MANIFEST_JSON.read_text(encoding="utf-8"))
                   if COMBI_MANIFEST_JSON.exists() else None)
    protokoll = (json.loads(PROTOKOLL_JSON.read_text(encoding="utf-8"))
                 if PROTOKOLL_JSON.exists() else None)
    sauber = eh.git("status", "--porcelain") == ""
    commit = eh.git("rev-parse", "HEAD")
    tags = eh.git("tag", "--points-at", "HEAD").split()
    geoeffnet = json.loads(OEFFNUNG_JSON.read_text(encoding="utf-8")) if OEFFNUNG_JSON.exists() \
        else None
    if argumente.technischer_rerun:
        if geoeffnet is None:
            raise SystemExit("ABBRUCH: Ein technischer Rerun setzt eine Oeffnung voraus.")
        if geoeffnet["basis_manifest_sha256"] != basis_sha or not sauber:
            raise SystemExit("ABBRUCH: Technischer Rerun nur mit demselben Manifest und "
                             "sauberem Arbeitsstand.")
        aus_dir = AUSGABE_WURZEL / f"combi_technischer_rerun_{argumente.technischer_rerun}"
        if aus_dir.exists():
            raise SystemExit(f"ABBRUCH: {aus_dir.name} existiert bereits.")
        hindernisse, art_des_laufs = [], "technischer Rerun"
    elif geoeffnet is None:
        hindernisse = hindernisse_oeffnung(aktuell, gespeichert, protokoll, sauber, tags)
        aus_dir, art_des_laufs = COMBI_DIR, "erste Oeffnung"
    else:
        hindernisse = [] if sauber else ["der Arbeitsstand ist nicht sauber"]
        if geoeffnet["basis_manifest_sha256"] != basis_sha:
            hindernisse.append("E-COMBI wurde mit einem anderen Manifest geoeffnet")
        if geoeffnet.get("status") != "abgeschlossen":
            hindernisse.append("die Oeffnung wurde begonnen und nicht abgeschlossen; nur ein "
                               "technischer Rerun ist moeglich (E7)")
        aus_dir, art_des_laufs = AUSGABE_WURZEL / "combi_reproduktion", "Reproduktion"
    hindernisse += vorpruefung()
    if hindernisse:
        raise SystemExit("ABBRUCH, E-COMBI bleibt zu; es wurde nichts geschrieben:\n   - "
                         + "\n   - ".join(hindernisse))
    kopf = {"art": art_des_laufs, "bedingung": COMBI, "erwartete_runs": list(ERWARTETE_RUNS),
            "konfiguration": KONFIGURATION, "commit": commit, "tags": tags,
            "basis_manifest_sha256": basis_sha, "code_sha256": aktuell["code_sha256"],
            "zeit": datetime.datetime.now().isoformat(timespec="seconds")}
    aus_dir.mkdir(parents=True, exist_ok=True)
    vermerk = OEFFNUNG_JSON if geoeffnet is None else aus_dir / "lauf.json"
    vermerk.write_text(json.dumps(kopf | {"status": "begonnen"}, indent=2) + "\n",
                       encoding="utf-8")
    print(f"STRESSTEST {COMBI}: {art_des_laufs}\n   Commit {commit[:12]}, Manifest "
          f"{basis_sha[:16]}", flush=True)
    # Konfiguration: lokaler Client am Verkehr, bevor irgendetwas entschieden wird
    ohne_client = [run for run in ERWARTETE_RUNS if not hat_lokalen_client(COMBI, run)]
    if ohne_client:
        vermerk.write_text(json.dumps(kopf | {
            "status": "abgebrochen: kein Verkehr auf tcp_8444, nicht Konfiguration "
                      + KONFIGURATION}, indent=2) + "\n", encoding="utf-8")
        raise SystemExit(f"ABBRUCH: {COMBI} {ohne_client} ohne Verkehr des lokalen Clients - "
                         f"nicht Konfiguration {KONFIGURATION}. Nichts ausgewertet.")
    t, z = werte_aus([COMBI], False, manifest, aus_dir)
    geladen = sorted(t["laeufe"]["condition"] + "/" + t["laeufe"]["run"])
    if geladen != sorted(f"{COMBI}/{run}" for run in ERWARTETE_RUNS) \
            or set(t["laeufe"]["konfiguration"]) != {KONFIGURATION} \
            or not t["laeufe"]["mit_a3"].all():
        raise SystemExit(f"ABBRUCH: geladen wurde {geladen}, nicht die erwartete Aufnahme.")
    summen = ausgaben_summen(aus_dir)
    vermerk.write_text(json.dumps(kopf | {"status": "abgeschlossen", "laeufe": geladen,
                                          "ausgaben_sha256": summen}, indent=2) + "\n",
                       encoding="utf-8")
    if art_des_laufs == "Reproduktion":
        gleich = summen == geoeffnet["ausgaben_sha256"]
        print(f"   Reproduktion bytegleich mit der ersten Oeffnung: {'ja' if gleich else 'NEIN'}")
        if not gleich:
            raise SystemExit(1)
    print(f"\n{len(t['laeufe'])} Runs. Kennzahlen:")
    drucke(t, z)
    print(f"\n   {aus_dir}")


if __name__ == "__main__":
    main()
