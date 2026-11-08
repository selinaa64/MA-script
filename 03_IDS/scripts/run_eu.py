#!/usr/bin/env python3
"""EU (Cloud-/Uplink-Trennung) auswerten: kontrollierte Bestaetigungslaeufe der Bedingung E-U-B.
Vorbereitet 01.11.2026 (AUFNAHMEPLAN_E1_E7.md, Abschnitt 1b); noch keine Aufnahme.
Derselbe Pfad wie E7/E1 (scripts/run_e7.py, scripts/run_e1.py): Holdout-Pfad
(problem_b/eval_holdout.werte_aus), dann die IDS-Kette wie E0 (Zustand, Entscheider, Referenz,
Metriken, Spezifikation v1) und die Phasen-/Referenzergaenzungen aus ids/e7.py. Keine Regel, kein
Fenster, keine Schwelle wird fuer EU geaendert; a2_luecke bleibt Kontext und nie Veto (v1).
Aufruf aus 03_IDS/:
    python scripts/run_eu.py                      # alle nutzbaren Runs von E-U-B
    python scripts/run_eu.py --runs run01         # nur ein Run
    python scripts/run_eu.py --nur-pruefen        # Readiness-Pruefung, keine Auswertung
WAS DIE TRENNUNG IST: Der Pi (Router des Controllers) verwirft in der Phase "getrennt" den
weitergeleiteten Verkehr Controller <-> Cloud (FORWARD eth0<->wlan0, capture_eu.sh). Der lokale
Long-Poll-Client auf dem Pi laeuft durch; es gibt keinen Stopp und keinen Neustart.
PHASEN je Run (aus e7_timeline.csv):
    vor_trennung             Aufnahmebeginn bis uplink_block_applied
    getrennt                 uplink_block_applied bis uplink_restore_applied
    nach_wiederherstellung   ab uplink_restore_applied (nur mit bestaetigter Wiederherstellung)
    (ohne Marke uplink_restore_applied heisst die Restphase wiederherstellung_unbestaetigt)
Die Zustellungserwartung ist in allen Phasen "ja" (Subscription gueltig, Client laeuft); ob die
lokale Zustellung ohne Cloud weiterlaeuft, ist die Hypothese H-U-b und wird gemessen, nicht
unterstellt (docs/eu_hypothesen.csv).
READINESS (Abbruch bei Verstoss):
    Bedingung in utils.configs.EU_BEDINGUNGEN; Stufen 0-3 gelaufen; Zigbee-Referenz; Artefakte
    unveraendert; Zeitmarken Trennung/Wiederherstellung; Regeln protokolliert; Subscription die ganze
    Aufnahme gueltig (keine Fehlerantwort, kein CLIENT_EXIT); Trennung und Wiederherstellung
    bestaetigt; Trenndauer >= TRENN_MIN_S; keine Counter-Luecke eines Sensorknotens in der
    Trennung; labels.csv mit Ereignissen in der Trennung; Trennung wirksam (kein 443-Paket der
    Cloud im eth0-Mitschnitt waehrend der Trennung).
ZUSAETZLICH zu E7/E1:
    eu_uplink_signatur.csv  je Run: letztes Cloud-Paket vor der Trennung, 443-Pakete des
                            Controllers (SYN-Wiederholungen) und der Cloud in der Trennung, Latenz
                            bis a2_luecke = True ab der Trennung (H-U-a) und bis a2_luecke = False
                            ab der Wiederherstellung (H-U-d), a3_pfad-Zustaende in der Trennung
                            (H-U-c), Client-Zyklen je Phase, 443-Bytes 60 s vor der Trennung und
                            60 s nach der Wiederherstellung (Nachholverkehr)
    eu_zustellung.csv       je Zelle, Phase, Variante: Entscheidungen an Zielmeldungen mit und
                            ohne Klartext-Zustellung und ihre Ausgaenge (H-U-b: Zustellung laeuft
                            lokal weiter; andernfalls Nichtzustellung mit K-1 nach E7-Definition)
Ausgaben nur unter 03_IDS/output/eu/<Bedingung>/.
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
from run_e1 import counter_luecken_im_stopp  # noqa: E402
sys.path.insert(0, str(konfig.BL_ROOT / "models"))
import eval_holdout as eh  # noqa: E402
from utils.configs import EU_BEDINGUNGEN  # noqa: E402

NS = 1_000_000_000
OUT = konfig.OUTPUT_DIR / "eu"
HYPOTHESEN = Path(__file__).resolve().parents[1] / "docs" / "eu_hypothesen.csv"
ZELLEN, KONSTANTEN, sha, laeufe_tabelle = run_e7.ZELLEN, run_e7.KONSTANTEN, run_e7.sha, run_e7.laeufe_tabelle
TRENN_MIN_S = 240.0                      # Plan: Trennung etwa 5 min; unter 4 min gilt der Lauf nicht als EU
NACHHOL_FENSTER_NS = 60 * NS             # 443-Bytes 60 s vor der Trennung und 60 s nach der Wiederherstellung
PHASEN_EU = ("vor_trennung", "getrennt", "nach_wiederherstellung", "wiederherstellung_unbestaetigt")
FLAG_SYN, FLAG_ACK = 0x02, 0x10


def marke(zeitlinie: pd.DataFrame, action: str):
    m = zeitlinie[zeitlinie["action"] == action] if len(zeitlinie) else zeitlinie
    return int(m["epoch_ns"].iloc[0]) if len(m) else None


def notiz(zeitlinie: pd.DataFrame, action: str) -> str:
    m = zeitlinie[zeitlinie["action"] == action] if len(zeitlinie) else zeitlinie
    return str(m["notes"].iloc[0]) if len(m) else ""


def zeitpunkte_eu(run_dir: Path, zl: pd.DataFrame, vf: int, vt: int, zyk: pd.DataFrame) -> dict:
    """E7-Zeitmarken (Subscription, Client-Exit, Zyklen) plus die Uplink-Marken. Stopp-/Neustartmarken
    bleiben None: der Client laeuft durch."""
    z = e7.zeitpunkte(run_dir, zl, vf, vt, zyk)
    z["t_block_requested_ns"] = marke(zl, "uplink_block_requested")
    z["block_fehlgeschlagen"] = marke(zl, "uplink_block_failed") is not None
    z["t_block_applied_ns"] = None if z["block_fehlgeschlagen"] else marke(zl, "uplink_block_applied")
    z["t_restore_requested_ns"] = marke(zl, "uplink_restore_requested")
    z["restore_fehlgeschlagen"] = marke(zl, "uplink_restore_failed") is not None
    z["t_restore_applied_ns"] = marke(zl, "uplink_restore_applied")
    z["wiederherstellung_bestaetigt"] = z["t_restore_applied_ns"] is not None and not z["restore_fehlgeschlagen"]
    z["regeln"] = notiz(zl, "uplink_block_requested")
    a, b = z["t_block_applied_ns"], z["t_restore_applied_ns"]
    z["trenndauer_s"] = round((b - a) / NS, 1) if a and b else np.nan
    z["client_checks"] = ";".join(f"{p}:{n}" for p, n in zip(zl.loc[zl["action"] == "client_check", "phase"],
                                                             zl.loc[zl["action"] == "client_check", "notes"])) if len(zl) else ""
    return z


def intervalle_eu(z: dict) -> list[tuple[str, int, int]]:
    start, ende = z["capture_start_ns"], z["capture_end_ns"]
    marken = [("getrennt", z.get("t_block_applied_ns")),
              ("nach_wiederherstellung" if z.get("wiederherstellung_bestaetigt") else "wiederherstellung_unbestaetigt",
               z.get("t_restore_applied_ns"))]
    marken = sorted([(p, t) for p, t in marken if t is not None], key=lambda x: x[1])
    aus, phase, von = [], "vor_trennung", start
    for p, t in marken:
        t = max(min(t, ende), start)
        if t > von:
            aus.append((phase, von, t))
        phase, von = p, t
    if ende > von:
        aus.append((phase, von, ende))
    return aus


def cloudseitig(eth: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Zeitpunkte der 443-Pakete, getrennt nach Richtung: vom Controller (Quelle CONTROLLER_IP) und
    von der Cloud (Ziel CONTROLLER_IP); dazu Flags und Nutzlast. Diagnose, keine Regel."""
    t = eth["epoch_ns"].to_numpy(dtype="int64")
    p443 = ((eth["tcp_srcport"].astype(str) == konfig.PORT_A2) | (eth["tcp_dstport"].astype(str) == konfig.PORT_A2)).to_numpy()
    vom_c = p443 & (eth["ip_src"] == konfig.CONTROLLER_IP).to_numpy()
    von_cloud = p443 & (eth["ip_dst"] == konfig.CONTROLLER_IP).to_numpy()
    return t, vom_c, von_cloud, np.array([int(x, 16) if x else 0 for x in eth["tcp_flags"]], dtype=np.int64)


def uplink_signatur(eth: pd.DataFrame, zustand: Zustand, zp: dict, iv: list, zyk: pd.DataFrame) -> dict:
    t, vom_c, von_cloud, fl = cloudseitig(eth)
    nutzlast = pd.to_numeric(eth["tcp_len"], errors="coerce").fillna(0).to_numpy(dtype="int64")
    a, b = zp.get("t_block_applied_ns"), zp.get("t_restore_applied_ns")
    ende_block = int(b) if b else zp["capture_end_ns"]
    aus = {"t_block_applied_ns": a, "t_restore_applied_ns": b, "trenndauer_s": zp.get("trenndauer_s"),
           "t_letztes_cloudpaket_vor_trennung_ns": None, "letztes_cloudpaket_vor_trennung_s": np.nan,
           "n443_controller_in_trennung": 0, "n443_controller_syn_in_trennung": 0, "n443_cloud_in_trennung": 0,
           "groesste_443_luecke_in_trennung_s": np.nan,
           "t_a2_luecke_ns": None, "latenz_a2_luecke_seit_trennung_s": np.nan, "a2_luecke_erreicht": False,
           "anteil_zeit_a2_luecke_in_trennung": np.nan,
           "a3_zustaende_in_trennung": "", "a3_inaktiv_oder_fehlerschleife_in_trennung": False,
           "t_erstes_cloudpaket_nach_wiederherstellung_ns": None, "erstes_cloudpaket_nach_wiederherstellung_s": np.nan,
           "latenz_a2_verbunden_seit_wiederherstellung_s": np.nan,
           "bytes443_60s_vor_trennung": 0, "bytes443_60s_nach_wiederherstellung": 0,
           **{f"zyklen_{p}": 0 for p in PHASEN_EU}, **{f"fehlerantworten_{p}": 0 for p in PHASEN_EU}}
    if len(zyk):
        for p, von, bis in iv:
            w = zyk[(zyk["t_ns"] >= von) & (zyk["t_ns"] < bis)]
            aus[f"zyklen_{p}"] = int(len(w))
            aus[f"fehlerantworten_{p}"] = int(w["fehlerantwort"].sum())
    if a is None:
        return aus
    a = int(a)
    vorher = t[von_cloud & (t < a)]
    if len(vorher):
        aus["t_letztes_cloudpaket_vor_trennung_ns"] = int(vorher.max())
        aus["letztes_cloudpaket_vor_trennung_s"] = round((a - int(vorher.max())) / NS, 3)
    im = (t >= a) & (t < ende_block)
    aus["n443_controller_in_trennung"] = int((vom_c & im).sum())
    aus["n443_controller_syn_in_trennung"] = int((vom_c & im & ((fl & FLAG_SYN) != 0) & ((fl & FLAG_ACK) == 0)).sum())
    aus["n443_cloud_in_trennung"] = int((von_cloud & im).sum())
    t443 = np.sort(t[(vom_c | von_cloud) & im])
    if len(t443) > 1:
        aus["groesste_443_luecke_in_trennung_s"] = round(float(np.diff(t443).max()) / NS, 2)
    tt, n_luecke, n_gesamt, zustaende = a, 0, 0, {}
    while tt < ende_block:
        n_gesamt += 1
        if zustand.a2_luecke(tt):
            n_luecke += 1
            if aus["t_a2_luecke_ns"] is None:
                aus["t_a2_luecke_ns"], aus["a2_luecke_erreicht"] = tt, True
                aus["latenz_a2_luecke_seit_trennung_s"] = round((tt - a) / NS, 1)
        s = zustand.a3_pfad(tt)
        zustaende[s] = zustaende.get(s, 0) + 1
        tt += NS // 2
    aus["anteil_zeit_a2_luecke_in_trennung"] = round(n_luecke / n_gesamt, 4) if n_gesamt else np.nan
    aus["a3_zustaende_in_trennung"] = ";".join(f"{k}:{v}" for k, v in sorted(zustaende.items()))
    aus["a3_inaktiv_oder_fehlerschleife_in_trennung"] = any(k != "aktiv" for k in zustaende)
    aus["bytes443_60s_vor_trennung"] = int(nutzlast[(vom_c | von_cloud) & (t >= a - NACHHOL_FENSTER_NS) & (t < a)].sum())
    if b is not None:
        b = int(b)
        nach = t[von_cloud & (t >= b)]
        if len(nach):
            aus["t_erstes_cloudpaket_nach_wiederherstellung_ns"] = int(nach.min())
            aus["erstes_cloudpaket_nach_wiederherstellung_s"] = round((int(nach.min()) - b) / NS, 3)
        tt = b
        while tt <= zp["capture_end_ns"]:
            if not zustand.a2_luecke(tt):
                aus["latenz_a2_verbunden_seit_wiederherstellung_s"] = round((tt - b) / NS, 1)
                break
            tt += NS // 2
        aus["bytes443_60s_nach_wiederherstellung"] = int(nutzlast[(vom_c | von_cloud) & (t >= b) & (t < b + NACHHOL_FENSTER_NS)].sum())
    return aus


def readiness(bedingung: str, r: pd.DataFrame, manifest: dict) -> tuple[list[dict], dict]:
    z, marken = [], {}

    def merke(nr: str, name: str, ok: bool, einzelheit: str = "") -> None:
        z.append({"pruefung": nr, "name": name, "bestanden": bool(ok), "einzelheit": einzelheit})

    merke("A", "Bedingung ist EU und nicht Entwicklung/Holdout",
          bedingung in EU_BEDINGUNGEN and bedingung in konfig.NICHT_ENTWICKLUNG and bedingung not in ("E-W-B-GEN", "E-COMBI"), bedingung)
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
    merke("2", "keine EU-Zeile in eingefrorenen Entwicklungs-/Holdout-Ausgaben", not vermischt, str(vermischt))
    art_ok = [(eh.ARTEFAKT_DIR / a["datei"]).exists() and (("sha256" not in a) or sha(eh.ARTEFAKT_DIR / a["datei"]) == a["sha256"])
              for a in manifest["artefakte"]]
    merke("3a", "Modellartefakte und A3-Tabelle unveraendert (SHA-256 im Holdout-Manifest)", all(art_ok), f"{sum(art_ok)}/{len(art_ok)}")
    merke("3b", "IDS-Spezifikation v1", konfig.SPEZIFIKATION_VERSION.startswith("v1"), konfig.SPEZIFIKATION_VERSION)
    for _, run in r.iterrows():
        key = (run["condition"], run["run"])
        d = e7.run_verzeichnis(*key)
        zl = e7.lies_zeitlinie(d)
        zyk = e7.lies_clientlog(d)
        zp = zeitpunkte_eu(d, zl, int(run["valid_from_ns"]), int(run["valid_to_ns"]), zyk)
        a, b = zp["t_block_applied_ns"], zp["t_restore_applied_ns"]
        zp["counter_luecken_in_trennung"] = counter_luecken_im_stopp(key[0], key[1], a, b)
        la = e7.lies_labels(d)
        in_tr = int(((la["epoch_ns"] >= (a or 0)) & (la["epoch_ns"] <= (b or 0)) & la["action"].isin(e7.LABEL_KLASSE)).sum()) if len(la) and a and b else 0
        zp["labels_in_trennung"] = in_tr
        eth = eth_frames(*key)
        t, vom_c, von_cloud, _ = cloudseitig(eth)
        zp["n443_cloud_in_trennung"] = int((von_cloud & (t >= int(a)) & (t < int(b))).sum()) if a and b else -1
        zp["n443_cloud_vorher"] = int((von_cloud & (t < int(a))).sum()) if a else 0
        marken[key] = zp
        r_ = run["run"]
        merke("4", f"{r_}: Zeitmarken Trennung/Wiederherstellung protokolliert",
              zp["t_block_requested_ns"] is not None and zp["t_restore_requested_ns"] is not None,
              f"block_requested={'ja' if zp['t_block_requested_ns'] else 'fehlt'}, block_applied={'ja' if a else 'fehlt'}, "
              f"restore_requested={'ja' if zp['t_restore_requested_ns'] else 'fehlt'}, restore_applied={'ja' if b else 'fehlt'}, "
              f"Marken={sorted(set(zl['action'])) if len(zl) else []}")
        merke("5", f"{r_}: Regeln der Trennung protokolliert (FORWARD-DROP)", "FORWARD" in zp["regeln"] and "DROP" in zp["regeln"], zp["regeln"][:120])
        # Client-Exit erst nach capture_end ist zulaessig (der Client wird nach der Aufnahme planmaessig beendet)
        exit_ok = zp["client_exit_ns"] is None or int(zp["client_exit_ns"]) > int(zp["capture_end_ns"])
        merke("6", f"{r_}: Subscription die ganze Aufnahme gueltig, Client laeuft durch (Exit nur nach capture_end)",
              zp["subscription_belegt"] and zp["fehlerantworten"] == 0 and exit_ok and zp["parse_fehler"] == 0
              and "alive=NEIN" not in zp["client_checks"],
              f"subscription={'belegt' if zp['subscription_belegt'] else 'fehlt'}, fehlerantworten={zp['fehlerantworten']}, "
              f"exit_code={zp['client_exit_code']}, parse_fehler={zp['parse_fehler']}, client_checks={zp['client_checks']}")
        merke("7a", f"{r_}: Trennung bestaetigt (uplink_block_applied, kein uplink_block_failed)",
              not zp["block_fehlgeschlagen"] and a is not None, f"block_applied={a}, failed={zp['block_fehlgeschlagen']}")
        merke("7b", f"{r_}: Wiederherstellung bestaetigt (uplink_restore_applied, kein uplink_restore_failed)",
              zp["wiederherstellung_bestaetigt"], f"restore_applied={b}, failed={zp['restore_fehlgeschlagen']}")
        merke("8", f"{r_}: Trenndauer >= {TRENN_MIN_S:.0f} s", bool(zp["trenndauer_s"] >= TRENN_MIN_S) if a and b else False,
              f"trenndauer_s={zp['trenndauer_s']}")
        merke("9", f"{r_}: keine Counter-Luecke eines Sensorknotens in der Trennung", zp["counter_luecken_in_trennung"] == 0,
              f"luecken_in_trennung={zp['counter_luecken_in_trennung']}")
        merke("4b", f"{r_}: labels.csv vorhanden, Ereignisse in der Trennung", (d / "labels.csv").exists() and in_tr >= 1,
              f"labels_in_trennung={in_tr} (Plan: 3)")
        merke("10", f"{r_}: Trennung wirksam (kein 443-Paket der Cloud waehrend der Trennung; vorher welche)",
              zp["n443_cloud_in_trennung"] == 0 and zp["n443_cloud_vorher"] > 0,
              f"cloud443_in_trennung={zp['n443_cloud_in_trennung']}, cloud443_vorher={zp['n443_cloud_vorher']}")
    return z, marken


def ergaenze_phasen_eu(e: pd.DataFrame, iv: list, zyk: pd.DataFrame, zp: dict) -> pd.DataFrame:
    """Phasen wie E7, aber Zustellungserwartung 'ja' in allen Phasen (Subscription gueltig, Client laeuft);
    Subscription-Beleg wie in der E7-Phase 'gueltig'."""
    e = e7.ergaenze_phasen(e, iv, zyk, zp)
    e["ref_subscription"] = "ja"
    e["ref_subscription_beleg"] = [e7._subscription_beleg(int(t), "gueltig", zyk, zp) for t in e["root_ns"]]
    e["befund"] = [e7.befund(str(m), str(i), str(zu), "ja", bool(lv)) for m, i, zu, lv in
                   zip(e["a3_meldungsart"], e["IDS0"], e["ref_zustellung"], e["log_verlaesslich"])]
    return e


def zustellung_eu(ent: pd.DataFrame, zelle: str) -> list[dict]:
    """H-U-b je Phase und Variante: Entscheidungen an Zielmeldungen (ref_sensormeldung = ja), getrennt nach
    Klartext-Zustellung ja/verspaetet/nein, mit den Ausgaengen."""
    aus = []
    sm = ent["ref_sensormeldung"].astype(str) == "ja"
    for phase in ["alle"] + [p for p in PHASEN_EU if (ent["phase"] == p).any()]:
        m = pd.Series(True, index=ent.index) if phase == "alle" else (ent["phase"] == phase)
        for v in konfig.VARIANTEN:
            d = ent[m & sm & (ent[v] != "keine_entscheidung")]
            zu = d["ref_zustellung"].astype(str)
            row = {"zelle": zelle, "phase": phase, "variante": v, "zielentscheidungen": len(d),
                   "zugestellt": int(zu.isin(["ja", "verspaetet"]).sum()), "nicht_zugestellt": int((zu == "nein").sum()),
                   "nicht_zugestellt_bestaetigt": int(d["nichtzustellung_bestaetigt"].astype(bool).sum())}
            for ausgang in ("konsistent", "alarm", "nicht_entscheidbar"):
                row[f"{ausgang}_bei_zustellung"] = int(((d[v] == ausgang) & zu.isin(["ja", "verspaetet"])).sum())
                row[f"{ausgang}_bei_nichtzustellung"] = int(((d[v] == ausgang) & (zu == "nein")).sum())
            aus.append(row)
    return aus


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--bedingung", default=sorted(EU_BEDINGUNGEN)[0])
    ap.add_argument("--runs", nargs="*", default=None)
    ap.add_argument("--nur-pruefen", action="store_true")
    ap.add_argument("--probelauf", action="store_true",
                    help="nicht bestandene Readiness nur als Warnung, Auswertung trotzdem (Mechanikpruefung, nie ein Ergebnis)")
    ap.add_argument("--aus", default=None, help="Ausgabeordner (Standard output/eu/<Bedingung>)")
    args = ap.parse_args()
    bedingung = args.bedingung
    aus = Path(args.aus) if args.aus else OUT / bedingung
    print(f"FF2 EU (Uplink-Trennung), Spezifikation {konfig.SPEZIFIKATION_VERSION}, Bedingung {bedingung}")
    if bedingung not in EU_BEDINGUNGEN:
        if args.probelauf:
            print(f"WARNUNG (Probelauf): {bedingung} ist keine EU-Bedingung; nur Mechanikpruefung.")
        else:
            raise SystemExit(f"ABBRUCH: {bedingung} ist keine EU-Bedingung (utils.configs.EU_BEDINGUNGEN)")

    manifest = json.loads(eh.MANIFEST_JSON.read_text(encoding="utf-8"))
    r = laeufe_tabelle(bedingung, args.runs)
    pruef, zeitmarken = readiness(bedingung, r, manifest)
    pr = pd.DataFrame(pruef)
    aus.mkdir(parents=True, exist_ok=True)
    pr.to_csv(aus / "eu_readiness.csv", index=False, lineterminator="\n")
    print(pr.to_string(index=False).replace("\n", "\n   "))
    if not pr["bestanden"].all():
        if args.probelauf:
            print("WARNUNG (Probelauf): Readiness nicht vollstaendig bestanden; Auswertung nur zur Mechanikpruefung.")
        else:
            raise SystemExit("ABBRUCH: Readiness nicht bestanden (siehe eu_readiness.csv)")
    if args.nur_pruefen:
        return

    # 1. Holdout-Pfad (laedt alle Runs der Bedingung im Datensatz)
    t = eh.werte_aus([bedingung], False, manifest, aus / "holdoutpfad")
    roots_c = e7.roots_aus_holdout(t["a1_roots"], "lr")
    roots_o = e7.oracle_aus_anker(t["anker_voll"])
    a3_d = e7.a3_aus_holdout(t["a3_kandidaten"])
    api = pd.concat([e7.api_zustellungen(bedingung, run) for run in r["run"]], ignore_index=True)
    zyk = client_zyklen(r)
    anker_ok = e7.anker_ziele(t["anker_voll"])
    hyp = e7.lies_hypothesen(HYPOTHESEN)
    a1q = {"oracle": roots_o, "classifier_lr": roots_c}
    a3q = {"oracle": api, "detektor": a3_d}

    # 2. je Run: Zustand, Phasen, Uplink-Signatur
    zustaende, knoten, phasen_rows, signatur_rows, intervalle_je_run, zyk_je_run, labels_je_run = {}, {}, [], [], {}, {}, {}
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
        iv = intervalle_eu(zp)
        intervalle_je_run[key] = iv
        for phase, von, bis in iv:
            phasen_rows.append({"condition": key[0], "run": key[1], "phase": phase, "von_ns": von, "bis_ns": bis,
                                "dauer_s": round((bis - von) / NS, 1), "trenndauer_s": zp["trenndauer_s"], "regeln": zp["regeln"],
                                **{k: v for k, v in zp.items() if k.startswith("t_") or k in
                                   ("subscription_belegt", "client_exit_unbeabsichtigt", "client_exit_code", "block_fehlgeschlagen",
                                    "restore_fehlgeschlagen", "wiederherstellung_bestaetigt", "fehlerantworten", "parse_fehler", "zyklen",
                                    "counter_luecken_in_trennung", "labels_in_trennung", "n443_cloud_in_trennung", "client_checks")}})
        signatur_rows.append({"condition": key[0], "run": key[1], **uplink_signatur(eth, zustaende[key], zp, iv, zyk_je_run[key])})

    # 3. Zellen (wie E7/E1)
    ent_alle, zus, bil, enth, zust, hypo, refbil = [], [], [], [], [], [], []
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
            e = ergaenze_phasen_eu(e, intervalle_je_run[key], zyk_je_run[key], zeitmarken[key])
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
        for phase in PHASEN_EU:
            ep = ent[ent["phase"] == phase]
            if ep.empty:
                continue
            dauer_h = sum((bis - von) / 3.6e12 for iv in intervalle_je_run.values() for p, von, bis in iv if p == phase)
            for z in zusammenfassung(ep, zelle, dauer_h, 0.0):
                zus.append({"phase": phase, **z})
        bil.append(fehlerbilanz(ent, a1q[a1n], a3q[a3n], anker_ok, zelle).merge(
            ent[ent["gt_typ"].astype(str).str.startswith("ziel")][["gt_primaer_id", "phase"]].drop_duplicates("gt_primaer_id"),
            left_on="event_id", right_on="gt_primaer_id", how="left").drop(columns=["gt_primaer_id"]))
        enth += [{**z} for z in e7.enthaltung_bilanz(ent, zelle)]       # K-1 nach E7-Definition (nur relevant, falls H-U-b widerlegt)
        zust += zustellung_eu(ent, zelle)
        hypo.append(e7.hypothesen_pruefung(ent, hyp, zelle))
        for _, run in r.iterrows():
            key = (run["condition"], run["run"])
            rq = a1q[a1n][(a1q[a1n]["condition"] == key[0]) & (a1q[a1n]["run"] == key[1])]
            for row in e7.referenzbilanz(labels_je_run[key], t["anker_voll"], rq, ent[ent["run"] == key[1]], intervalle_je_run[key], *key):
                refbil.append({"zelle": zelle, **row})

    ent = pd.concat(ent_alle, ignore_index=True).sort_values(["zelle", "condition", "run", "root_ns"]).reset_index(drop=True)

    def schreibe(name: str, df: pd.DataFrame) -> None:
        df.to_csv(aus / name, index=False, encoding="utf-8", lineterminator="\n")
        print(f"   geschrieben: {aus.name}/{name} ({len(df)} Zeilen)")

    schreibe("eu_entscheidungen.csv", ent)
    schreibe("eu_zusammenfassung.csv", pd.DataFrame(zus))
    schreibe("eu_fehlerbilanz.csv", pd.concat(bil, ignore_index=True))
    schreibe("eu_enthaltung_e7definition.csv", pd.DataFrame(enth))
    schreibe("eu_zustellung.csv", pd.DataFrame(zust))
    schreibe("eu_phasen.csv", pd.DataFrame(phasen_rows))
    schreibe("eu_uplink_signatur.csv", pd.DataFrame(signatur_rows))
    schreibe("eu_hypothesen_pruefung.csv", pd.concat(hypo, ignore_index=True) if hypo else pd.DataFrame())
    schreibe("eu_referenzbilanz.csv", pd.DataFrame(refbil))
    eingaben = {str(p.relative_to(konfig.BL_ROOT)): sha(p) for p in [eh.MANIFEST_JSON] + [eh.ARTEFAKT_DIR / a["datei"] for a in manifest["artefakte"]]}
    for _, run in r.iterrows():
        d = e7.run_verzeichnis(run["condition"], run["run"])
        for name in ("labels.csv", konfig.E7_ZEITLINIE, konfig.E7_PROZESSLOG, "uplink_regeln.txt") + tuple(p.name for p in d.glob("longpoll_events*.jsonl")):
            if (d / name).exists():
                eingaben[str((d / name).relative_to(konfig.BL_ROOT))] = sha(d / name)
    man = {"spezifikation": konfig.SPEZIFIKATION_VERSION, "experiment": "EU Uplink-Trennung, kontrollierte Bestaetigungslaeufe",
           "bedingung": bedingung, "runs": r["run"].tolist(), "regeln_je_run": {k[1]: v["regeln"] for k, v in zeitmarken.items()},
           "exposition_h": round(float(r["valid_duration_s"].astype(float).sum()) / 3600, 3),
           "konstanten_ns": {k: int(getattr(konfig, k)) for k in KONSTANTEN}, "fehlerschleife_min": konfig.FEHLERSCHLEIFE_MIN,
           "trenn_min_s": TRENN_MIN_S, "zellen": [f"{a}x{b}" for a, b in ZELLEN], "varianten": list(konfig.VARIANTEN),
           "holdout_manifest_sha256": sha(eh.MANIFEST_JSON), "hypothesen_sha256": sha(HYPOTHESEN), "eingaben_sha256": eingaben,
           "hinweis": "Regeln, Fenster, Indikatoren und Tabelle wie E0 (v1); a2_luecke nur Kontext, nie Veto; keine Anpassung an EU. "
                      "Hypothesen vorab eingefroren."}
    (aus / "manifest.json").write_text(json.dumps(man, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    pd.set_option("display.width", 220)
    z = pd.DataFrame(zus)
    print("\n   Zusammenfassung je Phase (LR x Detektor):")
    print(z[(z["zelle"] == "classifier_lrxdetektor")][["phase", "variante", "entscheidungen", "konsistent", "alarm", "nicht_entscheidbar", "richtig",
                                                        "begruendet", "uebersehen", "enthaltung_korrekt", "unbegruendete_alarme"]].to_string(index=False).replace("\n", "\n      "))
    print("\n   H-U-b: Zustellung je Phase (LR x Detektor):")
    zz = pd.DataFrame(zust)
    print(zz[zz["zelle"] == "classifier_lrxdetektor"].to_string(index=False).replace("\n", "\n      "))
    print("\n   Uplink-Signatur:")
    print(pd.DataFrame(signatur_rows)[["run", "trenndauer_s", "n443_controller_in_trennung", "n443_controller_syn_in_trennung", "n443_cloud_in_trennung",
                                        "latenz_a2_luecke_seit_trennung_s", "anteil_zeit_a2_luecke_in_trennung", "a3_zustaende_in_trennung",
                                        "erstes_cloudpaket_nach_wiederherstellung_s", "latenz_a2_verbunden_seit_wiederherstellung_s",
                                        "zyklen_getrennt", "fehlerantworten_getrennt"]].to_string(index=False).replace("\n", "\n      "))
    h = pd.concat(hypo, ignore_index=True) if hypo else pd.DataFrame()
    if len(h):
        k = h[~h["phasenrand"].astype(bool)]
        print(f"\n   Hypothesen (ausserhalb des Phasenrands): {int(k['treffer_ausgang'].sum())}/{len(k)} Ausgaenge und "
              f"{int(k['treffer_bewertung'].sum())}/{len(k)} Bewertungen wie erwartet; {int(h['phasenrand'].astype(bool).sum())} Zeilen am "
              f"Phasenrand getrennt (eu_hypothesen_pruefung.csv)")


if __name__ == "__main__":
    main()
