#!/usr/bin/env python3
"""Problem B, Holdout: die finalen Artefakte und das Manifest.

Fuer den Holdout gibt es keine Falten. Jede eingefrorene Variante bekommt
genau ein Artefakt, gelernt aus ALLEN zulaessigen Entwicklungsruns ihrer
Sicht, mit dem eingefrorenen Verfahren. Keine Suche, keine neuen
Hyperparameter, keine Auswahl (docs/problem_b_gen_plan.md, E1 bis E3).

VARIANTEN (E1)
    primary     pooled bzw. allgemeine Variante
    secondary   die zur Holdout-Konfiguration passende
                konfigurationsspezifische Variante (B)
    Beide werden vor dem Oeffnen erzeugt und beide berichtet.

ARTEFAKTE
    a1_<schema>.joblib        A1: Imputer, Skalierung, LR (Hauptmodell), RF,
                              D7 - die Klasse Modelle aus
                              classify_candidates.py, angepasst an alle
                              Fenster des Sets a1_<schema>
    a1a2_<schema>.joblib      A1+A2: dasselbe mit 13 + 1 Merkmalen und
                              RegelFusion (FusionsModelle aus
                              fusion_a1a2.py), Set fusion_a1a2_<schema>,
                              Matrix mit dem Bezug aller Baselines
    regel_a2_<schema>.joblib  A2 allein: RegelA2 aus den Fenstern des Sets
                              a2_<schema>, dieselbe Matrix
    a3_tabelle_<variante>.csv A3: Nutzlast -> Meldungsart (RegelA3 ueber
                              A3Tabelle), aus den A3-Kandidaten aller
                              Entwicklungsruns mit lokalem Client (primary)
                              bzw. nur der B-Runs (secondary), Strom mit dem
                              Bezug aller Baselines
    Der Bezug selbst (features/_folds/bezug/alle_baselines.json) und das
    Live-Modell von A1 (train_final.py) werden nicht neu erzeugt, nur mit
    Pruefsumme ins Manifest aufgenommen.

PRUEFUNGEN (Abbruch bei Abweichung)
    - keine ausgeschlossene Aufnahme in irgendeiner Eingabe
    - A1 pooled, LR: dieselben Vorhersagen wie das Live-Modell auf allen
      Trainingsfenstern
    - A3 primary: dieselbe Tabelle wie die eingefrorene
      a3/tabelle_alle_entwicklungsruns.csv
    - jedes gespeicherte Artefakt sagt nach dem Laden dasselbe vorher

Diese Artefakte haben alle Entwicklungsruns gesehen. Auf Entwicklungsruns
angewandt sind sie KEINE Evaluation.

AUSGABE unter pipeline_output/holdout/
    artefakte/      die Dateien oben
    manifest.json   Pruefsummen, Merkmalslisten, Konstanten, Versionen

E-W-B-GEN und E-COMBI werden nicht gelesen.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import platform
import shutil
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import FEATURES_DIR, OUTPUT_ROOT

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "NEW_analysis_captures"))
import analyse_kern as kern
from analyse_kern import ACK_FRIST_NS, KANDIDAT_LAENGEN_B, KOPPLUNG_TOLERANZ_S

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "features"))
from build_windows import AUSGESCHLOSSEN, NACH_NS, VOR_NS, ZIELKLASSE

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "models"))
import fold_bezug as fb
from build_folds import KLASSEN
from train_eval import LR_PARAMETER, RF_PARAMETER, RF_SEED, RegelA2

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_candidates import AUS_DIR, VARIANTE, merkmalsspalten
from build_candidates_a3 import DIENST as DIENST_A3
from build_candidates_a3 import kandidaten_der_aufnahmen
from classify_candidates import Modelle
from eval_a3 import ANKER_CSV, ART_AUS_GT, FOLGE_NS, haenge_referenz_an
from fusion_a1a2 import A2_MERKMAL, FusionsModelle
from live_modell import LiveModell
from regeln import RESTORE_BIS_NS, RESTORE_VON_NS
from regeln_a3 import A3Tabelle

HOLDOUT_DIR = OUTPUT_ROOT / "holdout"
ARTEFAKT_DIR = HOLDOUT_DIR / "artefakte"
ARBEIT_DIR = HOLDOUT_DIR / "arbeit"
MANIFEST_JSON = HOLDOUT_DIR / "manifest.json"
BEZUG_JSON = fb.BEZUG_DIR / "alle_baselines.json"
LIVE_JOBLIB = AUS_DIR / "live_modell" / "lr_kern_abstand.joblib"
A3_FINAL_CSV = AUS_DIR / "a3" / "tabelle_alle_entwicklungsruns.csv"

HOLDOUT = "E-W-B-GEN"
HOLDOUT_KONFIGURATION = "B"                       # bestaetigt (E8)
# Variante -> Faltenschema, aus dessen Sets gelernt wird (E1)
VARIANTEN = {"primary": "pooled", "secondary": HOLDOUT_KONFIGURATION}
# A3: Variante -> Konfigurationen der Runs, aus denen die Tabelle stammt
A3_KONFIGURATIONEN = {"primary": ("B", "D"), "secondary": (HOLDOUT_KONFIGURATION,)}
# eingefrorene Regel-Module, deren Inhalt das Manifest festhaelt
CODE = ["regeln.py", "regeln_a2.py", "regeln_a3.py", "regeln_fusion.py"]


TEXTDATEIEN = {".py", ".json", ".csv"}


def sha256(pfad: Path) -> str:
    """Pruefsumme des Inhalts. Bei Textdateien unabhaengig vom Zeilenende:
    git kann sie beim Auschecken zwischen LF und CRLF umschreiben, und das
    darf keine Pruefsumme aendern."""
    daten = Path(pfad).read_bytes()
    if Path(pfad).suffix in TEXTDATEIEN:
        daten = daten.replace(b"\r\n", b"\n")
    return hashlib.sha256(daten).hexdigest()


def still(funktion, *argumente):
    with contextlib.redirect_stdout(io.StringIO()):
        return funktion(*argumente)


def pruefe_eingabe(t: pd.DataFrame, name: str) -> None:
    if set(t["condition"]) & set(AUSGESCHLOSSEN):
        raise ValueError(f"Ausgeschlossene Aufnahme in: {name}")


def speichere(objekt, datei: str, sage) -> Path:
    """Speichern, wieder laden, Vorhersage beider vergleichen."""
    pfad = ARTEFAKT_DIR / datei
    joblib.dump(objekt, pfad)
    if not sage(joblib.load(pfad)) == sage(objekt):
        raise ValueError(f"{datei}: gespeichertes Artefakt sagt anders vorher")
    return pfad


def main() -> None:
    ARTEFAKT_DIR.mkdir(parents=True, exist_ok=True)
    a1_spalten = merkmalsspalten()
    bezug = json.loads(BEZUG_JSON.read_text(encoding="utf-8"))
    kennung = fb.kennung(bezug)
    matrix_csv = fb.MATRIX_DIR / f"merkmale_{kennung}.csv"
    matrix = pd.read_csv(matrix_csv, low_memory=False)
    pruefe_eingabe(matrix, "Matrix")
    artefakte = []

    def eintrag(pfad: Path, sicht: str, variante: str, **mehr) -> None:
        artefakte.append({"datei": pfad.name, "sha256": sha256(pfad), "sicht": sicht,
                          "variante": variante} | mehr)

    def runs_von(t: pd.DataFrame) -> list[str]:
        return sorted(set(t["condition"] + "/" + t["run"]))

    for variante, schema in VARIANTEN.items():
        # --- A1: 13 Merkmale; LR, RF, D7 ---
        setname = f"a1_{schema}"
        daten = pd.read_csv(FEATURES_DIR / setname / "features.csv")
        pruefe_eingabe(daten, setname)
        modelle = Modelle(daten, a1_spalten)
        pfad = speichere(modelle, f"a1_{schema}.joblib",
                         lambda m: {n: list(v) for n, (v, _) in m.sage(daten).items()})
        if schema == "pooled":
            live = LiveModell()
            vor_live = [live.sage(zeile) for zeile in daten[a1_spalten].to_numpy(dtype=float)]
            if list(modelle.sage(daten)["lr"][0]) != vor_live:
                raise ValueError("A1 pooled, LR: andere Vorhersagen als das Live-Modell")
        eintrag(pfad, "A1", variante, schema=schema, trainingsset=setname,
                modelle=["lr", "rf", "d7"], merkmale=a1_spalten, trainingsfenster=len(daten),
                trainingsfenster_je_klasse={k: int(v) for k, v in
                                            daten["klasse"].value_counts().sort_index().items()},
                trainingsruns=runs_von(daten))
        print(f"   A1      {variante:<10}{schema:<7}{len(daten):>6} Fenster", flush=True)

        # --- A1+A2: 13 + 1 Merkmale; LR, RF, RegelFusion ---
        setname = f"fusion_a1a2_{schema}"
        manifest_set = json.loads((FEATURES_DIR / setname / "manifest.json").read_text(
            encoding="utf-8"))
        spalten = manifest_set["varianten"][VARIANTE]
        if sorted(spalten) != sorted(a1_spalten + [A2_MERKMAL]):
            raise ValueError(f"{setname}: Variante {VARIANTE} ist nicht 13 A1-Merkmale + "
                             f"{A2_MERKMAL}")
        pool = set(pd.read_csv(FEATURES_DIR / setname / "fenster.csv",
                               usecols=["window_id"])["window_id"])
        daten = matrix[matrix["window_id"].isin(pool)]
        if len(daten) != len(pool):
            raise ValueError(f"{setname}: nicht alle Fenster in der Matrix")
        modelle = FusionsModelle(daten, spalten)
        pfad = speichere(modelle, f"a1a2_{schema}.joblib",
                         lambda m: {n: list(v) for n, (v, _) in m.sage(daten).items()})
        eintrag(pfad, "A1+A2", variante, schema=schema, trainingsset=setname,
                modelle=["lr", "rf", "d7"], merkmale=spalten, trainingsfenster=len(daten),
                matrix=matrix_csv.name, trainingsruns=runs_von(daten))
        print(f"   A1+A2   {variante:<10}{schema:<7}{len(daten):>6} Fenster", flush=True)

        # --- A2 allein: RegelA2 ---
        setname = f"a2_{schema}"
        pool = set(pd.read_csv(FEATURES_DIR / setname / "fenster.csv",
                               usecols=["window_id"])["window_id"])
        daten = matrix[matrix["window_id"].isin(pool)]
        if len(daten) != len(pool):
            raise ValueError(f"{setname}: nicht alle Fenster in der Matrix")
        w = (1.0 / (len(KLASSEN) * daten.groupby("klasse")["window_id"].transform("size"))
             ).to_numpy()
        regel = RegelA2()
        regel.lerne(daten, daten["klasse"], w)
        pfad = speichere(regel, f"regel_a2_{schema}.joblib", lambda r: list(r.sage(daten)))
        eintrag(pfad, "A2", variante, schema=schema, trainingsset=setname,
                trainingsfenster=len(daten),
                fenster_mit_kandidat=int((daten["a2_kandidat_in_toleranz"] > 0).sum()),
                matrix=matrix_csv.name, trainingsruns=runs_von(daten))
        print(f"   A2      {variante:<10}{schema:<7}{len(daten):>6} Fenster", flush=True)

    # --- A3: Nutzlasttabellen aus dem Strom mit dem Bezug aller Baselines ---
    ARBEIT_DIR.mkdir(parents=True, exist_ok=True)
    kern.setze_ausgabe(ARBEIT_DIR, "final_")
    baselines, ereignisse = still(fb.lade_aufnahmen)
    alle = baselines + ereignisse
    if {a.condition for a in alle} & set(AUSGESCHLOSSEN):
        raise ValueError("Ausgeschlossene Aufnahme geladen")
    mit_a3 = [a for a in alle if (a.eth["dienst"] == DIENST_A3).any()]
    still(fb.wende_an, BEZUG_JSON, mit_a3)
    strom = kandidaten_der_aufnahmen(mit_a3, bezug["blockpause_s"][DIENST_A3])
    anker = pd.DataFrame(kern.lies_tabelle(ANKER_CSV))
    pruefe_eingabe(anker, "Ankertabelle")
    anker["ist_ziel"] = (anker["ereignisart"] == "primaer") & anker["event_class"].isin(ZIELKLASSE)
    k = haenge_referenz_an(strom, anker)
    shutil.rmtree(ARBEIT_DIR, ignore_errors=True)
    for variante, konfigurationen in A3_KONFIGURATIONEN.items():
        t = k[k["konfiguration"].isin(konfigurationen) & k["gt_typ"].isin(ART_AUS_GT)]
        tabelle = A3Tabelle(t["nutzlast_vom"].astype(int).tolist(),
                            t["gt_typ"].map(ART_AUS_GT).tolist())
        zahl = t.groupby("nutzlast_vom").size()
        aus = pd.DataFrame([{"nutzlast_vom": v, "meldungsart": art, "kandidaten": int(zahl[v])}
                            for v, art in sorted(tabelle.tabelle.items())])
        pfad = ARTEFAKT_DIR / f"a3_tabelle_{variante}.csv"
        aus.to_csv(pfad, index=False, lineterminator="\n")
        if variante == "primary":
            soll = pd.read_csv(A3_FINAL_CSV)
            if not aus.equals(soll):
                raise ValueError("A3 primary: Tabelle weicht von der eingefrorenen "
                                 "tabelle_alle_entwicklungsruns.csv ab")
        eintrag(pfad, "A3", variante, konfigurationen=list(konfigurationen),
                tabelle={str(v): art for v, art in sorted(tabelle.tabelle.items())},
                trainingskandidaten=len(t), trainingsruns=runs_von(t))
        print(f"   A3      {variante:<10}{'+'.join(konfigurationen):<7}{len(t):>6} Kandidaten, "
              f"{len(tabelle.tabelle)} Nutzlasten", flush=True)

    code_dir = Path(__file__).resolve().parent
    manifest = {
        "zweck": "Finale Artefakte fuer die einmalige Auswertung des Holdouts; an allen "
                 "zulaessigen Entwicklungsruns gelernt, keine Evaluation auf diesen Runs",
        "holdout": {"bedingung": HOLDOUT, "konfiguration": HOLDOUT_KONFIGURATION},
        "nicht_enthalten": sorted(AUSGESCHLOSSEN),
        "varianten": VARIANTEN,
        "bezug": {"datei": BEZUG_JSON.name, "sha256": sha256(BEZUG_JSON), "kennung": kennung,
                  "blockpause_s": {d: bezug["blockpause_s"][d] for d in ("tcp_443", "tcp_8444")},
                  "leerlauf_zyklus": bezug["leerlauf_zyklus"]},
        "artefakte": artefakte,
        "live_modell_a1": {"datei": LIVE_JOBLIB.name, "sha256": sha256(LIVE_JOBLIB)},
        "regeln_code": {datei: sha256(code_dir / datei) for datei in CODE},
        "konstanten": {
            "kopplungstoleranz_d6_s": KOPPLUNG_TOLERANZ_S,
            "kontext_ns": {"vor": VOR_NS, "nach": NACH_NS},
            "ack_frist_ns": ACK_FRIST_NS,
            "a1_kandidat_laenge_b": list(KANDIDAT_LAENGEN_B),
            "r1_immediate_followup_unter_ns": NACH_NS,
            "b1_trigger_ns": {"von": RESTORE_VON_NS, "bis": RESTORE_BIS_NS},
            "a3_followup_ns": FOLGE_NS,
            "klassen": list(KLASSEN),
            "merkmalsvariante": VARIANTE,
            "lr_parameter": LR_PARAMETER, "rf_parameter": RF_PARAMETER, "rf_seed": RF_SEED,
        },
        "versionen": {"python": platform.python_version(), "scikit-learn": sklearn.__version__,
                      "numpy": np.__version__, "pandas": pd.__version__,
                      "joblib": joblib.__version__},
    }
    MANIFEST_JSON.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
                             encoding="utf-8")
    print(f"\n{len(artefakte)} Artefakte, Bezug {kennung}")
    for a in artefakte:
        print(f"   {a['datei']:<26}{a['sha256'][:16]}  {a['sicht']} {a['variante']}")
    print(f"   {MANIFEST_JSON}\n   sha256 {sha256(MANIFEST_JSON)}")


if __name__ == "__main__":
    main()
