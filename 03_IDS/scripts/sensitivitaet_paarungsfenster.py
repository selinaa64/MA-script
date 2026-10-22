#!/usr/bin/env python3
"""Sensitivitaet des Paarungsfensters der FF2-Konsistenzpruefung (explorativ, Spezifikation v1 unveraendert).

Aufruf aus 03_IDS/:
    python scripts/sensitivitaet_paarungsfenster.py                 E0 (27 B/D-Runs), vier Hauptzellen
    python scripts/sensitivitaet_paarungsfenster.py --bedingung E-V-B   dieselben Fenster auf E7-Daten (Holdout-Pfad wie run_e7.py)

Fragestellung: Wie empfindlich sind die E0-Entscheidungen gegenueber der OBEREN Fenstergrenze der
kausalen Paarung A1-Root <-> A3-Eintrag? Untergrenze fest -0,5 s (D6), Obergrenze im festen Raster
+0,5 / +1,0 / +1,25 / +1,5 / +1,75 / +2,0 s. Das Raster ist vorab festgelegt (Sensitivitaetspruefung,
keine Optimierung): +0,5 s = symmetrisches D6 der FF1-Fusion; +1,0 s unterhalb der +781-B-Faelle
(bis 1,11 s); +1,25 s zwischen den +781-B-Faellen und dem eingefrorenen Wert; +1,5 s = eingefrorener
Referenzfall; +1,75 s und +2,0 s = Vergroesserung in das Umfeld benachbarter Ereignisse (induzierte
Erschuetterung ab 1,24 s, Rueckstellung ab 30 s).

Was unveraendert bleibt (dieselben Bewertungsdefinitionen wie run_e0_ff23.py): entscheider.entscheide
(Paarung eins zu eins, naechster freier Eintrag, t_dec = max(root + 4,6 s, entscheidbar_ns), Indikatoren
bei t_dec, IDS0/IDS0_naiv/IDS1), referenz.bewerte (ref_zustellung mit dem eingefrorenen Fenster
[-0,5; +1,5] s, verspaetet bis +60 s; ref_pfad; 14 Kategorien), metriken.zusammenfassung. Nur die
Modulkonstante entscheider.FENSTER_NACH_NS wird innerhalb dieses Skripts je Fenster gesetzt und danach
zurueckgesetzt; kein produktives Modul, keine Konfiguration, keine produktive Ausgabe wird veraendert.

Je Entscheidung zusaetzlich: n_kandidaten_im_fenster (Mehrdeutigkeit), a3_gt_primaer_id des gepaarten
Eintrags (Referenz des A3-Eintrags: Detektor aus problem_b/a3/kandidaten_gt.csv, Oracle ueber
eval_events/events_anker) und paarung_fremd (Root und A3-Eintrag gehoeren laut Referenz zu verschiedenen
Primaerereignissen). Unterschieden werden Detektor-Zellen (A3 = Metadatensignatur, kein Empfangsnachweis)
und Oracle-Zellen (A3 = Klartext-Zustellung).

Ausgaben unter output/sensitivitaet_fenster/ (E0) bzw. output/sensitivitaet_fenster/<Bedingung>/:
    sens_zusammenfassung.csv   je Fenster x Zelle x Variante (Kennzahlen wie e0_zusammenfassung + Paarungen,
                               Mehrdeutigkeit, fremde Paarungen, Aenderungen gegenueber +1,5 s)
    sens_aenderungen.csv       jede Entscheidung, deren Paarung oder Ausgang vom Referenzfall abweicht
    sens_entscheidungen.csv    alle Entscheidungen aller Fenster (Nachvollziehbarkeit)
    sens_mehrdeutig.csv        Roots mit >= 2 Kandidaten im Fenster bzw. fremder Paarung
    manifest.json              Fenster, Quellen, Spezifikation, SHA-256 der Eingaben, Reproduktionspruefung
    thesis/tab_sens_fenster.tex  LaTeX-Tabelle (LR x Detektor und Oracle x Detektor)
Der Fall +1,5 s muss die eingefrorenen Entscheidungen (e0_entscheidungen.csv bzw. e7_entscheidungen.csv)
exakt reproduzieren; sonst Exit 1.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ids import entscheider, konfig  # noqa: E402
from ids.eingaben import a1_classifier, a1_oracle, a3_detektor, a3_oracle, anker, client_zyklen, eingabedateien, eth_frames, runs, zigbee_frames  # noqa: E402
from ids.metriken import zusammenfassung  # noqa: E402
from ids.referenz import bewerte  # noqa: E402
from ids.zustand import Zustand  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_thesis_material import tex  # noqa: E402

NS = 1_000_000_000
FENSTER_S = (0.5, 1.0, 1.25, 1.5, 1.75, 2.0)
REFERENZ_S = konfig.FENSTER_NACH_NS / NS          # 1,5 s (eingefroren)
VOR_NS = konfig.FENSTER_VOR_NS                    # 0,5 s (fest)
ZELLEN = [("oracle", "oracle"), ("classifier_lr", "oracle"), ("oracle", "detektor"), ("classifier_lr", "detektor")]
VERGLEICH = ["a3_id", "a3_meldungsart", "t_dec_ns", "IDS0", "IDS0_naiv", "IDS1", "IDS1_grund", "klassenkonflikt",
             "ref_sensormeldung", "ref_zustellung", "ref_pfad", "bewertung_IDS0", "bewertung_IDS0_naiv", "bewertung_IDS1"]
OUT_BASIS = konfig.OUTPUT_DIR / "sensitivitaet_fenster"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def knoten_adressen(zig: pd.DataFrame, root_ns: list[int]) -> dict[int, str]:
    d = zig[(zig["wpan_frame_type"] == "0x0001") & (zig["frame_len"] == 52)]
    je_t = dict(zip(d["epoch_ns"].astype("int64"), d["wpan_src16"]))
    return {t: je_t.get(t, "") for t in root_ns}


# ----------------------------------------------------------------------------- Referenz der A3-Eintraege

def a3_referenz_detektor() -> dict[str, tuple[str, str]]:
    """kandidat_id -> (gt_typ, gt_primaer_id) aus der eingefrorenen A3-Referenz (B+D combined, Testrolle)."""
    k = pd.read_csv(konfig.PROBLEM_B_DIR / "a3" / "kandidaten_gt.csv", keep_default_na=False)
    k = k[(k["auswertung"] == konfig.AUSWERTUNG) & (k["rolle"] == "test")]
    return {kid: (str(t), str(p)) for kid, t, p in zip(k["kandidat_id"], k["gt_typ"], k["gt_primaer_id"])}


def a3_referenz_oracle(ank: pd.DataFrame) -> dict[str, tuple[str, str]]:
    """a3_id der Klartext-Zustellung -> (ereignisart, primaer_event_id) ueber eval_events (Empfangszeit) und events_anker."""
    ev = pd.read_csv(konfig.PREPARED_DIR / "ground_truth" / "eval_events.csv", keep_default_na=False)
    ev = ev[ev["reference_source"] == "api"]
    prim = dict(zip(ank["event_id"], zip(ank["ereignisart"], ank["primaer_event_id"])))
    aus = {}
    for c, run, t, eid in zip(ev["condition"], ev["run"], ev["event_epoch_ns"], ev["event_id"]):
        art, p = prim.get(eid, ("", ""))
        aus[f"{c}_{run}_api_{int(t)}"] = (art, p if p else eid)
    return aus


# ----------------------------------------------------------------------------- Daten laden

def lade_e0() -> dict:
    r = runs()
    ank = anker(r)
    api = a3_oracle(r)
    d = {"r": r, "api": api, "zyk": client_zyklen(r), "aufnahmeart": dict(zip(zip(r["condition"], r["run"]), r["aufnahmeart"])),
         "a1q": {"oracle": a1_oracle(r), "classifier_lr": a1_classifier(r, "lr")}, "a3q": {"oracle": api, "detektor": a3_detektor(r)},
         "a3ref": {"detektor": a3_referenz_detektor(), "oracle": a3_referenz_oracle(ank)},
         "exposition_h": float(r["valid_duration_s"].sum()) / 3600,
         "baseline_h": float(r.loc[r["aufnahmeart"] == "baseline", "valid_duration_s"].sum()) / 3600,
         "referenz_datei": konfig.OUTPUT_DIR / "e0_entscheidungen.csv", "phasen": None,
         "quellen": [str(p.relative_to(konfig.BL_ROOT)) for p in eingabedateien()] + ["problem_b/a3/kandidaten_gt.csv", "prepared/ground_truth/eval_events.csv"]}
    d["zustaende"], d["knoten"] = {}, {}
    for _, run in r.iterrows():
        key = (run["condition"], run["run"])
        eth, zig = eth_frames(*key), zigbee_frames(*key)
        d["zustaende"][key] = Zustand(eth, zig)
        alle = pd.concat([q[(q["condition"] == key[0]) & (q["run"] == key[1])] for q in d["a1q"].values()])
        d["knoten"][key] = knoten_adressen(zig, alle["root_ns"].astype("int64").tolist())
    return d


def lade_e7(bedingung: str, aus: Path) -> dict:
    """Dieselben Eingaben wie scripts/run_e7.py (Holdout-Pfad, Referenz aus Zigbee, Phasen); keine E7-Ergebnisse vorausgesetzt."""
    from ids import e7
    import eval_holdout as eh
    import run_e7
    manifest = json.loads(eh.MANIFEST_JSON.read_text(encoding="utf-8"))
    r = run_e7.laeufe_tabelle(bedingung, None)
    t = eh.werte_aus([bedingung], False, manifest, aus / "holdoutpfad")
    api = pd.concat([e7.api_zustellungen(bedingung, run) for run in r["run"]], ignore_index=True)
    d = {"r": r, "api": api, "zyk": client_zyklen(r), "aufnahmeart": dict(zip(zip(r["condition"], r["run"]), r["aufnahmeart"])),
         "a1q": {"oracle": e7.oracle_aus_anker(t["anker_voll"]), "classifier_lr": e7.roots_aus_holdout(t["a1_roots"], "lr")},
         "a3q": {"oracle": api, "detektor": e7.a3_aus_holdout(t["a3_kandidaten"])}, "a3ref": {"detektor": {}, "oracle": {}},
         "exposition_h": float(r["valid_duration_s"].astype(float).sum()) / 3600, "baseline_h": 0.0,
         "referenz_datei": konfig.E7_OUTPUT_DIR / bedingung / "e7_entscheidungen.csv",
         "quellen": [f"holdout-Pfad eval_holdout.werte_aus(['{bedingung}'])", "dataset/events/" + bedingung], "zustaende": {}, "knoten": {}, "phasen": {}}
    for _, run in r.iterrows():
        key = (run["condition"], run["run"])
        eth, zig = eth_frames(*key), zigbee_frames(*key)
        d["zustaende"][key] = Zustand(eth, zig)
        alle = pd.concat([q[(q["condition"] == key[0]) & (q["run"] == key[1])] for q in d["a1q"].values()])
        d["knoten"][key] = e7.knoten_adressen(zig, alle["root_ns"].astype("int64").tolist())
        rv = e7.run_verzeichnis(*key)
        zyk_run = e7.lies_clientlog(rv)
        zp = e7.zeitpunkte(rv, e7.lies_zeitlinie(rv), int(run["valid_from_ns"]), int(run["valid_to_ns"]), zyk_run)
        d["phasen"][key] = (e7.phasen_intervalle(zp), zyk_run, zp)
    return d


# ----------------------------------------------------------------------------- Entscheiden mit Fenster

def entscheide_mit_fenster(d: dict, nach_s: float) -> pd.DataFrame:
    """Alle Zellen und Runs mit Obergrenze nach_s; Konstante nur fuer die Dauer des Aufrufs gesetzt."""
    nach_ns = int(round(nach_s * NS))
    original = entscheider.FENSTER_NACH_NS
    teile = []
    try:
        entscheider.FENSTER_NACH_NS = nach_ns
        for a1n, a3n in ZELLEN:
            zelle = f"{a1n}x{a3n}"
            ref = d["a3ref"][a3n]
            for _, run in d["r"].iterrows():
                key = (run["condition"], run["run"])
                roots = d["a1q"][a1n][(d["a1q"][a1n]["condition"] == key[0]) & (d["a1q"][a1n]["run"] == key[1])]
                a3 = d["a3q"][a3n][(d["a3q"][a3n]["condition"] == key[0]) & (d["a3q"][a3n]["run"] == key[1])]
                kn = {rid: d["knoten"][key].get(int(t), "") for rid, t in zip(roots["root_id"], roots["root_ns"])}
                e = entscheider.entscheide(roots, a3, d["zustaende"][key], kn)
                if e.empty:
                    continue
                e = bewerte(e, d["api"], d["zyk"])
                if d["phasen"]:
                    from ids import e7
                    iv, zyk_run, zp = d["phasen"][key]
                    e = e7.ergaenze_phasen(e, iv, zyk_run, zp)
                a3_ns = np.sort(a3["a3_ns"].to_numpy(dtype="int64"))
                rn = e["root_ns"].to_numpy(dtype="int64")
                e["n_kandidaten_im_fenster"] = [int(np.searchsorted(a3_ns, t + nach_ns, side="right") - np.searchsorted(a3_ns, t - VOR_NS, side="left"))
                                               if al else 0 for t, al in zip(rn, e["a1_alert"])]
                e["a3_gt_typ"] = [ref.get(a, ("", ""))[0] for a in e["a3_id"]]
                e["a3_gt_primaer_id"] = [ref.get(a, ("", ""))[1] for a in e["a3_id"]]
                e["paarung_fremd"] = [bool(a) and bool(rp) and bool(ap) and rp != ap for a, rp, ap in zip(e["a3_id"], e["gt_primaer_id"], e["a3_gt_primaer_id"])]
                e.insert(0, "zelle", zelle)
                e.insert(1, "aufnahmeart", d["aufnahmeart"][key])
                e.insert(0, "fenster_nach_s", nach_s)
                teile.append(e)
    finally:
        entscheider.FENSTER_NACH_NS = original
    ent = pd.concat(teile, ignore_index=True).sort_values(["zelle", "condition", "run", "root_ns"]).reset_index(drop=True)
    ent["a3_ns"] = ent["a3_ns"].astype(object)
    return ent


# ----------------------------------------------------------------------------- Auswertung

def vergleich_mit_referenz(ent: pd.DataFrame, ref: pd.DataFrame) -> pd.DataFrame:
    """Je Entscheidung die Abweichung vom Referenzfenster (+1,5 s) in Paarung und Ausgaengen."""
    rr = ref.set_index(["zelle", "root_id"])
    e = ent.set_index(["zelle", "root_id"])
    gemeinsam = e.index.intersection(rr.index)
    e = e.loc[gemeinsam].copy()
    rr = rr.loc[gemeinsam]
    for s in ("a3_id", "a3_meldungsart", "IDS0", "IDS0_naiv", "IDS1", "bewertung_IDS0", "bewertung_IDS1"):
        e[f"ref_{s}"] = rr[s].astype(str).values
        e[f"geaendert_{s}"] = e[s].astype(str).values != rr[s].astype(str).values
    e["geaendert"] = e[[c for c in e.columns if c.startswith("geaendert_")]].any(axis=1)
    return e.reset_index()


def kennzahlen(ent: pd.DataFrame, nach_s: float, exposition_h: float, baseline_h: float, phase: str = "alle") -> list[dict]:
    aus = []
    for a1n, a3n in ZELLEN:
        zelle = f"{a1n}x{a3n}"
        e = ent[ent["zelle"] == zelle]
        if phase != "alle":
            e = e[e["phase"] == phase]
        if e.empty:
            continue
        for z in zusammenfassung(e, zelle, exposition_h, baseline_h):
            v = z["variante"]
            d = e[e[v] != "keine_entscheidung"]
            z = {"fenster_nach_s": nach_s, "phase": phase, "a3_bedeutet": "klartext_zustellung" if a3n == "oracle" else "metadatensignatur", **z,
                 "paarungen": int((d["a3_id"].astype(str) != "").sum()),
                 "paarungen_bekannt": int(d["a3_meldungsart"].isin(entscheider.BEKANNT).sum()),
                 "paarungen_unknown": int((d["a3_meldungsart"] == "unknown").sum()),
                 "roots_mehrdeutig": int((d["n_kandidaten_im_fenster"] >= 2).sum()),
                 "paarungen_fremd": int(d["paarung_fremd"].sum()),
                 "t_dec_durch_entscheidbar": int((d["t_dec_ns"] > d["root_ns"] + konfig.ENTSCHEIDUNG_NACH_NS).sum()),
                 "geaendert_paarung": int(d["geaendert_a3_id"].sum()) if "geaendert_a3_id" in d else 0,
                 "geaendert_ausgang": int((d[f"geaendert_{v}"]).sum()) if f"geaendert_{v}" in d else 0,
                 "geaendert_bewertung": int((d[f"geaendert_bewertung_{v}"]).sum()) if f"geaendert_bewertung_{v}" in d else 0}
            aus.append(z)
    return aus


def reproduktion(ent15: pd.DataFrame, referenz_datei: Path) -> dict:
    """Der Referenzfall muss die eingefrorenen Entscheidungen in allen Vergleichsspalten exakt reproduzieren."""
    if not referenz_datei.exists():
        return {"geprueft": False, "datei": str(referenz_datei), "hinweis": "Referenzdatei fehlt"}
    ref = pd.read_csv(referenz_datei, keep_default_na=False)
    ref = ref[ref["zelle"].isin([f"{a}x{b}" for a, b in ZELLEN])]
    a = ent15.set_index(["zelle", "root_id"]).sort_index()
    b = ref.set_index(["zelle", "root_id"]).sort_index()
    gleiche_menge = a.index.equals(b.index)
    abweichungen = {}
    if gleiche_menge:
        for s in VERGLEICH:
            x = a[s].astype(str).replace({"<NA>": "", "nan": ""}).values
            y = b[s].astype(str).replace({"<NA>": "", "nan": ""}).values
            n = int((x != y).sum())
            if n:
                abweichungen[s] = n
    return {"geprueft": True, "datei": str(referenz_datei), "entscheidungen": int(len(a)), "gleiche_menge": bool(gleiche_menge),
            "abweichende_spalten": abweichungen, "exakt": bool(gleiche_menge and not abweichungen)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--bedingung", default=None, help="E7-Bedingung (z. B. E-V-B); ohne Angabe E0")
    ap.add_argument("--aus", default=None)
    args = ap.parse_args()
    aus = Path(args.aus) if args.aus else (OUT_BASIS / args.bedingung if args.bedingung else OUT_BASIS)
    aus.mkdir(parents=True, exist_ok=True)
    (aus / "thesis").mkdir(exist_ok=True)
    print(f"Sensitivitaet Paarungsfenster, Spezifikation {konfig.SPEZIFIKATION_VERSION}, "
          f"{'E7 ' + args.bedingung if args.bedingung else 'E0'}; Fenster +{', +'.join(str(f) for f in FENSTER_S)} s, Referenz +{REFERENZ_S} s")
    assert REFERENZ_S in FENSTER_S and abs(REFERENZ_S - 1.5) < 1e-9, "Referenzfall ist das eingefrorene Fenster +1,5 s"
    d = lade_e7(args.bedingung, aus) if args.bedingung else lade_e0()

    ergebnisse = {f: entscheide_mit_fenster(d, f) for f in FENSTER_S}
    ref = ergebnisse[REFERENZ_S]
    repro = reproduktion(ref, d["referenz_datei"])
    print(f"   Reproduktion +{REFERENZ_S} s gegen {d['referenz_datei'].name}: {repro}")

    alle, zus, aend, mehr = [], [], [], []
    for f, ent in ergebnisse.items():
        v = vergleich_mit_referenz(ent, ref)
        alle.append(v)
        zus += kennzahlen(v, f, d["exposition_h"], d["baseline_h"])
        if d["phasen"]:
            for phase in sorted(set(v["phase"])):
                zus += kennzahlen(v, f, d["exposition_h"], d["baseline_h"], phase)
        aend.append(v[v["geaendert"]])
        mehr.append(v[(v["n_kandidaten_im_fenster"] >= 2) | v["paarung_fremd"]])
    spalten_detail = ["fenster_nach_s", "zelle", "condition", "run", "root_id", "a1_klasse", "herkunft", "gt_typ", "gt_primaer_id",
                      "a3_id", "a3_meldungsart", "a3_versatz_s", "a3_gt_typ", "a3_gt_primaer_id", "n_kandidaten_im_fenster", "paarung_fremd",
                      "t_dec_ns", "IDS0", "IDS0_naiv", "IDS1", "ref_zustellung", "bewertung_IDS0", "bewertung_IDS1",
                      "ref_a3_id", "ref_a3_meldungsart", "ref_IDS0", "ref_IDS1", "ref_bewertung_IDS0", "ref_bewertung_IDS1",
                      "geaendert_a3_id", "geaendert_IDS0", "geaendert_IDS0_naiv", "geaendert_IDS1", "geaendert_bewertung_IDS0", "geaendert_bewertung_IDS1"]
    if d["phasen"]:
        spalten_detail.insert(2, "phase")

    def schreibe(name: str, df: pd.DataFrame) -> None:
        df.to_csv(aus / name, index=False, encoding="utf-8", lineterminator="\n")
        print(f"   geschrieben: {aus.relative_to(konfig.OUTPUT_DIR.parent)}/{name} ({len(df)} Zeilen)")

    zus_df = pd.DataFrame(zus)
    aend_df = pd.concat(aend, ignore_index=True)
    mehr_df = pd.concat(mehr, ignore_index=True)
    alle_df = pd.concat(alle, ignore_index=True)
    schreibe("sens_zusammenfassung.csv", zus_df)
    schreibe("sens_aenderungen.csv", aend_df[[c for c in spalten_detail if c in aend_df.columns]])
    schreibe("sens_mehrdeutig.csv", mehr_df[[c for c in spalten_detail if c in mehr_df.columns]])
    schreibe("sens_entscheidungen.csv", alle_df[[c for c in spalten_detail if c in alle_df.columns]])

    # LaTeX: IDS0 je Fenster fuer LR x Detektor und Oracle x Detektor (Gesamtphase)
    t = zus_df[(zus_df["phase"] == "alle") & (zus_df["variante"] == "IDS0") & zus_df["zelle"].isin(["classifier_lrxdetektor", "oraclexdetektor"])].copy()
    t["zelle"] = t["zelle"].map({"classifier_lrxdetektor": "LR x Detektor", "oraclexdetektor": "Oracle x Detektor"})
    t = t.sort_values(["zelle", "fenster_nach_s"])
    t["fenster"] = ["[-0,5; +" + f"{f:.2f}".rstrip("0").rstrip(".").replace(".", ",") + "] s" for f in t["fenster_nach_s"]]
    t["ids1_enth"] = [int(x) for x in zus_df[(zus_df["phase"] == "alle") & (zus_df["variante"] == "IDS1")].set_index(["zelle", "fenster_nach_s"]).loc[
        list(zip(t["zelle"].map({"LR x Detektor": "classifier_lrxdetektor", "Oracle x Detektor": "oraclexdetektor"}), t["fenster_nach_s"])), "nicht_entscheidbar"]]
    tex(t, "tab_sens_fenster.tex",
        f"Sensitivität des Paarungsfensters (explorativ, Spezifikation v1 unverändert; eingefrorener Fall $[-0{{,}}5;\\,+1{{,}}5]$\\,s): "
        f"IDS0 je oberer Fenstergrenze, {'E7 ' + args.bedingung if args.bedingung else 'E0 (27 B/D-Runs)'}. "
        "Referenzen (Zustellung, Pfad, Sensormeldung) unverändert; mehrdeutig = Roots mit mindestens zwei A3-Einträgen im Fenster; "
        "fremd = Paarung mit einem A3-Eintrag eines anderen Primärereignisses laut Referenz.", "tab:sens_fenster",
        {"zelle": "Zelle", "fenster": "Fenster", "entscheidungen": "Entsch.", "paarungen": "Paarungen", "konsistent": "konsistent", "alarm": "Alarm",
         "ids1_enth": "IDS1 n. entsch.", "unbegruendete_alarme": "unbegr. Alarme", "roots_mehrdeutig": "mehrdeutig", "paarungen_fremd": "fremd",
         "geaendert_paarung": "Paarung geändert", "geaendert_ausgang": "IDS0 geändert"})
    # Tabelle in den Analyseordner verschieben (make_thesis_material.tex schreibt nach output/thesis/)
    quelle = konfig.OUTPUT_DIR / "thesis" / "tab_sens_fenster.tex"
    ziel = aus / "thesis" / "tab_sens_fenster.tex"
    ziel.write_bytes(quelle.read_bytes())
    quelle.unlink()
    print(f"   geschrieben: {ziel.relative_to(konfig.OUTPUT_DIR.parent)}")

    man = {"zweck": "Sensitivitaet der oberen Paarungsfenstergrenze; explorativ; Spezifikation v1 und produktives Fenster unveraendert",
           "spezifikation": konfig.SPEZIFIKATION_VERSION, "bedingung": args.bedingung or "E0", "runs": int(len(d["r"])),
           "fenster_vor_s": VOR_NS / NS, "fenster_nach_s": list(FENSTER_S), "referenzfall_s": REFERENZ_S,
           "raster_festgelegt": "vorab (22.10.2026), nicht an Ergebnissen eingestellt; nach E7 unveraendert anzuwenden",
           "unveraendert": ["ids/entscheider.entscheide (nur Modulkonstante FENSTER_NACH_NS je Aufruf gesetzt und zurueckgesetzt)",
                            "ids/referenz.bewerte: ref_zustellung mit eingefrorenem Fenster [-0,5; +1,5] s, verspaetet bis +60 s; ref_pfad; 14 Kategorien",
                            "ids/metriken.zusammenfassung", "ids/zustand (Indikatoren bei t_dec)"],
           "zellen": [f"{a}x{b}" for a, b in ZELLEN], "varianten": list(konfig.VARIANTEN),
           "exposition_h": round(d["exposition_h"], 3), "baseline_h": round(d["baseline_h"], 3),
           "quellen": d["quellen"],
           "eingaben_sha256": {str(p.relative_to(konfig.BL_ROOT)): sha(p) for p in eingabedateien()},
           "referenz_entscheidungen_sha256": sha(d["referenz_datei"]) if d["referenz_datei"].exists() else None,
           "reproduktion_referenzfall": repro, "erzeugt": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "ausgaben": ["sens_zusammenfassung.csv", "sens_aenderungen.csv", "sens_mehrdeutig.csv", "sens_entscheidungen.csv", "thesis/tab_sens_fenster.tex"]}
    (aus / "manifest.json").write_text(json.dumps(man, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    pd.set_option("display.width", 250)
    k = zus_df[(zus_df["phase"] == "alle") & (zus_df["variante"] == "IDS0")][["fenster_nach_s", "zelle", "entscheidungen", "paarungen", "paarungen_unknown",
                                                                                "konsistent", "alarm", "unbegruendete_alarme", "roots_mehrdeutig", "paarungen_fremd",
                                                                                "t_dec_durch_entscheidbar", "geaendert_paarung", "geaendert_ausgang"]]
    print("\n   IDS0 je Fenster:\n" + k.to_string(index=False).replace("\n", "\n      "))
    i1 = zus_df[(zus_df["phase"] == "alle") & (zus_df["variante"] == "IDS1")][["fenster_nach_s", "zelle", "nicht_entscheidbar", "alarm", "geaendert_ausgang"]]
    print("\n   IDS1 je Fenster:\n" + i1.to_string(index=False).replace("\n", "\n      "))
    if len(aend_df):
        print("\n   Geaenderte Entscheidungen:\n" + aend_df[["fenster_nach_s", "zelle", "root_id", "gt_typ", "ref_a3_id", "a3_id", "a3_versatz_s",
                                                             "ref_IDS0", "IDS0", "ref_IDS1", "IDS1", "paarung_fremd"]].to_string(index=False).replace("\n", "\n      "))
    if not repro.get("exakt", False) and repro.get("geprueft", False):
        print("\nABBRUCH: Der Referenzfall reproduziert die eingefrorenen Entscheidungen nicht exakt.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
