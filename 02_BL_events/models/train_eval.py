#!/usr/bin/env python3
"""Stufe 6, Teil 3: Training und Auswertung fuer Problem A (Hauptlauf).

Je Feature-Set und Falte: Regelbaseline D7, logistische Regression und
Random Forest an der Trainingsfalte anpassen, auf die vollstaendige Testfalte
anwenden, die Vorhersagen aller Falten (out of fold) zusammenfuehren und
auswerten.

Arbeitsplan: docs/feature_sets_event_classifier_ids_aktualisiert_v3.md,
Phase 5. Alle Festlegungen vom 02.10.2026.

WAS PROBLEM A BEANTWORTET
    "Sind die Aktionen anhand dieser Metadaten separierbar?" - auf Fenstern,
    deren Lage aus der Referenz stammt (Oracle-Segmentierung), mit einer
    bewusst sauberen Negativklasse (clean idle). Die Zahlen sind KEINE
    Erkennungs- oder Fehlalarmraten fuer den Live-Betrieb (Problem B).
    Die Kreuzvalidierung ist eine Cross-Run-Evaluation innerhalb des
    Entwicklungssatzes: Merkmalsliste und Blattstruktur der Regelbaseline
    wurden am ganzen Entwicklungssatz entworfen und dann eingefroren.

JE FALTE, NUR AUS DER TRAININGSFALTE
    Bezug        die Matrix der Falte (fold_bezug.py): Kandidaten auf eth0
                 mit einem Bezug, der nur Baselines ausserhalb des Tests kennt
    Gewichte     klassenbalanciert, 1 / (5 * Trainingsfenster der Klasse)
    Imputation   Median der Trainingsfalte je Spalte; keine Missing-
                 Indikatoren. Eine Spalte, die im Training nur NaN hat,
                 wird 0
    Skalierung   nur fuer die logistische Regression: Mittel und Streuung
                 der (imputierten) Trainingsfalte
    Die Testfalte bleibt vollstaendig und ungewichtet; nichts an ihr geht in
    eine dieser Groessen ein.

MODELLE (fest, keine Suche, keine Auswahl an den Testfalten)
    d7     Regelbaseline: Entscheidungsliste mit festen Blaettern, Klasse je
           Blatt aus der Trainingsfalte (groesstes summiertes Gewicht;
           Gleichstand, numerisch tolerant geprueft -> idle; leeres Blatt ->
           groeberes Blatt -> idle). Je Sicht:
             a1           Blaetter nach 52-B- und 51-B-Frames des Fokus-Knotens
             a2           eindimensionale Signaturbaseline: ohne Kandidat ein
                          Blatt, mit Kandidat 1-NN auf a2_nutzlast_vom. Die
                          Spalte gehoert zur Gruppe a2_signatur und ist fuer
                          lr und rf nicht freigegeben; die Regel liest sie
                          aus der Matrix der Falte, nicht aus den Spalten
                          des Sets. Sie belegt nicht, dass die absolute
                          Nutzlast ein robustes Merkmal waere
             fusion       jedes A1-Blatt geteilt nach der Koinzidenz
           Fuer fusion_a1a3 zusaetzlich d7_a3: Nachschlagen von
           a3_nutzlast_bei_fokus (Seitenkanal, getrennt berichtet).
    lr     multinomiale logistische Regression, L2, C = 1
    rf     Random Forest, 500 Baeume, min_samples_leaf = 2, max_features =
           sqrt, keine Tiefenbegrenzung, Seed RF_SEED
    Die Gewichte gehen als sample_weight ein, hochgerechnet auf die Zahl der
    Trainingsfenster (mittleres Gewicht 1). Ohne das waere bei Summe 1 der
    Datenterm der Regression gegenueber der L2-Strafe verschwindend klein;
    C = 1 hat nur mit dieser Skalierung seine uebliche Bedeutung.

SPALTEN
    Hauptlauf: die Variante 'kern' des Sets (Manifest aus make_feature_set).
    ABLATIONEN: derselbe Lauf mit einer anderen Variante,
        python models/train_eval.py --variante kern+abstand --sichten a1
    (ebenso kern+history, kern+abstand+history). Alles andere bleibt gleich:
    Falten, Gewichte, Imputation, Hyperparameter, Seed. Die Regelbaseline
    benutzt die zusaetzlichen Spalten nicht und aendert sich deshalb nicht.
    Die Ausgabe liegt dann unter evaluation/problem_a/ablation_<variante>/.
    Eine Ablation waehlt kein Modell aus; sie zeigt, woran die Leistung haengt.

AUSWERTUNG (out of fold, alle Testfenster)
    Je Set und Modell: Macro-F1 ueber die fuenf Klassen, Precision, Recall
    und F1 je Klasse, Konfusionsmatrix; dazu je Falte.
    Die Klasse idle getrennt je Auswertungsgruppe (hn_bericht_52b,
    hn_austausch, idle_raster, sonderverkehr): Anteil richtig als idle
    erkannter Fenster und wohin die uebrigen gehen. Die seltene Gruppe
    hn_bericht_52b wird ueber alle Falten zusammengefasst.
    Hauptauswertung sind die 15 Sets a1, a2, fusion_a1a2 je A, B, C, D,
    pooled. fusion_a1a3 und d7_a3 werden getrennt berichtet.

AUSGABE unter evaluation/problem_a/
    vorhersagen.csv      jedes Testfenster je Set und Modell
    metriken_set.csv     Macro-F1 und Kennwerte je Set und Modell
    metriken_klasse.csv  Precision, Recall, F1 je Klasse
    metriken_falte.csv   Macro-F1 und Recall je Klasse je Falte
    konfusion.csv        Konfusionsmatrix je Set und Modell
    idle_gruppen.csv     idle je Auswertungsgruppe
    d7_blaetter.csv      gelernte Klasse je Blatt, Set und Falte
    lauf.json            Parameter des Laufs
"""

from __future__ import annotations

import argparse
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
from make_feature_set import mit_auswertungsgruppe

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_folds import FOLDS_CSV, GEWICHTE_CSV, KLASSEN, SCHEMATA_JSON
from fold_bezug import MATRIX_DIR, ZUORDNUNG_CSV

AUS_DIR = EVALUATION_DIR / "problem_a"

# Spalten, die lr und rf sehen duerfen (Spaltenverzeichnis aus build_features).
ERLAUBT = {z["spalte"] for z in lies_tabelle(FEATURES_DIR / "_roh" / "merkmale_spalten.csv")
           if z["im_modell_erlaubt"] == "True"}

RF_SEED = 20261002
RF_PARAMETER = {"n_estimators": 500, "min_samples_leaf": 2, "max_features": "sqrt",
                "max_depth": None}
LR_PARAMETER = {"C": 1.0, "max_iter": 5000}
VARIANTE = "kern"
IDLE_GRUPPEN = ["hn_bericht_52b", "hn_austausch", "idle_raster", "sonderverkehr"]
HAUPTSICHTEN = ("a1", "a2", "fusion_a1a2")


# =============================================================================
# REGELBASELINE D7
# =============================================================================

def blattklasse(klassen: pd.Series, gewichte: np.ndarray) -> str | None:
    """Klasse mit dem groessten summierten Gewicht; None, wenn das Blatt leer
    ist; 'idle', wenn sich mehrere Klassen das Maximum teilen."""
    if len(klassen) == 0:
        return None
    summe = pd.Series(gewichte, index=klassen.to_numpy()).groupby(level=0).sum()
    oben = summe[np.isclose(summe, summe.max(), rtol=1e-9, atol=1e-15)]
    return oben.index[0] if len(oben) == 1 else "idle"


def a1_blatt(x: pd.DataFrame) -> pd.Series:
    """Feste Blaetter der A1-Regel: 1 kein 52-B-Frame, 2 52 B und 51 B,
    3 zwei oder mehr 52 B ohne 51 B, 4 genau ein 52 B ohne 51 B."""
    n52, n51 = x["n_k2c_52"], x["n_k2c_51"]
    return pd.Series(np.select([n52 == 0, n51 >= 1, n52 >= 2], [1, 2, 3], default=4),
                     index=x.index)


class RegelA1:
    name = "a1"

    def lerne(self, x: pd.DataFrame, y: pd.Series, w: np.ndarray) -> list[dict]:
        blatt = a1_blatt(x)
        self.tabelle = {b: blattklasse(y[blatt == b], w[(blatt == b).to_numpy()])
                        for b in (1, 2, 3, 4)}
        return [{"blatt": f"a1:{b}", "klasse": k or "(leer -> idle)",
                 "trainingsfenster": int((blatt == b).sum())} for b, k in self.tabelle.items()]

    def sage(self, x: pd.DataFrame) -> np.ndarray:
        return a1_blatt(x).map(lambda b: self.tabelle[b] or "idle").to_numpy()


class RegelFusion:
    """Jedes A1-Blatt geteilt nach der Koinzidenz (NaN zaehlt als 0)."""

    def __init__(self, spalte: str) -> None:
        self.spalte, self.name = spalte, "fusion"

    def blatt(self, x: pd.DataFrame) -> pd.Series:
        return a1_blatt(x) * 10 + (x[self.spalte].fillna(0) > 0).astype(int)

    def lerne(self, x: pd.DataFrame, y: pd.Series, w: np.ndarray) -> list[dict]:
        grob, fein = a1_blatt(x), self.blatt(x)
        self.grob = {b: blattklasse(y[grob == b], w[(grob == b).to_numpy()])
                     for b in (1, 2, 3, 4)}
        self.fein = {b: blattklasse(y[fein == b], w[(fein == b).to_numpy()])
                     for b in (10, 11, 20, 21, 30, 31, 40, 41)}
        return [{"blatt": f"a1:{b // 10} koinzidenz:{b % 10}",
                 "klasse": k or f"(leer -> {self.grob[b // 10] or 'idle'})",
                 "trainingsfenster": int((fein == b).sum())} for b, k in self.fein.items()]

    def sage(self, x: pd.DataFrame) -> np.ndarray:
        return self.blatt(x).map(
            lambda b: self.fein[b] or self.grob[b // 10] or "idle").to_numpy()


class RegelA2:
    """Eindimensionale Signaturbaseline: ohne Kandidat ein Blatt, mit Kandidat
    die Klasse des naechstliegenden Trainingswerts von a2_nutzlast_vom."""
    name = "a2"

    def lerne(self, x: pd.DataFrame, y: pd.Series, w: np.ndarray) -> list[dict]:
        mit = (x["a2_kandidat_in_toleranz"] > 0).to_numpy()
        self.ohne = blattklasse(y[~mit], w[~mit])
        self.werte = x.loc[mit, "a2_nutzlast_vom"].to_numpy(dtype=float)
        self.klassen, self.gewichte = y[mit].reset_index(drop=True), w[mit]
        return [{"blatt": "a2:kein kandidat", "klasse": self.ohne or "(leer -> idle)",
                 "trainingsfenster": int((~mit).sum())},
                {"blatt": "a2:kandidat, 1-NN auf nutzlast_vom",
                 "klasse": f"{len(set(self.werte))} verschiedene Werte",
                 "trainingsfenster": int(mit.sum())}]

    def sage(self, x: pd.DataFrame) -> np.ndarray:
        aus = np.full(len(x), self.ohne or "idle", dtype=object)
        mit = (x["a2_kandidat_in_toleranz"] > 0).to_numpy()
        for i in np.flatnonzero(mit):
            if len(self.werte) == 0:
                aus[i] = "idle"
                continue
            abstand = np.abs(self.werte - float(x["a2_nutzlast_vom"].iloc[i]))
            nah = np.isclose(abstand, abstand.min())
            aus[i] = blattklasse(self.klassen[nah], self.gewichte[nah]) or "idle"
        return aus


class RegelA3:
    """Seitenkanal: exaktes Nachschlagen der Nutzlast des Long-Poll-Blocks am
    Fokusereignis. Unbekannte Nutzlast -> idle."""
    name = "a3"

    def lerne(self, x: pd.DataFrame, y: pd.Series, w: np.ndarray) -> list[dict]:
        wert = x["a3_nutzlast_bei_fokus"]
        ohne = wert.isna().to_numpy()
        self.ohne = blattklasse(y[ohne], w[ohne])
        self.tabelle = {int(v): blattklasse(y[(wert == v).to_numpy()],
                                            w[(wert == v).to_numpy()])
                        for v in sorted(wert.dropna().unique())}
        return ([{"blatt": "a3:kein kandidat", "klasse": self.ohne or "(leer -> idle)",
                  "trainingsfenster": int(ohne.sum())}]
                + [{"blatt": f"a3:nutzlast {v}", "klasse": k,
                    "trainingsfenster": int((wert == v).sum())}
                   for v, k in self.tabelle.items()])

    def sage(self, x: pd.DataFrame) -> np.ndarray:
        return np.array([(self.ohne or "idle") if pd.isna(v)
                         else (self.tabelle.get(int(v)) or "idle")
                         for v in x["a3_nutzlast_bei_fokus"]], dtype=object)


def regeln_fuer(sicht: str) -> dict:
    """Modellname -> Regel, je Sicht des Sets."""
    if sicht == "a1":
        return {"d7": RegelA1()}
    if sicht == "a2":
        return {"d7": RegelA2()}
    if sicht == "fusion_a1a2":
        return {"d7": RegelFusion("fusion_a2_bei_fokus")}
    return {"d7": RegelFusion("fusion_a3_bei_fokus"), "d7_a3": RegelA3()}


# =============================================================================
# AUSWERTUNG
# =============================================================================

def kennwerte(wahr: pd.Series, vorhersage: pd.Series) -> tuple[float, list[dict]]:
    """Macro-F1 ueber die fuenf Klassen und Precision, Recall, F1 je Klasse.
    Eine Klasse ohne Vorhersage hat Precision 0, eine ohne Testfenster zaehlt
    nicht in den Macro-F1."""
    zeilen = []
    for k in KLASSEN:
        tp = int(((wahr == k) & (vorhersage == k)).sum())
        n_wahr, n_vor = int((wahr == k).sum()), int((vorhersage == k).sum())
        precision = tp / n_vor if n_vor else 0.0
        recall = tp / n_wahr if n_wahr else float("nan")
        f1 = (2 * precision * recall / (precision + recall)
              if n_wahr and precision + recall else 0.0 if n_wahr else float("nan"))
        zeilen.append({"klasse": k, "testfenster": n_wahr, "vorhergesagt": n_vor,
                       "richtig": tp, "precision": round(precision, 4),
                       "recall": round(recall, 4), "f1": round(f1, 4)})
    return round(float(np.nanmean([z["f1"] for z in zeilen])), 4), zeilen


def main() -> None:
    def drucke(t: pd.DataFrame | pd.Series) -> None:
        print(t.to_string(na_rep="-").replace("\n", "\n   ").join(["   ", ""]))

    global VARIANTE, AUS_DIR
    parser = argparse.ArgumentParser()
    parser.add_argument("--variante", default="kern")
    parser.add_argument("--sichten", nargs="*", default=None,
                        help="nur diese Sichten (a1, a2, fusion_a1a2, fusion_a1a3)")
    argumente = parser.parse_args()
    VARIANTE = argumente.variante
    if VARIANTE != "kern":
        AUS_DIR = EVALUATION_DIR / "problem_a" / f"ablation_{VARIANTE}"

    schemata = json.loads(SCHEMATA_JSON.read_text(encoding="utf-8"))
    folds = pd.DataFrame(lies_tabelle(FOLDS_CSV))
    folds["falte"] = folds["falte"].astype(int)
    zuordnung = pd.DataFrame(lies_tabelle(ZUORDNUNG_CSV))
    zuordnung["falte"] = zuordnung["falte"].astype(int)
    gewichte = pd.read_csv(GEWICHTE_CSV)
    matrizen: dict[str, pd.DataFrame] = {}

    vorhersagen, blaetter, hinweise = [], [], []
    t_start = time.time()
    for schema, s in schemata.items():
        for falte in range(1, s["falten"] + 1):
            datei = zuordnung.loc[(zuordnung["schema"] == schema)
                                  & (zuordnung["falte"] == falte), "matrix"].iloc[0]
            if datei not in matrizen:
                matrizen[datei] = mit_auswertungsgruppe(
                    pd.read_csv(MATRIX_DIR / datei, low_memory=False))
            m = matrizen[datei]
            f = folds[(folds["schema"] == schema) & (folds["falte"] == falte)]
            test_runs = set(zip(f.loc[f["rolle"] == "test", "condition"],
                                f.loc[f["rolle"] == "test", "run"]))
            train_runs = set(zip(f.loc[f["rolle"] == "train", "condition"],
                                 f.loc[f["rolle"] == "train", "run"]))
            if test_runs & train_runs:
                raise ValueError(f"{schema} Falte {falte}: Run in Training und Test")
            gw = gewichte[(gewichte["schema"] == schema) & (gewichte["falte"] == falte)]

            for setname in s["sets"]:
                manifest = json.loads((FEATURES_DIR / setname / "manifest.json")
                                      .read_text(encoding="utf-8"))
                sicht = manifest["sicht"]
                if ((argumente.sichten is not None and sicht not in argumente.sichten)
                        or VARIANTE not in manifest["varianten"]):
                    continue
                spalten = manifest["varianten"][VARIANTE]
                nicht_erlaubt = set(spalten) - ERLAUBT
                if nicht_erlaubt:
                    raise ValueError(f"{setname}: fuer lr und rf nicht freigegebene "
                                     f"Spalte {sorted(nicht_erlaubt)}")
                pool = set(pd.read_csv(FEATURES_DIR / setname / "fenster.csv",
                                       usecols=["window_id"])["window_id"])
                teil = m[m["window_id"].isin(pool)]
                lauf = list(zip(teil["condition"], teil["run"]))
                tr = teil[[x in train_runs for x in lauf]]
                te = teil[[x in test_runs for x in lauf]]
                if len(tr) + len(te) != len(teil):
                    raise ValueError(f"{setname} Falte {falte}: Fenster weder Training "
                                     f"noch Test")

                # --- Gewichte: klassenbalanciert, gegen gewichte.csv geprueft ---
                w = (1.0 / (len(KLASSEN) * tr.groupby("klasse")["window_id"]
                            .transform("size"))).to_numpy()
                aus_datei = tr["window_id"].map(gw.set_index("window_id")["gewicht"])
                if not np.allclose(w, aus_datei.to_numpy()):
                    raise ValueError(f"{setname} Falte {falte}: Gewichte weichen von "
                                     f"gewichte.csv ab")
                w_fit = w * len(tr)          # mittleres Gewicht 1, siehe Kopf

                # --- Imputation und Skalierung: nur Trainingsfalte ---
                leer = [c for c in spalten if tr[c].isna().all()]
                if leer:
                    hinweise.append(f"{setname} Falte {falte}: im Training nur NaN in "
                                    f"{leer} -> 0")
                imputer = SimpleImputer(strategy="median", keep_empty_features=True)
                x_tr = imputer.fit_transform(tr[spalten].to_numpy(dtype=float))
                x_te = imputer.transform(te[spalten].to_numpy(dtype=float))
                skala = StandardScaler().fit(x_tr)

                ergebnis = {}
                # --- D7 (auf den nicht imputierten Werten) ---
                for modell, regel in regeln_fuer(sicht).items():
                    for z in regel.lerne(tr, tr["klasse"], w):
                        blaetter.append({"set": setname, "schema": schema, "falte": falte,
                                         "modell": modell} | z)
                    ergebnis[modell] = regel.sage(te)
                # --- logistische Regression ---
                with warnings.catch_warnings():
                    warnings.simplefilter("error", ConvergenceWarning)
                    try:
                        lr = LogisticRegression(**LR_PARAMETER).fit(
                            skala.transform(x_tr), tr["klasse"], sample_weight=w_fit)
                    except ConvergenceWarning:
                        hinweise.append(f"{setname} Falte {falte}: lr nicht konvergiert")
                        with warnings.catch_warnings():
                            warnings.simplefilter("ignore", ConvergenceWarning)
                            lr = LogisticRegression(**LR_PARAMETER).fit(
                                skala.transform(x_tr), tr["klasse"], sample_weight=w_fit)
                ergebnis["lr"] = lr.predict(skala.transform(x_te))
                # --- Random Forest ---
                rf = RandomForestClassifier(random_state=RF_SEED, n_jobs=-1, **RF_PARAMETER)
                rf.fit(x_tr, tr["klasse"], sample_weight=w_fit)
                ergebnis["rf"] = rf.predict(x_te)

                for modell, vor in ergebnis.items():
                    vorhersagen.append(pd.DataFrame({
                        "set": setname, "sicht": sicht, "schema": schema, "falte": falte,
                        "modell": modell, "window_id": te["window_id"].to_numpy(),
                        "condition": te["condition"].to_numpy(), "run": te["run"].to_numpy(),
                        "klasse": te["klasse"].to_numpy(),
                        "auswertungsgruppe": te["auswertungsgruppe"].to_numpy(),
                        "vorhersage": vor}))
            print(f"   {schema:<10}Falte {falte}   {time.time() - t_start:.0f} s", flush=True)

    v = pd.concat(vorhersagen, ignore_index=True)
    # Jedes Fenster des Sets genau einmal out of fold je Modell
    doppelt = v.groupby(["set", "modell", "window_id"]).size()
    if (doppelt != 1).any():
        raise ValueError("Ein Fenster liegt mehrfach im Test")
    AUS_DIR.mkdir(parents=True, exist_ok=True)
    v.to_csv(AUS_DIR / "vorhersagen.csv", index=False)
    schreibe_csv(AUS_DIR / "d7_blaetter.csv", blaetter)

    # --- Kennwerte ---
    je_set, je_klasse, je_falte, konfusion, idle = [], [], [], [], []
    for (setname, sicht, modell), g in v.groupby(["set", "sicht", "modell"], sort=False):
        macro, zeilen = kennwerte(g["klasse"], g["vorhersage"])
        kopf = {"set": setname, "sicht": sicht, "modell": modell}
        ereignis = g[g["klasse"] != "idle"]
        je_set.append(kopf | {
            "testfenster": len(g), "macro_f1": macro,
            "richtig_ereignisse": round(float((ereignis["klasse"]
                                               == ereignis["vorhersage"]).mean()), 4),
            **{f"recall_{z['klasse']}": z["recall"] for z in zeilen}})
        je_klasse += [kopf | z for z in zeilen]
        for (wahr, vor), n in g.groupby(["klasse", "vorhersage"]).size().items():
            konfusion.append(kopf | {"klasse": wahr, "vorhersage": vor, "fenster": int(n)})
        for falte, t in g.groupby("falte"):
            macro_f, z_f = kennwerte(t["klasse"], t["vorhersage"])
            je_falte.append(kopf | {"falte": falte, "testfenster": len(t),
                                    "macro_f1": macro_f,
                                    **{f"recall_{z['klasse']}": z["recall"] for z in z_f}})
        for gruppe in IDLE_GRUPPEN:
            t = g[g["auswertungsgruppe"] == gruppe]
            if len(t) == 0:
                continue
            falsch = t.loc[t["vorhersage"] != "idle", "vorhersage"].value_counts()
            idle.append(kopf | {
                "auswertungsgruppe": gruppe, "testfenster": len(t),
                "als_idle": int((t["vorhersage"] == "idle").sum()),
                "anteil_idle": round(float((t["vorhersage"] == "idle").mean()), 4),
                "falsch_als": "; ".join(f"{k} {n}" for k, n in falsch.items())})
    schreibe_csv(AUS_DIR / "metriken_set.csv", je_set)
    schreibe_csv(AUS_DIR / "metriken_klasse.csv", je_klasse)
    schreibe_csv(AUS_DIR / "metriken_falte.csv", je_falte)
    schreibe_csv(AUS_DIR / "konfusion.csv", konfusion)
    schreibe_csv(AUS_DIR / "idle_gruppen.csv", idle)
    (AUS_DIR / "lauf.json").write_text(json.dumps({
        "variante": VARIANTE, "rf_seed": RF_SEED, "rf": RF_PARAMETER, "lr": LR_PARAMETER,
        "gewichtung": "klassenbalanciert, 1/(5*n_klasse), als sample_weight * n_train",
        "imputation": "Median der Trainingsfalte, leere Spalte -> 0",
        "hinweise": hinweise}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # --- Ausgabe ---
    s = pd.DataFrame(je_set)
    s["konfiguration"] = s["set"].str.split("_").str[-1].replace({"BD": "pooled_BD"})
    haupt = s[s["sicht"].isin(HAUPTSICHTEN) & (s["modell"] != "d7_a3")]
    reihen = ["A", "B", "C", "D", "pooled"]
    if argumente.sichten is not None:
        # Teil-Lauf (Ablation): nur die Tabelle der Macro-F1, der Rest steht in den Dateien
        print(f"\nProblem A, Variante {VARIANTE}, Sichten {argumente.sichten}: Macro-F1")
        drucke(haupt.pivot_table(index=["sicht", "modell"], columns="konfiguration",
                                 values="macro_f1").reindex(columns=reihen))
        print(f"\n   {AUS_DIR}")
        return
    print(f"\nProblem A, Hauptlauf (Variante {VARIANTE}): {v['set'].nunique()} Sets, "
          f"{len(v)} Vorhersagen out of fold")
    print("Separierbarkeit auf Oracle-Fenstern mit clean idle - keine Live-Raten.")
    print("\n1. Macro-F1 ueber fuenf Klassen (Hauptauswertung, 15 Sets)")
    drucke(haupt.pivot_table(index=["sicht", "modell"], columns="konfiguration",
                             values="macro_f1")[reihen].reindex(
        [(si, mo) for si in HAUPTSICHTEN for mo in ("d7", "lr", "rf")]))
    print("\n2. Recall je Klasse, gepoolte Sets")
    spalten_r = [f"recall_{k}" for k in KLASSEN]
    drucke(haupt[haupt["konfiguration"] == "pooled"].set_index(["sicht", "modell"])[spalten_r]
           .reindex([(si, mo) for si in HAUPTSICHTEN for mo in ("d7", "lr", "rf")])
           .rename(columns=lambda c: c.removeprefix("recall_")))
    i = pd.DataFrame(idle)
    print("\n3. idle je Auswertungsgruppe, gepoolte Sets: Anteil als idle erkannt "
          "(Testfenster in der Kopfzeile)")
    ip = i[i["set"].str.endswith("_pooled") & i["sicht"].isin(HAUPTSICHTEN)]
    tab = ip.pivot_table(index=["sicht", "modell"], columns="auswertungsgruppe",
                         values="anteil_idle")[IDLE_GRUPPEN]
    tab.columns = [f"{g} (n={int(ip.loc[ip['auswertungsgruppe'] == g, 'testfenster'].iloc[0])})"
                   for g in IDLE_GRUPPEN]
    drucke(tab.reindex([(si, mo) for si in HAUPTSICHTEN for mo in ("d7", "lr", "rf")]))
    print("\n4. Getrennt berichtet: A1 + A3 und A3-Seitenkanal (Macro-F1)")
    a3 = s[s["sicht"] == "fusion_a1a3"]
    drucke(a3.pivot_table(index="modell", columns="konfiguration", values="macro_f1"))
    if hinweise:
        print(f"\n5. Hinweise ({len(hinweise)}):")
        for h in sorted(set(hinweise))[:30]:
            print(f"   {h}")
    print(f"\n   {AUS_DIR}")


if __name__ == "__main__":
    main()
