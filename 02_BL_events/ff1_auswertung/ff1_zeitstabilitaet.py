#!/usr/bin/env python3
"""FF1: zeitliche Stabilitaet der tragenden Muster nach Run, Aufnahmetag und Konfiguration (27.10.2026).

Beschreibend, keine Regel, kein Modell. Der Platzhalter S4 der Baseline-Analyse ("August gegen
September") ist nicht implementiert; dieses Skript liest nur eingefrorene Ausgaben und stellt die
Muster, auf denen Erkennung und Korrespondenz beruhen, nebeneinander:
    1. Funklaenge der Primaermeldung      Anteil 52-B-Anker je Run (events_primaersignatur)
    2. Hintergrundtakte                    Long-Poll-Zyklus (tcp_8444 4226|1551, Abstand von Block zu
                                           Block), Lebenszeichen tcp_443 35|31 (Abstand innerhalb der
                                           Verbindung), Poll-Takt je Sensorknoten (Z2 takt_s)
    3. lokale IP-Blocklaengen              A3-Referenznutzlast je Meldungsart und Run (Basis / +781 B)
    4. Zeitversaetze                       Median Block minus Anker (a3_ref_versatz_s), API minus Anker
                                           (api_minus_zigbee_s), Block minus API (a3_ref_minus_api_s)
Ebenen: je Run (mit Tag und Konfiguration); je Tag x Konfiguration (Median, min, max, Zahl der Runs);
Abschnitte innerhalb der Langzeitaufnahmen (B-LONG 24 h, B-LONG-A 12 h) in 60-Minuten-Segmenten.
Schwankung innerhalb einer Aufnahme (Segmente) und Unterschiede zwischen unabhaengigen Aufnahmen
(Tage) stehen getrennt; Segmente einer Aufnahme sind keine unabhaengigen Wiederholungen. Datum und
Konfiguration sind im Versuchsplan vermischt (Tage mit nur einer Konfiguration); ein Datumseffekt
ist deshalb nicht von einem Konfigurationseffekt zu trennen und wird hier nicht kausal gedeutet.

Eingaben (eingefroren): prepared/run_index.csv, analysis_new/events/{events_primaersignatur,
events_anker,events_folgeverkehr,events_eth_blockklassen,events_zigbee_knoten,events_eth_bloecke}.csv,
analysis_new/baseline/{baseline_eth_blockklassen,baseline_zigbee_knoten,baseline_eth_bloecke}.csv,
prepared/zigbee/B-LONG*/run01/*_ZIGBEE.csv (Data Requests fuer die Segmente).
Ausgaben unter pipeline_output/evaluation/ff1/: ff1_zeitstabilitaet_runs.csv (Langformat je Run und
Groesse), ff1_zeitstabilitaet_tage.csv (je Tag x Konfiguration), ff1_zeitstabilitaet_segmente.csv.
Aufruf aus 02_BL_events/:  python ff1_auswertung/ff1_zeitstabilitaet.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ff1_gemeinsam import AUS_DIR, FOLGEVERKEHR, NICHT_ENTWICKLUNG, PRIMAERSIGNATUR, frames_pfad, schreibe  # noqa: E402
from analyse_kern import MAC_DATA_REQUEST  # noqa: E402
from utils.configs import ANALYSIS_NEW_DIR, PREPARED_DIR, ist_entwicklung  # noqa: E402

NS = 1_000_000_000
EV, BL = ANALYSIS_NEW_DIR / "events", ANALYSIS_NEW_DIR / "baseline"
ZIELE = ("window_open", "window_close", "motion", "shock_standalone")
SEGMENT_S = 3600
KONFIG_BASELINE = {"B-A": "A", "B-B": "B", "B-C": "C", "B-D": "D", "B-LONG": "B", "B-LONG-A": "A", "B-SESSION": "B"}
BASIS = {"window_open": 1004, "window_close": 1006, "motion": 1037, "shock_standalone": 1060, "shock_from_open": 1060,
         "shock_from_close": 1060, "restore": 1054}


def main() -> None:
    ri = pd.read_csv(PREPARED_DIR / "run_index.csv")
    ri = ri[ri["condition"].map(ist_entwicklung)]
    tag = {(c, r): str(u)[:10] for c, r, u in zip(ri["condition"], ri["run"], ri["valid_from_utc"])}
    konf = {(c, r): KONFIG_BASELINE.get(c, c.rsplit("-", 1)[-1]) for c, r in zip(ri["condition"], ri["run"])}
    sig = pd.read_csv(PRIMAERSIGNATUR, keep_default_na=False)
    an = pd.read_csv(EV / "events_anker.csv", keep_default_na=False)
    fv = pd.read_csv(FOLGEVERKEHR, keep_default_na=False)
    bk = pd.concat([pd.read_csv(EV / "events_eth_blockklassen.csv", keep_default_na=False),
                    pd.read_csv(BL / "baseline_eth_blockklassen.csv", keep_default_na=False)])
    zk = pd.concat([pd.read_csv(EV / "events_zigbee_knoten.csv", keep_default_na=False),
                    pd.read_csv(BL / "baseline_zigbee_knoten.csv", keep_default_na=False)])
    for d in (sig, an, fv, bk, zk):
        assert set(d["condition"]).isdisjoint(NICHT_ENTWICKLUNG)
    zeilen = []

    def merke(c, r, gruppe, groesse, wert, n, einheit=""):
        if wert == "" or (isinstance(wert, float) and np.isnan(wert)):
            return
        zeilen.append({"condition": c, "run": r, "tag": tag[(c, r)], "konfiguration": konf[(c, r)],
                       "aufnahmeart": "baseline" if c.startswith("B-") else "ereignis", "gruppe": gruppe, "groesse": groesse,
                       "wert": round(float(wert), 4), "n": int(n), "einheit": einheit})

    # 1. Funklaenge der Primaermeldung je Run
    z = sig[(sig["ereignisart"] == "primaer") & sig["event_class"].isin(ZIELE) & (sig["anchor_status"] == "ok") & (sig["frame_len"] != "")]
    for (c, r), g in z.groupby(["condition", "run"]):
        merke(c, r, "funk", "anteil_anker_52B", (g["frame_len"].astype(int) == 52).mean(), len(g))
    # 2. Hintergrundtakte je Run (Umfang ohne_sonderintervalle, robuste Klassen)
    b = bk[(bk["umfang"] == "ohne_sonderintervalle") & (bk["klassenart"] == "robust") & (bk["einheit"] == "block")]
    for (c, r), g in b.groupby(["condition", "run"]):
        x = g[(g["dienst"] == "tcp_8444") & (g["klasse"] == "4226|1551") & (g["abstand_median_s"] != "")]
        if len(x):
            merke(c, r, "takt", "longpoll_zyklus_s", x["abstand_median_s"].iloc[0], x["abstaende"].iloc[0], "s")
        x = g[(g["dienst"] == "tcp_443") & (g["klasse"] == "35|31") & (g["abstand_verb_median_s"] != "")]
        if len(x):
            merke(c, r, "takt", "lebenszeichen_443_s", x["abstand_verb_median_s"].iloc[0], x["abstaende_verb"].iloc[0], "s")
    zq = zk[(zk["umfang"] == "ohne_sonderintervalle") & zk["sender_rolle"].isin(["kontakt", "bewegung"]) & (zk["takt_s"] != "")]
    for (c, r, rolle), g in zq.groupby(["condition", "run", "sender_rolle"]):
        merke(c, r, "takt", f"poll_takt_{rolle}_s", g["takt_s"].iloc[0], g["data_requests"].iloc[0], "s")
    # 3. lokale IP-Blocklaengen je Run und Meldungsart
    f = fv[(fv["anchor_status"] == "ok") & (fv["a3_ref_nutzlast_vom"] != "")].copy()
    f["art"] = np.where(f["ereignisart"] == "folge_restore", "restore", f["event_class"])
    f["nutzlast"] = f["a3_ref_nutzlast_vom"].astype(int)
    f["basis"] = f["art"].map(BASIS)
    f["plus781"] = f["nutzlast"] == f["basis"] + 781
    f["basisnutzlast"] = f["nutzlast"] == f["basis"]
    for (c, r, art), g in f.groupby(["condition", "run", "art"]):
        merke(c, r, "nutzlast", f"anteil_basisnutzlast_{art}", g["basisnutzlast"].mean(), len(g))
        merke(c, r, "nutzlast", f"anteil_plus781_{art}", g["plus781"].mean(), len(g))
    for (c, r), g in f.groupby(["condition", "run"]):
        merke(c, r, "nutzlast", "anteil_basis_oder_plus781_alle", (g["basisnutzlast"] | g["plus781"]).mean(), len(g))
    # 4. Zeitversaetze je Run
    for (c, r), g in fv[(fv["anchor_status"] == "ok") & (fv["a3_ref_versatz_s"] != "")].groupby(["condition", "run"]):
        v = g["a3_ref_versatz_s"].astype(float)
        merke(c, r, "versatz", "block_minus_anker_median_s", v.median(), len(v), "s")
        merke(c, r, "versatz", "block_minus_anker_anteil_in_05", (v.abs() <= 0.5).mean(), len(v))
        merke(c, r, "versatz", "block_minus_api_median_s", g["a3_ref_minus_api_s"].astype(float).median(), len(v), "s")
    for (c, r), g in an[(an["anchor_status"] == "ok") & (an["api_minus_zigbee_s"] != "")].groupby(["condition", "run"]):
        merke(c, r, "versatz", "api_minus_anker_median_s", g["api_minus_zigbee_s"].astype(float).median(), len(g), "s")
    runs_df = pd.DataFrame(zeilen).sort_values(["gruppe", "groesse", "tag", "condition", "run"]).reset_index(drop=True)

    # je Tag x Konfiguration
    tage = (runs_df.groupby(["gruppe", "groesse", "aufnahmeart", "tag", "konfiguration"])
            .agg(runs=("run", "size"), median=("wert", "median"), min=("wert", "min"), max=("wert", "max"), n_summe=("n", "sum")).reset_index())
    tage[["median", "min", "max"]] = tage[["median", "min", "max"]].round(4)
    # Spannweite ueber Tage (gleiche Konfiguration) gegen Spannweite innerhalb eines Tages
    ueber = (tage.groupby(["gruppe", "groesse", "aufnahmeart", "konfiguration"])
             .agg(tage=("tag", "nunique"), runs=("runs", "sum"), median_der_tagesmediane=("median", "median"),
                  spanne_tagesmediane=("median", lambda s: round(float(s.max() - s.min()), 4)),
                  max_spanne_innerhalb_tag=("max", lambda s: 0)).reset_index())
    innen = tage.assign(sp=tage["max"] - tage["min"]).groupby(["gruppe", "groesse", "aufnahmeart", "konfiguration"])["sp"].max().round(4)
    ueber["max_spanne_innerhalb_tag"] = innen.reindex(pd.MultiIndex.from_frame(ueber[["gruppe", "groesse", "aufnahmeart", "konfiguration"]])).to_numpy()
    tage = pd.concat([tage.assign(ebene="tag_x_konfiguration"), ueber.assign(ebene="ueber_tage")], ignore_index=True)

    # Segmente der Langzeitaufnahmen (60 min): Long-Poll-Zyklus, Lebenszeichen, Poll-Takte, 2-h-Bericht
    bloecke = pd.read_csv(BL / "baseline_eth_bloecke.csv", keep_default_na=False)
    seg = []
    for c in ("B-LONG", "B-LONG-A"):
        r = "run01"
        vf = int(ri.loc[(ri["condition"] == c) & (ri["run"] == r), "valid_from_ns"].iloc[0])
        vt = int(ri.loc[(ri["condition"] == c) & (ri["run"] == r), "valid_to_ns"].iloc[0])
        b = bloecke[(bloecke["condition"] == c) & (bloecke["run"] == r)]
        reihen = {}
        x = b[(b["dienst"] == "tcp_8444") & (b["klasse_robust"] == "4226|1551")].sort_values("von_ns")
        if len(x):
            reihen["longpoll_zyklus_s"] = (x["von_ns"].to_numpy(dtype="int64")[1:], np.diff(x["von_ns"].to_numpy(dtype="int64")) / NS)
        x = b[(b["dienst"] == "tcp_443") & (b["klasse_robust"] == "35|31")].sort_values(["verbindung", "von_ns"])
        d = x.groupby("verbindung")["von_ns"].diff().dropna()
        reihen["lebenszeichen_443_s"] = (x.loc[d.index, "von_ns"].to_numpy(dtype="int64"), d.to_numpy(dtype="int64") / NS)
        z = pd.read_csv(frames_pfad(c, r), dtype=str, keep_default_na=False, usecols=["epoch_ns", "wpan_frame_type", "wpan_cmd", "wpan_src16", "frame_len", "wpan_dst16"])
        z["t"] = z["epoch_ns"].astype("int64")
        z = z[(z["t"] >= vf) & (z["t"] <= vt)]
        p = z[(z["wpan_frame_type"] == "0x0003") & (z["wpan_cmd"] == MAC_DATA_REQUEST)]
        for src, g in p.groupby("wpan_src16"):
            t = g["t"].to_numpy(dtype="int64")
            if len(t) > 100:
                reihen[f"poll_takt_{src}_s"] = (t[1:], np.diff(t) / NS)
        for name, (t, w) in reihen.items():
            for k in range(int(np.ceil((vt - vf) / (SEGMENT_S * NS)))):
                a, e = vf + k * SEGMENT_S * NS, min(vf + (k + 1) * SEGMENT_S * NS, vt)
                m = (t >= a) & (t < e)
                if m.sum() >= 3:
                    seg.append({"condition": c, "run": r, "segment": k, "von_h": round(k * SEGMENT_S / 3600, 2), "groesse": name,
                                "median": round(float(np.median(w[m])), 4), "q25": round(float(np.quantile(w[m], 0.25)), 4),
                                "q75": round(float(np.quantile(w[m], 0.75)), 4), "n": int(m.sum())})
    seg_df = pd.DataFrame(seg)
    schreibe(AUS_DIR / "ff1_zeitstabilitaet_runs.csv", runs_df)
    schreibe(AUS_DIR / "ff1_zeitstabilitaet_tage.csv", tage)
    schreibe(AUS_DIR / "ff1_zeitstabilitaet_segmente.csv", seg_df)
    pd.set_option("display.width", 250)
    print(tage[tage["ebene"] == "ueber_tage"].drop(columns=["tag", "median", "min", "max", "n_summe"]).to_string(index=False))
    if len(seg_df):
        print(seg_df.groupby(["condition", "groesse"]).agg(segmente=("segment", "size"), median_min=("median", "min"), median_max=("median", "max")).to_string())


if __name__ == "__main__":
    main()
