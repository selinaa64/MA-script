#!/usr/bin/env python3
"""FF1: Kontrollvergleich fuer die Funk-IP-Koinzidenz durch zeitverschobene Ereignisfolgen (27.10.2026).

Bisher gibt es als Vergleich fuer die Koinzidenzquoten (A3: Block in +-0,5 s um den Funkanker bei
226 von 228 Ankern mit naechstem Kandidaten; A2 in C/D: 130 von 153) nur das Zufallsmodell der
Baseline (K1: Anteil der gleichverteilten Zeitpunkte, um die innerhalb der Toleranz ein Block
beginnt). Gleichverteilte Zeitpunkte erhalten die Struktur der Ereignisfolge nicht (Abstaende der
Durchgaenge, induzierte Folgen, Rueckstellungen) und sagen nichts ueber die Ereignisruns selbst.

Kontrollverfahren hier: In jedem Ereignisrun wird die GANZE Folge der Referenzanker um einen festen
Betrag Delta verschoben (Struktur bleibt erhalten) und dieselbe Koinzidenz gezaehlt wie in K1 und
Schritt F (Block beginnt in [t - tol, t + tol], symmetrisch). Ein verschobener Anker zaehlt nur, wenn
    - er im Gueltigkeitsfenster des Runs liegt,
    - er in keinem Stoerintervall liegt (sniffer_loss, client_fehlerschleife),
    - er nicht in den Nachlauf eines echten Ereignisses faellt: Abstand zu jedem echten Anker (auch
      Rueckstellungen, induzierte Erschuetterungen; Meldungen ohne Funkframe ueber ihre API-Zeit)
      ausserhalb [-NACHLAUF_VOR_S, +NACHLAUF_NACH_S] = [-5, +40] s (Kontextbereich der Ereignisanalyse).
Delta-Raster: +-47, 73, 97, 131, 167, 211, 263, 311 s. Keine Vielfachen des Long-Poll-Zyklus (31,3 s)
oder des 10-s-Lebenszeichens, damit die Kontrolle nicht phasenstarr zu einem Takt liegt; gross genug,
dass die verschobene Folge nicht in den Nachlauf der eigenen Ereignisse faellt. Die Verschiebung ist
keine Permutation: Reihenfolge und Abstaende der Ereignisse bleiben.

Je Run, Folge (a3_kandidat, a3_jeder, a2_kandidat, a2_jeder) und Toleranz (0,5 / 1 / 2 s):
    echt            Anker ok mit Block in +-tol (Zaehler/Nenner)
    gleichverteilt  Zufallsmodell wie K1 (fenster_anteil, freie Abschnitte = Fenster ohne Stoerintervalle)
    verschoben      Rate je Delta; zusammengefasst min/median/max ueber die Deltas, mit Zahl der
                    verwendeten und ausgeschlossenen Anker
Gepoolt je Konfigurationsgruppe (A3: B+D; A2: C+D und A+B) als Summe der Treffer / Summe der Anker.

Eingaben (eingefroren): analysis_new/events/{events_anker,events_kandidaten_zeitpunkte,events_eth_bloecke,
events_stoerintervalle,events_folgeverkehr}.csv, prepared/run_index.csv.
Ausgaben unter pipeline_output/evaluation/ff1/: ff1_kontrollverschiebung.csv (je Run),
ff1_kontrollverschiebung_deltas.csv (je Run und Delta), ff1_kontrollverschiebung_gepoolt.csv.
Aufruf aus 02_BL_events/:  python ff1_auswertung/ff1_kontrollverschiebung.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ff1_gemeinsam import AUS_DIR, FOLGEVERKEHR, NICHT_ENTWICKLUNG, schreibe  # noqa: E402
from analyse_kern import DIENSTE_A2, fenster_anteil, vereinige  # noqa: E402
from utils.configs import ANALYSIS_NEW_DIR, PREPARED_DIR  # noqa: E402

NS = 1_000_000_000
EV = ANALYSIS_NEW_DIR / "events"
TOLERANZEN_S = (0.5, 1.0, 2.0)
DELTAS_S = tuple(sorted({s * d for d in (47, 73, 97, 131, 167, 211, 263, 311) for s in (1, -1)}))
NACHLAUF_VOR_S, NACHLAUF_NACH_S = 5.0, 40.0


def treffer(anker: np.ndarray, bloecke: np.ndarray, tol_ns: int) -> np.ndarray:
    """Wie analyse_kern.k1_kanalkopplung: Block beginnt in [t - tol, t + tol]."""
    return np.searchsorted(bloecke, anker + tol_ns, side="right") > np.searchsorted(bloecke, anker - tol_ns, side="left")


def main() -> None:
    ri = pd.read_csv(PREPARED_DIR / "run_index.csv").set_index(["condition", "run"])
    an = pd.read_csv(EV / "events_anker.csv", keep_default_na=False)
    kz = pd.read_csv(EV / "events_kandidaten_zeitpunkte.csv", keep_default_na=False)
    bl = pd.read_csv(EV / "events_eth_bloecke.csv", keep_default_na=False)
    st = pd.read_csv(EV / "events_stoerintervalle.csv", keep_default_na=False)
    fv = pd.read_csv(FOLGEVERKEHR, keep_default_na=False)
    ev = pd.read_csv(PREPARED_DIR / "ground_truth" / "eval_events.csv", keep_default_na=False).set_index("event_id")
    assert set(an["condition"]).isdisjoint(NICHT_ENTWICKLUNG)
    zeilen, deltas_zeilen = [], []
    for (c, r), g in an.groupby(["condition", "run"], sort=True):
        vf, vt = int(ri.loc[(c, r), "valid_from_ns"]), int(ri.loc[(c, r), "valid_to_ns"])
        konf = g["konfiguration"].iloc[0]
        ok = np.sort(g.loc[g["anchor_status"] == "ok", "anker_ns"].astype("int64").to_numpy())
        # alle echten Ereigniszeitpunkte (Nachlaufsperre): Anker, sonst API-/Referenzzeit
        alle = np.sort(np.array([int(x) if x != "" else int(ev.loc[e, "event_epoch_ns"])
                                 for x, e in zip(g["anker_ns"], g["event_id"])], dtype="int64"))
        s = st[(st["condition"] == c) & (st["run"] == r)]
        sperren = vereinige([(int(a), int(b)) for a, b in zip(s["von_ns"], s["bis_ns"])])
        frei, beginn = [], vf
        for von, bis in sperren:
            if von > beginn:
                frei.append((beginn, von))
            beginn = max(beginn, bis)
        if beginn < vt:
            frei.append((beginn, vt))
        k = kz[(kz["condition"] == c) & (kz["run"] == r)]
        b = bl[(bl["condition"] == c) & (bl["run"] == r)]
        folgen = {"a2_kandidat": k.loc[k["generator"] == "cloud_block", "von_ns"],
                  "a2_jeder": b.loc[b["dienst"].map(DIENSTE_A2).fillna(False).astype(bool), "von_ns"]}
        if (b["dienst"] == "tcp_8444").any():
            folgen["a3_kandidat"] = k.loc[k["generator"] == "lp_zyklus", "von_ns"]
            folgen["a3_jeder"] = b.loc[b["dienst"] == "tcp_8444", "von_ns"]
        folgen = {n: np.sort(z.to_numpy(dtype="int64")) for n, z in folgen.items()}
        fvr = fv[(fv["condition"] == c) & (fv["run"] == r) & (fv["anchor_status"] == "ok")]
        for folge, bz in folgen.items():
            for tol in TOLERANZEN_S:
                tol_ns = int(tol * NS)
                echt = treffer(ok, bz, tol_ns)
                je_delta = []
                for d in DELTAS_S:
                    v = ok + int(d * NS)
                    im_fenster = (v >= vf) & (v <= vt)
                    in_sperre = np.zeros(len(v), dtype=bool)
                    for von, bis in sperren:
                        in_sperre |= (v >= von) & (v <= bis)
                    # Nachlauf echter Ereignisse: v in [t_echt - 5 s, t_echt + 40 s] fuer irgendein t_echt
                    im_nachlauf = np.searchsorted(alle, v + int(NACHLAUF_VOR_S * NS), side="right") \
                        > np.searchsorted(alle, v - int(NACHLAUF_NACH_S * NS), side="left")
                    gilt = im_fenster & ~in_sperre & ~im_nachlauf
                    t_ = treffer(v[gilt], bz, tol_ns) if gilt.any() else np.array([], dtype=bool)
                    je_delta.append({"condition": c, "run": r, "konfiguration": konf, "folge": folge, "toleranz_s": tol, "delta_s": d,
                                     "anker_verschoben": int(gilt.sum()), "ausgeschlossen_fenster": int((~im_fenster).sum()),
                                     "ausgeschlossen_sperre": int((im_fenster & in_sperre).sum()),
                                     "ausgeschlossen_nachlauf": int((im_fenster & ~in_sperre & im_nachlauf).sum()),
                                     "mit_folge": int(t_.sum()), "rate": round(float(t_.mean()), 4) if len(t_) else ""})
                deltas_zeilen += je_delta
                raten = [z["rate"] for z in je_delta if z["rate"] != ""]
                vergleich = ""
                if folge == "a3_kandidat" and tol == 0.5:
                    vergleich = int((fvr["a3_versatz_s"] != "").sum() and (fvr.loc[fvr["a3_versatz_s"] != "", "a3_versatz_s"].astype(float).abs() <= 0.5).sum())
                if folge == "a2_kandidat" and tol == 0.5:
                    vergleich = int((fvr["a2_versatz_s"] != "").sum() and (fvr.loc[fvr["a2_versatz_s"] != "", "a2_versatz_s"].astype(float).abs() <= 0.5).sum())
                zeilen.append({"condition": c, "run": r, "konfiguration": konf, "folge": folge, "toleranz_s": tol,
                               "anker_ok": len(ok), "echt_mit_folge": int(echt.sum()), "echt_rate": round(float(echt.mean()), 4) if len(ok) else "",
                               "folgeverkehr_naechster_kandidat_in_tol": vergleich,
                               "gleichverteilt_rate": fenster_anteil(bz, frei, 2 * tol_ns),
                               "verschoben_anker_summe": int(sum(z["anker_verschoben"] for z in je_delta)),
                               "verschoben_mit_folge_summe": int(sum(z["mit_folge"] for z in je_delta)),
                               "verschoben_rate_min": min(raten) if raten else "", "verschoben_rate_median": round(float(np.median(raten)), 4) if raten else "",
                               "verschoben_rate_max": max(raten) if raten else "", "deltas_mit_ankern": len(raten)})
    df, dd = pd.DataFrame(zeilen), pd.DataFrame(deltas_zeilen)
    # Gepoolt je Konfigurationsgruppe: Summen der Treffer und Anker
    gruppen = {"a3_kandidat": [("B+D", ("B", "D"))], "a3_jeder": [("B+D", ("B", "D"))],
               "a2_kandidat": [("C+D", ("C", "D")), ("A+B", ("A", "B"))], "a2_jeder": [("C+D", ("C", "D")), ("A+B", ("A", "B"))]}
    pool = []
    for folge, gl in gruppen.items():
        for name, konfs in gl:
            for tol in TOLERANZEN_S:
                x = df[(df["folge"] == folge) & (df["toleranz_s"] == tol) & df["konfiguration"].isin(konfs)]
                y = dd[(dd["folge"] == folge) & (dd["toleranz_s"] == tol) & dd["konfiguration"].isin(konfs)]
                je_d = y.groupby("delta_s").agg(a=("anker_verschoben", "sum"), m=("mit_folge", "sum"))
                je_d = je_d[je_d["a"] > 0]
                raten = je_d["m"] / je_d["a"]
                gv = pd.to_numeric(x["gleichverteilt_rate"], errors="coerce")
                pool.append({"folge": folge, "gruppe": name, "toleranz_s": tol, "runs": int(len(x)), "anker_ok": int(x["anker_ok"].sum()),
                             "echt_mit_folge": int(x["echt_mit_folge"].sum()),
                             "echt_rate": round(float(x["echt_mit_folge"].sum() / x["anker_ok"].sum()), 4) if x["anker_ok"].sum() else "",
                             "gleichverteilt_rate_median_runs": round(float(gv.median()), 4) if gv.notna().any() else "",
                             "verschoben_anker_summe": int(je_d["a"].sum()), "verschoben_mit_folge_summe": int(je_d["m"].sum()),
                             "verschoben_rate_gepoolt": round(float(je_d["m"].sum() / je_d["a"].sum()), 4) if je_d["a"].sum() else "",
                             "verschoben_rate_min_delta": round(float(raten.min()), 4) if len(raten) else "",
                             "verschoben_rate_max_delta": round(float(raten.max()), 4) if len(raten) else ""})
    pool = pd.DataFrame(pool)
    schreibe(AUS_DIR / "ff1_kontrollverschiebung.csv", df)
    schreibe(AUS_DIR / "ff1_kontrollverschiebung_deltas.csv", dd)
    schreibe(AUS_DIR / "ff1_kontrollverschiebung_gepoolt.csv", pool)
    pd.set_option("display.width", 250)
    print(pool.to_string(index=False))


if __name__ == "__main__":
    main()
