#!/usr/bin/env python3
"""FF1: Faltenstabilitaet der festen Werte - Regeln statt Zahlen (25.10.2026).

Spezifikation (vor der Rechnung festgelegt und freigegeben): ff1_auswertung/README.md, Abschnitt
"Faltenstabilitaet der festen Werte". Jede Regel wird in jeder Falte des Hauptlaufs (Schema pooled,
2 Falten nach Run) nur auf die Trainingsruns angewandt; zusaetzlich, beschreibend, einmal je
ausgelassenem Run (Leave-one-run-out). Verglichen wird mit dem eingefrorenen Wert. Weicht ein Wert ab,
wird seine Wirkung auf die Testfalte bestimmt (Wirkungstabelle). Keine eingefrorene Ausgabe und keine
Regeldatei wird veraendert; Modul-Konstanten werden nur im laufenden Prozess gesetzt und zurueckgesetzt.

    R-1  Kandidatenlaenge (52 B): Laengen, die bei >= 5 % (Variante 1 %) der Zielereignisse der
         Ankerframe haben; dazu Candidate Recall auf den Testzielen.
    R-2  Kontextende (+4,5 s): Maximum des Abstands Anker -> erster weiterer 52-B-Frame desselben
         Knotens bis zum naechsten konkurrierenden Ereignis (ohne Anker einer Rueckstellung),
         + 0,5 s (Variante 0 s), auf 0,5 s aufgerundet.
    R-3  Kopplungstoleranz und Kontextbeginn (+-0,5 s): kleinste symmetrische Toleranz im 0,1-s-Raster,
         bei der >= 98 % (Variante 95 %) der Anker mit A3-Referenzblock ihren Block finden.
    R-4  B1-Rueckstellfenster (29,9-33,6 s): Minimum/Maximum des Abstands Rueckstellung -> ausloesendes
         Ereignis, Untergrenze (min - 0,05 s) auf 0,1 s abgerundet, Obergrenze (max + 0,05 s) auf 0,1 s
         aufgerundet (Variante: Marge 0 s).
    R-5  Blockpause: Sensitivitaet der gelernten Blockpause je Falte und Dienst fuer 3/4/5 Kanten je
         Dekade und Talanteil 0,05/0,1/0,2 %.
    R-6  Austauschluecke (2 s), Nachlaufkette (2 s): Mitte der breitesten Luecke (analyse_kern.
         bestimme_luecke); ACK-Frist (100 ms): Maximum der ACK-Abstaende x 4.

Wirkung bei Abweichung: B1 (R-4) wird mit dem Faltenwert auf den Testruns neu angewandt
(ff1_sensitivitaet.b1_anwenden / b1_kennwerte). Fuer Schwellen auf Abstaenden (R-6, R-3) wird gezaehlt,
wie viele beobachtete Abstaende zwischen eingefrorenem Wert und Faltenwert liegen; null heisst, die
Zuordnung und damit jedes Ergebnis ist identisch.

Ausgaben unter pipeline_output/evaluation/ff1/:
    ff1_faltenstabilitaet.csv          Wert je Regel, Variante und Ebene (Falte 1, Falte 2, alle, LOO min/max)
    ff1_faltenstabilitaet_wirkung.csv  Wirkung je Regel und Falte, wo der Faltenwert abweicht
Aufruf aus 02_BL_events/:  python ff1_auswertung/ff1_faltenstabilitaet.py
"""
from __future__ import annotations

import contextlib
import io
import json
import math
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ff1_gemeinsam import (AUS_DIR, FOLGEVERKEHR, KANDIDATEN_GT, KANDIDATEN_RUNS, NICHT_ENTWICKLUNG, PRIMAERSIGNATUR,  # noqa: E402
                           SCHEMA, VORHERSAGEN, frames_pfad, nur_entwicklung, schreibe)
from ff1_sensitivitaet import b1_anwenden, b1_kennwerte  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "models"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "features"))
import analyse_kern as kern  # noqa: E402
import analyze_baseline as ab  # noqa: E402
import regeln  # noqa: E402
from build_features import NACHLAUF_ABSTAND_NS  # noqa: E402
from build_folds import FOLDS_CSV  # noqa: E402
from build_windows import NACH_NS, VOR_NS  # noqa: E402
from fold_bezug import BEZUG_DIR  # noqa: E402
from utils.configs import ANALYSIS_NEW_DIR, PREPARED_ETH_DIR  # noqa: E402

ANKER = ANALYSIS_NEW_DIR / "events" / "events_anker.csv"
WERTE_CSV = AUS_DIR / "ff1_faltenstabilitaet.csv"
WIRKUNG_CSV = AUS_DIR / "ff1_faltenstabilitaet_wirkung.csv"
ARBEIT = AUS_DIR / "arbeit_faltenstabilitaet"
ZIELE = ("window_open", "window_close", "motion", "shock_standalone")
NS = 1_000_000_000
EINGEFROREN = {"R-1": "52", "R-2": NACH_NS / NS, "R-3": kern.KOPPLUNG_TOLERANZ_S, "R-3 Kontextbeginn": VOR_NS / NS,
               "R-4 von": regeln.RESTORE_VON_NS / NS, "R-4 bis": regeln.RESTORE_BIS_NS / NS,
               "R-6 Austauschluecke": kern.AUSTAUSCH_LUECKE_NS / NS, "R-6 Nachlaufkette": NACHLAUF_ABSTAND_NS / NS,
               "R-6 ACK-Frist": kern.ACK_FRIST_NS / NS}


def still(f, *a):
    with contextlib.redirect_stdout(io.StringIO()):
        return f(*a)


def r(x: float, n: int = 6) -> float:
    return round(float(x), n)


def falten() -> dict[int, dict[str, set]]:
    f = pd.DataFrame(kern.lies_tabelle(FOLDS_CSV))
    f = f[f["schema"] == SCHEMA]
    aus = {}
    for falte, g in f.groupby(f["falte"].astype(int)):
        aus[falte] = {k: set(zip(g.loc[sel, "condition"], g.loc[sel, "run"])) for k, sel in
                      (("train", g["rolle"] == "train"), ("test", g["rolle"] == "test"),
                       ("fit_bezug", g["fit_bezug"] == "True"))}
    return aus


# ----------------------------------------------------------------------------- Daten je Ereignis
def lade_anker() -> pd.DataFrame:
    a = nur_entwicklung(pd.read_csv(ANKER, keep_default_na=False), "events_anker")
    a = a[a["anchor_status"] == "ok"].copy()
    a["anker_ns"] = a["anker_ns"].astype("int64")
    a["lauf"] = list(zip(a["condition"], a["run"]))
    return a


def folge_abstaende(a: pd.DataFrame) -> pd.DataFrame:
    """R-2: je Zielereignis Abstand Anker -> erster weiterer 52-B-Frame desselben Knotens bis zum
    naechsten konkurrierenden Ereignis, ohne Anker einer Rueckstellung (NaN, wenn keiner)."""
    ziele = a[(a["ereignisart"] == "primaer") & a["event_class"].isin(ZIELE)]
    # alle Anker einer Rueckstellung, gleich welchen Status (Spezifikation: "ohne Anker einer Rueckstellung";
    # Korrektur 25.10.: zuerst nur Status ok, dadurch zaehlte eine Rueckstellung mit zeit_unsicher als Folgeframe)
    alle = nur_entwicklung(pd.read_csv(ANKER, keep_default_na=False), "events_anker")
    restore = set(alle.loc[(alle["ereignisart"] == "folge_restore") & (alle["anker_ns"] != ""), "anker_ns"].astype("int64"))
    zeilen = []
    for (c, ru), g in ziele.groupby(["condition", "run"]):
        z = pd.read_csv(frames_pfad(c, ru), dtype=str, keep_default_na=False,
                        usecols=["epoch_ns", "frame_len", "wpan_frame_type", "wpan_src16", "wpan_dst16", "is_retransmission"])
        z["t"] = z["epoch_ns"].astype("int64")
        d = z[(z["wpan_frame_type"] == "0x0001") & (z["frame_len"] == "52") & (z["wpan_dst16"] == kern.KOORDINATOR)
              & (z["is_retransmission"] != "True")]
        for _, e in g.iterrows():
            t0 = int(e["anker_ns"])
            src = d.loc[d["t"] == t0, "wpan_src16"]
            if len(src) != 1:
                raise ValueError(f"{e['event_id']}: Ankerframe nicht eindeutig")
            bis = t0 + int(float(e["episode_bis_ns"]))
            w = d[(d["wpan_src16"] == src.iloc[0]) & (d["t"] > t0) & (d["t"] < bis) & ~d["t"].isin(restore)]
            zeilen.append({"event_id": e["event_id"], "lauf": (c, ru), "klasse": e["event_class"],
                           "abstand_s": (int(w["t"].min()) - t0) / NS if len(w) else np.nan})
    return pd.DataFrame(zeilen)


def restore_abstaende(a: pd.DataFrame) -> pd.DataFrame:
    """R-4: Abstand Rueckstellung -> ausloesendes Ereignis (eigenstaendige Erschuetterung bzw.
    Oeffnen/Schliessen bei induzierter Erschuetterung), ueber die Kette primaer_event_id."""
    alle = nur_entwicklung(pd.read_csv(ANKER, keep_default_na=False), "events_anker").set_index("event_id")
    zeilen = []
    for _, e in a[a["ereignisart"] == "folge_restore"].iterrows():
        x = alle.loc[e["primaer_event_id"]]
        for _ in range(3):
            if x["ereignisart"] == "primaer":
                break
            x = alle.loc[x["primaer_event_id"]]
        if x["ereignisart"] != "primaer" or x["anchor_status"] != "ok":
            continue
        zeilen.append({"event_id": e.name if isinstance(e.name, str) else e["event_id"], "lauf": e["lauf"],
                       "ausloeser": x["event_class"], "abstand_s": (int(e["anker_ns"]) - int(x["anker_ns"])) / NS})
    return pd.DataFrame(zeilen)


# ----------------------------------------------------------------------------- Regeln
def regel_r1(sig: pd.DataFrame, schwelle: float) -> str:
    anteil = sig["frame_len"].value_counts(normalize=True)
    return ";".join(str(int(l)) for l in sorted(anteil[anteil >= schwelle].index))


def regel_r2(ab_s: pd.Series, marge: float) -> float:
    return r(math.ceil(round((ab_s.max() + marge) / 0.5, 9)) * 0.5)


def regel_r3(versatz: pd.Series, quote: float) -> float:
    for tol in np.round(np.arange(0.1, 2.01, 0.1), 1):
        if (versatz.abs() <= tol + 1e-9).mean() >= quote:
            return float(tol)
    return float("nan")


def regel_r4(ab_s: pd.Series, marge: float) -> tuple[float, float]:
    von = math.floor(round((ab_s.min() - marge) / 0.1, 9)) * 0.1
    bis = math.ceil(round((ab_s.max() + marge) / 0.1, 9)) * 0.1
    return r(von, 3), r(bis, 3)


def luecke_mitte(abstaende_je_run: list[np.ndarray]) -> float:
    wert, _ = kern.bestimme_luecke([x for x in abstaende_je_run if len(x)])
    return r(wert, 3) if wert is not None else float("nan")


# ----------------------------------------------------------------------------- R-6 Rohabstaende
def r6_abstaende(laeufe: list[tuple[str, str]]) -> dict[tuple, dict[str, np.ndarray]]:
    """Je Lauf: Abstaende zwischen Frames desselben Knotens (Austausch), zwischen Data Requests eines
    Knotens (Nachlaufkette) und Data Request -> erster ACK gleicher MAC-Sequenz (<= 1 s)."""
    aus = {}
    for c, ru in laeufe:
        z = pd.read_csv(frames_pfad(c, ru), dtype=str, keep_default_na=False,
                        usecols=["epoch_ns", "wpan_frame_type", "wpan_cmd", "wpan_src16", "wpan_dst16", "wpan_seq_no"])
        z["t"] = z["epoch_ns"].astype("int64")
        z = z.sort_values("t", kind="stable")
        knoten = z["wpan_src16"].where(~z["wpan_src16"].isin(["", kern.KOORDINATOR, "0xffff"]), z["wpan_dst16"])
        knoten = knoten.where(~knoten.isin(["", kern.KOORDINATOR, "0xffff"]), "")
        aust = np.concatenate([np.diff(g["t"].to_numpy()) / NS for k, g in z[knoten != ""].groupby(knoten[knoten != ""]) if len(g) > 1] or [np.array([])])
        p = z[(z["wpan_frame_type"] == "0x0003") & (z["wpan_cmd"] == kern.MAC_DATA_REQUEST)]
        nach = np.concatenate([np.diff(g["t"].to_numpy()) / NS for _, g in p.groupby("wpan_src16") if len(g) > 1] or [np.array([])])
        ack = z[z["wpan_frame_type"] == "0x0002"]
        m = pd.merge_asof(p[["t", "wpan_seq_no"]].rename(columns={"t": "tp"}).sort_values("tp"),
                          ack[["t", "wpan_seq_no"]].rename(columns={"t": "ta"}).sort_values("ta"),
                          left_on="tp", right_on="ta", by="wpan_seq_no", direction="forward", tolerance=NS, allow_exact_matches=False)
        aus[(c, ru)] = {"austausch": aust, "nachlauf": nach, "ack": ((m["ta"] - m["tp"]).dropna().to_numpy() / NS)}
    return aus


# ----------------------------------------------------------------------------- R-5 Blockpause
def r5_blockpausen(fa: dict) -> list[dict]:
    if ARBEIT.exists():
        shutil.rmtree(ARBEIT, ignore_errors=True)
    ARBEIT.mkdir(parents=True, exist_ok=True)
    kern.setze_ausgabe(ARBEIT, "fs_")

    def lade():
        b = ab.lade_baselines()
        rueck: dict[str, set[str]] = {}
        for x in b:
            for k, e in kern.lerne_kurzadressen(x.zigbee).items():
                rueck.setdefault(k, set()).update(e)
        for x in b:
            kern.u1_zigbee_einordnen(x, rueck)
            kern.u1_eth_einordnen(x)
        ab.s3_sonderintervalle(b)
        kern.z3_laengen(b)
        return b
    baselines = still(lade)
    name = {(x.condition, x.run): x for x in baselines}
    alt = (kern.TAL_KANTEN, kern.TAL_ANTEIL)
    zeilen = []
    try:
        for falte, sets in fa.items():
            teil = [name[k] for k in sorted(sets["fit_bezug"])]
            ref = json.loads((BEZUG_DIR / f"{SCHEMA}_f{falte}.json").read_text(encoding="utf-8"))["blockpause_s"]
            for je_dekade in (3, 4, 5):
                for anteil in (0.0005, 0.001, 0.002):
                    kern.TAL_KANTEN = 10.0 ** np.arange(-4, 3.01, 1 / je_dekade)
                    kern.TAL_ANTEIL = anteil
                    kern.BEZUG = None
                    kern.GELERNT.clear()
                    still(kern.e2_blockstruktur, teil)
                    for dienst, wert in sorted(kern.GELERNT["blockpause_s"].items()):
                        zeilen.append({"falte": falte, "kanten_je_dekade": je_dekade, "talanteil": anteil, "dienst": dienst,
                                       "blockpause_s": r(wert, 4), "eingefroren_s": r(ref.get(dienst, np.nan), 4)})
    finally:
        kern.TAL_KANTEN, kern.TAL_ANTEIL = alt
        kern.BEZUG = None
        kern.GELERNT.clear()
        shutil.rmtree(ARBEIT, ignore_errors=True)
    t = pd.DataFrame(zeilen)
    std = t[(t["kanten_je_dekade"] == 4) & (t["talanteil"] == 0.001)]
    if not np.allclose(std["blockpause_s"], std["eingefroren_s"], atol=1e-4):
        raise ValueError("R-5 Selbsttest: Blockpause mit den eingefrorenen Parametern weicht vom Bezug der Falte ab")
    return zeilen


# ----------------------------------------------------------------------------- Hauptteil
def main() -> None:
    fa = falten()
    a = lade_anker()
    assert not set(a["condition"]) & set(NICHT_ENTWICKLUNG)
    sig = nur_entwicklung(pd.read_csv(PRIMAERSIGNATUR, keep_default_na=False), "primaersignatur").set_index("event_id")
    ziele = a[(a["ereignisart"] == "primaer") & a["event_class"].isin(ZIELE)]
    zsig = sig.loc[ziele["event_id"]].assign(lauf=ziele["lauf"].to_numpy())
    zsig["frame_len"] = zsig["frame_len"].astype(int)
    fv = nur_entwicklung(pd.read_csv(FOLGEVERKEHR, keep_default_na=False), "folgeverkehr")
    fv = fv[(fv["anchor_status"] == "ok") & (fv["a3_ref_versatz_s"] != "")].copy()
    fv["versatz"] = fv["a3_ref_versatz_s"].astype(float)
    fv["lauf"] = list(zip(fv["condition"], fv["run"]))
    fol = folge_abstaende(a).dropna(subset=["abstand_s"])
    rst = restore_abstaende(a)
    alle_laeufe = sorted({l for s in fa.values() for k in ("train", "test") for l in s[k]})
    basis_laeufe = [l for l in alle_laeufe if l[0].startswith("B-")]
    ereignis_laeufe = sorted(set(a["lauf"]))
    r6 = r6_abstaende(alle_laeufe)

    def werte(laeufe: set) -> dict[str, object]:
        nimm = lambda df: df[df["lauf"].isin(laeufe)]  # noqa: E731
        z, f, v, s = nimm(zsig), nimm(fol), nimm(fv), nimm(rst)
        b = [l for l in laeufe if l[0].startswith("B-")]
        e = [l for l in laeufe if not l[0].startswith("B-")]
        return {("R-1", "5 %"): regel_r1(z, 0.05), ("R-1", "1 %"): regel_r1(z, 0.01),
                ("R-2", "Marge 0,5 s"): regel_r2(f["abstand_s"], 0.5), ("R-2", "Marge 0 s"): regel_r2(f["abstand_s"], 0.0),
                ("R-3", "98 %"): regel_r3(v["versatz"], 0.98), ("R-3", "95 %"): regel_r3(v["versatz"], 0.95),
                ("R-4 von", "Marge 0,05 s"): regel_r4(s["abstand_s"], 0.05)[0], ("R-4 bis", "Marge 0,05 s"): regel_r4(s["abstand_s"], 0.05)[1],
                ("R-4 von", "Marge 0 s"): regel_r4(s["abstand_s"], 0.0)[0], ("R-4 bis", "Marge 0 s"): regel_r4(s["abstand_s"], 0.0)[1],
                ("R-6 Austauschluecke", "Talmitte"): luecke_mitte([r6[l]["austausch"] for l in b]),
                ("R-6 Nachlaufkette", "Talmitte"): luecke_mitte([r6[l]["nachlauf"] for l in e]),
                ("R-6 ACK-Frist", "max x 4"): r(4 * max(float(np.max(r6[l]["ack"])) for l in e if len(r6[l]["ack"])), 4)}

    zeilen = []

    def merke(ebene: str, w: dict) -> None:
        for (regel, var), wert in w.items():
            ein = EINGEFROREN[regel] if regel in EINGEFROREN else EINGEFROREN[regel.split()[0]]
            gleich = (str(wert) == str(ein)) if regel == "R-1" else bool(abs(float(wert) - float(ein)) < 1e-6)
            zeilen.append({"regel": regel, "variante": var, "ebene": ebene, "wert": wert, "eingefroren": ein, "gleich": gleich})

    for falte, sets in fa.items():
        merke(f"falte_{falte}", werte(sets["train"]))
    merke("alle", werte(set(alle_laeufe)))
    loo = [werte(set(alle_laeufe) - {l}) for l in ereignis_laeufe]
    for key in loo[0]:
        vals = [w[key] for w in loo]
        if key[0] == "R-1":
            merke("loo_alle_gleich", {key: vals[0] if len(set(vals)) == 1 else "|".join(sorted(set(map(str, vals))))})
        else:
            merke("loo_min", {key: min(vals)})
            merke("loo_max", {key: max(vals)})
    # R-3 gilt auch fuer den Kontextbeginn (D1 = D6)
    for z in [z for z in zeilen if z["regel"] == "R-3"]:
        zeilen.append({**z, "regel": "R-3 Kontextbeginn", "eingefroren": EINGEFROREN["R-3 Kontextbeginn"],
                       "gleich": bool(abs(float(z["wert"]) - EINGEFROREN["R-3 Kontextbeginn"]) < 1e-6)})
    # R-5
    for b in r5_blockpausen(fa):
        zeilen.append({"regel": "R-5 Blockpause " + b["dienst"], "variante": f"{b['kanten_je_dekade']} je Dekade, {b['talanteil'] * 100:g} %",
                       "ebene": f"falte_{b['falte']}", "wert": b["blockpause_s"], "eingefroren": b["eingefroren_s"],
                       "gleich": bool(abs(b["blockpause_s"] - b["eingefroren_s"]) < 1e-4)})
    werte_df = pd.DataFrame(zeilen)

    # ------------------------------------------------------------------- Wirkung
    wirkung = []
    # Candidate Recall (R-1) auf den Testzielen je Falte
    for falte, sets in fa.items():
        menge = {int(x) for x in werte(sets["train"])[("R-1", "5 %")].split(";")}
        t = zsig[zsig["lauf"].isin(sets["test"])]
        wirkung.append({"regel": "R-1", "falte": falte, "faltenwert": ";".join(map(str, sorted(menge))), "eingefroren": "52",
                        "kennzahl": "candidate_recall_testziele", "eingefroren_ergebnis": 1.0,
                        "falten_ergebnis": r(t["frame_len"].isin(menge).mean(), 4), "anmerkung": f"{len(t)} Testziele"})
    # Schwellen auf Abstaenden: wie viele beobachtete Abstaende liegen zwischen beiden Werten (alle Laeufe)?
    zwischen = {"R-6 Austauschluecke": np.concatenate([r6[l]["austausch"] for l in alle_laeufe]),
                "R-6 Nachlaufkette": np.concatenate([r6[l]["nachlauf"] for l in alle_laeufe]),
                "R-6 ACK-Frist": np.concatenate([r6[l]["ack"] for l in alle_laeufe]),
                "R-3": fv["versatz"].abs().to_numpy()}
    for regel, x in zwischen.items():
        for falte in fa:
            z = werte_df[(werte_df["regel"] == regel) & (werte_df["ebene"] == f"falte_{falte}")].iloc[0]
            if z["gleich"]:
                continue
            lo, hi = sorted((float(z["wert"]), float(z["eingefroren"])))
            n = int(((x > lo) & (x <= hi)).sum())
            wirkung.append({"regel": regel, "falte": falte, "faltenwert": z["wert"], "eingefroren": z["eingefroren"],
                            "kennzahl": "beobachtete_abstaende_zwischen_den_werten", "eingefroren_ergebnis": 0, "falten_ergebnis": n,
                            "anmerkung": "0 = Zuordnung und alle Ergebnisse identisch" if n == 0 else "Zuordnung aendert sich; Ergebnis neu zu rechnen"})
    # R-4: B1 mit dem Faltenwert auf den Testruns
    v = nur_entwicklung(pd.read_csv(VORHERSAGEN), "vorhersagen")
    v = v[(v["schema"] == SCHEMA) & (v["modell"] == "lr")]
    v = v.merge(pd.read_csv(KANDIDATEN_GT, usecols=["kandidat_id", "zweiter_52_vorhanden"]), on="kandidat_id", validate="many_to_one")
    v["lauf"] = list(zip(v["condition"], v["run"]))
    runs = nur_entwicklung(pd.read_csv(KANDIDATEN_RUNS), "kandidaten_runs")
    for falte, sets in fa.items():
        von = werte_df[(werte_df["regel"] == "R-4 von") & (werte_df["variante"] == "Marge 0,05 s") & (werte_df["ebene"] == f"falte_{falte}")].iloc[0]
        bis = werte_df[(werte_df["regel"] == "R-4 bis") & (werte_df["variante"] == "Marge 0,05 s") & (werte_df["ebene"] == f"falte_{falte}")].iloc[0]
        if von["gleich"] and bis["gleich"]:
            continue
        vt = v[v["lauf"].isin(sets["test"])].sort_values(["modell", "condition", "run", "kandidat_ns"]).reset_index(drop=True)
        rt = runs[[x in sets["test"] for x in zip(runs["condition"], runs["run"])]]
        bh = float(rt.loc[rt["aufnahmeart"] == "baseline", "dauer_h"].sum())
        e = b1_kennwerte(b1_anwenden(vt, regeln.RESTORE_VON_NS / NS, regeln.RESTORE_BIS_NS / NS), bh)[0]
        f = b1_kennwerte(b1_anwenden(vt, float(von["wert"]), float(bis["wert"])), bh)[0]
        for k in ("macro_f1", "ziele_richtig_gemeldet", "ziele_unterdrueckt", "restores_unterdrueckt", "fehlalarme_eng", "baseline_fehlalarme"):
            wirkung.append({"regel": "R-4", "falte": falte, "faltenwert": f"{von['wert']}-{bis['wert']} s",
                            "eingefroren": f"{regeln.RESTORE_VON_NS / NS:g}-{regeln.RESTORE_BIS_NS / NS:g} s", "kennzahl": k,
                            "eingefroren_ergebnis": e[k], "falten_ergebnis": f[k], "anmerkung": f"LR, B1_trigger, Testruns der Falte ({e['ziele']} Ziele)"})
    # R-5: wie viele Paketabstaende des Dienstes liegen zwischen kleinster und groesster gelernter Blockpause?
    # (obere Schranke fuer geaenderte Blockgrenzen; Abstaende ueber alle Pakete des Dienstes eines Runs)
    r5 = werte_df[werte_df["regel"].str.startswith("R-5")]
    for dienst, port in (("tcp_8444", "8444"), ("tcp_443", "443")):
        x = r5[r5["regel"] == f"R-5 Blockpause {dienst}"]
        lo, hi = float(x["wert"].min()), float(x["wert"].max())
        n = 0
        for c, ru in alle_laeufe:
            z = pd.read_csv(PREPARED_ETH_DIR / c / ru / f"{c}_{ru}_ETH0.csv", dtype=str,
                            keep_default_na=False, usecols=["epoch_ns", "tcp_srcport", "tcp_dstport"])
            t = np.sort(z.loc[(z["tcp_srcport"] == port) | (z["tcp_dstport"] == port), "epoch_ns"].astype("int64").to_numpy())
            d = np.diff(t) / NS
            n += int(((d > lo) & (d <= hi)).sum())
        wirkung.append({"regel": "R-5", "falte": "beide", "faltenwert": f"{lo:g}-{hi:g} s", "eingefroren": ";".join(map(str, x["eingefroren"].unique())),
                        "kennzahl": f"paketabstaende_{dienst}_zwischen_kleinster_und_groesster_blockpause", "eingefroren_ergebnis": 0,
                        "falten_ergebnis": n, "anmerkung": "obere Schranke fuer geaenderte Blockgrenzen (alle Pakete des Dienstes je Run)"})
    wirk_df = pd.DataFrame(wirkung, columns=["regel", "falte", "faltenwert", "eingefroren", "kennzahl", "eingefroren_ergebnis",
                                             "falten_ergebnis", "anmerkung"])
    schreibe(WERTE_CSV, werte_df)
    schreibe(WIRKUNG_CSV, wirk_df)
    pd.set_option("display.width", 250)
    print(werte_df[werte_df["ebene"].isin(["falte_1", "falte_2", "loo_min", "loo_max", "loo_alle_gleich"])
                   & ~werte_df["regel"].str.startswith("R-5")].to_string(index=False))
    r5 = werte_df[werte_df["regel"].str.startswith("R-5")]
    print(r5.groupby(["regel", "ebene"]).agg(min=("wert", "min"), max=("wert", "max"), eingefroren=("eingefroren", "first"),
                                             alle_gleich=("gleich", "all")).to_string())
    print(wirk_df.to_string(index=False))


if __name__ == "__main__":
    main()
