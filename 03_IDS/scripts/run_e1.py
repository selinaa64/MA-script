#!/usr/bin/env python3
"""E1 (Client-Stopp) auswerten: kontrollierte Bestaetigungslaeufe der Bedingung E-C-B.
Vorbereitet 01.11.2026 (AUFNAHMEPLAN_E1_E7.md, Abschnitt 1); Aufnahme und Auswertung 02.11.2026 (drei Laeufe,
DOKU_FF2.md E.20, Tests tests/test_e1.py).
Derselbe Pfad wie E7 (scripts/run_e7.py): Holdout-Pfad (problem_b/eval_holdout.werte_aus),
dann die IDS-Kette wie E0 (Zustand, Entscheider, Referenz, Metriken, Spezifikation v1) und
die Phasen-/Referenzergaenzungen aus ids/e7.py. Keine Regel, kein Fenster, keine Schwelle
wird fuer E1 geaendert.
Aufruf aus 03_IDS/:
    python scripts/run_e1.py                      # alle nutzbaren Runs von E-C-B
    python scripts/run_e1.py --runs run01         # nur ein Run
    python scripts/run_e1.py --nur-pruefen        # Readiness-Pruefung, keine Auswertung
PHASEN je Run (aus e7_timeline.csv, Prozessprotokollen und Client-Log):
    vor_stopp        Aufnahmebeginn bis zum bestaetigten Stopp (client_stop_completed)
    gestoppt         bestaetigter Stopp bis zum bestaetigten Neustart
    nach_neustart    ab client_restart_ready, nur mit Subscription ID im erneuerten Protokoll
    (intern rechnen alle Funktionen aus ids/e7.py mit den E7-Namen gueltig / gestoppt /
    erneuert; die Ausgaben tragen die E1-Namen)
READINESS (Abbruch bei Verstoss; Ausschlusskriterien aus dem Aufnahmeplan):
    Bedingung in utils.configs.E1_BEDINGUNGEN; Stufen 0-3 gelaufen; Zigbee-Referenz;
    Artefakte unveraendert; Zeitmarken Stopp/Neustart; Stoppsignal protokolliert; Stopp
    bestaetigt (kein Clientprozess); kein Verfall und kein unbeabsichtigter Exit vor dem
    Stopp; Neustart mit Subscription ID; Stoppdauer >= STOPP_MIN_S; keine Counter-Luecke
    eines Sensorknotens in der Stoppphase; labels.csv vorhanden.
ZUSAETZLICH zu E7:
    e1_stopp_signatur.csv   letzter 8444-SYN vor dem Stopp, FIN/RST des Clients nach dem
                            Signal (H1-d: TERM gegen KILL), Latenz bis a3_pfad = inaktiv ab
                            dem letzten SYN (H1-a), Sendungen des Controllers auf die
                            geschlossene Verbindung (wie im E1-Pilot)
    e1_enthaltung.csv       K-1 fuer E1: Nenner = Zielmeldungen mit A1-Alert in der Phase
                            gestoppt (Nichtzustellung durch den bestaetigten Stopp belegt,
                            nicht durch das Client-Log, das im Stopp leer ist)
Ausgaben nur unter 03_IDS/output/e1/<Bedingung>/.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ids import konfig  # noqa: E402
from ids import e7  # noqa: E402
from ids.eingaben import client_zyklen, eth_frames, zigbee_frames  # noqa: E402
from ids.entscheider import entscheide  # noqa: E402
from ids.metriken import fehlerbilanz, zusammenfassung  # noqa: E402
from ids.referenz import bewerte  # noqa: E402
from ids.zustand import Zustand  # noqa: E402
import run_e7  # noqa: E402  (laeufe_tabelle, sha, ZELLEN, KONSTANTEN)
sys.path.insert(0, str(konfig.BL_ROOT / "models"))
import eval_holdout as eh  # noqa: E402
from utils.configs import E1_BEDINGUNGEN  # noqa: E402

NS = 1_000_000_000
OUT = konfig.OUTPUT_DIR / "e1"
HYPOTHESEN = Path(__file__).resolve().parents[1] / "docs" / "e1_hypothesen.csv"
ZELLEN, KONSTANTEN, sha, laeufe_tabelle = run_e7.ZELLEN, run_e7.KONSTANTEN, run_e7.sha, run_e7.laeufe_tabelle
STOPP_MIN_S = 240.0                      # Plan: Stopp etwa 5 min; unter 4 min gilt der Lauf nicht als E1
STOPP_SIGNATUR_FENSTER_NS = 10 * NS      # FIN/RST des Clients in den 10 s nach dem Stoppsignal
PHASE_E1 = {"gueltig": "vor_stopp", "gestoppt": "gestoppt", "erneuert": "nach_neustart",
            "erneuerung_unbestaetigt": "neustart_unbestaetigt", "unbekannt": "unbekannt", "alle": "alle"}
FLAG_FIN, FLAG_RST = 0x01, 0x04


def umbenennen(df: pd.DataFrame, spalten=("phase", "phase_bei_t_dec")) -> pd.DataFrame:
    df = df.copy()
    for s in spalten:
        if s in df.columns:
            df[s] = df[s].map(lambda p: PHASE_E1.get(str(p), str(p)))
    return df


def stoppsignal(zeitlinie: pd.DataFrame) -> str:
    m = zeitlinie[zeitlinie["action"] == "client_stop_requested"] if len(zeitlinie) else zeitlinie
    if not len(m):
        return ""
    notes = str(m["notes"].iloc[0])
    for teil in notes.replace(";", " ").split():
        if teil.startswith("signal="):
            return teil.split("=", 1)[1]
    return ""


def counter_luecken_im_stopp(condition: str, run: str, von: int | None, bis: int | None) -> int:
    p = konfig.PREPARED_DIR / "ground_truth" / "zigbee_counter_gaps.csv"
    if not p.exists() or von is None or bis is None:
        return 0
    g = pd.read_csv(p, keep_default_na=False)
    g = g[(g["condition"] == condition) & (g["run"] == run)]
    if g.empty:
        return 0
    a, b = g["t_vorher_ns"].astype("int64"), g["t_nachher_ns"].astype("int64")
    return int(((a <= bis) & (b >= von)).sum())


def readiness(bedingung: str, r: pd.DataFrame, manifest: dict) -> tuple[list[dict], dict]:
    """Readiness-Tabelle und die Zeitmarken je Run (fuer die Auswertung wiederverwendet)."""
    z, marken = [], {}

    def merke(nr: str, name: str, ok: bool, einzelheit: str = "") -> None:
        z.append({"pruefung": nr, "name": name, "bestanden": bool(ok), "einzelheit": einzelheit})

    merke("A", "Bedingung ist E1 und nicht Entwicklung/Holdout",
          bedingung in E1_BEDINGUNGEN and bedingung in konfig.NICHT_ENTWICKLUNG and bedingung not in ("E-W-B-GEN", "E-COMBI"), bedingung)
    gt = konfig.PREPARED_DIR / "ground_truth"
    ev = pd.read_csv(gt / "eval_events.csv", keep_default_na=False)
    ev = ev[ev["condition"] == bedingung]
    merke("1a", "Referenz der Sensormeldungen aus dem entschluesselten Zigbee-Verkehr",
          len(ev) > 0 and (ev["reference_source"] == "zigbee").all(), f"{len(ev)} Meldungen, Quellen {sorted(set(ev['reference_source']))}")
    zb = pd.read_csv(gt / "zigbee_events.csv", keep_default_na=False)
    zb = zb[zb["condition"] == bedingung]
    merke("1b", "Zigbee-Referenz je Run vorhanden", set(zb["run"]) >= set(r["run"]), f"Runs mit Zigbee-GT: {sorted(set(zb['run']))}")
    api = pd.read_csv(gt / "api_events.csv", keep_default_na=False)
    merke("1c", "Zustellreferenz (api_events) getrennt vorhanden", True, f"{int((api['condition'] == bedingung).sum())} API-Meldungen")
    frozen = [konfig.MELDUNGEN, konfig.A3_KANDIDATEN_ROH, konfig.A3_RUNS, konfig.EVENTS_ANKER]
    vermischt = [p.name for p in frozen if bedingung in set(pd.read_csv(p, keep_default_na=False, usecols=["condition"])["condition"])]
    merke("2", "keine E1-Zeile in eingefrorenen Entwicklungs-/Holdout-Ausgaben", not vermischt, str(vermischt))
    art_ok = [(eh.ARTEFAKT_DIR / a["datei"]).exists() and (("sha256" not in a) or sha(eh.ARTEFAKT_DIR / a["datei"]) == a["sha256"])
              for a in manifest["artefakte"]]
    merke("3a", "Modellartefakte und A3-Tabelle unveraendert (SHA-256 im Holdout-Manifest)", all(art_ok), f"{sum(art_ok)}/{len(art_ok)}")
    merke("3b", "IDS-Spezifikation v1", konfig.SPEZIFIKATION_VERSION.startswith("v1"), konfig.SPEZIFIKATION_VERSION)
    for _, run in r.iterrows():
        key = (run["condition"], run["run"])
        d = e7.run_verzeichnis(*key)
        zl = e7.lies_zeitlinie(d)
        zyk = e7.lies_clientlog(d)
        zp = e7.zeitpunkte(d, zl, int(run["valid_from_ns"]), int(run["valid_to_ns"]), zyk)
        sig = stoppsignal(zl)
        zp["stoppsignal"] = sig
        stop, restart = zp["t_stop_completed_ns"], zp["t_restart_ready_ns"]
        zp["stoppdauer_s"] = round((restart - stop) / NS, 1) if stop and restart else np.nan
        fehler_vor_stopp = int(zyk[(zyk["fehlerantwort"]) & (zyk["t_ns"] < (stop or zp["capture_end_ns"]))].shape[0]) if len(zyk) else 0
        zp["fehlerantworten_vor_stopp"] = fehler_vor_stopp
        zp["counter_luecken_im_stopp"] = counter_luecken_im_stopp(key[0], key[1], stop, restart)
        la = e7.lies_labels(d)
        im_stopp = int(((la["epoch_ns"] >= (stop or 0)) & (la["epoch_ns"] <= (restart or 0)) & la["action"].isin(e7.LABEL_KLASSE)).sum()) if len(la) and stop and restart else 0
        zp["labels_im_stopp"] = im_stopp
        marken[key] = zp
        r_ = run["run"]
        merke("4", f"{r_}: Zeitmarken Stopp/Neustart protokolliert",
              zp["t_stop_requested_ns"] is not None and zp["t_restart_requested_ns"] is not None,
              f"stop_requested={'ja' if zp['t_stop_requested_ns'] else 'fehlt'}, stop_completed={'ja' if stop else 'fehlt'}, "
              f"restart_requested={'ja' if zp['t_restart_requested_ns'] else 'fehlt'}, restart_ready={'ja' if restart else 'fehlt'}, "
              f"Marken={sorted(set(zl['action'])) if len(zl) else []}")
        merke("5", f"{r_}: Stoppsignal protokolliert (TERM oder KILL)", sig in ("TERM", "KILL"), f"signal={sig or 'fehlt'}")
        merke("6", f"{r_}: Subscription vor dem Stopp gueltig, kein unbeabsichtigter Exit",
              zp["subscription_belegt"] and fehler_vor_stopp == 0 and not zp["client_exit_unbeabsichtigt"] and zp["parse_fehler"] == 0,
              f"subscription={'belegt' if zp['subscription_belegt'] else 'fehlt'}, fehlerantworten_vor_stopp={fehler_vor_stopp}, "
              f"exit_code={zp['client_exit_code']}, parse_fehler={zp['parse_fehler']}")
        merke("7a", f"{r_}: Client-Stopp bestaetigt (kein Clientprozess, kein client_stop_failed)",
              not zp["stop_fehlgeschlagen"] and stop is not None, f"stop_completed={stop}, failed={zp['stop_fehlgeschlagen']}")
        merke("7b", f"{r_}: Neustart bestaetigt (Subscription ID im erneuerten Prozessprotokoll)", zp["erneuerung_bestaetigt"],
              f"t_resubscribe={zp['t_resubscribe_ns']}, zyklen_erneuert={zp['zyklen_erneuert']}")
        merke("8", f"{r_}: Stoppdauer >= {STOPP_MIN_S:.0f} s", bool(zp["stoppdauer_s"] >= STOPP_MIN_S) if stop and restart else False,
              f"stoppdauer_s={zp['stoppdauer_s']}")
        merke("9", f"{r_}: keine Counter-Luecke eines Sensorknotens in der Stoppphase", zp["counter_luecken_im_stopp"] == 0,
              f"luecken_im_stopp={zp['counter_luecken_im_stopp']}")
        merke("4b", f"{r_}: labels.csv vorhanden, Ereignisse in der Stoppphase", (d / "labels.csv").exists() and im_stopp >= 1,
              f"labels_im_stopp={im_stopp} (Plan: 3)")
    return z, marken


def stopp_signatur(eth: pd.DataFrame, zustand: Zustand, zp: dict) -> dict:
    """H1-a/H1-d: letzter SYN vor dem Stopp, FIN/RST des Clients nach dem Signal, Latenz bis inaktiv,
    Sendungen des Controllers nach dem Stopp (vgl. pilot_e1: Sendung in die geschlossene Verbindung)."""
    t_req, t_stop, t_restart = zp.get("t_stop_requested_ns"), zp.get("t_stop_completed_ns"), zp.get("t_restart_ready_ns")
    aus = {"stoppsignal": zp.get("stoppsignal", ""), "t_stop_requested_ns": t_req, "t_stop_completed_ns": t_stop,
           "t_letzter_syn_vor_stopp_ns": None, "letzter_syn_vor_stopp_s": np.nan, "t_erster_syn_nach_neustart_ns": None,
           "n_fin_client_nach_signal": 0, "n_rst_client_nach_signal": 0, "erstes_fin_rst_nach_signal_s": np.nan,
           "t_inaktiv_ns": None, "latenz_inaktiv_seit_letztem_syn_s": np.nan, "latenz_inaktiv_seit_stopp_s": np.nan,
           "sendungen_controller_im_stopp": 0, "erste_sendung_controller_rel_stopp_s": np.nan, "nutzlast_controller_im_stopp": 0}
    if t_req is None:
        return aus
    syn = zustand.syn8444
    vorher = syn[syn <= int(t_req)]
    if len(vorher):
        aus["t_letzter_syn_vor_stopp_ns"] = int(vorher.max())
        aus["letzter_syn_vor_stopp_s"] = round((int(t_req) - int(vorher.max())) / NS, 3)
    if t_restart is not None:
        nach = syn[syn >= int(t_stop or t_req)]
        if len(nach):
            aus["t_erster_syn_nach_neustart_ns"] = int(nach.min())
    fl = np.array([int(x, 16) if x else 0 for x in eth["tcp_flags"]], dtype=np.int64)
    t = eth["epoch_ns"].to_numpy(dtype="int64")
    vom_client = (eth["ip_src"] == konfig.CLIENT_IP).to_numpy() & (eth["tcp_dstport"].astype(str) == konfig.PORT_A3).to_numpy()
    fenster = (t >= int(t_req)) & (t <= int(t_req) + STOPP_SIGNATUR_FENSTER_NS)
    fin, rst = vom_client & fenster & ((fl & FLAG_FIN) != 0), vom_client & fenster & ((fl & FLAG_RST) != 0)
    aus["n_fin_client_nach_signal"], aus["n_rst_client_nach_signal"] = int(fin.sum()), int(rst.sum())
    beide = t[fin | rst]
    if len(beide):
        aus["erstes_fin_rst_nach_signal_s"] = round((int(beide.min()) - int(t_req)) / NS, 3)
    if t_stop is not None:
        ende = int(t_restart) if t_restart else int(t_stop) + 600 * NS
        tt = int(t_stop)
        while tt <= ende:
            if zustand.a3_pfad(tt) == "inaktiv":
                aus["t_inaktiv_ns"] = tt
                aus["latenz_inaktiv_seit_stopp_s"] = round((tt - int(t_stop)) / NS, 1)
                if aus["t_letzter_syn_vor_stopp_ns"] is not None:
                    aus["latenz_inaktiv_seit_letztem_syn_s"] = round((tt - aus["t_letzter_syn_vor_stopp_ns"]) / NS, 1)
                break
            tt += NS // 2
        vom_controller = (eth["ip_src"] == konfig.CONTROLLER_IP).to_numpy() & (eth["tcp_srcport"].astype(str) == konfig.PORT_A3).to_numpy()
        nutzlast = pd.to_numeric(eth["tcp_len"], errors="coerce").fillna(0).to_numpy(dtype="int64")
        im_stopp = vom_controller & (t > int(t_stop)) & (t < ende) & (nutzlast > 0)
        aus["sendungen_controller_im_stopp"] = int(im_stopp.sum())
        aus["nutzlast_controller_im_stopp"] = int(nutzlast[im_stopp].sum())
        if im_stopp.any():
            aus["erste_sendung_controller_rel_stopp_s"] = round((int(t[im_stopp].min()) - int(t_stop)) / NS, 3)
    return aus


def enthaltung_e1(ent: pd.DataFrame, zelle: str) -> list[dict]:
    """K-1 fuer E1 je Variante: Nenner = Entscheidungen an Zielmeldungen (ref_sensormeldung = ja)
    in der Phase gestoppt ohne Klartext-Zustellung; der Stopp ist durch die Zeitlinie belegt."""
    aus = []
    d = ent[(ent["phase"] == "gestoppt") & (ent["ref_sensormeldung"].astype(str) == "ja")
            & (ent["ref_zustellung"].astype(str) == "nein")]
    for v in konfig.VARIANTEN:
        e = d[d[v] != "keine_entscheidung"]
        n = len(e)
        aus.append({"zelle": zelle, "variante": v, "nichtzustellung_durch_stopp_mit_alert": n,
                    "enthaltung": int((e[v] == "nicht_entscheidbar").sum()), "alarm": int((e[v] == "alarm").sum()),
                    "konsistent": int((e[v] == "konsistent").sum()),
                    "anteil_enthaltung": round(float((e[v] == "nicht_entscheidbar").sum()) / n, 4) if n else np.nan,
                    "anteil_alarm": round(float((e[v] == "alarm").sum()) / n, 4) if n else np.nan,
                    "zielmeldungen_im_stopp_ohne_alert": int(((ent["phase"] == "gestoppt") & (ent["ref_sensormeldung"].astype(str) == "ja")
                                                               & (ent["IDS0"] == "keine_entscheidung")).sum())})
    return aus


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--bedingung", default=sorted(E1_BEDINGUNGEN)[0])
    ap.add_argument("--runs", nargs="*", default=None)
    ap.add_argument("--nur-pruefen", action="store_true")
    ap.add_argument("--probelauf", action="store_true",
                    help="nicht bestandene Readiness nur als Warnung, Auswertung trotzdem (Mechanikpruefung, nie ein Ergebnis)")
    ap.add_argument("--aus", default=None, help="Ausgabeordner (Standard output/e1/<Bedingung>)")
    args = ap.parse_args()
    bedingung = args.bedingung
    aus = Path(args.aus) if args.aus else OUT / bedingung
    print(f"FF2 E1 (Client-Stopp), Spezifikation {konfig.SPEZIFIKATION_VERSION}, Bedingung {bedingung}")
    if bedingung not in E1_BEDINGUNGEN:
        raise SystemExit(f"ABBRUCH: {bedingung} ist keine E1-Bedingung (utils.configs.E1_BEDINGUNGEN)")

    manifest = json.loads(eh.MANIFEST_JSON.read_text(encoding="utf-8"))
    r = laeufe_tabelle(bedingung, args.runs)
    pruef, zeitmarken = readiness(bedingung, r, manifest)
    pr = pd.DataFrame(pruef)
    aus.mkdir(parents=True, exist_ok=True)
    pr.to_csv(aus / "e1_readiness.csv", index=False, lineterminator="\n")
    print(pr.to_string(index=False).replace("\n", "\n   "))
    if not pr["bestanden"].all():
        if args.probelauf:
            print("WARNUNG (Probelauf): Readiness nicht vollstaendig bestanden; Auswertung nur zur Mechanikpruefung.")
        else:
            raise SystemExit("ABBRUCH: Readiness nicht bestanden (siehe e1_readiness.csv)")
    if args.nur_pruefen:
        return
    auswerten(bedingung, r, zeitmarken, manifest, aus)


def auswerten(bedingung: str, r: pd.DataFrame, zeitmarken: dict, manifest: dict, aus: Path, praefix: str = "e1",
              a3_umsetzung=None, experiment: str = "E1 Client-Stopp, kontrollierte Bestaetigungslaeufe",
              zusatz_manifest: dict | None = None, hinweis: str | None = None) -> None:
    """Auswertungskette nach bestandener Readiness (Holdout-Pfad, Zustand, Phasen, Zellen, Ausgaben).
    a3_umsetzung: optionale Funktion auf den A3-Kandidaten des Holdout-Pfads (Spalten nutzlast_vom,
    meldungsart) vor der Zuordnung; nur fuer gekennzeichnete Sensitivitaetsauswertungen
    (scripts/e1_sensitivitaet_tabelle.py), die Hauptauswertung ruft sie ohne auf."""
    # 1. Holdout-Pfad (laedt alle Runs der Bedingung im Datensatz)
    t = eh.werte_aus([bedingung], False, manifest, aus / "holdoutpfad")
    roots_c = e7.roots_aus_holdout(t["a1_roots"], "lr")
    roots_o = e7.oracle_aus_anker(t["anker_voll"])
    kandidaten = a3_umsetzung(t["a3_kandidaten"]) if a3_umsetzung is not None else t["a3_kandidaten"]
    a3_d = e7.a3_aus_holdout(kandidaten)
    api = pd.concat([e7.api_zustellungen(bedingung, run) for run in r["run"]], ignore_index=True)
    zyk = client_zyklen(r)
    anker_ok = e7.anker_ziele(t["anker_voll"])
    hyp = e7.lies_hypothesen(HYPOTHESEN)
    a1q = {"oracle": roots_o, "classifier_lr": roots_c}
    a3q = {"oracle": api, "detektor": a3_d}

    # 2. je Run: Zustand, Phasen, Latenzen, Stoppsignatur
    zustaende, knoten, phasen_rows, latenz_rows, signatur_rows, intervalle_je_run, zyk_je_run, labels_je_run = {}, {}, [], [], [], {}, {}, {}
    for _, run in r.iterrows():
        key = (run["condition"], run["run"])
        eth, zig = eth_frames(*key), zigbee_frames(*key)
        zustaende[key] = Zustand(eth, zig)
        alle = pd.concat([q[(q["condition"] == key[0]) & (q["run"] == key[1])] for q in a1q.values()])
        knoten[key] = e7.knoten_adressen(zig, alle["root_ns"].astype("int64").tolist())
        d = e7.run_verzeichnis(*key)
        zyk_je_run[key] = e7.lies_clientlog(d)
        labels_je_run[key] = e7.lies_labels(d)
        zp = zeitmarken[key]
        iv = e7.phasen_intervalle(zp)
        intervalle_je_run[key] = iv
        for phase, von, bis in iv:
            phasen_rows.append({"condition": key[0], "run": key[1], "phase": phase, "von_ns": von, "bis_ns": bis,
                                "dauer_s": round((bis - von) / NS, 1), "stoppsignal": zp["stoppsignal"], "stoppdauer_s": zp["stoppdauer_s"],
                                **{k: v for k, v in zp.items() if k.startswith("t_") or k in
                                   ("subscription_belegt", "client_exit_unbeabsichtigt", "client_exit_code", "stop_fehlgeschlagen",
                                    "erneuerung_bestaetigt", "fehlerantworten", "fehlerantworten_erneuert", "parse_fehler", "zyklen",
                                    "zyklen_erneuert", "counter_luecken_im_stopp", "labels_im_stopp")}})
        for row in e7.indikator_latenz(zustaende[key], zp, iv):
            if row["marke"] != "verfall_beobachtet":
                latenz_rows.append({"condition": key[0], "run": key[1], **row})
        signatur_rows.append({"condition": key[0], "run": key[1], **stopp_signatur(eth, zustaende[key], zp)})

    # 3. Zellen (wie E7)
    ent_alle, zus, bil, enth, enth_e1, hypo, refbil = [], [], [], [], [], [], []
    for a1n, a3n in ZELLEN:
        zelle = f"{a1n}x{a3n}"
        teile = []
        for _, run in r.iterrows():
            key = (run["condition"], run["run"])
            roots = a1q[a1n][(a1q[a1n]["condition"] == key[0]) & (a1q[a1n]["run"] == key[1])]
            a3 = a3q[a3n][(a3q[a3n]["condition"] == key[0]) & (a3q[a3n]["run"] == key[1])]
            kn = {rid: knoten[key].get(int(tt), "") for rid, tt in zip(roots["root_id"], roots["root_ns"])}
            e = entscheide(roots, a3, zustaende[key], kn)
            if e.empty:
                continue
            e = bewerte(e, api, zyk)
            e = e7.ergaenze_phasen(e, intervalle_je_run[key], zyk_je_run[key], zeitmarken[key])
            n = e7.nachlieferung(e, api[(api["condition"] == key[0]) & (api["run"] == key[1])], t["anker_voll"], zeitmarken[key])
            e = e.merge(n, on="root_id", how="left")
            e.insert(0, "zelle", zelle)
            e.insert(1, "aufnahmeart", run["aufnahmeart"])
            teile.append(e)
        if not teile:
            continue
        ent = pd.concat(teile, ignore_index=True)
        ent_alle.append(ent)
        exposition = float(r["valid_duration_s"].astype(float).sum()) / 3600
        for z in zusammenfassung(ent, zelle, exposition, 0.0):
            zus.append({"phase": "alle", **z})
        for phase in e7.PHASEN_ALLE:
            ep = ent[ent["phase"] == phase]
            if ep.empty:
                continue
            dauer_h = sum((bis - von) / 3.6e12 for iv in intervalle_je_run.values() for p, von, bis in iv if p == phase)
            for z in zusammenfassung(ep, zelle, dauer_h, 0.0):
                zus.append({"phase": phase, **z})
        bil.append(fehlerbilanz(ent, a1q[a1n], a3q[a3n], anker_ok, zelle).merge(
            ent[ent["gt_typ"].astype(str).str.startswith("ziel")][["gt_primaer_id", "phase"]].drop_duplicates("gt_primaer_id"),
            left_on="event_id", right_on="gt_primaer_id", how="left").drop(columns=["gt_primaer_id"]))
        enth += e7.enthaltung_bilanz(ent, zelle)
        enth_e1 += enthaltung_e1(ent, zelle)
        hypo.append(e7.hypothesen_pruefung(umbenennen(ent), hyp, zelle))
        for _, run in r.iterrows():
            key = (run["condition"], run["run"])
            rq = a1q[a1n][(a1q[a1n]["condition"] == key[0]) & (a1q[a1n]["run"] == key[1])]
            for row in e7.referenzbilanz(labels_je_run[key], t["anker_voll"], rq, ent[ent["run"] == key[1]], intervalle_je_run[key], *key):
                refbil.append({"zelle": zelle, **row})

    ent = pd.concat(ent_alle, ignore_index=True).sort_values(["zelle", "condition", "run", "root_ns"]).reset_index(drop=True)

    def schreibe(name: str, df: pd.DataFrame) -> None:
        df = umbenennen(df)
        df.to_csv(aus / name, index=False, encoding="utf-8", lineterminator="\n")
        print(f"   geschrieben: {aus.name}/{name} ({len(df)} Zeilen)")

    schreibe(f"{praefix}_entscheidungen.csv", ent)
    schreibe(f"{praefix}_zusammenfassung.csv", pd.DataFrame(zus))
    schreibe(f"{praefix}_fehlerbilanz.csv", pd.concat(bil, ignore_index=True))
    schreibe(f"{praefix}_enthaltung_e7definition.csv", pd.DataFrame(enth))
    schreibe(f"{praefix}_enthaltung.csv", pd.DataFrame(enth_e1))
    schreibe(f"{praefix}_phasen.csv", pd.DataFrame(phasen_rows))
    schreibe(f"{praefix}_indikator_latenz.csv", pd.DataFrame(latenz_rows))
    schreibe(f"{praefix}_stopp_signatur.csv", pd.DataFrame(signatur_rows))
    schreibe(f"{praefix}_hypothesen_pruefung.csv", pd.concat(hypo, ignore_index=True) if hypo else pd.DataFrame())
    schreibe(f"{praefix}_referenzbilanz.csv", pd.DataFrame(refbil))
    eingaben = {str(p.relative_to(konfig.BL_ROOT)): sha(p) for p in [eh.MANIFEST_JSON] + [eh.ARTEFAKT_DIR / a["datei"] for a in manifest["artefakte"]]}
    for _, run in r.iterrows():
        d = e7.run_verzeichnis(run["condition"], run["run"])
        for name in ("labels.csv", konfig.E7_ZEITLINIE, konfig.E7_PROZESSLOG, konfig.E7_PROZESSLOG_ERNEUERT) + tuple(p.name for p in d.glob("longpoll_events*.jsonl")):
            if (d / name).exists():
                eingaben[str((d / name).relative_to(konfig.BL_ROOT))] = sha(d / name)
    man = {"spezifikation": konfig.SPEZIFIKATION_VERSION, "experiment": experiment,
           "bedingung": bedingung, "runs": r["run"].tolist(), "stoppsignal_je_run": {k[1]: v["stoppsignal"] for k, v in zeitmarken.items()},
           "exposition_h": round(float(r["valid_duration_s"].astype(float).sum()) / 3600, 3),
           "konstanten_ns": {k: int(getattr(konfig, k)) for k in KONSTANTEN}, "fehlerschleife_min": konfig.FEHLERSCHLEIFE_MIN,
           "stopp_min_s": STOPP_MIN_S, "zellen": [f"{a}x{b}" for a, b in ZELLEN], "varianten": list(konfig.VARIANTEN),
           "holdout_manifest_sha256": sha(eh.MANIFEST_JSON), "hypothesen_sha256": sha(HYPOTHESEN), "eingaben_sha256": eingaben,
           "hinweis": hinweis or "Regeln, Fenster, Indikatoren und Tabelle wie E0 (v1); keine Anpassung an E1. Hypothesen vorab eingefroren.",
           **(zusatz_manifest or {})}
    (aus / "manifest.json").write_text(json.dumps(man, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    pd.set_option("display.width", 220)
    z = umbenennen(pd.DataFrame(zus))
    print("\n   Zusammenfassung je Phase (LR x Detektor):")
    print(z[(z["zelle"] == "classifier_lrxdetektor")][["phase", "variante", "entscheidungen", "konsistent", "alarm", "nicht_entscheidbar", "richtig",
                                                        "begruendet", "uebersehen", "enthaltung_korrekt", "unbegruendete_alarme"]].to_string(index=False).replace("\n", "\n      "))
    print("\n   K-1 (E1): Enthaltung bei Nichtzustellung durch den Stopp:")
    print(pd.DataFrame(enth_e1).to_string(index=False).replace("\n", "\n      "))
    print("\n   Stoppsignatur:")
    print(pd.DataFrame(signatur_rows)[["run", "stoppsignal", "letzter_syn_vor_stopp_s", "n_fin_client_nach_signal", "n_rst_client_nach_signal",
                                        "latenz_inaktiv_seit_letztem_syn_s", "latenz_inaktiv_seit_stopp_s", "sendungen_controller_im_stopp"]].to_string(index=False).replace("\n", "\n      "))
    h = pd.concat(hypo, ignore_index=True) if hypo else pd.DataFrame()
    if len(h):
        k = h[~h["phasenrand"].astype(bool)]
        print(f"\n   Hypothesen (ausserhalb des Phasenrands): {int(k['treffer_ausgang'].sum())}/{len(k)} Ausgaenge und "
              f"{int(k['treffer_bewertung'].sum())}/{len(k)} Bewertungen wie erwartet; {int(h['phasenrand'].astype(bool).sum())} Zeilen am "
              f"Phasenrand getrennt ({praefix}_hypothesen_pruefung.csv)")


if __name__ == "__main__":
    main()
