#!/usr/bin/env python3
"""Problem B, Fusion A1+A2: die A1-Roots mit einem A2-Koinzidenzmerkmal.

Ausgangspunkt ist der A1-Root (eingefroren). A2 erzeugt keinen eigenen
Kandidaten; es liefert nur Kontext am Root.

MERKMALE (fest, keine Suche)
    die 13 eingefrorenen A1-Merkmale (Kern + Abstand)
    + genau ein A2-Merkmal: fusion_a2_bei_fokus
      = 1, wenn ein Kandidat des Generators G1 (cloud_block im Kern) hoechstens
        +-0,5 s (D6) vom Root beginnt, sonst 0
    Das ist die im Feature-Set fusion_a1a2 bereits definierte Variante
    'kern+abstand' (make_feature_set.py). G2 und G3 kommen hier nicht vor und
    aendern diese Fusion auch spaeter nicht.

VERFAHREN (wie A1 in classify_candidates.py, nichts neu entschieden)
    Je Schema und Falte:
      Training   die Problem-A-Fenster der Trainingsruns aus dem Set
                 fusion_a1a2_<schema>, Merkmale aus der Matrix der Falte
                 (fold_bezug.py: A2-Kandidaten mit dem Bezug der Falte)
      Modelle    logistische Regression (Hauptmodell), Random Forest
                 (sekundaer), D7 als Regelbaseline (RegelFusion aus Problem
                 A) - dieselben Klassen, Hyperparameter, Gewichte,
                 Imputation und Skalierung wie in train_eval.py
      Test       die A1-Roots der Testruns: die 13 Merkmale des Roots
                 (kandidaten_roh.csv, unveraendert) und fusion_a2_bei_fokus
                 am Root, gerechnet mit build_features.ethmerkmale und den
                 A2-Kandidaten desselben Falten-Bezugs
    Die Modelle von Problem A sind nicht gespeichert, und die eingefrorene
    Problem-A-Auswertung der Fusion lief mit der Variante 'kern'. Deshalb
    wird je Falte neu angepasst. SELBSTTEST: dieselbe Anpassung mit der
    Variante 'kern' muss die eingefrorenen Problem-A-Vorhersagen des Sets
    wiedergeben; sonst Abbruch. Erst dann gilt das Verfahren als dasselbe.
    Zweiter Selbsttest: fuer Roots, die der Ankerframe eines
    Problem-A-Fensters sind, muss fusion_a2_bei_fokus dem Wert des Fensters
    in der Matrix der Falte gleichen.

AUSGANG
    Auf die Vorhersage folgen die eingefrorenen Regeln von A1: B0 (jeder
    Root, der nicht idle ist) und B1_trigger (Rueckstellungs-Zustand,
    regeln.py). Verglichen wird mit A1 allein auf denselben Roots
    (dedup/meldungen.csv).

SCHEMATA: A, B, C, D, pooled (A+B+C+D) - wie A1. A2-Kandidaten gibt es
praktisch nur mit verbundener App (C, D). Deshalb zusaetzlich die Sicht
'C+D combined': das Schema pooled, ausgewertet nur auf den Roots der C- und
D-Runs (wie 'B+D combined' bei A1+A3; kein eigenes Training).

AUFRUF
    python problem_b/fusion_a1a2.py                    alles
    python problem_b/fusion_a1a2.py --nur-auswertung   nur die Auswertung aus
                                                       roots.csv (Sekunden)

LATENZ: unveraendert die von A1. Das Modell braucht den A1-Kontext (4,5 s
plus ACK-Frist); das A2-Merkmal steht nach 0,5 s fest.

AUSGABE unter pipeline_output/problem_b/fusion_a1a2/
    roots.csv            je Schema und Root: A1, A2-Kontext, Fusion je Modell
    falltabelle.csv      A1-Klasse | B1_trigger | A2-Kontext | Fusion | Referenz
    klassen.csv          Recall, Precision, F1 je Klasse
    zusammenfassung.csv  je Schema, Modell und Ausgang
    fehlalarme.csv       Fehlalarme nach Herkunft
    wechsel.csv          Zielereignisse: A1 gegen Fusion
    kontext.csv          fusion_a2_bei_fokus nach Referenz und Konfiguration
    selbsttest.csv       die beiden Selbsttests je Falte

E-W-B-GEN, E-COMBI und die Live-Laeufe kommen in keiner Eingabe vor.
"""

from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import EVALUATION_DIR, FEATURES_DIR

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "NEW_analysis_captures"))
import analyse_kern as kern

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "features"))
import build_features as bf
from build_windows import AUSGESCHLOSSEN, WINDOWS_CSV

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "models"))
import fold_bezug as fb
from build_folds import FOLDS_CSV, KLASSEN, SCHEMATA_JSON
from train_eval import RegelFusion

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_candidates import AUS_DIR, KANDIDATEN_CSV, RUNS_CSV, VARIANTE, merkmalsspalten
from classify_candidates import MODELLE, SCHEMATA, Modelle
from dedup_eval import B1_EINGABEN, b1_zustand
from fusion_a1a3 import ZIELKLASSEN, kennwerte, status

FUSION_DIR = AUS_DIR / "fusion_a1a2"
ARBEIT_DIR = FUSION_DIR / "arbeit"
MELDUNGEN_CSV = AUS_DIR / "dedup" / "meldungen.csv"
EINGEFROREN_CSV = EVALUATION_DIR / "problem_a" / "vorhersagen.csv"   # Hauptlauf, Variante kern
A2_MERKMAL = "fusion_a2_bei_fokus"
HAUPTMODELL = "lr"
REGELN = ("B0", "B1_trigger")
ROOTS_CSV = FUSION_DIR / "roots.csv"
SELBSTTEST_CSV = FUSION_DIR / "selbsttest.csv"
# Sicht -> (Schema der Modelle, Konfigurationen der ausgewerteten Roots oder
# None fuer alle des Schemas). 'pooled' heisst nur A+B+C+D.
SICHTEN = {s: (s, None) for s in SCHEMATA} | {"C+D combined": ("pooled", ("C", "D"))}


def still(funktion, *argumente):
    with contextlib.redirect_stdout(io.StringIO()):
        return funktion(*argumente)


class FusionsModelle(Modelle):
    """Die drei eingefrorenen Verfahren mit der Regelbaseline der Fusion
    (RegelFusion aus Problem A) statt der von A1."""

    def __init__(self, tr: pd.DataFrame, spalten: list[str]) -> None:
        super().__init__(tr, spalten)
        w = (1.0 / (len(KLASSEN) * tr.groupby("klasse")["window_id"].transform("size"))
             ).to_numpy()
        self.d7 = RegelFusion(A2_MERKMAL)
        self.d7.lerne(tr, tr["klasse"], w)


def klassifiziere() -> None:
    """Je Schema und Falte anpassen, die Roots der Testruns bewerten, die
    eingefrorenen Regeln B0 und B1_trigger anwenden -> roots.csv."""
    a1_spalten = merkmalsspalten()
    schemata = json.loads(SCHEMATA_JSON.read_text(encoding="utf-8"))
    folds = pd.DataFrame(kern.lies_tabelle(FOLDS_CSV))
    folds["falte"] = folds["falte"].astype(int)
    zuordnung = pd.DataFrame(kern.lies_tabelle(fb.ZUORDNUNG_CSV))
    zuordnung["falte"] = zuordnung["falte"].astype(int)
    kand = pd.read_csv(KANDIDATEN_CSV)
    meldungen = pd.read_csv(MELDUNGEN_CSV, keep_default_na=False)
    eingefroren = pd.read_csv(EINGEFROREN_CSV, low_memory=False)
    fenster_liste = pd.DataFrame(kern.lies_tabelle(WINDOWS_CSV))
    for name, t in (("Kandidaten", kand), ("Falten", folds), ("A1-Meldungen", meldungen)):
        if set(t["condition"]) & set(AUSGESCHLOSSEN):
            raise ValueError(f"Ausgeschlossene Aufnahme in: {name}")
    roots = kand[kand["r1_rolle"] == "root"].copy()
    anker_fenster = {(c, r, int(a)): w for c, r, a, w in zip(
        fenster_liste["condition"], fenster_liste["run"], fenster_liste["anker_ns"],
        fenster_liste["window_id"]) if a != ""}

    FUSION_DIR.mkdir(parents=True, exist_ok=True)
    ARBEIT_DIR.mkdir(parents=True, exist_ok=True)
    kern.setze_ausgabe(ARBEIT_DIR, "a1a2_")
    baselines, ereignisse = still(fb.lade_aufnahmen)
    alle = baselines + ereignisse
    if {a.condition for a in alle} & set(AUSGESCHLOSSEN):
        raise ValueError("Ausgeschlossene Aufnahme geladen")

    cloud_je_kennung: dict[str, dict] = {}
    matrizen: dict[str, pd.DataFrame] = {}
    teile, selbsttest = [], []
    for schema in SCHEMATA:
        setname = f"fusion_a1a2_{schema}"
        manifest = json.loads((FEATURES_DIR / setname / "manifest.json").read_text(
            encoding="utf-8"))
        spalten = manifest["varianten"][VARIANTE]
        # Reihenfolge der Spalten wie im Manifest des Sets (so haette sie auch
        # train_eval.py); sie zaehlt beim Random Forest (max_features, Seed).
        if sorted(spalten) != sorted(a1_spalten + [A2_MERKMAL]):
            raise ValueError(f"{setname}: Variante {VARIANTE} ist nicht 13 A1-Merkmale + "
                             f"{A2_MERKMAL}")
        spalten_kern = manifest["varianten"]["kern"]
        pool = set(pd.read_csv(FEATURES_DIR / setname / "fenster.csv",
                               usecols=["window_id"])["window_id"])
        pool_k = roots[roots["konfiguration"].isin(schemata[schema]["konfigurationen"])]
        for falte in range(1, schemata[schema]["falten"] + 1):
            z = zuordnung[(zuordnung["schema"] == schema) & (zuordnung["falte"] == falte)].iloc[0]
            if z["kennung"] not in matrizen:
                matrizen[z["kennung"]] = pd.read_csv(fb.MATRIX_DIR / z["matrix"],
                                                     low_memory=False)
                cloud_je_kennung[z["kennung"]] = still(fb.wende_an, fb.BEZUG_DIR / z["bezug"],
                                                       alle)[0]
            matrix, cloud = matrizen[z["kennung"]], cloud_je_kennung[z["kennung"]]
            f = folds[(folds["schema"] == schema) & (folds["falte"] == falte)]
            test = set(zip(f.loc[f["rolle"] == "test", "condition"],
                           f.loc[f["rolle"] == "test", "run"]))
            train = set(zip(f.loc[f["rolle"] == "train", "condition"],
                            f.loc[f["rolle"] == "train", "run"]))
            if test & train:
                raise ValueError(f"{schema} Falte {falte}: Run in Training und Test")
            teil = matrix[matrix["window_id"].isin(pool)]
            lauf = list(zip(teil["condition"], teil["run"]))
            tr = teil[[x in train for x in lauf]]
            te_a = teil[[x in test for x in lauf]]

            # --- Selbsttest 1: Variante 'kern' = eingefrorene Problem-A-Vorhersagen ---
            pruef = FusionsModelle(tr, spalten_kern)
            gleich = True
            for name, (vor, _) in pruef.sage(te_a).items():
                soll = eingefroren[(eingefroren["set"] == setname)
                                   & (eingefroren["falte"] == falte)
                                   & (eingefroren["modell"] == name)].set_index("window_id")
                gleich &= bool((soll["vorhersage"].reindex(te_a["window_id"]).to_numpy()
                                == vor).all())
            if not gleich:
                raise ValueError(f"Selbsttest: {setname} Falte {falte} gibt die eingefrorenen "
                                 f"Problem-A-Vorhersagen nicht wieder")

            # --- Modelle der Fusion: 13 A1-Merkmale + A2-Koinzidenz ---
            modelle = FusionsModelle(tr, spalten)

            # --- Roots der Testruns mit dem A2-Merkmal am Root ---
            te = pool_k[[x in test for x in zip(pool_k["condition"], pool_k["run"])]].copy()
            if te.empty:
                selbsttest.append({"schema": schema, "falte": falte, "kennung": z["kennung"],
                                   "problem_a_vorhersagen_identisch": gleich, "roots": 0,
                                   "roots_an_fensteranker": 0, "a2_merkmal_wie_im_fenster": 0})
                continue
            te[A2_MERKMAL] = [
                bf.ethmerkmale(cloud.get((c, r)), None, False, int(s), int(e), int(t))[A2_MERKMAL]
                for c, r, s, e, t in zip(te["condition"], te["run"], te["start_ns"],
                                         te["end_ns"], te["kandidat_ns"])]
            # --- Selbsttest 2: Root = Ankerframe eines Fensters -> gleicher Wert ---
            je_fenster = matrix.set_index("window_id")[A2_MERKMAL]
            an_anker = [(wert, je_fenster.get(anker_fenster.get((c, r, int(t)))))
                        for c, r, t, wert in zip(te["condition"], te["run"], te["kandidat_ns"],
                                                 te[A2_MERKMAL])
                        if (c, r, int(t)) in anker_fenster]
            n_gleich = sum(float(a) == float(b) for a, b in an_anker)
            if n_gleich != len(an_anker):
                raise ValueError(f"Selbsttest: {schema} Falte {falte}: {A2_MERKMAL} am Root "
                                 f"weicht in {len(an_anker) - n_gleich} Faellen vom Fenster ab")
            selbsttest.append({"schema": schema, "falte": falte, "kennung": z["kennung"],
                               "problem_a_vorhersagen_identisch": gleich, "roots": len(te),
                               "roots_an_fensteranker": len(an_anker),
                               "a2_merkmal_wie_im_fenster": n_gleich})

            for name, (vor, _) in modelle.sage(te).items():
                t = te[["kandidat_id", "condition", "run", "konfiguration", "aufnahmeart",
                        "knoten_im_run", "kandidat_ns", "t_rel_s", "zweiter_52_vorhanden",
                        A2_MERKMAL]].copy()
                t.insert(0, "falte", falte)
                t.insert(0, "modell", name)
                t.insert(0, "schema", schema)
                t["vorhersage"] = vor
                teile.append(t)
            print(f"   {schema:<7}Falte {falte}   Bezug {z['kennung']}   {len(te)} Roots",
                  flush=True)
    v = pd.concat(teile, ignore_index=True)
    if v.groupby(["schema", "modell", "kandidat_id"]).size().max() != 1:
        raise ValueError("Ein Root liegt mehrfach im Test")
    pd.DataFrame(selbsttest).to_csv(SELBSTTEST_CSV, index=False, lineterminator="\n")

    # --- Ausgang: die eingefrorenen Regeln B0 und B1_trigger auf der Fusionsvorhersage ---
    v = v.sort_values(["schema", "modell", "condition", "run", "kandidat_ns"],
                      ignore_index=True)
    v["B0"] = np.where(v["vorhersage"] != "idle", v["vorhersage"], "")
    v["B1_trigger"] = ""
    v["b1_unterdrueckt"] = False
    for _, g in v.groupby(["schema", "modell", "condition", "run"], sort=False):
        zustand = b1_zustand(g[B1_EINGABEN], "trigger")
        v.loc[g.index, "b1_unterdrueckt"] = zustand["unterdrueckt"].to_numpy()
        v.loc[g.index, "B1_trigger"] = np.where(
            (g["vorhersage"] != "idle") & ~zustand["unterdrueckt"], g["vorhersage"], "")

    # --- A1 allein und die Referenz dazu (eingefrorene Ausgabe von A1) ---
    a1 = meldungen.pivot_table(index=["schema", "modell", "kandidat_id"], columns="variante",
                               values="gemeldet", aggfunc="first")
    kopf = meldungen[meldungen["variante"] == "B0"].set_index(
        ["schema", "modell", "kandidat_id"])
    idx = pd.MultiIndex.from_frame(v[["schema", "modell", "kandidat_id"]])
    if not idx.isin(kopf.index).all() or len(kopf) != len(v):
        raise ValueError("Roots der Fusion und Roots von A1 sind nicht dieselben")
    v["a1_klasse"] = kopf["vorhersage"].reindex(idx).to_numpy()
    for regel in REGELN:
        v[f"A1_{regel}"] = np.where(a1[regel].reindex(idx).to_numpy().astype(bool),
                                    v["a1_klasse"], "")
        v = v.rename(columns={regel: f"Fusion_{regel}"})
    for s in ("herkunft", "gt_typ", "gt_klasse", "gt_primaer_id"):
        v[s] = kopf[s].reindex(idx).to_numpy()
    v = v.rename(columns={"vorhersage": "fusion_klasse"})
    v.to_csv(ROOTS_CSV, index=False, lineterminator="\n")
    shutil.rmtree(ARBEIT_DIR, ignore_errors=True)


def werte_aus() -> None:
    """Kennzahlen, Falltabelle und Bericht - allein aus roots.csv."""
    def drucke(t: pd.DataFrame | pd.Series) -> None:
        print(t.to_string(na_rep="-").replace("\n", "\n   ").join(["   ", ""]))

    a1_spalten = merkmalsspalten()
    schemata = json.loads(SCHEMATA_JSON.read_text(encoding="utf-8"))
    v = pd.read_csv(ROOTS_CSV, keep_default_na=False)
    selbsttest = pd.read_csv(SELBSTTEST_CSV)
    if set(v["condition"]) & set(AUSGESCHLOSSEN):
        raise ValueError("Ausgeschlossene Aufnahme in roots.csv")
    runs = pd.read_csv(RUNS_CSV)
    ausgaenge = [f"{q}_{regel}" for q in ("A1", "Fusion") for regel in REGELN]
    klassen, zusammen, fehl, wechsel = [], [], [], []
    for schema, modell, alle_roots in (
            (sicht, modell, g if konf is None else g[g["konfiguration"].isin(konf)])
            for sicht, (quelle, konf) in SICHTEN.items()
            for modell, g in v[v["schema"] == quelle].groupby("modell", sort=False)):
        m = alle_roots[alle_roots["herkunft"] != "ziel_unsicher"]
        ziele = m[m["herkunft"] == "ziel"]
        h_basis = runs[(runs["aufnahmeart"] == "baseline") & runs["konfiguration"].isin(
            SICHTEN[schema][1] or schemata[SICHTEN[schema][0]]["konfigurationen"])
        ]["dauer_h"].sum()
        for spalte in ausgaenge:
            kw = kennwerte(m, spalte)
            klassen += [{"schema": schema, "modell": modell, "ausgang": spalte} | z for z in kw]
            gemeldet = m[m[spalte] != ""]
            richtig = gemeldet[(gemeldet["herkunft"] == "ziel")
                               & (gemeldet[spalte] == gemeldet["gt_klasse"])]
            falsch = gemeldet.drop(richtig.index)
            herkunft = np.where(falsch["herkunft"] == "ziel", "ziel_falsche_klasse",
                                falsch["herkunft"])
            for (h, klasse), n in pd.Series(1, index=pd.MultiIndex.from_arrays(
                    [herkunft, falsch[spalte]])).groupby(level=[0, 1]).sum().items():
                fehl.append({"schema": schema, "modell": modell, "ausgang": spalte,
                             "herkunft": h, "alert": klasse, "anzahl": int(n)})
            je_ziel = (gemeldet[gemeldet["gt_primaer_id"] != ""].groupby("gt_primaer_id").size()
                       .reindex(ziele["gt_primaer_id"]).fillna(0))
            basis_alerts = gemeldet[gemeldet["aufnahmeart"] == "baseline"]
            zusammen.append({
                "schema": schema, "modell": modell, "ausgang": spalte, "roots": len(m),
                "zielereignisse": len(ziele),
                "macro_f1": round(float(np.mean([z["f1"] for z in kw])), 4),
                "alerts": len(gemeldet), "alerts_richtig": len(richtig),
                "fehlalarme": len(falsch),
                "davon_falsche_klasse_am_ziel": int((herkunft == "ziel_falsche_klasse").sum()),
                "davon_restore": int((herkunft == "folge_restore").sum()),
                "davon_bericht_2h": int((herkunft == "bericht_2h").sum()),
                "davon_ohne_referenz": int((herkunft == "ohne_referenz").sum()),
                "ziele_ohne_alert": int((ziele[spalte] == "").sum()),
                "alerts_baseline": len(basis_alerts), "baseline_h": round(h_basis, 2),
                "alerts_baseline_je_h": round(len(basis_alerts) / h_basis, 3) if h_basis else "",
                "alerts_je_zielereignis": round(float(je_ziel.mean()), 3),
                "zielereignisse_mit_mehreren_alerts": int((je_ziel >= 2).sum())})
        for regel in REGELN:
            s_a1 = status(ziele[f"A1_{regel}"], ziele["gt_klasse"])
            s_f = status(ziele[f"Fusion_{regel}"], ziele["gt_klasse"])
            for (a, f), n in pd.crosstab(s_a1, s_f).stack().items():
                if n:
                    wechsel.append({"schema": schema, "modell": modell, "regel": regel,
                                    "a1": a, "fusion": f, "zielereignisse": int(n)})
    klassen, zusammen = pd.DataFrame(klassen), pd.DataFrame(zusammen)
    fehl, wechsel = pd.DataFrame(fehl), pd.DataFrame(wechsel)
    haupt = v[v["modell"] == HAUPTMODELL]
    haupt = pd.concat([haupt[haupt["schema"] == quelle] if konf is None else
                       haupt[(haupt["schema"] == quelle) & haupt["konfiguration"].isin(konf)]
                       .assign(schema=sicht) for sicht, (quelle, konf) in SICHTEN.items()],
                      ignore_index=True)
    falltabelle = (haupt.assign(a2_kontext=haupt[A2_MERKMAL].astype(int))
                   .groupby(["schema", "a1_klasse", "A1_B1_trigger", "a2_kontext",
                             "fusion_klasse", "Fusion_B1_trigger", "gt_typ"])
                   .size().rename("roots").reset_index())
    kontext = (haupt[haupt["schema"].isin(SCHEMATA)]
               .groupby(["schema", "konfiguration", "gt_typ"])[A2_MERKMAL]
               .agg(roots="size", mit_a2_kontext="sum").reset_index())
    kontext["mit_a2_kontext"] = kontext["mit_a2_kontext"].astype(int)
    for datei, t in (("klassen.csv", klassen), ("zusammenfassung.csv", zusammen),
                     ("fehlalarme.csv", fehl), ("wechsel.csv", wechsel),
                     ("falltabelle.csv", falltabelle), ("kontext.csv", kontext)):
        t.to_csv(FUSION_DIR / datei, index=False, lineterminator="\n")

    # ------------------------------------------------------------------ Bericht
    st, sichten = selbsttest, list(SICHTEN)
    print("\nProblem B, Fusion A1+A2 (out of fold; nur Entwicklungssatz; A1 eingefroren)")
    print(f"   Merkmale: {len(a1_spalten)} A1-Merkmale ({VARIANTE}) + {A2_MERKMAL}")
    print(f"   Selbsttest 1 (Variante kern = eingefrorene Problem-A-Vorhersagen): "
          f"{int(st['problem_a_vorhersagen_identisch'].sum())} von {len(st)} Falten")
    print(f"   Selbsttest 2 ({A2_MERKMAL} am Root = Wert des Fensters am selben Anker): "
          f"{int(st['a2_merkmal_wie_im_fenster'].sum())} von "
          f"{int(st['roots_an_fensteranker'].sum())} Roots")
    print(f"\n1. {A2_MERKMAL} an den Roots (Schema pooled), nach Referenz und Konfiguration")
    k = kontext[kontext["schema"] == "pooled"].assign(
        zelle=lambda x: x["mit_a2_kontext"].astype(str) + "/" + x["roots"].astype(str))
    drucke(k.pivot(index="gt_typ", columns="konfiguration", values="zelle"))
    z = zusammen[zusammen["modell"] == HAUPTMODELL]
    print("\n2. Logistische Regression: Macro-F1 je Schema und Ausgang")
    drucke(z.pivot(index="ausgang", columns="schema", values="macro_f1")[sichten]
           .reindex(ausgaenge))
    print("   Fehlalarme (Alerts, die kein richtig gemeldetes Ziel sind)")
    drucke(z.pivot(index="ausgang", columns="schema", values="fehlalarme")[sichten]
           .reindex(ausgaenge))
    print("   richtig gemeldete Zielereignisse")
    drucke(z.pivot(index="ausgang", columns="schema", values="alerts_richtig")[sichten]
           .reindex(ausgaenge))
    for schema in ("pooled", "C+D combined", "B", "C", "D"):
        print(f"\n3. Schema {schema}, logistische Regression")
        drucke(z[z["schema"] == schema].set_index("ausgang").drop(
            columns=["schema", "modell"]).T)
        kl = klassen[(klassen["schema"] == schema) & (klassen["modell"] == HAUPTMODELL)].copy()
        kl["zelle"] = (kl["recall"].map("{:.3f}".format) + " | "
                       + kl["precision"].map("{:.3f}".format) + " | "
                       + kl["f1"].map("{:.3f}".format))
        drucke(kl.pivot(index="klasse", columns="ausgang", values="zelle")[ausgaenge]
               .reindex(ZIELKLASSEN))
    print("\n4. Andere Modelle: Macro-F1 nach B1_trigger (A1 | Fusion)")
    andere = zusammen[zusammen["ausgang"].isin(["A1_B1_trigger", "Fusion_B1_trigger"])]
    drucke(andere.pivot_table(index=["modell", "ausgang"], columns="schema",
                              values="macro_f1")[sichten].reindex(
        [(mo, a) for mo in MODELLE for a in ("A1_B1_trigger", "Fusion_B1_trigger")]))
    print("\n5. Zielereignisse, LR nach B1_trigger: A1 gegen Fusion")
    w = wechsel[(wechsel["modell"] == HAUPTMODELL) & (wechsel["regel"] == "B1_trigger")]
    drucke(w.pivot_table(index=["schema", "a1"], columns="fusion", values="zielereignisse",
                         aggfunc="sum", fill_value=0).reindex(sichten, level=0))
    print("\n6. Falltabelle, Schema pooled, nur Roots, an denen sich A1 und Fusion "
          "unterscheiden oder A2-Kontext vorliegt")
    f = falltabelle[falltabelle["schema"] == "pooled"].drop(columns="schema")
    auff = f[(f["a2_kontext"] == 1) | (f["A1_B1_trigger"] != f["Fusion_B1_trigger"])
             | (f["a1_klasse"] != f["fusion_klasse"])]
    print(auff.replace("", "-").sort_values(["gt_typ", "roots"], ascending=[True, False])
          .to_string(index=False).replace("\n", "\n   ").join(["   ", ""]))
    print(f"\n   {FUSION_DIR}")


def main() -> None:
    if "--nur-auswertung" not in sys.argv[1:]:
        klassifiziere()
    werte_aus()


if __name__ == "__main__":
    main()
