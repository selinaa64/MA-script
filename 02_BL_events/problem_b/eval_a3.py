#!/usr/bin/env python3
"""Problem B, Sicht A3: Regel und Auswertung auf dem Kandidatenstrom.

Der Strom (build_candidates_a3.py) entsteht ohne Referenz. Hier wird

    1  die Referenz NACHTRAEGLICH angehaengt (nur zum Lernen der Tabelle in
       den Trainingsruns und zum Bewerten der Testruns),
    2  je Falte die Regeltabelle aus den Trainingsruns gelernt (regeln_a3.
       A3Tabelle, die Regel RegelA3 aus Problem A),
    3  auf die Testruns angewandt, mit der Follow-up-Regel (A3Folge),
    4  getrennt nach B, D und 'B+D combined' ausgewertet.
Kein Modell, keine Schwelle, nichts wird an den Ergebnissen eingestellt.

REFERENZ UND ZUORDNUNG
    Zielereignis  eine von Hand ausgeloeste und gelabelte Handlung
                  (labels.csv): Fenster auf, Fenster zu, Bewegung,
                  eigenstaendige Erschuetterung. In B und D sind das 120.
    Zigbee-Anker  der Funkframe der Meldung (events_anker.csv, aus dem
                  entschluesselten Zigbee-Mitschnitt). Die Ankertabelle
                  verbindet Label und Frame in B und D ueber die Liste der
                  API-Meldungen. Damit die API nicht als unabhaengige
                  Referenz gilt, wird die Zuordnung hier ein zweites Mal
                  OHNE API gebildet (Label -> naechstes Zigbee-Ereignis
                  passender Art, dieselbe gierige Regel und dieselbe
                  Toleranz LABEL_TOLERANZ_S wie in build_eval_reference.py)
                  und mit der Ankertabelle verglichen
                  (label_zigbee_pruefung.csv).
    A3-Kandidat   gehoert zu einem Anker, wenn sein Block hoechstens
                  KOPPLUNG_TOLERANZ_S (D6, +-0,5 s) vor oder nach dem Anker
                  beginnt. Gierig nach dem kleinsten Abstand; jeder Kandidat
                  und jeder Anker hoechstens einmal. Die API-Zeit geht nicht
                  ein.
    Folgemeldungen (induzierte Erschuetterung, Rueckstellung): Die
                  Ankertabelle bestimmt ihre Art in B und D aus der Folge der
                  API-Meldungen. Dieselbe Bestimmung wird hier allein aus den
                  entschluesselten Zigbee-Ereignissen wiederholt (dieselbe
                  Funktion classify_episodes aus build_eval_reference.py, die
                  in A und C ohnehin die Referenz bildet) und Frame fuer
                  Frame verglichen (folge_zigbee_pruefung.csv).
    Stimmt die Zuordnung Label -> Zigbee nicht in jedem Run mit der
    Ankertabelle ueberein, bricht die Auswertung ab.
    gt_typ je Kandidat: ziel:<klasse> | ziel_unsicher:<klasse> (Anker mit
    unsicherem Zeitpunkt) | folge_induziert | folge_restore | ohne_referenz
    (Ereignisaufnahme, kein Anker in der Toleranz) | baseline.
    Kandidaten und Zielereignisse mit unsicherem Anker gehen in keine
    zusammengefasste Kennzahl ein; sie stehen einzeln in unsicher.csv.

KANDIDATEN- UND ALERT-QUALITAET SIND GETRENNT
    Generator     Zielereignisse mit Kandidat (Candidate Recall), Kandidaten
                  je Zielereignis, Fehlkandidaten je Stunde. Ein Kandidat mit
                  unbekannter Nutzlast (z. B. die Fehlerschleife des Clients
                  in B-LONG) loest keinen Alert aus, bleibt aber ein
                  Fehlkandidat des Generators. Fehlkandidaten je Stunde mit
                  und ohne Sonderintervalle.
    Ereignisebene Recall, Precision, F1 je Zielklasse und ihr Mittel
                  (Macro-F1 der vier Zielklassen; kein Fuenf-Klassen-Mass),
                  Fehlalarme nach Herkunft, Alerts je Stunde auf den
                  Baselines, Alerts je Zielereignis, Latenz.
    Latenz        entscheidbar_ns minus Zigbee-Anker: vom Funkframe bis der
                  Block des Long-Polls abgeschlossen ist. Das ist eine
                  UNKORRIGIERTE Latenz ueber zwei Uhren: entscheidbar_ns
                  liegt auf der Systemzeit des Pi, der Anker auf der Zeit des
                  Sniffers, die der Systemzeit vorauslaeuft
                  (docs/clock_drift_qc.md). Die Kennzahlen bleiben
                  unkorrigiert. Als reine Sensitivitaet steht in
                  latenz_drift.csv dieselbe Latenz mit den Varianten V0 bis
                  V3 der Drift-QC (Anker auf Systemzeit umgerechnet); an
                  Kandidaten, Zuordnung und Alerts aendert das nichts.

AUSGABE unter pipeline_output/problem_b/a3/
    kandidaten_gt.csv          Strom mit den Spalten gt_*
    tabelle.csv                Regeltabelle je Auswertung und Falte
    tabelle_alle_entwicklungsruns.csv  Tabelle aus allen Entwicklungsruns
                               (fuer den Freeze; damit wird hier nichts bewertet)
    alerts.csv                 jeder Kandidat der Testruns: Meldungsart,
                               Rolle (alert | followup | restore | abstain)
    generator.csv              Kennzahlen des Generators
    klassen.csv                Recall, Precision, F1 je Zielklasse
    fehlalarme.csv             Alerts, die kein richtig gemeldetes Ziel sind
    unknown.csv                Kandidaten ohne Tabelleneintrag
    uebergaenge.csv            Paare aufeinanderfolgender Kandidaten
    unsicher.csv               Kandidaten an Ankern mit unsicherem Zeitpunkt
    label_zigbee_pruefung.csv  Label -> Zigbee-Ereignis ohne API
    folge_zigbee_pruefung.csv  Art der Folgemeldungen allein aus Zigbee
    latenz_drift.csv           Latenz mit den Driftvarianten V0 bis V3
    zusammenfassung.csv        je Auswertung die wichtigsten Zahlen
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import DATASET_ROOT, OUTPUT_ROOT, PREPARED_DIR

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "NEW_analysis_captures"))
from analyse_kern import KOPPLUNG_TOLERANZ_S, lies_tabelle
from analyse_drift_sensitivitaet import lade_varianten, zu_systemzeit
from analyze_events import ereignisart

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "prepare"))
from build_eval_reference import classify_episodes

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "features"))
from build_windows import AUSGESCHLOSSEN, NACH_NS, ZIELKLASSE, lade_runs

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_candidates_a3 import A3_DIR, AUSWERTUNG, KANDIDATEN_CSV, RUNS_CSV
from regeln_a3 import UNKNOWN, ZIELALERTS, A3Folge, A3Tabelle

ANKER_CSV = OUTPUT_ROOT / "analysis_new" / "events" / "events_anker.csv"
ZIGBEE_EVENTS_CSV = PREPARED_DIR / "ground_truth" / "zigbee_events.csv"
TOLERANZ_NS = int(KOPPLUNG_TOLERANZ_S * 1e9)
FOLGE_NS = NACH_NS                 # 4,5 s, die Kontextlaenge von R1 (regeln_a3.py)
LABEL_TOLERANZ_S = 15.0            # MATCH_TOLERANCE_S in prepare/build_eval_reference.py
# Handlung im Label -> Zigbee-Ereignis (Dienst, Zustand)
LABEL_ZU_ZIGBEE = {"window_open": ("ShutterContact", "OPEN"),
                   "window_close": ("ShutterContact", "CLOSED"),
                   "motion": ("LatestMotion", "MOTION"),
                   "shock": ("VibrationSensor", "VIBRATION_DETECTED")}
ART_AUS_GT = {"ziel:window_open": "window_open", "ziel:window_close": "window_close",
              "ziel:motion": "motion", "ziel:shock": "shock", "folge_induziert": "shock",
              "folge_restore": "restore"}
REIHENFOLGE = list(AUSWERTUNG.values())
DRIFT_VARIANTEN = ("V0", "V1", "V2", "V3")


def gierig(paare: list[tuple[float, int, int]]) -> dict[int, int]:
    """Engstes Paar zuerst; jede Seite hoechstens einmal. Rueckgabe: links -> rechts."""
    links, rechts, aus = set(), set(), {}
    for _, i, j in sorted(paare):
        if i in links or j in rechts:
            continue
        links.add(i)
        rechts.add(j)
        aus[i] = j
    return aus


def pruefe_label_zigbee(anker: pd.DataFrame) -> pd.DataFrame:
    """Label -> Zigbee-Ereignis ohne die API, verglichen mit der Ankertabelle."""
    zb = pd.DataFrame(lies_tabelle(ZIGBEE_EVENTS_CSV))
    zb = zb[~zb["condition"].isin(AUSGESCHLOSSEN)]
    ziele = anker[anker["ist_ziel"]]
    zeilen = []
    for (cond, run), g in ziele.groupby(["condition", "run"]):
        labels = [z for z in lies_tabelle(DATASET_ROOT / "events" / cond / run / "labels.csv")
                  if z["action"] in LABEL_ZU_ZIGBEE]
        z = zb[(zb["condition"] == cond) & (zb["run"] == run)].reset_index(drop=True)
        paare = []
        for i, lab in enumerate(labels):
            t = float(lab["epoch"]) * 1e9
            dienst, zustand = LABEL_ZU_ZIGBEE[lab["action"]]
            for j, e in z[(z["service"] == dienst) & (z["state_value"] == zustand)].iterrows():
                d = abs(int(e["frame_epoch_ns"]) - t) / 1e9
                if d <= LABEL_TOLERANZ_S:
                    paare.append((d, i, j))
        zuordnung = gierig(paare)
        direkt = {int(z.loc[j, "frame_epoch_ns"]) for j in zuordnung.values()}
        tabelle = {int(a) for a in g["anker_ns"] if a != ""}
        zeilen.append({"condition": cond, "run": run, "labels": len(labels),
                       "zielereignisse_ankertabelle": len(g),
                       "labels_mit_zigbee_ereignis": len(zuordnung),
                       "gleicher_frame_wie_ankertabelle": len(direkt & tabelle),
                       "identisch": direkt == tabelle and len(labels) == len(g)})
    return pd.DataFrame(zeilen)


def pruefe_folgen_zigbee(anker: pd.DataFrame) -> pd.DataFrame:
    """Art jeder Meldung allein aus den entschluesselten Zigbee-Ereignissen
    (classify_episodes), verglichen mit der Ankertabelle am selben Frame.
    Eine Zeile je Anker mit Frame."""
    zb = pd.DataFrame(lies_tabelle(ZIGBEE_EVENTS_CSV))
    zb = zb[~zb["condition"].isin(AUSGESCHLOSSEN) & (zb["kind"] == "sensor_report")]
    zeilen = []
    for (cond, run), g in anker[anker["anker_ns"] != ""].groupby(["condition", "run"]):
        z = zb[(zb["condition"] == cond) & (zb["run"] == run)].copy()
        z["t"] = z["frame_epoch_ns"].astype("int64")
        z = z.sort_values("t")
        meldungen = [{"service": s, "state_value": v, "received_epoch_ns": t}
                     for s, v, t in zip(z["service"], z["state_value"], z["t"])]
        je_frame = {}
        for m, e in zip(meldungen, classify_episodes(meldungen)):
            je_frame.setdefault(m["received_epoch_ns"], []).append(
                (e["event_class"], e["event_role"]))
        for a in g.itertuples(index=False):
            aus_zigbee = je_frame.get(int(a.anker_ns), [])
            zeilen.append({
                "condition": cond, "run": run, "event_id": a.event_id,
                "anker_ns": a.anker_ns, "anchor_status": a.anchor_status,
                "ereignisart_ankertabelle": a.ereignisart,
                "klasse_ankertabelle": f"{a.event_class}:{a.event_role}",
                "klasse_aus_zigbee": "|".join(f"{k}:{r}" for k, r in aus_zigbee),
                "ereignisart_aus_zigbee": "|".join(sorted({ereignisart(k, r)
                                                           for k, r in aus_zigbee})),
                "frame_in_zigbee_referenz": bool(aus_zigbee),
                "gleich": (a.event_class, a.event_role) in aus_zigbee})
    return pd.DataFrame(zeilen)


def haenge_referenz_an(strom: pd.DataFrame, anker: pd.DataFrame) -> pd.DataFrame:
    """gt_* je Kandidat. Die Zuordnung haengt nur an (Run, Zeit des
    Kandidaten); sie wird je Run einmal gebildet und auf alle Zeilen des Runs
    uebertragen."""
    mit = anker[anker["anker_ns"] != ""].assign(anker_ns=lambda x: x["anker_ns"].astype("int64"))
    je_run_anker = {k: g.reset_index(drop=True) for k, g in mit.groupby(["condition", "run"])}
    gt = {}
    for (cond, run), g in strom.drop_duplicates(["condition", "run", "kandidat_ns"]).groupby(
            ["condition", "run"]):
        zeiten = g["kandidat_ns"].to_numpy()
        a = je_run_anker.get((cond, run))
        zuordnung, paare = {}, []
        if a is not None:
            for j, t in enumerate(a["anker_ns"].to_numpy()):
                for i in np.flatnonzero(np.abs(zeiten - t) <= TOLERANZ_NS):
                    paare.append((abs(int(zeiten[i]) - int(t)), int(i), j))
            zuordnung = gierig(paare)
        for i, t in enumerate(zeiten):
            if i in zuordnung:
                r = a.loc[zuordnung[i]]
                if r["ist_ziel"]:
                    typ = (("ziel:" if r["anchor_status"] == "ok" else "ziel_unsicher:")
                           + ZIELKLASSE[r["event_class"]])
                    primaer = r["event_id"]
                else:
                    typ, primaer = r["ereignisart"], r["primaer_event_id"]
                gt[(cond, run, int(t))] = {
                    "gt_typ": typ, "gt_event_id": r["event_id"], "gt_primaer_id": primaer,
                    "gt_anker_ns": int(r["anker_ns"]),
                    "gt_versatz_s": round((int(t) - int(r["anker_ns"])) / 1e9, 4)}
            else:
                naechster = (np.abs(a["anker_ns"].to_numpy() - t).min() / 1e9
                             if a is not None and len(a) else np.nan)
                gt[(cond, run, int(t))] = {
                    "gt_typ": "ohne_referenz" if a is not None else "baseline",
                    "gt_event_id": "", "gt_primaer_id": "", "gt_anker_ns": "",
                    "gt_versatz_s": "",
                    "gt_naechster_anker_s": round(float(naechster), 3)
                    if not np.isnan(naechster) else ""}
    spalten = pd.DataFrame([gt[(c, r, int(t))] for c, r, t in zip(
        strom["condition"], strom["run"], strom["kandidat_ns"])], index=strom.index)
    # Baselines haben keine Anker; Ereignisruns ohne Anker gibt es nicht
    spalten.loc[strom["aufnahmeart"] == "baseline", "gt_typ"] = "baseline"
    return pd.concat([strom, spalten.fillna("")], axis=1)


def kennwerte(alerts: pd.DataFrame, ziele: pd.DataFrame) -> list[dict]:
    """Recall, Precision, F1 je Zielklasse. alerts: Kandidaten der Testruns
    ohne ziel_unsicher; ziele: Zielereignisse (Anker ok) der Testruns."""
    richtig = alerts[(alerts["gt_typ"].str.startswith("ziel:"))
                     & (alerts["alert"] == alerts["gt_typ"].str.removeprefix("ziel:"))]
    zeilen = []
    for k in ZIELALERTS:
        n = int((ziele["klasse"] == k).sum())
        tp = int((richtig["alert"] == k).sum())
        gemeldet = int((alerts["alert"] == k).sum())
        r = tp / n if n else float("nan")
        p = tp / gemeldet if gemeldet else 0.0
        zeilen.append({"klasse": k, "zielereignisse": n, "richtig_gemeldet": tp,
                       "alerts_der_klasse": gemeldet, "recall": round(r, 4),
                       "precision": round(p, 4),
                       "f1": round(2 * p * r / (p + r), 4) if p + r else 0.0})
    return zeilen


def main() -> None:
    def drucke(t: pd.DataFrame | pd.Series) -> None:
        print(t.to_string(na_rep="-").replace("\n", "\n   ").join(["   ", ""]))

    strom = pd.read_csv(KANDIDATEN_CSV, keep_default_na=False)
    roh = strom.copy()
    runs = pd.read_csv(RUNS_CSV)
    if set(strom["condition"]) & set(AUSGESCHLOSSEN):
        raise ValueError("Ausgeschlossene Aufnahme im Kandidatenstrom")
    anker = pd.DataFrame(lies_tabelle(ANKER_CSV))
    if set(anker["condition"]) & set(AUSGESCHLOSSEN):
        raise ValueError("Ausgeschlossene Aufnahme in der Ankertabelle")
    anker = anker[anker["konfiguration"].isin(["B", "D"])].reset_index(drop=True)
    anker["ist_ziel"] = (anker["ereignisart"] == "primaer") & anker["event_class"].isin(ZIELKLASSE)
    anker["klasse"] = anker["event_class"].map(ZIELKLASSE)

    # --- 0. Zielereignisse: Label -> Zigbee ohne API ---
    pruefung = pruefe_label_zigbee(anker)
    pruefung.to_csv(A3_DIR / "label_zigbee_pruefung.csv", index=False, lineterminator="\n")
    if not pruefung["identisch"].all():
        raise SystemExit(
            "ABBRUCH: Die Zuordnung Label -> Zigbee-Ereignis ohne API weicht von der "
            "Ankertabelle ab in "
            + ", ".join(f"{r.condition}/{r.run}" for r in pruefung[~pruefung["identisch"]]
                        .itertuples())
            + ". Die Zielereignisse sind damit nicht unabhaengig von der API bestimmt; "
              "siehe label_zigbee_pruefung.csv.")
    folgen = pruefe_folgen_zigbee(anker)
    folgen.to_csv(A3_DIR / "folge_zigbee_pruefung.csv", index=False, lineterminator="\n")

    # --- 1. Referenz anhaengen (nichts erzeugt, verschoben oder geloescht) ---
    k = haenge_referenz_an(strom, anker)
    if not k[roh.columns].equals(roh):
        raise ValueError("Der Kandidatenstrom wurde beim Bewerten veraendert")
    k.to_csv(A3_DIR / "kandidaten_gt.csv", index=False, lineterminator="\n")

    # --- 2. Tabelle je Falte aus den Trainingsruns, 3. Anwenden auf die Testruns ---
    tabellen, teile = [], []
    for (name, falte), g in k.groupby(["auswertung", "falte"], sort=False):
        train = g[(g["rolle"] == "train") & g["gt_typ"].isin(ART_AUS_GT)]
        tabelle = A3Tabelle(train["nutzlast_vom"].astype(int).tolist(),
                            train["gt_typ"].map(ART_AUS_GT).tolist())
        zahl = train.groupby("nutzlast_vom").size()
        for nutzlast, art in sorted(tabelle.tabelle.items()):
            tabellen.append({"auswertung": name, "falte": falte, "nutzlast_vom": nutzlast,
                             "meldungsart": art, "trainingskandidaten": int(zahl[nutzlast])})
        test = g[g["rolle"] == "test"].sort_values(["condition", "run", "kandidat_ns"]).copy()
        test["meldungsart"] = [tabelle.art(v) for v in test["nutzlast_vom"]]
        rolle, alert, davor = [], [], []
        for _, r in test.groupby(["condition", "run"], sort=False):
            regel = A3Folge(FOLGE_NS)
            for t, art in zip(r["kandidat_ns"], r["meldungsart"]):
                z = regel.schritt(int(t), art)
                rolle.append(z["rolle"])
                alert.append(z["alert"])
                davor.append("" if z["fenster_davor_s"] is None
                             else round(z["fenster_davor_s"], 3))
        test["a3_rolle"], test["alert"], test["fenster_davor_s"] = rolle, alert, davor
        teile.append(test)
    alerts = pd.concat(teile, ignore_index=True)
    doppelt = alerts.groupby(["auswertung", "condition", "run", "kandidat_ns"]).size()
    if (doppelt != 1).any():
        raise ValueError("Ein Kandidat liegt in einer Auswertung mehrfach im Test")
    pd.DataFrame(tabellen).to_csv(A3_DIR / "tabelle.csv", index=False, lineterminator="\n")
    # Tabelle aus ALLEN Entwicklungsruns (fuer den spaeteren Freeze; keine Evaluation)
    alle = k[(k["auswertung"] == "B+D combined") & k["gt_typ"].isin(ART_AUS_GT)].drop_duplicates(
        ["condition", "run", "kandidat_ns"])
    final = A3Tabelle(alle["nutzlast_vom"].astype(int).tolist(),
                      alle["gt_typ"].map(ART_AUS_GT).tolist())
    zahl = alle.groupby("nutzlast_vom").size()
    pd.DataFrame([{"nutzlast_vom": v, "meldungsart": art, "kandidaten": int(zahl[v])}
                  for v, art in sorted(final.tabelle.items())]).to_csv(
        A3_DIR / "tabelle_alle_entwicklungsruns.csv", index=False, lineterminator="\n")
    alerts.to_csv(A3_DIR / "alerts.csv", index=False, lineterminator="\n")

    # --- Uebergaenge zwischen aufeinanderfolgenden Kandidaten (einmal je Run) ---
    einmal = alerts[alerts["auswertung"] == "B+D combined"].sort_values(
        ["condition", "run", "kandidat_ns"])
    einmal = einmal[einmal["aufnahmeart"] == "ereignis"].copy()
    einmal["vorige_art"] = einmal.groupby(["condition", "run"])["meldungsart"].shift()
    einmal["abstand_s"] = einmal.groupby(["condition", "run"])["kandidat_ns"].diff() / 1e9
    paare = einmal.dropna(subset=["abstand_s"]).copy()
    paare["uebergang"] = paare["vorige_art"] + " -> " + paare["meldungsart"]
    paare["bereich"] = pd.cut(paare["abstand_s"], [0, 1, FOLGE_NS / 1e9, 29, 34, 1e9],
                              labels=["unter 1 s", "1 bis 4,5 s", "4,5 bis 29 s",
                                      "29 bis 34 s", "ueber 34 s"])
    paare[["condition", "run", "kandidat_ns", "uebergang", "abstand_s", "bereich"]].round(3).to_csv(
        A3_DIR / "uebergaenge.csv", index=False, lineterminator="\n")

    # --- 4. Auswertung je Auswertung ---
    test_runs = runs[runs["rolle"] == "test"]
    generator, klassen, fehl, zusammen = [], [], [], []
    for name in REIHENFOLGE:
        a = alerts[alerts["auswertung"] == name]
        r = test_runs[test_runs["auswertung"] == name]
        ereignisruns = set(zip(r.loc[r["aufnahmeart"] == "ereignis", "condition"],
                               r.loc[r["aufnahmeart"] == "ereignis", "run"]))
        ziele_alle = anker[anker["ist_ziel"] & np.array(
            [x in ereignisruns for x in zip(anker["condition"], anker["run"])])]
        ziele = ziele_alle[ziele_alle["anchor_status"] == "ok"]
        ev = a[a["aufnahmeart"] == "ereignis"]
        bl = a[a["aufnahmeart"] == "baseline"]
        mit_kandidat = set(ev.loc[ev["gt_typ"].str.startswith("ziel:"), "gt_event_id"])

        # Generator
        for klasse, g in ziele.groupby("klasse"):
            generator.append({"auswertung": name, "kennzahl": "candidate_recall",
                              "gruppe": klasse, "zaehler": int(g["event_id"].isin(mit_kandidat).sum()),
                              "nenner": len(g)})
        generator.append({"auswertung": name, "kennzahl": "candidate_recall", "gruppe": "alle",
                          "zaehler": int(ziele["event_id"].isin(mit_kandidat).sum()),
                          "nenner": len(ziele)})
        for typ, g in ev.groupby("gt_typ"):
            generator.append({"auswertung": name, "kennzahl": "kandidaten_ereignisruns",
                              "gruppe": typ, "zaehler": len(g), "nenner": len(ev)})
        generator.append({"auswertung": name, "kennzahl": "kandidaten_je_zielereignis",
                          "gruppe": "alle Kandidaten der Ereignisruns / Zielereignisse",
                          "zaehler": len(ev), "nenner": len(ziele_alle)})
        h_ev = r.loc[r["aufnahmeart"] == "ereignis", "dauer_s"].sum() / 3600
        generator.append({"auswertung": name, "kennzahl": "fehlkandidaten_ereignisruns_je_h",
                          "gruppe": "ohne_referenz", "zaehler": int((ev["gt_typ"] == "ohne_referenz").sum()),
                          "nenner": round(h_ev, 3)})
        rb = r[r["aufnahmeart"] == "baseline"]
        h_alles = rb["dauer_s"].sum() / 3600
        h_ohne = rb["dauer_ohne_sonderintervalle_s"].sum() / 3600
        generator.append({"auswertung": name, "kennzahl": "fehlkandidaten_baseline_je_h",
                          "gruppe": "mit Sonderintervallen", "zaehler": len(bl),
                          "nenner": round(h_alles, 3)})
        generator.append({"auswertung": name, "kennzahl": "fehlkandidaten_baseline_je_h",
                          "gruppe": "ohne Sonderintervalle",
                          "zaehler": int((bl["sonderintervall"] == "").sum()),
                          "nenner": round(h_ohne, 3)})

        # Ereignisebene (ohne ziel_unsicher)
        m = a[~a["gt_typ"].str.startswith("ziel_unsicher")]
        kw = kennwerte(m, ziele)
        klassen += [{"auswertung": name} | z for z in kw]
        macro = round(float(np.mean([z["f1"] for z in kw])), 4)
        gemeldet = m[m["alert"] != ""]
        richtig = gemeldet[gemeldet["gt_typ"].str.startswith("ziel:")
                           & (gemeldet["alert"] == gemeldet["gt_typ"].str.removeprefix("ziel:"))]
        falsch = gemeldet.drop(richtig.index)
        herkunft = np.where(falsch["gt_typ"].str.startswith("ziel:"), "ziel_falsche_klasse",
                            falsch["gt_typ"])
        for (h, klasse), n in pd.Series(1, index=pd.MultiIndex.from_arrays(
                [herkunft, falsch["alert"]])).groupby(level=[0, 1]).sum().items():
            fehl.append({"auswertung": name, "herkunft": h, "alert": klasse, "anzahl": int(n)})
        je_ziel = (gemeldet[gemeldet["gt_primaer_id"] != ""].groupby("gt_primaer_id").size()
                   .reindex(ziele["event_id"]).fillna(0))
        bl_alerts = gemeldet[gemeldet["aufnahmeart"] == "baseline"]
        latenz = (richtig["entscheidbar_ns"].astype("int64")
                  - richtig["gt_anker_ns"].astype("int64")) / 1e9
        zusammen.append({
            "auswertung": name, "testruns_ereignis": len(ereignisruns),
            "testruns_baseline": len(rb), "baseline_h": round(h_alles, 2),
            "zielereignisse": len(ziele), "zielereignisse_unsicher": len(ziele_alle) - len(ziele),
            "candidate_recall": round(ziele["event_id"].isin(mit_kandidat).mean(), 4),
            "kandidaten_ereignisruns": len(ev), "kandidaten_baseline": len(bl),
            "fehlkandidaten_baseline_je_h": round(len(bl) / h_alles, 3) if h_alles else "",
            "fehlkandidaten_baseline_je_h_ohne_sonder": round(
                int((bl["sonderintervall"] == "").sum()) / h_ohne, 3) if h_ohne else "",
            "unknown": int((a["meldungsart"] == UNKNOWN).sum()),
            "followup": int((a["a3_rolle"] == "followup").sum()),
            "restore": int((a["a3_rolle"] == "restore").sum()),
            "alerts": len(gemeldet), "alerts_richtig": len(richtig),
            "fehlalarme": len(falsch), "macro_f1": macro,
            "alerts_baseline": len(bl_alerts),
            "alerts_baseline_je_h": round(len(bl_alerts) / h_alles, 3) if h_alles else "",
            "alerts_baseline_je_h_ohne_sonder": round(
                int((bl_alerts["sonderintervall"] == "").sum()) / h_ohne, 3) if h_ohne else "",
            "alerts_je_zielereignis": round(float(je_ziel.mean()), 3),
            "zielereignisse_mit_mehreren_alerts": int((je_ziel >= 2).sum()),
            "latenz_median_s": round(float(latenz.median()), 3),
            "latenz_q90_s": round(float(latenz.quantile(0.9)), 3),
            "latenz_max_s": round(float(latenz.max()), 3)})
    # --- Latenz mit den Driftvarianten (reine Sensitivitaet) ---
    alle_runs = lade_runs()
    alle_runs = alle_runs[alle_runs["rolle"] == "entwicklung"]
    drift, _, _ = lade_varianten(alle_runs)
    erster = {(r.condition, r.run): int(r.zigbee_first_ns) for r in alle_runs.itertuples()}
    latenz_drift = []
    for name in REIHENFOLGE:
        m = alerts[(alerts["auswertung"] == name) & (alerts["alert"] != "")
                   & alerts["gt_typ"].str.startswith("ziel:")]
        m = m[m["alert"] == m["gt_typ"].str.removeprefix("ziel:")]
        for variante in DRIFT_VARIANTEN:
            anker_system = np.array([
                int(zu_systemzeit(int(a), erster[(c, r)], drift[(c, r)][variante]))
                for c, r, a in zip(m["condition"], m["run"], m["gt_anker_ns"])])
            latenz = (m["entscheidbar_ns"].astype("int64").to_numpy() - anker_system) / 1e9
            latenz_drift.append({
                "auswertung": name, "variante": variante, "alerts": len(latenz),
                "latenz_median_s": round(float(np.median(latenz)), 3),
                "latenz_q90_s": round(float(np.quantile(latenz, 0.9)), 3),
                "latenz_max_s": round(float(latenz.max()), 3),
                "latenz_min_s": round(float(latenz.min()), 3)})
    latenz_drift = pd.DataFrame(latenz_drift)
    latenz_drift.to_csv(A3_DIR / "latenz_drift.csv", index=False, lineterminator="\n")

    generator = pd.DataFrame(generator)
    generator["wert"] = (generator["zaehler"] / generator["nenner"].where(
        generator["nenner"] != 0)).round(4)
    generator.to_csv(A3_DIR / "generator.csv", index=False, lineterminator="\n")
    pd.DataFrame(klassen).to_csv(A3_DIR / "klassen.csv", index=False, lineterminator="\n")
    pd.DataFrame(fehl if fehl else [{"auswertung": "", "herkunft": "", "alert": "", "anzahl": 0}]
                 ).to_csv(A3_DIR / "fehlalarme.csv", index=False, lineterminator="\n")
    pd.DataFrame(zusammen).to_csv(A3_DIR / "zusammenfassung.csv", index=False,
                                  lineterminator="\n")
    spalten = ["auswertung", "falte", "condition", "run", "aufnahmeart", "kandidat_id", "t_rel_s",
               "nutzlast_vom", "folge", "sonderintervall", "gt_typ"]
    alerts[alerts["meldungsart"] == UNKNOWN][spalten].to_csv(
        A3_DIR / "unknown.csv", index=False, lineterminator="\n")
    alerts[alerts["gt_typ"].str.startswith("ziel_unsicher")][
        spalten + ["meldungsart", "a3_rolle", "alert", "gt_versatz_s"]].to_csv(
        A3_DIR / "unsicher.csv", index=False, lineterminator="\n")

    # ------------------------------------------------------------ Bericht
    print("Problem B, Sicht A3: Regel auf dem Kandidatenstrom (out of fold; nur Entwicklungssatz)")
    print(f"\n0. Zielereignisse: Label -> Zigbee-Ereignis ohne API, gegen die Ankertabelle: "
          f"{int(pruefung['identisch'].sum())} von {len(pruefung)} Runs identisch "
          f"({int(pruefung['labels'].sum())} Labels, "
          f"{int(pruefung['gleicher_frame_wie_ankertabelle'].sum())} mit demselben Frame)")
    print("   Art der Meldung allein aus den Zigbee-Ereignissen, gegen die Ankertabelle "
          "(Anker mit Frame):")
    drucke(folgen.groupby("ereignisart_ankertabelle").agg(
        anker=("gleich", "size"), frame_in_zigbee_referenz=("frame_in_zigbee_referenz", "sum"),
        gleiche_klasse_und_rolle=("gleich", "sum")))
    t = pd.DataFrame(tabellen)
    print("\n1. Regeltabelle (Nutzlast -> Meldungsart), in wie vielen der 8 Falten vorhanden")
    drucke(t.groupby(["nutzlast_vom", "meldungsart"]).agg(
        falten=("falte", "size"), trainingskandidaten_min=("trainingskandidaten", "min"),
        trainingskandidaten_max=("trainingskandidaten", "max")))
    z = pd.DataFrame(zusammen).set_index("auswertung")
    print("\n2. Generator")
    g = generator[generator["kennzahl"] == "candidate_recall"].assign(
        zelle=lambda x: x["zaehler"].astype(str) + "/" + x["nenner"].astype(str))
    drucke(g.pivot(index="gruppe", columns="auswertung", values="zelle")[REIHENFOLGE])
    print("   Kandidaten der Ereignis-Testruns nach Referenz:")
    drucke(generator[generator["kennzahl"] == "kandidaten_ereignisruns"].pivot(
        index="gruppe", columns="auswertung", values="zaehler")[REIHENFOLGE])
    drucke(z[["zielereignisse", "zielereignisse_unsicher", "kandidaten_ereignisruns",
              "kandidaten_baseline", "baseline_h", "fehlkandidaten_baseline_je_h",
              "fehlkandidaten_baseline_je_h_ohne_sonder", "unknown", "followup", "restore"]].T)
    print("\n3. Kandidaten ohne Tabelleneintrag (unknown) in 'B+D combined'")
    u = alerts[(alerts["meldungsart"] == UNKNOWN) & (alerts["auswertung"] == "B+D combined")]
    drucke(u.groupby(["aufnahmeart", "condition", "nutzlast_vom", "sonderintervall", "gt_typ"])
           .size().rename("kandidaten")) if len(u) else print("   keine")
    print("\n4. Follow-up-Regel gegen die Referenz ('B+D combined')")
    c = alerts[alerts["auswertung"] == "B+D combined"]
    drucke(pd.crosstab(c["gt_typ"], c["a3_rolle"]))
    print(f"   Paare aufeinanderfolgender Kandidaten in den Ereignisruns: {len(paare)} "
          f"(Grundmenge); davon {int((paare['bereich'] == '1 bis 4,5 s').sum())} mit 1 bis 4,5 s")
    drucke(pd.crosstab(paare["uebergang"], paare["bereich"]))
    print("\n5. Ereignisebene: Recall | Precision | F1 je Zielklasse")
    kl = pd.DataFrame(klassen)
    kl["zelle"] = (kl["recall"].map("{:.3f}".format) + " | " + kl["precision"].map("{:.3f}".format)
                   + " | " + kl["f1"].map("{:.3f}".format) + "  (" + kl["richtig_gemeldet"].astype(str)
                   + "/" + kl["zielereignisse"].astype(str) + ", Alerts "
                   + kl["alerts_der_klasse"].astype(str) + ")")
    drucke(kl.pivot(index="klasse", columns="auswertung", values="zelle")[REIHENFOLGE]
           .reindex(ZIELALERTS))
    drucke(z[["macro_f1", "alerts", "alerts_richtig", "fehlalarme", "alerts_baseline",
              "alerts_baseline_je_h", "alerts_baseline_je_h_ohne_sonder",
              "alerts_je_zielereignis", "zielereignisse_mit_mehreren_alerts",
              "latenz_median_s", "latenz_q90_s", "latenz_max_s"]].T)
    print("   Latenz mit den Driftvarianten (nur Sensitivitaet; Median | 90 % | Maximum, s)")
    ld = latenz_drift.assign(zelle=lambda x: x["latenz_median_s"].map("{:.3f}".format) + " | "
                             + x["latenz_q90_s"].map("{:.3f}".format) + " | "
                             + x["latenz_max_s"].map("{:.3f}".format))
    drucke(ld.pivot(index="variante", columns="auswertung", values="zelle")[REIHENFOLGE])
    print("\n6. Fehlalarme nach Herkunft")
    f = pd.DataFrame(fehl)
    drucke(f.pivot_table(index=["herkunft", "alert"], columns="auswertung", values="anzahl",
                         aggfunc="sum", fill_value=0).reindex(columns=REIHENFOLGE, fill_value=0)
           ) if len(f) else print("   keine")
    print(f"\n   {A3_DIR}")


if __name__ == "__main__":
    main()
