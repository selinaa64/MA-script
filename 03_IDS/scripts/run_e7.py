#!/usr/bin/env python3
"""E7 (Abonnementverfall) auswerten: kontrollierte Bestaetigungslaeufe der Bedingung E-V-B.

Freigabe 21.10.2026 (Arbeitspaket 1). Der Pfad ist der des Holdouts
(problem_b/eval_holdout.werte_aus: Laden -> Bezug aller Baselines -> Stroeme ohne
Referenz -> finale Artefakte -> Ankertabelle aus der entschluesselten Zigbee-Referenz),
unveraendert importiert; danach dieselbe IDS-Kette wie E0 (Zustand, Entscheider,
Referenz, Metriken, Spezifikation v1) und die E7-Ergaenzungen aus ids/e7.py.

Aufruf aus 03_IDS/:
    python scripts/run_e7.py                      # alle nutzbaren Runs von E-V-B
    python scripts/run_e7.py --runs run01         # nur ein Run
    python scripts/run_e7.py --nur-pruefen        # Readiness-Pruefung, keine Auswertung

VORAUSSETZUNGEN (werden geprueft, Abbruch bei Verstoss):
    - Bedingung in utils.configs.E7_BEDINGUNGEN, nicht im Entwicklungssatz
    - Stufen 0-3 der FF1-Pipeline fuer die Runs gelaufen (run_index, prepared,
      zigbee_events, api_events, eval_events mit reference_source = zigbee)
    - Holdout-Manifest und Artefakte unveraendert (SHA-256), Spezifikation v1
    - Zeitlinie e7_timeline.csv und Prozessprotokoll des Clients im Run-Ordner
Ausgaben nur unter 03_IDS/output/e7/. Nichts wird an Rohdaten, eingefrorenen
Ausgaben oder Regeln geaendert; keine Schwelle wird an E7 angepasst.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ids import konfig  # noqa: E402
from ids import e7  # noqa: E402
from ids.eingaben import client_zyklen, eth_frames, zigbee_frames  # noqa: E402
from ids.entscheider import entscheide  # noqa: E402
from ids.metriken import fehlerbilanz, zusammenfassung  # noqa: E402
from ids.referenz import bewerte  # noqa: E402
from ids.zustand import Zustand  # noqa: E402

sys.path.insert(0, str(konfig.BL_ROOT / "models"))
import eval_holdout as eh  # noqa: E402
from utils.configs import E7_BEDINGUNGEN  # noqa: E402

OUT = konfig.E7_OUTPUT_DIR
HYPOTHESEN = Path(__file__).resolve().parents[1] / "docs" / "e7_hypothesen.csv"
ZELLEN = [("oracle", "oracle"), ("classifier_lr", "oracle"), ("oracle", "detektor"), ("classifier_lr", "detektor")]
KONSTANTEN = ("FENSTER_VOR_NS", "FENSTER_NACH_NS", "ENTSCHEIDUNG_NACH_NS", "A3_PFAD_INAKTIV_NS", "FEHLERSCHLEIFE_FENSTER_NS",
              "ETH0_STILL_NS", "A2_LUECKE_NS", "A1_FUNK_LUECKE_NS", "CLIENTLOG_VERFUEGBAR_NS", "ZUSTELL_NACHLAUF_NS")


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def laeufe_tabelle(bedingung: str, runs: list[str] | None) -> pd.DataFrame:
    ri = pd.read_csv(konfig.RUN_INDEX, keep_default_na=False)
    r = ri[(ri["condition"] == bedingung) & (ri["usable"].astype(str) == "True")].copy()
    if runs:
        r = r[r["run"].isin(runs)]
    if r.empty:
        raise SystemExit(f"ABBRUCH: keine nutzbaren Runs der Bedingung {bedingung} im Run-Index (Stufen 0-3 gelaufen?)")
    r["konfiguration"] = bedingung.split("-")[-1]
    r["aufnahmeart"] = "ereignis"
    r["dauer_h"] = r["valid_duration_s"].astype(float) / 3600
    for s in ("valid_from_ns", "valid_to_ns", "zigbee_first_ns"):
        r[s] = r[s].astype("int64")
    return r[["condition", "run", "konfiguration", "aufnahmeart", "dauer_h", "valid_from_ns", "valid_to_ns", "valid_duration_s",
              "zigbee_first_ns"]].sort_values("run").reset_index(drop=True)


def readiness(bedingung: str, r: pd.DataFrame, manifest: dict) -> list[dict]:
    """Readiness-Punkte 1-5 und 9 als Tabelle; 'bestanden' False = Abbruch."""
    z = []

    def merke(nr: str, name: str, ok: bool, einzelheit: str = "") -> None:
        z.append({"pruefung": nr, "name": name, "bestanden": bool(ok), "einzelheit": einzelheit})

    merke("A", "Bedingung ist E7 und nicht Entwicklung/Holdout",
          bedingung in E7_BEDINGUNGEN and bedingung in konfig.NICHT_ENTWICKLUNG and bedingung not in ("E-W-B-GEN", "E-COMBI"),
          bedingung)
    gt = konfig.PREPARED_DIR / "ground_truth"
    ev = pd.read_csv(gt / "eval_events.csv", keep_default_na=False)
    ev = ev[ev["condition"] == bedingung]
    merke("1a", "Referenz der Sensormeldungen aus dem entschluesselten Zigbee-Verkehr (unabhaengig von der API-Zustellung)",
          len(ev) > 0 and (ev["reference_source"] == "zigbee").all(),
          f"{len(ev)} Meldungen, Quellen {sorted(set(ev['reference_source']))}")
    zb = pd.read_csv(gt / "zigbee_events.csv", keep_default_na=False)
    zb = zb[zb["condition"] == bedingung]
    merke("1b", "Zigbee-Referenz je Run vorhanden", set(zb["run"]) >= set(r["run"]), f"Runs mit Zigbee-GT: {sorted(set(zb['run']))}")
    api = pd.read_csv(gt / "api_events.csv", keep_default_na=False)
    api = api[api["condition"] == bedingung]
    merke("1c", "Zustellreferenz (api_events) getrennt vorhanden", True, f"{len(api)} API-Meldungen")
    frozen = [konfig.MELDUNGEN, konfig.A3_KANDIDATEN_ROH, konfig.A3_RUNS, konfig.EVENTS_ANKER]
    vermischt = [p.name for p in frozen if bedingung in set(pd.read_csv(p, keep_default_na=False, usecols=["condition"])["condition"])]
    merke("2", "keine E7-Zeile in eingefrorenen Entwicklungs-/Holdout-Ausgaben", not vermischt, str(vermischt))
    art_ok = []
    for a in manifest["artefakte"]:
        p = eh.ARTEFAKT_DIR / a["datei"]
        art_ok.append(p.exists() and (("sha256" not in a) or sha(p) == a["sha256"]))
    merke("3a", "Modellartefakte und A3-Tabelle unveraendert (SHA-256 im Holdout-Manifest)", all(art_ok), f"{sum(art_ok)}/{len(art_ok)}")
    merke("3b", "IDS-Spezifikation v1", konfig.SPEZIFIKATION_VERSION.startswith("v1"), konfig.SPEZIFIKATION_VERSION)
    for _, run in r.iterrows():
        d = e7.run_verzeichnis(bedingung, run["run"])
        zl = e7.lies_zeitlinie(d)
        zp = e7.zeitpunkte(d, zl, int(run["valid_from_ns"]), int(run["valid_to_ns"]))
        marken = sorted(set(zl["action"])) if len(zl) else []
        merke("4", f"{run['run']}: Zeitstempel Subscription/Verfall/Stopp/Re-Subscribe protokolliert",
              zp["t_subscribe_ns"] is not None and zp["t_verfall_beobachtet_ns"] is not None and zp["t_restart_ready_ns"] is not None,
              f"subscribe={'prozesslog' if zp['t_subscribe_ns'] else 'fehlt'}, verfall={zp['verfall_quelle'] or 'fehlt'}, stop={'ja' if zp['t_stop_completed_ns'] else 'fehlt'}, "
              f"restart={'ja' if zp['t_restart_ready_ns'] else 'fehlt'}, h7a={zp['h7a_abweichung_s']} s, Marken={marken}")
        merke("6", f"{run['run']}: Client lief bis zum geplanten Stopp (kein unbeabsichtigter Exit)",
              not zp["client_exit_unbeabsichtigt"] and zp["parse_fehler"] == 0,
              f"exit_ns={zp['client_exit_ns']}, exit_code={zp['client_exit_code']}, parse_fehler={zp['parse_fehler']}, "
              f"fehlerantworten={zp['fehlerantworten']}")
        merke("4c", f"{run['run']}: Subscription im Prozessprotokoll belegt (Subscription ID)", zp["subscription_belegt"],
              f"t_subscribe={zp['t_subscribe_ns']}")
        merke("7a", f"{run['run']}: Client-Stopp bestaetigt (kein client_stop_failed)",
              not zp["stop_fehlgeschlagen"] and zp["t_stop_completed_ns"] is not None,
              f"stop_completed={zp['t_stop_completed_ns']}, failed={zp['stop_fehlgeschlagen']}")
        merke("7b", f"{run['run']}: Erneuerung bestaetigt (Subscription ID im erneuerten Prozessprotokoll)", zp["erneuerung_bestaetigt"],
              f"t_resubscribe={zp['t_resubscribe_ns']}, zyklen_erneuert={zp['zyklen_erneuert']}")
        merke("4b", f"{run['run']}: labels.csv vorhanden", (d / "labels.csv").exists(), str(d))
    return z


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--bedingung", default=sorted(E7_BEDINGUNGEN)[0])
    ap.add_argument("--runs", nargs="*", default=None)
    ap.add_argument("--nur-pruefen", action="store_true")
    ap.add_argument("--probelauf", action="store_true", help="nur fuer *-PROBE: nicht bestandene Readiness als Warnung, Auswertung trotzdem")
    ap.add_argument("--aus", default=None, help="Ausgabeordner (Standard output/e7/<Bedingung>)")
    args = ap.parse_args()
    aus = Path(args.aus) if args.aus else OUT / args.bedingung
    bedingung = args.bedingung
    print(f"FF2 E7, Spezifikation {konfig.SPEZIFIKATION_VERSION}, Bedingung {bedingung}")

    manifest = json.loads(eh.MANIFEST_JSON.read_text(encoding="utf-8"))
    r = laeufe_tabelle(bedingung, args.runs)
    pr = pd.DataFrame(readiness(bedingung, r, manifest))
    aus.mkdir(parents=True, exist_ok=True)
    pr.to_csv(aus / "e7_readiness.csv", index=False, lineterminator="\n")
    print(pr.to_string(index=False).replace("\n", "\n   "))
    if not pr["bestanden"].all():
        if args.probelauf and bedingung.endswith("-PROBE"):
            print("WARNUNG (Probelauf): Readiness nicht vollstaendig bestanden; Auswertung nur zur Mechanikpruefung.")
        else:
            raise SystemExit("ABBRUCH: Readiness nicht bestanden (siehe e7_readiness.csv)")
    if args.nur_pruefen:
        return

    # 1. Holdout-Pfad: Stroeme, finale Artefakte, Referenz aus Zigbee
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

    # 2. je Run: Zustand, Zeitmarken, Phasen
    zustaende, knoten, phasen_rows, latenz_rows, intervalle_je_run, zeitmarken, zyk_je_run, labels_je_run = {}, {}, [], [], {}, {}, {}, {}
    for _, run in r.iterrows():
        key = (run["condition"], run["run"])
        eth, zig = eth_frames(*key), zigbee_frames(*key)
        zustaende[key] = Zustand(eth, zig)
        alle = pd.concat([q[(q["condition"] == key[0]) & (q["run"] == key[1])] for q in a1q.values()])
        knoten[key] = e7.knoten_adressen(zig, alle["root_ns"].astype("int64").tolist())
        d = e7.run_verzeichnis(*key)
        zl = e7.lies_zeitlinie(d)
        zyk_je_run[key] = e7.lies_clientlog(d)
        labels_je_run[key] = e7.lies_labels(d)
        zp = e7.zeitpunkte(d, zl, int(run["valid_from_ns"]), int(run["valid_to_ns"]), zyk_je_run[key])
        zeitmarken[key] = zp
        iv = e7.phasen_intervalle(zp)
        intervalle_je_run[key] = iv
        for phase, von, bis in iv:
            phasen_rows.append({"condition": key[0], "run": key[1], "phase": phase, "von_ns": von, "bis_ns": bis,
                                "dauer_s": round((bis - von) / 1e9, 1), **{k: v for k, v in zp.items() if k.startswith("t_") or k in
                                ("verfall_quelle", "subscription_belegt", "h7a_abweichung_s", "h7a_im_toleranzband", "client_exit_unbeabsichtigt",
                                 "stop_fehlgeschlagen", "erneuerung_bestaetigt", "fehlerantworten", "fehlerantworten_erneuert", "parse_fehler",
                                 "zyklen", "zyklen_erneuert", "subscription_id_protokolliert")}})
        for row in e7.indikator_latenz(zustaende[key], zp, iv):
            latenz_rows.append({"condition": key[0], "run": key[1], **row})

    # 3. Zellen
    ent_alle, zus, bil, enth, hypo, refbil = [], [], [], [], [], []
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

    schreibe("e7_entscheidungen.csv", ent)
    schreibe("e7_zusammenfassung.csv", pd.DataFrame(zus))
    schreibe("e7_fehlerbilanz.csv", pd.concat(bil, ignore_index=True))
    schreibe("e7_enthaltung.csv", pd.DataFrame(enth))
    schreibe("e7_phasen.csv", pd.DataFrame(phasen_rows))
    schreibe("e7_indikator_latenz.csv", pd.DataFrame(latenz_rows))
    schreibe("e7_hypothesen_pruefung.csv", pd.concat(hypo, ignore_index=True) if hypo else pd.DataFrame())
    schreibe("e7_referenzbilanz.csv", pd.DataFrame(refbil))
    schreibe("e7_nachlieferung.csv", ent[ent["potenziell_nachgeliefert"].astype(bool)][["zelle", "condition", "run", "root_id", "gt_klasse", "phase",
                                                                                      "ref_zustellung", "t_potenzielle_nachlieferung_ns", "potenzielle_nachlieferung_verzug_s"]])
    eingaben = {str(p.relative_to(konfig.BL_ROOT)): sha(p) for p in [eh.MANIFEST_JSON] + [eh.ARTEFAKT_DIR / a["datei"] for a in manifest["artefakte"]]}
    for _, run in r.iterrows():
        d = e7.run_verzeichnis(run["condition"], run["run"])
        for name in ("labels.csv", konfig.E7_ZEITLINIE, konfig.E7_PROZESSLOG, konfig.E7_PROZESSLOG_ERNEUERT) + tuple(p.name for p in d.glob("longpoll_events*.jsonl")):
            if (d / name).exists():
                eingaben[str((d / name).relative_to(konfig.BL_ROOT))] = sha(d / name)
    man = {"spezifikation": konfig.SPEZIFIKATION_VERSION, "experiment": "E7 Abonnementverfall, kontrollierte Bestaetigungslaeufe",
           "bedingung": bedingung, "runs": r["run"].tolist(), "exposition_h": round(float(r["valid_duration_s"].astype(float).sum()) / 3600, 3),
           "konstanten_ns": {k: int(getattr(konfig, k)) for k in KONSTANTEN}, "fehlerschleife_min": konfig.FEHLERSCHLEIFE_MIN,
           "nachliefer_fenster_ns": int(konfig.NACHLIEFER_FENSTER_NS), "zellen": [f"{a}x{b}" for a, b in ZELLEN], "varianten": list(konfig.VARIANTEN),
           "holdout_manifest_sha256": sha(eh.MANIFEST_JSON), "hypothesen_sha256": sha(HYPOTHESEN), "eingaben_sha256": eingaben,
           "hinweis": "Regeln, Fenster, Indikatoren und Tabelle wie E0 (v1); keine Anpassung an E7. Hypothesen vorab eingefroren."}
    (aus / "manifest.json").write_text(json.dumps(man, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    pd.set_option("display.width", 220)
    z = pd.DataFrame(zus)
    print("\n   Zusammenfassung je Phase (LR x Detektor):")
    print(z[(z["zelle"] == "classifier_lrxdetektor")][["phase", "variante", "entscheidungen", "konsistent", "alarm", "nicht_entscheidbar", "richtig",
                                                        "begruendet", "uebersehen", "enthaltung_korrekt", "unbegruendete_alarme"]].to_string(index=False).replace("\n", "\n      "))
    en = pd.DataFrame(enth)
    print("\n   Enthaltung bei bestaetigter Nichtzustellung (alle Phasen):")
    print(en[en["phase"] == "alle"][["zelle", "variante", "nichtzustellung_mit_alert", "enthaltung_bei_nichtzustellung", "alarm_bei_nichtzustellung",
                                      "konsistent_bei_nichtzustellung", "nichtzustellung_mit_alert_unbelegt", "nichtzustellung_ohne_alert", "potenziell_nachgeliefert"]].to_string(index=False).replace("\n", "\n      "))
    h = pd.concat(hypo, ignore_index=True) if hypo else pd.DataFrame()
    if len(h):
        k = h[~h["phasenrand"].astype(bool)]
        print(f"\n   Hypothesen (ausserhalb des Phasenrands): {int(k['treffer_ausgang'].sum())}/{len(k)} Ausgaenge und "
              f"{int(k['treffer_bewertung'].sum())}/{len(k)} Bewertungen wie erwartet; {int(h['phasenrand'].astype(bool).sum())} Zeilen am "
              f"Phasenrand getrennt (e7_hypothesen_pruefung.csv)")


if __name__ == "__main__":
    main()
