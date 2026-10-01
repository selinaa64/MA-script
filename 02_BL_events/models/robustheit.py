#!/usr/bin/env python3
"""Stufe 6, Teil 4: Robustheitspruefungen fuer Problem A.

Zwei getrennte Pruefungen auf der Sicht A1, Variante 'kern+abstand'. Beide
aendern nichts am Hauptlauf und waehlen kein Modell aus.

1. STABILITAET DES RANDOM FOREST UEBER SEEDS
   Seeds 1 bis 5, sonst alles wie im Hauptlauf (Falten, Gewichte, Imputation,
   Hyperparameter). Die Spanne ueber die Seeds zeigt, wie stark das Ergebnis
   vom Zufall des Verfahrens abhaengt. Sie ist KEINE Unsicherheit der
   Generalisierung: die Daten sind in allen fuenf Laeufen dieselben.

2. SENSITIVITAET GEGENUEBER DEN HYPERPARAMETERN (nur B und pooled)
   Verschachtelte Kreuzvalidierung. Aussen die Falten des Hauptlaufs. Innen,
   ausschliesslich in der aeusseren Trainingsfalte, Leave-one-run-out: eine
   innere Falte haelt die Ereignisaufnahmen einer Konfiguration und
   Runnummer ganz zurueck (E-W, E-M, E-S zusammen, wie aussen); die
   Trainingsbaselines werden reihum auf die inneren Falten verteilt. Kein Run
   liegt innen in Training und Test.
       Raster   LR: C in LR_RASTER;  RF: min_samples_leaf in RF_RASTER
       Wahl     der Wert mit dem groessten Macro-F1 ueber alle inneren
                Testfenster; bei Gleichstand der Wert des Hauptlaufs, sonst
                der kleinste
   Mit dem gewaehlten Wert wird auf der ganzen aeusseren Trainingsfalte
   angepasst und die aeussere Testfalte einmal ausgewertet. Die aeussere
   Testfalte beeinflusst weder die Wahl des Werts noch die eines Modells.
   In A, C und D ist das nicht moeglich: dort hat jede Ereignisklasse im
   aeusseren Training nur einen Run.

   Zusaetzlich, nur zur Beschreibung: das aeussere Ergebnis fuer JEDEN Wert
   des Rasters. Daran ist abzulesen, wie empfindlich das Ergebnis ist; es
   dient nicht dazu, nachtraeglich einen besseren Wert fuer den Hauptlauf zu
   bestimmen.

SELBSTTEST. Mit dem Seed und den Werten des Hauptlaufs muessen sich die
Kennzahlen des Ablationslaufs (evaluation/problem_a/ablation_kern+abstand/)
genau wiederholen. Sonst Abbruch.

E-W-B-GEN und E-COMBI kommen in keiner Eingabe vor.

AUSGABE unter evaluation/problem_a/robustheit/
    seeds.csv               je Set, Seed und Falte: Macro-F1, CLOSE
    nested_innen.csv        je Schema, aeusserer Falte, Modell und Rasterwert:
                            inneres Macro-F1
    nested_aussen.csv       je Schema, aeusserer Falte und Modell: gewaehlter
                            Wert und aeusseres Ergebnis
    sensitivitaet.csv       je Set, Modell und Rasterwert: aeusseres Ergebnis
                            (out of fold), nur beschreibend
"""

from __future__ import annotations

import json
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.exceptions import ConvergenceWarning
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import EVALUATION_DIR, FEATURES_DIR

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "NEW_analysis_captures"))
from analyse_kern import lies_tabelle, schreibe_csv

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "features"))
from build_windows import KONFIGURATION_BASELINE
from make_feature_set import mit_auswertungsgruppe

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_folds import FOLDS_CSV, KLASSEN, SCHEMATA_JSON
from fold_bezug import MATRIX_DIR, ZUORDNUNG_CSV
from train_eval import LR_PARAMETER, RF_PARAMETER, RF_SEED, kennwerte

VARIANTE = "kern+abstand"
SICHT = "a1"
SEEDS = [1, 2, 3, 4, 5]
LR_RASTER = [0.1, 1.0, 10.0]
RF_RASTER = [1, 2, 5]
NESTED_SCHEMATA = ["B", "pooled"]
AUS_DIR = EVALUATION_DIR / "problem_a" / "robustheit"
HAUPTLAUF_DIR = EVALUATION_DIR / "problem_a" / f"ablation_{VARIANTE}"


def passe_an(modell: str, wert, seed: int, tr: pd.DataFrame, te: pd.DataFrame,
             spalten: list[str]) -> np.ndarray:
    """Imputation, Skalierung und Modell an tr anpassen, te vorhersagen.
    Genau wie im Hauptlauf: Median der Trainingsfalte, klassenbalancierte
    Gewichte hochgerechnet auf die Zahl der Trainingsfenster."""
    w = (1.0 / (len(KLASSEN) * tr.groupby("klasse")["window_id"].transform("size"))
         ).to_numpy() * len(tr)
    imputer = SimpleImputer(strategy="median", keep_empty_features=True)
    x_tr = imputer.fit_transform(tr[spalten].to_numpy(dtype=float))
    x_te = imputer.transform(te[spalten].to_numpy(dtype=float))
    if modell == "lr":
        skala = StandardScaler().fit(x_tr)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ConvergenceWarning)
            m = LogisticRegression(**(LR_PARAMETER | {"C": wert})).fit(
                skala.transform(x_tr), tr["klasse"], sample_weight=w)
        return m.predict(skala.transform(x_te))
    m = RandomForestClassifier(random_state=seed, n_jobs=-1,
                               **(RF_PARAMETER | {"min_samples_leaf": wert}))
    return m.fit(x_tr, tr["klasse"], sample_weight=w).predict(x_te)


def kurz(wahr: pd.Series, vorhersage: np.ndarray) -> dict:
    """Die Groessen, auf die es hier ankommt."""
    macro, zeilen = kennwerte(wahr, pd.Series(vorhersage, index=wahr.index))
    je = {z["klasse"]: z for z in zeilen}
    return {"macro_f1": macro, "close_recall": je["window_close"]["recall"],
            "close_f1": je["window_close"]["f1"], "open_recall": je["window_open"]["recall"],
            "shock_recall": je["shock"]["recall"]}


def innere_falten(tr: pd.DataFrame) -> dict[tuple[str, str], int]:
    """(condition, run) -> innere Falte. Ereignisaufnahmen einer Konfiguration
    und Runnummer bilden zusammen eine Falte; die Baselines des Trainings
    werden reihum verteilt (nach Name sortiert)."""
    runs = tr[["condition", "run", "konfiguration"]].drop_duplicates()
    ereignis = runs[~runs["condition"].isin(KONFIGURATION_BASELINE)]
    gruppen = sorted(set(zip(ereignis["konfiguration"], ereignis["run"])))
    falte = {(c, r): gruppen.index((k, r))
             for c, r, k in zip(ereignis["condition"], ereignis["run"],
                                ereignis["konfiguration"])}
    baselines = runs[runs["condition"].isin(KONFIGURATION_BASELINE)].sort_values(
        ["condition", "run"])
    for i, (c, r) in enumerate(zip(baselines["condition"], baselines["run"])):
        falte[(c, r)] = i % len(gruppen)
    return falte


def main() -> None:
    def drucke(t: pd.DataFrame | pd.Series) -> None:
        print(t.to_string(na_rep="-").replace("\n", "\n   ").join(["   ", ""]))

    schemata = json.loads(SCHEMATA_JSON.read_text(encoding="utf-8"))
    folds = pd.DataFrame(lies_tabelle(FOLDS_CSV))
    folds["falte"] = folds["falte"].astype(int)
    if set(folds["condition"]) & {"E-W-B-GEN", "E-COMBI"}:
        raise ValueError("Faltendatei enthaelt eine ausgeschlossene Aufnahme")
    zuordnung = pd.DataFrame(lies_tabelle(ZUORDNUNG_CSV))
    zuordnung["falte"] = zuordnung["falte"].astype(int)
    matrizen: dict[str, pd.DataFrame] = {}

    def daten(schema: str, falte: int, setname: str):
        datei = zuordnung.loc[(zuordnung["schema"] == schema)
                              & (zuordnung["falte"] == falte), "matrix"].iloc[0]
        if datei not in matrizen:
            matrizen[datei] = mit_auswertungsgruppe(
                pd.read_csv(MATRIX_DIR / datei, low_memory=False))
        m = matrizen[datei]
        manifest = json.loads((FEATURES_DIR / setname / "manifest.json")
                              .read_text(encoding="utf-8"))
        pool = set(pd.read_csv(FEATURES_DIR / setname / "fenster.csv",
                               usecols=["window_id"])["window_id"])
        teil = m[m["window_id"].isin(pool)]
        f = folds[(folds["schema"] == schema) & (folds["falte"] == falte)]
        test = set(zip(f.loc[f["rolle"] == "test", "condition"],
                       f.loc[f["rolle"] == "test", "run"]))
        ist_test = pd.Series([x in test for x in zip(teil["condition"], teil["run"])],
                             index=teil.index)
        return teil[~ist_test], teil[ist_test], manifest["varianten"][VARIANTE]

    a1_sets = {schema: next(x for x in s["sets"] if x.startswith(f"{SICHT}_"))
               for schema, s in schemata.items() if any(x.startswith(f"{SICHT}_")
                                                        for x in s["sets"])}
    t0 = time.time()

    # ---------------------------------------------------------------- Seeds
    seed_zeilen, oof = [], {}
    for schema, setname in a1_sets.items():
        for falte in range(1, schemata[schema]["falten"] + 1):
            tr, te, spalten = daten(schema, falte, setname)
            for seed in [RF_SEED] + SEEDS:
                vor = passe_an("rf", RF_PARAMETER["min_samples_leaf"], seed, tr, te, spalten)
                seed_zeilen.append({"set": setname, "seed": seed, "falte": falte,
                                    "testfenster": len(te)} | kurz(te["klasse"], vor))
                oof.setdefault((setname, seed), []).append(
                    pd.DataFrame({"klasse": te["klasse"].to_numpy(), "vorhersage": vor}))
        print(f"   Seeds {setname:<10}{time.time() - t0:.0f} s", flush=True)
    seed_oof = pd.DataFrame([{"set": s, "seed": seed}
                             | kurz(pd.concat(t)["klasse"].reset_index(drop=True),
                                    pd.concat(t)["vorhersage"].to_numpy())
                             for (s, seed), t in oof.items()])

    # --- Selbsttest gegen den Ablationslauf ---
    haupt = pd.read_csv(HAUPTLAUF_DIR / "metriken_set.csv")
    for setname in a1_sets.values():
        soll = float(haupt.loc[(haupt["set"] == setname) & (haupt["modell"] == "rf"),
                               "macro_f1"].iloc[0])
        ist = float(seed_oof.loc[(seed_oof["set"] == setname)
                                 & (seed_oof["seed"] == RF_SEED), "macro_f1"].iloc[0])
        if abs(soll - ist) > 1e-9:
            raise ValueError(f"Selbsttest: {setname} rf mit Seed {RF_SEED} ergibt {ist}, "
                             f"im Ablationslauf {soll}")
    print("Selbsttest bestanden: Random Forest mit dem Seed des Hauptlaufs wiederholt "
          "den Ablationslauf genau")

    # ------------------------------------------------- Sensitivitaet, Nested
    raster = {"lr": LR_RASTER, "rf": RF_RASTER}
    standard = {"lr": LR_PARAMETER["C"], "rf": RF_PARAMETER["min_samples_leaf"]}
    innen_zeilen, aussen_zeilen, sens_oof, nested_oof = [], [], {}, {}
    for schema in NESTED_SCHEMATA:
        setname = a1_sets[schema]
        for falte in range(1, schemata[schema]["falten"] + 1):
            tr, te, spalten = daten(schema, falte, setname)
            innere = innere_falten(tr)
            nummer = pd.Series([innere[x] for x in zip(tr["condition"], tr["run"])],
                               index=tr.index)
            for modell, werte in raster.items():
                punkte = {}
                for wert in werte:
                    # innen: nur Fenster der aeusseren Trainingsfalte
                    teile = []
                    for k in sorted(set(innere.values())):
                        i_tr, i_te = tr[nummer != k], tr[nummer == k]
                        if set(KLASSEN) - set(i_tr["klasse"]):
                            raise ValueError(f"{schema} Falte {falte} innen {k}: Klasse "
                                             f"fehlt im inneren Training")
                        teile.append(pd.DataFrame({
                            "klasse": i_te["klasse"].to_numpy(),
                            "vorhersage": passe_an(modell, wert, RF_SEED, i_tr, i_te,
                                                   spalten)}))
                    alle = pd.concat(teile, ignore_index=True)
                    punkte[wert] = kurz(alle["klasse"], alle["vorhersage"].to_numpy())
                    innen_zeilen.append({"schema": schema, "falte_aussen": falte,
                                         "modell": modell, "wert": wert,
                                         "innere_falten": len(set(innere.values()))}
                                        | {f"innen_{a}": b for a, b in punkte[wert].items()})
                    # aussen, je Rasterwert: nur beschreibend
                    vor = passe_an(modell, wert, RF_SEED, tr, te, spalten)
                    sens_oof.setdefault((setname, modell, wert), []).append(pd.DataFrame(
                        {"klasse": te["klasse"].to_numpy(), "vorhersage": vor}))
                    punkte[wert]["_aussen"] = vor
                bestes = max(p["macro_f1"] for p in punkte.values())
                kandidaten = [w for w, p in punkte.items()
                              if np.isclose(p["macro_f1"], bestes)]
                gewaehlt = standard[modell] if standard[modell] in kandidaten \
                    else min(kandidaten)
                vor = punkte[gewaehlt]["_aussen"]
                nested_oof.setdefault((setname, modell), []).append(pd.DataFrame(
                    {"klasse": te["klasse"].to_numpy(), "vorhersage": vor}))
                aussen_zeilen.append({
                    "schema": schema, "set": setname, "falte_aussen": falte, "modell": modell,
                    "gewaehlt": gewaehlt, "wert_hauptlauf": standard[modell],
                    "innen_macro_f1_gewaehlt": punkte[gewaehlt]["macro_f1"],
                    "innen_macro_f1_hauptlauf": punkte[standard[modell]]["macro_f1"],
                } | {f"aussen_{a}": b for a, b in kurz(te["klasse"], vor).items()}
                    | {f"aussen_hauptlauf_{a}": b for a, b in kurz(
                        te["klasse"], punkte[standard[modell]]["_aussen"]).items()})
            print(f"   Nested {schema:<8}Falte {falte}   {time.time() - t0:.0f} s", flush=True)

    def zusammen(tabellen: dict, namen: list[str]) -> pd.DataFrame:
        return pd.DataFrame([dict(zip(namen, schluessel))
                             | kurz(pd.concat(t, ignore_index=True)["klasse"],
                                    pd.concat(t, ignore_index=True)["vorhersage"].to_numpy())
                             for schluessel, t in tabellen.items()])

    sens = zusammen(sens_oof, ["set", "modell", "wert"])
    nested = zusammen(nested_oof, ["set", "modell"])
    schreibe_csv(AUS_DIR / "seeds.csv", seed_zeilen)
    schreibe_csv(AUS_DIR / "seeds_oof.csv", seed_oof.to_dict("records"))
    schreibe_csv(AUS_DIR / "nested_innen.csv", innen_zeilen)
    schreibe_csv(AUS_DIR / "nested_aussen.csv", aussen_zeilen)
    schreibe_csv(AUS_DIR / "nested_oof.csv", nested.to_dict("records"))
    schreibe_csv(AUS_DIR / "sensitivitaet.csv", sens.to_dict("records"))

    # ---------------------------------------------------------------- Ausgabe
    print(f"\nRobustheit Problem A, Sicht {SICHT}, Variante {VARIANTE}")
    print("\n1. Random Forest, Seeds 1 bis 5 (out of fold): Mittel, kleinster, groesster "
          f"Wert; daneben der Seed des Hauptlaufs ({RF_SEED}) und die logistische "
          "Regression (kein Zufall)")
    fuenf = seed_oof[seed_oof["seed"].isin(SEEDS)]
    lr = haupt[haupt["modell"] == "lr"].set_index("set")
    lrk = pd.read_csv(HAUPTLAUF_DIR / "metriken_klasse.csv")
    lrk = lrk[(lrk["modell"] == "lr") & (lrk["klasse"] == "window_close")].set_index("set")
    tab = []
    for setname in a1_sets.values():
        g = fuenf[fuenf["set"] == setname]
        h = seed_oof[(seed_oof["set"] == setname) & (seed_oof["seed"] == RF_SEED)].iloc[0]
        tab.append({
            "set": setname,
            "rf macro_f1": f"{g['macro_f1'].mean():.3f} ({g['macro_f1'].min():.3f}-"
                           f"{g['macro_f1'].max():.3f})",
            "rf hauptlauf": f"{h['macro_f1']:.3f}",
            "rf close_recall": f"{g['close_recall'].mean():.3f} ({g['close_recall'].min():.3f}"
                               f"-{g['close_recall'].max():.3f})",
            "rf close_f1": f"{g['close_f1'].mean():.3f} ({g['close_f1'].min():.3f}-"
                           f"{g['close_f1'].max():.3f})",
            "lr macro_f1": f"{lr.at[setname, 'macro_f1']:.3f}",
            "lr close_recall": f"{lrk.at[setname, 'recall']:.3f}",
            "lr close_f1": f"{lrk.at[setname, 'f1']:.3f}"})
    drucke(pd.DataFrame(tab).set_index("set"))
    je_falte = pd.DataFrame(seed_zeilen)
    je_falte = je_falte[je_falte["seed"].isin(SEEDS)]
    print("   Spanne des Macro-F1 je Falte ueber die fuenf Seeds (kleinster-groesster Wert)")
    drucke(je_falte.groupby(["set", "falte"])["macro_f1"].agg(
        lambda x: f"{x.min():.3f}-{x.max():.3f}").unstack("falte"))

    print("\n2. Sensitivitaet, aeusseres Ergebnis je Rasterwert (out of fold; nur "
          "beschreibend, nicht zur Wahl benutzt)")
    drucke(sens.set_index(["set", "modell", "wert"])[
        ["macro_f1", "close_recall", "close_f1", "open_recall", "shock_recall"]])

    a = pd.DataFrame(aussen_zeilen)
    print("\n3. Verschachtelte Wahl: je aeusserer Falte gewaehlter Wert (innen bestes "
          "Macro-F1) und aeusseres Macro-F1 mit dem gewaehlten bzw. dem festen Wert")
    drucke(a[["schema", "falte_aussen", "modell", "gewaehlt", "wert_hauptlauf",
              "innen_macro_f1_gewaehlt", "innen_macro_f1_hauptlauf", "aussen_macro_f1",
              "aussen_hauptlauf_macro_f1", "aussen_close_recall",
              "aussen_hauptlauf_close_recall"]].set_index(["schema", "falte_aussen",
                                                           "modell"]))
    print("   Out of fold ueber die aeusseren Falten: verschachtelt gewaehlt")
    drucke(nested.set_index(["set", "modell"])[["macro_f1", "close_recall", "close_f1"]])
    i = pd.DataFrame(innen_zeilen)
    print("   Inneres Macro-F1 je Rasterwert (Mittel ueber die aeusseren Falten)")
    drucke(i.pivot_table(index=["schema", "modell"], columns="wert",
                         values="innen_macro_f1").round(4))
    print(f"\n   {AUS_DIR}")


if __name__ == "__main__":
    main()
