#!/usr/bin/env python3
"""Pruefung der Referenzbildung fuer FF1 (30.10.2026): Long-Poll-API gegen entschluesselten Zigbee.

FRAGE. Die Bewertungsreferenz eval_events.csv nimmt je Run genau eine Meldungsquelle: die API, wo
der lokale Client lief und der Run nicht E7 ist (B/D), sonst den entschluesselten Funk (A/C, E7)
(prepare/build_eval_reference.py, load_reports). Die Anker der Ankertabelle sind dagegen ueberall
Zigbee-Frames (NEW_analysis_captures/analyze_events.py, a_ankertabelle). Ist die gemischte
Ereignismenge ein Problem, und waeren die FF1-Ergebnisse mit einer einheitlichen Zigbee-Referenz
andere?

TEILE
  1  Bestand je Run: Labels, API, Zigbee, tatsaechliche Quelle
  2  Abgleich API <-> Zigbee in allen Runs mit beiden Quellen (Entwicklung; E7 getrennt):
     Paarung je Dienst und Zustand, gierig nach |dt|, in den beiden eingefrorenen Fenstern der
     Pipeline (Abnahme -0,1..1,5 s, build_zigbee_ground_truth.py; Ankertoleranz +-10 s,
     analyze_events.py). Verzug je Dienst, Driftsteigung je Run (Theil-Sen)
  3  Kontrafaktische Referenz: dieselben eingefrorenen Funktionen (match_labels, classify_episodes)
     auf den Zigbee-Meldungen der B/D-Runs, Zeile fuer Zeile gegen eval_events + events_anker
  4  Wirkung: (a) Felder der Ankerzeilen, (b) Zeilen nur in einer Quelle, (c) Nachbarschafts-
     felder der Ankertabelle, (d) Ereignisfenster, Sperrintervalle und Negativfenster (Problem A)
  5  Handlungsprotokoll: jedes Label je Quelle, Abstand, ungelabelte Primaermeldungen,
     sensorseitig unsichtbare Erschuetterungen (Bit schon gesetzt), unbeobachtbares Run-Ende
     fuer Funkverlust in A/C

SELBSTTESTS (Abbruch bei Abweichung): Nachbau der Referenz aus der tatsaechlichen Quelle = eval_events
(alle Ereignisruns); Abnahmezahlen = zahlen.tex (27/234/232/231); Nachbarschaftsfelder mit allen
Zeilen = events_anker; Sperrintervalle = busy_intervals.csv; Negativfenster mit tatsaechlichen Sperren
= windows.csv.

Nichts wird gelernt, keine Regel, Toleranz oder Referenzdatei wird geaendert. E-W-B-GEN und E-COMBI
werden beim Einlesen verworfen und erscheinen in keiner Ausgabe. Ausgabe ausschliesslich unter
pipeline_output/evaluation/ff1/referenzquellen/.

Aufruf aus 02_BL_events/:  python ff1_auswertung/ff1_referenzquellen.py
"""
from __future__ import annotations

import hashlib
import json
import platform
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

BL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BL))
sys.path.insert(0, str(BL / "NEW_analysis_captures"))
sys.path.insert(0, str(BL / "features"))
from utils.configs import (ANALYSIS_NEW_DIR, DATASET_ROOT, E7_BEDINGUNGEN, EVALUATION_DIR,  # noqa: E402
                           FEATURES_DIR, HOLDOUT_BEDINGUNGEN, OUTPUT_ROOT, PREPARED_DIR,
                           PREPARED_ZIGBEE_DIR, STRESSTEST_BEDINGUNGEN)
from prepare.build_eval_reference import (COUPLING_WINDOW_S, classify_episodes,  # noqa: E402
                                          match_labels)
from prepare.build_zigbee_ground_truth import (ABNAHME_DT_MAX_S, ABNAHME_DT_MIN_S,  # noqa: E402
                                               DEVICES)
import build_windows as bw  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

NS = 10**9
AUS = EVALUATION_DIR / "ff1" / "referenzquellen"
GT_DIR = PREPARED_DIR / "ground_truth"
EV_DIR = ANALYSIS_NEW_DIR / "events"
HOLDOUT = frozenset(HOLDOUT_BEDINGUNGEN | STRESSTEST_BEDINGUNGEN)
ZAHLEN_TEX = OUTPUT_ROOT / "thesis" / "zahlen.tex"


def konstante(pfad: Path, name: str) -> float:
    """Eine Zahlkonstante aus einem eingefrorenen Skript lesen, ohne es zu importieren
    (analyze_events und helper_zigbee_ground_truth haben Seiteneffekte beim Import)."""
    m = re.search(rf"^{name}\s*=\s*([0-9.\s*]+?)\s*(#.*)?$", pfad.read_text(encoding="utf-8"), re.M)
    if not m:
        raise SystemExit(f"Konstante {name} nicht in {pfad.name}")
    return float(eval(m.group(1), {"__builtins__": {}}))  # nur Ziffern, Punkt, *, Leerzeichen


ANALYZE_EVENTS = BL / "NEW_analysis_captures" / "analyze_events.py"
HELPER_ZB = BL / "analysis_pipeline" / "prepare" / "helper_zigbee_ground_truth.py"
ANKER_TOLERANZ_S = konstante(ANALYZE_EVENTS, "ANKER_TOLERANZ_NS") / NS      # 10 s
KONTEXT_VOR_NS = int(konstante(ANALYZE_EVENTS, "KONTEXT_VOR_NS"))           # 10 s
KONTEXT_NACH_NS = int(konstante(ANALYZE_EVENTS, "KONTEXT_NACH_NS"))         # 40 s
LOSS_LOOKBACK_S = konstante(HELPER_ZB, "LOSS_LOOKBACK_S")                    # 65 s
PRE_ROLL_NS = int(konstante(BL / "prepare" / "build_busy_intervals.py", "PRE_ROLL_S") * NS)
POST_ROLL_NS = int(konstante(BL / "prepare" / "build_busy_intervals.py", "POST_ROLL_S") * NS)
# Die beiden eingefrorenen Paarungsfenster der Pipeline; kein Fenster wird hier neu gewaehlt.
FENSTER = {"abnahme": (ABNAHME_DT_MIN_S, ABNAHME_DT_MAX_S),
           "ankertoleranz": (-ANKER_TOLERANZ_S, ANKER_TOLERANZ_S)}
ROLLE_DIENST = {"ShutterContact": "contact_vibration", "VibrationSensor": "contact_vibration",
                "LatestMotion": "motion"}
ZIELKLASSE = {"window_open", "window_close", "motion", "shock_standalone"}
VERGLEICH = ["event_class", "event_role", "ereignisart", "origin", "label_action", "label_trial",
             "label_epoch_ns", "onset_frame", "primaer_frame", "prev_contact_state"]


def ereignisart(klasse: str, rolle: str) -> str:
    """Wie analyze_events.ereignisart (gegen events_anker geprueft)."""
    if rolle == "restore":
        return "folge_restore"
    if klasse.startswith("shock_from_"):
        return "folge_induziert"
    return "primaer"


def lies_gt(name: str) -> pd.DataFrame:
    """GT-Tabelle lesen und Holdout/Stresstest sofort verwerfen (Dateireihenfolge bleibt)."""
    d = pd.read_csv(GT_DIR / name, keep_default_na=False, dtype=str)
    return d[~d["condition"].isin(HOLDOUT)].reset_index(drop=True)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def schreibe(name: str, df: pd.DataFrame) -> None:
    if "condition" in df.columns and set(df["condition"]) & HOLDOUT:
        raise SystemExit(f"{name}: Holdout/Stresstest in der Ausgabe")
    AUS.mkdir(parents=True, exist_ok=True)
    df.to_csv(AUS / name, index=False, encoding="utf-8", lineterminator="\n")
    print(f"   geschrieben: {name} ({len(df)} Zeilen)")


def theil_sen(x: np.ndarray, y: np.ndarray) -> float:
    i, j = np.triu_indices(len(x), 1)
    dx = x[j] - x[i]
    ok = dx != 0
    return float(np.median((y[j] - y[i])[ok] / dx[ok]))


def stat(werte, praefix: str) -> dict:
    w = np.asarray(list(werte), dtype=float)
    if not len(w):
        return {f"{praefix}_n": 0}
    return {f"{praefix}_n": len(w), f"{praefix}_min": round(w.min(), 3),
            f"{praefix}_p05": round(np.percentile(w, 5), 3), f"{praefix}_median": round(np.median(w), 3),
            f"{praefix}_p95": round(np.percentile(w, 95), 3), f"{praefix}_max": round(w.max(), 3)}


# =============================================================================
# EINLESEN
# =============================================================================

ri = pd.read_csv(PREPARED_DIR / "run_index.csv", keep_default_na=False, dtype=str)
ri = ri[(ri["usable"] == "True") & ~ri["condition"].isin(HOLDOUT)].reset_index(drop=True)
api_alle = lies_gt("api_events.csv")
api = api_alle[api_alle["kind"] == "sensor_report"].copy()
api["t"] = api["received_epoch_ns"].astype("int64")
zb = lies_gt("zigbee_events.csv")
zb = zb[zb["kind"] == "sensor_report"].copy()
zb["t"] = zb["frame_epoch_ns"].astype("int64")
gaps = lies_gt("zigbee_counter_gaps.csv")
labels_alle = lies_gt("events.csv")
labels = labels_alle[labels_alle["kind"] == "sensor_event"].copy()
ev = lies_gt("eval_events.csv")
run_gt = lies_gt("run_gt.csv").set_index(["condition", "run"])
busy = lies_gt("busy_intervals.csv")
anker = pd.read_csv(EV_DIR / "events_anker.csv", keep_default_na=False, dtype=str)
if set(anker["condition"]) & HOLDOUT:
    raise SystemExit("events_anker.csv enthaelt Holdout/Stresstest")

EINGABEN = [GT_DIR / n for n in ("api_events.csv", "zigbee_events.csv", "zigbee_counter_gaps.csv",
                                 "events.csv", "eval_events.csv", "run_gt.csv", "busy_intervals.csv")]
EINGABEN += [PREPARED_DIR / "run_index.csv", EV_DIR / "events_anker.csv",
             FEATURES_DIR / "_windows" / "windows.csv", ZAHLEN_TEX]
VORHER = {str(p.relative_to(BL)): sha(p) for p in EINGABEN}


def konf(c: str) -> str:
    return bw.KONFIGURATION_BASELINE.get(c, c.split("-")[-1] if c.startswith("E-") else "")


runs = pd.DataFrame({"condition": ri["condition"], "run": ri["run"]})
runs["art"] = np.where(runs["condition"].str.startswith("B-"), "baseline", "ereignis")
runs["rolle"] = np.where(runs["condition"].isin(E7_BEDINGUNGEN), "e7", "entwicklung")
runs["konfiguration"] = [konf(c) for c in runs["condition"]]
runs["hat_api"] = [run_gt.loc[(c, r), "has_longpoll_gt"] == "True" for c, r in
                   zip(runs["condition"], runs["run"])]
KEY = ["condition", "run"]


def je(df: pd.DataFrame, c: str, r: str) -> pd.DataFrame:
    return df[(df["condition"] == c) & (df["run"] == r)]


# =============================================================================
# 1  BESTAND
# =============================================================================

def teil1() -> pd.DataFrame:
    print("\n1  Bestand je Run")
    zeilen = []
    for x in runs.itertuples(index=False):
        e = je(ev, x.condition, x.run)
        zeilen.append({
            "condition": x.condition, "run": x.run, "rolle": x.rolle, "art": x.art,
            "konfiguration": x.konfiguration, "hat_api": x.hat_api,
            "labels": len(je(labels, x.condition, x.run)),
            "api_sensor": len(je(api, x.condition, x.run)),
            "api_system_unbekannt": len(je(api_alle[api_alle["kind"] != "sensor_report"], x.condition, x.run)),
            "zigbee": len(je(zb, x.condition, x.run)),
            "zigbee_zeit_unsicher": int((je(zb, x.condition, x.run)["zeit_unsicher"] == "True").sum()),
            "zigbee_startannahme": int((je(zb, x.condition, x.run)["startannahme"] == "True").sum()),
            "counter_luecken": int((je(gaps, x.condition, x.run)["art"] == "luecke").sum()),
            "eval_quelle": "|".join(sorted(set(e["reference_source"]))),
            "eval_zeilen": len(e)})
    t = pd.DataFrame(zeilen)
    s = t[t["rolle"] == "entwicklung"].groupby(["art", "hat_api", "eval_quelle"])[
        ["labels", "api_sensor", "zigbee", "eval_zeilen", "counter_luecken"]].agg(["sum", "count"])
    print(s.to_string())
    schreibe("runs.csv", t)
    return t


# =============================================================================
# 2  ABGLEICH API <-> ZIGBEE
# =============================================================================

def paare(a: pd.DataFrame, z: pd.DataFrame, lo: float, hi: float):
    """Je (Dienst, Zustand) gierig nach |dt| = API - Frame, jede Seite hoechstens einmal
    (wie helper_zigbee_ground_truth.py). Rueckgabe: [(api_index, zb_index, dt_s)]."""
    treffer = []
    for sv in sorted(set(zip(a["service"], a["state_value"])) | set(zip(z["service"], z["state_value"]))):
        aa = a[(a["service"] == sv[0]) & (a["state_value"] == sv[1])]
        zz = z[(z["service"] == sv[0]) & (z["state_value"] == sv[1])]
        kand = sorted((abs(dt), i, j, dt) for i, ta in enumerate(aa["t"]) for j, tz in enumerate(zz["t"])
                      for dt in [(ta - tz) / NS] if lo <= dt <= hi)
        ua, uz = set(), set()
        for _, i, j, dt in kand:
            if i in ua or j in uz:
                continue
            ua.add(i)
            uz.add(j)
            treffer.append((aa.index[i], zz.index[j], dt))
    return treffer


def e7_phase(t: int) -> str:
    tl = pd.read_csv(DATASET_ROOT / "events" / "E-V-B" / "run01" / "e7_timeline.csv", dtype=str)
    tl["t"] = (tl["epoch"].astype(float) * NS).astype("int64")
    davor = tl[tl["t"] <= t]
    return davor["phase"].iloc[-1] if len(davor) else "vor_beginn"


def teil2() -> dict:
    print("\n2  Abgleich API <-> Zigbee (Runs mit beiden Quellen)")
    beide = runs[runs["hat_api"]]
    paar_zeilen, offen_zeilen, zaehl = [], [], []
    for x in beide.itertuples(index=False):
        a, z = je(api, x.condition, x.run), je(zb, x.condition, x.run)
        g = je(gaps, x.condition, x.run)
        je_fenster = {f: paare(a, z, lo, hi) for f, (lo, hi) in FENSTER.items()}
        for f, tr in je_fenster.items():
            zaehl.append({"satz": x.rolle, "condition": x.condition, "run": x.run, "fenster": f,
                          "api": len(a), "zigbee": len(z), "gepaart": len(tr)})
        tr = je_fenster["abnahme"]
        weit = {ia: (iz, dt) for ia, iz, dt in je_fenster["ankertoleranz"]}
        for ia, iz, dt in tr:
            paar_zeilen.append({"satz": x.rolle, "condition": x.condition, "run": x.run,
                                "service": a.at[ia, "service"], "state": a.at[ia, "state_value"],
                                "api_ns": int(a.at[ia, "t"]), "zigbee_ns": int(z.at[iz, "t"]),
                                "t_seit_erstem_frame_s": None, "dt_s": round(dt, 4),
                                "device_event_utc": a.at[ia, "device_event_utc"]})
        ga, gz = {ia for ia, _, _ in tr}, {iz for _, iz, _ in tr}
        for ia in a.index.difference(list(ga)):
            t = int(a.at[ia, "t"])
            rolle = ROLLE_DIENST[a.at[ia, "service"]]
            luecke = any(t - LOSS_LOOKBACK_S * NS <= int(v) <= t
                         for v, rr in zip(g["t_vorher_ns"], g["device_role"]) if rr == rolle)
            offen_zeilen.append({"satz": x.rolle, "condition": x.condition, "run": x.run, "quelle": "api",
                                 "service": a.at[ia, "service"], "state": a.at[ia, "state_value"], "t_ns": t,
                                 "erklaerung": "counter_luecke_davor" if luecke else "unerklaert",
                                 "paar_in_ankertoleranz_dt_s": round(weit[ia][1], 3) if ia in weit else ""})
        weit_z = {iz: dt for _, iz, dt in je_fenster["ankertoleranz"]}
        for iz in z.index.difference(list(gz)):
            t = int(z.at[iz, "t"])
            erkl = ("zeit_unsicher" if z.at[iz, "zeit_unsicher"] == "True" else
                    f"e7_phase:{e7_phase(t)}" if x.rolle == "e7" else "unerklaert")
            offen_zeilen.append({"satz": x.rolle, "condition": x.condition, "run": x.run, "quelle": "zigbee",
                                 "service": z.at[iz, "service"], "state": z.at[iz, "state_value"], "t_ns": t,
                                 "erklaerung": erkl,
                                 "paar_in_ankertoleranz_dt_s": round(weit_z[iz], 3) if iz in weit_z else ""})
    pz = pd.DataFrame(paar_zeilen)
    erster = zb.groupby(KEY)["t"].min()
    pz["t_seit_erstem_frame_s"] = [round((z - erster[(c, r)]) / NS, 1)
                                   for c, r, z in zip(pz["condition"], pz["run"], pz["zigbee_ns"])]
    oz, zz = pd.DataFrame(offen_zeilen), pd.DataFrame(zaehl)

    # Selbsttest gegen die Thesis-Zahlen der Abnahme (Entwicklung, ohne Holdout)
    ent = zz[(zz["satz"] == "entwicklung") & (zz["fenster"] == "abnahme")]
    ist = (len(ent), int(ent["api"].sum()), int(ent["zigbee"].sum()), int(ent["gepaart"].sum()))
    tex = ZAHLEN_TEX.read_text(encoding="utf-8")
    soll = tuple(int(re.search(rf"\\newcommand{{\\{n}}}{{(\d+)", tex).group(1))
                 for n in ("NAbnahmeRuns", "NAbnahmeApi", "NAbnahmeAbgeleitet", "NAbnahmeZugeordnet"))
    if ist != soll:
        raise SystemExit(f"SELBSTTEST Abnahme: {ist} != zahlen.tex {soll}")
    print(f"   Selbsttest Abnahme = zahlen.tex: Runs/API/Zigbee/gepaart {ist}")

    zus = zz.groupby(["satz", "fenster"])[["api", "zigbee", "gepaart"]].sum().reset_index()
    print(zus.to_string(index=False))
    verzug = []
    for (satz, s, v), g in pz.groupby(["satz", "service", "state"]):
        verzug.append({"satz": satz, "service": s, "state": v} | stat(g["dt_s"], "dt_s"))
    for satz, g in pz.groupby("satz"):
        verzug.append({"satz": satz, "service": "alle", "state": "alle"} | stat(g["dt_s"], "dt_s"))
    vz = pd.DataFrame(verzug)
    print(vz.to_string(index=False))
    drift = []
    for (satz, c, r), g in pz.groupby(["satz", "condition", "run"]):
        if len(g) >= 5:
            steig = theil_sen(g["t_seit_erstem_frame_s"].to_numpy(float), g["dt_s"].to_numpy(float))
            drift.append({"satz": satz, "condition": c, "run": r, "paare": len(g),
                          "spanne_s": round(g["t_seit_erstem_frame_s"].max() - g["t_seit_erstem_frame_s"].min(), 1),
                          "steigung_ppm": round(steig * 1e6, 1),
                          "dt_median_s": round(g["dt_s"].median(), 3)})
    dr = pd.DataFrame(drift)
    print(f"   Driftsteigung dt ueber Laufzeit (Theil-Sen, Runs mit >= 5 Paaren): median "
          f"{dr['steigung_ppm'].median():.1f} ppm, {dr['steigung_ppm'].min():.1f} bis {dr['steigung_ppm'].max():.1f}")
    print("   Ohne Gegenstueck (Abnahmefenster):")
    print(oz.to_string(index=False))
    schreibe("abgleich_zaehlung.csv", zz)
    schreibe("abgleich_paare.csv", pz)
    schreibe("abgleich_offen.csv", oz)
    schreibe("abgleich_verzug.csv", vz)
    schreibe("abgleich_drift.csv", dr)
    return {"zaehlung": zus, "offen": oz, "verzug": vz, "drift": dr}


# =============================================================================
# 3  KONTRAFAKTISCHE ZIGBEE-REFERENZ
# =============================================================================

def referenz(cond: str, run: str, meldungen: list[dict], quelle: str) -> pd.DataFrame:
    """Wie build_eval_reference.build() fuer einen Run, mit den eingefrorenen Funktionen."""
    meldungen = sorted(meldungen, key=lambda a: int(a["received_epoch_ns"]))
    lab = [l for l in labels.to_dict("records") if l["condition"] == cond and l["run"] == run]
    zu = match_labels(meldungen, lab)
    ep = classify_episodes(meldungen)
    zeilen = []
    for i, m in enumerate(meldungen):
        l, t = zu.get(i), int(m["received_epoch_ns"])
        zeilen.append({
            "condition": cond, "run": run, "event_id": f"{cond}_{run}_{i + 1:04d}",
            "service": m["service"], "state": m["state_value"],
            "episode_id": (f"{cond}_{run}_e{ep[i]['episode_id']:04d}" if ep[i]["episode_id"] != "" else ""),
            "event_role": ep[i]["event_role"], "event_class": ep[i]["event_class"],
            "prev_contact_state": ep[i]["prev_contact_state"],
            "prev_contact_delta_s": ep[i]["prev_contact_delta_s"],
            "event_epoch_ns": t, "reference_source": quelle,
            "label_action": l["action"] if l else "", "label_trial": l["trial"] if l else "",
            "label_epoch_ns": l["epoch_ns"] if l else "",
            "match_delta_s": round((t - int(l["epoch_ns"])) / NS, 3) if l else "",
            "origin": "labeled" if l else "unlabeled"})
    return pd.DataFrame(zeilen)


def aus_zigbee(c: str, r: str) -> pd.DataFrame:
    z = je(zb, c, r)
    return referenz(c, r, [{"service": s, "state_value": v, "received_epoch_ns": t}
                           for s, v, t in zip(z["service"], z["state_value"], z["frame_epoch_ns"])], "zigbee")


def aus_api(c: str, r: str) -> pd.DataFrame:
    a = je(api, c, r)
    return referenz(c, r, [{"service": s, "state_value": v, "received_epoch_ns": t}
                           for s, v, t in zip(a["service"], a["state_value"], a["received_epoch_ns"])], "api")


def primaer_frame(df: pd.DataFrame, t_spalte: str) -> dict:
    """event_id -> Zeit des Primaerereignisses (Regel aus analyze_events, Abschnitt 'Vorgang')."""
    zeilen = df.to_dict("records")
    beginn = {z["episode_id"]: z for z in zeilen if z["event_role"] != "restore"}
    aus = {}
    for z in zeilen:
        w = z
        art = ereignisart(z["event_class"], z["event_role"])
        if art == "folge_restore" and z["episode_id"] in beginn:
            w = beginn[z["episode_id"]]
        if w is not None and ereignisart(w["event_class"], w["event_role"]) == "folge_induziert":
            gesucht = "window_open" if w["event_class"] == "shock_from_open" else "window_close"
            davor = [x for x in zeilen if x["event_class"] == gesucht and int(x["_ev_t"]) <= int(w["_ev_t"])]
            w = max(davor, key=lambda x: int(x["_ev_t"])) if davor else None
        aus[z["event_id"]] = "" if w is None or w[t_spalte] == "" else str(w[t_spalte])
    return aus


def teil3():
    print("\n3  Kontrafaktische Zigbee-Referenz")
    spalten = ["event_id", "service", "state", "episode_id", "event_role", "event_class",
               "prev_contact_state", "prev_contact_delta_s", "event_epoch_ns", "label_action",
               "label_trial", "label_epoch_ns", "match_delta_s", "origin", "reference_source"]
    ereignisruns = runs[runs["art"] == "ereignis"]
    # Selbsttest: Nachbau aus der tatsaechlichen Quelle reproduziert eval_events in jedem Ereignisrun
    for x in ereignisruns.itertuples(index=False):
        quelle = set(je(ev, x.condition, x.run)["reference_source"])
        nach = aus_api(x.condition, x.run) if quelle == {"api"} else aus_zigbee(x.condition, x.run)
        e = je(ev, x.condition, x.run)[spalten].reset_index(drop=True)
        if not nach[spalten].astype(str).equals(e.astype(str)):
            raise SystemExit(f"SELBSTTEST Nachbau {x.condition}/{x.run} weicht von eval_events ab")
    print(f"   Selbsttest: Nachbau = eval_events in {len(ereignisruns)} Ereignisruns")

    bd = ereignisruns[(ereignisruns["rolle"] == "entwicklung") & ereignisruns["hat_api"]]
    an = anker.set_index("event_id")
    if any(ereignisart(k, r) != a for k, r, a in zip(anker["event_class"], anker["event_role"], anker["ereignisart"])):
        raise SystemExit("SELBSTTEST ereignisart weicht von events_anker ab")
    vergleich, kf_alle = [], []
    for x in bd.itertuples(index=False):
        ist = je(ev, x.condition, x.run).copy()
        ist["anker_ns"] = [an.at[i, "anker_ns"] for i in ist["event_id"]]
        ist["anchor_status"] = [an.at[i, "anchor_status"] for i in ist["event_id"]]
        ist["_ev_t"] = ist["event_epoch_ns"]
        ist["ereignisart"] = [ereignisart(k, r) for k, r in zip(ist["event_class"], ist["event_role"])]
        onset_ist = {e: t for e, t, r in zip(ist["episode_id"], ist["anker_ns"], ist["event_role"]) if r != "restore"}
        ist["onset_frame"] = [onset_ist.get(e, "") if e else "" for e in ist["episode_id"]]
        pf = {i: an.at[i, "primaer_event_id"] for i in ist["event_id"]}
        ist["primaer_frame"] = [an.at[pf[i], "anker_ns"] if pf[i] else "" for i in ist["event_id"]]
        # Kontrolle der eigenen Primaerregel an der Ankertabelle
        eigen = primaer_frame(ist.assign(_ev_t=ist["event_epoch_ns"]), "anker_ns")
        if any(eigen[i] != ist.set_index("event_id").at[i, "primaer_frame"] for i in ist["event_id"]):
            raise SystemExit(f"SELBSTTEST Primaerregel {x.condition}/{x.run}")

        kf = aus_zigbee(x.condition, x.run)
        kf["_ev_t"] = kf["event_epoch_ns"]
        kf["ereignisart"] = [ereignisart(k, r) for k, r in zip(kf["event_class"], kf["event_role"])]
        onset_kf = {e: t for e, t, r in zip(kf["episode_id"], kf["event_epoch_ns"], kf["event_role"]) if r != "restore"}
        kf["onset_frame"] = [str(onset_kf.get(e, "")) if e else "" for e in kf["episode_id"]]
        kf["primaer_frame"] = kf["event_id"].map(primaer_frame(kf, "event_epoch_ns"))
        kf["event_epoch_ns"] = kf["event_epoch_ns"].astype(str)
        kf_alle.append(kf)

        schl_kf = {(s, v, t): i for i, (s, v, t) in enumerate(zip(kf["service"], kf["state"], kf["event_epoch_ns"]))}
        benutzt = set()
        for z in ist.to_dict("records"):
            j = schl_kf.get((z["service"], z["state"], z["anker_ns"])) if z["anker_ns"] else None
            zeile = {"condition": x.condition, "run": x.run, "konfiguration": x.konfiguration,
                     "event_id_ist": z["event_id"], "anchor_status": z["anchor_status"],
                     "service": z["service"], "state": z["state"],
                     "api_ns": z["event_epoch_ns"], "anker_ns": z["anker_ns"]}
            if j is None:
                zeile |= {"status": "nur_api"} | {f"{f}_ist": z[f] for f in VERGLEICH}
                vergleich.append(zeile)
                continue
            benutzt.add(j)
            k = kf.iloc[j]
            zeile |= {"status": "beide", "event_id_kf": k["event_id"],
                      "api_minus_frame_s": round((int(z["event_epoch_ns"]) - int(k["event_epoch_ns"])) / NS, 4),
                      "match_delta_ist_s": z["match_delta_s"], "match_delta_kf_s": k["match_delta_s"],
                      "prev_contact_delta_ist_s": z["prev_contact_delta_s"],
                      "prev_contact_delta_kf_s": k["prev_contact_delta_s"]}
            abw = []
            for f in VERGLEICH:
                zeile[f"{f}_ist"], zeile[f"{f}_kf"] = str(z[f]), str(k[f])
                if str(z[f]) != str(k[f]):
                    abw.append(f)
            zeile["abweichende_felder"] = "|".join(abw)
            zeile["event_id_gleich"] = z["event_id"] == k["event_id"]
            vergleich.append(zeile)
        for j in set(range(len(kf))) - benutzt:
            k = kf.iloc[j]
            vergleich.append({"condition": x.condition, "run": x.run, "konfiguration": x.konfiguration,
                              "status": "nur_zigbee", "event_id_kf": k["event_id"], "service": k["service"],
                              "state": k["state"], "anker_ns": k["event_epoch_ns"]}
                             | {f"{f}_kf": k[f] for f in VERGLEICH})
    v = pd.DataFrame(vergleich)
    beide = v[v["status"] == "beide"]
    print(f"   B/D-Ereignisruns: {len(bd)}; Zeilen ist {int((v['status'] != 'nur_zigbee').sum())}, "
          f"kontrafaktisch {sum(len(k) for k in kf_alle)}")
    print(f"   Status: {v['status'].value_counts().to_dict()}")
    print(f"   beide mit abweichendem Feld: {int((beide['abweichende_felder'] != '').sum())}; "
          f"event_id verschoben: {int((~beide['event_id_gleich'].astype(bool)).sum())}")
    print(f"   API minus Frame (beide): {stat(beide['api_minus_frame_s'], 'dt')}")
    md = pd.to_numeric(beide["match_delta_ist_s"], errors="coerce") - pd.to_numeric(beide["match_delta_kf_s"], errors="coerce")
    print(f"   Verschiebung des Label-Abstands ist - kf (gelabelt): {stat(md.dropna(), 'd')}")
    print(v[v["status"] != "beide"].dropna(axis=1, how="all").to_string(index=False))
    schreibe("kontrafaktisch_vergleich.csv", v)
    return v, pd.concat(kf_alle, ignore_index=True)


# =============================================================================
# 4  WIRKUNG
# =============================================================================

def nachbarn(zeilen: list[dict]) -> dict:
    """p_bis_ns, episode_bis_ns, n_abhaengig, n_konkurrierend je Ankerzeile (Formeln aus
    analyze_events.a_ankertabelle). zeilen: dicts mit event_id, _t, primaer_event_id, anker_ns."""
    aus = {}
    for r in zeilen:
        if r["anker_ns"] == "":
            continue
        t0 = int(r["anker_ns"])
        von, bis = t0 - KONTEXT_VOR_NS, t0 + KONTEXT_NACH_NS
        andere = [x for x in zeilen if x is not r and von < x["_t"] < bis]
        eigene = [x for x in andere if x["primaer_event_id"] == r["primaer_event_id"] and r["primaer_event_id"] != ""]
        fremde = [x for x in andere if x not in eigene]
        danach = sorted(x["_t"] - t0 for x in andere if x["_t"] > t0)
        fremd_danach = sorted(x["_t"] - t0 for x in fremde if x["_t"] > t0)
        aus[r["event_id"]] = {
            "p_bis_ns": str(int(min(danach[0] if danach else KONTEXT_NACH_NS, KONTEXT_NACH_NS))),
            "episode_bis_ns": str(int(min(fremd_danach[0] if fremd_danach else KONTEXT_NACH_NS, KONTEXT_NACH_NS))),
            "n_abhaengig": str(len(eigene)), "n_konkurrierend": str(len(fremde))}
    return aus


def teil4(v: pd.DataFrame, kf: pd.DataFrame) -> dict:
    print("\n4  Wirkung auf nachgelagerte Groessen")
    ergebnis = {}
    nur_api = v[v["status"] == "nur_api"]
    # (c) Nachbarschaftsfelder der Ankertabelle mit und ohne die Zeilen, die nur die API kennt
    nb = []
    for (c, r), _ in nur_api.groupby(KEY):
        a = je(anker, c, r)
        zeilen = [{"event_id": z["event_id"], "anker_ns": z["anker_ns"], "primaer_event_id": z["primaer_event_id"],
                   "_t": int(z["anker_ns"]) if z["anker_ns"] else int(z["api_ns"])} for z in a.to_dict("records")]
        mit = nachbarn(zeilen)
        felder = ["p_bis_ns", "episode_bis_ns", "n_abhaengig", "n_konkurrierend"]
        for z in a.to_dict("records"):
            if z["anker_ns"] and any(mit[z["event_id"]][f] != z[f] for f in felder):
                raise SystemExit(f"SELBSTTEST Nachbarschaft {z['event_id']} weicht von events_anker ab")
        weg = set(nur_api[(nur_api["condition"] == c) & (nur_api["run"] == r)]["event_id_ist"])
        ohne = nachbarn([z for z in zeilen if z["event_id"] not in weg])
        for z in a.to_dict("records"):
            if not z["anker_ns"]:
                continue
            d = [f for f in felder if mit[z["event_id"]][f] != ohne[z["event_id"]][f]]
            if d:
                nb.append({"condition": c, "run": r, "event_id": z["event_id"], "event_class": z["event_class"],
                           "event_role": z["event_role"], "ereignisart": z["ereignisart"],
                           "anchor_status": z["anchor_status"], "felder": "|".join(d)}
                          | {f"{f}_ist": mit[z['event_id']][f] for f in d} | {f"{f}_ohne": ohne[z['event_id']][f] for f in d})
    nb = pd.DataFrame(nb)
    print(f"   (c) Selbsttest Nachbarschaftsfelder = events_anker; ohne die nur-API-Zeilen aendern sich "
          f"{len(nb)} Ankerzeilen")
    if len(nb):
        print(nb.to_string(index=False))
    schreibe("wirkung_nachbarschaft.csv", nb)

    # (d1) Ereignisfenster: liegt eine nur-API-Zeit in einem Ereignisfenster?
    w = pd.read_csv(FEATURES_DIR / "_windows" / "windows.csv", keep_default_na=False, dtype=str)
    w = w[~w["condition"].isin(HOLDOUT)]
    treffer = []
    for z in nur_api.itertuples(index=False):
        t = int(z.api_ns)
        g = je(w, z.condition, z.run)
        g = g[(g["kind"] == "ereignis") & (g["start_ns"].astype("int64") <= t) & (g["end_ns"].astype("int64") > t)]
        treffer += [{"event_id_nur_api": z.event_id_ist, "window_id": i} for i in g["window_id"]]
    print(f"   (d1) nur-API-Zeiten in einem Ereignisfenster: {len(treffer)}")
    ergebnis["ereignisfenster_betroffen"] = len(treffer)

    # (d2) Sperrintervalle und Negativfenster, B/D-Ereignisruns der Entwicklung
    bd = runs[(runs["art"] == "ereignis") & (runs["rolle"] == "entwicklung") & runs["hat_api"]]
    lauf = bw.lade_runs()
    lauf = lauf.merge(bd[KEY], on=KEY)

    def sperren(quelle: pd.DataFrame) -> dict:
        aus = {}
        for x in lauf.itertuples(index=False):
            von0, bis0 = x.valid_from_ns, x.valid_to_ns
            iv = [(int(t) - PRE_ROLL_NS, int(t) + POST_ROLL_NS) for t in je(quelle, x.condition, x.run)["event_epoch_ns"]]
            iv += [(int(a) - PRE_ROLL_NS, int(b) + POST_ROLL_NS)
                   for a, b in zip(je(gaps, x.condition, x.run)["t_vorher_ns"], je(gaps, x.condition, x.run)["t_nachher_ns"])]
            aus[(x.condition, x.run)] = sorted((max(a, von0), min(b, bis0)) for a, b in iv if min(b, bis0) > max(a, von0))
        return aus

    ist_sperren = sperren(ev)
    datei = {k: sorted(zip(g["from_ns"].astype("int64"), g["to_ns"].astype("int64")))
             for k, g in busy.groupby(KEY) if k in ist_sperren}
    if any(sorted(ist_sperren[k]) != datei.get(k, []) for k in ist_sperren):
        raise SystemExit("SELBSTTEST Sperrintervalle weichen von busy_intervals.csv ab")
    kf_sperren = sperren(kf.assign(event_epoch_ns=kf["event_epoch_ns"].astype("int64")))
    flaeche = []
    for k in ist_sperren:
        u_ist, u_kf = bw.vereinige(ist_sperren[k]), bw.vereinige(kf_sperren[k])
        flaeche.append({"condition": k[0], "run": k[1],
                        "gesperrt_ist_s": round(sum(b - a for a, b in u_ist) / NS, 3),
                        "gesperrt_kf_s": round(sum(b - a for a, b in u_kf) / NS, 3)})
    fl = pd.DataFrame(flaeche)
    fl["differenz_s"] = (fl["gesperrt_kf_s"] - fl["gesperrt_ist_s"]).round(3)
    print(f"   (d2) Selbsttest Sperrintervalle = busy_intervals.csv ({len(ist_sperren)} Runs); "
          f"gesperrte Flaeche kf - ist: {fl['differenz_s'].sum():.3f} s, Runs mit Unterschied "
          f"{int((fl['differenz_s'] != 0).sum())}")

    meldungen = {}
    for df, sp in ((ev, "event_epoch_ns"), (zb, "frame_epoch_ns"), (api, "received_epoch_ns")):
        for (c, r), g in df.groupby(KEY):
            meldungen.setdefault((c, r), []).extend(g[sp].astype("int64").tolist())
    meldungen = {k: np.array(sorted(t), dtype="int64") for k, t in meldungen.items()}
    sonder = bw.sonderverkehr()

    def negative(sp: dict):
        try:
            f, _, fluss = bw.negativfenster(lauf, sp, meldungen, sonder)
        except ValueError as ex:
            return None, str(ex)
        return pd.DataFrame(f), pd.DataFrame(fluss)

    neg_ist, fluss_ist = negative(ist_sperren)
    soll = w[(w["kind"] == "negativ")].merge(bd[KEY], on=KEY)
    s_ist = set(zip(neg_ist["condition"], neg_ist["run"], neg_ist["herkunft"], neg_ist["start_ns"].astype(str)))
    s_soll = set(zip(soll["condition"], soll["run"], soll["herkunft"], soll["start_ns"]))
    if s_ist != s_soll:
        raise SystemExit(f"SELBSTTEST Negativfenster: Nachbau {len(s_ist)} != windows.csv {len(s_soll)}")
    neg_kf, fluss_kf = negative(kf_sperren)
    if neg_kf is None:
        print(f"   (d2) kontrafaktisch: Abbruch der Negativfenster-Pruefung: {fluss_kf}")
        ergebnis["negativ"] = fluss_kf
        neu = weg = set()
    else:
        s_kf = set(zip(neg_kf["condition"], neg_kf["run"], neg_kf["herkunft"], neg_kf["start_ns"].astype(str)))
        neu, weg = s_kf - s_ist, s_ist - s_kf
    print(f"   (d2) Selbsttest Negativfenster = windows.csv ({len(s_ist)} Fenster in {len(bd)} B/D-Ereignisruns); "
          f"kontrafaktisch neu {len(neu)}, entfallen {len(weg)}")
    nf = pd.DataFrame([{"aenderung": "neu", "condition": c, "run": r, "herkunft": h, "start_ns": s} for c, r, h, s in sorted(neu)]
                      + [{"aenderung": "entfallen", "condition": c, "run": r, "herkunft": h, "start_ns": s} for c, r, h, s in sorted(weg)],
                      columns=["aenderung", "condition", "run", "herkunft", "start_ns"])
    if len(nf):
        print(nf.groupby(["aenderung", "herkunft"]).size().to_string())
    schreibe("wirkung_sperrflaeche.csv", fl)
    schreibe("wirkung_negativfenster.csv", nf)
    ergebnis |= {"negativ_ist": len(s_ist), "negativ_neu": len(neu), "negativ_entfallen": len(weg),
                 "nachbarschaft_geaendert": len(nb)}
    return ergebnis


# =============================================================================
# 5  HANDLUNGSPROTOKOLL UND BLINDE FLECKEN
# =============================================================================

def teil5(kf: pd.DataFrame) -> dict:
    print("\n5  Handlungsprotokoll (labels.csv) und blinde Flecken")
    zeilen = []
    for x in runs[runs["art"] == "ereignis"].itertuples(index=False):
        l = je(labels, x.condition, x.run)
        e = je(ev, x.condition, x.run)
        quellen = {"ist": e}
        if x.hat_api and x.rolle == "entwicklung":
            quellen["zigbee"] = je(kf, x.condition, x.run)
        else:
            quellen["zigbee"] = aus_zigbee(x.condition, x.run)
        if x.hat_api:
            quellen["api"] = aus_api(x.condition, x.run)
        for lab in l.to_dict("records"):
            zeile = {"condition": x.condition, "run": x.run, "rolle": x.rolle, "konfiguration": x.konfiguration,
                     "action": lab["action"], "trial": lab["trial"], "label_epoch_ns": lab["epoch_ns"],
                     "ist_quelle": "|".join(sorted(set(e["reference_source"])))}
            for q, df in quellen.items():
                m = df[(df["label_epoch_ns"].astype(str) == lab["epoch_ns"]) & (df["label_action"] == lab["action"])]
                zeile[f"{q}_zugeordnet"] = len(m) == 1
                zeile[f"{q}_abstand_s"] = m["match_delta_s"].iloc[0] if len(m) == 1 else ""
            zeilen.append(zeile)
    lt = pd.DataFrame(zeilen)
    zus = []
    for (rolle, k, a), g in lt.groupby(["rolle", "konfiguration", "action"]):
        z = {"rolle": rolle, "konfiguration": k, "action": a, "labels": len(g)}
        for q in ("ist", "zigbee", "api"):
            if f"{q}_zugeordnet" in g and g[f"{q}_zugeordnet"].notna().any():
                gg = g[g[f"{q}_zugeordnet"] == True]  # noqa: E712
                z[f"{q}_zugeordnet"] = len(gg)
                z |= stat(pd.to_numeric(gg[f"{q}_abstand_s"]), f"{q}_abstand_s")
        zus.append(z)
    lz = pd.DataFrame(zus)
    print(lz[["rolle", "konfiguration", "action", "labels", "ist_zugeordnet", "zigbee_zugeordnet", "api_zugeordnet",
              "zigbee_abstand_s_min", "zigbee_abstand_s_max", "api_abstand_s_min", "api_abstand_s_max"]].to_string(index=False))
    ohne = lt[~lt["ist_zugeordnet"]]
    print(f"   Labels ohne Meldung in der Ist-Referenz: {len(ohne)}")

    # ungelabelte Primaermeldungen
    prim = ev.assign(ereignisart=[ereignisart(k, r) for k, r in zip(ev["event_class"], ev["event_role"])])
    prim = prim.merge(runs[KEY + ["rolle", "konfiguration"]], on=KEY)
    up = prim[(prim["ereignisart"] == "primaer")].groupby(["rolle", "konfiguration", "event_class", "origin"]).size()
    print("   Primaermeldungen nach Herkunft (Ist-Referenz):")
    print(up.unstack("origin", fill_value=0).to_string())
    ungelabelt = prim[(prim["ereignisart"] == "primaer") & (prim["origin"] == "unlabeled")]

    # Erschuetterung unsichtbar, weil das Bit beim Kontaktwechsel schon gesetzt ist (beide Quellen)
    sicht = []
    for (c, r), z in zb.groupby(KEY):
        z = z.sort_values("t", kind="stable")
        vib = z[(z["service"] == "VibrationSensor") & (z["state_value"] == "VIBRATION_DETECTED")]["t"].to_numpy()
        for k in z[z["service"] == "ShutterContact"].itertuples(index=False):
            aktiv = (int(k.zone_status, 16) >> 1) & 1
            folgt = bool(((vib > k.t) & (vib <= k.t + COUPLING_WINDOW_S * NS)).any())
            gleicher_frame = bool((vib == k.t).any())
            sicht.append({"condition": c, "run": r, "state": k.state_value,
                          "vibrationsbit_beim_kontakt": "gesetzt" if aktiv else "frei",
                          "erschuetterung_im_selben_frame": gleicher_frame,
                          "erschuetterungsmeldung_bis_5s": folgt})
    st = pd.DataFrame(sicht).merge(runs[KEY + ["rolle", "konfiguration"]], on=KEY)
    tab = st.groupby(["rolle", "vibrationsbit_beim_kontakt", "erschuetterung_im_selben_frame",
                      "erschuetterungsmeldung_bis_5s"]).size()
    print("   Kontaktwechsel nach Erschuetterungsbit und folgender Erschuetterungsmeldung (Zigbee):")
    print(tab.to_string())

    # A/C ohne API: unbeobachtbares Run-Ende fuer verlorene Frames (keine spaetere gesicherte Sendung)
    ende = []
    for x in runs[(runs["rolle"] == "entwicklung") & ~runs["hat_api"]].itertuples(index=False):
        f = bw.lade_kanal(PREPARED_ZIGBEE_DIR / x.condition / x.run / f"{x.condition}_{x.run}_ZIGBEE.csv")
        f = f[f["zbee_sec_counter"].astype(str) != ""]
        mit_eui = f[f["zbee_sec_src64"] != ""]
        eui = dict(zip(mit_eui["wpan_src16"], mit_eui["zbee_sec_src64"]))
        f = f.assign(eui=[s if s else eui.get(k, "") for s, k in zip(f["zbee_sec_src64"], f["wpan_src16"])])
        bis = int(ri[(ri["condition"] == x.condition) & (ri["run"] == x.run)]["valid_to_ns"].iloc[0])
        for e, info in DEVICES.items():
            t = f[f["eui"] == e]["epoch_ns"].astype("int64")
            t = t[t <= bis]
            ende.append({"condition": x.condition, "run": x.run, "art": x.art, "geraet": info["role"],
                         "gesicherte_frames": len(t),
                         "letzter_bis_fensterende_s": round((bis - t.max()) / NS, 1) if len(t) else "",
                         "groesster_abstand_s": round(float(np.diff(np.sort(t.to_numpy())).max()) / NS, 1) if len(t) > 1 else ""})
    en = pd.DataFrame(ende)
    print("   A/C-Runs: gesicherte Frames je Geraet und unbeobachtbares Ende (Verlust ohne spaetere Sendung)")
    print(en.to_string(index=False))
    schreibe("labels_je_quelle.csv", lt)
    schreibe("labels_zusammenfassung.csv", lz)
    schreibe("primaer_ungelabelt.csv", ungelabelt[["condition", "run", "event_id", "event_class", "reference_source",
                                                   "event_epoch_ns"]])
    schreibe("sensor_erschuetterung_unsichtbar.csv", st)
    schreibe("ac_unbeobachtbares_ende.csv", en)
    return {"labels": len(lt), "labels_ohne_meldung": len(ohne), "ungelabelte_primaer": len(ungelabelt)}


def main() -> None:
    print(f"Referenzquellen FF1 - Ausgabe {AUS.relative_to(BL)}")
    print(f"Parameter: Fenster {FENSTER}, Kontext -{KONTEXT_VOR_NS / NS:.0f}/+{KONTEXT_NACH_NS / NS:.0f} s, "
          f"Luecke {LOSS_LOOKBACK_S} s, Sperren -{PRE_ROLL_NS / NS:.0f}/+{POST_ROLL_NS / NS:.0f} s")
    t1 = teil1()
    t2 = teil2()
    v, kf = teil3()
    t4 = teil4(v, kf)
    t5 = teil5(kf)
    nachher = {str(p.relative_to(BL)): sha(p) for p in EINGABEN}
    if nachher != VORHER:
        raise SystemExit("Eine Eingabedatei hat sich waehrend des Laufs geaendert")
    try:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=BL, capture_output=True, text=True).stdout.strip()
    except OSError:
        head = ""
    code = [Path(__file__), BL / "prepare" / "build_eval_reference.py", BL / "prepare" / "build_zigbee_ground_truth.py",
            BL / "prepare" / "build_busy_intervals.py", BL / "features" / "build_windows.py", ANALYZE_EVENTS, HELPER_ZB]
    manifest = {
        "erstellt_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "git_head": head,
        "python": platform.python_version(), "pandas": pd.__version__,
        "ausgeschlossen": sorted(HOLDOUT),
        "parameter": {"fenster_s": FENSTER, "kontext_ns": [KONTEXT_VOR_NS, KONTEXT_NACH_NS],
                      "loss_lookback_s": LOSS_LOOKBACK_S, "sperren_ns": [PRE_ROLL_NS, POST_ROLL_NS],
                      "kopplung_s": COUPLING_WINDOW_S},
        "eingaben_sha256": VORHER, "code_sha256": {str(p.relative_to(BL)): sha(p) for p in code},
        "selbsttests": ["Abnahme = zahlen.tex", "Nachbau = eval_events (alle Ereignisruns)", "ereignisart",
                        "Primaerregel = events_anker", "Nachbarschaft = events_anker",
                        "Sperrintervalle = busy_intervals.csv", "Negativfenster = windows.csv"],
        "ergebnis": {"runs": len(t1), "teil4": t4, "teil5": t5,
                     "kontrafaktisch_status": v["status"].value_counts().to_dict(),
                     "beide_abweichend": int((v.loc[v["status"] == "beide", "abweichende_felder"] != "").sum())},
    }
    (AUS / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False, default=str) + "\n",
                                       encoding="utf-8")
    print("   geschrieben: manifest.json")


if __name__ == "__main__":
    main()
