#!/usr/bin/env python3
"""FF1, P0-1: Fehlerzerlegung der A1-Pipeline je Stufe (19.10.2026).

Stufen (Schema pooled, Modelle d7 / lr / rf, Varianten B0 / B1_trigger):
    1 Kandidat        52-B-Regel + R1 (build_candidates.py). Einheit: die 200
                      protokollierten Zielereignisse (197 anchor_status ok,
                      3 zeit_unsicher) und die 339 Root-Kandidaten.
                      Candidate Recall ist DEFINITORISCH 1,0: der Referenzanker
                      eines Zielereignisses ist selbst ein 52-B-Frame und damit
                      immer Kandidat. Die Stufe kann Ziele nicht verlieren,
                      sie bestimmt nur, wie viele Nicht-Ziel-Roots (Rueck-
                      stellungen, 2-h-Berichte, ohne Referenz) in die
                      Klassifikation gelangen.
    2 Klassifikation  OOF-Vorhersage je Root (classify_candidates.py).
                      Einheit: 197 ok-Ziele; Nicht-Ziel-Roots getrennt.
    3 Nachverarbeitung B0 (jeder Nicht-idle-Root wird gemeldet) und
                      B1_trigger (Rueckstellungs-Zustand). Einheit: Meldungen.

FEHLALARM-DEFINITIONEN (beide ausgewiesen, keine Doppelzaehlung)
    fehlalarm_weit    jede Meldung, die kein richtig gemeldetes Zielereignis
                      ist (= falsche Klasse am Ziel + Nicht-Ziel-Meldungen);
                      Definition in fusion_a1a3/fusion_a1a2 zusammenfassung.csv
                      (pooled LR B1_trigger: 64).
    fehlalarm_eng     nur Nicht-Ziel-Meldungen (Rueckstellung, 2-h-Bericht,
                      ohne Referenz); Definition in dedup_eval.py /
                      dedup/fehlalarme.csv (pooled LR B1_trigger: 37).
                      Die beiden eingefrorenen Ausgaben verwenden also
                      verschiedene Definitionen; hier stehen beide nebeneinander.
    Jede Meldung faellt in genau eine Kategorie: richtig am Ziel, falsche
    Klasse am Ziel, Rueckstellung, 2-h-Bericht, ohne Referenz.
    Fehlalarme je Stunde nur auf den 13 Baselines (38,72 h; dort gibt es kein
    Ereignis); in den Ereignisaufnahmen haengt die Zahl an der Ereignisdichte.

Zum Vergleich steht die Problem-A-Klassifikation (Oracle-Fenster, 5 Klassen)
daneben: dort wird dieselbe Stufe 2 auf referenzgesetzten Fenstern bewertet.

EINGABEN (eingefroren): problem_b/kandidaten_recall.csv, kandidaten_gt.csv,
kandidaten_runs.csv, klassifikation/vorhersagen.csv, dedup/meldungen.csv,
dedup/klassen.csv, dedup/fehlalarme.csv (Gegenprobe),
evaluation/problem_a/ablation_kern+abstand/metriken_klasse.csv.

AUSGABE unter pipeline_output/evaluation/ff1/
    ff1_stufen.csv             Langformat: stufe, modell, variante, kennzahl,
                               zaehler, nenner, wert, definition, quelle
    ff1_stufen_uebersicht.csv  eine Zeile je Modell und Variante
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ff1_gemeinsam import (AUS_DIR, DEDUP_FEHLALARME, DEDUP_KLASSEN, FUSION_A1A2, KANDIDATEN_GT, KANDIDATEN_RECALL,
                           KANDIDATEN_RUNS, MELDUNGEN, MODELLE, PROBLEM_A_KLASSE, SCHEMA, VORHERSAGEN,
                           ZIELKLASSEN, nur_entwicklung, schreibe)

Q_B = "problem_b/"


def z(stufe, modell, variante, kennzahl, zaehler, nenner, definition, quelle, wert=None):
    if wert is None:
        wert = round(zaehler / nenner, 4) if (nenner not in (None, 0) and zaehler is not None) else (zaehler if nenner is None else np.nan)
    return {"stufe": stufe, "modell": modell, "variante": variante, "kennzahl": kennzahl, "zaehler": zaehler,
            "nenner": nenner, "wert": wert, "definition": definition, "quelle": quelle}


def stufe1(zeilen: list) -> dict:
    kr = nur_entwicklung(pd.read_csv(KANDIDATEN_RECALL), "kandidaten_recall")
    kg = nur_entwicklung(pd.read_csv(KANDIDATEN_GT), "kandidaten_gt")
    q = Q_B + "kandidaten_recall.csv, kandidaten_gt.csv"
    n_ziele, n_ok = len(kr), int((kr["anchor_status"] == "ok").sum())
    zeilen.append(z(1, "-", "-", "zielereignisse_protokolliert", n_ziele, None, "Labels mit Referenzanker (Entwicklungssatz)", q))
    zeilen.append(z(1, "-", "-", "zielereignisse_anker_ok", n_ok, n_ziele, "anchor_status == ok; nur diese gehen in Kennzahlen", q))
    zeilen.append(z(1, "-", "-", "candidate_recall", int(kr["kandidat_am_frame"].sum()), n_ziele,
                    "Zielereignis hat einen Kandidaten am Referenzframe. DEFINITORISCH 1,0: der Anker ist ein 52-B-Frame", q))
    for k, n in kr["kandidaten_zum_ereignis"].value_counts().sort_index().items():
        zeilen.append(z(1, "-", "-", f"ziele_mit_{k}_kandidaten", int(n), n_ziele, "Kandidaten (Ziel + Folgeframes + Rueckstellung) je Zielereignis", q))
    roots = kg[kg["r1_rolle"] == "root"]
    fu = kg[kg["r1_rolle"] == "immediate_followup"]
    zeilen.append(z(1, "-", "-", "kandidaten_gesamt", len(kg), None, "52-B-Datenframes Sensor->Koordinator ohne Wiederholung", q))
    zeilen.append(z(1, "-", "-", "roots", len(roots), len(kg), "Kandidaten nach R1, die klassifiziert werden", q))
    zeilen.append(z(1, "-", "-", "immediate_followups", len(fu), len(kg), "R1: < 4,5 s nach dem letzten Root, nicht klassifiziert", q))
    herk = roots["gt_typ"].str.replace(r":.*", "", regex=True).value_counts()
    for h, n in herk.items():
        zeilen.append(z(1, "-", "-", f"roots_{h}", int(n), len(roots), "Herkunft des Roots laut Referenz (nur Bewertung)", q))
    fu_h = fu["gt_typ"].value_counts()
    for h, n in fu_h.items():
        zeilen.append(z(1, "-", "-", f"followups_{h}", int(n), len(fu), "R1 unterdrueckt: kein Zielereignis darunter", q))
    return {"ziele": n_ziele, "ziele_ok": n_ok, "roots": len(roots), "roots_nichtziel": int(herk.drop(["ziel", "ziel_unsicher"], errors="ignore").sum())}


def stufe2(zeilen: list) -> dict:
    v = pd.read_csv(VORHERSAGEN)
    v = v[v["schema"] == SCHEMA]
    q = Q_B + "klassifikation/vorhersagen.csv"
    aus = {}
    for m in MODELLE:
        vm = v[v["modell"] == m]
        ziel = vm[vm["herkunft"] == "ziel"]
        n = len(ziel)
        richtig = int((ziel["vorhersage"] == ziel["gt_klasse"]).sum())
        zeilen.append(z(2, m, "-", "ziele_richtig_klassifiziert", richtig, n, "OOF-Vorhersage == gt_klasse, 197 ok-Ziele, vor jeder Nachverarbeitung", q))
        for (w, p), k in ziel[ziel["vorhersage"] != ziel["gt_klasse"]].groupby(["gt_klasse", "vorhersage"]).size().items():
            zeilen.append(z(2, m, "-", f"ziele_falsch_{w}_als_{p}", int(k), int((ziel["gt_klasse"] == w).sum()), "Verwechslung je Zielklasse (Nenner: Ziele der Klasse)", q))
        f1 = []
        for k in ZIELKLASSEN:
            tp = int(((ziel["gt_klasse"] == k) & (ziel["vorhersage"] == k)).sum())
            nw, nv = int((ziel["gt_klasse"] == k).sum()), int((ziel["vorhersage"] == k).sum())
            r, p = tp / nw, (tp / nv if nv else 0.0)
            f1.append(2 * p * r / (p + r) if p + r else 0.0)
        zeilen.append(z(2, m, "-", "macro_f1_ziele_diagnostisch", None, None, "Mittel der F1 der vier Zielklassen NUR unter Zielkandidaten (Precision ohne Nicht-Ziele)", q, wert=round(float(np.mean(f1)), 4)))
        nz = vm[~vm["herkunft"].isin(["ziel", "ziel_unsicher"])]
        for h, g in nz.groupby("herkunft"):
            zeilen.append(z(2, m, "-", f"nichtziel_{h}_nicht_idle", int((g["vorhersage"] != "idle").sum()), len(g), "Nicht-Ziel-Roots, die eine Ereignisklasse erhalten (werden in B0 zu Meldungen)", q))
        aus[m] = {"ziele_richtig": richtig, "ziele_n": n, "nichtziel_nicht_idle": int((nz["vorhersage"] != "idle").sum())}
    pa = pd.read_csv(PROBLEM_A_KLASSE)
    pa = pa[pa["set"] == "a1_pooled"]
    for m in MODELLE:
        g = pa[pa["modell"] == m]
        if not g.empty:
            ev = g[g["klasse"] != "idle"]
            zeilen.append(z(2, m, "Problem A", "problem_a_ereignisfenster_richtig", int(ev["richtig"].sum()), int(ev["testfenster"].sum()),
                            "Gleiche Klassifikationsstufe auf referenzgesetzten Fenstern (Oracle-Segmentierung), 4 Ereignisklassen",
                            "evaluation/problem_a/ablation_kern+abstand/metriken_klasse.csv"))
            zeilen.append(z(2, m, "Problem A", "problem_a_macro_f1_5_klassen", None, None, "Macro-F1 ueber fuenf Klassen inkl. idle (Hauptkennzahl Problem A)",
                            "evaluation/problem_a/ablation_kern+abstand/metriken_set.csv", wert=round(float(g["f1"].mean()), 4)))
            zeilen.append(z(2, m, "Problem A", "problem_a_macro_f1_4_ereignisklassen", None, None, "Macro-F1 ueber die vier Ereignisklassen ohne idle (bisher nur in Berichten nachgerechnet)",
                            "evaluation/problem_a/ablation_kern+abstand/metriken_klasse.csv", wert=round(float(ev["f1"].mean()), 4)))
    return aus


def stufe3(zeilen: list) -> dict:
    me = pd.read_csv(MELDUNGEN)
    me = me[me["schema"] == SCHEMA]
    kr = nur_entwicklung(pd.read_csv(KANDIDATEN_RUNS), "kandidaten_runs")
    baseline_h = float(kr[kr["aufnahmeart"] == "baseline"]["dauer_h"].sum())
    q = Q_B + "dedup/meldungen.csv (+ kandidaten_runs.csv fuer Baseline-Stunden)"
    ok_klassen = pd.read_csv(DEDUP_KLASSEN)
    ok_fa = pd.read_csv(DEDUP_FEHLALARME)
    aus = {}
    for m in MODELLE:
        for var in ("B0", "B1_trigger"):
            g = me[(me["modell"] == m) & (me["variante"] == var)]
            g = g[g["herkunft"] != "ziel_unsicher"]
            ziel = g[g["herkunft"] == "ziel"]
            gem = g[g["gemeldet"]]
            n_ziel = len(ziel)
            richtig = ziel["gemeldet"] & (ziel["vorhersage"] == ziel["gt_klasse"])
            falsch = ziel["gemeldet"] & (ziel["vorhersage"] != ziel["gt_klasse"])
            unterdr = ~ziel["gemeldet"]
            kat = {"richtig_am_ziel": int(richtig.sum()), "falsche_klasse_am_ziel": int(falsch.sum()),
                   "folge_restore": int((gem["herkunft"] == "folge_restore").sum()),
                   "bericht_2h": int((gem["herkunft"] == "bericht_2h").sum()),
                   "ohne_referenz": int((gem["herkunft"] == "ohne_referenz").sum())}
            assert sum(kat.values()) == len(gem), "Meldungen nicht disjunkt aufgeteilt"
            zeilen.append(z(3, m, var, "meldungen", len(gem), None, "Roots mit Alert (B0: jeder Nicht-idle-Root; B1: nach Rueckstellungs-Zustand)", q))
            zeilen.append(z(3, m, var, "ziele_richtig_gemeldet", kat["richtig_am_ziel"], n_ziel, "gemeldet und Klasse richtig (Ereignis-Recall-Zaehler)", q))
            zeilen.append(z(3, m, var, "ziele_falsche_klasse", kat["falsche_klasse_am_ziel"], n_ziel, "gemeldet, Klasse falsch (Ereignisfehler)", q))
            zeilen.append(z(3, m, var, "ziele_unterdrueckt", int(unterdr.sum()), n_ziel, "nicht gemeldet (B1-Unterdrueckung oder idle); verpasst", q))
            for h in ("folge_restore", "bericht_2h", "ohne_referenz"):
                nenner = int((g["herkunft"] == h).sum())
                zeilen.append(z(3, m, var, f"meldungen_{h}", kat[h], nenner, f"Nicht-Ziel-Meldungen der Herkunft {h} (Nenner: Roots dieser Herkunft)", q))
            fa_weit = kat["falsche_klasse_am_ziel"] + kat["folge_restore"] + kat["bericht_2h"] + kat["ohne_referenz"]
            fa_eng = kat["folge_restore"] + kat["bericht_2h"] + kat["ohne_referenz"]
            zeilen.append(z(3, m, var, "fehlalarme_weit", fa_weit, len(gem), "Meldungen, die kein richtig gemeldetes Ziel sind (Definition dedup_eval.py)", q))
            zeilen.append(z(3, m, var, "fehlalarme_eng", fa_eng, len(gem), "nur Nicht-Ziel-Meldungen; falsche Klasse am Ziel zaehlt als Ereignisfehler", q))
            fa_base = int((gem["aufnahmeart"] == "baseline").sum())
            zeilen.append(z(3, m, var, "fehlalarme_baseline", fa_base, None, "Meldungen in den 13 Baselines (kein Ereignis moeglich)", q))
            zeilen.append(z(3, m, var, "fehlalarme_baseline_je_h", None, None, f"Baseline-Meldungen / {baseline_h:.2f} h Baseline", q, wert=round(fa_base / baseline_h, 3)))
            zeilen.append(z(3, m, var, "fehlalarme_baseline_je_tag_extrapoliert", None, None, "24 * fehlalarme_baseline_je_h; Extrapolation aus 38,7 h", q, wert=round(fa_base / baseline_h * 24, 2)))
            f1 = []
            for k in ZIELKLASSEN:
                tp = int((richtig & (ziel["gt_klasse"] == k)).sum())
                nw, nv = int((ziel["gt_klasse"] == k).sum()), int((gem["vorhersage"] == k).sum())
                r, p = tp / nw, (tp / nv if nv else 0.0)
                f1.append(2 * p * r / (p + r) if p + r else 0.0)
            mf = round(float(np.mean(f1)), 4)
            zeilen.append(z(3, m, var, "macro_f1_ereignisebene", None, None, "Mittel der F1 der vier Zielklassen; Precision-Nenner = ALLE Meldungen der Klasse (inkl. Nicht-Ziele)", q, wert=mf))
            # Gegenprobe gegen die eingefrorenen Ausgaben
            # dedup/fehlalarme.csv zaehlt NUR Nicht-Ziel-Meldungen (= fehlalarme_eng);
            # fusion_a1a*/zusammenfassung.csv zaehlt zusaetzlich falsche Klassen am Ziel (= fehlalarme_weit).
            ref = ok_klassen[(ok_klassen["schema"] == SCHEMA) & (ok_klassen["modell"] == m) & (ok_klassen["variante"] == var)]
            ref_mf = round(float(ref["f1"].mean()), 4)
            ref_fa = ok_fa[(ok_fa["schema"] == SCHEMA) & (ok_fa["modell"] == m) & (ok_fa["variante"] == var)].iloc[0]
            if abs(ref_mf - mf) > 1e-3 or int(ref_fa["fehlalarme"]) != fa_eng or int(ref_fa["baseline_fehlalarme"]) != fa_base:
                raise ValueError(f"Gegenprobe {m}/{var}: Macro-F1 {mf} vs. {ref_mf}, Fehlalarme eng {fa_eng} vs. {ref_fa['fehlalarme']}")
            fus = pd.read_csv(FUSION_A1A2)
            fus = fus[(fus["schema"] == SCHEMA) & (fus["modell"] == m) & (fus["ausgang"] == f"A1_{var}")]
            if len(fus) and int(fus.iloc[0]["fehlalarme"]) != fa_weit:
                raise ValueError(f"Gegenprobe {m}/{var}: Fehlalarme weit {fa_weit} vs. fusion_a1a2 {fus.iloc[0]['fehlalarme']}")
            aus[(m, var)] = {"meldungen": len(gem), **kat, "ziele_unterdrueckt": int(unterdr.sum()), "fa_weit": fa_weit, "fa_eng": fa_eng,
                             "fa_base": fa_base, "fa_h": round(fa_base / baseline_h, 3), "macro_f1": mf}
    return aus


def main() -> None:
    print("FF1 P0-1: Fehlerzerlegung je Stufe")
    zeilen: list = []
    s1 = stufe1(zeilen)
    s2 = stufe2(zeilen)
    s3 = stufe3(zeilen)
    lang = pd.DataFrame(zeilen)
    ueb = []
    for m in MODELLE:
        for var in ("B0", "B1_trigger"):
            k = s3[(m, var)]
            ueb.append({"modell": m, "variante": var, "ziele_ok": s1["ziele_ok"], "ziele_mit_kandidat": s1["ziele_ok"],
                        "candidate_recall_definitorisch": 1.0, "roots_gesamt": s1["roots"], "roots_nichtziel": s1["roots_nichtziel"],
                        "stufe2_ziele_richtig": s2[m]["ziele_richtig"], "stufe2_nichtziel_nicht_idle": s2[m]["nichtziel_nicht_idle"],
                        "stufe3_meldungen": k["meldungen"], "stufe3_ziele_richtig_gemeldet": k["richtig_am_ziel"],
                        "stufe3_ziele_falsche_klasse": k["falsche_klasse_am_ziel"], "stufe3_ziele_unterdrueckt": k["ziele_unterdrueckt"],
                        "stufe3_meldungen_restore": k["folge_restore"], "stufe3_meldungen_bericht_2h": k["bericht_2h"],
                        "stufe3_meldungen_ohne_referenz": k["ohne_referenz"], "fehlalarme_weit": k["fa_weit"], "fehlalarme_eng": k["fa_eng"],
                        "fehlalarme_baseline": k["fa_base"], "fehlalarme_baseline_je_h": k["fa_h"], "macro_f1_ereignisebene": k["macro_f1"]})
    ueb = pd.DataFrame(ueb)
    schreibe(AUS_DIR / "ff1_stufen.csv", lang)
    schreibe(AUS_DIR / "ff1_stufen_uebersicht.csv", ueb)
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
    print("\n" + ueb.drop(columns=["ziele_mit_kandidat", "candidate_recall_definitorisch"]).to_string(index=False))
    print("\n   Gegenprobe bestanden: Macro-F1 und fehlalarme_eng gegen dedup/klassen.csv + fehlalarme.csv, "
          "fehlalarme_weit gegen fusion_a1a2/zusammenfassung.csv, Baseline-Fehlalarme.")


if __name__ == "__main__":
    main()
