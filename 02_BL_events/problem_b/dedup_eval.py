#!/usr/bin/env python3
"""Problem B, Stufe 3: Meldungen auf Ereignisebene - B0 und B1.

Aus den out-of-fold-Vorhersagen der Root-Kandidaten (classify_candidates.py)
wird der Strom der MELDUNGEN gebildet, den ein Beobachter ausgeben wuerde,
und gegen die Referenz ausgewertet. Zwei getrennte Varianten:

    B0  R1 allein (zustandslos, eingefroren)
        Jeder Root-Kandidat, der nicht als idle vorhergesagt wird, ist eine
        Meldung mit der vorhergesagten Klasse. Keine weitere Deduplizierung.

    B1  R1 + Rueckstellungs-Zustand (zustandsbehaftet)
        Wie B0, aber eine Meldung wird als Rueckstellung unterdrueckt, wenn
        fuer den Knoten der Zustand shock_active gilt und der Root im
        Zeitfenster liegt.

B1, ZUSTANDSLOGIK (je Knoten im Run, Root-Kandidaten in zeitlicher Folge)
    Eingaben, sonst nichts: kandidat_ns, knoten_im_run, die Modellvorhersage
    und das beobachtete Merkmal zweiter_52_vorhanden.
        Aktivieren   shock_active wird gesetzt nach einem Root, der als
                     shock vorhergesagt wird, oder nach einem als
                     window_open / window_close vorhergesagten Root mit
                     zweitem 52-B-Frame im Kontext
        Unterdruecken ist shock_active gesetzt und liegt ein Root RESTORE_VON_S
                     bis RESTORE_BIS_S nach dem vorigen Root desselben
                     Knotens, gilt er als Rueckstellung: keine Meldung, und
                     shock_active wird geloescht. Ein unterdrueckter Root
                     aktiviert nichts
        Verfallen    liegt der naechste Root spaeter als RESTORE_BIS_S nach
                     dem vorigen, wird shock_active geloescht, bevor der Root
                     betrachtet wird. Ein fehlender Kandidat kann deshalb
                     nichts dauerhaft unterdruecken
        Dazwischen   ein Root frueher als RESTORE_VON_S laesst shock_active
                     stehen (und kann ihn selbst neu ausloesen)
    BEZUGSZEIT. Gemessen wird der Abstand zum VORIGEN ROOT des Knotens, nicht
    zum Root, der den Zustand ausgeloest hat. So wurde die Regel am
    Entwicklungssatz analysiert, und daher stammen die Grenzen: die
    Rueckstellung kommt 30 s nach der letzten Erschuetterung, und ein
    Schliessen waehrend laufender Erschuetterung verschiebt sie (dann 32,2
    bis 32,5 s nach dem Schliessen). Die woertliche Lesart 'nach dem
    ausloesenden Root' wird zum Vergleich mitgezaehlt (eine Zeile der
    Ausgabe), ist aber nicht B1.
    Die Grenzen 29,9 und 33,6 s stammen aus dem Entwicklungssatz
    (Rueckstellungen 30,00 bis 33,52 s nach dem vorigen Root) und sind
    eingefroren: sie werden nicht nachgestellt, auch wo Fehler sichtbar
    werden.

    Der Fensterzustand OPEN/CLOSE (D8) ist hier NICHT enthalten.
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
                         unterdrueckt, Zustand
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

DEDUP_DIR = AUS_DIR / "dedup"

# Zeitfenster der Rueckstellung nach dem vorigen Root desselben Knotens.
# Aus dem Entwicklungssatz (Rueckstellungen 30,00 bis 33,52 s), eingefroren.
RESTORE_VON_S = 29.9
RESTORE_BIS_S = 33.6

LANGZEIT = ["B-LONG", "B-LONG-A"]
B1_EINGABEN = ["kandidat_ns", "knoten_im_run", "vorhersage", "zweiter_52_vorhanden"]


def b1_zustand(strom: pd.DataFrame, bezug: str = "voriger_root") -> pd.DataFrame:
    """Rueckstellungs-Zustand fuer die Root-Kandidaten EINES Runs.

    strom darf nur die Spalten B1_EINGABEN haben (geprueft): Zeit, Knoten im
    Run, Modellvorhersage, beobachtetes Merkmal. Rueckgabe je Zeile:
    unterdrueckt (bool), shock_active_davor (bool), dt_bezug_s.
    bezug = 'ausloeser' rechnet die woertliche Lesart (Abstand zum Root, der
    den Zustand ausgeloest hat); nur zum Vergleich.
    """
    if list(strom.columns) != B1_EINGABEN:
        raise ValueError(f"B1 bekommt nur {B1_EINGABEN}, nicht {list(strom.columns)}")
    aus = pd.DataFrame({"unterdrueckt": False, "shock_active_davor": False,
                        "dt_bezug_s": np.nan}, index=strom.index)
    for _, g in strom.groupby("knoten_im_run", sort=False):
        aktiv, t_voriger, t_ausloeser = False, None, None
        for idx, t, vor, zweiter in zip(g.index, g["kandidat_ns"], g["vorhersage"],
                                        g["zweiter_52_vorhanden"]):
            t_bezug = t_ausloeser if bezug == "ausloeser" else t_voriger
            dt = (t - t_bezug) / 1e9 if t_bezug is not None else np.nan
            if aktiv and dt > RESTORE_BIS_S:
                aktiv = False                                   # verfallen
            aus.at[idx, "shock_active_davor"] = aktiv
            aus.at[idx, "dt_bezug_s"] = dt
            if aktiv and RESTORE_VON_S <= dt <= RESTORE_BIS_S:
                aus.at[idx, "unterdrueckt"] = True              # Rueckstellung
                aktiv = False
            elif vor == "shock" or (vor in ("window_open", "window_close") and zweiter == 1):
                aktiv, t_ausloeser = True, t                    # aktivieren
            t_voriger = t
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

    # --- Meldungen bilden: B0 und B1 (nur beobachtbare Spalten gehen in B1) ---
    teile = []
    woertlich = {}
    for (schema, modell, cond, run), g in v.groupby(["schema", "modell", "condition", "run"],
                                                    sort=False):
        z = b1_zustand(g[B1_EINGABEN])
        w = b1_zustand(g[B1_EINGABEN], bezug="ausloeser")
        woertlich[(schema, modell, cond, run)] = w["unterdrueckt"]
        for variante in ("B0", "B1"):
            t = g.copy()
            t.insert(2, "variante", variante)
            t["shock_active_davor"] = z["shock_active_davor"] if variante == "B1" else False
            t["unterdrueckt"] = z["unterdrueckt"] if variante == "B1" else False
            t["gemeldet"] = (t["vorhersage"] != "idle") & ~t["unterdrueckt"]
            teile.append(t)
    m = pd.concat(teile, ignore_index=True)
    v["unterdrueckt_woertlich"] = pd.concat(woertlich.values()).reindex(v.index)
    DEDUP_DIR.mkdir(parents=True, exist_ok=True)
    spalten = ["schema", "modell", "variante", "falte", "kandidat_id", "condition", "run",
               "konfiguration", "aufnahmeart", "knoten_im_run", "kandidat_ns", "t_rel_s",
               "vorhersage", "zweiter_52_vorhanden", "shock_active_davor", "unterdrueckt",
               "gemeldet", "herkunft", "gt_typ", "gt_klasse", "gt_primaer_id"]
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
        konfigurationen = set(g["konfiguration"])
        b_alle = basis[basis["konfiguration"].isin(konfigurationen)]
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

    # --- Fehlerfaelle von B1: faelschlich unterdrueckte Ziele mit ihrer Sequenz ---
    faelle = []
    b1 = m[m["variante"] == "B1"]
    for (schema, modell, cond, run, knoten), g in b1.groupby(
            ["schema", "modell", "condition", "run", "knoten_im_run"], sort=False):
        g = g.reset_index(drop=True)
        for i in g.index[g["unterdrueckt"] & g["herkunft"].isin(["ziel", "ziel_unsicher"])]:
            jetzt, davor = g.loc[i], g.loc[i - 1]
            faelle.append({
                "schema": schema, "modell": modell, "condition": cond, "run": run,
                "t_rel_s": jetzt["t_rel_s"], "ziel_typ": jetzt["gt_typ"],
                "vorhersage": jetzt["vorhersage"],
                "zweiter_52_vorhanden": int(jetzt["zweiter_52_vorhanden"]),
                "dt_voriger_root_s": round((jetzt["kandidat_ns"] - davor["kandidat_ns"]) / 1e9,
                                           3),
                "voriger_root_typ": davor["gt_typ"],
                "voriger_root_vorhersage": davor["vorhersage"],
                "voriger_root_zweiter_52": int(davor["zweiter_52_vorhanden"]),
                "voriger_root_unterdrueckt": bool(davor["unterdrueckt"]),
                "vorvoriger_root_typ": g.loc[i - 2, "gt_typ"] if i >= 2 else "",
                "vorvoriger_root_vorhersage": g.loc[i - 2, "vorhersage"] if i >= 2 else ""})
    if faelle:
        schreibe_csv(DEDUP_DIR / "b1_fehlerfaelle.csv", faelle)

    # ------------------------------------ Ausgabe ------------------------------------
    k, f, r = pd.DataFrame(klassen), pd.DataFrame(fehl), pd.DataFrame(restore)
    print(f"Problem B auf Ereignisebene: B0 (R1 allein) und B1 (R1 + Rueckstellungs-Zustand, "
          f"{RESTORE_VON_S} bis {RESTORE_BIS_S} s nach dem vorigen Root)")
    print(f"   Zielereignisse mit sicherem Anker: "
          f"{int((a[(a['schema'] == 'pooled') & (a['modell'] == 'lr') & (a['variante'] == 'B0')]['herkunft'] == 'ziel').sum())}"
          f"; ziel_unsicher (in keiner Kennzahl): "
          f"{unsicher[(unsicher['schema'] == 'pooled') & (unsicher['modell'] == 'lr') & (unsicher['variante'] == 'B0')].shape[0]}")

    for variante in ("B0", "B1"):
        print(f"\n{variante}, gepoolt: Recall, Precision, F1 je Zielklasse")
        t = k[(k["schema"] == "pooled") & (k["variante"] == variante)].set_index(
            ["modell", "klasse"])[["zielereignisse", "richtig_gemeldet", "meldungen_der_klasse",
                                   "recall", "precision", "f1"]]
        drucke(t.reindex([(mo, kl) for mo in ("lr", "rf", "d7") for kl in ZIELKLASSEN]))

    macro = k.groupby(["schema", "modell", "variante"])["f1"].mean().round(4).unstack("variante")
    print("\nMacro-F1 der vier Zielklassen auf Ereignisebene (Fehlalarme senken die Precision)")
    drucke(macro.unstack("modell").reindex(SCHEMATA))

    print("\nFehlalarme, gepoolt: Meldungen ohne Zielereignis nach Herkunft; Raten auf den "
          "Baselines")
    drucke(f[f["schema"] == "pooled"].set_index(["modell", "variante"])[
        ["meldungen", "fehlalarme", "fehlalarme_folge_restore", "fehlalarme_bericht_2h",
         "fehlalarme_ohne_referenz", "baseline_stunden", "baseline_fehlalarme",
         "baseline_fa_pro_h", "baseline_fa_pro_tag", "langzeit_stunden", "langzeit_fehlalarme",
         "langzeit_fa_pro_h", "langzeit_fa_pro_tag"]]
           .reindex([(mo, va) for mo in ("lr", "rf", "d7") for va in ("B0", "B1")]).T)
    lang = a[(a["schema"] == "pooled") & (a["aufnahmeart"] == "baseline") & a["gemeldet"]]
    print("   Fehlalarme je Langzeitbaseline (alle sind 2-h-Berichte)")
    drucke(lang.groupby(["condition", "modell", "variante"]).size().unstack(
        ["modell", "variante"]))

    print("\nRueckstellungen und faelschliche Unterdrueckungen (B1)")
    drucke(r[r["variante"] == "B1"].set_index(["schema", "modell"])[
        ["restores", "restores_unterdrueckt", "restores_gemeldet", "ziele_unterdrueckt",
         "ziele_unterdrueckt_window_open", "ziele_unterdrueckt_window_close",
         "ziele_unterdrueckt_motion", "ziele_unterdrueckt_shock", "ohne_referenz",
         "ohne_referenz_unterdrueckt", "bericht_2h_unterdrueckt"]]
           .reindex([(s, mo) for s in SCHEMATA for mo in ("lr", "rf", "d7")]))
    w = v[(v["schema"] == "pooled") & (v["herkunft"] != "ziel_unsicher")]
    print("   Zum Vergleich, nicht B1: woertliche Lesart 'nach dem ausloesenden Root', "
          "gepoolt (unterdrueckte Rueckstellungen / unterdrueckte Ziele)")
    drucke(w.groupby("modell").apply(lambda g: pd.Series({
        "restores_unterdrueckt": int(g.loc[g["herkunft"] == "folge_restore",
                                           "unterdrueckt_woertlich"].sum()),
        "ziele_unterdrueckt": int(g.loc[g["herkunft"] == "ziel",
                                        "unterdrueckt_woertlich"].sum())}),
        include_groups=False))

    mf = pd.DataFrame(mehrfach)
    print("\nMeldungen je Zielereignis, gepoolt, logistische Regression")
    drucke(mf[(mf["schema"] == "pooled") & (mf["modell"] == "lr")].set_index(
        ["variante", "klasse"]).drop(columns=["schema", "modell"]))

    print("\nJe Konfiguration (eigenes Schema), logistische Regression: B0 | B1")
    zeilen = []
    for schema in SCHEMATA:
        zeile = {"schema": schema}
        for kl in ZIELKLASSEN:
            x = k[(k["schema"] == schema) & (k["modell"] == "lr") & (k["klasse"] == kl)]
            x = x.set_index("variante")
            zeile[f"{kl} R"] = f"{x.at['B0', 'recall']:.2f} | {x.at['B1', 'recall']:.2f}"
            zeile[f"{kl} P"] = f"{x.at['B0', 'precision']:.2f} | {x.at['B1', 'precision']:.2f}"
        x = f[(f["schema"] == schema) & (f["modell"] == "lr")].set_index("variante")
        zeile["fehlalarme"] = f"{x.at['B0', 'fehlalarme']} | {x.at['B1', 'fehlalarme']}"
        zeile["macro_f1"] = f"{macro.at[(schema, 'lr'), 'B0']:.3f} | " \
                            f"{macro.at[(schema, 'lr'), 'B1']:.3f}"
        zeilen.append(zeile)
    drucke(pd.DataFrame(zeilen).set_index("schema"))

    jf = pd.DataFrame(je_falte)
    print("\nJe Falte, logistische Regression: Macro-F1 B0 | B1, Fehlalarme B0 | B1, "
          "faelschlich unterdrueckte Ziele (B1)")
    x = jf[jf["modell"] == "lr"].pivot_table(
        index=["schema", "falte"], columns="variante",
        values=["macro_f1", "fehlalarme", "ziele_unterdrueckt"])
    drucke(x.reindex(SCHEMATA, level="schema"))

    if faelle:
        fa = pd.DataFrame(faelle)
        print(f"\nFehlerfaelle von B1: faelschlich unterdrueckte Zielereignisse "
              f"({len(fa)} Zeilen ueber alle Schemata und Modelle; gepoolt, alle Modelle):")
        drucke(fa[fa["schema"] == "pooled"].drop(columns="schema").set_index(
            ["modell", "condition", "run", "t_rel_s"]).T)
    u = unsicher[(unsicher["schema"] == "pooled")]
    print("\nRoot-Kandidaten mit unsicherem Anker (einzeln, in keiner Kennzahl), gepoolt")
    drucke(u.pivot_table(index=["condition", "run", "t_rel_s", "gt_typ", "modell"],
                         columns="variante", values="gemeldet", aggfunc="first")
           .join(u[u["variante"] == "B0"].set_index(
               ["condition", "run", "t_rel_s", "gt_typ", "modell"])["vorhersage"]))
    print(f"\n   {DEDUP_DIR}")


if __name__ == "__main__":
    main()
