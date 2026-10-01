#!/usr/bin/env python3
"""Stufe 5, Teil 3: Feature-Sets als reine Definition.

Ein Feature-Set ist eine Auswahl von Zeilen (Fenster) und Spalten (Merkmale)
aus der Roh-Merkmalsmatrix (build_features). Dieser Schritt rechnet nichts,
zieht keine Stichprobe und gewichtet nicht: er legt die POOLS fest, aus denen
die Trainingspipeline schoepft.

Arbeitsplan: docs/feature_sets_event_classifier_ids_aktualisiert_v3.md,
Phase 4.

WAS DIE TRAININGSPIPELINE TUT, NICHT DIESER SCHRITT (entschieden 02.10.2026)
    - Aufteilen immer nach Run.
    - Ausgleich der Klassen ueber Gewichte, je Trainingsfalte. Keine globale
      Stichprobe; Testfalten bleiben vollstaendig.
    - Imputation der NaN je Trainingsfalte.
    - Kandidatendefinition fuer die Spalten mit requires_fold_fit je
      Trainingsfalte lernen und unveraendert auf die Testfalte anwenden.
    - Metriken der Klasse idle getrennt je Auswertungsgruppe berichten.

SETS
    Sicht        Spalten                               Konfigurationen
    a1           Zigbee                                A, B, C, D, pooled
    a2           eth0 am Netzuebergang (nur die zwei   A, B, C, D, pooled
                 Kandidatenmerkmale; die absolute
                 Nutzlast ist Gruppe a2_signatur und
                 kein ML-Merkmal)
    fusion_a1a2  Zigbee + Koinzidenz mit der Cloud     A, B, C, D, pooled
    fusion_a1a3  Zigbee + Koinzidenz mit dem Long-Poll B, D, pooled_BD
                 (wird getrennt berichtet; nur Aufnahmen mit lokalem Client)
    A3 allein ist kein Set: die Blockgroesse bleibt Regeltabelle (D7).

ZEILEN
    Ein konfigurationsspezifisches Set enthaelt nur Fenster seiner
    Konfiguration, Ereignis wie Negativ. Negative anderer Konfigurationen
    werden nicht zugemischt, auch wenn es in C und D nur wenige
    frame-verankerte gibt. Das gepoolte Set enthaelt alle.
    Kein Fenster wird entfernt. Zwei Kennzeichen bleiben als Spalten stehen:
        clean_positive      False bei dem einen Ereignisfenster mit fremder
                            Folgemeldung (Sensitivitaetspruefung)
        auswertungsgruppe   bei Ereignissen die Klasse; bei Negativen die
                            Herkunft (hn_bericht_52b, hn_austausch,
                            idle_raster) oder 'sonderverkehr', wenn das
                            Fenster einen am Verkehr erkannten Vorgang oder
                            eine Systemmeldung beruehrt. Sonderverkehr bleibt
                            Klasse idle, wird aber als eigenes Hard Negative
                            ausgewertet und nicht mit gewoehnlichem idle
                            vermischt

SPALTEN
    Je Set ein Kern und benannte Varianten fuer die Ablationen (im Manifest
    unter 'varianten'): Kern, Kern + Abstand, Kern + History, alles.
    Spalten der Gruppen meta, qc und a1_nur_qc sind nie Merkmal.

AUSGABE je Set unter features/<name>/
    manifest.json   die Definition: Sicht, Konfiguration, Zeilenregel,
                    Varianten mit ihren Spalten, Spalten mit
                    requires_fold_fit, Fensterzahl je Auswertungsgruppe
    fenster.csv     der Zeilenpool: window_id, Label und Kennzeichen
    features.csv    die Merkmalswerte - NUR, wenn keine Spalte des Sets einen
                    je Falte zu lernenden Bezug braucht (also nur die
                    a1-Sets). Fuer a2 und Fusion stehen die Werte der
                    Roh-Matrix nur fuer QC bereit; die Trainingspipeline
                    rechnet sie je Falte neu.
    qc/feature_sets/feature_sets_uebersicht.csv   Fenster und Runs je Set und
                    Auswertungsgruppe
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import FEATURES_DIR, QC_DIR

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "NEW_analysis_captures"))
from analyse_kern import lies_tabelle, schreibe_csv

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_features import MATRIX_CSV, SPALTEN_CSV

UEBERSICHT_CSV = QC_DIR / "feature_sets" / "feature_sets_uebersicht.csv"

# Spalten, die jedes Set zum Aufteilen, Labeln und Auswerten mitfuehrt. Keine
# davon ist Merkmal.
KENNZEICHEN = ["window_id", "condition", "run", "konfiguration", "kind", "klasse", "herkunft",
               "auswertungsgruppe", "clean_positive", "sonderverkehr"]

# Sicht -> (Gruppen des Kerns, Gruppen je Ablation, einzelne Spalten statt
# ganzer Gruppen, Konfigurationen)
KONFIGURATIONEN = ["A", "B", "C", "D"]
SICHTEN = {
    "a1": {
        "kern": ["a1_kern"], "abstand": ["a1_ablation_abstand"], "history": ["a1_history"],
        "kern_spalten": [], "sets": {k: [k] for k in KONFIGURATIONEN} | {
            "pooled": KONFIGURATIONEN},
    },
    "a2": {
        "kern": ["a2"], "abstand": [], "history": [], "kern_spalten": [],
        "sets": {k: [k] for k in KONFIGURATIONEN} | {"pooled": KONFIGURATIONEN},
    },
    "fusion_a1a2": {
        "kern": ["a1_kern"], "abstand": ["a1_ablation_abstand"], "history": ["a1_history"],
        "kern_spalten": ["fusion_a2_bei_fokus"],
        "sets": {k: [k] for k in KONFIGURATIONEN} | {"pooled": KONFIGURATIONEN},
    },
    "fusion_a1a3": {
        "kern": ["a1_kern"], "abstand": ["a1_ablation_abstand"], "history": ["a1_history"],
        "kern_spalten": ["fusion_a3_bei_fokus"],
        "sets": {"B": ["B"], "D": ["D"], "pooled_BD": ["B", "D"]},
    },
}


def lade() -> tuple[pd.DataFrame, pd.DataFrame]:
    matrix = pd.read_csv(MATRIX_CSV, keep_default_na=False, na_values=[""],
                         dtype={"clean_positive": str, "sonderverkehr": str,
                                "fokus_gleich_anker": str, "rueckblick_vollstaendig": str})
    spalten = pd.DataFrame(lies_tabelle(SPALTEN_CSV))
    return mit_auswertungsgruppe(matrix), spalten


def mit_auswertungsgruppe(matrix: pd.DataFrame) -> pd.DataFrame:
    """Die Spalte auswertungsgruppe ergaenzen (Definition im Kopf). Eine
    Funktion, damit die Trainingspipeline die Matrix einer Falte genauso
    kennzeichnet wie dieser Schritt die Roh-Matrix."""
    matrix = matrix.copy()
    matrix["sonderverkehr"] = matrix["sonderverkehr"].fillna("")
    matrix["clean_positive"] = matrix["clean_positive"].fillna("")
    matrix["auswertungsgruppe"] = [
        klasse if kind == "ereignis" else "sonderverkehr" if sonder else herkunft
        for kind, klasse, herkunft, sonder in zip(matrix["kind"], matrix["klasse"],
                                                  matrix["herkunft"], matrix["sonderverkehr"])]
    return matrix


def main() -> None:
    matrix, spalten = lade()
    je_gruppe = {g: list(t["spalte"]) for g, t in spalten.groupby("gruppe", sort=False)}
    erlaubt = set(spalten.loc[spalten["im_modell_erlaubt"] == "True", "spalte"])
    fold_fit = set(spalten.loc[spalten["requires_fold_fit"] == "True", "spalte"])
    if set(matrix["condition"]) & {"E-W-B-GEN", "E-COMBI"}:
        raise ValueError("Matrix enthaelt eine ausgeschlossene Aufnahme")

    uebersicht = []
    for sicht, d in SICHTEN.items():
        def aus(gruppen: list[str]) -> list[str]:
            return [s for g in gruppen for s in je_gruppe[g]]

        kern = aus(d["kern"]) + d["kern_spalten"]
        varianten = {"kern": kern}
        if d["abstand"]:
            varianten["kern+abstand"] = kern + aus(d["abstand"])
        if d["history"]:
            varianten["kern+history"] = kern + aus(d["history"])
        if d["abstand"] and d["history"]:
            varianten["kern+abstand+history"] = kern + aus(d["abstand"]) + aus(d["history"])
        alle_spalten = list(dict.fromkeys(s for v in varianten.values() for s in v))
        if not set(alle_spalten) <= erlaubt:
            raise ValueError(f"{sicht}: nicht freigegebene Spalte "
                             f"{sorted(set(alle_spalten) - erlaubt)}")

        for name, konfigurationen in d["sets"].items():
            zeilen = matrix[matrix["konfiguration"].isin(konfigurationen)]
            if sicht == "fusion_a1a3":
                zeilen = zeilen[zeilen["a3_sicht_vorhanden"] == True]        # noqa: E712
            setname = f"{sicht}_{name}"
            ordner = FEATURES_DIR / setname
            braucht_fit = sorted(set(alle_spalten) & fold_fit)
            anzahl = zeilen.groupby("auswertungsgruppe").size()
            runs = zeilen.groupby("auswertungsgruppe").apply(
                lambda g: len(set(zip(g["condition"], g["run"]))), include_groups=False)

            schreibe_csv(ordner / "fenster.csv", zeilen[KENNZEICHEN].to_dict("records"))
            if braucht_fit:
                (ordner / "features.csv").unlink(missing_ok=True)
            else:
                zeilen[KENNZEICHEN + alle_spalten].to_csv(ordner / "features.csv", index=False)
            manifest = {
                "set": setname, "sicht": sicht, "konfigurationen": konfigurationen,
                "quelle": {"matrix": MATRIX_CSV.name, "spalten": SPALTEN_CSV.name},
                "zeilenregel": ("alle Fenster der Konfigurationen, Ereignis und Negativ; "
                                "kein Fenster entfernt, keine Stichprobe"
                                + ("; nur Aufnahmen mit lokalem Client"
                                   if sicht == "fusion_a1a3" else "")),
                "kennzeichen": KENNZEICHEN,
                "varianten": varianten,
                "requires_fold_fit": braucht_fit,
                "features_csv": not braucht_fit,
                "hinweise": [
                    "Aufteilen nach Run; Testfalten bleiben vollstaendig.",
                    "Ausgleich der Klassen ueber Gewichte je Trainingsfalte, keine "
                    "globale Stichprobe.",
                    "NaN je Trainingsfalte imputieren.",
                    "idle getrennt je auswertungsgruppe berichten.",
                ] + (["Spalten unter requires_fold_fit je Trainingsfalte neu bilden; die "
                      "Werte der Roh-Matrix sind nur fuer QC."] if braucht_fit else []),
                "fenster": int(len(zeilen)),
                "fenster_je_auswertungsgruppe": {k: int(v) for k, v in anzahl.items()},
                "runs_je_auswertungsgruppe": {k: int(v) for k, v in runs.items()},
            }
            (ordner / "manifest.json").write_text(
                json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            for gruppe in anzahl.index:
                uebersicht.append({
                    "set": setname, "sicht": sicht, "konfiguration": name,
                    "auswertungsgruppe": gruppe, "fenster": int(anzahl[gruppe]),
                    "runs": int(runs[gruppe]), "spalten_kern": len(kern),
                    "requires_fold_fit": bool(braucht_fit), "features_csv": not braucht_fit})

    schreibe_csv(UEBERSICHT_CSV, uebersicht)
    u = pd.DataFrame(uebersicht)
    reihenfolge = ["window_open", "window_close", "motion", "shock", "hn_bericht_52b",
                   "hn_austausch", "idle_raster", "sonderverkehr"]

    def drucke(t: pd.DataFrame) -> None:
        print(t.to_string(na_rep="-").replace("\n", "\n   ").join(["   ", ""]))

    print(f"{u['set'].nunique()} Feature-Sets definiert unter {FEATURES_DIR}")
    print("\n1. Sets: Spalten im Kern, Bezug je Falte noetig, features.csv geschrieben")
    drucke(u.groupby(["sicht", "set"], sort=False).agg(
        spalten_kern=("spalten_kern", "first"), requires_fold_fit=("requires_fold_fit", "first"),
        features_csv=("features_csv", "first"), fenster=("fenster", "sum")))
    print("\n2. Fenster je Auswertungsgruppe (Runs in Klammern); gleich fuer a1, a2 und "
          "fusion_a1a2")
    for sicht in ("a1", "fusion_a1a3"):
        t = u[u["sicht"] == sicht]
        tab = (t["fenster"].astype(str) + " (" + t["runs"].astype(str) + ")")
        tab.index = pd.MultiIndex.from_arrays([t["auswertungsgruppe"], t["set"]])
        print(f"   {sicht}")
        drucke(tab.unstack("set").reindex(reihenfolge))
    print("\n3. Varianten der Spalten (Kern und Ablationen)")
    for sicht in SICHTEN:
        m = json.loads((FEATURES_DIR / f"{sicht}_{list(SICHTEN[sicht]['sets'])[0]}"
                        / "manifest.json").read_text(encoding="utf-8"))
        print(f"   {sicht}: " + ", ".join(f"{k} = {len(v)}" for k, v in m["varianten"].items())
              + (f"; je Falte zu bilden: {m['requires_fold_fit']}"
                 if m["requires_fold_fit"] else ""))
    print(f"\n   {UEBERSICHT_CSV}")


if __name__ == "__main__":
    main()
