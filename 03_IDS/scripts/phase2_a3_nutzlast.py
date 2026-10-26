#!/usr/bin/env python3
"""Phase 2, Analyse 2: A3-Nutzlastlaengen und die +781-B-Verschmelzung (explorativ, nur lesend).

Fragestellung: Unter welchen Bedingungen entstehen A3-Zustellbloecke, deren Nutzlast
um 781 B groesser ist als die Basisnutzlast der Meldung (1785 = 1004 + 781, 1841 =
1060 + 781, 1835 = 1054 + 781, 1818 = 1037 + 781)? Haengt das am Abonnementbeginn
oder am Long-Poll-Zyklus?

Daten: A3-Kandidaten der 27 B/D-Runs (a3/kandidaten_roh.csv, je Run einmal),
Nutzlasttabelle (holdout/artefakte), 8444-SYN-Zeiten des Clients aus den eth0-Frames.
Zyklusphase = Zeit vom letzten 8444-SYN des Clients bis zum Beginn des Kandidatenblocks.

Ausgaben unter 03_IDS/output/phase2/
    a3_nutzlast.csv               je Kandidat: Nutzlast, Meldungsart, Basis (Nutzlast - 781),
                                  Blockfolge, Zahl der Bloecke, Zyklusphase, Zyklusnummer
    a3_nutzlast_zusammenfassung.csv
    abb_a3_phase.pdf/png          Zyklusphase gegen Blockstruktur
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ids import konfig  # noqa: E402
from ids.eingaben import a3_detektor, a3_tabelle, eth_frames, runs  # noqa: E402
from ids.zustand import Zustand  # noqa: E402

OUT = konfig.OUTPUT_DIR / "phase2"
LEER = pd.DataFrame({"wpan_frame_type": [], "is_retransmission": [], "wpan_dst16": [], "zbee_sec_counter": [], "wpan_src16": [], "epoch_ns": []})


def schreibe(name: str, df: pd.DataFrame) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT / name, index=False, encoding="utf-8", lineterminator="\n")
    print(f"   geschrieben: output/phase2/{name} ({len(df)} Zeilen)")


def main() -> None:
    r = runs()
    d = a3_detektor(r, "in_sample")   # beschreibt die finale Tabelle (deskriptiv), nicht die E0-Auswertung
    tab = a3_tabelle()
    roh = pd.read_csv(konfig.A3_KANDIDATEN_ROH, keep_default_na=False)
    roh = roh[(roh["auswertung"] == konfig.AUSWERTUNG) & (roh["rolle"] == "test")].set_index("kandidat_id")
    d["folge"] = d["a3_id"].map(roh["folge"])
    d["aufnahmeart"] = d["a3_id"].map(roh["aufnahmeart"])
    d["n_bloecke"] = d["folge"].str.count(">") + 1
    d["basis_meldungsart"] = [tab.get(int(n) - 781, "") for n in d["nutzlast"]]
    d["typ"] = np.where(d["meldungsart"] != "unknown",
                        np.where(d["nutzlast"].isin([1818, 1835, 1841]), "tabelle_plus781", "tabelle_basis"),
                        np.where(d["basis_meldungsart"] != "", "unknown_plus781", "unknown_sonst"))
    phase, zyklus, seit = [], [], []
    for (c, run), g in d.groupby(["condition", "run"], sort=False):
        s = Zustand(eth_frames(c, run), LEER).syn8444
        for t in g["a3_ns"]:
            j = int(np.searchsorted(s, t, side="right"))
            phase.append(round((t - s[j - 1]) / 1e9, 3) if j > 0 else np.nan)
            zyklus.append(j)
            seit.append(round((t - s[0]) / 1e9, 1) if len(s) else np.nan)
    d["zyklusphase_s"], d["zyklus_nr"], d["seit_erstem_syn_s"] = phase, zyklus, seit
    d = d.sort_values(["condition", "run", "a3_ns"]).reset_index(drop=True)
    schreibe("a3_nutzlast.csv", d)

    ev = d[d["aufnahmeart"] == "ereignis"]
    z2, z3 = ev[ev["n_bloecke"] == 2], ev[ev["n_bloecke"] == 3]
    zus = pd.DataFrame([{
        "kandidaten_ereignisruns": int(len(ev)), "zwei_bloecke": int(len(z2)), "drei_bloecke": int(len(z3)),
        "zwei_bloecke_plus781": int((z2["typ"].isin(["tabelle_plus781", "unknown_plus781"])).sum()),
        "phase_zwei_bloecke_min_s": round(float(z2["zyklusphase_s"].min()), 3), "phase_zwei_bloecke_max_s": round(float(z2["zyklusphase_s"].max()), 3),
        "phase_drei_bloecke_min_s": round(float(z3["zyklusphase_s"].min()), 3), "phase_drei_bloecke_median_s": round(float(z3["zyklusphase_s"].median()), 3),
        "drei_bloecke_phase_unter_1_2s": int((z3["zyklusphase_s"] < 1.2).sum()),
        "plus781_im_ersten_zyklus": int((ev[ev["typ"].str.contains("plus781")]["zyklus_nr"] <= 1).sum()),
        "erster_zyklus_kandidaten": int((ev["zyklus_nr"] <= 1).sum()),
        "plus781_restore": int((ev["nutzlast"] == 1835).sum()), "plus781_shock": int((ev["nutzlast"] == 1841).sum()),
        "plus781_motion": int((ev["nutzlast"] == 1818).sum()), "plus781_open": int((ev["nutzlast"] == 1785).sum()), "plus781_close": int((ev["nutzlast"] == 1787).sum()),
        "basis_restore": int((ev["nutzlast"] == 1054).sum()), "basis_shock": int((ev["nutzlast"] == 1060).sum()),
        "basis_open": int((ev["nutzlast"] == 1004).sum()), "basis_close": int((ev["nutzlast"] == 1006).sum()), "basis_motion": int((ev["nutzlast"] == 1037).sum()),
        "fehlerschleife_1630_baseline": int((d["nutzlast"] == 1630).sum())}])
    schreibe("a3_nutzlast_zusammenfassung.csv", zus)
    print(zus.T.to_string())
    print(pd.crosstab(ev["typ"], ev["n_bloecke"]))

    fig, ax = plt.subplots(figsize=(9, 4))
    farbe = {"tabelle_basis": "#4c9a4c", "tabelle_plus781": "#d9822b", "unknown_plus781": "#c94c4c", "unknown_sonst": "#8a8a8a"}
    namen = {"tabelle_basis": "Basisnutzlast (3 Blöcke)", "tabelle_plus781": "Basis + 781 B, in Tabelle (2 Blöcke)",
             "unknown_plus781": "Basis + 781 B, nicht in Tabelle (1785)", "unknown_sonst": "unbekannt"}
    rnd = np.random.RandomState(20261020)
    for typ, g in ev.groupby("typ"):
        ax.scatter(g["zyklusphase_s"], g["n_bloecke"] + rnd.uniform(-0.15, 0.15, len(g)), s=18, color=farbe[typ], label=namen[typ], alpha=0.8)
    ax.axvline(1.035, color="#999999", ls="--", lw=0.8); ax.text(1.1, 2.6, "≈ 1,04 s: Zeitpunkt des 781-B-Blocks im Zyklus", fontsize=8)
    ax.set_xscale("log"); ax.set_xlabel("Zyklusphase: Zeit seit letztem 8444-Verbindungsaufbau des Clients (s, log)")
    ax.set_yticks([2, 3]); ax.set_yticklabels(["2 Blöcke\n(verschmolzen)", "3 Blöcke\n(regulär)"])
    ax.set_title("A3-Zustellblöcke in Ereignisruns (235): Verschmelzung mit dem 781-B-Block hängt an der Zyklusphase", fontsize=9)
    ax.legend(fontsize=8, loc="center right")
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"abb_a3_phase.{ext}", dpi=200)
    plt.close(fig)
    print("   geschrieben: output/phase2/abb_a3_phase.pdf/.png")


if __name__ == "__main__":
    main()
