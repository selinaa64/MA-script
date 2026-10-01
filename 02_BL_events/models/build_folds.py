#!/usr/bin/env python3
"""Stufe 6, Teil 1: Falten und Trainingsgewichte fuer Problem A.

Legt fest, welche Runs in welcher Falte im Test liegen, welche Baselines je
Falte den Kandidatenbezug liefern duerfen und welches Gewicht jedes
Trainingsfenster bekommt. Hier wird kein Modell angepasst, nichts imputiert
und kein Bezug gelernt.

Arbeitsplan: docs/feature_sets_event_classifier_ids_aktualisiert_v3.md,
Phase 5. Entscheidungen vom 02.10.2026.

FALTENSCHEMATA (ein Schema je Konfigurationsumfang, gleich fuer alle Sichten)
    A, C, D     2 Falten: Falte 1 haelt E-W-X/run01, E-M-X/run01, E-S-X/run01
                ganz zurueck, Falte 2 entsprechend run02
    B           4 Falten ueber run01 bis run04
    pooled      2 Falten: Falte 1 = A/C/D run01 + B run01, run03;
                Falte 2 = A/C/D run02 + B run02, run04
    pooled_BD   wie pooled, nur B und D (fuer die Variante A1 + A3)
    Hauptauswertung: A1, A2, A1+A2 je A, B, C, D und pooled = 15 Modelle.
    fusion_a1a3 (B, D, pooled_BD) wird getrennt berichtet.

BASELINES
    Jeder Baseline-Run liegt in genau einer Falte ganz im Test. Verteilt wird
    nach Herkunft und damit nach Dauer: die Runs werden in der Reihenfolge
    kurz, lang, session und darin nach Name sortiert und reihum auf die
    Falten gelegt, mit fortlaufendem Zaehler. So bekommt jede Falte moeglichst
    einen kurzen Run, und die Langzeitaufnahmen fallen nicht zusammen.
    Eine Konfiguration mit nur einem Baseline-Run (C) hat ihn zwangslaeufig
    nur in einer Falte im Test; in dieser Falte stammen die Trainingsnegative
    dann allein aus den Ereignisaufnahmen.

KEIN RUN IN TRAINING UND TEST. Geprueft; Verstoss ist Abbruch. Ebenso: jede
Ereignisaufnahme und jeder Baseline-Run des Schemas liegt genau einmal im
Test (out of fold).

FIT_BEZUG (fuer A2 und Fusion)
    Der Kandidatenbezug (Blockpause, Klassenvertreter, Hintergrundliste,
    Leerlaufzyklus) ist ein gemeinsames Preprocessing. Je Falte wird er aus
    ALLEN Baseline-Runs gelernt, die nicht im Test dieser Falte liegen -
    gleich welcher Konfiguration - und unveraendert auf Training und Test
    angewendet. Diese Datei haelt nur fest, WELCHE Baselines das sind; gelernt
    wird in der Trainingspipeline.

GEWICHTE (Training)
    Hauptgewichtung, nur klassenbalanciert (entschieden 02.10.2026):
        gewicht = 1 / (5 * Trainingsfenster der Klasse)
    Jede der fuenf Klassen hat das Gesamtgewicht 0,2, und alle Fenster
    derselben Klasse wiegen gleich. Keine Gewichtung nach Run und keine nach
    Herkunft der idle-Fenster: hn_bericht_52b, hn_austausch, idle_raster und
    sonderverkehr werden getrennt ausgewertet, aber im Training nicht
    kuenstlich gleichgestellt.

    Nur fuer eine spaetere Sensitivitaetsanalyse steht daneben
    gewicht_run_balanciert (innerhalb der Klasse jeder Run gleich, darin
    jedes Fenster gleich). Als Hauptlauf taugt es nicht: ein Run mit drei
    idle-Fenstern woege so viel wie eine Langzeitaufnahme mit 16 728, das
    einzelne Fenster also ueber 5000-mal so viel.

    Testfenster haben kein Gewicht: Testfalten bleiben vollstaendig und
    ungewichtet. Fehlt eine Klasse im Training einer Falte, bricht der
    Schritt ab.

SPAETER, NICHT HIER
    Imputation (Median der Trainingsfalte, keine Missing-Indikatoren im
    Kern), Lernen des Bezugs, Modelle, Regelbaseline (D7). Die seltene Gruppe
    hn_bericht_52b wird ueber alle Out-of-fold-Vorhersagen zusammengefasst;
    es wird nicht verlangt, dass jede Falte sie enthaelt.

AUSGABE
    features/_folds/folds.csv       Schema, Falte, Run, Rolle (test | train |
                                    nur_bezug), fit_bezug
    features/_folds/gewichte.csv    Schema, Falte, window_id, gewicht und
                                    gewicht_run_balanciert (nur
                                    Trainingsfenster)
    features/_folds/schemata.json   Schema -> Konfigurationen, Falten, Sets
    qc/folds/folds_runs.csv         Train- und Test-Runs je Falte, als Liste
    qc/folds/folds_fenster.csv      Fenster je Falte, Rolle, Klasse und
                                    Auswertungsgruppe
    qc/folds/folds_gewichte.csv     je Falte und Klasse: Summe, kleinstes und
                                    groesstes Fenstergewicht
    qc/folds/folds_idle_gewicht.csv Anteil am idle-Trainingsgewicht je Falte,
                                    Run und Auswertungsgruppe
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import FEATURES_DIR, QC_DIR

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "NEW_analysis_captures"))
from analyse_kern import schreibe_csv

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "features"))
from build_windows import KONFIGURATION_BASELINE
from make_feature_set import lade

FOLDS_CSV = FEATURES_DIR / "_folds" / "folds.csv"
GEWICHTE_CSV = FEATURES_DIR / "_folds" / "gewichte.csv"
SCHEMATA_JSON = FEATURES_DIR / "_folds" / "schemata.json"
QC_FOLDS_DIR = QC_DIR / "folds"
QC_RUNS_CSV = QC_FOLDS_DIR / "folds_runs.csv"
QC_FENSTER_CSV = QC_FOLDS_DIR / "folds_fenster.csv"
QC_GEWICHTE_CSV = QC_FOLDS_DIR / "folds_gewichte.csv"
QC_IDLE_CSV = QC_FOLDS_DIR / "folds_idle_gewicht.csv"

KLASSEN = ["window_open", "window_close", "motion", "shock", "idle"]

# Herkunft der Baselines, in der Reihenfolge, in der sie auf die Falten
# gelegt werden (muss zu ROLLE in analyze_baseline.py passen).
BASELINE_HERKUNFT = {"B-A": "kurz", "B-B": "kurz", "B-C": "kurz", "B-D": "kurz",
                     "B-LONG": "lang", "B-LONG-A": "lang", "B-SESSION": "session"}
REIHENFOLGE_HERKUNFT = ["kurz", "lang", "session"]

# Schema -> Konfigurationen, Zahl der Falten, Testfalte je Ereignisrun
# (Konfiguration, Runnummer) und die Sets, die das Schema benutzen.
SCHEMATA = {
    **{k: {"konfigurationen": [k], "falten": 2,
           "ereignis": {(k, "run01"): 1, (k, "run02"): 2},
           "sets": [f"a1_{k}", f"a2_{k}", f"fusion_a1a2_{k}"]
           + ([f"fusion_a1a3_{k}"] if k == "D" else [])}
       for k in ("A", "C", "D")},
    "B": {"konfigurationen": ["B"], "falten": 4,
          "ereignis": {("B", f"run0{i}"): i for i in (1, 2, 3, 4)},
          "sets": ["a1_B", "a2_B", "fusion_a1a2_B", "fusion_a1a3_B"]},
    "pooled": {"konfigurationen": ["A", "B", "C", "D"], "falten": 2,
               "ereignis": {(k, "run01"): 1 for k in "ACD"} | {(k, "run02"): 2 for k in "ACD"}
               | {("B", "run01"): 1, ("B", "run03"): 1, ("B", "run02"): 2, ("B", "run04"): 2},
               "sets": ["a1_pooled", "a2_pooled", "fusion_a1a2_pooled"]},
    "pooled_BD": {"konfigurationen": ["B", "D"], "falten": 2,
                  "ereignis": {("D", "run01"): 1, ("D", "run02"): 2, ("B", "run01"): 1,
                               ("B", "run03"): 1, ("B", "run02"): 2, ("B", "run04"): 2},
                  "sets": ["fusion_a1a3_pooled_BD"]},
}
SCHEMATA = {name: SCHEMATA[name] for name in ("A", "B", "C", "D", "pooled", "pooled_BD")}


def testfalte_je_run(runs: pd.DataFrame, schema: dict) -> dict[tuple[str, str], int]:
    """(condition, run) -> Falte, in der der Run im Test liegt, fuer alle Runs
    des Schemas. Ereignisruns nach der festen Tabelle, Baselines reihum."""
    falte = {}
    im_schema = runs[runs["konfiguration"].isin(schema["konfigurationen"])]
    ereignis = im_schema[~im_schema["condition"].isin(KONFIGURATION_BASELINE)]
    for cond, run, konf in zip(ereignis["condition"], ereignis["run"],
                               ereignis["konfiguration"]):
        if (konf, run) not in schema["ereignis"]:
            raise ValueError(f"{cond}/{run}: im Faltenschema nicht vorgesehen")
        falte[(cond, run)] = schema["ereignis"][(konf, run)]
    baselines = im_schema[im_schema["condition"].isin(KONFIGURATION_BASELINE)].copy()
    baselines["herkunft"] = baselines["condition"].map(BASELINE_HERKUNFT)
    baselines["rang"] = baselines["herkunft"].map(REIHENFOLGE_HERKUNFT.index)
    baselines = baselines.sort_values(["rang", "condition", "run"])
    for i, (cond, run) in enumerate(zip(baselines["condition"], baselines["run"])):
        falte[(cond, run)] = i % schema["falten"] + 1
    return falte


def main() -> None:
    def drucke(t: pd.DataFrame | pd.Series) -> None:
        print(t.to_string(na_rep="-").replace("\n", "\n   ").join(["   ", ""]))

    matrix, _ = lade()
    runs = matrix[["condition", "run", "konfiguration"]].drop_duplicates()
    alle_baselines = sorted(
        (c, r) for c, r in zip(runs["condition"], runs["run"]) if c in KONFIGURATION_BASELINE)

    folds, gewichte, qc_runs, qc_fenster, qc_gewichte, qc_idle = [], [], [], [], [], []
    for name, schema in SCHEMATA.items():
        pool = matrix[matrix["konfiguration"].isin(schema["konfigurationen"])]
        testfalte = testfalte_je_run(runs, schema)
        pool_runs = set(zip(pool["condition"], pool["run"]))

        # --- Pruefen: jeder Run des Pools genau einmal im Test ---
        if pool_runs != set(testfalte):
            raise ValueError(f"{name}: Runs des Pools und des Schemas weichen ab: "
                             f"{sorted(pool_runs ^ set(testfalte))}")
        if set(testfalte.values()) != set(range(1, schema["falten"] + 1)):
            raise ValueError(f"{name}: nicht jede Falte hat einen Testrun")

        for falte in range(1, schema["falten"] + 1):
            test = {k for k, f in testfalte.items() if f == falte}
            train = set(testfalte) - test
            if test & train:
                raise ValueError(f"{name} Falte {falte}: Run in Training und Test")
            bezug = [b for b in alle_baselines if b not in test]
            for cond, run in sorted(set(testfalte) | set(alle_baselines)):
                im_schema = (cond, run) in testfalte
                folds.append({
                    "schema": name, "falte": falte, "condition": cond, "run": run,
                    "art": "baseline" if cond in KONFIGURATION_BASELINE else "ereignis",
                    "rolle": ("test" if (cond, run) in test else "train" if im_schema
                              else "nur_bezug"),
                    "fit_bezug": (cond, run) in bezug,
                })

            schluessel = list(zip(pool["condition"], pool["run"]))
            ist_test = pd.Series([k in test for k in schluessel], index=pool.index)
            tr, te = pool[~ist_test], pool[ist_test]
            fehlt = [k for k in KLASSEN if k not in set(tr["klasse"])]
            if fehlt:
                raise ValueError(f"{name} Falte {falte}: Klasse {fehlt} fehlt im Training")

            # --- Gewichte ---
            n_klasse = tr.groupby("klasse")["window_id"].transform("size")
            w = 1.0 / (len(KLASSEN) * n_klasse)
            n_runs = tr.groupby("klasse").apply(
                lambda g: len(set(zip(g["condition"], g["run"]))), include_groups=False)
            n_fenster = tr.groupby(["klasse", "condition", "run"])["window_id"].transform("size")
            w_run = 1.0 / (len(KLASSEN) * tr["klasse"].map(n_runs) * n_fenster)
            for name_w, werte in (("gewicht", w), ("gewicht_run_balanciert", w_run)):
                if abs(werte.sum() - 1.0) > 1e-9:
                    raise ValueError(f"{name} Falte {falte}: {name_w} summiert sich zu "
                                     f"{werte.sum()}")
            gewichte += [{"schema": name, "falte": falte, "window_id": wid, "gewicht": g,
                          "gewicht_run_balanciert": gr}
                         for wid, g, gr in zip(tr["window_id"], w, w_run)]
            mit = tr.assign(gewicht=w, gewicht_run_balanciert=w_run)
            for klasse, g in mit.groupby("klasse"):
                qc_gewichte.append({
                    "schema": name, "falte": falte, "klasse": klasse, "fenster": len(g),
                    "runs": len(set(zip(g["condition"], g["run"]))),
                    "gewichtssumme": round(float(g["gewicht"].sum()), 6),
                    "gewicht_min": float(g["gewicht"].min()),
                    "gewicht_max": float(g["gewicht"].max()),
                    "run_balanciert_min": float(g["gewicht_run_balanciert"].min()),
                    "run_balanciert_max": float(g["gewicht_run_balanciert"].max()),
                })
            idle = mit[mit["klasse"] == "idle"]
            for (cond, run, gruppe), g in idle.groupby(["condition", "run",
                                                         "auswertungsgruppe"]):
                qc_idle.append({
                    "schema": name, "falte": falte, "condition": cond, "run": run,
                    "auswertungsgruppe": gruppe, "fenster": len(g),
                    "anteil_idle_gewicht": round(float(g["gewicht"].sum()
                                                       / idle["gewicht"].sum()), 6),
                })

            for rolle, teil in (("train", tr), ("test", te)):
                g = teil.groupby(["klasse", "auswertungsgruppe"]).agg(
                    fenster=("window_id", "size"),
                    runs=("run", lambda x: len(set(zip(teil.loc[x.index, "condition"], x)))))
                qc_fenster += [{"schema": name, "falte": falte, "rolle": rolle,
                                "klasse": k, "auswertungsgruppe": a, "fenster": int(z.fenster),
                                "runs": int(z.runs)} for (k, a), z in g.iterrows()]

            def liste(menge: set, baseline: bool) -> str:
                return " ".join(f"{c}/{r}" for c, r in sorted(menge)
                                if (c in KONFIGURATION_BASELINE) == baseline)
            qc_runs.append({
                "schema": name, "falte": falte,
                "test_ereignis": liste(test, False), "test_baseline": liste(test, True),
                "train_ereignis": liste(train, False), "train_baseline": liste(train, True),
                "fit_bezug": " ".join(f"{c}/{r}" for c, r in bezug),
                "n_fit_bezug": len(bezug), "fenster_train": len(tr), "fenster_test": len(te),
            })

    # --- Pruefen ueber das ganze Schema: genau einmal out of fold ---
    f = pd.DataFrame(folds)
    je_run = f[f["rolle"] == "test"].groupby(["schema", "condition", "run"]).size()
    im_schema = f[f["rolle"] != "nur_bezug"].groupby(["schema", "condition", "run"]).size()
    if (je_run != 1).any() or len(je_run) != len(im_schema):
        raise ValueError("Nicht jeder Run liegt genau einmal im Test")
    if ((f["rolle"] == "test") & f["fit_bezug"]).any():
        raise ValueError("Ein Testrun steht unter fit_bezug")
    if (f["fit_bezug"] & (f["art"] != "baseline")).any():
        raise ValueError("fit_bezug enthaelt eine Ereignisaufnahme")

    schreibe_csv(FOLDS_CSV, folds)
    schreibe_csv(GEWICHTE_CSV, gewichte)
    SCHEMATA_JSON.write_text(json.dumps(
        {n: {"konfigurationen": s["konfigurationen"], "falten": s["falten"], "sets": s["sets"]}
         for n, s in SCHEMATA.items()}, indent=2) + "\n", encoding="utf-8")
    schreibe_csv(QC_RUNS_CSV, qc_runs)
    schreibe_csv(QC_FENSTER_CSV, qc_fenster)
    schreibe_csv(QC_GEWICHTE_CSV, qc_gewichte)
    schreibe_csv(QC_IDLE_CSV, qc_idle)

    # --- Ausgabe ---
    print(f"{len(SCHEMATA)} Faltenschemata, {sum(s['falten'] for s in SCHEMATA.values())} "
          f"Falten; Sets je Schema:")
    for n, s in SCHEMATA.items():
        print(f"   {n:<10}{s['falten']} Falten   {', '.join(s['sets'])}")

    print("\n1. Test-Runs je Falte (Ereignis | Baseline); Training = alle uebrigen Runs des "
          "Schemas")
    for z in qc_runs:
        print(f"   {z['schema']:<10}Falte {z['falte']}   {z['test_ereignis']}")
        print(f"   {'':<19}Baseline: {z['test_baseline'] or '-'}")

    print("\n2. Geprueft (Verstoss waere Abbruch): kein Run in Training und Test; jede "
          "Ereignisaufnahme und jeder Baseline-Run des Schemas genau einmal im Test; kein "
          "Testrun und keine Ereignisaufnahme unter fit_bezug; jede Klasse im Training "
          "jeder Falte; Gewichte je Falte summieren sich zu 1")
    einmal = f[f["rolle"] == "test"].groupby(["schema", "art"]).size().unstack("art")
    print("   Runs im Test je Schema (jeder genau einmal)")
    drucke(einmal.reindex(list(SCHEMATA)))

    print("\n3. Baselines fuer fit_bezug je Falte: alle 13 ausser denen im Test")
    for z in qc_runs:
        ohne = z["test_baseline"] or "-"
        print(f"   {z['schema']:<10}Falte {z['falte']}   {z['n_fit_bezug']} Baselines; "
              f"nicht dabei: {ohne}")

    q = pd.DataFrame(qc_fenster)
    reihenfolge = ["window_open", "window_close", "motion", "shock", "hn_bericht_52b",
                   "hn_austausch", "idle_raster", "sonderverkehr"]
    print("\n4. Fenster je Auswertungsgruppe: Training | Test (Runs im Test in Klammern)")
    for n in SCHEMATA:
        t = q[q["schema"] == n]
        tr = t[t["rolle"] == "train"].pivot(index="auswertungsgruppe", columns="falte",
                                            values="fenster")
        te = t[t["rolle"] == "test"].pivot(index="auswertungsgruppe", columns="falte",
                                           values="fenster")
        ru = t[t["rolle"] == "test"].pivot(index="auswertungsgruppe", columns="falte",
                                           values="runs")
        zellen = pd.DataFrame({
            f"Falte {fa}": [
                f"{int(tr.at[g, fa]) if g in tr.index and pd.notna(tr.at[g, fa]) else 0} | "
                + (f"{int(te.at[g, fa])} ({int(ru.at[g, fa])})"
                   if g in te.index and pd.notna(te.at[g, fa]) else "0")
                for g in reihenfolge] for fa in sorted(t["falte"].unique())}, index=reihenfolge)
        print(f"   {n}")
        drucke(zellen)

    g = pd.DataFrame(qc_gewichte)
    if ((g["gewichtssumme"] - 0.2).abs() > 1e-5).any():
        raise ValueError("Klassengewicht weicht von 0,2 ab")
    alle = g.groupby(["schema", "falte"]).agg(
        klassen=("klasse", "size"), summe_je_klasse_min=("gewichtssumme", "min"),
        summe_je_klasse_max=("gewichtssumme", "max"), fenster_min=("gewicht_min", "min"),
        fenster_max=("gewicht_max", "max"))
    alle["verhaeltnis"] = (alle["fenster_max"] / alle["fenster_min"]).round(0).astype(int)
    idle = g[g["klasse"] == "idle"].set_index(["schema", "falte"])
    alle["idle_fenster"] = idle["fenster"]
    alle["gewicht_idle_fenster"] = idle["gewicht_max"]
    alle["gewicht_ereignisfenster_max"] = g[g["klasse"] != "idle"].groupby(
        ["schema", "falte"])["gewicht_max"].max()
    print("\n5. Hauptgewichtung (klassenbalanciert): Summe je Klasse, kleinstes und groesstes "
          "Gewicht eines Fensters ueber alle Klassen")
    drucke(alle.reindex(list(SCHEMATA), level="schema").to_string(
        float_format=lambda x: f"{x:.3g}") if False else
        alle.reindex(list(SCHEMATA), level="schema").map(
            lambda x: f"{x:.3g}" if isinstance(x, float) else x))
    print("   Innerhalb einer Klasse wiegen alle Fenster gleich (min = max je Klasse: "
          f"{bool((g['gewicht_min'] == g['gewicht_max']).all())}).")

    i = pd.DataFrame(qc_idle)
    print("\n6. Anteil am idle-Trainingsgewicht je Auswertungsgruppe und Falte")
    drucke(i.pivot_table(index=["schema", "falte"], columns="auswertungsgruppe",
                         values="anteil_idle_gewicht", aggfunc="sum", fill_value=0)
           .reindex(list(SCHEMATA), level="schema").round(4))
    print("   Anteil je Run: die drei groessten Runs je Falte (alle in "
          "folds_idle_gewicht.csv)")
    je_run = i.groupby(["schema", "falte", "condition", "run"])["anteil_idle_gewicht"].sum()
    for (schema, falte), teil in je_run.groupby(level=["schema", "falte"], sort=False):
        oben = teil.sort_values(ascending=False).head(3)
        text = ", ".join(f"{c}/{r} {v:.1%}" for (_, _, c, r), v in oben.items())
        print(f"   {schema:<10}Falte {falte}   {teil.size} Runs; {text}")
    print(f"\n   {FOLDS_CSV.parent}\n   {QC_FOLDS_DIR}")


if __name__ == "__main__":
    main()
