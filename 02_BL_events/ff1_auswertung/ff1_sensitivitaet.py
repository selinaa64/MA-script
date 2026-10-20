#!/usr/bin/env python3
"""FF1, P1-3: Robustheit der eingefrorenen Schwellen B1 und D6 (19.10.2026).

Fragestellung: Wie empfindlich sind die berichteten Kennzahlen gegen kleine
Verschiebungen der beiden festen Zeitschwellen? Gerechnet wird ausschliesslich
mit eingefrorenen Vorhersagen und Alerts; es wird KEINE Schwelle optimiert
oder neu gewaehlt: das Raster der Varianten ist vorab festgelegt, jede
Variante wird berichtet, keine ausgewaehlt.

B1 (Rueckstellungsfenster, problem_b/regeln.py: 29,9 bis 33,6 s ab dem
    ausloesenden Root). Es rechnet die eingefrorene Klasse B1Knoten; die
    beiden Fensterkonstanten werden nur im laufenden Prozess ueberschrieben
    (Monkeypatch), die Datei regeln.py wird nicht veraendert (Hash im Test).
    Eingaben: klassifikation/vorhersagen.csv (OOF pooled, d7/lr/rf),
    kandidaten_gt.csv (zweiter_52_vorhanden), kandidaten_runs.csv (Baseline-
    Stunden). Kennzahlen wie in dedup_eval.py: Macro-F1 auf Ereignisebene,
    Recall je Klasse, richtig gemeldete Ziele, faelschlich unterdrueckte
    Ziele, unterdrueckte / gemeldete Rueckstellungen, Fehlalarme (eng =
    gemeldete Nicht-Ziel-Roots), Baseline-Fehlalarme. Die Variante
    'eingefroren' muss dedup/klassen.csv und dedup/fehlalarme.csv exakt
    reproduzieren (Abbruch sonst).
    Raster: beide Grenzen verschoben, nur untere, nur obere, symmetrisch
    geweitet / verengt, je um 0,05 / 0,1 / 0,2 / 0,5 / 1,0 s.

D6 (Kopplungstoleranz +-0,5 s, NEW_analysis_captures/analyse_kern.py). Hier
    nur die Rolle in der Fusion A1+A3: Zuordnung A1-Root <-> A3-Kandidat mit
    regeln_fusion.paare (eins zu eins, engstes Paar zuerst) und die beiden
    festen Ausgaenge strict / fallback. Eingaben: dedup/meldungen.csv (LR,
    Schema je Auswertung), a3/alerts.csv, a3/kandidaten_runs.csv (Testruns).
    Toleranz 0,5 s muss fusion_a1a3/zusammenfassung.csv reproduzieren.
    Raster: 0,1 / 0,2 / 0,3 / 0,4 / 0,45 / 0,5 / 0,6 / 0,75 / 1,0 / 1,5 /
    2,0 s. 'Ereignispaarung' = zugeordnete Paare, A3-Kandidaten in der
    Toleranz mehrerer Roots, Roots mit mehreren Kandidaten, Runs mit
    abweichender kausaler Zuordnung.
    D6 wirkt ausserdem in der Referenzzuordnung von A3 (eval_a3.py) und im
    A2-Merkmal; dafuer werden nur die Abstandsverteilungen ausgewiesen
    (Raender), die Auswertungen selbst werden nicht neu gerechnet.

RAENDER (ff1_sensitivitaet_raender.csv): Lage der Daten relativ zu den
    Schwellen: Abstand der Rueckstellungen zum vorigen Root, Abstand der
    ~28-s-Schliessereignisse zum vorigen Root, A3-Versatz der zugeordneten
    Paare, Abstand nicht zugeordneter A3-Kandidaten zum naechsten Anker.

AUSGABE unter pipeline_output/evaluation/ff1/
    ff1_sensitivitaet_b1.csv       eine Zeile je Variante und Modell
    ff1_sensitivitaet_d6.csv       eine Zeile je Toleranz, Auswertung, Ausgang
    ff1_sensitivitaet_raender.csv  Kennzahlen der Abstandsverteilungen
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ff1_gemeinsam import (A3_ALERTS, A3_KANDIDATEN_GT, A3_RUNS, AUS_DIR, D6_TOLERANZ_S, DEDUP_FEHLALARME, DEDUP_KLASSEN,  # noqa: I001
                           FUSION_A1A3, FUSION_A1A3_ROOTS, KANDIDATEN_GT, KANDIDATEN_RUNS, MELDUNGEN, MODELLE, SCHEMA,
                           VORHERSAGEN, ZIELKLASSEN, nur_entwicklung, schreibe)

import regeln  # noqa: E402  (ff1_gemeinsam setzt den Pfad zu problem_b/)
from regeln import B1Knoten  # noqa: E402
from regeln_fusion import a3_fall, ausgang, konkurrenz, paare, paare_kausal  # noqa: E402

B1_VON_S = regeln.RESTORE_VON_NS / 1e9
B1_BIS_S = regeln.RESTORE_BIS_NS / 1e9
DELTAS_S = (0.05, 0.1, 0.2, 0.5, 1.0)
D6_RASTER_S = (0.1, 0.2, 0.3, 0.4, 0.45, 0.5, 0.6, 0.75, 1.0, 1.5, 2.0)
A1_SCHEMA = {"B": "B", "D": "D", "B+D combined": "pooled"}      # wie fusion_a1a3.py
FUSIONS_AUSGAENGE = ("strict", "fallback")


# ----------------------------------------------------------------------------- B1
def b1_varianten() -> list[tuple[str, float, float, float]]:
    aus = [("eingefroren", 0.0, B1_VON_S, B1_BIS_S)]
    for d in DELTAS_S:
        for vz in (-1, 1):
            aus.append(("beide_verschoben", vz * d, B1_VON_S + vz * d, B1_BIS_S + vz * d))
            aus.append(("untere_grenze", vz * d, B1_VON_S + vz * d, B1_BIS_S))
            aus.append(("obere_grenze", vz * d, B1_VON_S, B1_BIS_S + vz * d))
        aus.append(("geweitet", d, B1_VON_S - d, B1_BIS_S + d))
        aus.append(("verengt", d, B1_VON_S + d, B1_BIS_S - d))
    return aus


def b1_anwenden(v: pd.DataFrame, von_s: float, bis_s: float) -> pd.DataFrame:
    """B1_trigger mit dem Fenster [von_s, bis_s] auf alle Roots (pooled, je
    Modell/Run/Knoten in zeitlicher Folge). Nur beobachtbare Spalten gehen in
    die Regel, wie in dedup_eval.b1_zustand."""
    alt = (regeln.RESTORE_VON_NS, regeln.RESTORE_BIS_NS)
    regeln.RESTORE_VON_NS, regeln.RESTORE_BIS_NS = int(round(von_s * 1e9)), int(round(bis_s * 1e9))
    try:
        unt = np.zeros(len(v), dtype=bool)
        for _, g in v.groupby(["modell", "condition", "run"], sort=False):
            knoten: dict[str, B1Knoten] = {}
            for i, t, k, vor, zweiter in zip(g.index, g["kandidat_ns"], g["knoten_im_run"], g["vorhersage"], g["zweiter_52_vorhanden"]):
                unt[i] = knoten.setdefault(k, B1Knoten("trigger")).schritt(int(t), vor, int(zweiter))["unterdrueckt"]
    finally:
        regeln.RESTORE_VON_NS, regeln.RESTORE_BIS_NS = alt
    t = v.assign(unterdrueckt=unt)
    t["gemeldet"] = (t["vorhersage"] != "idle") & ~t["unterdrueckt"]
    return t


def b1_kennwerte(t: pd.DataFrame, basis_h: float) -> list[dict]:
    aus = []
    for m, g in t.groupby("modell"):
        a = g[g["herkunft"] != "ziel_unsicher"]
        ziele, rest = a[a["herkunft"] == "ziel"], a[a["herkunft"] == "folge_restore"]
        f1, rec = [], {}
        for k in ZIELKLASSEN:
            z = ziele[ziele["gt_klasse"] == k]
            tp = int((z["gemeldet"] & (z["vorhersage"] == k)).sum())
            mel = int((a["gemeldet"] & (a["vorhersage"] == k)).sum())
            r = tp / len(z)
            p = tp / mel if mel else 0.0
            f1.append(round(2 * p * r / (p + r), 4) if p + r else 0.0)
            rec[f"recall_{k}"] = round(r, 4)
        fa_basis = int((a["gemeldet"] & (a["aufnahmeart"] == "baseline")).sum())
        aus.append({"modell": m, "macro_f1": round(float(np.mean(f1)), 4), **rec,
                    "ziele": len(ziele),
                    "ziele_richtig_gemeldet": int((ziele["gemeldet"] & (ziele["vorhersage"] == ziele["gt_klasse"])).sum()),
                    "ziele_unterdrueckt": int(ziele["unterdrueckt"].sum()),
                    **{f"ziele_unterdrueckt_{k}": int(ziele.loc[ziele["gt_klasse"] == k, "unterdrueckt"].sum()) for k in ZIELKLASSEN},
                    "restores": len(rest), "restores_unterdrueckt": int(rest["unterdrueckt"].sum()),
                    "restores_gemeldet": int(rest["gemeldet"].sum()),
                    "meldungen": int(a["gemeldet"].sum()),
                    "fehlalarme_eng": int(a.loc[a["herkunft"] != "ziel", "gemeldet"].sum()),
                    "baseline_fehlalarme": fa_basis, "baseline_h": round(basis_h, 2),
                    "baseline_fa_je_h": round(fa_basis / basis_h, 3)})
    return aus


def b1_sensitivitaet() -> pd.DataFrame:
    v = nur_entwicklung(pd.read_csv(VORHERSAGEN), "vorhersagen")
    v = v[(v["schema"] == SCHEMA) & v["modell"].isin(MODELLE)]
    merkmal = pd.read_csv(KANDIDATEN_GT, usecols=["kandidat_id", "zweiter_52_vorhanden"])
    v = v.merge(merkmal, on="kandidat_id", validate="many_to_one")
    v = v.sort_values(["modell", "condition", "run", "kandidat_ns"]).reset_index(drop=True)
    runs = nur_entwicklung(pd.read_csv(KANDIDATEN_RUNS), "kandidaten_runs")
    basis_h = float(runs.loc[runs["aufnahmeart"] == "baseline", "dauer_h"].sum())

    zeilen = []
    for typ, delta, von, bis in b1_varianten():
        for z in b1_kennwerte(b1_anwenden(v, von, bis), basis_h):
            zeilen.append({"variante": typ, "delta_s": round(delta, 3), "von_s": round(von, 3), "bis_s": round(bis, 3), **z})
    aus = pd.DataFrame(zeilen)
    ref = aus[aus["variante"] == "eingefroren"].set_index("modell")
    aus["delta_macro_f1"] = [round(r["macro_f1"] - ref.loc[r["modell"], "macro_f1"], 4) for _, r in aus.iterrows()]
    aus["delta_fehlalarme_eng"] = [int(r["fehlalarme_eng"] - ref.loc[r["modell"], "fehlalarme_eng"]) for _, r in aus.iterrows()]
    aus["delta_ziele_richtig_gemeldet"] = [int(r["ziele_richtig_gemeldet"] - ref.loc[r["modell"], "ziele_richtig_gemeldet"]) for _, r in aus.iterrows()]
    aus["quelle"] = "klassifikation/vorhersagen.csv + kandidaten_gt.csv + kandidaten_runs.csv; Regel: problem_b/regeln.py B1Knoten (Fenster im Prozess variiert)"

    # Gegenprobe: eingefrorene Variante == dedup-Ausgaben
    fa = pd.read_csv(DEDUP_FEHLALARME)
    kl = pd.read_csv(DEDUP_KLASSEN)
    for m in MODELLE:
        f = fa[(fa["schema"] == SCHEMA) & (fa["modell"] == m) & (fa["variante"] == "B1_trigger")].iloc[0]
        k = kl[(kl["schema"] == SCHEMA) & (kl["modell"] == m) & (kl["variante"] == "B1_trigger")]
        r = ref.loc[m]
        if (int(f["fehlalarme"]), int(f["baseline_fehlalarme"]), int(f["meldungen"])) != (r["fehlalarme_eng"], r["baseline_fehlalarme"], r["meldungen"]):
            raise ValueError(f"B1 {m}: Fehlalarme/Meldungen weichen von dedup/fehlalarme.csv ab")
        if abs(round(float(k["f1"].mean()), 4) - r["macro_f1"]) > 1e-9 or int(k["richtig_gemeldet"].sum()) != r["ziele_richtig_gemeldet"]:
            raise ValueError(f"B1 {m}: Macro-F1 weicht von dedup/klassen.csv ab")
    return aus


# ----------------------------------------------------------------------------- D6
def fusion_kennwerte(m: pd.DataFrame, spalte: str) -> tuple[float, list[dict]]:
    f1 = []
    for k in ZIELKLASSEN:
        z = m[(m["herkunft"] == "ziel") & (m["gt_klasse"] == k)]
        tp = int((z[spalte] == k).sum())
        al = int((m[spalte] == k).sum())
        r = tp / len(z) if len(z) else float("nan")
        p = tp / al if al else 0.0
        f1.append(round(2 * p * r / (p + r), 4) if p + r else 0.0)
    return round(float(np.mean(f1)), 4), f1


def d6_sensitivitaet() -> pd.DataFrame:
    me = pd.read_csv(MELDUNGEN, keep_default_na=False)
    me = me[~me["condition"].isin(("E-W-B-GEN", "E-COMBI"))]
    a3 = pd.read_csv(A3_ALERTS, keep_default_na=False)
    runs = pd.read_csv(A3_RUNS)
    zeilen = []
    for tol_s in D6_RASTER_S:
        T = int(round(tol_s * 1e9))
        for name, schema in A1_SCHEMA.items():
            tr = runs[(runs["auswertung"] == name) & (runs["rolle"] == "test")]
            erlaubt = set(zip(tr["condition"], tr["run"]))
            a1 = me[(me["schema"] == schema) & (me["modell"] == "lr") & (me["variante"] == "B1_trigger")]
            a1 = a1[[x in erlaubt for x in zip(a1["condition"], a1["run"])]]
            k3 = a3[a3["auswertung"] == name]
            paarung = {"zugeordnet": 0, "a3_kandidaten": 0, "roots": 0, "runs_kausal_abweichend": 0,
                       "a3_kandidaten_bei_mehreren_roots": 0, "roots_im_wettbewerb_um_einen_a3_kandidaten": 0,
                       "roots_mit_mehreren_a3_kandidaten": 0}
            teile = []
            for (c, r), g in a1.groupby(["condition", "run"], sort=False):
                g = g.sort_values("kandidat_ns")
                kand = k3[(k3["condition"] == c) & (k3["run"] == r)].sort_values("kandidat_ns").reset_index(drop=True)
                t_root = g["kandidat_ns"].astype("int64").tolist()
                t_a3 = kand["kandidat_ns"].astype("int64").tolist()
                zu = paare(t_root, t_a3, T)
                paarung["zugeordnet"] += len(zu)
                paarung["a3_kandidaten"] += len(t_a3)
                paarung["roots"] += len(t_root)
                paarung["runs_kausal_abweichend"] += int(paare_kausal(t_root, t_a3, T) != zu)
                for s, n in konkurrenz(t_root, t_a3, T).items():
                    paarung[s] += n
                for i, (_, row) in enumerate(g.iterrows()):
                    k = kand.loc[zu[i]].to_dict() if i in zu else None
                    a1_b1 = row["vorhersage"] if str(row["gemeldet"]) == "True" else ""
                    teile.append({"herkunft": row["herkunft"], "gt_klasse": row["gt_klasse"], "a3_fall": a3_fall(k),
                                  "A1_B1_trigger": a1_b1,
                                  **{va: ausgang(va, a1_b1, k) for va in FUSIONS_AUSGAENGE}})
            df = pd.DataFrame(teile)
            m = df[df["herkunft"] != "ziel_unsicher"]
            ziele = m[m["herkunft"] == "ziel"]
            for sp in FUSIONS_AUSGAENGE + ("A1_B1_trigger",):
                macro, f1 = fusion_kennwerte(m, sp)
                gem = m[m[sp] != ""]
                richtig = gem[(gem["herkunft"] == "ziel") & (gem[sp] == gem["gt_klasse"])]
                zeilen.append({"toleranz_s": tol_s, "auswertung": name, "ausgang": sp, "macro_f1": macro,
                               **{f"f1_{k}": x for k, x in zip(ZIELKLASSEN, f1)},
                               "zielereignisse": len(ziele), "alerts": len(gem), "alerts_richtig": len(richtig),
                               "fehlalarme": len(gem) - len(richtig),
                               "ziele_ohne_alert": int((ziele[sp] == "").sum()),
                               "ziele_falsche_klasse": int(((ziele[sp] != "") & (ziele[sp] != ziele["gt_klasse"])).sum()),
                               "ziele_mit_a3_klasse": int(ziele["a3_fall"].isin(ZIELKLASSEN).sum()),
                               **paarung,
                               "quelle": "dedup/meldungen.csv (lr, B1_trigger) + a3/alerts.csv + a3/kandidaten_runs.csv; Zuordnung: regeln_fusion.paare mit variierter Toleranz"})
    aus = pd.DataFrame(zeilen)
    ref = aus[aus["toleranz_s"] == D6_TOLERANZ_S].set_index(["auswertung", "ausgang"])
    aus["delta_macro_f1"] = [round(r["macro_f1"] - ref.loc[(r["auswertung"], r["ausgang"]), "macro_f1"], 4) for _, r in aus.iterrows()]
    aus["delta_fehlalarme"] = [int(r["fehlalarme"] - ref.loc[(r["auswertung"], r["ausgang"]), "fehlalarme"]) for _, r in aus.iterrows()]

    # Gegenprobe: Toleranz 0,5 s == fusion_a1a3/zusammenfassung.csv
    zs = pd.read_csv(FUSION_A1A3).set_index(["auswertung", "ausgang"])
    for (name, sp), r in ref.iterrows():
        z = zs.loc[(name, sp)]
        if (abs(float(z["macro_f1"]) - r["macro_f1"]) > 1e-9 or int(z["alerts"]) != r["alerts"]
                or int(z["fehlalarme"]) != r["fehlalarme"] or int(z["ziele_ohne_alert"]) != r["ziele_ohne_alert"]):
            raise ValueError(f"D6 {name}/{sp}: weicht von fusion_a1a3/zusammenfassung.csv ab")
    return aus


# -------------------------------------------------------------------------- Raender
def raender() -> pd.DataFrame:
    zeilen = []

    def verteilung(gruppe: str, groesse: str, x: pd.Series, schwellen: dict[str, float], quelle: str) -> None:
        x = x.dropna().astype(float)
        zeilen.append({"gruppe": gruppe, "groesse": groesse, "n": len(x), "min": round(x.min(), 4), "p05": round(x.quantile(0.05), 4),
                       "p25": round(x.quantile(0.25), 4), "median": round(x.median(), 4), "p75": round(x.quantile(0.75), 4),
                       "p95": round(x.quantile(0.95), 4), "max": round(x.max(), 4),
                       **{k: int(v) for k, v in schwellen.items()}, "quelle": quelle})

    v = nur_entwicklung(pd.read_csv(VORHERSAGEN), "vorhersagen")
    v = v[(v["schema"] == SCHEMA) & (v["modell"] == "lr")]
    rest = v[v["herkunft"] == "folge_restore"]["dt_root_1_s"]
    verteilung("folge_restore (118 Rueckstellungen)", "dt_root_1_s: Abstand zum vorigen Root desselben Knotens (s)", rest,
               {"n_unter_29_9": (rest < 29.9).sum(), "n_unter_30_0": (rest < 30.0).sum(), "n_unter_30_1": (rest < 30.1).sum(),
                "n_ueber_33_5": (rest > 33.5).sum(), "n_ueber_33_6": (rest > 33.6).sum(), "n_im_fenster_29_9_33_6": ((rest >= 29.9) & (rest <= 33.6)).sum()},
               "klassifikation/vorhersagen.csv")
    kg = nur_entwicklung(pd.read_csv(KANDIDATEN_GT), "kandidaten_gt")
    roots = pd.read_csv(AUS_DIR / "ff1_zustand_haltezeit_roots.csv")
    c28 = roots[(roots["anker_status"] == "ok") & (roots["gt_klasse"] == "window_close") & (roots["haltezeit_klasse"] == "~28")]
    d28 = v.set_index("kandidat_id").loc[c28["kandidat_id"], "dt_root_1_s"]
    verteilung("ziel:window_close, Haltezeit ~28 s (10)", "dt_root_1_s: Abstand zum vorigen Root (= Oeffnen) (s)", d28,
               {"n_ueber_29_9": (d28 >= 29.9).sum(), "n_ueber_29_5": (d28 >= 29.5).sum(), "n_ueber_29_0": (d28 >= 29.0).sum()},
               "klassifikation/vorhersagen.csv + ff1_zustand_haltezeit_roots.csv")
    zs = v[(v["herkunft"] == "ziel") & (v["gt_klasse"] == "shock")]["dt_root_1_s"]
    verteilung("ziel:shock mit vorigem Root (40)", "dt_root_1_s (s)", zs,
               {"n_im_fenster_29_9_33_6": ((zs >= 29.9) & (zs <= 33.6)).sum(), "n_unter_34_6": (zs < 34.6).sum()},
               "klassifikation/vorhersagen.csv")
    fr = pd.read_csv(FUSION_A1A3_ROOTS, keep_default_na=False)
    vers = pd.to_numeric(fr["a3_versatz_s"], errors="coerce").dropna().abs()
    verteilung("Fusion A1+A3: zugeordnete Paare (alle drei Auswertungen)", "|a3_versatz_s|: A3-Blockbeginn minus Root (s)", vers,
               {"n_ueber_0_3": (vers > 0.3).sum(), "n_ueber_0_4": (vers > 0.4).sum(), "n_ueber_0_45": (vers > 0.45).sum()},
               "fusion_a1a3/roots.csv")
    k3 = pd.read_csv(A3_KANDIDATEN_GT, keep_default_na=False)
    gv = pd.to_numeric(k3["gt_versatz_s"], errors="coerce").dropna().abs()
    verteilung("A3-Kandidaten mit Referenzanker (eval_a3, D6)", "|gt_versatz_s| (s)", gv,
               {"n_ueber_0_3": (gv > 0.3).sum(), "n_ueber_0_4": (gv > 0.4).sum()}, "a3/kandidaten_gt.csv")
    na = pd.to_numeric(k3["gt_naechster_anker_s"], errors="coerce").dropna()
    verteilung("A3-Kandidaten ohne Referenz in Ereignisruns", "gt_naechster_anker_s: Abstand zum naechsten Anker (s)", na,
               {"n_unter_0_75": (na < 0.75).sum(), "n_unter_1_0": (na < 1.0).sum(), "n_unter_2_0": (na < 2.0).sum()}, "a3/kandidaten_gt.csv")
    return pd.DataFrame(zeilen)


def main() -> None:
    print("FF1 P1-3: Schwellwertsensitivitaet B1 und D6 (keine Optimierung, Raster vorab festgelegt)")
    b1 = b1_sensitivitaet()
    d6 = d6_sensitivitaet()
    ra = raender()
    schreibe(AUS_DIR / "ff1_sensitivitaet_b1.csv", b1)
    schreibe(AUS_DIR / "ff1_sensitivitaet_d6.csv", d6)
    schreibe(AUS_DIR / "ff1_sensitivitaet_raender.csv", ra)

    pd.set_option("display.width", 220)
    lr = b1[b1["modell"] == "lr"]
    print("\n   B1, LR pooled:")
    print(lr[["variante", "delta_s", "von_s", "bis_s", "macro_f1", "ziele_richtig_gemeldet", "ziele_unterdrueckt",
              "restores_unterdrueckt", "restores_gemeldet", "fehlalarme_eng", "baseline_fehlalarme"]].to_string(index=False).replace("\n", "\n      "))
    bd = d6[(d6["auswertung"] == "B+D combined") & (d6["ausgang"] != "A1_B1_trigger")]
    print("\n   D6, Fusion B+D combined:")
    print(bd[["toleranz_s", "ausgang", "macro_f1", "alerts", "fehlalarme", "ziele_ohne_alert", "zugeordnet",
              "a3_kandidaten_bei_mehreren_roots", "runs_kausal_abweichend"]].to_string(index=False).replace("\n", "\n      "))
    print("\n   Raender:")
    print(ra[["gruppe", "n", "min", "p25", "median", "p75", "max"]].to_string(index=False).replace("\n", "\n      "))


if __name__ == "__main__":
    main()
