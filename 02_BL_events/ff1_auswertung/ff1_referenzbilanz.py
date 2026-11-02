#!/usr/bin/env python3
"""FF1: Daten- und Referenzbilanz je Run und je Referenzmeldung (27.10.2026).

Fuenf Ebenen werden auseinandergehalten und je Run gezaehlt:
    1. physische Ereignislabels          ground_truth/events.csv (kind = sensor_event; run_gt.csv)
    2. Referenzmeldungen                 ground_truth/eval_events.csv (Primaermeldung, Rueckstellung,
                                         induzierte Erschuetterung) -> analysis_new/events/events_anker.csv
    3. beobachtete eindeutige Funkframes Anker mit anchor_status ok / zeit_unsicher / kein_zigbee;
                                         ein Frame kann zwei Referenzzeilen tragen (E-W-B run04 Frame 114,
                                         Zone-Status 0x0032 = CLOSED + VIBRATION_DETECTED: der Frame des
                                         Schliessens fiel in eine Sniffer-Luecke, der naechste Frame des
                                         Geraets traegt beide Bits; beide Anker zeit_unsicher)
    4. API-Referenzmeldungen und         ground_truth/api_events.csv; A3-Kandidaten (lp_zyklus) und
       zugeordnete IP-Bloecke            Referenzpaarung aus events_folgeverkehr.csv
    5. Detektorkandidaten / Vorhersagen  problem_b/kandidaten_gt.csv (A1-Roots), dedup/meldungen.csv

Jede Quote der Arbeit bekommt Zaehler, Nenner, Bezugsmenge und Ausschluesse (ff1_referenzbilanz_quoten.csv).
Fuer Holdout, Stresstest und E7 werden nur Zahlen aus run_index.csv / run_gt.csv ausgewiesen (keine
Einzelmeldungen; Holdout-Protokoll).

Eingaben (eingefroren, nur gelesen): prepared/run_index.csv, ground_truth/{events,eval_events,
zigbee_events,api_events,run_gt,busy_intervals}.csv, analysis_new/events/{events_anker,events_folgeverkehr,
events_kandidaten_zeitpunkte,events_stoerintervalle,events_primaersignatur}.csv, analysis_new/baseline/
{baseline_kandidaten_zeitpunkte,baseline_sonderintervalle}.csv, problem_b/kandidaten_gt.csv,
problem_b/dedup/meldungen.csv.

Ausgaben unter pipeline_output/evaluation/ff1/:
    ff1_referenzbilanz_runs.csv       eine Zeile je Run (alle Runs in run_index.csv, Rolle aus utils/configs.py)
    ff1_referenzbilanz_meldungen.csv  eine Zeile je Referenzmeldung des Entwicklungssatzes mit Zugehoerigkeit
                                      zu jeder Quote bzw. Ausschlussgrund
    ff1_referenzbilanz_quoten.csv     Quoten mit Zaehler, Nenner, Bezugsmenge, Ausschluessen
Aufruf aus 02_BL_events/:  python ff1_auswertung/ff1_referenzbilanz.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ff1_gemeinsam import (AUS_DIR, DEDUP_FEHLALARME, FOLGEVERKEHR, GT_DIR, KANDIDATEN_GT, MELDUNGEN,  # noqa: E402
                           NICHT_ENTWICKLUNG, PRIMAERSIGNATUR, schreibe)
from utils.configs import ANALYSIS_NEW_DIR, PREPARED_DIR, datensatzrolle, ist_entwicklung  # noqa: E402

NS = 1_000_000_000
EV, BL = ANALYSIS_NEW_DIR / "events", ANALYSIS_NEW_DIR / "baseline"
ZIELE = ("window_open", "window_close", "motion", "shock_standalone")
KONFIG_BASELINE = {"B-A": "A", "B-B": "B", "B-C": "C", "B-D": "D", "B-LONG": "B", "B-LONG-A": "A", "B-SESSION": "B"}


def konfiguration(c: str) -> str:
    if c in KONFIG_BASELINE:
        return KONFIG_BASELINE[c]
    if c in ("E-COMBI", "E-W-B-GEN", "E-V-B", "E-V-B-PROBE", "E-C-B", "E-U-B"):
        return "B"
    return c.rsplit("-", 1)[-1]


def vereinigte_dauer_s(intervalle: list[tuple[int, int]], vf: int, vt: int) -> float:
    s = 0
    ende = None
    for von, bis in sorted((max(a, vf), min(b, vt)) for a, b in intervalle):
        if bis <= von:
            continue
        if ende is None or von > ende:
            s += bis - von
            ende = bis
        elif bis > ende:
            s += bis - ende
            ende = bis
    return round(s / NS, 3)


def main() -> None:
    ri = pd.read_csv(PREPARED_DIR / "run_index.csv")
    run_gt = pd.read_csv(GT_DIR / "run_gt.csv", keep_default_na=False).set_index(["condition", "run"])
    events = pd.read_csv(GT_DIR / "events.csv", keep_default_na=False)
    events = events[events["kind"] == "sensor_event"]
    ev = pd.read_csv(GT_DIR / "eval_events.csv", keep_default_na=False)
    zb = pd.read_csv(GT_DIR / "zigbee_events.csv", keep_default_na=False)
    api = pd.read_csv(GT_DIR / "api_events.csv", keep_default_na=False)
    api["t"] = api["received_epoch_ns"].astype("int64")
    busy = pd.read_csv(GT_DIR / "busy_intervals.csv", keep_default_na=False)
    anker = pd.read_csv(EV / "events_anker.csv", keep_default_na=False)
    fv = pd.read_csv(FOLGEVERKEHR, keep_default_na=False).set_index("event_id")
    sig = pd.read_csv(PRIMAERSIGNATUR, keep_default_na=False).set_index("event_id")
    kz = pd.concat([pd.read_csv(EV / "events_kandidaten_zeitpunkte.csv", keep_default_na=False),
                    pd.read_csv(BL / "baseline_kandidaten_zeitpunkte.csv", keep_default_na=False)])
    sonder = pd.concat([pd.read_csv(EV / "events_stoerintervalle.csv", keep_default_na=False),
                        pd.read_csv(BL / "baseline_sonderintervalle.csv", keep_default_na=False)])
    kg = pd.read_csv(KANDIDATEN_GT, keep_default_na=False)
    meld = pd.read_csv(MELDUNGEN, keep_default_na=False)
    fa = pd.read_csv(DEDUP_FEHLALARME, keep_default_na=False)
    assert set(anker["condition"]).isdisjoint(NICHT_ENTWICKLUNG)

    # ------------------------------------------------------------ je Referenzmeldung (Entwicklungssatz)
    zb["frame_key"] = list(zip(zb["condition"], zb["run"], zb["frame_epoch_ns"].astype(str)))
    start_frames = set(zb.loc[zb["startannahme"].astype(str) == "True", "frame_key"])
    mehrfach = anker[anker["anker_ns"] != ""].groupby(["condition", "run", "anker_ns"])["event_id"].transform("size")
    anker["frame_geteilt"] = False
    anker.loc[mehrfach.index, "frame_geteilt"] = (mehrfach > 1).to_numpy()
    zeilen = []
    for r in anker.itertuples(index=False):
        leer = {"a3_sicht_vorhanden": "", "a3_ref_versatz_s": "", "a2_versatz_s": "", "a2_eigener": ""}
        f = fv.loc[r.event_id] if r.event_id in fv.index else leer      # kein_zigbee: keine Zeile in F
        ok = r.anchor_status == "ok"
        ziel = r.ereignisart == "primaer" and r.event_class in ZIELE
        a3_sicht = str(f["a3_sicht_vorhanden"]) == "True"
        a3_ref = f["a3_ref_versatz_s"] != ""
        a3_in = a3_ref and abs(float(f["a3_ref_versatz_s"])) <= 0.5
        a2_kand = f["a2_versatz_s"] != ""
        a2_in = a2_kand and abs(float(f["a2_versatz_s"])) <= 0.5 and str(f["a2_eigener"]) == "True"
        cd = r.konfiguration in ("C", "D")
        zeilen.append({
            "event_id": r.event_id, "condition": r.condition, "run": r.run, "konfiguration": r.konfiguration,
            "event_class": r.event_class, "event_role": r.event_role, "ereignisart": r.ereignisart, "origin": r.origin,
            "reference_source": r.reference_source, "anchor_status": r.anchor_status, "frame_number": r.frame_number,
            "frame_geteilt": bool(r.frame_geteilt),
            "startannahme": (r.condition, r.run, str(r.anker_ns)) in start_frames if r.anker_ns != "" else "",
            "ankerlaenge_52": (int(sig.loc[r.event_id, "frame_len"]) == 52) if r.event_id in sig.index and sig.loc[r.event_id, "frame_len"] != "" else "",
            "api_referenz": r.api_ns != "", "im_stoerintervall": str(r.im_stoerintervall) == "True",
            "zielereignis_ok": bool(ziel and ok),
            "in_a3_quote_228": bool(ok and a3_sicht), "a3_referenzblock": bool(a3_ref), "a3_in_05": bool(a3_in),
            "in_a2_quote_153": bool(ok and cd), "a2_kandidat_5s": bool(a2_kand), "a2_in_05_eigener": bool(a2_in),
            "in_a2_quote_231": bool(ok and not cd),
            "ausschluss_zeitkritisch": "" if ok else r.anchor_status,
            "ausschluss_a3": "" if (ok and a3_sicht) else ("kein_lokaler_client" if not a3_sicht else r.anchor_status),
        })
    m_df = pd.DataFrame(zeilen)

    # ------------------------------------------------------------ je Run
    zeilen = []
    for r in ri.itertuples(index=False):
        c, run = r.condition, r.run
        vf, vt = int(r.valid_from_ns), int(r.valid_to_ns)
        rolle = datensatzrolle(c)
        g = run_gt.loc[(c, run)] if (c, run) in run_gt.index else None
        bz = busy[(busy["condition"] == c) & (busy["run"] == run)]
        a = api[(api["condition"] == c) & (api["run"] == run) & (api["t"] >= vf) & (api["t"] <= vt)]
        z = {"condition": c, "run": run, "rolle": rolle, "entwicklung": ist_entwicklung(c), "konfiguration": konfiguration(c),
             "tag": str(r.valid_from_utc)[:10], "dauer_gueltig_s": round((vt - vf) / NS, 1),
             "dauer_sperrintervalle_s": vereinigte_dauer_s(list(zip(bz["from_ns"].astype("int64"), bz["to_ns"].astype("int64"))), vf, vt),
             "lokaler_client": str(g["has_longpoll_gt"]).strip().lower() == "true" if g is not None else "",
             "labels_physisch": int(g["n_sensor_events"]) if g is not None else "",
             "labels_window_open": int(g["n_window_open"]) if g is not None else "", "labels_window_close": int(g["n_window_close"]) if g is not None else "",
             "labels_motion": int(g["n_motion"]) if g is not None else "", "labels_shock": int(g["n_shock"]) if g is not None else "",
             "referenzmeldungen": int(((ev["condition"] == c) & (ev["run"] == run)).sum()),
             "api_meldungen": len(a), "api_sensor": int((a["kind"] == "sensor_report").sum()), "api_system_unknown": int((a["kind"] != "sensor_report").sum()),
             "zigbee_referenz_startannahme": int(((zb["condition"] == c) & (zb["run"] == run) & (zb["startannahme"].astype(str) == "True")).sum())}
        if ist_entwicklung(c):
            so = sonder[(sonder["condition"] == c) & (sonder["run"] == run)]
            z["dauer_sonderintervalle_s"] = vereinigte_dauer_s(list(zip(so["von_ns"].astype("int64"), so["bis_ns"].astype("int64"))), vf, vt)
            k = kz[(kz["condition"] == c) & (kz["run"] == run)]
            for gen, name in (("zigbee_laenge", "a1"), ("lp_zyklus", "a3"), ("cloud_block", "a2")):
                z[f"kandidaten_{name}"] = int((k["generator"] == gen).sum())
            m = m_df[(m_df["condition"] == c) & (m_df["run"] == run)]
            z |= {"ref_primaer": int((m["ereignisart"] == "primaer").sum()), "ref_restore": int((m["ereignisart"] == "folge_restore").sum()),
                  "ref_induziert": int((m["ereignisart"] == "folge_induziert").sum()),
                  "anker_ok": int((m["anchor_status"] == "ok").sum()), "anker_zeit_unsicher": int((m["anchor_status"] == "zeit_unsicher").sum()),
                  "anker_kein_zigbee": int((m["anchor_status"] == "kein_zigbee").sum()),
                  "frames_eindeutig": int(anker[(anker["condition"] == c) & (anker["run"] == run) & (anker["anker_ns"] != "")]["anker_ns"].nunique()),
                  "zielereignisse_ok": int(m["zielereignis_ok"].sum()),
                  "a3_quote_nenner": int(m["in_a3_quote_228"].sum()), "a3_in_05": int((m["in_a3_quote_228"] & m["a3_in_05"]).sum()),
                  "a2_quote_nenner": int(m["in_a2_quote_153"].sum()), "a2_in_05_eigener": int((m["in_a2_quote_153"] & m["a2_in_05_eigener"]).sum()),
                  "a1_roots": int(((kg["condition"] == c) & (kg["run"] == run) & (kg["r1_rolle"] == "root")).sum()),
                  "a1_meldungen_lr_b1": int(((meld["condition"] == c) & (meld["run"] == run) & (meld["modell"] == "lr")
                                             & (meld["variante"] == "B1_trigger") & (meld["schema"] == "pooled")
                                             & (meld["gemeldet"].astype(str) == "True")).sum())}
        zeilen.append(z)
    r_df = pd.DataFrame(zeilen)

    # ------------------------------------------------------------ Quoten
    e = r_df[r_df["entwicklung"]]
    bd = m_df[m_df["in_a3_quote_228"]]
    fz = fa[(fa["modell"] == "lr") & (fa["variante"] == "B1_trigger") & (fa["schema"] == "pooled")].iloc[0]
    # Ausschlusstexte aus den Rollen gerechnet (01.11.2026; vorher fest eingetragen, galt nur fuer E7 run01)
    nicht_e = r_df[~r_df["entwicklung"]]
    rollen_runs = ", ".join(f"{rolle} {int(n)}" for rolle, n in nicht_e.groupby("rolle").size().items())
    rollen_labels = ", ".join(f"{rolle} {int(n)}" for rolle, n in nicht_e.assign(l=nicht_e["labels_physisch"].replace("", 0).astype(int)).groupby("rolle")["l"].sum().items())
    arten = m_df["ereignisart"].value_counts()
    q = [
        ("runs_entwicklung", int(len(e)), int(len(r_df)), "run_index.csv", f"{rollen_runs} (E-V-B-PROBE nicht im Index)"),
        ("labels_physisch_entwicklung", int(e["labels_physisch"].astype(int).sum()), int(r_df["labels_physisch"].replace("", 0).astype(int).sum()),
         "run_gt.csv, kind = sensor_event", f"{rollen_labels}; B-SESSION hat nur 4 Kontextmarker (App), keine Sensorereignisse"),
        ("referenzmeldungen_entwicklung", int(len(m_df)), int(len(ev)), "eval_events.csv",
         f"{int(arten.get('primaer', 0))} Primaermeldungen + {int(arten.get('folge_restore', 0))} Rueckstellungen + {int(arten.get('folge_induziert', 0))} induzierte Erschuetterungen"),
        ("anker_vorhanden", int((m_df["anchor_status"] != "kein_zigbee").sum()), int(len(m_df)), "events_anker.csv", "2 Meldungen ohne Funkframe (E-W-D run01, Sniffer-Verlust)"),
        ("anker_zeitlich_belastbar", int((m_df["anchor_status"] == "ok").sum()), int(len(m_df)), "events_anker.csv", "4 zeit_unsicher, 2 kein_zigbee"),
        ("frames_eindeutig", int(anker[anker["anker_ns"] != ""].groupby(["condition", "run"])["anker_ns"].nunique().sum()),
         int((m_df["anchor_status"] != "kein_zigbee").sum()), "events_anker.csv", "E-W-B run04 Frame 114 (Zone-Status 0x0032: CLOSED + VIBRATION) traegt zwei Referenzzeilen; der Frame des Schliessens fiel in eine Sniffer-Luecke, beide Anker zeit_unsicher"),
        ("anker_mit_startannahme", int((m_df["startannahme"] == True).sum()), int((m_df["anchor_status"] != "kein_zigbee").sum()),  # noqa: E712
         "zigbee_events.startannahme", "Zustand vor dem ersten Statusframe angenommen, nicht beobachtet"),
        ("zielereignisse_ok", int(m_df["zielereignis_ok"].sum()), int(((m_df["ereignisart"] == "primaer") & m_df["event_class"].isin(ZIELE)).sum()),
         "events_anker.csv", "Primaermeldungen der vier Zielklassen mit Status ok (Nenner der A1-Kennzahlen, 197)"),
        ("a3_koinzidenz_05", int((bd["a3_in_05"]).sum()), int(len(bd)), "events_folgeverkehr.csv, Referenzblock",
         "nur Konfiguration B/D (lokaler Client), nur Anker ok; nicht enthalten: 162 Anker in A/C, 6 unsichere/fehlende; kein Gesamtrecall"),
        ("a3_referenzblock_vorhanden", int(bd["a3_referenzblock"].sum()), int(len(bd)), "events_folgeverkehr.csv", "API-Paarung 1:1 in allen 18 B/D-Runs"),
        ("a2_koinzidenz_05_eigener", int((m_df["in_a2_quote_153"] & m_df["a2_in_05_eigener"]).sum()), int(m_df["in_a2_quote_153"].sum()),
         "events_folgeverkehr.csv, naechster Kandidat", "nur C/D (App verbunden), Anker ok; keine Zustellreferenz auf A2"),
        ("a2_koinzidenz_05_ohne_app", int((m_df["in_a2_quote_231"] & (m_df["a2_kandidat_5s"]) & m_df["a2_in_05_eigener"]).sum()),
         int(m_df["in_a2_quote_231"].sum()), "events_folgeverkehr.csv", "A/B: kein Kandidat in 5 s um einen Anker"),
        ("a1_roots_entwicklung", int(((kg["r1_rolle"] == "root") & ~kg["condition"].isin(NICHT_ENTWICKLUNG)).sum()),
         int((~kg["condition"].isin(NICHT_ENTWICKLUNG)).sum()), "problem_b/kandidaten_gt.csv", "Kandidaten nach R1 (Roots) von allen 52-B-Kandidaten"),
        ("a1_baseline_fehlalarme_lr_b1", int(fz["baseline_fehlalarme"]), "", "problem_b/dedup/fehlalarme.csv",
         f"Fehlalarme des finalen Detektors (LR, B1_trigger) in {fz['baseline_stunden']} h Baseline; die Kandidatenrate KR ist eine andere Groesse"),
    ]
    q_df = pd.DataFrame(q, columns=["quote", "zaehler", "nenner", "quelle", "bezugsmenge_und_ausschluesse"])
    q_df["anteil"] = [round(z / n, 4) if isinstance(z, int) and isinstance(n, int) and n else "" for z, n in zip(q_df["zaehler"], q_df["nenner"])]
    schreibe(AUS_DIR / "ff1_referenzbilanz_runs.csv", r_df)
    schreibe(AUS_DIR / "ff1_referenzbilanz_meldungen.csv", m_df)
    schreibe(AUS_DIR / "ff1_referenzbilanz_quoten.csv", q_df)
    pd.set_option("display.width", 250)
    print(q_df.to_string(index=False))
    print(r_df[r_df["entwicklung"]].groupby("rolle")[["labels_physisch", "referenzmeldungen", "api_meldungen", "kandidaten_a1", "kandidaten_a3", "kandidaten_a2"]]
          .apply(lambda d: d.replace("", 0).astype(int).sum()).to_string())


if __name__ == "__main__":
    main()
