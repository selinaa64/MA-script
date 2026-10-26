#!/usr/bin/env python3
"""FF1.1: Frame-Drop-Ablation der A1-Rekonstruktion (Phase 5 der finalen Evaluation, 25.10.2026).

Frage: Welche Zigbee-Frames traegt die Rekonstruktion eines Ereignisses, und was passiert mit der
A1-Meldung (B1_trigger), wenn der Sniffer einzelne Frames oder Gruppen davon nicht sieht?

Verfahren (nichts wird gelernt, keine Regel und keine Schwelle wird geaendert):
    * Streaming-Kern des Replay-Tests Teil 1 (problem_b/replay_test.py): LiveTracker je Run mit den
      Modellen der aeusseren Falte (Schema pooled), in der der Run im Test liegt: LR (wie im Replay-Test),
      dazu RF und die Regel D7 (Erweiterung 25.10.2026, dieselbe Klasse Modelle, dieselben Falten).
      Damit sind alle Vorhersagen out of fold, wie in klassifikation/vorhersagen.csv.
    * Je Ziel-Ereignis (kandidaten_gt.csv, gt_typ ziel:*, ohne GEN/COMBI/E7) wird der Tracker bis kurz
      vor den Kontext des Ereignisses gefahren, sein Zustand kopiert und der Rest des Ereignisfensters
      einmal unveraendert (Basis) und einmal je Manipulation ohne die gewaehlten Frames abgespielt. Der
      Tracker ist kausal; die Basis muss deshalb exakt dem vollen Replay und den eingefrorenen Ausgaben
      (vorhersagen.csv, dedup/meldungen.csv B1_trigger, je Modell) entsprechen, sonst Abbruch.
    * Frametypen im Merkmalskontext K = [t0 - 0,5 s; t0 + 4,5 s) des Ereignisknotens a (wie
      build_features.funkmerkmale, ohne Funkwiederholungen der Aufbereitung):
          primaer_52          der Kandidat selbst (52-B-Datenframe a -> Koordinator bei t0)
          weitere_52          andere 52-B-Datenframes a -> Koordinator
          sensor_daten_sonst  andere Datenframes a -> Koordinator (51 B, 43 B, sonst)
          koordinator_daten   Datenframes Koordinator -> a
          data_requests       MAC Data Requests von a
          acks_data_requests  ACKs mit der MAC-Sequenz eines Data Requests von a (<= 100 ms danach)
    * Szenarien:
          einzel      genau ein Frame des Typs fehlt (jeder Frame des Typs einzeln)
          typ_burst   alle Frames des Typs in K fehlen
          zeit_burst  alle Frames aller Knoten in (t0; t0 + d] fehlen, d = 0,25 / 0,5 / 1 / 2 / 4,5 s
                      (Sensitivitaet: Ausfall des Sniffers direkt nach dem Kandidaten)
    * Ergebnis je Manipulation: erste Root-Entscheidung des Knotens a in [t0 - 0,5 s; t0 + 4,5 s]
      (kann ein anderer Frame sein, wenn der Kandidat fehlt) und ihre B1_trigger-Meldung:
          unveraendert                 gleiche Meldung (gleiche Klasse oder beide keine) vom selben Frame
          gleich_anderer_frame         gleiche Meldung, aber von einem anderen Frame (z. B. Wiederholung)
          klasse_geaendert             Meldung vorher und nachher, andere Klasse
          meldung_verloren             vorher Meldung, nachher keine (kein Root, idle oder unterdrueckt)
          meldung_neu                  vorher keine, nachher eine
      dazu richtig_vorher / richtig_nachher (Meldung = gt_klasse) und die geaenderten Merkmale.

Ausgaben unter pipeline_output/evaluation/ff1/:
    ff1_framedrop_manipulationen.csv   eine Zeile je Ereignis und Manipulation
    ff1_framedrop.csv                  Aggregate je Szenario x Typ (gesamt und je Klasse), mit Streuung ueber Runs
    ff1_framedrop_ereignisse.csv       je Ereignis und Typ: Zahl der Frames in K, kritische Einzelverluste
Aufruf aus 02_BL_events/:  python ff1_auswertung/ff1_framedrop.py
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ff1_gemeinsam import AUS_DIR, KANDIDATEN_GT, MELDUNGEN, NICHT_ENTWICKLUNG, VORHERSAGEN  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "problem_b"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "features"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "models"))
from analyse_kern import ACK_FRIST_NS, KOORDINATOR, MAC_DATA_REQUEST, lies_tabelle  # noqa: E402
from build_candidates import merkmalsspalten  # noqa: E402
from build_folds import FOLDS_CSV  # noqa: E402
from build_windows import NACH_NS, VOR_NS  # noqa: E402
from classify_candidates import Modelle  # noqa: E402
from live_tracker import ENTSCHEIDUNG_NACH_NS, FRAME_FELDER, LiveTracker  # noqa: E402
from utils.configs import FEATURES_DIR, PREPARED_ZIGBEE_DIR  # noqa: E402

SCHEMA = "pooled"
MODELLE = ("lr", "rf", "d7")
TYPEN = ["primaer_52", "weitere_52", "sensor_daten_sonst", "koordinator_daten", "data_requests", "acks_data_requests"]
ZEIT_BURSTS_S = [0.25, 0.5, 1.0, 2.0, 4.5]
NACHLAUF_NS = NACH_NS + 2 * ENTSCHEIDUNG_NACH_NS + 10**9   # Ersatz-Root bis t0 + 4,5 s und dessen Entscheidung
MANIP_CSV = AUS_DIR / "ff1_framedrop_manipulationen.csv"
AGG_CSV = AUS_DIR / "ff1_framedrop.csv"
EREIGNIS_CSV = AUS_DIR / "ff1_framedrop_ereignisse.csv"


def fold_klassifizierer() -> dict[tuple[str, str], dict[str, object]]:
    """Wie replay_test.py Teil 1: je Run die Modelle der Falte, in der er im Test liegt (lr, rf, d7)."""
    spalten = merkmalsspalten()
    folds = pd.DataFrame(lies_tabelle(FOLDS_CSV))
    folds = folds[folds["schema"] == SCHEMA].assign(falte=lambda x: x["falte"].astype(int))
    fenster = pd.read_csv(FEATURES_DIR / f"a1_{SCHEMA}" / "features.csv")
    aus = {}
    for falte in sorted(folds["falte"].unique()):
        f = folds[folds["falte"] == falte]
        train = set(zip(f.loc[f["rolle"] == "train", "condition"], f.loc[f["rolle"] == "train", "run"]))
        modell = Modelle(fenster[[x in train for x in zip(fenster["condition"], fenster["run"])]], spalten, mit_rf=True)
        modell.rf.n_jobs = 1          # nur fuer die Einzelvorhersage; das Ergebnis haengt nicht davon ab

        def lr(werte: list[float], modell=modell) -> str:
            x = modell.skala.transform(modell.imputer.transform(np.array([werte], dtype=float)))
            return str(modell.lr.predict(x)[0])

        def rf(werte: list[float], modell=modell) -> str:
            return str(modell.rf.predict(modell.imputer.transform(np.array([werte], dtype=float)))[0])

        def d7(werte: list[float], modell=modell) -> str:
            return str(modell.d7.sage(pd.DataFrame([werte], columns=spalten))[0])
        for c, r in zip(f.loc[f["rolle"] == "test", "condition"], f.loc[f["rolle"] == "test", "run"]):
            if (c, r) in aus:
                raise ValueError(f"{c}/{r} in mehr als einer Testfalte")
            aus[(c, r)] = {"lr": lr, "rf": rf, "d7": d7}
    return aus


def lade_frames(cond: str, run: str) -> pd.DataFrame:
    z = pd.read_csv(PREPARED_ZIGBEE_DIR / cond / run / f"{cond}_{run}_ZIGBEE.csv", dtype=str, keep_default_na=False,
                    usecols=FRAME_FELDER + ["is_retransmission"])
    z["t"] = z["epoch_ns"].astype("int64")
    z["laenge"] = z["frame_len"].astype(int)
    return z.reset_index(drop=True)


def frametypen(z: pd.DataFrame, adresse: str, t0: int) -> dict[str, np.ndarray]:
    """Indizes der Frames je Typ im Merkmalskontext des Ereignisses."""
    imk = (z["t"] >= t0 - VOR_NS) & (z["t"] < t0 + NACH_NS)
    nicht_wdh = z["is_retransmission"] != "True"
    daten = (z["wpan_frame_type"] == "0x0001") & nicht_wdh
    k2c = daten & (z["wpan_src16"] == adresse) & (z["wpan_dst16"] == KOORDINATOR) & imk
    prim = k2c & (z["t"] == t0) & (z["laenge"] == 52)
    if prim.sum() != 1:
        raise ValueError(f"Kandidat bei {t0} nicht eindeutig ({int(prim.sum())})")
    polls = (z["wpan_frame_type"] == "0x0003") & (z["wpan_cmd"] == MAC_DATA_REQUEST) & (z["wpan_src16"] == adresse) & imk
    acks = []
    ack = z[z["wpan_frame_type"] == "0x0002"]
    for t, seq in zip(z.loc[polls, "t"], z.loc[polls, "wpan_seq_no"]):
        k = ack[(ack["t"] > t) & (ack["t"] <= t + ACK_FRIST_NS) & (ack["wpan_seq_no"] == seq)]
        if len(k):
            acks.append(k.index[0])     # erster passender ACK, wie Funkverkehr (merge_asof forward)
    return {"primaer_52": z.index[prim].to_numpy(),
            "weitere_52": z.index[k2c & ~prim & (z["laenge"] == 52)].to_numpy(),
            "sensor_daten_sonst": z.index[k2c & (z["laenge"] != 52)].to_numpy(),
            "koordinator_daten": z.index[daten & (z["wpan_src16"] == KOORDINATOR) & (z["wpan_dst16"] == adresse) & imk].to_numpy(),
            "data_requests": z.index[polls].to_numpy(),
            "acks_data_requests": np.array(sorted(set(acks)), dtype=int)}


def spiele(basis: LiveTracker, frames: list[dict], von: int, bis: int, weg: set[int], ende_run: bool) -> LiveTracker:
    """Kopie des Trackers, Frames [von, bis) ohne die Indizes in weg."""
    klass = basis.klassifiziere
    basis.klassifiziere = None
    t = copy.deepcopy(basis)
    basis.klassifiziere = t.klassifiziere = klass
    for i in range(von, bis):
        if i not in weg:
            t.frame(frames[i])
    if ende_run:
        t.abschluss()
    return t


def bericht(t: LiveTracker, adresse: str, t0: int, spalten: list[str]) -> dict:
    """Erste Root-Entscheidung des Knotens im Ereignisfenster."""
    adr = {k["kandidat_ns"]: k["_adresse"] for k in t.kandidaten}
    for e in t.entscheidungen:
        ts = e["timestamp_candidate"]
        if adr.get(ts) == adresse and t0 - VOR_NS <= ts <= t0 + NACH_NS:
            return {"root_ns": ts, "vorhersage": e["raw_prediction"], "b1": e["B1_output"],
                    "unterdrueckt": bool(e["B1_unterdrueckt"]), "werte": [e[s] for s in spalten]}
    return {"root_ns": None, "vorhersage": "", "b1": "", "unterdrueckt": False, "werte": None}


def ausgang(b: dict, m: dict) -> str:
    if b["b1"] == m["b1"]:
        return "unveraendert" if b["root_ns"] == m["root_ns"] else "gleich_anderer_frame"
    if b["b1"] and m["b1"]:
        return "klasse_geaendert"
    return "meldung_verloren" if b["b1"] else "meldung_neu"


def main() -> None:
    spalten = merkmalsspalten()
    gt = pd.read_csv(KANDIDATEN_GT, keep_default_na=False)
    gt = gt[~gt["condition"].isin(NICHT_ENTWICKLUNG)]
    gt = gt[gt["gt_typ"].str.startswith("ziel:")].sort_values(["condition", "run", "kandidat_ns"])
    assert not set(gt["condition"]) & set(NICHT_ENTWICKLUNG)
    vor_alle, mel_alle = pd.read_csv(VORHERSAGEN), pd.read_csv(MELDUNGEN)
    modelle = fold_klassifizierer()

    zeilen, ereignisse = [], []
    for name in MODELLE:
        vor = vor_alle[(vor_alle["schema"] == SCHEMA) & (vor_alle["modell"] == name)].set_index("kandidat_id")
        mel = mel_alle[(mel_alle["schema"] == SCHEMA) & (mel_alle["modell"] == name) & (mel_alle["variante"] == "B1_trigger")].set_index("kandidat_id")
        z_, e_ = ablation(name, gt, modelle, vor, mel, spalten)
        zeilen += z_
        ereignisse += e_

    m = pd.DataFrame(zeilen)
    e = pd.DataFrame(ereignisse)
    AUS_DIR.mkdir(parents=True, exist_ok=True)
    m.to_csv(MANIP_CSV, index=False, encoding="utf-8", lineterminator="\n")
    e.to_csv(EREIGNIS_CSV, index=False, encoding="utf-8", lineterminator="\n")
    agg = aggregiere(m)
    agg.to_csv(AGG_CSV, index=False, encoding="utf-8", lineterminator="\n")
    print(f"   {e['kandidat_id'].nunique()} Ereignisse x {len(MODELLE)} Modelle, {len(m)} Manipulationen -> {MANIP_CSV.name}, {AGG_CSV.name}, {EREIGNIS_CSV.name}")
    pd.set_option("display.width", 250)
    print(agg[agg["klasse"] == "alle"].drop(columns=["klasse"]).to_string(index=False))


def ablation(name: str, gt: pd.DataFrame, modelle: dict, vor: pd.DataFrame, mel: pd.DataFrame, spalten: list[str]) -> tuple[list, list]:
    """Alle Manipulationen fuer ein Modell; Basis gegen vollen Replay und eingefrorene Ausgaben geprueft."""
    zeilen, ereignisse = [], []
    for (cond, run), ev in gt.groupby(["condition", "run"], sort=True):
        z = lade_frames(cond, run)
        frames = z[FRAME_FELDER].to_dict("records")
        tz = z["t"].to_numpy()
        # voller Replay zur Kontrolle der Basis
        voll = LiveTracker(modelle[(cond, run)][name], spalten)
        for f in frames:
            voll.frame(f)
        voll.abschluss()
        voll_e = {e["timestamp_candidate"]: e for e in voll.entscheidungen}

        haupt, pos = LiveTracker(modelle[(cond, run)][name], spalten), 0
        for _, g in ev.iterrows():
            t0, kid = int(g["kandidat_ns"]), g["kandidat_id"]
            adresse = z.loc[(z["t"] == t0) & (z["laenge"] == 52) & (z["wpan_frame_type"] == "0x0001")
                            & (z["wpan_dst16"] == KOORDINATOR), "wpan_src16"].iloc[0]
            start = int(np.searchsorted(tz, t0 - VOR_NS - ACK_FRIST_NS))
            while pos < start:                                 # Hauptspur bis vor den Kontext
                haupt.frame(frames[pos])
                pos += 1
            ende = int(np.searchsorted(tz, t0 + NACHLAUF_NS, side="right"))
            ende_run = ende >= len(frames)
            b = bericht(spiele(haupt, frames, start, ende, set(), ende_run), adresse, t0, spalten)
            # Basis = voller Replay = eingefrorene Ausgaben
            ve = voll_e[t0]
            if b["root_ns"] != t0 or b["vorhersage"] != ve["raw_prediction"] or b["b1"] != ve["B1_output"]:
                raise ValueError(f"{kid}: Basis weicht vom vollen Replay ab")
            if b["vorhersage"] != vor.loc[kid, "vorhersage"] or bool(b["b1"]) != bool(mel.loc[kid, "gemeldet"]):
                raise ValueError(f"{kid}: Basis weicht von den eingefrorenen Ausgaben ab")
            typen = frametypen(z, adresse, t0)
            man = [("einzel", ty, [int(i)]) for ty in TYPEN for i in typen[ty]]
            man += [("typ_burst", ty, [int(i) for i in typen[ty]]) for ty in TYPEN if len(typen[ty])]
            man += [("zeit_burst", f"{d:g}s", [int(i) for i in np.where((tz > t0) & (tz <= t0 + int(d * 1e9)))[0]])
                    for d in ZEIT_BURSTS_S]
            kritisch = dict.fromkeys(TYPEN, 0)
            for szen, ty, weg in man:
                m = bericht(spiele(haupt, frames, start, ende, set(weg), ende_run), adresse, t0, spalten) if weg else b
                a = ausgang(b, m)
                geaendert = ([s for s, x, y in zip(spalten, b["werte"], m["werte"]) if not (x == y or (x != x and y != y))]
                             if m["werte"] is not None and m["root_ns"] == t0 else [])
                if szen == "einzel" and a not in ("unveraendert", "gleich_anderer_frame"):
                    kritisch[ty] += 1
                zeilen.append({"modell": name, "kandidat_id": kid, "condition": cond, "run": run, "klasse": g["gt_klasse"], "szenario": szen, "typ": ty,
                               "n_weg": len(weg), "weg_rel_s": ";".join(f"{(tz[i] - t0) / 1e9:.3f}" for i in weg),
                               "basis_b1": b["b1"], "basis_vorhersage": b["vorhersage"],
                               "neu_root_rel_s": "" if m["root_ns"] is None else round((m["root_ns"] - t0) / 1e9, 3),
                               "neu_vorhersage": m["vorhersage"], "neu_b1": m["b1"], "neu_unterdrueckt": m["unterdrueckt"],
                               "ausgang": a, "richtig_vorher": b["b1"] == g["gt_klasse"], "richtig_nachher": m["b1"] == g["gt_klasse"],
                               "geaenderte_merkmale": ";".join(geaendert)})
            ereignisse.append({"modell": name, "kandidat_id": kid, "condition": cond, "run": run, "klasse": g["gt_klasse"],
                               "basis_b1": b["b1"], "richtig": b["b1"] == g["gt_klasse"],
                               **{f"n_{ty}": len(typen[ty]) for ty in TYPEN}, **{f"kritisch_{ty}": kritisch[ty] for ty in TYPEN}})
        print(f"   {name} {cond}/{run}: {len(ev)} Ereignisse")
    return zeilen, ereignisse


def aggregiere(m: pd.DataFrame) -> pd.DataFrame:
    """Je Modell x Szenario x Typ, gesamt und je Klasse. Beim Szenario einzel zaehlt zusaetzlich je
    Ereignis, ob mindestens ein einzelner Verlust die Meldung aendert (kritisches Ereignis)."""
    aus = []
    for (modell, klasse), mk in [((mo, "alle"), x) for mo, x in m.groupby("modell", sort=False)] + list(m.groupby(["modell", "klasse"], sort=False)):
        for (szen, ty), g in mk.groupby(["szenario", "typ"], sort=False):
            n = len(g)
            veraendert = ~g["ausgang"].isin(["unveraendert", "gleich_anderer_frame"])
            je_ereignis = veraendert.groupby(g["kandidat_id"]).any()
            je_run = veraendert.groupby([g["condition"], g["run"]]).any()
            z = {"modell": modell, "szenario": szen, "typ": ty, "klasse": klasse, "ereignisse": int(g["kandidat_id"].nunique()), "manipulationen": n,
                 "frames_weg_median": float(g["n_weg"].median()),
                 **{f"anteil_{a}": round(float((g["ausgang"] == a).mean()), 4) for a in
                    ("unveraendert", "gleich_anderer_frame", "klasse_geaendert", "meldung_verloren", "meldung_neu")},
                 "anteil_meldung_geaendert": round(float(veraendert.mean()), 4),
                 "ereignisse_mit_aenderung": int(je_ereignis.sum()), "runs_mit_aenderung": int(je_run.sum()), "runs": int(len(je_run)),
                 "richtig_vorher": int(g.drop_duplicates("kandidat_id")["richtig_vorher"].sum()),
                 "anteil_richtig_nachher": round(float(g["richtig_nachher"].mean()), 4),
                 "richtig_zu_falsch": int((g["richtig_vorher"] & ~g["richtig_nachher"]).sum()),
                 "falsch_zu_richtig": int((~g["richtig_vorher"] & g["richtig_nachher"]).sum())}
            aus.append(z)
    return pd.DataFrame(aus)


if __name__ == "__main__":
    main()
