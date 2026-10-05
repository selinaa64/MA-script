#!/usr/bin/env python3
"""Problem B, Sicht A2: technischer QC der Historie (nur lesend, nur Konsole).

Vor G2 und G3 geprueft, ohne Blick auf Ergebnisse:
    1  Was ist 'dieselbe Verbindung'? (tcp_stream je Aufnahme)
    2  Beginnt eine neue Verbindung mit leerer Historie?
    3  Wie verhalten sich ungewoehnlich lange Abstaende zwischen Bloecken?
    4  Verschieben sie den Median der letzten fuenf?
Liest die Blocktabellen der Analyse (Bezug aller Baselines); darin steht nur
der Entwicklungssatz. Schreibt nichts.
"""
import sys
import json
from pathlib import Path

import numpy as np
import pandas as pd

pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 300)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import OUTPUT_ROOT as P
bl = pd.concat([pd.read_csv(P / "analysis_new/baseline/baseline_eth_bloecke.csv", low_memory=False),
                pd.read_csv(P / "analysis_new/events/events_eth_bloecke.csv", low_memory=False)],
               ignore_index=True)
assert not set(bl["condition"]) & {"E-W-B-GEN", "E-COMBI"}
runs = pd.concat([pd.read_csv(P / "problem_b/kandidaten_runs.csv")])
konf = dict(zip(zip(runs["condition"], runs["run"]), runs["konfiguration"]))
bl["konf"] = [konf.get((c, r), "?") for c, r in zip(bl["condition"], bl["run"])]
print("Konfigurationen:", bl.groupby("konf")[["condition"]].agg(lambda x: len(set(x))).T.to_string())

print("\nBlockpause tcp_443 je Bezug:")
for f in sorted((P / "features/_folds/bezug").glob("*.json")):
    b = json.loads(f.read_text(encoding="utf-8"))
    print("  ", f.name, b["blockpause_s"]["tcp_443"])

x = bl[bl["dienst"] == "tcp_443"].copy()
for s in ("mit_syn", "mit_ende", "takt_verbindung", "nur_wiederholung", "angeschnitten"):
    x[s] = x[s].astype(str) == "True"
x["nutzlast"] = x["nutzlast_vom_controller"] + x["nutzlast_zum_controller"]
x["grund"] = ~x["takt_verbindung"] & ~x["angeschnitten"] & ~x["nur_wiederholung"] & (x["nutzlast"] > 0)
print("\n443-Bloecke je Konfiguration: alle | Takt-Verb. | angeschnitten | nur Wdh. | Nutzlast 0 | Grundmenge")
print(x.groupby("konf").agg(alle=("grund", "size"), takt=("takt_verbindung", "sum"),
                            angeschnitten=("angeschnitten", "sum"),
                            nur_wdh=("nur_wiederholung", "sum"),
                            nutzlast0=("nutzlast", lambda n: int((n == 0).sum())),
                            grundmenge=("grund", "sum")).to_string())

# --- 1. Verbindung = tcp_stream je Run ---
g = x[~x["takt_verbindung"]]
v = g.groupby(["konf", "condition", "run", "verbindung"]).agg(
    bloecke=("grund", "size"), grund=("grund", "sum"), syn_bloecke=("mit_syn", "sum"),
    ende_bloecke=("mit_ende", "sum"), von=("von_ns", "min"), bis=("von_ns", "max")).reset_index()
v["dauer_s"] = (v["bis"] - v["von"]) / 1e9
print("\n1. Nicht-Takt-Verbindungen auf 443 je Konfiguration")
print(v.groupby("konf").agg(verbindungen=("verbindung", "size"),
                            mit_grundmenge=("grund", lambda s: int((s > 0).sum())),
                            mit_mehr_als_einem_syn_block=("syn_bloecke", lambda s: int((s > 1).sum())),
                            mit_syn=("syn_bloecke", lambda s: int((s > 0).sum())),
                            mit_ende=("ende_bloecke", lambda s: int((s > 0).sum()))).to_string())
# Bloecke nach einem Ende-Block in derselben Verbindung?
gs = g.sort_values(["condition", "run", "verbindung", "von_ns"])
nach_ende = gs.groupby(["condition", "run", "verbindung"])["mit_ende"].transform(
    lambda s: s.cumsum().shift(fill_value=0)) > 0
print("   Grundmengen-Bloecke NACH einem Block mit FIN/RST in derselben Verbindung:",
      int((nach_ende & gs["grund"]).sum()))
# SYN-Block nicht als erster Block der Verbindung?
erster = gs.groupby(["condition", "run", "verbindung"]).cumcount() == 0
print("   SYN-Bloecke, die nicht der erste Block ihrer Verbindung sind:", int((gs["mit_syn"] & ~erster).sum()))

cd = v[v["konf"].isin(["C", "D"]) & (v["grund"] > 0)]
print("\n   C/D: Verbindungen mit Grundmengen-Bloecken je Run")
print(cd.groupby(["konf", "condition", "run"]).agg(
    verbindungen=("verbindung", "size"), bloecke_min=("grund", "min"), bloecke_max=("grund", "max"),
    beginnt_im_run=("syn_bloecke", lambda s: int((s > 0).sum())),
    endet_im_run=("ende_bloecke", lambda s: int((s > 0).sum()))).to_string())

# --- 2. Abstaende und Historie in der Grundmenge ---
b = x[x["grund"]].sort_values(["condition", "run", "verbindung", "von_ns"]).copy()
b["abstand_s"] = b.groupby(["condition", "run", "verbindung"])["von_ns"].diff() / 1e9
b["lage"] = b.groupby(["condition", "run", "verbindung"]).cumcount()


def historie(d: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Je Block: Median der letzten bis zu 5 frueheren Abstaende, Anzahl."""
    med, n = np.full(len(d), np.nan), np.zeros(len(d), dtype=int)
    for i in range(len(d)):
        h = d[max(1, i - 5):i]            # d[0] ist NaN (kein Vorblock)
        h = h[~np.isnan(h)]
        n[i] = len(h)
        if len(h) >= 3:
            med[i] = np.median(h)
    return med, n


teile = []
for key, t in b.groupby(["condition", "run", "verbindung"], sort=False):
    med, n = historie(t["abstand_s"].to_numpy())
    teile.append(pd.DataFrame({"med": med, "n_hist": n}, index=t.index))
b = b.join(pd.concat(teile))
b["quotient"] = b["abstand_s"] / b["med"]
b["art"] = np.where(b["condition"].str.startswith("B-"), "baseline", "ereignis")

print("\n2. Grundmenge: Bloecke je Verbindung nach Klasse (C/D), haeufigste robuste Klassen")
c = b[b["konf"].isin(["C", "D"])]
# Verbindungstyp: nach haeufigster Klasse der Verbindung
typ = c.groupby(["condition", "run", "verbindung"])["klasse_robust"].agg(lambda s: s.value_counts().idxmax())
c = c.join(typ.rename("verb_typ"), on=["condition", "run", "verbindung"])
print(c.groupby(["art", "verb_typ"]).agg(verbindungen=("verbindung", lambda s: len(set(zip(c.loc[s.index, "condition"], c.loc[s.index, "run"], s)))),
                                         bloecke=("von_ns", "size"),
                                         abstand_median=("abstand_s", "median"),
                                         q05=("abstand_s", lambda s: s.quantile(0.05)),
                                         q95=("abstand_s", lambda s: s.quantile(0.95)),
                                         max=("abstand_s", "max")).round(2).to_string())

print("\n3. Historienberechtigung (>= 3 fruehere Abstaende) in C/D")
print(c.groupby(["konf", "art"]).agg(bloecke=("von_ns", "size"),
                                     ohne_vorblock=("abstand_s", lambda s: int(s.isna().sum())),
                                     hist_lt3=("n_hist", lambda s: int((s < 3).sum())),
                                     hist_3=("n_hist", lambda s: int((s == 3).sum())),
                                     hist_4=("n_hist", lambda s: int((s == 4).sum())),
                                     hist_5=("n_hist", lambda s: int((s == 5).sum()))).to_string())

print("\n4. Lange Luecken: Abstaende in der Grundmenge, C/D, nur Baselines (kein Ereignis)")
cb = c[c["art"] == "baseline"]
for typname, t in cb.groupby("verb_typ"):
    d = t["abstand_s"].dropna()
    if len(d) < 5:
        continue
    m = d.median()
    print(f"   {typname:<14} n={len(d):>5} Median {m:7.2f} s | >1,5x: {int((d > 1.5 * m).sum())} "
          f"| >2x: {int((d > 2 * m).sum())} | >5x: {int((d > 5 * m).sum())} | max {d.max():.1f} s "
          f"| <0,95x: {int((d < 0.95 * m).sum())}")
print("   dasselbe in A/B (zum Vergleich, G2 dort nicht ausgewertet)")
ab = b[b["konf"].isin(["A", "B"]) & (b["art"] == "baseline")]
typ2 = ab.groupby(["condition", "run", "verbindung"])["klasse_robust"].agg(lambda s: s.value_counts().idxmax())
ab = ab.join(typ2.rename("verb_typ"), on=["condition", "run", "verbindung"])
for typname, t in ab.groupby("verb_typ"):
    d = t["abstand_s"].dropna()
    if len(d) < 20:
        continue
    m = d.median()
    print(f"   {typname:<14} n={len(d):>6} Median {m:7.2f} s | >1,5x: {int((d > 1.5 * m).sum())} "
          f"| >2x: {int((d > 2 * m).sum())} | >5x: {int((d > 5 * m).sum())} | max {d.max():.1f} s "
          f"| <0,95x: {int((d < 0.95 * m).sum())}")

print("\n5. Wirkung langer Luecken auf den Median der letzten 5 (C/D-Baselines)")
# 'lang' = Abstand > 1,5 x Median der Verbindung (nur Beschreibung, keine Regel)
vm = cb.groupby(["condition", "run", "verbindung"])["abstand_s"].transform("median")
cb = cb.assign(lang=cb["abstand_s"] > 1.5 * vm, vm=vm)
print("   lange Abstaende:", int(cb["lang"].sum()), "von", int(cb["abstand_s"].notna().sum()))
ber = cb[cb["n_hist"] >= 3]
print("   berechtigte Bloecke:", len(ber))
print("   Median der Historie / Median der Verbindung (Quantile):",
      (ber["med"] / ber["vm"]).quantile([0, 0.01, 0.05, 0.5, 0.95, 0.99, 1]).round(3).to_dict())
print("   Historienmedian weicht > 5 % vom Verbindungsmedian ab:",
      int(((ber["med"] / ber["vm"] - 1).abs() > 0.05).sum()), "von", len(ber))
print("   Quotient < 0,95 in C/D-Baselines (Regel G2, nur zur Plausibilitaet, je Verbindungstyp):")
print(ber.assign(kand=ber["quotient"] < 0.95).groupby(["konf", "verb_typ"]).agg(
    berechtigt=("kand", "size"), quotient_lt_095=("kand", "sum"),
    q_median=("quotient", "median")).round(3).to_string())
# direkt nach einem langen Abstand
nach_lang = cb.groupby(["condition", "run", "verbindung"])["lang"].shift(1, fill_value=False)
print("   Bloecke direkt nach einem langen Abstand:", int(nach_lang.sum()),
      "| davon Quotient < 0,95:", int((nach_lang & (cb["quotient"] < 0.95)).sum()))
print(cb[cb["lang"]][["condition", "run", "verbindung", "t_rel_s", "abstand_s", "vm", "klasse_robust",
                      "im_sonderintervall"]].head(40).to_string(index=False))
