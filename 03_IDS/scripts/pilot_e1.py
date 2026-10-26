#!/usr/bin/env python3
"""E1-Pilot (Client-Stopp): explorative Auswertung der Aufnahme A3-PILOT run01 (22.08.2026).

KEIN E1 im Sinne von AUFNAHMEPLAN_E1_E7.md Abschnitt 1: die Aufnahme ist vor der Spezifikation
entstanden, nicht nach dem E1-Ablauf (Stopp 106 s statt ~5 min, zwei statt drei Ereignisse im
Stopp, Haltezeiten ~17 s statt >= 60 s, Stopp/Neustart von Hand ohne Prozess-Log, ein Lauf) und
im alten IDS-Projekt bereits angesehen worden. Sie dient nur dazu, abzuschaetzen, ob ein
richtiges E1 neue Erkenntnisse braeche (DOKU_FF2.md E.13).

Pfad (keine Regel, kein Fenster, keine Schwelle, kein Modell geaendert; 02_BL_events unberuehrt,
alles wird nur nach output/pilot_e1/ geschrieben):
    1. Rohdaten aus der ZIP (SHA-256 im Manifest) nach output/pilot_e1/rohdaten/
    2. Stufe 1 und 2 der FF1-Pipeline je Kanal mit deren Funktionen (extract_packets.extract_to_csv,
       Profil 'angreifer'; build_prepared_packets.aufbereiten), Gueltigkeitsfenster wie
       build_run_index (Ueberlappung beider Kanaele)
    3. Zigbee-Referenz mit build_zigbee_ground_truth.read_frames/analyse_run (Profil 'zigbee_gt';
       der Schluessel bleibt im Profil) und build_eval_reference.classify_episodes; Anker = Frame
       der Statusmeldung. Gegenprobe: jedes Label (Oeffnen/Schliessen) hat seinen Anker
    4. A1: Kandidaten, Merkmale, R1 wie im Holdout-Pfad (eval_holdout.a1_strom), finales Artefakt
       A1/primary, LR, B1_trigger (eval_holdout.ausgaenge_b) - derselbe Classifier wie in E7
    5. A3: Aufnahme wie eval_holdout.lade (U1, S, Z3), Bezug aller Baselines (fold_bezug.wende_an),
       Kandidaten (build_candidates_a3), finale Nutzlasttabelle A3/primary - wie in E7
    6. IDS wie E0/E7: Zustand, entscheide, bewerte; Berichtsbegriffe nach Protokoll v2
       (kennzahlen_v2.begriffe); Phasen vor_stopp / stopp / nach_neustart
Referenzen: Labels (Stopp-Zeitpunkt), Client-Log longpoll_events_baseline.jsonl (Zustellung, Pfad),
Zigbee-Referenz. Der Neustart wird am ersten 8444-SYN nach dem Stopp festgemacht, weil das Label
client_start_requested erst 4,9 s nach dem tatsaechlichen Neustart geschrieben wurde.

Aufruf aus 03_IDS/:  python scripts/pilot_e1.py
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import zipfile
from decimal import Decimal
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ids import e7, konfig  # noqa: E402
from ids.entscheider import entscheide  # noqa: E402
from ids.kennzahlen_v2 import begriffe  # noqa: E402
from ids.referenz import bewerte  # noqa: E402
from ids.zustand import Zustand  # noqa: E402

BL = konfig.BL_ROOT
for p in (BL, BL / "NEW_analysis_captures", BL / "features", BL / "models", BL / "problem_b", BL / "extract_fields", BL / "prepare"):
    sys.path.insert(0, str(p))
import eval_holdout as eh  # noqa: E402
import analyse_kern as kern  # noqa: E402
import analyze_events as ae  # noqa: E402
import fold_bezug as fb  # noqa: E402
from build_candidates import merkmalsspalten  # noqa: E402
from build_candidates_a3 import kandidaten_der_aufnahmen  # noqa: E402
from build_eval_reference import classify_episodes  # noqa: E402
from build_prepared_packets import aufbereiten  # noqa: E402
from build_zigbee_ground_truth import analyse_run, read_frames  # noqa: E402
from eval_a3 import LABEL_TOLERANZ_S  # noqa: E402
from extract_packets import extract_to_csv  # noqa: E402
from utils.fields import ETH0_FIELDS, ZIGBEE_FIELDS  # noqa: E402

ZIP = konfig.BL_ROOT.parents[1] / "analysis" / "02_baseline_event_aufnahmen" / "dataset" / "attacks" / "A-PILOT.zip"
BED, RUN, KONFIG = "A3-PILOT", "run01", "B"
AUS = konfig.OUTPUT_DIR / "pilot_e1"
ROH = AUS / "rohdaten"
ARB = AUS / "arbeit"
ZELLEN = [("oracle", "oracle"), ("classifier_lr", "oracle"), ("oracle", "detektor"), ("classifier_lr", "detektor")]
LABEL_KLASSE = {"control_window_open": "window_open", "control_window_close": "window_close",
                "attack_window_open": "window_open", "attack_window_close": "window_close",
                "post_control_window_open": "window_open", "post_control_window_close": "window_close"}
NS = 1_000_000_000


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def schreibe(name: str, df: pd.DataFrame) -> None:
    df.to_csv(AUS / name, index=False, encoding="utf-8", lineterminator="\n")
    print(f"   geschrieben: output/pilot_e1/{name} ({len(df)} Zeilen)")


def rohdaten() -> Path:
    shutil.rmtree(ROH, ignore_errors=True)   # OneDrive kann Ordner kurz sperren; Dateien werden ohnehin ueberschrieben
    with zipfile.ZipFile(ZIP) as z:
        z.extractall(ROH / "attacks")
    d = ROH / "attacks" / BED / RUN
    assert (d / "labels.csv").exists()
    return d


def aufbereitet(d: Path) -> tuple[Path, Path, int, int]:
    """Stufe 1 und 2 mit den Funktionen der Pipeline, nur in den Arbeitsordner."""
    ex = {}
    for kanal, felder in (("ETH0", ETH0_FIELDS), ("ZIGBEE", ZIGBEE_FIELDS)):
        pcap = d / f"{BED}_{RUN}_{kanal}.pcap"
        prov = {"group": "attacks", "condition": BED, "run": RUN, "channel": kanal, "source_file": pcap.name}
        ex[kanal] = ARB / "extracted" / f"{BED}_{RUN}_{kanal}.csv"
        extract_to_csv(pcap, ex[kanal], felder, prov)
    zeiten = {k: pd.read_csv(p, dtype=str, usecols=["frame_time_epoch"])["frame_time_epoch"].map(lambda s: int(Decimal(s) * NS))
              for k, p in ex.items()}
    von = max(int(z.min()) for z in zeiten.values())
    bis = min(int(z.max()) for z in zeiten.values())
    pe, pz = ARB / "prepared" / f"{BED}_{RUN}_ETH0.csv", ARB / "prepared" / f"{BED}_{RUN}_ZIGBEE.csv"
    aufbereiten(ex["ETH0"], pe, (von, bis), False)
    aufbereiten(ex["ZIGBEE"], pz, (von, bis), True)
    return pe, pz, von, bis


def zigbee_referenz(d: Path, von: int, bis: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Anker aus der entschluesselten Zigbee-Referenz (wie E7: reference_source = zigbee)."""
    reports, gaps, _ = analyse_run(read_frames(d / f"{BED}_{RUN}_ZIGBEE.pcap"))
    reports = [r | {"received_epoch_ns": r["frame_epoch_ns"]} for r in reports if von <= r["frame_epoch_ns"] <= bis]
    ep = classify_episodes(reports)
    zeilen, letzter_kontakt, onset = [], "", {}
    for i, (r, e) in enumerate(zip(reports, ep), start=1):
        eid = f"{BED}_{RUN}_z{i:03d}"
        art = ae.ereignisart(e["event_class"], e["event_role"])
        if r["service"] == "ShutterContact":
            letzter_kontakt = eid
        if e["event_role"] == "onset":
            onset[e["episode_id"]] = eid
        primaer = {"folge_restore": onset.get(e["episode_id"], ""), "folge_induziert": letzter_kontakt}.get(art, eid)
        zeilen.append({"condition": BED, "run": RUN, "event_id": eid, "anker_ns": int(r["frame_epoch_ns"]), "service": r["service"],
                       "state_value": r["state_value"], "event_class": e["event_class"], "event_role": e["event_role"], "ereignisart": art,
                       "anchor_status": "zeit_unsicher" if r["zeit_unsicher"] else "ok", "primaer_event_id": primaer})
    gaps = pd.DataFrame(gaps, columns=["device_role", "art", "counter_vorher", "counter_nachher", "n_fehlend", "t_vorher_ns", "t_nachher_ns"])
    return pd.DataFrame(zeilen), gaps.assign(condition=BED, run=RUN)


def label_gegenprobe(labels: pd.DataFrame, anker: pd.DataFrame) -> pd.DataFrame:
    ziel = anker[anker["ereignisart"] == "primaer"]
    zeilen = []
    for _, l in labels[labels["action"].isin(LABEL_KLASSE)].iterrows():
        k = ziel[ziel["event_class"] == LABEL_KLASSE[l["action"]]]
        d = (k["anker_ns"] - l["epoch_ns"]).abs()
        ok = len(d) and d.min() <= LABEL_TOLERANZ_S * NS
        zeilen.append({"label": l["action"], "label_ns": l["epoch_ns"], "anker_id": k.loc[d.idxmin(), "event_id"] if ok else "",
                       "abstand_s": round(float((k.loc[d.idxmin(), "anker_ns"] - l["epoch_ns"]) / NS), 3) if ok else np.nan})
    return pd.DataFrame(zeilen)


def api_aus_clientlog(d: Path) -> pd.DataFrame:
    """Klartext-Zustellungen aus dem Client-Log in der Form von eingaben.a3_oracle."""
    zeilen = []
    for p in sorted(d.glob("longpoll_events*.jsonl")):
        for line in p.read_text(encoding="utf-8").splitlines():
            x = json.loads(line)
            t = int(round(float(x["received_epoch"]) * NS))
            for antwort in x.get("response") or []:
                for r in antwort.get("result") or []:
                    s, v = r.get("id"), (r.get("state") or {}).get("value")
                    if s not in ("ShutterContact", "VibrationSensor", "LatestMotion"):
                        continue
                    art = {"ShutterContact": "window_open" if v == "OPEN" else "window_close", "LatestMotion": "motion",
                           "VibrationSensor": "shock" if v == "VIBRATION_DETECTED" else "restore"}[s]
                    zeilen.append({"quelle": "oracle", "condition": BED, "run": RUN, "a3_id": f"{BED}_{RUN}_api_{t}", "a3_ns": t,
                                   "entscheidbar_ns": t, "nutzlast": -1, "meldungsart": art, "sonderintervall": "",
                                   "kind": "sensor_report", "received_epoch_ns": t, "service": s})
    return pd.DataFrame(zeilen).sort_values("a3_ns").reset_index(drop=True)


def main() -> None:
    AUS.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(ARB, ignore_errors=True)
    ARB.mkdir(parents=True, exist_ok=True)
    d = rohdaten()
    pe, pz, von, bis = aufbereitet(d)
    labels = e7.lies_labels(d)
    anker, gaps = zigbee_referenz(d, von, bis)
    lg = label_gegenprobe(labels, anker)
    if lg["anker_id"].eq("").any() or lg["anker_id"].nunique() != len(lg):
        raise SystemExit("ABBRUCH: nicht jedes Label hat genau einen eigenen Zigbee-Anker")
    api = api_aus_clientlog(d)
    zyk = e7.lies_clientlog(d).assign(condition=BED, run=RUN)

    # --- Aufnahme wie eval_holdout.lade, nur dieser Run ---
    kern.setze_ausgabe(ARB, "pilot_")
    ae.BEOBACHTUNGEN_CSV = ARB / "beobachtungen.csv"
    gaps.to_csv(ARB / "zigbee_counter_gaps.csv", index=False)
    api.to_csv(ARB / "api_events.csv", index=False)
    ae.ZIGBEE_GAPS_CSV, ae.API_EVENTS_CSV, ae.EREIGNIS_ROHDATEN = ARB / "zigbee_counter_gaps.csv", ARB / "api_events.csv", ROH / "attacks"
    a = kern.Aufnahme(condition=BED, run=RUN, konfiguration=KONFIG, rolle="ereignis", valid_from_ns=von, valid_to_ns=bis,
                      zigbee=kern.lade_kanal(pz), eth=kern.lade_kanal(pe))
    eh.still(lambda: (kern.u1_zigbee_einordnen(a, kern.lerne_kurzadressen(a.zigbee)), kern.u1_eth_einordnen(a),
                      ae.s_stoerintervalle([a]), kern.z3_laengen([a])))
    manifest = json.loads(eh.MANIFEST_JSON.read_text(encoding="utf-8"))
    artefakte = {(x["sicht"], x["variante"]): eh.ARTEFAKT_DIR / x["datei"] for x in manifest["artefakte"]}
    bezug = json.loads(eh.BEZUG_JSON.read_text(encoding="utf-8"))
    eh.still(fb.wende_an, eh.BEZUG_JSON, [a])

    # --- A1: Holdout-Pfad, finales Artefakt, LR, B1_trigger ---
    spalten = merkmalsspalten()
    k1 = eh.a1_strom([a], spalten)
    roots = k1[k1["r1_rolle"] == "root"].copy()
    vorh, _ = joblib.load(artefakte[("A1", "primary")]).sage(roots)["lr"]
    roots["vorhersage"] = vorh
    roots = pd.concat([roots, eh.ausgaenge_b(roots)], axis=1)
    je_frame = {int(x.anker_ns): x for x in anker.itertuples(index=False)}
    gt_typ, prim = [], []
    for t in roots["kandidat_ns"].astype("int64"):
        x = je_frame.get(int(t))
        if x is None:
            gt_typ.append("ohne_referenz"); prim.append("")
        elif x.ereignisart == "primaer" and x.event_class in ("window_open", "window_close", "motion", "shock_standalone"):
            gt_typ.append(("ziel:" if x.anchor_status == "ok" else "ziel_unsicher:") + x.event_class.replace("shock_standalone", "shock"))
            prim.append(x.event_id)
        else:
            gt_typ.append(x.ereignisart); prim.append(x.primaer_event_id)
    roots["gt_typ"], roots["gt_primaer_id"] = gt_typ, prim
    roots["gt_klasse"] = roots["gt_typ"].str.replace("ziel_unsicher:", "ziel:").str.removeprefix("ziel:")
    roots["herkunft"] = eh.herkunft_aus(roots["gt_typ"])
    roots_c = e7.roots_aus_holdout(roots.assign(sicht="A1", variante="primary", modell="lr"), "lr")
    roots_o = e7.oracle_aus_anker(anker.assign(anker_ns=anker["anker_ns"].astype(str)))

    # --- A3: Kandidaten wie im Holdout-Pfad, finale Tabelle ---
    k3 = kandidaten_der_aufnahmen([a], bezug["blockpause_s"][eh.DIENST_A3]).drop(columns="kandidat_id", errors="ignore")
    k3.insert(0, "kandidat_id", [f"{BED}_{RUN}_a3_{i:04d}" for i in range(1, len(k3) + 1)])
    tab = pd.read_csv(artefakte[("A3", "primary")])
    nach = dict(zip(tab["nutzlast_vom"].astype(int), tab["meldungsart"]))
    k3["variante"] = "primary"
    k3["meldungsart"] = [nach.get(int(v), eh.UNKNOWN) for v in k3["nutzlast_vom"]]
    a3_d = e7.a3_aus_holdout(k3)

    # --- Phasen: Stopp-Label bis erster 8444-SYN danach ---
    eth, zig = kern.lade_kanal(pe), kern.lade_kanal(pz)
    t_stop = int(labels.loc[labels["action"] == "client_stop_requested", "epoch_ns"].iloc[0])
    syn = eth[(eth["tcp_dstport"] == "8444") & (eth["tcp_flags"].isin(["0x0002", "0x002"]))]["epoch_ns"].astype("int64")
    t_neustart = int(syn[syn > t_stop].min())
    t_letzter_syn = int(syn[syn <= t_stop].max())

    def phase(t: int) -> str:
        return "vor_stopp" if t < t_stop else ("stopp" if t < t_neustart else "nach_neustart")

    zustand = Zustand(eth, zig)
    alle = pd.concat([roots_c, roots_o])
    kn_t = e7.knoten_adressen(zig, alle["root_ns"].astype("int64").tolist())
    a1q, a3q = {"oracle": roots_o, "classifier_lr": roots_c}, {"oracle": api, "detektor": a3_d}
    teile = []
    for a1n, a3n in ZELLEN:
        r = a1q[a1n]
        e = entscheide(r, a3q[a3n], zustand, {rid: kn_t.get(int(t), "") for rid, t in zip(r["root_id"], r["root_ns"])})
        e = bewerte(e, api, zyk)
        e.insert(0, "zelle", f"{a1n}x{a3n}")
        e["phase"] = [phase(int(t)) for t in e["root_ns"]]
        e["t_rel_stopp_s"] = ((e["root_ns"].astype("int64") - t_stop) / NS).round(3)
        e["t_dec_seit_letztem_syn_s"] = ((e["t_dec_ns"].astype("int64") - t_letzter_syn) / NS).round(3)
        teile.append(e)
    ent = begriffe(pd.concat(teile, ignore_index=True))

    # --- Indikatorverlauf a3_pfad (H1-a) ---
    raster = np.arange(von, bis, NS // 10)
    werte = [zustand.a3_pfad(int(t)) for t in raster]
    wechsel = [{"t_ns": int(raster[i]), "t_rel_stopp_s": round((int(raster[i]) - t_stop) / NS, 1), "von": werte[i - 1], "nach": werte[i]}
               for i in range(1, len(werte)) if werte[i] != werte[i - 1]]
    # --- Beobachtung am Pfad: Client-FIN und Sendungen des Controllers auf geschlossene Verbindungen ---
    p8 = eth[(eth["tcp_srcport"] == "8444") | (eth["tcp_dstport"] == "8444")].copy()
    p8["vom_controller"] = p8["tcp_srcport"] == "8444"
    beob = []
    for s, g in p8.groupby("tcp_stream"):
        fin = g[~g["vom_controller"] & g["tcp_flags"].isin(["0x0011", "0x011"])]
        if fin.empty:
            continue
        tf = int(fin["epoch_ns"].min())
        nach_fin = g[g["vom_controller"] & (g["epoch_ns"] > tf) & (g["tcp_len"].replace("", "0").astype(int) > 31)]
        if len(nach_fin):
            beob.append({"tcp_stream": s, "client_fin_rel_stopp_s": round((tf - t_stop) / NS, 3),
                         "sendung_rel_stopp_s": round((int(nach_fin["epoch_ns"].min()) - t_stop) / NS, 3),
                         "nutzlast_nach_fin": int(nach_fin["tcp_len"].astype(int).sum()),
                         "abstand_fin_sendung_s": round((int(nach_fin["epoch_ns"].min()) - tf) / NS, 3)})

    schreibe("pilot_entscheidungen.csv", ent)
    schreibe("pilot_anker.csv", anker)
    schreibe("pilot_label_gegenprobe.csv", lg)
    schreibe("pilot_a3_kandidaten.csv", a3_d.assign(t_rel_stopp_s=((a3_d["a3_ns"] - t_stop) / NS).round(3),
                                                    phase=[phase(int(t)) for t in a3_d["a3_ns"]]))
    schreibe("pilot_a3_pfad_wechsel.csv", pd.DataFrame(wechsel))
    schreibe("pilot_sendung_nach_fin.csv", pd.DataFrame(beob))
    man = {"experiment": "E1-Pilot (explorativ, kein E1): A3-PILOT run01, 22.08.2026", "zip": str(ZIP.name), "zip_sha256": sha(ZIP),
           "rohdaten_sha256": {p.name: sha(p) for p in sorted((ROH / "attacks" / BED / RUN).iterdir())},
           "gueltig_von_ns": von, "gueltig_bis_ns": bis, "t_stopp_label_ns": t_stop, "t_neustart_erster_syn_ns": t_neustart,
           "t_letzter_syn_vor_stopp_ns": t_letzter_syn, "stoppdauer_s": round((t_neustart - t_stop) / NS, 3),
           "holdout_manifest_sha256": sha(eh.MANIFEST_JSON), "spezifikation": konfig.SPEZIFIKATION_VERSION,
           "ausgaben_sha256": {p.name: sha(p) for p in sorted(AUS.glob("pilot_*.csv"))},
           "hinweis": "Regeln, Fenster, Indikatoren, Tabelle und Modelle wie E7; nichts angepasst. 02_BL_events unveraendert."}
    (AUS / "manifest.json").write_text(json.dumps(man, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    pd.set_option("display.width", 250)
    sp = ["zelle", "root_id", "phase", "t_rel_stopp_s", "gt_typ", "a1_klasse", "a3_meldungsart", "a3_pfad", "t_dec_seit_letztem_syn_s",
          "IDS0", "IDS0_naiv", "IDS1", "ref_zustellung", "ref_pfad", "begriff_IDS0", "begriff_IDS0_naiv", "begriff_IDS1"]
    print(ent[ent["IDS0"] != "keine_entscheidung"][sp].to_string(index=False))
    print(pd.DataFrame(wechsel).to_string(index=False))
    print(pd.DataFrame(beob).to_string(index=False))


if __name__ == "__main__":
    main()
