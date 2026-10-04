#!/usr/bin/env python3
"""QC: Drift-Sensitivitaet, Stufe 2 - bewegt die Uhrendrift eine Kennzahl der
Cross-Layer-Sichten von Problem A?

REINE SENSITIVITAETSRECHNUNG. Keine Modellentwicklung, kein Nachstellen:
dieselben Runs und Falten, dieselben Feature-Sets, dieselben Modelle und
Hyperparameter, dieselbe Imputation und Skalierung je Falte, dieselben
Regeln, dieselben Kennzahlen - es laeuft train_eval.main() selbst, nur mit
anderen Matrizen und in einen anderen Ordner. Aus dem Ergebnis wird nichts
gewaehlt. Problem A bleibt eingefroren und unveraendert; E-W-B-GEN und
E-COMBI werden nicht verwendet.

WARUM
    Stufe 1 (NEW_analysis_captures/analyse_drift_sensitivitaet.py, S6) hat
    gezeigt, dass sich in einigen Dutzend Negativfenstern ein eth0-Merkmal
    aendert, wenn man die Drift der Zigbee-Zeit beruecksichtigt. Dort wurde
    mit den Kandidaten der Roh-Matrix gerechnet. Bewertet werden die Sichten
    aber mit dem Bezug je Falte (fold_bezug.py). Deshalb hier noch einmal,
    faltenrein, und bis zu den Vorhersagen.

WAS GERECHNET WIRD
    Je verschiedenem Bezug (12 Matrizen): die eth0-Kandidaten mit
    fold_bezug.wende_an, je Variante auf Zigbee-Zeit umgerechnet, daraus die
    Spalten von build_features.ethmerkmale fuer alle Fenster. Fenster, Fokus
    und alle Funkmerkmale bleiben, wie sie sind. Die uebrigen Spalten der
    Matrix werden unveraendert uebernommen.
    Danach je Variante train_eval.main() fuer die Sichten SICHTEN.
    Varianten V0 bis V3 wie in Stufe 1 (V1: belastbarer Ereignisrun mit
    eigener Drift, sonst Median; Baselines Median als Annahme).

    V0 muss zweimal stimmen, sonst Abbruch: die eth0-Spalten muessen den
    vorhandenen Matrizen der Falten gleichen, und die Vorhersagen muessen den
    eingefrorenen (evaluation/problem_a/vorhersagen.csv) gleichen.

    Die Modelle werden je Falte neu angepasst, weil sich einzelne
    Trainingsfenster aendern. Das ist keine neue Optimierung: Modell und
    Hyperparameter sind dieselben.

AUSGABE: pipeline_output/qc/clock_drift/sensitivitaet/stufe2/
    v0_reproduktion.csv           die beiden Pruefungen
    merkmale_je_falte.csv         geaenderte Fenster je Variante und Falte,
                                  getrennt nach Training/Test und Fensterart
    vorhersagen_je_set.csv        geaenderte Vorhersagen je Variante, Set und
                                  Modell, nach Fensterart
    geaenderte_vorhersagen.csv    jede geaenderte Vorhersage
    kennzahlen.csv                Macro-F1, Recall und Precision je Klasse,
                                  Fehlalarme auf Negativfenstern - V0 bis V3
                                  und Differenz zu V0
    Die umgerechneten Matrizen und die Ausgaben von train_eval sind
    Zwischendateien (arbeit/) und werden am Ende geloescht.

Aufruf: python models/drift_sensitivitaet_stufe2.py   (aus 02_BL_events/)
"""

from __future__ import annotations

import contextlib
import io
import shutil
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import EVALUATION_DIR, FEATURES_DIR, PREPARED_DIR, PREPARED_ZIGBEE_DIR, QC_DIR

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "NEW_analysis_captures"))
import analyse_drift_sensitivitaet as stufe1
import analyse_kern as kern
import analyze_baseline as ab
import analyze_events as ae

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "features"))
import build_features as bf
import build_windows as bw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fold_bezug as fb
import train_eval as te
from build_folds import FOLDS_CSV, KLASSEN

AUS_DIR = QC_DIR / "clock_drift" / "sensitivitaet" / "stufe2"
ARBEIT_DIR = AUS_DIR / "arbeit"
EINGEFROREN = EVALUATION_DIR / "problem_a"
SICHTEN = ["a2", "fusion_a1a2", "fusion_a1a3"]     # fusion_a1a3 enthaelt die A3-Regel d7_a3
VARIANTEN = ("V0", "V1", "V2", "V3")
ETH_SPALTEN = stufe1.ETH_MERKMALE
SCHLUESSEL = ["set", "modell", "window_id"]


def still(funktion, *argumente):
    with contextlib.redirect_stdout(io.StringIO()):
        return funktion(*argumente)


def sicheres_schreibe_csv(pfad: Path, zeilen: list[dict]) -> None:
    """Ersetzt schreibe_csv in den aufgerufenen Modulen: geschrieben wird nur
    unter arbeit/. Alles andere ist ein Fehler dieses Skripts."""
    pfad = Path(pfad)
    if ARBEIT_DIR not in pfad.parents:
        raise RuntimeError(f"Schreibversuch ausserhalb des Arbeitsordners: {pfad}")
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(zeilen).to_csv(pfad, index=False, lineterminator="\n")


def ungleich(a: pd.DataFrame, b: pd.DataFrame) -> pd.DataFrame:
    return ~((a == b) | (a.isna() & b.isna()))


# -------------------------------------------------------------------- Matrizen
def baue_matrizen(drift: dict, erster: dict) -> tuple[dict, list[dict], pd.DataFrame]:
    """Je Variante und Kennung die Matrix mit umgerechneten eth0-Spalten nach
    arbeit/matrix_<Variante>/ schreiben. Rueckgabe: geaenderte Fenster je
    (Variante, Kennung), die Pruefung von V0, die Fensterliste."""
    zuordnung = pd.DataFrame(kern.lies_tabelle(fb.ZUORDNUNG_CSV))
    je_kennung = zuordnung.drop_duplicates("kennung").set_index("kennung")

    kern.setze_ausgabe(ARBEIT_DIR / "kern", "fold_")
    ae.BEOBACHTUNGEN_CSV = ARBEIT_DIR / "kern" / "events_beobachtungen.csv"
    baselines, ereignisse = still(fb.lade_aufnahmen)
    alle = baselines + ereignisse

    fenster = pd.DataFrame(kern.lies_tabelle(bf.WINDOWS_CSV))
    for s in ("start_ns", "end_ns", "anker_ns"):
        fenster[s] = fenster[s].astype("int64")
    gueltig = {(r["condition"], r["run"]): int(r["valid_from_ns"])
               for r in kern.lies_tabelle(PREPARED_DIR / "run_index.csv")
               if (r["condition"], r["run"]) in erster}
    # Fokus je Fenster: haengt nur an der Funkseite, fuer alle Bezuege gleich
    fokus: dict[str, int | None] = {}
    for (cond, run), g in fenster.groupby(["condition", "run"], sort=False):
        funk = bf.Funkverkehr(kern.lade_kanal(PREPARED_ZIGBEE_DIR / cond / run
                                              / f"{cond}_{run}_ZIGBEE.csv"))
        for w in g.itertuples(index=False):
            fokus[w.window_id] = bf.funkmerkmale(funk, w.start_ns, w.end_ns, w.anker_ns,
                                                 gueltig[(cond, run)])["fokus_ns"]

    geaendert, pruefung = {}, []
    for k, zeile in je_kennung.iterrows():
        cloud, lp, mit_lp = still(fb.wende_an, fb.BEZUG_DIR / zeile["bezug"], alle)
        vorhanden = pd.read_csv(fb.MATRIX_DIR / zeile["matrix"], low_memory=False)
        if list(vorhanden["window_id"]) != list(fenster["window_id"]):
            raise ValueError(f"Matrix {zeile['matrix']}: andere Fensterfolge als windows.csv")
        for variante in VARIANTEN:
            werte = []
            for (cond, run), g in fenster.groupby(["condition", "run"], sort=False):
                key = (cond, run)
                t0, ppm = erster[key], drift[key][variante]
                c, l = cloud.get(key), lp.get(key)
                c = None if c is None else (stufe1.zu_zigbeezeit(c[0], t0, ppm), c[1], c[2])
                l = None if l is None else (stufe1.zu_zigbeezeit(l[0], t0, ppm), l[1])
                for w in g.itertuples(index=False):
                    e = bf.ethmerkmale(c, l, key in mit_lp, w.start_ns, w.end_ns,
                                       fokus[w.window_id])
                    werte.append({m: e[m] for m in ETH_SPALTEN})
            neu = pd.DataFrame(werte, index=vorhanden.index)
            anders = ungleich(neu.astype(float), vorhanden[ETH_SPALTEN].astype(float))
            if variante == "V0":
                pruefung.append({"pruefpunkt": f"eth0-Spalten der Matrix {zeile['matrix']}",
                                 "zeilen": len(neu), "identisch": not anders.to_numpy().any()})
            m = vorhanden.copy()
            for s in ETH_SPALTEN:
                m[s] = neu[s].astype(vorhanden[s].dtype) if not neu[s].isna().any() else neu[s]
            ordner = ARBEIT_DIR / f"matrix_{variante}"
            ordner.mkdir(parents=True, exist_ok=True)
            m.to_csv(ordner / zeile["matrix"], index=False)
            geaendert[(variante, k)] = set(vorhanden.loc[anders.any(axis=1), "window_id"])
        print(f"   Matrix {k}: geaenderte Fenster "
              f"{ {v: len(geaendert[(v, k)]) for v in VARIANTEN} }", flush=True)
    return geaendert, pruefung, fenster


# ------------------------------------------------------------------ Bewertung
def bewerte(variante: str) -> pd.DataFrame:
    """train_eval.main() unveraendert, mit den Matrizen der Variante und der
    Ausgabe unter arbeit/. Rueckgabe: die Vorhersagen."""
    te.MATRIX_DIR = ARBEIT_DIR / f"matrix_{variante}"
    te.AUS_DIR = ARBEIT_DIR / f"evaluation_{variante}"
    te.schreibe_csv = sicheres_schreibe_csv
    argv = sys.argv
    sys.argv = ["train_eval.py", "--variante", "kern", "--sichten", *SICHTEN]
    try:
        still(te.main)
    finally:
        sys.argv = argv
    return pd.read_csv(te.AUS_DIR / "vorhersagen.csv", low_memory=False)


def kennzahlen(v: pd.DataFrame) -> pd.DataFrame:
    """Je Set und Modell: Macro-F1, Recall und Precision je Klasse (Formeln
    aus train_eval.kennwerte), Fehlalarme auf Negativfenstern."""
    zeilen = []
    for (setname, sicht, modell), g in v.groupby(["set", "sicht", "modell"], sort=False):
        macro, je_klasse = te.kennwerte(g["klasse"], g["vorhersage"])
        negativ = g[g["klasse"] == "idle"]
        ereignis = g[g["klasse"] != "idle"]
        fehlalarme = int((negativ["vorhersage"] != "idle").sum())
        zeile = {"set": setname, "sicht": sicht, "modell": modell, "macro_f1": macro,
                 "ereignisse_richtig": int((ereignis["klasse"] == ereignis["vorhersage"]).sum()),
                 "ereignisfenster": len(ereignis), "fehlalarme_negativ": fehlalarme,
                 "negativfenster": len(negativ),
                 "fpr_negativ": round(fehlalarme / len(negativ), 6) if len(negativ) else np.nan}
        for z in je_klasse:
            zeile[f"recall_{z['klasse']}"] = z["recall"]
            zeile[f"precision_{z['klasse']}"] = z["precision"]
        zeilen.append(zeile)
    return pd.DataFrame(zeilen)


def main() -> None:
    t_start = time.time()
    runs = bw.lade_runs()
    runs = runs[runs["rolle"] == "entwicklung"].reset_index(drop=True)
    if set(runs["condition"]) & set(bw.AUSGESCHLOSSEN):
        raise ValueError("Ausgeschlossene Aufnahme in der Runliste")
    ARBEIT_DIR.mkdir(parents=True, exist_ok=True)
    kern.schreibe_csv = ab.schreibe_csv = ae.schreibe_csv = sicheres_schreibe_csv
    erster = {(r.condition, r.run): int(r.zigbee_first_ns) for r in runs.itertuples()}
    drift, _, kennwerte_drift = stufe1.lade_varianten(runs)
    print("Drift-Sensitivitaet Stufe 2: Cross-Layer-Sichten von Problem A (nur Sensitivitaet)")
    print(f"   Sichten {SICHTEN}; V1 Median {kennwerte_drift['median']:.1f} ppm, V2 "
          f"{kennwerte_drift['kleinste']:.1f}, V3 {kennwerte_drift['groesste']:.1f}")

    geaendert, pruefung, fenster = baue_matrizen(drift, erster)
    print(f"   Matrizen fertig ({time.time() - t_start:.0f} s)")

    # --- Bewertung je Variante ---
    vorhersagen = {}
    for variante in VARIANTEN:
        vorhersagen[variante] = bewerte(variante)
        print(f"   {variante} bewertet ({time.time() - t_start:.0f} s)", flush=True)
    eingefroren = pd.read_csv(EINGEFROREN / "vorhersagen.csv", low_memory=False)
    eingefroren = eingefroren[eingefroren["sicht"].isin(SICHTEN)]
    a = eingefroren.sort_values(SCHLUESSEL).reset_index(drop=True)
    b = vorhersagen["V0"].sort_values(SCHLUESSEL).reset_index(drop=True)
    gleich = (len(a) == len(b) and a[SCHLUESSEL + ["klasse", "vorhersage", "falte"]].equals(
        b[SCHLUESSEL + ["klasse", "vorhersage", "falte"]]))
    pruefung.append({"pruefpunkt": "Vorhersagen V0 = evaluation/problem_a/vorhersagen.csv "
                                   f"(Sichten {', '.join(SICHTEN)})",
                     "zeilen": len(a), "identisch": bool(gleich)})
    pd.DataFrame(pruefung).to_csv(AUS_DIR / "v0_reproduktion.csv", index=False,
                                  lineterminator="\n")
    print("\nV0: Reproduktion des eingefrorenen Stands")
    n_matrix = sum(p["identisch"] for p in pruefung[:-1])
    print(f"   eth0-Spalten: {n_matrix} von {len(pruefung) - 1} Matrizen identisch")
    print(f"   {'identisch ' if gleich else 'ABWEICHUNG'}  Vorhersagen ({len(a)} Zeilen)")
    if not all(p["identisch"] for p in pruefung):
        print("\nABBRUCH: V0 gibt den eingefrorenen Stand nicht wieder.")
        sys.exit(1)

    # --- 1. Geaenderte Merkmale je Falte, faltenrein ---
    folds = pd.DataFrame(kern.lies_tabelle(FOLDS_CSV))
    folds["falte"] = folds["falte"].astype(int)
    zuordnung = pd.DataFrame(kern.lies_tabelle(fb.ZUORDNUNG_CSV))
    zuordnung["falte"] = zuordnung["falte"].astype(int)
    meta = fenster.set_index("window_id")[["condition", "run", "kind", "herkunft"]]
    lauf = pd.Series(list(zip(meta["condition"], meta["run"])), index=meta.index)
    je_falte = []
    for z in zuordnung.itertuples():
        f = folds[(folds["schema"] == z.schema) & (folds["falte"] == z.falte)]
        rolle = {(c, r): ro for c, r, ro in zip(f["condition"], f["run"], f["rolle"])}
        for variante in ("V1", "V2", "V3"):
            ids = sorted(geaendert[(variante, z.kennung)])
            rollen = lauf[ids].map(rolle)
            arten = meta.loc[ids]
            je_falte.append({
                "variante": variante, "schema": z.schema, "falte": z.falte,
                "kennung": z.kennung,
                "geaendert_im_training": int((rollen == "train").sum()),
                "geaendert_im_test": int((rollen == "test").sum()),
                "davon_ereignisfenster": int((arten["kind"][rollen.isin(["train", "test"])
                                                            .to_numpy()] == "ereignis").sum()),
                "davon_hn_bericht_52b": int((arten["herkunft"][rollen.isin(["train", "test"])
                                                               .to_numpy()]
                                             == "hn_bericht_52b").sum())})
    je_falte = pd.DataFrame(je_falte)
    je_falte.to_csv(AUS_DIR / "merkmale_je_falte.csv", index=False, lineterminator="\n")

    # --- 2. Geaenderte Vorhersagen ---
    basis = vorhersagen["V0"].set_index(SCHLUESSEL)
    je_set, einzeln = [], []
    for variante in ("V1", "V2", "V3"):
        neu = vorhersagen[variante].set_index(SCHLUESSEL).reindex(basis.index)
        if neu["vorhersage"].isna().any():
            raise ValueError(f"{variante}: andere Testfenster als V0")
        anders = basis["vorhersage"] != neu["vorhersage"]
        t = basis.assign(vorhersage_neu=neu["vorhersage"], geaendert=anders).reset_index()
        t["art"] = np.where(t["klasse"] != "idle", "ereignis", t["auswertungsgruppe"])
        for (setname, sicht, modell), g in t.groupby(["set", "sicht", "modell"], sort=False):
            zahl = g[g["geaendert"]]["art"].value_counts()
            je_set.append({"variante": variante, "set": setname, "sicht": sicht,
                           "modell": modell, "vorhersagen": len(g),
                           "geaendert": int(g["geaendert"].sum()),
                           "davon_ereignis": int(zahl.get("ereignis", 0)),
                           "davon_hn_bericht_52b": int(zahl.get("hn_bericht_52b", 0)),
                           "davon_hn_austausch": int(zahl.get("hn_austausch", 0)),
                           "davon_idle_raster": int(zahl.get("idle_raster", 0)),
                           "davon_sonderverkehr": int(zahl.get("sonderverkehr", 0))})
        e = t[t["geaendert"]].copy()
        e.insert(0, "variante", variante)
        einzeln.append(e[["variante", "set", "sicht", "modell", "schema", "falte", "window_id",
                          "condition", "run", "klasse", "auswertungsgruppe", "vorhersage",
                          "vorhersage_neu"]].rename(columns={"vorhersage": "vorhersage_v0"}))
    je_set = pd.DataFrame(je_set)
    je_set.to_csv(AUS_DIR / "vorhersagen_je_set.csv", index=False, lineterminator="\n")
    einzeln = pd.concat(einzeln, ignore_index=True)
    einzeln.to_csv(AUS_DIR / "geaenderte_vorhersagen.csv", index=False, lineterminator="\n")

    # --- 3. Kennzahlen ---
    k = {v: kennzahlen(vorhersagen[v]).set_index(["set", "sicht", "modell"]) for v in VARIANTEN}
    groessen = [s for s in k["V0"].columns if s not in ("ereignisfenster", "negativfenster")]
    lang = []
    for groesse in groessen:
        for index in k["V0"].index:
            werte = {v: k[v].at[index, groesse] for v in VARIANTEN}
            if pd.isna(werte["V0"]):
                continue
            diff = {f"diff_{v}": round(float(werte[v] - werte["V0"]), 6)
                    for v in ("V1", "V2", "V3")}
            lang.append({"set": index[0], "sicht": index[1], "modell": index[2],
                         "kennzahl": groesse} | werte | diff
                        | {"geaendert": any(d != 0 for d in diff.values())})
    lang = pd.DataFrame(lang)
    lang.to_csv(AUS_DIR / "kennzahlen.csv", index=False, lineterminator="\n")

    # --- Bericht ---
    breit = ("display.width", 250, "display.max_rows", 400, "display.max_colwidth", 60)
    with pd.option_context(*breit):
        print("\n1. Geaenderte Fenster je Falte (faltenreiner Bezug), Summe ueber die Falten")
        print(je_falte.groupby("variante")[["geaendert_im_training", "geaendert_im_test",
                                            "davon_ereignisfenster", "davon_hn_bericht_52b"]]
              .sum().to_string())
        print("   je Schema und Falte, V1:")
        print(je_falte[je_falte["variante"] == "V1"].drop(columns=["variante", "kennung"])
              .to_string(index=False))
        print(f"\n2. Geaenderte Vorhersagen (von {len(basis)} je Variante)")
        print(je_set.groupby(["variante", "sicht", "modell"])[
            ["vorhersagen", "geaendert", "davon_ereignis", "davon_hn_bericht_52b",
             "davon_hn_austausch", "davon_idle_raster", "davon_sonderverkehr"]].sum().to_string())
        print("\n3. Kennzahlen, die sich in einer Variante aendern")
        g = lang[lang["geaendert"]]
        print(g.drop(columns="geaendert").to_string(index=False) if len(g) else "   keine")
        macro = lang[lang["kennzahl"] == "macro_f1"]
        print(f"\n   Macro-F1: {int(macro['geaendert'].sum())} von {len(macro)} Set-Modell-"
              f"Paaren geaendert; groesste Differenz "
              f"{macro[['diff_V1', 'diff_V2', 'diff_V3']].abs().to_numpy().max():.4f}")
    shutil.rmtree(ARBEIT_DIR, ignore_errors=True)   # OneDrive haelt Ordner manchmal fest
    print(f"\nAusgabe: {AUS_DIR}   ({time.time() - t_start:.0f} s)")


if __name__ == "__main__":
    main()
