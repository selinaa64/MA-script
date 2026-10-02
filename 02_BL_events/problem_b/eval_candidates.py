#!/usr/bin/env python3
"""Problem B, Stufe 1b: den fertigen Kandidatenstrom gegen die Referenz pruefen.

Der Kandidatenstrom (build_candidates.py) entsteht ohne jede Referenz. Dieser
Schritt haengt die Referenz NACHTRAEGLICH an, ausschliesslich zum Bewerten:
er erzeugt, verschiebt und loescht keinen Kandidaten. Geprueft wird das am
Ende (dieselben Kandidaten, dieselbe Reihenfolge).

REFERENZ
    Die Ankertabelle der Ereignisanalyse (events_anker.csv): je
    Referenzmeldung der Zigbee-Frame, die Klasse, die Rolle (Zielereignis,
    induzierte Folge, Rueckstellung) und das zugehoerige Primaerereignis. Ein
    Kandidat gehoert zu einer Referenzmeldung, wenn er genau deren Frame ist
    (gleicher Run, gleiche Zeit in ns).

    gt_typ je Kandidat:
        ziel:<klasse>          Frame eines Zielereignisses (window_open,
                               window_close, motion, shock)
        ziel_unsicher:<klasse> ebenso, aber die Referenz kennzeichnet den
                               Zeitpunkt als unsicher (vor dem Frame fehlt
                               ein Frame des Geraets); der Frame kann auch
                               eine Folge sein
        folge_induziert        Erschuetterung, die eine Fensterbewegung
                               ausloest
        folge_restore          Rueckstellung einer Erschuetterung
        folge_motion_2         ohne Referenzmeldung, hoechstens NACH_NS nach
                               einem Bewegungs-Zielkandidaten desselben
                               Knotens: der zweite Bewegungsaustausch
        bericht_2h             ohne Referenzmeldung, in einer Baseline
        ohne_referenz          ohne Referenzmeldung, in einer Ereignisaufnahme
    Teilen sich zwei Referenzmeldungen einen Frame, zaehlt das Zielereignis.

    gt_primaer_id: das Zielereignis, zu dem der Kandidat gehoert (er selbst
    oder das Primaerereignis seiner Folge).

AUSWERTUNG AUF KANDIDATENEBENE (noch ohne Modell, ohne Deduplizierung)
    1  Kandidaten je Typ, Aufnahmeart und Konfiguration
    2  Kandidaten-Abdeckung: Zielereignisse der Referenz mit einem Kandidaten
       am zugeordneten Referenzanker, getrennt nach anchor_status (ok |
       zeit_unsicher). Das ist keine Erkennungsrate: der Referenzanker ist
       selbst ein Funkframe, und bei zeit_unsicher ist nicht gesichert, dass
       er der Frame des Ereignisses ist
    3  Zeit zwischen Referenz und Kandidat. Eine vom Funk unabhaengige
       Referenzzeit gibt es nur mit lokalem Client (Zustellzeit der API, B
       und D); in A und C ist die Referenz der Frame selbst
    4  Kandidaten je Zielereignis
    5  Kandidaten ohne Zielereignis, darunter der 2-h-Bericht
    6  D2: Abstand jedes Kandidaten zum vorigen Kandidaten desselben
       Knotens, je Typ, und die Pruefung der Regel R1 (Root /
       immediate_followup, Spalte r1_rolle aus build_candidates.py) gegen die
       Referenz. R1 ist keine Zuordnung zu einem Elternereignis; dass sie
       auch eine Rueckstellung markiert, ist deshalb kein Fehler.
       Eine zeitbasierte Regel fuer die Rueckstellung ('30 s nach einem
       Kandidaten') ist NICHT uebernommen (entschieden 02.10.2026): sie
       verwechselt Rueckstellungen mit dem Versuchsraster. Die Spalte
       kandidat_30s_davor bleibt als Messung fuer die spaetere Analyse.

AUSGABE
    problem_b/kandidaten_gt.csv        Strom mit den Spalten gt_* und den
                                       Abstaenden; die Spalten gt_* sind
                                       Bewertung, nie Eingabe
    problem_b/kandidaten_recall.csv    je Zielereignis: Kandidat ja/nein,
                                       Zahl der Kandidaten, Zeitdifferenz
    problem_b/kandidaten_d2.csv        Abstaende je Typ (Quantile)
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import OUTPUT_ROOT

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "NEW_analysis_captures"))
from analyse_kern import lies_tabelle, schreibe_csv

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "features"))
from build_windows import AUSGESCHLOSSEN, NACH_NS, ZIELKLASSE

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_candidates import AUS_DIR, KANDIDATEN_CSV

ANKER_CSV = OUTPUT_ROOT / "analysis_new" / "events" / "events_anker.csv"
GT_CSV = AUS_DIR / "kandidaten_gt.csv"
RECALL_CSV = AUS_DIR / "kandidaten_recall.csv"
D2_CSV = AUS_DIR / "kandidaten_d2.csv"

# Nur fuer die Analyse zu D2: Toleranz, mit der '30 s nach einem frueheren
# Kandidaten' geprueft wird. Gemessen (Ereignisanalyse N): Rueckstellung
# 30,000 bis 30,020 s nach dem Beginn.
RESTORE_S = 30.0
RESTORE_TOLERANZ_S = 0.1


def main() -> None:
    def drucke(t: pd.DataFrame | pd.Series) -> None:
        print(t.to_string(na_rep="-").replace("\n", "\n   ").join(["   ", ""]))

    k = pd.read_csv(KANDIDATEN_CSV)
    roh = k.copy()
    if set(k["condition"]) & set(AUSGESCHLOSSEN):
        raise ValueError("Ausgeschlossene Aufnahme im Kandidatenstrom")
    anker = pd.DataFrame(lies_tabelle(ANKER_CSV))
    if set(anker["condition"]) & set(AUSGESCHLOSSEN):
        raise ValueError("Ausgeschlossene Aufnahme in der Ankertabelle")
    anker["ist_ziel"] = (anker["ereignisart"] == "primaer") & anker["event_class"].isin(
        ZIELKLASSE)
    mit = anker[anker["anker_ns"] != ""].assign(
        anker_ns=lambda x: x["anker_ns"].astype("int64"))

    # --- Referenz anhaengen: genau der Frame ---
    je_frame: dict[tuple[str, str, int], list] = {}
    for a in mit.itertuples(index=False):
        je_frame.setdefault((a.condition, a.run, a.anker_ns), []).append(a)
    typ, primaer, ids, status = [], [], [], []
    for c in k.itertuples(index=False):
        refs = je_frame.get((c.condition, c.run, c.kandidat_ns), [])
        ziele = [a for a in refs if a.ist_ziel]
        if ziele:
            sicher = [a for a in ziele if a.anchor_status == "ok"]
            a = (sicher or ziele)[0]
            typ.append(("ziel:" if sicher else "ziel_unsicher:") + ZIELKLASSE[a.event_class])
            primaer.append(a.event_id)
        elif refs:
            a = refs[0]
            typ.append(a.ereignisart)
            primaer.append(a.primaer_event_id)
        else:
            typ.append("bericht_2h" if c.aufnahmeart == "baseline" else "ohne_referenz")
            primaer.append("")
        ids.append("|".join(a.event_id for a in refs))
        status.append("|".join(sorted({a.anchor_status for a in refs})))
    k["gt_typ"], k["gt_primaer_id"], k["gt_event_ids"], k["gt_status"] = typ, primaer, ids, status

    # --- Abstaende im Strom (beobachtbar) und zweiter Bewegungsaustausch ---
    k["dt_voriger_s"] = (k.groupby(["condition", "run", "knoten_im_run"])["kandidat_ns"]
                         .diff() / 1e9)
    for (cond, run, knoten), g in k.groupby(["condition", "run", "knoten_im_run"]):
        zeiten = g["kandidat_ns"].to_numpy()
        typen = g["gt_typ"].to_numpy()
        for i, idx in enumerate(g.index):
            if typen[i] != "ohne_referenz":
                continue
            davor = [j for j in range(i) if typen[j] in ("ziel:motion", "ziel_unsicher:motion")
                     and 0 < zeiten[i] - zeiten[j] <= NACH_NS]
            if davor:
                k.at[idx, "gt_typ"] = "folge_motion_2"
                k.at[idx, "gt_primaer_id"] = g["gt_primaer_id"].iloc[davor[-1]]
        # gibt es einen frueheren Kandidaten desselben Knotens 30,0 s davor?
        for i, idx in enumerate(g.index):
            d = (zeiten[i] - zeiten[:i]) / 1e9
            k.at[idx, "kandidat_30s_davor"] = bool(
                (np.abs(d - RESTORE_S) <= RESTORE_TOLERANZ_S).any())
    k["gt_klasse"] = k["gt_typ"].str.replace("ziel_unsicher:", "ziel:").str.removeprefix("ziel:")

    # --- nichts erzeugt, verschoben oder geloescht ---
    if not k[roh.columns].equals(roh):
        raise ValueError("Der Kandidatenstrom wurde beim Bewerten veraendert")
    schreibe_csv(GT_CSV, k.to_dict("records"))

    print(f"Kandidatenstrom gegen die Referenz: {len(k)} Kandidaten, "
          f"{int(anker['ist_ziel'].sum())} Zielereignisse der Referenz")

    # --- 1. Kandidaten je Typ ---
    print("\n1. Kandidaten je Typ und Konfiguration")
    drucke(pd.crosstab([k["aufnahmeart"], k["gt_typ"]], k["konfiguration"], margins=True,
                       margins_name="gesamt"))

    # --- 2. bis 4. je Zielereignis ---
    ziel = anker[anker["ist_ziel"]].copy()
    kand_zeit = {(c.condition, c.run): g["kandidat_ns"].to_numpy()
                 for (c, g) in [((type("x", (), {"condition": a, "run": b})), g)
                                for (a, b), g in k.groupby(["condition", "run"])]}
    je_primaer = k[k["gt_primaer_id"] != ""].groupby("gt_primaer_id")
    n_kand = je_primaer.size()
    typen_je = je_primaer["gt_typ"].agg(lambda x: " + ".join(
        t.split(":")[0].replace("ziel_unsicher", "ziel") for t in x))
    zeilen = []
    for z in ziel.itertuples(index=False):
        hat_frame = z.anker_ns != ""
        ist_kandidat = hat_frame and ((z.condition, z.run, int(z.anker_ns)) in je_frame
                                      and int(z.anker_ns) in set(
                                          k.loc[(k["condition"] == z.condition)
                                                & (k["run"] == z.run), "kandidat_ns"]))
        zeile = {"condition": z.condition, "run": z.run, "konfiguration": z.konfiguration,
                 "event_id": z.event_id, "klasse": ZIELKLASSE[z.event_class],
                 "anchor_status": z.anchor_status, "kandidat_am_frame": bool(ist_kandidat),
                 "kandidaten_zum_ereignis": int(n_kand.get(z.event_id, 0)),
                 "kandidaten_typen": typen_je.get(z.event_id, ""),
                 "kandidat_minus_api_s": "", "naechster_kandidat_minus_api_s": ""}
        if z.api_ns != "":
            api = int(z.api_ns)
            if hat_frame:
                zeile["kandidat_minus_api_s"] = round((int(z.anker_ns) - api) / 1e9, 4)
            alle = k.loc[(k["condition"] == z.condition) & (k["run"] == z.run),
                         "kandidat_ns"].to_numpy()
            zeile["naechster_kandidat_minus_api_s"] = round(
                float(alle[np.abs(alle - api).argmin()] - api) / 1e9, 4)
        zeilen.append(zeile)
    r = pd.DataFrame(zeilen)
    schreibe_csv(RECALL_CSV, zeilen)

    print("\n2. Kandidaten-Abdeckung: Zielereignisse der Referenz mit Kandidat am "
          "zugeordneten Referenzanker")
    ok = r[r["anchor_status"] == "ok"]
    print(f"   {int(r['kandidat_am_frame'].sum())}/{len(r)} Zielereignisse haben einen "
          f"Kandidaten am Referenzanker; davon {int(ok['kandidat_am_frame'].sum())}/{len(ok)} "
          f"mit anchor_status = ok und "
          f"{int(r.loc[r['anchor_status'] != 'ok', 'kandidat_am_frame'].sum())}/"
          f"{int((r['anchor_status'] != 'ok').sum())} mit zeit_unsicher (separat unten)")
    tab = r.groupby("klasse").agg(
        zielereignisse=("event_id", "size"),
        mit_kandidat=("kandidat_am_frame", "sum"),
        anker_ok=("anchor_status", lambda x: int((x == "ok").sum())),
        zeit_unsicher=("anchor_status", lambda x: int((x == "zeit_unsicher").sum())))
    drucke(tab)
    drucke(pd.crosstab(r["klasse"], r["konfiguration"], values=r["kandidat_am_frame"],
                       aggfunc=lambda x: f"{int(x.sum())}/{len(x)}"))
    unsicher = r[r["anchor_status"] != "ok"]
    print("   Zielereignisse mit unsicherem Anker (der Kandidat ist der Frame der Referenz, "
          "nicht sicher der des Ereignisses):")
    drucke(unsicher[["condition", "run", "klasse", "kandidat_minus_api_s"]]
           .set_index(["condition", "run"]))

    print("\n3. Kandidat minus Zustellzeit der API in s (nur B und D; negativ = der "
          "Funkframe liegt vor der Zustellung)")
    api = r[r["kandidat_minus_api_s"] != ""].assign(
        d=lambda x: x["kandidat_minus_api_s"].astype(float))
    drucke(api.groupby("klasse")["d"].agg(["size", "min", "median", "max"]).round(3))
    sicher = api[api["anchor_status"] == "ok"]["d"]
    print(f"   Anker ok (n = {len(sicher)}): Median {sicher.median():.3f} s, Spanne "
          f"{sicher.min():.3f} bis {sicher.max():.3f} s")

    print("\n4. Kandidaten je Zielereignis (eigener Frame, induzierte Erschuetterung, "
          "Rueckstellung, zweiter Bewegungsaustausch)")
    drucke(pd.crosstab(r["klasse"], r["kandidaten_zum_ereignis"]))
    drucke(pd.crosstab(r["klasse"], r["kandidaten_typen"]))

    # --- 5. ohne Zielereignis ---
    print("\n5. Kandidaten, die kein Zielereignis sind")
    rest = k[~k["gt_typ"].str.startswith("ziel")]
    drucke(pd.crosstab(rest["gt_typ"], rest["konfiguration"], margins=True,
                       margins_name="gesamt"))
    b = k[k["gt_typ"] == "bericht_2h"]
    print(f"   2-h-Bericht: {len(b)} Kandidaten in "
          f"{b.groupby(['condition', 'run']).ngroups} Baselines; Abstand zum vorigen Bericht "
          f"desselben Knotens {b['dt_voriger_s'].min():.1f} bis {b['dt_voriger_s'].max():.1f} s")
    ohne = k[k["gt_typ"] == "ohne_referenz"]
    drucke(ohne[["condition", "run", "t_rel_s", "knoten_im_run", "dt_voriger_s",
                 "kandidat_30s_davor", "n_k2c_52", "n_k2c_51"]].set_index(["condition", "run"]))

    # --- 6. D2 ---
    print("\n6. Grundlage fuer D2: Abstand zum vorigen Kandidaten desselben Knotens in s")
    q = k.groupby("gt_typ")["dt_voriger_s"].agg(
        n="size", ohne_vorgaenger=lambda x: int(x.isna().sum()), min="min",
        q05=lambda x: x.quantile(0.05), median="median", q95=lambda x: x.quantile(0.95),
        max="max").round(3)
    schreibe_csv(D2_CSV, q.reset_index().to_dict("records"))
    drucke(q)
    print("   Kandidat mit einem frueheren Kandidaten desselben Knotens "
          f"{RESTORE_S:.0f} s (+-{RESTORE_TOLERANZ_S} s) davor, je Typ")
    drucke(pd.crosstab(k["gt_typ"], k["kandidat_30s_davor"]))

    # --- R1 gegen die Referenz ---
    print("\n   Regel R1 (Root / immediate_followup, aus kandidat_ns und knoten_im_run) "
          "gegen die Referenz")
    drucke(pd.crosstab(k["gt_typ"], k["r1_rolle"], margins=True, margins_name="gesamt"))
    folge = k[k["r1_rolle"] == "immediate_followup"]
    ziele_markiert = int(folge["gt_typ"].str.startswith("ziel").sum())
    print(f"   R1 markiert {len(folge)} Kandidaten: "
          f"{folge['gt_typ'].value_counts().to_dict()}; Zielereignisse darunter: "
          f"{ziele_markiert}. Es bleiben {int((k['r1_rolle'] == 'root').sum())} "
          f"Root-Kandidaten.")
    if ziele_markiert:
        raise ValueError("R1 markiert ein Zielereignis als immediate_followup")
    print(f"\n   {AUS_DIR}")


if __name__ == "__main__":
    main()
