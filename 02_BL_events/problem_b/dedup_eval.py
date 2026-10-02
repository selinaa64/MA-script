#!/usr/bin/env python3
"""Problem B, Stufe 3: Meldungen auf Ereignisebene - B0 und B1.

Aus den out-of-fold-Vorhersagen der Root-Kandidaten (classify_candidates.py)
wird der Strom der MELDUNGEN gebildet, den ein Beobachter ausgeben wuerde,
und gegen die Referenz ausgewertet.

VARIANTEN (eingefroren am 02.10.2026, docs/problem_b_freeze.md)
    B0                R1 allein, zustandslos. Jeder Root-Kandidat, der nicht
                      als idle vorhergesagt wird, ist eine Meldung mit der
                      vorhergesagten Klasse
    B1_trigger        HAUPTVARIANTE von B1: R1 + Rueckstellungs-Zustand. Das
                      Zeitfenster der Rueckstellung wird ab dem Root gemessen,
                      der shock_active ausgeloest bzw. erneuert hat
                      (state_trigger_ns)
    B1_previous_root  nur Sensitivitaetsanalyse: wie B1_trigger, aber
                      gemessen ab dem vorigen Root des Knotens
    Die Zustandslogik steht in regeln.py (B1Knoten) und wird hier nur
    aufgerufen. Sie sieht ausschliesslich kandidat_ns, knoten_im_run, die
    Modellvorhersage und zweiter_52_vorhanden.

    Warum B1_trigger und nicht B1_previous_root, obwohl letztere am
    Entwicklungssatz mehr Rueckstellungen erfasst: der Bezug auf den
    ausloesenden Root ist die Regel, die sich begruenden laesst (ein Zustand
    hat einen Ausloeser und eine Dauer). Der Bezug auf einen beliebigen
    vorangegangenen Root wirkt am Entwicklungssatz besser, weil dort ein
    Schliessen waehrend laufender Erschuetterung die Rueckstellung
    verschiebt; ihn deshalb zu waehlen, hiesse nach dem Ergebnis am
    Entwicklungssatz auswaehlen.
    Die Grenzen 29,9 und 33,6 s sind eingefroren und werden nicht
    nachgestellt, auch wo Fehler sichtbar werden.

    Der Fensterzustand OPEN/CLOSE (D8) ist NICHT enthalten.
    Fuer den 2-h-Bericht gibt es keine Regel.

AUSWERTUNG AUF EREIGNISEBENE (Referenz nur zum Bewerten)
    Zielereignis  Root-Kandidat am Referenzanker eines Zielereignisses mit
                  anchor_status ok (197). Die drei mit unsicherem Anker
                  gehen in keine zusammengefasste Kennzahl ein; sie stehen
                  einzeln in unsicher.csv. Im Strom bleiben sie, weil ein
                  Beobachter sie nicht erkennen kann.
    Recall        richtig gemeldete Zielereignisse / Zielereignisse der Klasse.
                  Ein unterdruecktes oder als idle vorhergesagtes Zielereignis
                  ist verpasst
    Precision     richtig gemeldete Zielereignisse der Klasse / alle Meldungen
                  dieser Klasse. Im Nenner stehen auch Meldungen aus
                  Rueckstellungen, 2-h-Berichten und Kandidaten ohne Referenz
    Macro-F1      Mittel der F1 der vier Zielklassen. Kein Fuenf-Klassen-Mass:
                  idle ist in Problem B keine Klasse, sondern das Ausbleiben
                  einer Meldung
    Fehlalarm     jede Meldung, die nicht zu einem Zielereignis gehoert
    Fehlalarme je Stunde und Tag: Meldungen in den Baselines / Dauer der
                  Baselines (dort gibt es kein Ereignis), alle 13 und die
                  beiden Langzeitaufnahmen getrennt. Die Fehlalarme in den
                  Ereignisaufnahmen (vor allem Rueckstellungen) werden als
                  Zahl berichtet: ihre Rate haengt an der Ereignisdichte des
                  Versuchs
    Meldungen je Zielereignis: der eigene Root plus Roots seiner
                  Rueckstellung (ueber das Primaerereignis der Referenz)

E-W-B-GEN und E-COMBI kommen in keiner Eingabe vor.

AUSGABE unter problem_b/dedup/
    meldungen.csv        je Schema, Modell, Variante und Root: gemeldet,
                         unterdrueckt, Zustand, state_trigger_ns
    klassen.csv          Recall, Precision, F1 je Zielklasse
    fehlalarme.csv       Fehlalarme nach Herkunft; Raten auf den Baselines
    restore.csv          Rueckstellungen: unterdrueckt, uebrig; faelschlich
                         unterdrueckte Ziele
    mehrfach.csv         Meldungen je Zielereignis
    je_falte.csv         Kennwerte je Falte
    b1_fehlerfaelle.csv  jede faelschliche Unterdrueckung mit ihrer Sequenz
    unsicher.csv         die Root-Kandidaten mit unsicherem Anker, einzeln
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "NEW_analysis_captures"))
from analyse_kern import schreibe_csv

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "features"))
from build_windows import AUSGESCHLOSSEN

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_candidates import AUS_DIR, KANDIDATEN_CSV, RUNS_CSV
from classify_candidates import KLASS_DIR, SCHEMATA, ZIELKLASSEN
from regeln import B1_VARIANTEN, RESTORE_BIS_NS, RESTORE_VON_NS, B1Knoten

DEDUP_DIR = AUS_DIR / "dedup"
VARIANTEN = ["B0"] + list(B1_VARIANTEN)
HAUPT_B1 = "B1_trigger"
LANGZEIT = ["B-LONG", "B-LONG-A"]
B1_EINGABEN = ["kandidat_ns", "knoten_im_run", "vorhersage", "zweiter_52_vorhanden"]


def b1_zustand(strom: pd.DataFrame, bezug: str = "trigger") -> pd.DataFrame:
    """Rueckstellungs-Zustand fuer die Root-Kandidaten EINES Runs, in
    zeitlicher Folge. strom darf nur die Spalten B1_EINGABEN haben (geprueft):
    Zeit, Knoten im Run, Modellvorhersage, beobachtetes Merkmal.
    Rueckgabe je Zeile: unterdrueckt, shock_active_davor, bezug_ns."""
    if list(strom.columns) != B1_EINGABEN:
        raise ValueError(f"B1 bekommt nur {B1_EINGABEN}, nicht {list(strom.columns)}")
    aus = pd.DataFrame({"unterdrueckt": False, "shock_active_davor": False,
                        "bezug_ns": pd.array([pd.NA] * len(strom), dtype="Int64")},
                       index=strom.index)
    knoten: dict[str, B1Knoten] = {}
    for idx, t, k, vor, zweiter in zip(strom.index, strom["kandidat_ns"],
                                       strom["knoten_im_run"], strom["vorhersage"],
                                       strom["zweiter_52_vorhanden"]):
        z = knoten.setdefault(k, B1Knoten(bezug)).schritt(int(t), vor, int(zweiter))
        aus.at[idx, "unterdrueckt"] = z["unterdrueckt"]
        aus.at[idx, "shock_active_davor"] = z["shock_active_davor"]
        if z["bezug_ns"] is not None:
            aus.at[idx, "bezug_ns"] = z["bezug_ns"]
    return aus


def kennwerte(m: pd.DataFrame) -> list[dict]:
    """Recall, Precision, F1 je Zielklasse auf Ereignisebene. m: Roots ohne
    ziel_unsicher, mit den Spalten gemeldet, vorhersage, herkunft, gt_klasse."""
    zeilen = []
    for k in ZIELKLASSEN:
        ziele = m[(m["herkunft"] == "ziel") & (m["gt_klasse"] == k)]
        tp = int((ziele["gemeldet"] & (ziele["vorhersage"] == k)).sum())
        meldungen = int((m["gemeldet"] & (m["vorhersage"] == k)).sum())
        r = tp / len(ziele) if len(ziele) else float("nan")
        p = tp / meldungen if meldungen else 0.0
        zeilen.append({"klasse": k, "zielereignisse": len(ziele), "richtig_gemeldet": tp,
                       "meldungen_der_klasse": meldungen, "recall": round(r, 4),
                       "precision": round(p, 4),
                       "f1": round(2 * p * r / (p + r), 4) if p + r else 0.0})
    return zeilen


def main() -> None:
    def drucke(t: pd.DataFrame | pd.Series) -> None:
        print(t.to_string(na_rep="-").replace("\n", "\n   ").join(["   ", ""]))

    v = pd.read_csv(KLASS_DIR / "vorhersagen.csv")
    if set(v["condition"]) & set(AUSGESCHLOSSEN):
        raise ValueError("Ausgeschlossene Aufnahme in den Vorhersagen")
    merkmal = pd.read_csv(KANDIDATEN_CSV, usecols=["kandidat_id", "zweiter_52_vorhanden"])
    v = v.merge(merkmal, on="kandidat_id", validate="many_to_one")
    v = v.sort_values(["schema", "modell", "condition", "run", "kandidat_ns"],
                      ignore_index=True)
    runs = pd.read_csv(RUNS_CSV)
    basis = runs[runs["aufnahmeart"] == "baseline"]

    # --- Meldungen bilden (nur beobachtbare Spalten gehen in B1) ---
    teile = []
    for (schema, modell, cond, run), g in v.groupby(["schema", "modell", "condition", "run"],
                                                    sort=False):
        for variante in VARIANTEN:
            t = g.copy()
            t.insert(2, "variante", variante)
            if variante == "B0":
                t["shock_active_davor"], t["unterdrueckt"] = False, False
                t["bezug_ns"] = pd.array([pd.NA] * len(t), dtype="Int64")
            else:
                z = b1_zustand(g[B1_EINGABEN], B1_VARIANTEN[variante])
                t["shock_active_davor"], t["unterdrueckt"] = z["shock_active_davor"], \
                    z["unterdrueckt"]
                t["bezug_ns"] = z["bezug_ns"]
            t["gemeldet"] = (t["vorhersage"] != "idle") & ~t["unterdrueckt"]
            teile.append(t)
    m = pd.concat(teile, ignore_index=True)
    DEDUP_DIR.mkdir(parents=True, exist_ok=True)
    spalten = ["schema", "modell", "variante", "falte", "kandidat_id", "condition", "run",
               "konfiguration", "aufnahmeart", "knoten_im_run", "kandidat_ns", "t_rel_s",
               "vorhersage", "zweiter_52_vorhanden", "shock_active_davor", "bezug_ns",
               "unterdrueckt", "gemeldet", "herkunft", "gt_typ", "gt_klasse", "gt_primaer_id"]
    m[spalten].to_csv(DEDUP_DIR / "meldungen.csv", index=False)

    # --- ab hier Auswertung; ziel_unsicher in keiner zusammengefassten Kennzahl ---
    unsicher = m[m["herkunft"] == "ziel_unsicher"]
    unsicher[spalten].to_csv(DEDUP_DIR / "unsicher.csv", index=False)
    a = m[m["herkunft"] != "ziel_unsicher"]

    klassen, fehl, restore, mehrfach, je_falte = [], [], [], [], []
    for (schema, modell, variante), g in a.groupby(["schema", "modell", "variante"],
                                                   sort=False):
        kopf = {"schema": schema, "modell": modell, "variante": variante}
        klassen += [kopf | z for z in kennwerte(g)]

        nz = g[g["herkunft"] != "ziel"]
        b_alle = basis[basis["konfiguration"].isin(set(g["konfiguration"]))]
        b_lang = b_alle[b_alle["condition"].isin(LANGZEIT)]
        fa_basis = g[(g["aufnahmeart"] == "baseline") & g["gemeldet"]]
        fa_lang = fa_basis[fa_basis["condition"].isin(LANGZEIT)]
        zeile = kopf | {
            "meldungen": int(g["gemeldet"].sum()),
            "fehlalarme": int(nz["gemeldet"].sum()),
            **{f"fehlalarme_{h}": int(nz.loc[nz["herkunft"] == h, "gemeldet"].sum())
               for h in ("folge_restore", "bericht_2h", "ohne_referenz")},
            "baseline_stunden": round(float(b_alle["dauer_h"].sum()), 2),
            "baseline_fehlalarme": len(fa_basis),
            "langzeit_stunden": round(float(b_lang["dauer_h"].sum()), 2),
            "langzeit_fehlalarme": len(fa_lang),
        }
        for name, n, h in (("baseline", len(fa_basis), b_alle["dauer_h"].sum()),
                           ("langzeit", len(fa_lang), b_lang["dauer_h"].sum())):
            zeile[f"{name}_fa_pro_h"] = round(n / h, 3) if h else ""
            zeile[f"{name}_fa_pro_tag"] = round(n / h * 24, 2) if h else ""
        fehl.append(zeile)

        ziele = g[g["herkunft"] == "ziel"]
        rest = g[g["herkunft"] == "folge_restore"]
        falsch = ziele[ziele["unterdrueckt"]]
        restore.append(kopf | {
            "restores": len(rest), "restores_unterdrueckt": int(rest["unterdrueckt"].sum()),
            "restores_gemeldet": int(rest["gemeldet"].sum()),
            "ziele_unterdrueckt": len(falsch),
            **{f"ziele_unterdrueckt_{k}": int((falsch["gt_klasse"] == k).sum())
               for k in ZIELKLASSEN},
            "ohne_referenz": int((g["herkunft"] == "ohne_referenz").sum()),
            "ohne_referenz_unterdrueckt": int(g.loc[g["herkunft"] == "ohne_referenz",
                                                    "unterdrueckt"].sum()),
            "bericht_2h": int((g["herkunft"] == "bericht_2h").sum()),
            "bericht_2h_unterdrueckt": int(g.loc[g["herkunft"] == "bericht_2h",
                                                 "unterdrueckt"].sum())})

        je_ereignis = (g[g["gt_primaer_id"].notna() & g["gemeldet"]]
                       .groupby("gt_primaer_id").size()
                       .reindex(ziele["gt_primaer_id"], fill_value=0))
        je_ereignis.index = ziele["gt_klasse"].to_numpy()
        for klasse, x in je_ereignis.groupby(level=0):
            mehrfach.append(kopf | {
                "klasse": klasse, "zielereignisse": len(x),
                "meldungen_0": int((x == 0).sum()), "meldungen_1": int((x == 1).sum()),
                "meldungen_2": int((x == 2).sum()), "meldungen_3plus": int((x >= 3).sum()),
                "mittel": round(float(x.mean()), 3)})

        for falte, t in g.groupby("falte"):
            kw = kennwerte(t)
            je_falte.append(kopf | {
                "falte": falte, "zielereignisse": int((t["herkunft"] == "ziel").sum()),
                "macro_f1": round(float(np.mean([z["f1"] for z in kw])), 4),
                **{f"recall_{z['klasse']}": z["recall"] for z in kw},
                "fehlalarme": int(t.loc[t["herkunft"] != "ziel", "gemeldet"].sum()),
                "ziele_unterdrueckt": int(t.loc[t["herkunft"] == "ziel", "unterdrueckt"].sum())})
    schreibe_csv(DEDUP_DIR / "klassen.csv", klassen)
    schreibe_csv(DEDUP_DIR / "fehlalarme.csv", fehl)
    schreibe_csv(DEDUP_DIR / "restore.csv", restore)
    schreibe_csv(DEDUP_DIR / "mehrfach.csv", mehrfach)
    schreibe_csv(DEDUP_DIR / "je_falte.csv", je_falte)

    # --- Fehlerfaelle: faelschlich unterdrueckte Ziele mit ihrer Sequenz ---
    faelle = []
    for (schema, modell, variante, cond, run, knoten), g in m[m["variante"] != "B0"].groupby(
            ["schema", "modell", "variante", "condition", "run", "knoten_im_run"], sort=False):
        g = g.reset_index(drop=True)
        for i in g.index[g["unterdrueckt"] & g["herkunft"].isin(["ziel", "ziel_unsicher"])]:
            jetzt, davor = g.loc[i], g.loc[i - 1]
            ausloeser = g[g["kandidat_ns"] == jetzt["bezug_ns"]]
            faelle.append({
                "schema": schema, "modell": modell, "variante": variante,
                "condition": cond, "run": run,
                "t_rel_s": jetzt["t_rel_s"], "ziel_typ": jetzt["gt_typ"],
                "vorhersage": jetzt["vorhersage"],
                "zweiter_52_vorhanden": int(jetzt["zweiter_52_vorhanden"]),
                "dt_bezug_s": round((jetzt["kandidat_ns"] - int(jetzt["bezug_ns"])) / 1e9, 3),
                "bezug_typ": ausloeser["gt_typ"].iloc[0] if len(ausloeser) else "",
                "bezug_vorhersage": ausloeser["vorhersage"].iloc[0] if len(ausloeser) else "",
                "bezug_zweiter_52": (int(ausloeser["zweiter_52_vorhanden"].iloc[0])
                                     if len(ausloeser) else ""),
                "dt_voriger_root_s": round((jetzt["kandidat_ns"] - davor["kandidat_ns"]) / 1e9,
                                           3),
                "voriger_root_typ": davor["gt_typ"],
                "voriger_root_vorhersage": davor["vorhersage"],
                "voriger_root_unterdrueckt": bool(davor["unterdrueckt"]),
                "vorvoriger_root_typ": g.loc[i - 2, "gt_typ"] if i >= 2 else "",
                "vorvoriger_root_vorhersage": g.loc[i - 2, "vorhersage"] if i >= 2 else ""})
    schreibe_csv(DEDUP_DIR / "b1_fehlerfaelle.csv", faelle) if faelle else None

    # ------------------------------------ Ausgabe ------------------------------------
    k, f, r = pd.DataFrame(klassen), pd.DataFrame(fehl), pd.DataFrame(restore)
    mf, jf = pd.DataFrame(mehrfach), pd.DataFrame(je_falte)
    macro = k.groupby(["schema", "modell", "variante"])["f1"].mean().round(4)
    print(f"Problem B auf Ereignisebene. B0 = R1 allein; {HAUPT_B1} = Hauptvariante von B1; "
          f"B1_previous_root = Sensitivitaetsanalyse. Zeitfenster "
          f"{RESTORE_VON_NS / 1e9} bis {RESTORE_BIS_NS / 1e9} s.")
    n_ziel = int((a[(a["schema"] == "pooled") & (a["modell"] == "lr")
                    & (a["variante"] == "B0")]["herkunft"] == "ziel").sum())
    print(f"   Zielereignisse mit sicherem Anker: {n_ziel}; ziel_unsicher (in keiner "
          f"Kennzahl): 3")

    print("\n1. Logistische Regression, gepoolt: Vergleich der drei Varianten")
    zeilen = {}
    for variante in VARIANTEN:
        x = f[(f["schema"] == "pooled") & (f["modell"] == "lr")
              & (f["variante"] == variante)].iloc[0]
        y = r[(r["schema"] == "pooled") & (r["modell"] == "lr")
              & (r["variante"] == variante)].iloc[0]
        mm = mf[(mf["schema"] == "pooled") & (mf["modell"] == "lr")
                & (mf["variante"] == variante)]
        zeilen[variante] = {
            "Restores unterdrueckt (von 118)": y["restores_unterdrueckt"],
            "Restore-Meldungen uebrig": y["restores_gemeldet"],
            "Ziele faelschlich unterdrueckt": y["ziele_unterdrueckt"],
            "Meldungen gesamt": x["meldungen"], "Fehlalarme gesamt": x["fehlalarme"],
            "  davon Rueckstellung": x["fehlalarme_folge_restore"],
            "  davon 2-h-Bericht": x["fehlalarme_bericht_2h"],
            "  davon ohne Referenz": x["fehlalarme_ohne_referenz"],
            "Macro-F1 Ereignisebene": macro[("pooled", "lr", variante)],
            "Baseline FA/h (alle 13)": x["baseline_fa_pro_h"],
            "Baseline FA/Tag (alle 13)": x["baseline_fa_pro_tag"],
            "Langzeit FA/Tag": x["langzeit_fa_pro_tag"],
            "Meldungen je Zielereignis (Mittel)": round(float(
                (mm["mittel"] * mm["zielereignisse"]).sum() / mm["zielereignisse"].sum()), 3),
            "Zielereignisse mit 2+ Meldungen": int((mm["meldungen_2"]
                                                    + mm["meldungen_3plus"]).sum()),
        }
    drucke(pd.DataFrame(zeilen))
    print("   Recall | Precision | F1 je Klasse")
    kl = k[(k["schema"] == "pooled") & (k["modell"] == "lr")]
    drucke(pd.DataFrame({variante: kl[kl["variante"] == variante].set_index("klasse").apply(
        lambda z: f"{z['recall']:.2f} | {z['precision']:.2f} | {z['f1']:.2f}", axis=1)
        for variante in VARIANTEN}).reindex(ZIELKLASSEN))

    print("\n2. Alle Modelle, gepoolt")
    alle = r[r["schema"] == "pooled"].set_index(["modell", "variante"])[
        ["restores_unterdrueckt", "restores_gemeldet", "ziele_unterdrueckt"]].join(
        f[f["schema"] == "pooled"].set_index(["modell", "variante"])[
            ["fehlalarme", "fehlalarme_bericht_2h", "baseline_fa_pro_tag"]])
    alle["macro_f1"] = [macro[("pooled", mo, va)] for mo, va in alle.index]
    drucke(alle.reindex([(mo, va) for mo in ("lr", "rf", "d7") for va in VARIANTEN]))

    print("\n3. Je Konfiguration (eigenes Schema), logistische Regression: Macro-F1 und "
          "Fehlalarme")
    x = pd.DataFrame({va: {s: f"{macro[(s, 'lr', va)]:.3f} / "
                              f"{int(f[(f['schema'] == s) & (f['modell'] == 'lr') & (f['variante'] == va)]['fehlalarme'].iloc[0])}"
                           for s in SCHEMATA} for va in VARIANTEN})
    drucke(x)
    print("   Je Falte, logistische Regression: Macro-F1")
    drucke(jf[jf["modell"] == "lr"].pivot_table(index=["schema", "falte"], columns="variante",
                                               values="macro_f1")[VARIANTEN]
           .reindex(SCHEMATA, level="schema"))

    print("\n4. 2-h-Bericht: Fehlalarme je Langzeitbaseline (alle Baseline-Fehlalarme sind "
          "2-h-Berichte); von B1 unterdrueckt: "
          f"{int(r['bericht_2h_unterdrueckt'].sum())}")
    lang = a[(a["schema"] == "pooled") & (a["aufnahmeart"] == "baseline") & a["gemeldet"]
             & (a["modell"] == "lr")]
    drucke(lang.groupby(["condition", "variante"]).size().unstack("variante")[VARIANTEN])

    if faelle:
        fa = pd.DataFrame(faelle)
        fa = fa[(fa["schema"] == "pooled")]
        print(f"\n5. Fehlerfaelle: faelschlich unterdrueckte Zielereignisse, gepoolt "
              f"({len(fa)} Zeilen ueber Modelle und Varianten)")
        drucke(fa.drop(columns="schema").set_index(
            ["variante", "modell", "condition", "run", "t_rel_s"]).sort_index().T)
    u = unsicher[(unsicher["schema"] == "pooled") & (unsicher["modell"] == "lr")]
    print("\n6. Root-Kandidaten mit unsicherem Anker (einzeln, in keiner Kennzahl), "
          "logistische Regression: gemeldet je Variante")
    drucke(u.pivot_table(index=["condition", "run", "t_rel_s", "gt_typ", "vorhersage"],
                         columns="variante", values="gemeldet", aggfunc="first")[VARIANTEN])
    print(f"\n   {DEDUP_DIR}")


if __name__ == "__main__":
    main()
