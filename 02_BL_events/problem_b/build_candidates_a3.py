#!/usr/bin/env python3
"""Problem B, Sicht A3: Kandidatenstrom im Long-Poll-Verkehr (tcp_8444).

A3 gibt es nur mit lokalem Client (Konfiguration B und D). Dieser Schritt
erzeugt je Run den Strom der Kandidaten OHNE jede Referenz: keine Labels,
keine API-Meldungen, keine Ankertabelle.

KANDIDAT (unveraendert der Generator lp_zyklus aus kr_kandidatenrate im Kern)
    Eine vollstaendige Verbindung auf tcp_8444, deren Folge der robusten
    Blockklassen nicht der Leerlaufzyklus ist, verankert am ersten Block, der
    vom Leerlaufzyklus abweicht. Jeder solche Kandidat bleibt im Strom, auch
    mit unbekannter Nutzlast (Systemmeldung, Fehlerschleife des Clients).

BEZUG JE FALTE
    Was eine Blockklasse und was der Leerlaufzyklus ist, legt der an
    Baselines gelernte Bezug fest. Verwendet werden die vorhandenen Bezuege
    der Falten (fold_bezug.py): je Schema und Falte der Bezug, der ohne die
    Testruns der Falte gelernt wurde, mit fold_bezug.wende_an auf alle Runs
    mit Sicht A3 angewandt. Es wird nichts neu gelernt.

    Schemata und ihre Namen hier:
        B              Schema B   (4 Falten)
        D              Schema D   (2 Falten)
        B+D combined   Schema pooled_BD (2 Falten). 'pooled' bleibt fuer
                       A+B+C+D reserviert
    Der Strom enthaelt je Schema und Falte die Runs des Trainings und des
    Tests (Spalte rolle); die Regeltabelle wird spaeter aus den
    Trainingsruns gelernt, bewertet werden die Testruns.

JE KANDIDAT
    kandidat_ns      Beginn des abweichenden Blocks (Systemzeit des Pi, eth0)
    nutzlast_vom     Nutzlast vom Controller in diesem Block, in Byte
    entscheidbar_ns  letztes Paket des Blocks plus die Blockpause des Dienstes aus dem
                     Bezug: fruehestens dann weiss ein Beobachter, dass der
                     Block zu Ende ist. Grundlage der Latenz
    folge            die Folge der Blockklassen der Verbindung (Beschreibung
                     aus dem Kern)
    sonderintervall  Art des Sonderintervalls, in dem der Kandidat liegt
                     (leer = keines). Nur Kennzeichnung fuer die Auswertung
                     'mit und ohne Sonderintervalle'; kein Ausschluss

SELBSTTEST: Mit dem Bezug aller Baselines muss der Strom die Kandidaten der
Analyse wiedergeben (baseline_ und events_kandidaten_zeitpunkte.csv,
Generator lp_zyklus). Sonst Abbruch.

AUSGABE unter pipeline_output/problem_b/a3/
    kandidaten_roh.csv   der Strom, ohne Referenz
    kandidaten_runs.csv  je Schema, Falte und Run: Dauer, Kandidaten
Die Schritte des Kerns schreiben ihre Tabellen nach a3/arbeit/.

E-W-B-GEN und E-COMBI werden nicht geladen.
"""

from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import OUTPUT_ROOT

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "NEW_analysis_captures"))
import analyse_kern as kern

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "features"))
from build_windows import AUSGESCHLOSSEN

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "models"))
import fold_bezug as fb
from build_folds import FOLDS_CSV

A3_DIR = OUTPUT_ROOT / "problem_b" / "a3"
ARBEIT_DIR = A3_DIR / "arbeit"
KANDIDATEN_CSV = A3_DIR / "kandidaten_roh.csv"
RUNS_CSV = A3_DIR / "kandidaten_runs.csv"
ANALYSE = OUTPUT_ROOT / "analysis_new"

GENERATOR = "lp_zyklus"
DIENST = "tcp_8444"
# Schema der Falten -> Name der Auswertung
AUSWERTUNG = {"B": "B", "D": "D", "pooled_BD": "B+D combined"}
SPALTEN = ["auswertung", "schema", "falte", "rolle", "condition", "run", "konfiguration",
           "aufnahmeart", "kandidat_id", "kandidat_ns", "t_rel_s", "nutzlast_vom",
           "entscheidbar_ns", "folge", "sonderintervall"]


def still(funktion, *argumente):
    with contextlib.redirect_stdout(io.StringIO()):
        return funktion(*argumente)


def kandidaten_der_aufnahmen(aufnahmen: list, blockpause_s: float) -> pd.DataFrame:
    """Die lp_zyklus-Kandidaten, wie der Kern sie nach wende_an an den
    Aufnahmen hinterlegt hat, mit Nutzlast und Blockende."""
    teile = []
    for a in aufnahmen:
        k = a.kandidaten[a.kandidaten["generator"] == GENERATOR]
        if not len(k):
            continue
        bl = (a.bloecke[a.bloecke["dienst"] == DIENST].drop_duplicates("von_ns")
              .set_index("von_ns"))
        von = k["von_ns"].astype("int64").to_numpy()
        teile.append(pd.DataFrame({
            "condition": a.condition, "run": a.run, "konfiguration": a.konfiguration,
            "aufnahmeart": "baseline" if a.rolle != "ereignis" else "ereignis",
            "kandidat_ns": von,
            "t_rel_s": ((von - a.valid_from_ns) / 1e9).round(3),
            "nutzlast_vom": bl.loc[von, "nutzlast_vom_controller"].astype(int).to_numpy(),
            "entscheidbar_ns": (bl.loc[von, "bis_ns"].astype("int64").to_numpy()
                                + int(round(blockpause_s * 1e9))),
            "folge": k["beschreibung"].to_numpy(),
            "sonderintervall": k["sonderintervall"].fillna("").to_numpy()}))
    if not teile:
        return pd.DataFrame(columns=SPALTEN[4:])
    return pd.concat(teile, ignore_index=True).sort_values(
        ["condition", "run", "kandidat_ns"], ignore_index=True)


def main() -> None:
    ARBEIT_DIR.mkdir(parents=True, exist_ok=True)
    kern.setze_ausgabe(ARBEIT_DIR, "a3_")
    baselines, ereignisse = still(fb.lade_aufnahmen)
    alle = baselines + ereignisse
    if {a.condition for a in alle} & set(AUSGESCHLOSSEN):
        raise ValueError("Ausgeschlossene Aufnahme geladen")
    # Sicht A3: Aufnahmen mit Verkehr auf tcp_8444
    mit_a3 = [a for a in alle if (a.eth["dienst"] == DIENST).any()]
    dauer_h = {(a.condition, a.run): a.dauer_s / 3600 for a in mit_a3}
    print(f"A3-Kandidatenstrom: {len(mit_a3)} Aufnahmen mit Sicht A3 "
          f"({sum(a.rolle == 'ereignis' for a in mit_a3)} Ereignisruns, "
          f"{sum(a.rolle != 'ereignis' for a in mit_a3)} Baselines)")

    # --- Selbsttest: Bezug aller Baselines = Kandidaten der Analyse ---
    pfad = fb.BEZUG_DIR / "alle_baselines.json"
    bezug = json.loads(pfad.read_text(encoding="utf-8"))
    still(fb.wende_an, pfad, mit_a3)
    k = kandidaten_der_aufnahmen(mit_a3, bezug["blockpause_s"][DIENST])
    soll = pd.concat([pd.DataFrame(kern.lies_tabelle(ANALYSE / ordner / f"{ordner}_{datei}"))
                      for ordner, datei in (("baseline", "kandidaten_zeitpunkte.csv"),
                                            ("events", "kandidaten_zeitpunkte.csv"))],
                     ignore_index=True)
    soll = soll[soll["generator"] == GENERATOR]
    a = sorted(zip(k["condition"], k["run"], k["kandidat_ns"].astype(int)))
    b = sorted(zip(soll["condition"], soll["run"], soll["von_ns"].astype(int)))
    if a != b:
        raise ValueError(f"Selbsttest: Strom mit dem Bezug aller Baselines ({len(a)} Kandidaten) "
                         f"weicht von den Kandidaten der Analyse ({len(b)}) ab")
    print(f"Selbsttest bestanden: mit dem Bezug aller Baselines {len(a)} Kandidaten, "
          f"dieselben wie in der Analyse")

    folds = pd.DataFrame(kern.lies_tabelle(FOLDS_CSV))
    folds["falte"] = folds["falte"].astype(int)
    zuordnung = pd.DataFrame(kern.lies_tabelle(fb.ZUORDNUNG_CSV))
    zuordnung["falte"] = zuordnung["falte"].astype(int)
    nach_run = {(a.condition, a.run): a for a in mit_a3}
    je_kennung: dict[str, pd.DataFrame] = {}
    teile, runs = [], []
    for schema, name in AUSWERTUNG.items():
        for z in zuordnung[zuordnung["schema"] == schema].itertuples():
            if z.kennung not in je_kennung:
                pfad = fb.BEZUG_DIR / z.bezug
                bezug = json.loads(pfad.read_text(encoding="utf-8"))
                still(fb.wende_an, pfad, mit_a3)
                je_kennung[z.kennung] = kandidaten_der_aufnahmen(
                    mit_a3, bezug["blockpause_s"][DIENST])
            k = je_kennung[z.kennung]
            f = folds[(folds["schema"] == schema) & (folds["falte"] == z.falte)
                      & folds["rolle"].isin(["train", "test"])]
            for r in f.itertuples():
                key = (r.condition, r.run)
                if key not in nach_run:
                    raise ValueError(f"{schema} Falte {z.falte}: {key} ohne Sicht A3")
                g = k[(k["condition"] == r.condition) & (k["run"] == r.run)].copy()
                g.insert(0, "rolle", r.rolle)
                g.insert(0, "falte", z.falte)
                g.insert(0, "schema", schema)
                g.insert(0, "auswertung", name)
                teile.append(g)
                a = nach_run[key]
                runs.append({"auswertung": name, "schema": schema, "falte": z.falte,
                             "rolle": r.rolle, "condition": r.condition, "run": r.run,
                             "konfiguration": a.konfiguration,
                             "aufnahmeart": "baseline" if a.rolle != "ereignis" else "ereignis",
                             "dauer_s": round(a.dauer_s, 3), "kennung_bezug": z.kennung,
                             "kandidaten": len(g),
                             "kandidaten_ohne_sonderintervall": int(
                                 (g["sonderintervall"] == "").sum()),
                             "dauer_ohne_sonderintervalle_s": round(a.dauer_s - sum(
                                 (bis - von) / 1e9 for von, bis in kern.vereinige(
                                     [(i["von_ns"], i["bis_ns"]) for i in a.sonderintervalle])),
                                 3)})
            print(f"   {name:<13} Falte {z.falte}   Bezug {z.kennung}", flush=True)
    strom = pd.concat(teile, ignore_index=True)
    strom.insert(8, "kandidat_id", [
        f"{c}_{r}_a3_{i:04d}" for c, r, i in zip(
            strom["condition"], strom["run"],
            strom.groupby(["auswertung", "falte", "condition", "run"]).cumcount() + 1)])
    strom[SPALTEN].to_csv(KANDIDATEN_CSV, index=False, lineterminator="\n")
    pd.DataFrame(runs).to_csv(RUNS_CSV, index=False, lineterminator="\n")
    shutil.rmtree(ARBEIT_DIR, ignore_errors=True)

    test = strom[strom["rolle"] == "test"]
    print(f"\n{len(strom)} Zeilen ({len(test)} in Testruns), {len(je_kennung)} verschiedene "
          f"Bezuege")
    print("Kandidaten in den Testruns je Auswertung und Aufnahmeart:")
    print(pd.crosstab(test["auswertung"], test["aufnahmeart"]).to_string()
          .replace("\n", "\n   ").join(["   ", ""]))
    # dieselben Kandidaten unter jedem Bezug?
    je_run = (strom.groupby(["condition", "run", "schema", "falte"])["kandidat_ns"]
              .apply(lambda x: tuple(sorted(x))).reset_index())
    verschieden = je_run.groupby(["condition", "run"])["kandidat_ns"].nunique()
    print(f"Runs, deren Kandidaten vom Bezug der Falte abhaengen: "
          f"{int((verschieden > 1).sum())} von {len(verschieden)}")
    print(f"\n   {KANDIDATEN_CSV}\n   {RUNS_CSV}")


if __name__ == "__main__":
    main()
