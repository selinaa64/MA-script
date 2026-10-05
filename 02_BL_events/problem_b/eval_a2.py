#!/usr/bin/env python3
"""Problem B, Sicht A2: Generatoren G1, G2, G3 und die Klassenstufe RegelA2.

Der Blockstrom (build_candidates_a2.py) entsteht ohne Referenz. Hier wird

    1  die Referenz NACHTRAEGLICH angehaengt: zum Lernen von G3 in den
       Trainingsruns und zum Bewerten der Testruns,
    2  G3 je Falte gelernt und auf die Testruns angewandt,
    3  je Falte die vorhandene Regel RegelA2 aus Problem A gelernt (aus den
       Problem-A-Fenstern der Trainingsruns) und auf jeden Kandidaten der
       Testruns angewandt,
    4  Generator und Klassenstufe GETRENNT ausgewertet.
Nichts wird an den Ergebnissen eingestellt.

ZWEI STUFEN
    Stufe 1, Generator: Ist dieser A2-Block ereignisartig?
        G1  cloud_block aus dem Kern, unveraendert (alle Sichten)
        G2  feste Taktabweichung (regeln_a2.py; nur C, D, 'C+D combined')
        G3  eine binaere logistische Regression auf sechs relativen
            Merkmalen (nur C, D, 'C+D combined')
    Stufe 2, Klasse: RegelA2 (train_eval.py, unveraendert): die Klasse des
        naechstliegenden Trainingswerts der Nutzlast vom Controller. Sagt die
        Regel 'idle', gibt es keinen Alert (abstain). Keine weitere Regel:
        keine Deduplikation, keine Rueckstellungs-Unterdrueckung.

G3
    Training   berechtigte Bloecke (regeln_a2.py) der Trainingsruns der Falte
               positiv   Blockbeginn hoechstens +-0,5 s (D6) von einem
                         sicheren Zigbee-Anker. Anker ist jede Meldung der
                         Ankertabelle mit Funkframe: Zielereignis, induzierte
                         Erschuetterung, Rueckstellung; sicher = Zeitpunkt
                         nicht als unsicher markiert
               negativ   Bloecke der Baselines; Bloecke der Ereignisruns, die
                         mehr als G3_NEGATIV_AB_S von JEDEM Anker entfernt sind
               sonst     nicht im Training (0,5 bis 5 s um einen Anker; nur an
                         einem unsicheren Anker)
    Modell     logistische Regression, L2, C = 1 (LR_PARAMETER aus Problem A),
               Median-Imputation, Standardisierung, klassenbalancierte
               Gewichte - das Verfahren von Problem A, binaer
    Test       jeder berechtigte Block der Testruns, auch die zwischen 0,5 und
               5 s; Kandidat bei p > G3_SCHWELLE
    PR-AUC     average precision der Wahrscheinlichkeiten auf den berechtigten
               Bloecken der Testruns gegen 'Blockbeginn +-0,5 s an einem
               sicheren Anker'. Bloecke, die nur an einem unsicheren Anker
               liegen, zaehlen nicht mit.

REFERENZ UND ZUORDNUNG (wie bei A3, eval_a3.haenge_referenz_an)
    Zielereignis  primaere Meldung einer Zielklasse in der Ankertabelle
                  (events_anker.csv). Dass die Zuordnung Label -> Funkframe in
                  B und D ohne die API dieselbe ist, prueft eval_a3.py; in A
                  und C stammt die Referenz ohnehin aus dem Funkverkehr.
    Kandidat      gehoert zu einem Anker, wenn sein Block hoechstens +-0,5 s
                  vom Anker beginnt. Gierig nach dem kleinsten Abstand; jeder
                  Kandidat und jeder Anker hoechstens einmal. Je Generator
                  getrennt gebildet.
    Anker und Kandidaten mit unsicherem Zeitpunkt gehen in keine
    zusammengefasste Kennzahl ein.

AUSGABE unter pipeline_output/problem_b/a2/
    kandidaten_gt.csv   jeder Kandidat der Testruns je Sicht und Generator:
                        Referenz, Ausgang der RegelA2
    generator.csv       Kennzahlen der Generatoren (auch 'Grundmenge' und
                        'berechtigt' als Obergrenzen fuer G2 und G3)
    klassen.csv         Recall, Precision, F1 je Zielklasse
    klassenstufe.csv    Referenz gegen Ausgang der RegelA2, je Kandidat
    fehlalarme.csv      Alerts, die kein richtig gemeldetes Ziel sind
    verfehlt.csv        Zielereignisse ohne Kandidat, mit dem naechsten Block
                        der Grundmenge und dem Grund:
                          kein_block        kein Block der Grundmenge beginnt
                                            in +-0,5 s
                          nicht_berechtigt  der naechste Block liegt in der
                                            Toleranz, hat aber weniger als
                                            drei fruehere Abstaende (G2, G3)
                          kein_kandidat     der naechste Block liegt in der
                                            Toleranz (und ist berechtigt),
                                            der Generator waehlt ihn nicht
    g3_training.csv     je Sicht und Falte: Trainingsmenge, Koeffizienten
    g3_pr.csv           PR-AUC je Sicht und Falte
    regel_a2.csv        je Schema und Falte: Selbsttest, Trainingswerte
    zusammenfassung.csv je Sicht und Generator die wichtigsten Zahlen
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import EVALUATION_DIR, FEATURES_DIR

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "NEW_analysis_captures"))
from analyse_kern import lies_tabelle

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "features"))
from build_windows import AUSGESCHLOSSEN, ZIELKLASSE

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "models"))
import fold_bezug as fb
from build_folds import FOLDS_CSV, KLASSEN
from train_eval import LR_PARAMETER, RegelA2

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_candidates_a2 import A2_DIR, BLOECKE_CSV, G23_SICHTEN, RUNS_CSV, SICHTEN
from eval_a3 import ANKER_CSV, TOLERANZ_NS, haenge_referenz_an, kennwerte
from regeln_a2 import G3_MERKMALE, G3_SCHWELLE
from regeln_a3 import ZIELALERTS

EINGEFROREN_CSV = EVALUATION_DIR / "problem_a" / "vorhersagen.csv"
G3_NEGATIV_AB_S = 5.0       # Ereignisrun-Bloecke sind erst ab diesem Abstand negativ (Plan)
GENERATOREN = ("G1", "G2", "G3")
OBERGRENZEN = ("Grundmenge", "berechtigt")     # nur Generator-Kennzahlen, keine Alerts
REIHENFOLGE = list(SICHTEN)


class G3Modell:
    """Binaere logistische Regression mit dem Verfahren von Problem A."""

    def __init__(self, x: pd.DataFrame, y: np.ndarray) -> None:
        y = np.asarray(y, dtype=bool)
        if y.all() or not y.any():
            raise ValueError("G3: Training ohne positive oder ohne negative Bloecke")
        w = np.where(y, 1.0 / (2 * y.sum()), 1.0 / (2 * (~y).sum())) * len(y)
        self.imputer = SimpleImputer(strategy="median", keep_empty_features=True)
        werte = self.imputer.fit_transform(x[G3_MERKMALE].to_numpy(dtype=float))
        self.skala = StandardScaler().fit(werte)
        self.lr = LogisticRegression(**LR_PARAMETER).fit(self.skala.transform(werte), y,
                                                         sample_weight=w)

    def p(self, x: pd.DataFrame) -> np.ndarray:
        werte = self.skala.transform(self.imputer.transform(x[G3_MERKMALE].to_numpy(dtype=float)))
        return self.lr.predict_proba(werte)[:, list(self.lr.classes_).index(True)]


def ankerabstaende(strom: pd.DataFrame, anker: pd.DataFrame) -> pd.DataFrame:
    """Je Block der Abstand zum naechsten sicheren und zum naechsten
    unsicheren Anker des Runs, in s (inf, wenn es keinen gibt)."""
    mit = anker[anker["anker_ns"] != ""].assign(anker_ns=lambda x: x["anker_ns"].astype("int64"))
    aus = pd.DataFrame({"d_sicher_s": np.inf, "d_unsicher_s": np.inf}, index=strom.index)
    for (cond, run), g in strom.groupby(["condition", "run"]):
        a = mit[(mit["condition"] == cond) & (mit["run"] == run)]
        t = g["kandidat_ns"].to_numpy()
        for spalte, zeiten in (("d_sicher_s", a.loc[a["anchor_status"] == "ok", "anker_ns"]),
                               ("d_unsicher_s", a.loc[a["anchor_status"] != "ok", "anker_ns"])):
            if len(zeiten):
                aus.loc[g.index, spalte] = np.abs(
                    t[:, None] - zeiten.to_numpy()[None, :]).min(axis=1) / 1e9
    return aus


def lerne_regel_a2(schema: str, falte: int, folds: pd.DataFrame, matrix: pd.DataFrame,
                   eingefroren: pd.DataFrame) -> tuple[RegelA2, dict, list[dict]]:
    """RegelA2 wie in Problem A: aus den Fenstern der Trainingsruns des Sets
    a2_<schema>. Selbsttest: gibt die eingefrorenen Vorhersagen (d7) auf den
    Testfenstern wieder."""
    setname = f"a2_{schema}"
    pool = set(pd.read_csv(FEATURES_DIR / setname / "fenster.csv",
                           usecols=["window_id"])["window_id"])
    f = folds[(folds["schema"] == schema) & (folds["falte"] == falte)]
    train = set(zip(f.loc[f["rolle"] == "train", "condition"], f.loc[f["rolle"] == "train", "run"]))
    test = set(zip(f.loc[f["rolle"] == "test", "condition"], f.loc[f["rolle"] == "test", "run"]))
    if train & test:
        raise ValueError(f"{schema} Falte {falte}: Run in Training und Test")
    teil = matrix[matrix["window_id"].isin(pool)]
    lauf = list(zip(teil["condition"], teil["run"]))
    tr = teil[[x in train for x in lauf]]
    te = teil[[x in test for x in lauf]]
    w = (1.0 / (len(KLASSEN) * tr.groupby("klasse")["window_id"].transform("size"))).to_numpy()
    regel = RegelA2()
    regel.lerne(tr, tr["klasse"], w)
    soll = eingefroren[(eingefroren["set"] == setname) & (eingefroren["falte"] == falte)
                       & (eingefroren["modell"] == "d7")].set_index("window_id")
    gleich = bool((soll["vorhersage"].reindex(te["window_id"]).to_numpy() == regel.sage(te)).all())
    if not gleich or len(soll) != len(te):
        raise ValueError(f"Selbsttest: RegelA2 fuer {setname} Falte {falte} gibt die "
                         f"eingefrorenen Problem-A-Vorhersagen nicht wieder")
    mit = tr[tr["a2_kandidat_in_toleranz"] > 0]
    info = {"schema": schema, "falte": falte, "trainingsfenster": len(tr),
            "trainingsruns": len(train & set(lauf)), "testruns": len(test & set(lauf)),
            "trainingsrun_im_test": len(train & test),
            "fenster_mit_kandidat": len(mit), "klasse_ohne_kandidat": regel.ohne or "idle",
            "problem_a_vorhersagen_identisch": gleich}
    werte = [{"schema": schema, "falte": falte, "klasse": k, "fenster_mit_kandidat": len(g),
              "nutzlast_vom_min": int(g["a2_nutzlast_vom"].min()),
              "nutzlast_vom_median": float(g["a2_nutzlast_vom"].median()),
              "nutzlast_vom_max": int(g["a2_nutzlast_vom"].max())}
             for k, g in mit.groupby("klasse")]
    return regel, info, werte


def main() -> None:
    def drucke(t: pd.DataFrame | pd.Series) -> None:
        print(t.to_string(na_rep="-").replace("\n", "\n   ").join(["   ", ""]))

    strom = pd.read_csv(BLOECKE_CSV, low_memory=False)
    strom["sonderintervall"] = strom["sonderintervall"].fillna("")
    roh = strom.copy()
    runs = pd.read_csv(RUNS_CSV)
    if set(strom["condition"]) & set(AUSGESCHLOSSEN) or set(runs["condition"]) & set(AUSGESCHLOSSEN):
        raise ValueError("Ausgeschlossene Aufnahme im Blockstrom")
    anker = pd.DataFrame(lies_tabelle(ANKER_CSV))
    if set(anker["condition"]) & set(AUSGESCHLOSSEN):
        raise ValueError("Ausgeschlossene Aufnahme in der Ankertabelle")
    anker["ist_ziel"] = (anker["ereignisart"] == "primaer") & anker["event_class"].isin(ZIELKLASSE)
    anker["klasse"] = anker["event_class"].map(ZIELKLASSE)
    folds = pd.DataFrame(lies_tabelle(FOLDS_CSV))
    folds["falte"] = folds["falte"].astype(int)
    zuordnung = pd.DataFrame(lies_tabelle(fb.ZUORDNUNG_CSV))
    zuordnung["falte"] = zuordnung["falte"].astype(int)
    eingefroren = pd.read_csv(EINGEFROREN_CSV, low_memory=False)

    # --- 1. Referenz: Abstand jedes Blocks zu den Ankern seines Runs ---
    d = ankerabstaende(strom, anker)
    strom = pd.concat([strom, d], axis=1)
    strom["ereignisnah"] = strom["d_sicher_s"] <= TOLERANZ_NS / 1e9
    fern = (strom["aufnahmeart"] == "baseline") | (
        strom[["d_sicher_s", "d_unsicher_s"]].min(axis=1) > G3_NEGATIV_AB_S)
    strom["g3_training"] = np.where(strom["ereignisnah"], "positiv",
                                    np.where(fern, "negativ", ""))
    nur_unsicher = ~strom["ereignisnah"] & (strom["d_unsicher_s"] <= TOLERANZ_NS / 1e9)

    # --- 2. G3 je Sicht und Falte ---
    strom["g3_p"] = np.nan
    g3_training, g3_pr = [], []
    for sicht in G23_SICHTEN:
        for falte, g in strom[strom["sicht"] == sicht].groupby("falte"):
            tr = g[(g["rolle"] == "train") & g["berechtigt"] & (g["g3_training"] != "")]
            te = g[(g["rolle"] == "test") & g["berechtigt"]]
            train_runs = set(zip(g.loc[g["rolle"] == "train", "condition"],
                                 g.loc[g["rolle"] == "train", "run"]))
            test_runs = set(zip(g.loc[g["rolle"] == "test", "condition"],
                                g.loc[g["rolle"] == "test", "run"]))
            if train_runs & test_runs:
                raise ValueError(f"G3 {sicht} Falte {falte}: Run in Training und Test")
            y = (tr["g3_training"] == "positiv").to_numpy()
            modell = G3Modell(tr, y)
            strom.loc[te.index, "g3_p"] = modell.p(te)
            alle_tr = g[(g["rolle"] == "train") & g["berechtigt"]]
            g3_training.append({
                "sicht": sicht, "falte": falte,
                "trainingsruns": " ".join(sorted(f"{c}/{r}" for c, r in train_runs)),
                "testruns": " ".join(sorted(f"{c}/{r}" for c, r in test_runs)),
                "trainingsrun_im_test": len(train_runs & test_runs),
                "berechtigte_bloecke_training": len(alle_tr), "positiv": int(y.sum()),
                "negativ": int((~y).sum()), "nicht_im_training": len(alle_tr) - len(tr),
                "positiv_ohne_g1": int((y & ~tr["g1"].to_numpy()).sum()),
                "negativ_baseline": int((~y & (tr["aufnahmeart"] == "baseline").to_numpy()).sum()),
                "achsenabschnitt": round(float(modell.lr.intercept_[0]), 4)}
                | {f"koef_{m}": round(float(k), 4)
                   for m, k in zip(G3_MERKMALE, modell.lr.coef_[0])})
            bewertbar = te[~nur_unsicher[te.index]]
            p = strom.loc[bewertbar.index, "g3_p"]
            g3_pr.append({"sicht": sicht, "falte": falte, "bloecke": len(bewertbar),
                          "positiv": int(bewertbar["ereignisnah"].sum()),
                          "anteil_positiv": round(float(bewertbar["ereignisnah"].mean()), 4),
                          "pr_auc": round(float(average_precision_score(
                              bewertbar["ereignisnah"], p)), 4)})
        te = strom[(strom["sicht"] == sicht) & (strom["rolle"] == "test") & strom["berechtigt"]
                   & ~nur_unsicher]
        g3_pr.append({"sicht": sicht, "falte": "alle", "bloecke": len(te),
                      "positiv": int(te["ereignisnah"].sum()),
                      "anteil_positiv": round(float(te["ereignisnah"].mean()), 4),
                      "pr_auc": round(float(average_precision_score(te["ereignisnah"],
                                                                    te["g3_p"])), 4)})
    strom["g3"] = strom["berechtigt"] & (strom["g3_p"] > G3_SCHWELLE)
    strom["Grundmenge"] = True
    strom = strom.rename(columns={"g1": "G1", "g2": "G2", "g3": "G3"})

    # --- 3. RegelA2 je Schema und Falte; Kandidaten der Testruns bewerten ---
    regeln, regel_info, regel_werte, matrizen = {}, [], [], {}
    for schema in dict.fromkeys(s for s, _ in SICHTEN.values()):
        for z in zuordnung[zuordnung["schema"] == schema].itertuples():
            if z.kennung not in matrizen:
                matrizen[z.kennung] = pd.read_csv(fb.MATRIX_DIR / z.matrix, low_memory=False)
            regel, info, werte = lerne_regel_a2(schema, z.falte, folds, matrizen[z.kennung],
                                                eingefroren)
            regeln[(schema, z.falte)] = regel
            regel_info.append(info)
            regel_werte += werte
    teile = []
    for sicht, (schema, _) in SICHTEN.items():
        for generator in GENERATOREN + OBERGRENZEN:
            if generator != "G1" and sicht not in G23_SICHTEN:
                continue
            for falte, g in strom[(strom["sicht"] == sicht) & (strom["rolle"] == "test")
                                  & strom[generator]].groupby("falte"):
                k = haenge_referenz_an(g.drop(columns="Grundmenge"), anker)
                k.insert(1, "generator", generator)
                vorhersage = regeln[(schema, falte)].sage(pd.DataFrame({
                    "a2_kandidat_in_toleranz": 1, "a2_nutzlast_vom": k["nutzlast_vom"]}))
                k["regel_a2"] = vorhersage
                k["alert"] = np.where(vorhersage == "idle", "", vorhersage)
                teile.append(k)
    kand = pd.concat(teile, ignore_index=True)
    if kand.groupby(["sicht", "generator", "condition", "run", "block_id"]).size().max() != 1:
        raise ValueError("Ein Block liegt in einer Sicht mehrfach im Test")
    if not strom[roh.columns.drop(["g1", "g2"])].equals(roh[roh.columns.drop(["g1", "g2"])]):
        raise ValueError("Der Blockstrom wurde beim Bewerten veraendert")
    kand[kand["generator"].isin(GENERATOREN)].to_csv(A2_DIR / "kandidaten_gt.csv", index=False,
                                                     lineterminator="\n")
    pd.DataFrame(g3_training).to_csv(A2_DIR / "g3_training.csv", index=False, lineterminator="\n")
    pd.DataFrame(g3_pr).to_csv(A2_DIR / "g3_pr.csv", index=False, lineterminator="\n")
    regel_info = pd.DataFrame(regel_info)
    regel_info.to_csv(A2_DIR / "regel_a2.csv", index=False, lineterminator="\n")
    pd.DataFrame(regel_werte).to_csv(A2_DIR / "regel_a2_werte.csv", index=False,
                                     lineterminator="\n")

    # --- 4. Auswertung je Sicht und Generator ---
    test_runs = runs[runs["rolle"] == "test"]
    generator_zeilen, klassen, fehl, zusammen, verfehlt, stufe = [], [], [], [], [], []
    for sicht in REIHENFOLGE:
        r = test_runs[test_runs["sicht"] == sicht]
        ereignisruns = set(zip(r.loc[r["aufnahmeart"] == "ereignis", "condition"],
                               r.loc[r["aufnahmeart"] == "ereignis", "run"]))
        ziele_alle = anker[anker["ist_ziel"] & np.array(
            [x in ereignisruns for x in zip(anker["condition"], anker["run"])])]
        ziele = ziele_alle[ziele_alle["anchor_status"] == "ok"]
        rb = r[r["aufnahmeart"] == "baseline"]
        h_alles = rb["dauer_s"].sum() / 3600
        h_ohne = rb["dauer_ohne_sonderintervalle_s"].sum() / 3600
        h_ev = r.loc[r["aufnahmeart"] == "ereignis", "dauer_s"].sum() / 3600
        grund = kand[(kand["sicht"] == sicht) & (kand["generator"] == "Grundmenge")]
        for generator in GENERATOREN + OBERGRENZEN:
            a = kand[(kand["sicht"] == sicht) & (kand["generator"] == generator)]
            if generator != "G1" and sicht not in G23_SICHTEN:
                continue
            ev, bl = a[a["aufnahmeart"] == "ereignis"], a[a["aufnahmeart"] == "baseline"]
            mit_kandidat = set(ev.loc[ev["gt_typ"].str.startswith("ziel:"), "gt_event_id"])
            kopf = {"sicht": sicht, "generator": generator}
            for klasse, g in ziele.groupby("klasse"):
                generator_zeilen.append(kopf | {
                    "kennzahl": "candidate_recall", "gruppe": klasse,
                    "zaehler": int(g["event_id"].isin(mit_kandidat).sum()), "nenner": len(g)})
            generator_zeilen.append(kopf | {
                "kennzahl": "candidate_recall", "gruppe": "alle",
                "zaehler": int(ziele["event_id"].isin(mit_kandidat).sum()), "nenner": len(ziele)})
            for typ, g in ev.groupby("gt_typ"):
                generator_zeilen.append(kopf | {"kennzahl": "kandidaten_ereignisruns",
                                                "gruppe": typ, "zaehler": len(g),
                                                "nenner": len(ev)})
            generator_zeilen.append(kopf | {
                "kennzahl": "kandidaten_je_zielereignis",
                "gruppe": "alle Kandidaten der Ereignisruns / Zielereignisse",
                "zaehler": len(ev), "nenner": len(ziele_alle)})
            ohne_ref = int((ev["gt_typ"] == "ohne_referenz").sum())
            generator_zeilen.append(kopf | {
                "kennzahl": "fehlkandidaten_ereignisruns_je_h", "gruppe": "ohne_referenz",
                "zaehler": ohne_ref, "nenner": round(h_ev, 3)})
            generator_zeilen.append(kopf | {
                "kennzahl": "fehlkandidaten_baseline_je_h", "gruppe": "mit Sonderintervallen",
                "zaehler": len(bl), "nenner": round(h_alles, 3)})
            generator_zeilen.append(kopf | {
                "kennzahl": "fehlkandidaten_baseline_je_h", "gruppe": "ohne Sonderintervalle",
                "zaehler": int((bl["sonderintervall"] == "").sum()), "nenner": round(h_ohne, 3)})
            if generator in OBERGRENZEN:
                continue

            # verfehlte Zielereignisse mit dem naechsten Block der Grundmenge
            for z in ziele[~ziele["event_id"].isin(mit_kandidat)].itertuples():
                zeile = {"sicht": sicht, "generator": generator, "condition": z.condition,
                         "run": z.run, "event_id": z.event_id, "klasse": z.klasse,
                         "anker_t_rel_s": z.t_rel_s}
                b = grund[(grund["condition"] == z.condition) & (grund["run"] == z.run)]
                if len(b):
                    versatz = (b["kandidat_ns"].astype("int64") - int(z.anker_ns)) / 1e9
                    n = b.loc[versatz.abs().idxmin()]
                    eigen = a[(a["condition"] == z.condition) & (a["run"] == z.run)]
                    naechster = ((eigen["kandidat_ns"].astype("int64") - int(z.anker_ns)) / 1e9)
                    in_toleranz = abs(float(versatz[n.name])) <= TOLERANZ_NS / 1e9
                    zeile |= {"grund": "kein_block" if not in_toleranz else
                              "nicht_berechtigt" if generator != "G1" and not n["berechtigt"]
                              else "kein_kandidat",
                              "naechster_block_versatz_s": round(float(versatz[n.name]), 3),
                              "block_klasse": n["klasse_robust"], "block_lage": int(n["lage"]),
                              "block_berechtigt": bool(n["berechtigt"]),
                              "block_rel_abstand": n["rel_abstand"],
                              "block_g3_p": n["g3_p"],
                              "naechster_kandidat_versatz_s": round(float(
                                  naechster.loc[naechster.abs().idxmin()]), 3)
                              if len(naechster) else ""}
                verfehlt.append(zeile)

            # Klassenstufe und Alerts (ohne ziel_unsicher)
            m = a[~a["gt_typ"].str.startswith("ziel_unsicher")]
            for (typ, aus), n in m.assign(aus=m["alert"].replace("", "abstain")).groupby(
                    ["gt_typ", "aus"]).size().items():
                stufe.append(kopf | {"gt_typ": typ, "regel_a2": aus, "kandidaten": int(n)})
            kw = kennwerte(m, ziele)
            klassen += [kopf | z for z in kw]
            gemeldet = m[m["alert"] != ""]
            richtig = gemeldet[gemeldet["gt_typ"].str.startswith("ziel:")
                               & (gemeldet["alert"] == gemeldet["gt_typ"].str.removeprefix("ziel:"))]
            falsch = gemeldet.drop(richtig.index)
            herkunft = np.where(falsch["gt_typ"].str.startswith("ziel:"), "ziel_falsche_klasse",
                                falsch["gt_typ"])
            for (h, klasse), n in pd.Series(1, index=pd.MultiIndex.from_arrays(
                    [herkunft, falsch["alert"]])).groupby(level=[0, 1]).sum().items():
                fehl.append(kopf | {"herkunft": h, "alert": klasse, "anzahl": int(n)})
            je_ziel = (gemeldet[gemeldet["gt_primaer_id"] != ""].groupby("gt_primaer_id").size()
                       .reindex(ziele["event_id"]).fillna(0))
            bl_alerts = gemeldet[gemeldet["aufnahmeart"] == "baseline"]
            am_ziel = m[m["gt_typ"].str.startswith("ziel:")]
            latenz = (richtig["entscheidbar_ns"].astype("int64")
                      - richtig["gt_anker_ns"].astype("int64")) / 1e9
            zusammen.append(kopf | {
                "testruns_ereignis": len(ereignisruns), "testruns_baseline": len(rb),
                "baseline_h": round(h_alles, 2), "ereignisruns_h": round(h_ev, 2),
                "zielereignisse": len(ziele),
                "zielereignisse_unsicher": len(ziele_alle) - len(ziele),
                "ziele_mit_kandidat": int(ziele["event_id"].isin(mit_kandidat).sum()),
                "candidate_recall": round(ziele["event_id"].isin(mit_kandidat).mean(), 4)
                if len(ziele) else "",
                "kandidaten_ereignisruns": len(ev), "kandidaten_baseline": len(bl),
                "kandidaten_je_zielereignis": round(len(ev) / len(ziele_alle), 3)
                if len(ziele_alle) else "",
                "fehlkandidaten_ereignisruns": ohne_ref,
                "fehlkandidaten_ereignisruns_je_h": round(ohne_ref / h_ev, 2) if h_ev else "",
                "fehlkandidaten_baseline_je_h": round(len(bl) / h_alles, 2) if h_alles else "",
                "fehlkandidaten_baseline_je_h_ohne_sonder": round(
                    int((bl["sonderintervall"] == "").sum()) / h_ohne, 2) if h_ohne else "",
                "abstain": int((m["alert"] == "").sum()),
                "abstain_am_ziel": int((am_ziel["alert"] == "").sum()),
                "richtige_klasse_am_ziel": len(richtig), "kandidaten_am_ziel": len(am_ziel),
                "alerts": len(gemeldet), "alerts_richtig": len(richtig),
                "fehlalarme": len(falsch),
                "macro_f1": round(float(np.mean([z["f1"] for z in kw])), 4) if len(ziele) else "",
                "alerts_baseline": len(bl_alerts),
                "alerts_baseline_je_h": round(len(bl_alerts) / h_alles, 2) if h_alles else "",
                "alerts_ereignisruns_ohne_referenz_je_h": round(
                    int((gemeldet["gt_typ"] == "ohne_referenz").sum()) / h_ev, 2) if h_ev else "",
                "alerts_je_zielereignis": round(float(je_ziel.mean()), 3) if len(ziele) else "",
                "zielereignisse_mit_mehreren_alerts": int((je_ziel >= 2).sum()),
                "latenz_median_s": round(float(latenz.median()), 3) if len(latenz) else "",
                "latenz_max_s": round(float(latenz.max()), 3) if len(latenz) else ""})

    generator_zeilen = pd.DataFrame(generator_zeilen)
    generator_zeilen["wert"] = (generator_zeilen["zaehler"] / generator_zeilen["nenner"].where(
        generator_zeilen["nenner"] != 0)).round(4)
    klassen, zusammen = pd.DataFrame(klassen), pd.DataFrame(zusammen)
    fehl, verfehlt, stufe = pd.DataFrame(fehl), pd.DataFrame(verfehlt), pd.DataFrame(stufe)
    for datei, t in (("generator.csv", generator_zeilen), ("klassen.csv", klassen),
                     ("fehlalarme.csv", fehl), ("verfehlt.csv", verfehlt),
                     ("klassenstufe.csv", stufe), ("zusammenfassung.csv", zusammen)):
        t.to_csv(A2_DIR / datei, index=False, lineterminator="\n")

    # ------------------------------------------------------------------ Bericht
    print("Problem B, Sicht A2: Generatoren und RegelA2 (out of fold; nur Entwicklungssatz)")
    print(f"\n0. RegelA2 je Schema und Falte: Selbsttest gegen die eingefrorenen "
          f"Problem-A-Vorhersagen {int(regel_info['problem_a_vorhersagen_identisch'].sum())} "
          f"von {len(regel_info)}")
    drucke(regel_info.set_index(["schema", "falte"])[
        ["trainingsfenster", "fenster_mit_kandidat", "klasse_ohne_kandidat"]])
    print("\n1. G3: Training und PR-AUC")
    drucke(pd.DataFrame(g3_training).drop(columns=["trainingsruns", "testruns"])
           .set_index(["sicht", "falte"]).T)
    drucke(pd.DataFrame(g3_pr).set_index(["sicht", "falte"]))
    z = zusammen.set_index(["sicht", "generator"])
    print("\n2. Generator: Candidate Recall (Zielereignisse mit Kandidat in +-0,5 s)")
    g = generator_zeilen[generator_zeilen["kennzahl"] == "candidate_recall"].assign(
        zelle=lambda x: x["zaehler"].astype(str) + "/" + x["nenner"].astype(str))
    drucke(g.pivot(index=["sicht", "gruppe"], columns="generator", values="zelle")
           .reindex(columns=list(GENERATOREN + OBERGRENZEN)).reindex(REIHENFOLGE, level=0))
    print("   Kandidaten, Fehlkandidaten")
    drucke(z[["zielereignisse", "ziele_mit_kandidat", "candidate_recall",
              "kandidaten_ereignisruns", "kandidaten_je_zielereignis",
              "fehlkandidaten_ereignisruns", "fehlkandidaten_ereignisruns_je_h",
              "kandidaten_baseline", "baseline_h", "fehlkandidaten_baseline_je_h",
              "fehlkandidaten_baseline_je_h_ohne_sonder"]])
    print("   Kandidaten der Ereignis-Testruns nach Referenz")
    drucke(generator_zeilen[(generator_zeilen["kennzahl"] == "kandidaten_ereignisruns")
                            & generator_zeilen["generator"].isin(GENERATOREN)].pivot_table(
        index="gruppe", columns=["sicht", "generator"], values="zaehler", aggfunc="sum",
        fill_value=0).reindex(columns=REIHENFOLGE, level=0))
    print("\n3. Klassenstufe RegelA2: Referenz gegen Ausgang, je Generator (Sicht 'C+D combined')")
    for generator in GENERATOREN:
        s = stufe[(stufe["sicht"] == "C+D combined") & (stufe["generator"] == generator)]
        print(f"   {generator}")
        drucke(s.pivot_table(index="gt_typ", columns="regel_a2", values="kandidaten",
                             aggfunc="sum", fill_value=0))
    print("\n4. Alerts: Recall | Precision | F1 je Zielklasse")
    kl = klassen.copy()
    kl["zelle"] = (kl["recall"].map("{:.3f}".format) + " | " + kl["precision"].map("{:.3f}".format)
                   + " | " + kl["f1"].map("{:.3f}".format))
    drucke(kl.pivot(index=["sicht", "generator"], columns="klasse", values="zelle")[
        list(ZIELALERTS)].reindex(REIHENFOLGE, level=0))
    drucke(z[["macro_f1", "kandidaten_am_ziel", "richtige_klasse_am_ziel", "abstain_am_ziel",
              "abstain", "alerts", "alerts_richtig", "fehlalarme", "alerts_baseline_je_h",
              "alerts_ereignisruns_ohne_referenz_je_h", "alerts_je_zielereignis",
              "zielereignisse_mit_mehreren_alerts", "latenz_median_s", "latenz_max_s"]])
    print("\n5. Fehlalarme nach Herkunft")
    drucke(fehl.pivot_table(index="herkunft", columns=["sicht", "generator"], values="anzahl",
                            aggfunc="sum", fill_value=0).reindex(columns=REIHENFOLGE, level=0))
    print("\n6. Verfehlte Zielereignisse je Sicht, Generator und Klasse")
    if len(verfehlt):
        drucke(verfehlt.pivot_table(index=["sicht", "generator"], columns="klasse",
                                    values="event_id", aggfunc="count", fill_value=0)
               .reindex(REIHENFOLGE, level=0))
        print("   nach Grund (nur Sichten mit Grundmenge im Strom)")
        drucke(verfehlt.dropna(subset=["grund"]).pivot_table(
            index=["sicht", "generator"], columns="grund", values="event_id", aggfunc="count",
            fill_value=0).reindex(list(G23_SICHTEN), level=0))
    print(f"\n   {A2_DIR}")


if __name__ == "__main__":
    main()
