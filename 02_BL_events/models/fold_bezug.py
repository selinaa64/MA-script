#!/usr/bin/env python3
"""Stufe 6, Teil 2: Kandidatenbezug je Falte lernen und anwenden.

Die Merkmale der Gruppen a2, fusion und a3_regel haengen davon ab, was als
Kandidat auf eth0 gilt, und das legt ein an Baselines gelernter Bezug fest
(Blockpause, Vertreter der robusten Blockklassen, Liste des wiederkehrenden
Hintergrunds, Leerlaufzyklus des Long-Polls). Die Roh-Matrix aus
build_features benutzt den Bezug aller 13 Baselines; in einer
Kreuzvalidierung laege damit Testverkehr im Bezug.

Dieser Schritt lernt den Bezug je Falte neu:
    FIT     nur aus den Baseline-Runs, die laut folds.csv unter fit_bezug
            stehen (alle Baselines ausserhalb des Tests der Falte, gleich
            welcher Konfiguration). Gelernt wird mit denselben Funktionen wie
            in der Baseline-Analyse (E2, T, KR im Kern).
    APPLY   unveraendert auf alle 43 Runs des Entwicklungssatzes, Training wie
            Test. Daraus die Kandidaten, daraus dieselbe Merkmalsmatrix wie
            in build_features (dieselbe Funktion).
Kein Testrun geht in einen Fit ein; das prueft der Schritt gegen folds.csv.

Zwei Falten mit demselben gelernten Bezug bekommen dieselbe Matrix; sie wird
nur einmal gerechnet. Gleich heisst: die vier Felder des Bezugs stimmen
ueberein.

SELBSTTEST. Der Bezug aus allen 13 Baselines muss dem der Baseline-Analyse
(baseline_bezug.json) gleichen, und die damit gerechnete Matrix muss
merkmale_roh.csv Zelle fuer Zelle gleichen. Sonst Abbruch.

Die Schritte des Kerns schreiben ihre Tabellen in ein Arbeitsverzeichnis
(features/_folds/arbeit/), nicht in die Ausgaben der Analyse.

AUSGABE
    features/_folds/bezug/<schema>_f<falte>.json   der Bezug der Falte
    features/_folds/matrix/merkmale_<kennung>.csv  Matrix je verschiedenem
                                                   Bezug
    features/_folds/bezug_zuordnung.csv            Falte -> Kennung, Matrix
    qc/folds/folds_bezug.csv                       je Falte: Baselines im Fit,
                                                   Unterschiede zum Bezug aus
                                                   allen Baselines, betroffene
                                                   Fenster
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import FEATURES_DIR, OUTPUT_ROOT, QC_DIR

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "NEW_analysis_captures"))
import analyse_kern as kern
import analyze_baseline as ab
import analyze_events as ae

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "features"))
import build_features as bf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_folds import FOLDS_CSV

FOLDS_DIR = FEATURES_DIR / "_folds"
ARBEIT_DIR = FOLDS_DIR / "arbeit"
BEZUG_DIR = FOLDS_DIR / "bezug"
MATRIX_DIR = FOLDS_DIR / "matrix"
ZUORDNUNG_CSV = FOLDS_DIR / "bezug_zuordnung.csv"
QC_BEZUG_CSV = QC_DIR / "folds" / "folds_bezug.csv"
GLOBALER_BEZUG_JSON = OUTPUT_ROOT / "analysis_new" / "baseline" / "baseline_bezug.json"

FOLD_FIT_SPALTEN = [s for g in sorted(bf.REQUIRES_FOLD_FIT, key=list(bf.MERKMALE).index)
                    for s in bf.MERKMALE[g]]


@contextlib.contextmanager
def still():
    """Die Schritte des Kerns drucken ihre Tabellen; hier interessieren sie nicht."""
    with contextlib.redirect_stdout(io.StringIO()):
        yield


def kennung(bezug: dict) -> str:
    """Kurze Kennung der vier Felder, die den Bezug ausmachen."""
    inhalt = json.dumps({f: bezug[f] for f in kern.BEZUG_FELDER}, sort_keys=True)
    return hashlib.sha256(inhalt.encode("utf-8")).hexdigest()[:10]


def lade_aufnahmen() -> tuple[list, list]:
    """Alle Baselines und alle Ereignisaufnahmen des Entwicklungssatzes laden
    und so weit vorbereiten, wie es nicht vom Bezug abhaengt: Einordnen (U1),
    Sonder- bzw. Stoerintervalle samt Takt-Verbindungen, Austausche (Z3)."""
    baselines, ereignisse = ab.lade_baselines(), ae.lade_ereignisse()
    for liste in (baselines, ereignisse):
        rueckfall: dict[str, set[str]] = {}
        for a in liste:
            for kurz, euis in kern.lerne_kurzadressen(a.zigbee).items():
                rueckfall.setdefault(kurz, set()).update(euis)
        for a in liste:
            kern.u1_zigbee_einordnen(a, rueckfall)
            kern.u1_eth_einordnen(a)
    ab.s3_sonderintervalle(baselines)
    ae.s_stoerintervalle(ereignisse)
    kern.z3_laengen(baselines)
    kern.z3_laengen(ereignisse)
    return baselines, ereignisse


def lerne(teil: list, pfad: Path) -> dict:
    """Bezug aus diesen Baselines lernen (E2, T, KR) und speichern."""
    kern.BEZUG = None
    kern.GELERNT.clear()
    kern.e2_blockstruktur(teil)
    kern.t_taktkatalog(teil)
    kern.kr_kandidatenrate(teil)
    kern.schreibe_bezug(pfad, teil)
    return json.loads(pfad.read_text(encoding="utf-8"))


def wende_an(pfad: Path, alle: list) -> tuple[dict, dict, set]:
    """Den Bezug unveraendert auf alle Runs anwenden; Rueckgabe wie
    build_features.kandidaten_aus_tabellen."""
    kern.lade_bezug(pfad)
    kern.e2_blockstruktur(alle)
    kern.kr_kandidatenrate(alle)
    kand = pd.concat([a.kandidaten[["generator", "von_ns"]].assign(
        condition=a.condition, run=a.run) for a in alle], ignore_index=True)
    bloecke = pd.concat([a.bloecke[["dienst", "von_ns", "nutzlast_vom_controller",
                                    "nutzlast_zum_controller"]].assign(
        condition=a.condition, run=a.run) for a in alle], ignore_index=True)
    kern.BEZUG = None
    return bf.kandidaten_aus_tabellen(kand, bloecke)


def main() -> None:
    kern.setze_ausgabe(ARBEIT_DIR, "fold_")
    folds = pd.DataFrame(kern.lies_tabelle(FOLDS_CSV))
    folds["falte"] = folds["falte"].astype(int)

    t0 = time.time()
    with still():
        baselines, ereignisse = lade_aufnahmen()
    alle = baselines + ereignisse
    nach_name = {a.name: a for a in baselines}
    print(f"{len(baselines)} Baselines und {len(ereignisse)} Ereignisaufnahmen vorbereitet "
          f"({time.time() - t0:.0f} s)")

    roh = pd.read_csv(bf.MATRIX_CSV, low_memory=False)
    matrizen: dict[str, pd.DataFrame] = {}

    def matrix_zu(bezug: dict, pfad: Path) -> str:
        k = kennung(bezug)
        if k not in matrizen:
            with still():
                kandidaten = wende_an(pfad, alle)
                m = bf.baue_matrix(kandidaten)
                bf.pruefe(m, len(roh))
            MATRIX_DIR.mkdir(parents=True, exist_ok=True)
            m.to_csv(MATRIX_DIR / f"merkmale_{k}.csv", index=False)
            matrizen[k] = pd.read_csv(MATRIX_DIR / f"merkmale_{k}.csv", low_memory=False)
        return k

    # --- Selbsttest: Bezug aus allen Baselines = Bezug der Analyse ---
    t0 = time.time()
    with still():
        alle13 = lerne(baselines, BEZUG_DIR / "alle_baselines.json")
    analyse = json.loads(GLOBALER_BEZUG_JSON.read_text(encoding="utf-8"))
    if kennung(alle13) != kennung(analyse):
        raise ValueError("Selbsttest: Bezug aus allen Baselines weicht vom Bezug der "
                         "Baseline-Analyse ab")
    k_global = matrix_zu(alle13, BEZUG_DIR / "alle_baselines.json")
    spalten = [s for s in roh.columns]
    if not matrizen[k_global][spalten].equals(roh):
        ungleich = [s for s in spalten if not matrizen[k_global][s].equals(roh[s])]
        raise ValueError(f"Selbsttest: Matrix mit dem Bezug aller Baselines weicht von "
                         f"merkmale_roh.csv ab in {ungleich}")
    print(f"Selbsttest bestanden: Bezug aus allen 13 Baselines = Bezug der Analyse, Matrix "
          f"= merkmale_roh.csv ({time.time() - t0:.0f} s)")

    zuordnung, qc = [], []
    for (schema, falte), g in folds.groupby(["schema", "falte"], sort=False):
        t0 = time.time()
        fit = g[g["fit_bezug"] == "True"]
        if (fit["rolle"] == "test").any() or (fit["art"] != "baseline").any():
            raise ValueError(f"{schema} Falte {falte}: fit_bezug enthaelt Test- oder "
                             f"Ereignisrun")
        namen = [f"{c}/{r}" for c, r in zip(fit["condition"], fit["run"])]
        test = set(g.loc[g["rolle"] == "test", "condition"] + "/"
                   + g.loc[g["rolle"] == "test", "run"])
        if test & set(namen):
            raise ValueError(f"{schema} Falte {falte}: Testrun im Fit")
        pfad = BEZUG_DIR / f"{schema}_f{falte}.json"
        with still():
            bezug = lerne([nach_name[n] for n in namen], pfad)
        k = matrix_zu(bezug, pfad)

        m = matrizen[k]
        pool = set(zip(g.loc[g["rolle"] != "nur_bezug", "condition"],
                       g.loc[g["rolle"] != "nur_bezug", "run"]))
        im_pool = pd.Series([x in pool for x in zip(m["condition"], m["run"])])
        ist_test = pd.Series([f"{c}/{r}" in test for c, r in zip(m["condition"], m["run"])])
        anders = pd.Series(False, index=m.index)
        je_spalte = {}
        for s in FOLD_FIT_SPALTEN:
            ungleich = ~((m[s] == roh[s]) | (m[s].isna() & roh[s].isna()))
            je_spalte[s] = int((ungleich & im_pool).sum())
            anders |= ungleich
        zuordnung.append({"schema": schema, "falte": falte, "kennung": k,
                          "bezug": pfad.name, "matrix": f"merkmale_{k}.csv"})
        qc.append({
            "schema": schema, "falte": falte, "baselines_im_fit": len(namen),
            "kennung": k, "gleich_bezug_aller_baselines": k == k_global,
            **{f"gleich_{f}": bezug[f] == alle13[f] for f in kern.BEZUG_FELDER},
            "hintergrundklassen": len(bezug["wiederkehrende_klassen"]),
            "fenster_im_pool": int(im_pool.sum()),
            "fenster_anders_train": int((anders & im_pool & ~ist_test).sum()),
            "fenster_anders_test": int((anders & im_pool & ist_test).sum()),
            **{f"anders_{s}": n for s, n in je_spalte.items()},
            "sekunden": round(time.time() - t0),
        })
        print(f"   {schema:<10}Falte {falte}   {len(namen)} Baselines   Kennung {k}   "
              f"{time.time() - t0:.0f} s", flush=True)

    kern.schreibe_csv(ZUORDNUNG_CSV, zuordnung)
    kern.schreibe_csv(QC_BEZUG_CSV, qc)
    q = pd.DataFrame(qc)
    print(f"\n{len(q)} Falten, {q['kennung'].nunique()} verschiedene Bezuege "
          f"(Bezug aller Baselines: {k_global})")
    zeige = ["schema", "falte", "baselines_im_fit", "kennung", "gleich_blockpause_s",
             "gleich_klassen_vertreter", "gleich_wiederkehrende_klassen",
             "gleich_leerlauf_zyklus", "hintergrundklassen", "fenster_anders_train",
             "fenster_anders_test"]
    print(q[zeige].to_string(index=False).replace("\n", "\n   ").join(["   ", ""]))
    print("\n   Betroffene Fenster je Spalte (Summe ueber die Falten): "
          f"{ {s: int(q[f'anders_{s}'].sum()) for s in FOLD_FIT_SPALTEN} }")
    print(f"\n   {FOLDS_DIR}\n   {QC_BEZUG_CSV}")


if __name__ == "__main__":
    main()
