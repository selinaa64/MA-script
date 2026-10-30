#!/usr/bin/env python3
"""FF1: dauerhafter Export der A3-Referenzpaarung (Kandidat <-> API-Meldung), 27.10.2026.

Die Ereignisanalyse (NEW_analysis_captures/analyze_events.py, Schritt F) paart je B/D-Run die
A3-Kandidaten des Generators lp_zyklus mit den API-Meldungen des Client-Logs: ein Paar gilt nur,
wenn beide einander die zeitlich naechsten sind (gegenseitige Nachbarschaft); der Schritt bricht
ab, wenn nicht jeder Kandidat und jede Meldung genau einen Partner hat. Die Gegenproben
(Abstand zur naechsten und zweitnaechsten Meldung, Dienst/Zustand gegen Nutzlast) wurden bisher
nur gedruckt. Dieses Skript rechnet dieselbe Paarung aus den eingefrorenen Ausgaben nach und
schreibt sie dauerhaft, einschliesslich ungepaarter und mehrdeutiger Faelle, und prueft sie gegen
events_folgeverkehr.csv (a3_ref_minus_api_s). Zusaetzlich wird dieselbe Regel beschreibend auf
die Baselines mit Long-Poll angewandt (dort gibt es Kandidaten ohne Sensormeldung: Fehlerschleife,
Systemmeldungen); das zeigt, wo die Regel ohne Mengenbilanz und ohne absolute Distanzgrenze
versagen wuerde. Keine Regel wird geaendert; die Distanzgrenze wird nur ausgewertet, nicht angewandt.

Eingaben (eingefroren): analysis_new/events/events_kandidaten_zeitpunkte.csv, events_eth_bloecke.csv,
events_folgeverkehr.csv, events_anker.csv; analysis_new/baseline/baseline_kandidaten_zeitpunkte.csv,
baseline_eth_bloecke.csv; prepared/ground_truth/api_events.csv; prepared/run_index.csv.

Ausgaben unter pipeline_output/evaluation/ff1/:
    ff1_a3_paarung.csv                je Kandidat: Zeiten, naechste/zweitnaechste Meldung, Status
    ff1_a3_paarung_api.csv            je API-Meldung: naechster Kandidat, Status
    ff1_a3_paarung_runs.csv           Mengenbilanz je Run (Kandidaten, Meldungen, Paare, 1:1 erfuellt)
    ff1_a3_paarung_zusammenfassung.csv  Kennzahlen und Wirkung hypothetischer Distanzgrenzen
Aufruf aus 02_BL_events/:  python ff1_auswertung/ff1_a3_paarung.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ff1_gemeinsam import AUS_DIR, FOLGEVERKEHR, GT_DIR, NICHT_ENTWICKLUNG, schreibe  # noqa: E402
from utils.configs import ANALYSIS_NEW_DIR, PREPARED_DIR  # noqa: E402

NS = 1_000_000_000
EV = ANALYSIS_NEW_DIR / "events"
BL = ANALYSIS_NEW_DIR / "baseline"
GRENZEN_S = (0.5, 1.0, 1.5, 2.0, 5.0)        # nur ausgewertet, nicht angewandt


def paare_run(t_k: np.ndarray, t_api: np.ndarray) -> tuple[list[dict], list[dict]]:
    """Gegenseitig naechste Nachbarn, wie analyze_events.f_folgeverkehr."""
    kand, api = [], []
    naechster_api = np.array([int(np.abs(t_api - t).argmin()) if len(t_api) else -1 for t in t_k])
    naechster_kand = np.array([int(np.abs(t_k - t).argmin()) if len(t_k) else -1 for t in t_api])
    for i, t in enumerate(t_k):
        j = naechster_api[i]
        d = np.sort(np.abs(t_api - t)) / NS if len(t_api) else np.array([])
        gegenseitig = j >= 0 and naechster_kand[j] == i
        kand.append({"kandidat_idx": i, "api_idx": int(j) if gegenseitig else -1, "naechste_s": float(d[0]) if len(d) else np.nan,
                     "zweitnaechste_s": float(d[1]) if len(d) > 1 else np.nan,
                     "status": "gepaart" if gegenseitig else ("kandidat_ohne_partner" if j < 0 else "nicht_gegenseitig")})
    for j, t in enumerate(t_api):
        i = naechster_kand[j]
        gegenseitig = i >= 0 and naechster_api[i] == j
        api.append({"api_idx": j, "kandidat_idx": int(i) if gegenseitig else -1,
                    "naechster_kandidat_s": float(abs(t_k[i] - t) / NS) if i >= 0 else np.nan,
                    "status": "gepaart" if gegenseitig else ("meldung_ohne_partner" if i < 0 else "nicht_gegenseitig")})
    return kand, api


def main() -> None:
    ri = pd.read_csv(PREPARED_DIR / "run_index.csv").set_index(["condition", "run"])
    api = pd.read_csv(GT_DIR / "api_events.csv", keep_default_na=False)
    api["t"] = api["received_epoch_ns"].astype("int64")
    fv = pd.read_csv(FOLGEVERKEHR, keep_default_na=False)
    anker = pd.read_csv(EV / "events_anker.csv", keep_default_na=False)
    anker = anker[anker["api_ns"] != ""].copy()
    anker["api_ns"] = anker["api_ns"].astype("int64")
    zeilen_k, zeilen_a, zeilen_r = [], [], []
    for art, kz_pfad, bl_pfad in (("ereignis", EV / "events_kandidaten_zeitpunkte.csv", EV / "events_eth_bloecke.csv"),
                                  ("baseline", BL / "baseline_kandidaten_zeitpunkte.csv", BL / "baseline_eth_bloecke.csv")):
        kz = pd.read_csv(kz_pfad, keep_default_na=False)
        kz = kz[(kz["generator"] == "lp_zyklus") & ~kz["condition"].isin(NICHT_ENTWICKLUNG)]
        bl = pd.read_csv(bl_pfad, keep_default_na=False)
        bl = bl[bl["dienst"] == "tcp_8444"].drop_duplicates(["condition", "run", "von_ns"]).set_index(["condition", "run", "von_ns"])
        laeufe = sorted(set(zip(kz["condition"], kz["run"])) | {(c, r) for c, r in zip(api["condition"], api["run"])
                                                             if (c.startswith("B-") if art == "baseline" else not c.startswith("B-"))
                                                             and c not in NICHT_ENTWICKLUNG and (c, r) in ri.index})
        for c, r in laeufe:
            vf, vt = int(ri.loc[(c, r), "valid_from_ns"]), int(ri.loc[(c, r), "valid_to_ns"])
            k = kz[(kz["condition"] == c) & (kz["run"] == r)].sort_values("von_ns")
            m = api[(api["condition"] == c) & (api["run"] == r) & (api["t"] >= vf) & (api["t"] <= vt)].sort_values("t")
            t_k, t_api = k["von_ns"].to_numpy(dtype="int64"), m["t"].to_numpy(dtype="int64")
            pk, pa = paare_run(t_k, t_api)
            for z in pk:
                i, j = z["kandidat_idx"], z["api_idx"]
                tk = int(t_k[i])
                zeilen_k.append({"aufnahmeart": art, "condition": c, "run": r, "kandidat_ns": tk, "t_rel_s": round((tk - vf) / NS, 3),
                                 "nutzlast_vom": int(bl.loc[(c, r, tk), "nutzlast_vom_controller"]) if (c, r, tk) in bl.index else "",
                                 "folge": k["beschreibung"].iloc[i], "api_ns": int(t_api[j]) if j >= 0 else "",
                                 "kandidat_minus_api_s": round((tk - int(t_api[j])) / NS, 4) if j >= 0 else "",
                                 "api_kind": m["kind"].iloc[j] if j >= 0 else "", "api_service": m["service"].iloc[j] if j >= 0 else "",
                                 "api_state": m["state_value"].iloc[j] if j >= 0 else "",
                                 "naechste_s": round(z["naechste_s"], 4) if not np.isnan(z["naechste_s"]) else "",
                                 "zweitnaechste_s": round(z["zweitnaechste_s"], 4) if not np.isnan(z["zweitnaechste_s"]) else "",
                                 "status": z["status"]})
            for z in pa:
                j, i = z["api_idx"], z["kandidat_idx"]
                ta = int(t_api[j])
                zeilen_a.append({"aufnahmeart": art, "condition": c, "run": r, "api_ns": ta, "t_rel_s": round((ta - vf) / NS, 3),
                                 "api_kind": m["kind"].iloc[j], "api_service": m["service"].iloc[j], "api_state": m["state_value"].iloc[j],
                                 "kandidat_ns": int(t_k[i]) if i >= 0 else "",
                                 "naechster_kandidat_s": round(z["naechster_kandidat_s"], 4) if not np.isnan(z["naechster_kandidat_s"]) else "",
                                 "status": z["status"]})
            n_paare = sum(z["status"] == "gepaart" for z in pk)
            zeilen_r.append({"aufnahmeart": art, "condition": c, "run": r, "kandidaten": len(t_k), "api_meldungen": len(t_api),
                             "api_sensor": int((m["kind"] == "sensor_report").sum()), "api_system": int((m["kind"] != "sensor_report").sum()),
                             "paare": n_paare, "eins_zu_eins": bool(len(t_k) == len(t_api) == n_paare),
                             "kandidaten_ohne_partner": len(t_k) - n_paare, "meldungen_ohne_partner": len(t_api) - n_paare})
    k_df, a_df, r_df = pd.DataFrame(zeilen_k), pd.DataFrame(zeilen_a), pd.DataFrame(zeilen_r)

    # Gegenprobe gegen die eingefrorene Ereignisanalyse: Block minus API je Anker (a3_ref_minus_api_s)
    ref = fv[(fv["a3_ref_minus_api_s"] != "")].copy()
    ref = ref.merge(anker[["event_id", "api_ns"]], on="event_id", validate="one_to_one")
    ev = k_df[(k_df["aufnahmeart"] == "ereignis") & (k_df["status"] == "gepaart")].copy()
    ev["api_ns"] = ev["api_ns"].astype("int64")
    chk = ref.merge(ev[["condition", "run", "api_ns", "kandidat_minus_api_s"]], on=["condition", "run", "api_ns"], how="left", validate="one_to_one")
    abweichung = int((chk["kandidat_minus_api_s"].astype(float) - chk["a3_ref_minus_api_s"].astype(float)).abs().gt(1e-6).sum()
                     + chk["kandidat_minus_api_s"].isna().sum())
    if abweichung:
        raise ValueError(f"Paarung weicht von events_folgeverkehr.csv ab ({abweichung} Anker)")

    ere = r_df[r_df["aufnahmeart"] == "ereignis"]
    gep = ev
    zus = {"ereignisruns_mit_a3": int(len(ere)), "ereignisruns_eins_zu_eins": int(ere["eins_zu_eins"].sum()),
           "kandidaten_ereignis": int(ere["kandidaten"].sum()), "api_ereignis": int(ere["api_meldungen"].sum()),
           "paare_ereignis": int(ere["paare"].sum()), "paare_mit_funkanker_in_folgeverkehr": int(len(ref)),
           "naechste_max_s": round(float(gep["naechste_s"].astype(float).max()), 4),
           "zweitnaechste_min_s": round(float(gep["zweitnaechste_s"].astype(float).min()), 4),
           "kandidat_minus_api_median_s": round(float(gep["kandidat_minus_api_s"].astype(float).median()), 4),
           "kandidat_minus_api_min_s": round(float(gep["kandidat_minus_api_s"].astype(float).min()), 4),
           "kandidat_minus_api_max_s": round(float(gep["kandidat_minus_api_s"].astype(float).max()), 4),
           "gegenprobe_folgeverkehr_abweichungen": abweichung}
    for g in GRENZEN_S:      # hypothetische absolute Distanzgrenze: was ginge verloren, was bliebe mehrdeutig?
        zus[f"paare_verloren_bei_grenze_{g:g}s"] = int((gep["naechste_s"].astype(float) > g).sum())
        zus[f"paare_zweitnaechste_innerhalb_{g:g}s"] = int((gep["zweitnaechste_s"].astype(float) <= g).sum())
    ba = r_df[r_df["aufnahmeart"] == "baseline"]
    bk = k_df[k_df["aufnahmeart"] == "baseline"]
    zus |= {"baselineruns_mit_longpoll": int(len(ba)), "baselineruns_eins_zu_eins": int(ba["eins_zu_eins"].sum()),
            "kandidaten_baseline": int(ba["kandidaten"].sum()), "api_baseline": int(ba["api_meldungen"].sum()),
            "paare_baseline": int(ba["paare"].sum()), "kandidaten_baseline_ohne_partner": int(ba["kandidaten_ohne_partner"].sum()),
            "paare_baseline_naechste_max_s": round(float(bk.loc[bk["status"] == "gepaart", "naechste_s"].astype(float).max()), 4)
            if (bk["status"] == "gepaart").any() else ""}
    schreibe(AUS_DIR / "ff1_a3_paarung.csv", k_df)
    schreibe(AUS_DIR / "ff1_a3_paarung_api.csv", a_df)
    schreibe(AUS_DIR / "ff1_a3_paarung_runs.csv", r_df)
    schreibe(AUS_DIR / "ff1_a3_paarung_zusammenfassung.csv", pd.DataFrame([zus]))
    print(pd.Series(zus).to_string())
    print(r_df.to_string(index=False))


if __name__ == "__main__":
    main()
