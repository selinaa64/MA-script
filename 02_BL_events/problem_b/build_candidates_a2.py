#!/usr/bin/env python3
"""Problem B, Sicht A2: Blockstrom im Cloud-Verkehr (tcp_443), ohne Referenz.

Dieser Schritt erzeugt je Run die Bloecke der Grundmenge mit ihren
Historienmerkmalen und den Kennzeichen der Generatoren G1 und G2 - OHNE jede
Referenz: keine Labels, keine API-Meldungen, keine Ankertabelle, kein
Zigbee. G3 braucht ein Training und entsteht deshalb erst in eval_a2.py.

GRUNDMENGE, HISTORIE, G2: siehe regeln_a2.py.

G1 (unveraendert der Generator cloud_block aus kr_kandidatenrate im Kern)
    Block der Grundmenge, dessen robuste Klasse nicht auf der Bezugsliste
    steht. Die Kandidaten werden nicht nachgebildet, sondern aus dem Kern
    uebernommen (Aufnahme.kandidaten) und den Bloecken zugeordnet.

BEZUG JE FALTE
    Blockpause, robuste Klassen und Bezugsliste legt der an Baselines gelernte
    Bezug fest. Verwendet werden die vorhandenen Bezuege der Falten
    (fold_bezug.py, unveraendert); es wird nichts neu gelernt.

SICHTEN
    A, B, C, D     Schema gleichen Namens
    pooled         Schema pooled (A+B+C+D)
    C+D combined   die Falten des Schemas pooled, nur die Runs der
                   Konfigurationen C und D. 'pooled' bleibt fuer A+B+C+D
                   reserviert; ein eigenes Faltenschema fuer C+D gibt es nicht
    G2 und G3 werden nur fuer C, D und 'C+D combined' ausgewertet. Der Strom
    enthaelt deshalb fuer Runs in C und D die ganze Grundmenge, fuer Runs in
    A und B nur die G1-Kandidaten.

JE BLOCK
    verbindung_im_run  laufende Nummer der Verbindung im Run (keine Adresse,
                       kein Port, keine Nummer aus dem Mitschnitt)
    lage               Stelle des Blocks in seiner Verbindung (0 = erster)
    kandidat_ns        Beginn des Blocks (Systemzeit des Pi, eth0)
    entscheidbar_ns    letztes Paket des Blocks plus die Blockpause aus dem
                       Bezug: fruehestens dann steht der Block mit seiner
                       Nutzlast fest
    sonderintervall    Art des Sonderintervalls am Blockbeginn (leer =
                       keines); nur Kennzeichnung, kein Ausschluss

SELBSTTEST: Mit dem Bezug aller Baselines muessen die G1-Kandidaten die der
Analyse sein (baseline_ und events_kandidaten_zeitpunkte.csv, Generator
cloud_block). Sonst Abbruch.

AUSGABE unter pipeline_output/problem_b/a2/
    bloecke_roh.csv   der Strom, ohne Referenz
    bloecke_runs.csv  je Sicht, Falte und Run: Dauer, Bloecke, Kandidaten

E-W-B-GEN und E-COMBI werden nicht geladen.
"""

from __future__ import annotations

import collections
import contextlib
import io
import json
import shutil
import sys
from pathlib import Path

import numpy as np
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
from regeln_a2 import G3_MERKMALE, verbindungsmerkmale

A2_DIR = OUTPUT_ROOT / "problem_b" / "a2"
ARBEIT_DIR = A2_DIR / "arbeit"
BLOECKE_CSV = A2_DIR / "bloecke_roh.csv"
RUNS_CSV = A2_DIR / "bloecke_runs.csv"
ANALYSE = OUTPUT_ROOT / "analysis_new"

GENERATOR = "cloud_block"
DIENST = "tcp_443"
# Sicht -> (Faltenschema, Konfigurationen der Runs oder None fuer alle des Schemas)
SICHTEN = {"A": ("A", None), "B": ("B", None), "C": ("C", None), "D": ("D", None),
           "pooled": ("pooled", None), "C+D combined": ("pooled", ("C", "D"))}
G23_KONFIGURATIONEN = ("C", "D")          # G2 und G3 nur mit verbundener App
G23_SICHTEN = ("C", "D", "C+D combined")
SPALTEN = (["sicht", "schema", "falte", "rolle", "condition", "run", "konfiguration",
            "aufnahmeart", "block_id", "verbindung_im_run", "lage", "kandidat_ns", "t_rel_s",
            "entscheidbar_ns", "klasse_robust", "pakete", "nutzlast_vom", "nutzlast_zum",
            "dauer_s", "tls23_bytes", "abstand_s", "n_hist", "berechtigt"] + G3_MERKMALE
           + ["g1", "g2", "sonderintervall"])


def still(funktion, *argumente):
    with contextlib.redirect_stdout(io.StringIO()):
        return funktion(*argumente)


def grundmenge(bloecke: pd.DataFrame) -> pd.DataFrame:
    """Die Blockgrundmenge einer Aufnahme, in zeitlicher Folge."""
    bl = bloecke
    g = bl[(bl["dienst"] == DIENST) & ~bl["takt_verbindung"] & ~bl["angeschnitten"]
           & ~bl["nur_wiederholung"]
           & ((bl["nutzlast_vom_controller"] + bl["nutzlast_zum_controller"]) > 0)]
    return g.sort_values(["von_ns", "verbindung"], kind="stable").reset_index(drop=True)


def bloecke_der_aufnahmen(aufnahmen: list, blockpause_s: float) -> pd.DataFrame:
    """Grundmenge mit Historie, G1 (aus dem Kern uebernommen) und G2 fuer
    jede Aufnahme, wie der Kern sie nach wende_an hinterlegt hat."""
    teile = []
    for a in aufnahmen:
        g = grundmenge(a.bloecke)
        k = a.kandidaten[a.kandidaten["generator"] == GENERATOR]
        if not len(g):
            if len(k):
                raise ValueError(f"{a.name}: G1-Kandidaten ohne Grundmenge")
            continue
        # --- G1: die Kandidaten des Kerns den Bloecken zuordnen ---
        offen = collections.Counter(zip(k["von_ns"].astype("int64"), k["beschreibung"]))
        g1 = np.zeros(len(g), dtype=bool)
        for i, schluessel in enumerate(zip(g["von_ns"].astype("int64"), g["klasse_robust"])):
            if offen[schluessel] > 0:
                offen[schluessel] -= 1
                g1[i] = True
        if g1.sum() != len(k):
            raise ValueError(f"{a.name}: {len(k)} G1-Kandidaten des Kerns, aber {int(g1.sum())} "
                             f"in der Grundmenge gefunden")
        # --- Historie je Verbindung ---
        t = pd.DataFrame({
            "condition": a.condition, "run": a.run, "konfiguration": a.konfiguration,
            "aufnahmeart": "baseline" if a.rolle != "ereignis" else "ereignis",
            "verbindung_im_run": pd.factorize(g["verbindung"])[0] + 1,
            "lage": g.groupby("verbindung", sort=False).cumcount().to_numpy(),
            "kandidat_ns": g["von_ns"].astype("int64").to_numpy(),
            "t_rel_s": ((g["von_ns"].astype("int64") - a.valid_from_ns) / 1e9).round(3),
            "entscheidbar_ns": (g["bis_ns"].astype("int64").to_numpy()
                                + int(round(blockpause_s * 1e9))),
            "klasse_robust": g["klasse_robust"].to_numpy(),
            "pakete": g["pakete"].astype(int).to_numpy(),
            "nutzlast_vom": g["nutzlast_vom_controller"].astype(int).to_numpy(),
            "nutzlast_zum": g["nutzlast_zum_controller"].astype(int).to_numpy(),
            "dauer_s": ((g["bis_ns"].astype("int64") - g["von_ns"].astype("int64")) / 1e9)
            .round(6).to_numpy(),
            "tls23_bytes": g["tls23_bytes"].astype(int).to_numpy(),
            "g1": g1})
        merkmale = []
        for _, v in t.groupby("verbindung_im_run", sort=False):
            m = verbindungsmerkmale(v["kandidat_ns"].to_numpy(), {
                s: v[s].to_numpy() for s in ("nutzlast_vom", "nutzlast_zum", "pakete",
                                             "dauer_s", "tls23_bytes")})
            merkmale.append(pd.DataFrame(m, index=v.index))
        t = t.join(pd.concat(merkmale))
        sonder = [(i["art"], i["von_ns"], i["bis_ns"]) for i in a.sonderintervalle]
        t["sonderintervall"] = ["|".join(sorted({art for art, von, bis in sonder
                                                 if von <= ns <= bis}))
                                for ns in t["kandidat_ns"]]
        # A und B: nur die G1-Kandidaten (G2 und G3 gibt es dort nicht)
        teile.append(t if a.konfiguration in G23_KONFIGURATIONEN else t[t["g1"]])
    if not teile:
        return pd.DataFrame(columns=SPALTEN[4:])
    aus = pd.concat(teile, ignore_index=True)
    for s in ["abstand_s"] + G3_MERKMALE:
        aus[s] = aus[s].round(6)
    return aus.sort_values(["condition", "run", "kandidat_ns", "verbindung_im_run"],
                           ignore_index=True)


def main() -> None:
    ARBEIT_DIR.mkdir(parents=True, exist_ok=True)
    kern.setze_ausgabe(ARBEIT_DIR, "a2_")
    baselines, ereignisse = still(fb.lade_aufnahmen)
    alle = baselines + ereignisse
    if {a.condition for a in alle} & set(AUSGESCHLOSSEN):
        raise ValueError("Ausgeschlossene Aufnahme geladen")
    nach_run = {(a.condition, a.run): a for a in alle}
    print(f"A2-Blockstrom: {len(alle)} Aufnahmen ({len(ereignisse)} Ereignisruns, "
          f"{len(baselines)} Baselines)")

    # --- Selbsttest: Bezug aller Baselines = G1-Kandidaten der Analyse ---
    pfad = fb.BEZUG_DIR / "alle_baselines.json"
    bezug = json.loads(pfad.read_text(encoding="utf-8"))
    still(fb.wende_an, pfad, alle)
    b = bloecke_der_aufnahmen(alle, bezug["blockpause_s"][DIENST])
    soll = pd.concat([pd.DataFrame(kern.lies_tabelle(ANALYSE / ordner / f"{ordner}_{datei}"))
                      for ordner, datei in (("baseline", "kandidaten_zeitpunkte.csv"),
                                            ("events", "kandidaten_zeitpunkte.csv"))],
                     ignore_index=True)
    soll = soll[soll["generator"] == GENERATOR]
    ist = b[b["g1"]]
    x = sorted(zip(ist["condition"], ist["run"], ist["kandidat_ns"].astype(int)))
    y = sorted(zip(soll["condition"], soll["run"], soll["von_ns"].astype(int)))
    if x != y:
        raise ValueError(f"Selbsttest: G1 mit dem Bezug aller Baselines ({len(x)} Kandidaten) "
                         f"weicht von den Kandidaten der Analyse ({len(y)}) ab")
    print(f"Selbsttest bestanden: mit dem Bezug aller Baselines {len(x)} G1-Kandidaten, "
          f"dieselben wie in der Analyse")

    folds = pd.DataFrame(kern.lies_tabelle(FOLDS_CSV))
    folds["falte"] = folds["falte"].astype(int)
    zuordnung = pd.DataFrame(kern.lies_tabelle(fb.ZUORDNUNG_CSV))
    zuordnung["falte"] = zuordnung["falte"].astype(int)
    je_kennung: dict[str, pd.DataFrame] = {}
    pause: dict[str, float] = {}
    teile, runs = [], []
    for sicht, (schema, konfigurationen) in SICHTEN.items():
        for z in zuordnung[zuordnung["schema"] == schema].itertuples():
            if z.kennung not in je_kennung:
                pfad = fb.BEZUG_DIR / z.bezug
                bezug = json.loads(pfad.read_text(encoding="utf-8"))
                still(fb.wende_an, pfad, alle)
                pause[z.kennung] = bezug["blockpause_s"][DIENST]
                je_kennung[z.kennung] = bloecke_der_aufnahmen(alle, pause[z.kennung])
            b = je_kennung[z.kennung]
            f = folds[(folds["schema"] == schema) & (folds["falte"] == z.falte)
                      & folds["rolle"].isin(["train", "test"])]
            for r in f.itertuples():
                a = nach_run[(r.condition, r.run)]
                if konfigurationen is not None and a.konfiguration not in konfigurationen:
                    continue
                g = b[(b["condition"] == r.condition) & (b["run"] == r.run)].copy()
                if sicht not in G23_SICHTEN:
                    g = g[g["g1"]]
                g.insert(0, "rolle", r.rolle)
                g.insert(0, "falte", z.falte)
                g.insert(0, "schema", schema)
                g.insert(0, "sicht", sicht)
                teile.append(g)
                runs.append({"sicht": sicht, "schema": schema, "falte": z.falte,
                             "rolle": r.rolle, "condition": r.condition, "run": r.run,
                             "konfiguration": a.konfiguration,
                             "aufnahmeart": "baseline" if a.rolle != "ereignis" else "ereignis",
                             "dauer_s": round(a.dauer_s, 3), "kennung_bezug": z.kennung,
                             "blockpause_s": round(pause[z.kennung], 6),
                             "bloecke": len(g), "berechtigt": int(g["berechtigt"].sum()),
                             "g1": int(g["g1"].sum()), "g2": int(g["g2"].sum()),
                             "dauer_ohne_sonderintervalle_s": round(a.dauer_s - sum(
                                 (bis - von) / 1e9 for von, bis in kern.vereinige(
                                     [(i["von_ns"], i["bis_ns"]) for i in a.sonderintervalle])),
                                 3)})
            print(f"   {sicht:<13} Falte {z.falte}   Bezug {z.kennung}   "
                  f"Blockpause {pause[z.kennung]:.3f} s", flush=True)
    strom = pd.concat(teile, ignore_index=True)
    strom.insert(8, "block_id", [
        f"{c}_{r}_a2_{i:05d}" for c, r, i in zip(
            strom["condition"], strom["run"],
            strom.groupby(["sicht", "falte", "condition", "run"]).cumcount() + 1)])
    strom[SPALTEN].to_csv(BLOECKE_CSV, index=False, lineterminator="\n")
    pd.DataFrame(runs).to_csv(RUNS_CSV, index=False, lineterminator="\n")
    shutil.rmtree(ARBEIT_DIR, ignore_errors=True)

    test = strom[strom["rolle"] == "test"]
    print(f"\n{len(strom)} Zeilen ({len(test)} in Testruns), {len(je_kennung)} verschiedene "
          f"Bezuege")
    print("Testruns je Sicht: Bloecke im Strom | berechtigt | G1 | G2")
    print(test.groupby("sicht")[["berechtigt", "g1", "g2"]].agg(["size", "sum"]).iloc[:, [0, 1, 3, 5]]
          .set_axis(["bloecke", "berechtigt", "g1", "g2"], axis=1).reindex(list(SICHTEN))
          .to_string().replace("\n", "\n   ").join(["   ", ""]))
    print(f"\n   {BLOECKE_CSV}\n   {RUNS_CSV}")


if __name__ == "__main__":
    main()
