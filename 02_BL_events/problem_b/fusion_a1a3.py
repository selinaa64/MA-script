#!/usr/bin/env python3
"""Problem B, Fusion A1+A3: zwei feste Varianten auf den A1-Roots.

Nimmt die EINGEFRORENEN Ausgaben von A1 und A3 und fuegt sie zusammen. Es
wird nichts neu gelernt, nichts neu klassifiziert und nichts an A1 oder A3
veraendert:

    A1   dedup/meldungen.csv   je Root die Vorhersage der logistischen
                               Regression (out of fold) und der Ausgang nach
                               B0 und nach B1_trigger
    A3   a3/alerts.csv         je Kandidat der Testruns Meldungsart, Rolle und
                               Alert der A3-Regel (out of fold)

Zuordnung und Varianten: regeln_fusion.py (strict, fallback). Beide werden
berichtet, keine wird ausgewaehlt.

AUSWERTUNGEN und welches A1-Schema dazu gehoert
    B              A1 Schema B        A3 'B'
    D              A1 Schema D        A3 'D'
    B+D combined   A1 Schema pooled   A3 'B+D combined', nur B- und D-Runs
    Faltenrein: jede A1-Vorhersage stammt aus einer Falte, in der der Run im
    Test liegt, und jede A3-Tabelle aus Trainingsruns ohne diesen Run. Bei
    'B+D combined' sind die Falten von A1 (pooled) und A3 (pooled_BD)
    verschieden geschnitten; beide kennen den bewerteten Run nicht.

LATENZ, kausal je Root
    A3 zugeordnet und klassifizierbar, restore oder Follow-up:
        Entscheidung, sobald der A3-Block abgeschlossen ist, fruehestens beim
        Root: max(entscheidbar_ns, Root)
    A3 unknown:
        strict    ebenso (dann steht 'kein Alert' fest)
        fallback  A1 muss entscheiden: Root + A1_ENTSCHEIDUNG_NS
    kein A3:
        strict    'kein A3' steht erst nach Root + Toleranz fest
        fallback  A1 muss entscheiden: Root + A1_ENTSCHEIDUNG_NS (laenger als
                  die Toleranz)
    A1_ENTSCHEIDUNG_NS ist die Wartezeit des eingefrorenen Trackers (Kontext
    4,5 s plus ACK-Frist, live_tracker.ENTSCHEIDUNG_NACH_NS).
    Wo ein A3-Block eingeht, ist das eine UNKORRIGIERTE Latenz ueber zwei
    Uhren (Root auf der Zeit des Sniffers, Block auf der Systemzeit des Pi).
    latenz.csv zeigt sie zusaetzlich mit den Driftvarianten V0 bis V3
    (docs/clock_drift_qc.md); an Zuordnung und Alerts aendert das nichts.

KENNZAHLEN (Roots mit unsicherem Anker in keiner zusammengefassten Kennzahl)
    Recall, Precision, F1 je Zielklasse und Macro-F1 der vier Zielklassen;
    Alerts, richtige Alerts; Fehlalarme = Alerts, die kein richtig
    gemeldetes Zielereignis sind (falsche Klasse am Ziel zaehlt mit);
    Alerts je Stunde auf den Baselines; Alerts je Zielereignis.
    Dieselben Kennzahlen fuer A1 allein (B0, B1_trigger) auf denselben
    Roots, damit der Vergleich dieselbe Grundmenge hat.

AUSGABE unter pipeline_output/problem_b/fusion_a1a3/
    roots.csv            jeder A1-Root je Auswertung: A1, A3, strict, fallback
    falltabelle.csv      A1-Klasse | B1_trigger | A3 | strict | fallback | Referenz
    klassen.csv          Recall, Precision, F1 je Klasse und Ausgang
    zusammenfassung.csv  je Auswertung und Ausgang
    fehlalarme.csv       Fehlalarme nach Herkunft
    wechsel.csv          Zielereignisse: A1 nach B1_trigger gegen strict/fallback
    latenz.csv           Latenz je Variante, mit Driftvarianten
    unsicher.csv         Roots mit unsicherem Anker
    zuordnung_qc.csv     je Auswertung: Wettbewerb um Kandidaten und der
                         Vergleich der gierigen mit der kausalen Zuordnung.
                         Weichen sie ab, bricht das Skript ab
    a3_ohne_root.csv     A3-Kandidaten, die keinem A1-Root zugeordnet sind

E-W-B-GEN, E-COMBI und die Live-Laeufe kommen in keiner Eingabe vor.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "NEW_analysis_captures"))
from analyse_kern import KOPPLUNG_TOLERANZ_S
from analyse_drift_sensitivitaet import lade_varianten, zu_systemzeit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "features"))
from build_windows import AUSGESCHLOSSEN, lade_runs

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_candidates import AUS_DIR
from build_candidates_a3 import A3_DIR
from live_tracker import ENTSCHEIDUNG_NACH_NS
from regeln_fusion import (KEIN_A3, UNKNOWN, VARIANTEN, a3_fall, ausgang, konkurrenz, paare,
                           paare_kausal)

FUSION_DIR = AUS_DIR / "fusion_a1a3"
MELDUNGEN_CSV = AUS_DIR / "dedup" / "meldungen.csv"
A3_ALERTS_CSV = A3_DIR / "alerts.csv"
A3_RUNS_CSV = A3_DIR / "kandidaten_runs.csv"

TOLERANZ_NS = int(KOPPLUNG_TOLERANZ_S * 1e9)
A1_ENTSCHEIDUNG_NS = ENTSCHEIDUNG_NACH_NS
A1_MODELL = "lr"
A1_SCHEMA = {"B": "B", "D": "D", "B+D combined": "pooled"}
ZIELKLASSEN = ("window_open", "window_close", "motion", "shock")
AUSGAENGE = ("A1_B0", "A1_B1_trigger", "strict", "fallback")
DRIFT_VARIANTEN = ("V0", "V1", "V2", "V3")


def kennwerte(m: pd.DataFrame, spalte: str) -> list[dict]:
    """Recall, Precision, F1 je Zielklasse fuer den Ausgang in spalte.
    m: Roots ohne ziel_unsicher, mit herkunft und gt_klasse."""
    zeilen = []
    for k in ZIELKLASSEN:
        ziele = m[(m["herkunft"] == "ziel") & (m["gt_klasse"] == k)]
        tp = int((ziele[spalte] == k).sum())
        alerts = int((m[spalte] == k).sum())
        r = tp / len(ziele) if len(ziele) else float("nan")
        p = tp / alerts if alerts else 0.0
        zeilen.append({"klasse": k, "zielereignisse": len(ziele), "richtig_gemeldet": tp,
                       "alerts_der_klasse": alerts, "recall": round(r, 4),
                       "precision": round(p, 4),
                       "f1": round(2 * p * r / (p + r), 4) if p + r else 0.0})
    return zeilen


def status(alert: pd.Series, klasse: pd.Series) -> pd.Series:
    """richtig | falsche_klasse | kein_alert, je Zielereignis."""
    return pd.Series(np.where(alert == klasse, "richtig",
                              np.where(alert == "", "kein_alert", "falsche_klasse")),
                     index=alert.index)


def main() -> None:
    def drucke(t: pd.DataFrame | pd.Series) -> None:
        print(t.to_string(na_rep="-").replace("\n", "\n   ").join(["   ", ""]))

    meldungen = pd.read_csv(MELDUNGEN_CSV, keep_default_na=False)
    a3 = pd.read_csv(A3_ALERTS_CSV, keep_default_na=False)
    a3_runs = pd.read_csv(A3_RUNS_CSV)
    for name, t in (("A1", meldungen), ("A3", a3)):
        if set(t["condition"]) & set(AUSGESCHLOSSEN):
            raise ValueError(f"Ausgeschlossene Aufnahme in den Ausgaben von {name}")
    if not (a3["rolle"] == "test").all():
        raise ValueError("A3-Alerts enthalten Trainingsruns")
    FUSION_DIR.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------ Zusammenfuegen
    teile, qc = [], []
    for name, schema in A1_SCHEMA.items():
        zahl = dict.fromkeys(["runs", "roots", "a3_kandidaten", "zugeordnet",
                              "a3_kandidaten_bei_mehreren_roots",
                              "roots_im_wettbewerb_um_einen_a3_kandidaten",
                              "roots_mit_mehreren_a3_kandidaten",
                              "runs_kausal_abweichend", "runs_kausal_sofort_abweichend"], 0)
        testruns = a3_runs[(a3_runs["auswertung"] == name) & (a3_runs["rolle"] == "test")]
        erlaubt = set(zip(testruns["condition"], testruns["run"]))
        a1 = meldungen[(meldungen["schema"] == schema) & (meldungen["modell"] == A1_MODELL)]
        a1 = a1[[x in erlaubt for x in zip(a1["condition"], a1["run"])]]
        b0 = a1[a1["variante"] == "B0"].set_index("kandidat_id")
        b1 = a1[a1["variante"] == "B1_trigger"].set_index("kandidat_id")
        if list(b0.index) != list(b1.index):
            raise ValueError(f"{name}: B0 und B1_trigger haben verschiedene Roots")
        k3 = a3[a3["auswertung"] == name]
        for (cond, run), g in b1.groupby(["condition", "run"], sort=False):
            g = g.sort_values("kandidat_ns")
            kand = k3[(k3["condition"] == cond) & (k3["run"] == run)].sort_values(
                "kandidat_ns").reset_index(drop=True)
            t_root = g["kandidat_ns"].astype("int64").tolist()
            t_a3 = kand["kandidat_ns"].astype("int64").tolist()
            zuordnung = paare(t_root, t_a3, TOLERANZ_NS)
            # QC: Wettbewerb und kausale Zuordnung (aendert die Auswertung nicht)
            for s, n in konkurrenz(t_root, t_a3, TOLERANZ_NS).items():
                zahl[s] += n
            zahl["runs"] += 1
            zahl["roots"] += len(t_root)
            zahl["a3_kandidaten"] += len(t_a3)
            zahl["zugeordnet"] += len(zuordnung)
            zahl["runs_kausal_abweichend"] += paare_kausal(t_root, t_a3, TOLERANZ_NS) != zuordnung
            zahl["runs_kausal_sofort_abweichend"] += paare_kausal(
                t_root, t_a3, TOLERANZ_NS, sofort=True) != zuordnung
            for i, (kid, r) in enumerate(g.iterrows()):
                k = kand.loc[zuordnung[i]].to_dict() if i in zuordnung else None
                a1_b1 = r["vorhersage"] if r["gemeldet"] else ""
                root = int(r["kandidat_ns"])
                zeile = {
                    "auswertung": name, "a1_schema": schema, "a1_falte": r["falte"],
                    "a3_falte": k["falte"] if k else "",
                    "condition": cond, "run": run, "konfiguration": r["konfiguration"],
                    "aufnahmeart": r["aufnahmeart"], "kandidat_id": kid,
                    "knoten_im_run": r["knoten_im_run"], "root_ns": root,
                    "t_rel_s": r["t_rel_s"],
                    "zweiter_52_vorhanden": r["zweiter_52_vorhanden"],
                    "a1_klasse": r["vorhersage"],
                    "A1_B0": r["vorhersage"] if b0.at[kid, "gemeldet"] else "",
                    "A1_B1_trigger": a1_b1, "a1_b1_unterdrueckt": r["unterdrueckt"],
                    "a3_kandidat_id": k["kandidat_id"] if k else "",
                    "a3_kandidat_ns": int(k["kandidat_ns"]) if k else "",
                    "a3_versatz_s": round((int(k["kandidat_ns"]) - root) / 1e9, 4) if k else "",
                    "a3_nutzlast_vom": k["nutzlast_vom"] if k else "",
                    "a3_meldungsart": k["meldungsart"] if k else "",
                    "a3_rolle": k["a3_rolle"] if k else "",
                    "a3_fall": a3_fall(k),
                    "a3_entscheidbar_ns": int(k["entscheidbar_ns"]) if k else "",
                }
                for variante in VARIANTEN:
                    zeile[variante] = ausgang(variante, a1_b1, k)
                # kausale Entscheidungszeit je Variante (siehe Modulkopf)
                fall = zeile["a3_fall"]
                a1_zeit = root + A1_ENTSCHEIDUNG_NS
                a3_zeit = max(int(k["entscheidbar_ns"]), root) if k else None
                zeile["strict_entscheidung_ns"] = (root + TOLERANZ_NS if fall == KEIN_A3
                                                   else a3_zeit)
                zeile["fallback_entscheidung_ns"] = (a1_zeit if fall in (KEIN_A3, UNKNOWN)
                                                     else a3_zeit)
                zeile["fallback_quelle"] = "a1" if fall in (KEIN_A3, UNKNOWN) else "a3"
                zeile |= {"herkunft": r["herkunft"], "gt_typ": r["gt_typ"],
                          "gt_klasse": r["gt_klasse"], "gt_primaer_id": r["gt_primaer_id"]}
                teile.append(zeile)
        qc.append({"auswertung": name} | zahl | {
            "kausal_identisch": zahl["runs_kausal_abweichend"] == 0
            and zahl["runs_kausal_sofort_abweichend"] == 0})
    qc = pd.DataFrame(qc)
    qc.to_csv(FUSION_DIR / "zuordnung_qc.csv", index=False, lineterminator="\n")
    if not qc["kausal_identisch"].all():
        raise SystemExit("ABBRUCH: Die kausale Zuordnung A1-Root <-> A3-Kandidat weicht von der "
                         "gierigen ab; siehe zuordnung_qc.csv. Nichts wurde ausgewertet.")
    roots = pd.DataFrame(teile)
    doppelt = roots[roots["a3_kandidat_id"] != ""].groupby(
        ["auswertung", "condition", "run", "a3_kandidat_id"]).size()
    if (doppelt != 1).any() or roots.groupby(["auswertung", "kandidat_id"]).size().max() != 1:
        raise ValueError("Zuordnung nicht eins zu eins")
    roots.to_csv(FUSION_DIR / "roots.csv", index=False, lineterminator="\n")
    # A3-Kandidaten ohne A1-Root: sie erzeugen keinen Fusions-Alert
    vergeben = set(zip(roots["auswertung"], roots["condition"], roots["run"],
                       roots["a3_kandidat_id"]))
    ohne_root = a3[[x not in vergeben for x in zip(a3["auswertung"], a3["condition"], a3["run"],
                                                   a3["kandidat_id"])]]
    ohne_root[["auswertung", "condition", "run", "aufnahmeart", "kandidat_id", "t_rel_s",
               "nutzlast_vom", "meldungsart", "a3_rolle", "alert", "gt_typ"]].to_csv(
        FUSION_DIR / "a3_ohne_root.csv", index=False, lineterminator="\n")
    roots[roots["herkunft"] == "ziel_unsicher"].to_csv(
        FUSION_DIR / "unsicher.csv", index=False, lineterminator="\n")

    # ---------------------------------------------------------------- Auswertung
    alle_runs = lade_runs()
    alle_runs = alle_runs[alle_runs["rolle"] == "entwicklung"]
    drift, _, _ = lade_varianten(alle_runs)
    erster = {(r.condition, r.run): int(r.zigbee_first_ns) for r in alle_runs.itertuples()}

    klassen, zusammen, fehl, wechsel, latenz, falltabelle = [], [], [], [], [], []
    for name in A1_SCHEMA:
        alle = roots[roots["auswertung"] == name]
        m = alle[alle["herkunft"] != "ziel_unsicher"]
        ziele = m[m["herkunft"] == "ziel"]
        rb = a3_runs[(a3_runs["auswertung"] == name) & (a3_runs["rolle"] == "test")
                     & (a3_runs["aufnahmeart"] == "baseline")]
        h_basis = rb["dauer_s"].sum() / 3600
        for spalte in AUSGAENGE:
            kw = kennwerte(m, spalte)
            klassen += [{"auswertung": name, "ausgang": spalte} | z for z in kw]
            gemeldet = m[m[spalte] != ""]
            richtig = gemeldet[(gemeldet["herkunft"] == "ziel")
                               & (gemeldet[spalte] == gemeldet["gt_klasse"])]
            falsch = gemeldet.drop(richtig.index)
            herkunft = np.where(falsch["herkunft"] == "ziel", "ziel_falsche_klasse",
                                falsch["herkunft"])
            for (h, klasse), n in pd.Series(1, index=pd.MultiIndex.from_arrays(
                    [herkunft, falsch[spalte]])).groupby(level=[0, 1]).sum().items():
                fehl.append({"auswertung": name, "ausgang": spalte, "herkunft": h,
                             "alert": klasse, "anzahl": int(n)})
            je_ziel = (gemeldet[gemeldet["gt_primaer_id"] != ""].groupby("gt_primaer_id").size()
                       .reindex(ziele["gt_primaer_id"]).fillna(0))
            basis_alerts = gemeldet[gemeldet["aufnahmeart"] == "baseline"]
            zusammen.append({
                "auswertung": name, "ausgang": spalte, "roots": len(m),
                "zielereignisse": len(ziele),
                "macro_f1": round(float(np.mean([z["f1"] for z in kw])), 4),
                "alerts": len(gemeldet), "alerts_richtig": len(richtig),
                "fehlalarme": len(falsch),
                "davon_falsche_klasse_am_ziel": int((herkunft == "ziel_falsche_klasse").sum()),
                "davon_restore": int((herkunft == "folge_restore").sum()),
                "davon_bericht_2h": int((herkunft == "bericht_2h").sum()),
                "davon_ohne_referenz": int((herkunft == "ohne_referenz").sum()),
                "ziele_ohne_alert": int((ziele[spalte] == "").sum()),
                "alerts_baseline": len(basis_alerts), "baseline_h": round(h_basis, 2),
                "alerts_baseline_je_h": round(len(basis_alerts) / h_basis, 3) if h_basis else "",
                "alerts_je_zielereignis": round(float(je_ziel.mean()), 3),
                "zielereignisse_mit_mehreren_alerts": int((je_ziel >= 2).sum())})

        # Zielereignisse: A1 nach B1_trigger gegen die Fusion
        s_a1 = status(ziele["A1_B1_trigger"], ziele["gt_klasse"])
        for variante in VARIANTEN:
            s_f = status(ziele[variante], ziele["gt_klasse"])
            for (a, f), n in pd.crosstab(s_a1, s_f).stack().items():
                if n:
                    wechsel.append({"auswertung": name, "variante": variante,
                                    "a1_b1_trigger": a, "fusion": f, "zielereignisse": int(n)})

        # Latenz der richtig gemeldeten Zielereignisse, mit Driftvarianten
        for variante in VARIANTEN:
            t = ziele[ziele[variante] == ziele["gt_klasse"]]
            ueber_a3 = (t["a3_fall"].isin(ZIELKLASSEN)).to_numpy()
            for dv in DRIFT_VARIANTEN:
                root_system = np.array([
                    int(zu_systemzeit(int(r), erster[(c, ru)], drift[(c, ru)][dv]))
                    for c, ru, r in zip(t["condition"], t["run"], t["root_ns"])])
                # Entscheidung ueber A3: Blockzeit (Systemzeit) gegen den Root;
                # Entscheidung ueber A1: Wartezeit auf der Zeit des Sniffers
                ent = t[f"{variante}_entscheidung_ns"].astype("int64").to_numpy()
                wert = np.where(ueber_a3,
                                np.maximum(t["a3_entscheidbar_ns"].replace("", 0).astype("int64")
                                           .to_numpy() - root_system, 0),
                                ent - t["root_ns"].astype("int64").to_numpy()) / 1e9
                latenz.append({
                    "auswertung": name, "variante": variante, "drift": dv, "alerts": len(wert),
                    "davon_ueber_a3": int(ueber_a3.sum()),
                    "davon_ueber_a1": int((~ueber_a3).sum()),
                    "latenz_median_s": round(float(np.median(wert)), 3),
                    "latenz_q90_s": round(float(np.quantile(wert, 0.9)), 3),
                    "latenz_max_s": round(float(wert.max()), 3)})

        ft = (alle.assign(referenz=alle["gt_typ"])
              .groupby(["a1_klasse", "A1_B1_trigger", "a3_fall", "strict", "fallback", "referenz"])
              .size().rename("roots").reset_index())
        ft.insert(0, "auswertung", name)
        falltabelle.append(ft)

    klassen = pd.DataFrame(klassen)
    zusammen = pd.DataFrame(zusammen)
    fehl = pd.DataFrame(fehl)
    wechsel = pd.DataFrame(wechsel)
    latenz = pd.DataFrame(latenz)
    falltabelle = pd.concat(falltabelle, ignore_index=True)
    for datei, t in (("klassen.csv", klassen), ("zusammenfassung.csv", zusammen),
                     ("fehlalarme.csv", fehl), ("wechsel.csv", wechsel), ("latenz.csv", latenz),
                     ("falltabelle.csv", falltabelle)):
        t.to_csv(FUSION_DIR / datei, index=False, lineterminator="\n")

    # -------------------------------------------------------------------- Bericht
    namen = list(A1_SCHEMA)
    print("Problem B, Fusion A1+A3 (out of fold; nur Entwicklungssatz; A1 und A3 eingefroren)")
    print(f"   A1: logistische Regression, Schema je Auswertung {A1_SCHEMA}")
    print("\n1. Zuordnung A1-Root <-> A3-Kandidat (+-0,5 s, eins zu eins)")
    drucke(pd.crosstab(roots["a3_fall"], roots["auswertung"])[namen])
    print("   QC: Wettbewerb um Kandidaten und kausale gegen gierige Zuordnung")
    drucke(qc.set_index("auswertung").T)
    print("   A3 am Root, nach Referenz ('B+D combined'):")
    c = roots[roots["auswertung"] == "B+D combined"]
    drucke(pd.crosstab(c["gt_typ"], c["a3_fall"]))
    print("   A3-Kandidaten ohne A1-Root (kein Fusions-Alert), 'B+D combined':")
    o = ohne_root[ohne_root["auswertung"] == "B+D combined"]
    drucke(pd.crosstab([o["aufnahmeart"], o["gt_typ"]], o["a3_rolle"]))
    print("\n2. Recall | Precision | F1 je Zielklasse")
    klassen["zelle"] = (klassen["recall"].map("{:.3f}".format) + " | "
                        + klassen["precision"].map("{:.3f}".format) + " | "
                        + klassen["f1"].map("{:.3f}".format))
    for name in namen:
        print(f"   {name}")
        drucke(klassen[klassen["auswertung"] == name].pivot(
            index="klasse", columns="ausgang", values="zelle")[list(AUSGAENGE)]
            .reindex(ZIELKLASSEN))
    print("\n3. Zusammenfassung")
    for name in namen:
        print(f"   {name}")
        drucke(zusammen[zusammen["auswertung"] == name].set_index("ausgang").drop(
            columns=["auswertung"]).T)
    print("\n4. Zielereignisse: A1 nach B1_trigger gegen die Fusion ('B+D combined')")
    w = wechsel[wechsel["auswertung"] == "B+D combined"]
    drucke(w.pivot_table(index=["variante", "a1_b1_trigger"], columns="fusion",
                         values="zielereignisse", aggfunc="sum", fill_value=0))
    print("\n5. Latenz der richtig gemeldeten Zielereignisse (Median | 90 % | Maximum, s)")
    latenz["zelle"] = (latenz["latenz_median_s"].map("{:.3f}".format) + " | "
                       + latenz["latenz_q90_s"].map("{:.3f}".format) + " | "
                       + latenz["latenz_max_s"].map("{:.3f}".format) + "  (A3 "
                       + latenz["davon_ueber_a3"].astype(str) + ", A1 "
                       + latenz["davon_ueber_a1"].astype(str) + ")")
    drucke(latenz.pivot(index=["variante", "drift"], columns="auswertung",
                        values="zelle")[namen])
    print("\n6. Falltabelle 'B+D combined' (A1-Klasse | B1_trigger | A3 | strict | fallback | "
          "Referenz)")
    f = falltabelle[falltabelle["auswertung"] == "B+D combined"].drop(columns="auswertung")
    print(f.replace("", "-").sort_values(["referenz", "roots"], ascending=[True, False])
          .to_string(index=False).replace("\n", "\n   ").join(["   ", ""]))
    print("\n7. Fehlalarme nach Herkunft")
    drucke(fehl.pivot_table(index=["ausgang", "herkunft", "alert"], columns="auswertung",
                            values="anzahl", aggfunc="sum", fill_value=0)
           .reindex(columns=namen, fill_value=0))
    print(f"\n   {FUSION_DIR}")


if __name__ == "__main__":
    main()
