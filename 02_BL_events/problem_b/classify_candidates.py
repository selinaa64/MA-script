#!/usr/bin/env python3
"""Problem B, Stufe 2: Root-Kandidaten klassifizieren (out of fold) und roh
auswerten - VOR jeder Deduplizierung der Rueckstellung.

ABLAUF JE AEUSSERER FALTE (dieselben Falten wie Problem A, build_folds.py)
    1. Training wie in Problem A eingefroren: die Problem-A-Fenster der
       Trainingsruns (Sicht A1, Variante kern+abstand), klassenbalancierte
       Gewichte, Median-Imputation und - fuer die logistische Regression -
       Skalierung aus der Trainingsfalte.
    2. Vorhersage auf den ROOT-Kandidaten der Test-Runs der Falte
       (kandidaten_roh.csv, r1_rolle = root). immediate_followup-Kandidaten
       werden nicht klassifiziert (R1 steht vor dem Klassifikator).
    Kein Kandidat eines Test-Runs geht in Training, Imputation oder
    Skalierung ein. Jeder Root-Kandidat wird je Schema genau einmal
    vorhergesagt.

MODELLE (unveraendert aus Problem A, keine Suche, keine Schwelle)
    lr   Hauptmodell: multinomiale logistische Regression, L2, C = 1
    rf   sekundaer: Random Forest mit den eingefrorenen Parametern und Seed
    d7   Regelbaseline (feste A1-Blaetter, Blattklasse aus der Trainingsfalte)

SELBSTTEST. Dieselben Modelle muessen auf den Problem-A-Testfenstern der
Falte genau die eingefrorenen Vorhersagen ergeben
(evaluation/problem_a/ablation_kern+abstand/vorhersagen.csv). Sonst Abbruch.
Damit ist belegt, dass hier kein anderes Modell laeuft als das eingefrorene.

WAHRSCHEINLICHKEITEN. Fuer lr und rf werden die predict_proba-Werte
gespeichert. Wegen der klassenbalancierten Trainingsgewichte sind sie KEINE
kalibrierten Wahrscheinlichkeiten fuer den Live-Betrieb; an ihnen wird keine
Schwelle gewaehlt.

AUSWERTUNG (die Referenz kommt erst nach der Vorhersage dazu)
    Zielereignisse (anchor_status ok): Konfusionsmatrix, Recall, Precision,
    F1 je Klasse und Macro-F1 ueber die vier Zielklassen als diagnostische
    Groesse. Precision und F1 hier NUR unter den Zielkandidaten: das ist die
    reine Klassifikationsguete. Die Kennzahlen auf Ereignisebene, in denen
    Nicht-Ziel-Roots als Fehlalarm zaehlen, rechnet dedup_eval.py (B0, B1).
    Nicht-Ziel-Root-Kandidaten getrennt nach Herkunft (folge_restore,
    bericht_2h, ohne_referenz): Anteil als idle, Verteilung der uebrigen.
    ZIEL_UNSICHER (3 Root-Kandidaten, deren Referenzanker zeitlich unsicher
    ist) geht in KEINE zusammengefasste Kennzahl ein, weder als Ziel noch
    als Nicht-Ziel. Die drei Faelle werden einzeln aufgefuehrt.
    Dazu je Konfiguration, je Falte, Langzeitbaselines getrennt.
    Das sind Zahlen VOR der Deduplizierung der Rueckstellung: jede
    Rueckstellung, die nicht als idle vorhergesagt wird, waere im Live-Betrieb
    eine zusaetzliche Meldung.

RUECKSTELLUNG (nur Analyse, keine Regel)
    Fuer jeden Root-Kandidaten: Zeit seit dem letzten und dem vorletzten
    Root-Kandidaten desselben Knotens und deren Vorhersagen. Daraus die
    Tabelle restore_analyse.csv fuer alle Rueckstellungen und, zum Vergleich,
    alle eigenstaendigen Erschuetterungen.

E-W-B-GEN und E-COMBI kommen in keiner Eingabe vor.

AUSGABE unter problem_b/klassifikation/
    vorhersagen.csv        je Schema, Modell und Root-Kandidat: Vorhersage,
                           Wahrscheinlichkeiten, Abstaende im Root-Strom
    ziele_klasse.csv       Recall, Precision, F1 je Zielklasse
    ziele_konfusion.csv    Konfusionsmatrix der Zielereignisse
    nichtziele.csv         Vorhersagen der Nicht-Ziel-Root-Kandidaten
    je_falte.csv           Kennwerte je Falte
    restore_analyse.csv    siehe oben
"""

from __future__ import annotations

import json
import sys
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
from build_windows import AUSGESCHLOSSEN

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "models"))
from build_folds import FOLDS_CSV, KLASSEN, SCHEMATA_JSON
from train_eval import LR_PARAMETER, RF_PARAMETER, RF_SEED, RegelA1

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_candidates import AUS_DIR, KANDIDATEN_CSV, VARIANTE, merkmalsspalten

KANDIDATEN_GT_CSV = AUS_DIR / "kandidaten_gt.csv"
KLASS_DIR = AUS_DIR / "klassifikation"
EINGEFROREN_CSV = EVALUATION_DIR / "problem_a" / f"ablation_{VARIANTE}" / "vorhersagen.csv"
ZIELKLASSEN = ["window_open", "window_close", "motion", "shock"]
SCHEMATA = ["A", "B", "C", "D", "pooled"]
MODELLE = ["d7", "lr", "rf"]


class Modelle:
    """Die drei eingefrorenen Verfahren, angepasst an eine Trainingsfalte."""

    def __init__(self, tr: pd.DataFrame, spalten: list[str], mit_rf: bool = True) -> None:
        """mit_rf = False laesst den Random Forest weg (Replay-Test des
        Live-Trackers, der nur die logistische Regression braucht)."""
        self.spalten = spalten
        w = (1.0 / (len(KLASSEN) * tr.groupby("klasse")["window_id"].transform("size"))
             ).to_numpy()
        self.imputer = SimpleImputer(strategy="median", keep_empty_features=True)
        x = self.imputer.fit_transform(tr[spalten].to_numpy(dtype=float))
        self.skala = StandardScaler().fit(x)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ConvergenceWarning)
            self.lr = LogisticRegression(**LR_PARAMETER).fit(
                self.skala.transform(x), tr["klasse"], sample_weight=w * len(tr))
        self.rf = None
        if mit_rf:
            self.rf = RandomForestClassifier(random_state=RF_SEED, n_jobs=-1,
                                             **RF_PARAMETER).fit(
                x, tr["klasse"], sample_weight=w * len(tr))
        self.d7 = RegelA1()
        self.d7.lerne(tr, tr["klasse"], w)

    def sage(self, daten: pd.DataFrame) -> dict[str, tuple[np.ndarray, pd.DataFrame | None]]:
        """Modell -> (Vorhersage, Wahrscheinlichkeiten je Klasse oder None)."""
        x = self.imputer.transform(daten[self.spalten].to_numpy(dtype=float))
        aus = {"d7": (self.d7.sage(daten), None)}
        for name, modell, eingabe in (("lr", self.lr, self.skala.transform(x)),
                                      ("rf", self.rf, x)):
            if modell is None:
                continue
            p = pd.DataFrame(modell.predict_proba(eingabe),
                             columns=[f"p_{k}" for k in modell.classes_]).round(6)
            aus[name] = (modell.predict(eingabe), p)
        return aus


def prf(wahr: pd.Series, vor: pd.Series, klasse: str) -> tuple[float, float, float]:
    tp = int(((wahr == klasse) & (vor == klasse)).sum())
    n_w, n_v = int((wahr == klasse).sum()), int((vor == klasse).sum())
    r = tp / n_w if n_w else float("nan")
    p = tp / n_v if n_v else 0.0
    f = 2 * p * r / (p + r) if n_w and p + r else 0.0 if n_w else float("nan")
    return round(r, 4), round(p, 4), round(f, 4)


def main() -> None:
    def drucke(t: pd.DataFrame | pd.Series) -> None:
        print(t.to_string(na_rep="-").replace("\n", "\n   ").join(["   ", ""]))

    spalten = merkmalsspalten()
    schemata = json.loads(SCHEMATA_JSON.read_text(encoding="utf-8"))
    folds = pd.DataFrame(lies_tabelle(FOLDS_CSV))
    folds["falte"] = folds["falte"].astype(int)
    kand = pd.read_csv(KANDIDATEN_CSV)
    if (set(kand["condition"]) | set(folds["condition"])) & set(AUSGESCHLOSSEN):
        raise ValueError("Ausgeschlossene Aufnahme in einer Eingabe")
    roots = kand[kand["r1_rolle"] == "root"].copy()
    eingefroren = pd.read_csv(EINGEFROREN_CSV)

    # Abstaende im Root-Strom (beobachtbar): letzter und vorletzter Root desselben Knotens
    g = roots.groupby(["condition", "run", "knoten_im_run"])
    roots["dt_root_1_s"] = g["kandidat_ns"].diff() / 1e9
    roots["dt_root_2_s"] = g["kandidat_ns"].diff(2) / 1e9
    roots["root_davor_1"] = g["kandidat_id"].shift(1)
    roots["root_davor_2"] = g["kandidat_id"].shift(2)

    teile = []
    for schema in SCHEMATA:
        setname = f"a1_{schema}"
        fenster = pd.read_csv(FEATURES_DIR / setname / "features.csv")
        pool_k = roots[roots["konfiguration"].isin(schemata[schema]["konfigurationen"])]
        for falte in range(1, schemata[schema]["falten"] + 1):
            f = folds[(folds["schema"] == schema) & (folds["falte"] == falte)]
            test = set(zip(f.loc[f["rolle"] == "test", "condition"],
                           f.loc[f["rolle"] == "test", "run"]))
            train = set(zip(f.loc[f["rolle"] == "train", "condition"],
                            f.loc[f["rolle"] == "train", "run"]))
            if test & train:
                raise ValueError(f"{schema} Falte {falte}: Run in Training und Test")
            lauf = list(zip(fenster["condition"], fenster["run"]))
            tr = fenster[[x in train for x in lauf]]
            te_a = fenster[[x in test for x in lauf]]
            modelle = Modelle(tr, spalten)

            # --- Selbsttest gegen die eingefrorenen Problem-A-Vorhersagen ---
            for name, (vor, _) in modelle.sage(te_a).items():
                soll = eingefroren[(eingefroren["set"] == setname)
                                   & (eingefroren["falte"] == falte)
                                   & (eingefroren["modell"] == name)].set_index("window_id")
                if not (soll["vorhersage"].reindex(te_a["window_id"]).to_numpy() == vor).all():
                    raise ValueError(f"Selbsttest: {setname} Falte {falte} {name} weicht von "
                                     f"den eingefrorenen Vorhersagen ab")

            # --- Root-Kandidaten der Test-Runs ---
            te = pool_k[[x in test for x in zip(pool_k["condition"], pool_k["run"])]]
            if te.empty:
                continue
            for name, (vor, p) in modelle.sage(te).items():
                t = te[["kandidat_id", "condition", "run", "konfiguration", "aufnahmeart",
                        "knoten_im_run", "kandidat_ns", "t_rel_s", "dt_root_1_s", "dt_root_2_s",
                        "root_davor_1", "root_davor_2"]].copy()
                t.insert(0, "falte", falte)
                t.insert(0, "modell", name)
                t.insert(0, "schema", schema)
                t["vorhersage"] = vor
                for k in KLASSEN:
                    t[f"p_{k}"] = p[f"p_{k}"].to_numpy() if p is not None else np.nan
                teile.append(t)
    v = pd.concat(teile, ignore_index=True)
    print("Selbsttest bestanden: die Modelle ergeben auf den Problem-A-Testfenstern genau "
          "die eingefrorenen Vorhersagen (alle Falten, d7, lr, rf)")

    # jeder Root-Kandidat des Schemas genau einmal je Modell
    for schema in SCHEMATA:
        soll = set(roots.loc[roots["konfiguration"].isin(
            schemata[schema]["konfigurationen"]), "kandidat_id"])
        for name in MODELLE:
            ist = v.loc[(v["schema"] == schema) & (v["modell"] == name), "kandidat_id"]
            if ist.duplicated().any() or set(ist) != soll:
                raise ValueError(f"{schema} {name}: nicht jeder Root-Kandidat genau einmal")

    # Vorhersagen der vorangehenden Root-Kandidaten (im selben Schema und Modell)
    schluessel = v.set_index(["schema", "modell", "kandidat_id"])["vorhersage"]
    for n in (1, 2):
        v[f"vorhersage_root_davor_{n}"] = [
            schluessel.get((s, m, k), "") if isinstance(k, str) else ""
            for s, m, k in zip(v["schema"], v["modell"], v[f"root_davor_{n}"])]

    # ------------------------- ab hier Referenz, nur zum Bewerten -------------------------
    gt = pd.read_csv(KANDIDATEN_GT_CSV, usecols=["kandidat_id", "gt_typ", "gt_klasse",
                                                 "gt_status", "gt_primaer_id"])
    v = v.merge(gt, on="kandidat_id", how="left", validate="many_to_one")
    v["herkunft"] = np.where(v["gt_typ"].str.startswith("ziel:"), "ziel",
                             np.where(v["gt_typ"].str.startswith("ziel_unsicher"),
                                      "ziel_unsicher", v["gt_typ"]))
    KLASS_DIR.mkdir(parents=True, exist_ok=True)
    v.to_csv(KLASS_DIR / "vorhersagen.csv", index=False)

    je_klasse, konfusion, nichtziele, je_falte = [], [], [], []
    for (schema, modell), g in v.groupby(["schema", "modell"], sort=False):
        ziel = g[g["herkunft"] == "ziel"]
        for k in ZIELKLASSEN:
            r, p_ziel, f_ziel = prf(ziel["gt_klasse"], ziel["vorhersage"], k)
            je_klasse.append({"schema": schema, "modell": modell, "klasse": k,
                              "zielkandidaten": int((ziel["gt_klasse"] == k).sum()),
                              "recall": r, "precision_nur_ziele": p_ziel,
                              "f1_nur_ziele": f_ziel})
        for (wahr, vor), n in ziel.groupby(["gt_klasse", "vorhersage"]).size().items():
            konfusion.append({"schema": schema, "modell": modell, "klasse": wahr,
                              "vorhersage": vor, "kandidaten": int(n)})
        for herkunft, t in g[~g["herkunft"].isin(["ziel", "ziel_unsicher"])].groupby(
                "herkunft"):
            zaehlung = t["vorhersage"].value_counts()
            nichtziele.append({"schema": schema, "modell": modell, "herkunft": herkunft,
                               "kandidaten": len(t),
                               "als_idle": int(zaehlung.get("idle", 0)),
                               "anteil_idle": round(float(zaehlung.get("idle", 0) / len(t)), 4)}
                              | {f"als_{k}": int(zaehlung.get(k, 0)) for k in ZIELKLASSEN})
        for falte, t in g.groupby("falte"):
            z = t[t["herkunft"] == "ziel"]
            f1 = [prf(z["gt_klasse"], z["vorhersage"], k)[2] for k in ZIELKLASSEN]
            rest = t[t["herkunft"] == "folge_restore"]
            je_falte.append({
                "schema": schema, "modell": modell, "falte": falte, "zielkandidaten": len(z),
                "richtig": int((z["gt_klasse"] == z["vorhersage"]).sum()),
                "macro_f1_ziele": round(float(np.nanmean(f1)), 4),
                **{f"recall_{k}": prf(z["gt_klasse"], z["vorhersage"], k)[0]
                   for k in ZIELKLASSEN},
                "restores": len(rest),
                "restores_als_idle": int((rest["vorhersage"] == "idle").sum())})
    schreibe_csv(KLASS_DIR / "ziele_klasse.csv", je_klasse)
    schreibe_csv(KLASS_DIR / "ziele_konfusion.csv", konfusion)
    schreibe_csv(KLASS_DIR / "nichtziele.csv", nichtziele)
    schreibe_csv(KLASS_DIR / "je_falte.csv", je_falte)

    # --- Rueckstellungen und eigenstaendige Erschuetterungen nebeneinander ---
    merkmale = kand.set_index("kandidat_id")[spalten]
    typ_von = gt.set_index("kandidat_id")["gt_typ"]
    ra = v[(v["schema"] == "pooled") & v["gt_typ"].isin(["folge_restore", "ziel:shock"])].copy()
    for n in (1, 2):
        ra[f"gt_typ_root_davor_{n}"] = ra[f"root_davor_{n}"].map(typ_von).fillna("")
    ra = ra.join(merkmale, on="kandidat_id")
    ra.to_csv(KLASS_DIR / "restore_analyse.csv", index=False)

    # ------------------------------------ Ausgabe ------------------------------------
    k = pd.DataFrame(je_klasse)
    print(f"\nProblem B, Root-Kandidaten out of fold (vor der Deduplizierung der "
          f"Rueckstellung): {roots['kandidat_id'].nunique()} Root-Kandidaten")
    print("   Herkunft der Root-Kandidaten (Referenz, nur zur Bewertung): "
          f"{v[(v['schema'] == 'pooled') & (v['modell'] == 'lr')]['herkunft'].value_counts().to_dict()}")

    print("\n1. Zielereignisse (anchor_status ok), gepoolt: Recall, Precision, F1 je Klasse")
    kp = k[k["schema"] == "pooled"].set_index(["modell", "klasse"]).drop(columns="schema")
    drucke(kp.reindex([(m, kl) for m in ("lr", "rf", "d7") for kl in ZIELKLASSEN]))
    macro = k.groupby(["schema", "modell"]).agg(
        macro_f1_nur_ziele=("f1_nur_ziele", "mean"),
        recall_mittel=("recall", "mean")).round(4)
    print("   Macro-F1 ueber die vier Zielklassen, nur unter Zielkandidaten (diagnostisch; "
          "Ereignisebene mit Fehlalarmen: dedup_eval.py), je Schema")
    drucke(macro.unstack("modell").reindex(SCHEMATA))

    print("\n2. Konfusionsmatrix der Zielereignisse, gepoolt (Zeile = Referenz)")
    kf = pd.DataFrame(konfusion)
    for modell in ("lr", "rf", "d7"):
        t = kf[(kf["schema"] == "pooled") & (kf["modell"] == modell)].pivot_table(
            index="klasse", columns="vorhersage", values="kandidaten", fill_value=0)
        print(f"   {modell}")
        drucke(t.astype(int).reindex(ZIELKLASSEN))

    print("\n3. Nicht-Ziel-Root-Kandidaten, gepoolt: Vorhersagen je Herkunft")
    nz = pd.DataFrame(nichtziele)
    drucke(nz[nz["schema"] == "pooled"].drop(columns="schema")
           .set_index(["herkunft", "modell"]).sort_index())
    b = v[(v["schema"] == "pooled") & (v["gt_typ"] == "bericht_2h")]
    print("   2-h-Berichte je Langzeitbaseline (Vorhersagen)")
    drucke(pd.crosstab([b["condition"], b["modell"]], b["vorhersage"]))
    u = v[(v["schema"] == "pooled") & v["herkunft"].isin(["ziel_unsicher", "ohne_referenz"])]
    print("   Zielereignisse mit unsicherem Anker und Kandidaten ohne Referenz, einzeln")
    drucke(u.pivot_table(index=["herkunft", "condition", "run", "t_rel_s", "gt_typ"],
                         columns="modell", values="vorhersage", aggfunc="first"))

    print("\n4. Je Konfiguration (eigenes Schema): Recall der Zielklassen und Rueckstellungen "
          "als idle")
    f = pd.DataFrame(je_falte)
    je_schema = k.pivot_table(index=["schema", "modell"], columns="klasse", values="recall")
    je_schema = je_schema[ZIELKLASSEN].join(
        nz[nz["herkunft"] == "folge_restore"].set_index(["schema", "modell"])[
            ["kandidaten", "als_idle"]].rename(columns={"kandidaten": "restores",
                                                        "als_idle": "restores_als_idle"}))
    drucke(je_schema.reindex([(s, m) for s in SCHEMATA for m in ("lr", "rf", "d7")]))
    print("\n5. Je Falte, logistische Regression")
    drucke(f[f["modell"] == "lr"].drop(columns="modell").set_index(["schema", "falte"]))

    print("\n6. Rueckstellungen gegen eigenstaendige Erschuetterungen, gepoolt, logistische "
          "Regression (nur Analyse)")
    lr = ra[ra["modell"] == "lr"]
    drucke(pd.crosstab([lr["gt_typ"], lr["vorhersage"]],
                       lr["vorhersage_root_davor_1"].replace("", "(kein Root davor)")
                       .rename("vorhersage des Root davor")))
    drucke(lr.groupby(["gt_typ", "vorhersage_root_davor_1"])["dt_root_1_s"].agg(
        ["size", "min", "median", "max"]).round(2))
    print(f"\n   {KLASS_DIR}")


if __name__ == "__main__":
    main()
