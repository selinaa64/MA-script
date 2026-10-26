#!/usr/bin/env python3
"""Offline-Tests der E7-Auswertung (python tests/test_e7.py; pytest-kompatibel).

Ohne E7-Aufnahme pruefbar: Ausschluss der E7-Bedingungen aus E0 und den eingefrorenen
Ausgaben, Phasenlogik und Zeitmarken auf synthetischen Zeitlinien (einschliesslich
fehlgeschlagenem Stopp und unbestaetigter Erneuerung), die v1-Kategorien und die
Zusatzkennzahl auf konstruierten Verfall-/Stopp-Faellen, Verlaesslichkeit des Client-Logs,
potenzielle Nachlieferung, Referenzbilanz, Vollstaendigkeit der eingefrorenen Hypothesen und
die Mechanik des Holdout-Pfads auf einer Entwicklungsbedingung (E-W-B) im Vergleich zu E0.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent))
sys.path.insert(0, str(HIER.parent / "scripts"))
from ids import e7, konfig  # noqa: E402
from ids.entscheider import entscheide  # noqa: E402
from ids.referenz import bewerte, kategorie  # noqa: E402
from ids.zustand import Zustand  # noqa: E402
from ids.eingaben import client_zyklen, eth_frames, zigbee_frames  # noqa: E402

sys.path.insert(0, str(konfig.BL_ROOT / "models"))
from utils.configs import E7_BEDINGUNGEN  # noqa: E402

NS = 1_000_000_000
OUT = konfig.OUTPUT_DIR


def test_e7_bedingung_ausgeschlossen():
    assert E7_BEDINGUNGEN == {"E-V-B", "E-V-B-PROBE"} and E7_BEDINGUNGEN <= set(konfig.NICHT_ENTWICKLUNG)
    for name in ("e0_entscheidungen.csv", "e0_population.csv", "e0_indikatoren.csv"):
        assert not set(pd.read_csv(OUT / name, keep_default_na=False)["condition"]) & E7_BEDINGUNGEN
    for p in (konfig.MELDUNGEN, konfig.A3_KANDIDATEN_ROH, konfig.A3_RUNS, konfig.EVENTS_ANKER):
        assert not set(pd.read_csv(p, keep_default_na=False, usecols=["condition"])["condition"]) & E7_BEDINGUNGEN, p.name
    m = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))
    assert m["runs"] == 27


def _zeitlinie(marken: list[tuple[str, float]]) -> pd.DataFrame:
    z = pd.DataFrame([{"id": "E-V-B", "run": "1", "phase": "x", "action": a, "epoch": f"{t:.6f}", "notes": ""} for a, t in marken])
    z["epoch_ns"] = [int(round(float(e) * NS)) for e in z["epoch"]]
    return z


def _synth_run(tmp: Path, t0: float, erneuert_mit_id: bool = True) -> None:
    (tmp / konfig.E7_PROZESSLOG).write_text(f"{t0 - 24 * 3600 - 120:.3f} Creating Bosch Long Poll subscription...\n"
                                            f"{t0 - 24 * 3600 - 118:.3f} Subscription ID: abc-1\n"
                                            f"{t0 + 991.2:.3f} CLIENT_EXIT code=143\n", encoding="utf-8")
    zeilen = [json.dumps({"received_epoch": t0 + 100 + 31 * i, "response": [{"jsonrpc": "2.0", "result": []}]}) for i in range(16)]
    zeilen += [json.dumps({"received_epoch": t0 + 600 + 1.33 * i, "response": [{"jsonrpc": "2.0", "error": {"code": -32001, "message": "No subscription with id: x"}}]}) for i in range(290)]
    (tmp / konfig.E7_CLIENTLOG).write_text("\n".join(zeilen) + "\n", encoding="utf-8")
    z2 = [json.dumps({"received_epoch": t0 + 1010 + 31 * i, "response": [{"jsonrpc": "2.0", "result": []}]}) for i in range(15)]
    (tmp / konfig.E7_CLIENTLOG_ERNEUERT).write_text("\n".join(z2) + "\n", encoding="utf-8")
    (tmp / konfig.E7_PROZESSLOG_ERNEUERT).write_text(
        (f"{t0 + 1000:.3f} Subscription ID: abc-2\n" if erneuert_mit_id else f"{t0 + 1000:.3f} Subscription failed: []\n{t0 + 1001:.3f} CLIENT_EXIT code=1\n"),
        encoding="utf-8")


def test_phasen_synthetisch():
    tmp = Path(tempfile.mkdtemp())
    t0 = 1_800_000_000.0
    _synth_run(tmp, t0)
    zl = _zeitlinie([("capture_start", t0), ("client_stop_requested", t0 + 990), ("client_stop_completed", t0 + 991),
                     ("client_restart_requested", t0 + 995), ("client_restart_ready", t0 + 1000), ("capture_end", t0 + 1500)])
    z = e7.zeitpunkte(tmp, zl, int(t0 * NS), int((t0 + 1500) * NS))
    assert z["verfall_quelle"] == "clientlog" and abs(z["t_verfall_beobachtet_ns"] / NS - (t0 + 600)) < 1e-3
    assert z["subscription_belegt"] and abs(z["h7a_abweichung_s"] - (600 + 118)) < 1 and z["h7a_im_toleranzband"] is False
    assert not z["client_exit_unbeabsichtigt"] and z["fehlerantworten"] == 290 and z["parse_fehler"] == 0
    assert z["erneuerung_bestaetigt"] and not z["stop_fehlgeschlagen"]
    iv = e7.phasen_intervalle(z)
    assert [p for p, _, _ in iv] == ["gueltig", "verfallen", "gestoppt", "erneuert"]
    assert e7.phase_von(int((t0 + 10) * NS), iv) == "gueltig" and e7.phase_von(int((t0 + 700) * NS), iv) == "verfallen"
    assert e7.phase_von(int((t0 + 993) * NS), iv) == "gestoppt" and e7.phase_von(int((t0 + 1200) * NS), iv) == "erneuert"
    assert e7.phasenrand(int((t0 + 590) * NS), iv) and not e7.phasenrand(int((t0 + 300) * NS), iv)
    assert e7.zustellungserwartung("verfallen") == "nein_verfallen" and e7.zustellungserwartung("erneuerung_unbestaetigt") == "unbekannt"
    # fehlende Marken: nur Verfall -> zwei Phasen; nichts -> eine Phase
    z2 = dict(z, t_stop_completed_ns=None, t_restart_ready_ns=None)
    assert [p for p, _, _ in e7.phasen_intervalle(z2)] == ["gueltig", "verfallen"]
    z3 = dict(z2, t_verfall_beobachtet_ns=None)
    assert [p for p, _, _ in e7.phasen_intervalle(z3)] == ["gueltig"]
    # P0: fehlgeschlagener Stopp -> keine Phase gestoppt, verfallen laeuft weiter
    zl_f = _zeitlinie([("capture_start", t0), ("client_stop_requested", t0 + 990), ("client_stop_failed", t0 + 1001), ("capture_end", t0 + 1500)])
    zf = e7.zeitpunkte(tmp, zl_f, int(t0 * NS), int((t0 + 1500) * NS))
    assert zf["stop_fehlgeschlagen"] and zf["t_stop_completed_ns"] is None
    assert [p for p, _, _ in e7.phasen_intervalle(zf)] == ["gueltig", "verfallen"]
    # P0: Erneuerung ohne Subscription ID -> erneuerung_unbestaetigt, kein 'erneuert'
    tmp2 = Path(tempfile.mkdtemp()); _synth_run(tmp2, t0, erneuert_mit_id=False)
    zu = e7.zeitpunkte(tmp2, zl, int(t0 * NS), int((t0 + 1500) * NS))
    assert not zu["erneuerung_bestaetigt"] and zu["t_resubscribe_ns"] is None
    assert [p for p, _, _ in e7.phasen_intervalle(zu)] == ["gueltig", "verfallen", "gestoppt", "erneuerung_unbestaetigt"]
    zl_r = _zeitlinie(list(zip(zl["action"], zl["epoch"].astype(float))) + [("client_restart_failed", t0 + 1005)])
    zr = e7.zeitpunkte(tmp, zl_r, int(t0 * NS), int((t0 + 1500) * NS))
    assert not zr["erneuerung_bestaetigt"]
    # unbeabsichtigter Exit vor dem geplanten Stopp wird erkannt (Readiness 6)
    (tmp / konfig.E7_PROZESSLOG).write_text(f"{t0 - 100:.3f} Subscription ID: abc-1\n{t0 + 650:.3f} CLIENT_EXIT code=22\n", encoding="utf-8")
    z4 = e7.zeitpunkte(tmp, zl, int(t0 * NS), int((t0 + 1500) * NS))
    assert z4["client_exit_unbeabsichtigt"] and z4["client_exit_code"] == 22
    # Subscription nur aus dem Prozessprotokoll
    (tmp / konfig.E7_PROZESSLOG).write_text(f"{t0 - 100:.3f} Creating Bosch Long Poll subscription...\n", encoding="utf-8")
    z5 = e7.zeitpunkte(tmp, zl, int(t0 * NS), int((t0 + 1500) * NS))
    assert not z5["subscription_belegt"] and z5["t_subscribe_ns"] is None


def _entscheidung(ausgang: dict, sm: str, zu: str, pf: str, phase: str, root: int = 10 * NS) -> dict:
    z = {"condition": "E-V-B", "run": "run01", "root_id": f"r{root}", "root_ns": root, "a1_klasse": "window_open", "a1_alert": True,
         "gt_typ": "ziel:window_open" if sm == "ja" else "ohne_referenz", "gt_klasse": "window_open", "gt_primaer_id": "e1",
         "a3_meldungsart": "unknown" if ausgang["IDS0"] == "alarm" else "window_open", "t_dec_ns": root + 4_600_000_000,
         "IDS0": ausgang["IDS0"], "IDS0_naiv": ausgang["IDS0_naiv"], "IDS1": ausgang["IDS1"], "klassenkonflikt": "",
         "ref_sensormeldung": sm, "ref_zustellung": zu, "ref_pfad": pf, "phase": phase, "potenziell_nachgeliefert": False,
         "nichtzustellung_bestaetigt": zu == "nein", "log_verlaesslich": True}
    for v in konfig.VARIANTEN:
        z[f"bewertung_{v}"] = kategorie(z[v], sm, zu, pf)
    return z


def test_kategorien_und_zusatzkennzahl_verfall():
    """Verfall (H7-c): IDS0 alarm = begruendet, IDS0_naiv konsistent = uebersehen, IDS1 Enthaltung =
    enthaltung_korrekt (v1 unveraendert) UND zaehlt als enthaltung_bei_nichtzustellung (K-1)."""
    verfall = _entscheidung({"IDS0": "alarm", "IDS0_naiv": "konsistent", "IDS1": "nicht_entscheidbar"}, "ja", "nein", "unzuverlaessig", "verfallen")
    assert verfall["bewertung_IDS0"] == "begruendet" and verfall["bewertung_IDS0_naiv"] == "uebersehen"
    assert verfall["bewertung_IDS1"] == "enthaltung_korrekt"
    gestoppt = _entscheidung({"IDS0": "alarm", "IDS0_naiv": "alarm", "IDS1": "nicht_entscheidbar"}, "ja", "nein", "gestoppt", "gestoppt", 20 * NS)
    assert gestoppt["bewertung_IDS0"] == "alarm_bei_nicht_verfuegbarem_pfad" and gestoppt["bewertung_IDS1"] == "enthaltung_korrekt"
    gueltig = _entscheidung({"IDS0": "konsistent", "IDS0_naiv": "konsistent", "IDS1": "konsistent"}, "ja", "ja", "verfuegbar", "gueltig", 30 * NS)
    widerlegt = _entscheidung({"IDS0": "alarm", "IDS0_naiv": "konsistent", "IDS1": "nicht_entscheidbar"}, "ja", "ja", "unzuverlaessig", "verfallen", 40 * NS)
    assert widerlegt["bewertung_IDS0"] == "unbegruendet_zustellung_vorhanden" and widerlegt["bewertung_IDS1"] == "enthaltung_unbegruendet"
    ohne_alert = _entscheidung({"IDS0": "keine_entscheidung", "IDS0_naiv": "keine_entscheidung", "IDS1": "keine_entscheidung"}, "ja", "nein", "unzuverlaessig", "verfallen", 50 * NS)
    unbelegt = _entscheidung({"IDS0": "alarm", "IDS0_naiv": "alarm", "IDS1": "alarm"}, "ja", "nein", "gestoppt", "verfallen", 60 * NS)
    unbelegt["log_verlaesslich"] = False; unbelegt["nichtzustellung_bestaetigt"] = False
    ent = pd.DataFrame([verfall, gestoppt, gueltig, widerlegt, ohne_alert, unbelegt])
    b = pd.DataFrame(e7.enthaltung_bilanz(ent, "test")).set_index(["phase", "variante"])
    assert b.loc[("alle", "IDS1"), "nichtzustellung_mit_alert"] == 2          # verfall + gestoppt (belegt); 'unbelegt' zaehlt nicht
    assert b.loc[("alle", "IDS1"), "nichtzustellung_mit_alert_unbelegt"] == 1
    assert b.loc[("alle", "IDS1"), "enthaltung_bei_nichtzustellung"] == 2 and b.loc[("alle", "IDS1"), "anteil_enthaltung_bei_nichtzustellung"] == 1.0
    assert b.loc[("alle", "IDS0"), "alarm_bei_nichtzustellung"] == 2 and b.loc[("alle", "IDS0_naiv"), "konsistent_bei_nichtzustellung"] == 1
    assert b.loc[("alle", "IDS1"), "nichtzustellung_ohne_alert"] == 1
    assert b.loc[("verfallen", "IDS1"), "enthaltung_bei_nichtzustellung"] == 1 and b.loc[("gueltig", "IDS1"), "nichtzustellung_mit_alert"] == 0
    # Befundtext trennt Metadatennachweis, Empfang und Erwartung; unbelegter Empfang wird benannt
    iv = [("gueltig", 0, 35 * NS), ("verfallen", 35 * NS, 100 * NS)]
    e = e7.ergaenze_phasen(ent.drop(columns=["phase", "log_verlaesslich", "nichtzustellung_bestaetigt"]), iv, zyk=None, z={})
    assert (e["log_verlaesslich"] == False).all() and not e["nichtzustellung_bestaetigt"].any()   # noqa: E712  (kein Log -> nichts belegt)
    assert e.loc[e["root_id"] == f"r{10 * NS}", "befund"].iloc[0] == "nur_unbekannter_block|empfang_unbelegt|subscription_gueltig"
    assert e.loc[e["root_id"] == f"r{40 * NS}", "befund"].iloc[0] == "nur_unbekannter_block|empfangen|subscription_verfallen"
    assert e.loc[e["root_id"] == f"r{30 * NS}", "befund"].iloc[0] == "metadatennachweis|empfangen|subscription_gueltig"


def test_log_verlaesslichkeit_und_beleg():
    t0 = 1_800_000_000
    fehler_t = [t0 + 600 + 1.33 * i for i in range(int(390 / 1.33))]
    zyk = pd.DataFrame({"datei": [konfig.E7_CLIENTLOG] * (3 + len(fehler_t)) + [konfig.E7_CLIENTLOG_ERNEUERT] * 3,
                        "t_ns": [int((t0 + s) * NS) for s in (100, 131, 162)] + [int(s * NS) for s in fehler_t] + [(t0 + s) * NS for s in (1010, 1041, 1072)],
                        "fehlerantwort": [False] * 3 + [True] * len(fehler_t) + [False] * 3,
                        "fehlercode": [np.nan] * 3 + [-32001] * len(fehler_t) + [np.nan] * 3,
                        "mit_ergebnis": [False] * (6 + len(fehler_t)), "parse_fehler": [False] * (6 + len(fehler_t))})
    z = {"t_subscribe_ns": (t0 - 24 * 3600 + 3000) * NS, "t_stop_completed_ns": (t0 + 991) * NS, "erneuerung_bestaetigt": True,
         "client_exit_ns": (t0 + 991) * NS, "client2_exit_ns": None}
    iv = [("gueltig", t0 * NS, (t0 + 600) * NS), ("verfallen", (t0 + 600) * NS, (t0 + 991) * NS), ("gestoppt", (t0 + 991) * NS, (t0 + 1000) * NS),
          ("erneuert", (t0 + 1000) * NS, (t0 + 1500) * NS)]
    roots = [(t0 + 140) * NS, (t0 + 620) * NS, (t0 + 300) * NS, (t0 + 995) * NS, (t0 + 1030) * NS]
    ent = pd.DataFrame([{**_entscheidung({"IDS0": "alarm", "IDS0_naiv": "alarm", "IDS1": "alarm"}, "ja", "nein", "verfuegbar", "x", r), "t_dec_ns": r + 4_600_000_000}
                        for r in roots]).drop(columns=["phase", "log_verlaesslich", "nichtzustellung_bestaetigt"])
    e = e7.ergaenze_phasen(ent, iv, zyk, z).set_index("root_ns")
    assert e.loc[roots[0], "phase"] == "gueltig" and e.loc[roots[0], "ref_subscription_beleg"] == "belegt" and bool(e.loc[roots[0], "log_verlaesslich"])
    assert e.loc[roots[1], "phase"] == "verfallen" and e.loc[roots[1], "ref_subscription_beleg"] == "belegt"
    assert e.loc[roots[2], "ref_subscription_beleg"] == "unbelegt"      # kein Zyklus in den 40 s davor (Luecke 131 -> 600)
    assert not bool(e.loc[roots[2], "log_verlaesslich"])                 # keine Zyklen in [root-40; root+60]
    assert e.loc[roots[3], "phase"] == "gestoppt" and bool(e.loc[roots[3], "log_verlaesslich"])       # erneuerter Client loggt 15 s spaeter
    z_ohne = dict(z, client2_exit_ns=(t0 + 1012) * NS)
    e2 = e7.ergaenze_phasen(ent, iv, zyk[zyk["datei"] == konfig.E7_CLIENTLOG], z_ohne).set_index("root_ns")
    assert not bool(e2.loc[roots[3], "log_verlaesslich"])                                               # kein Zyklus nach dem Ereignis
    assert e.loc[roots[4], "phase"] == "erneuert" and e.loc[roots[4], "ref_subscription_beleg"] == "belegt" and bool(e.loc[roots[4], "log_verlaesslich"])
    assert bool(e.loc[roots[1], "nichtzustellung_bestaetigt"]) and not bool(e.loc[roots[2], "nichtzustellung_bestaetigt"])
    assert e.loc[roots[1], "phasenrand"] and not e.loc[roots[0], "phasenrand"]


def test_nachlieferung_synthetisch():
    ent = pd.DataFrame([_entscheidung({"IDS0": "alarm", "IDS0_naiv": "konsistent", "IDS1": "nicht_entscheidbar"}, "ja", "nein", "unzuverlaessig", "verfallen", 100 * NS)])
    api = pd.DataFrame({"condition": "E-V-B", "run": "run01", "meldungsart": ["window_open", "window_open", "window_close"],
                        "a3_ns": [1000 * NS + 5 * NS, 1000 * NS + 50 * NS, 1000 * NS + 90 * NS]})
    anker = pd.DataFrame({"klasse": ["window_open"], "anker_ns": [str(1000 * NS + 50 * NS - 200_000_000)], "anchor_status": ["ok"]})
    z = {"t_restart_ready_ns": 1000 * NS, "erneuerung_bestaetigt": True}
    n = e7.nachlieferung(ent, api, anker, z)
    assert bool(n["potenziell_nachgeliefert"].iloc[0]) and int(n["t_potenzielle_nachlieferung_ns"].iloc[0]) == 1000 * NS + 5 * NS
    api2 = api[api["a3_ns"] != 1000 * NS + 5 * NS]
    assert not bool(e7.nachlieferung(ent, api2, anker, z)["potenziell_nachgeliefert"].iloc[0])   # +50 s hat einen eigenen Funkframe
    assert not bool(e7.nachlieferung(ent, api, anker, {"t_restart_ready_ns": 1000 * NS, "erneuerung_bestaetigt": False})["potenziell_nachgeliefert"].iloc[0])
    assert not bool(e7.nachlieferung(ent, api, anker, {"t_restart_ready_ns": None})["potenziell_nachgeliefert"].iloc[0])


def test_referenzbilanz_synthetisch():
    t0 = 1_800_000_000
    iv = [("gueltig", t0 * NS, (t0 + 600) * NS), ("verfallen", (t0 + 600) * NS, (t0 + 1500) * NS)]
    labels = pd.DataFrame({"action": ["capture_start", "window_open", "window_close", "shock", "window_open"],
                           "epoch_ns": [t0 * NS, (t0 + 100) * NS, (t0 + 200) * NS, (t0 + 700) * NS, (t0 + 800) * NS], "trial": ["0", "1", "1", "2", "3"]})
    anker = pd.DataFrame({"condition": ["E-V-B"] * 3, "run": ["run01"] * 3, "ereignisart": ["primaer"] * 3,
                          "event_class": ["window_open", "window_close", "shock_standalone"], "anchor_status": ["ok", "ok", "zeit_unsicher"],
                          "anker_ns": [str((t0 + 100) * NS), str((t0 + 200) * NS), str((t0 + 700) * NS)]})   # das 4. Label hat keinen Frame
    roots = pd.DataFrame({"root_ns": [(t0 + 100) * NS, (t0 + 200) * NS, (t0 + 700) * NS], "alert": [True, False, True],
                          "gt_typ": ["ziel:window_open", "ziel:window_close", "ziel_unsicher:shock"]})
    ent = pd.DataFrame([{**_entscheidung({"IDS0": "konsistent", "IDS0_naiv": "konsistent", "IDS1": "konsistent"}, "ja", "ja", "verfuegbar", "gueltig", (t0 + 100) * NS), "run": "run01"},
                        {**_entscheidung({"IDS0": "alarm", "IDS0_naiv": "alarm", "IDS1": "alarm"}, "ja", "nein", "unzuverlaessig", "verfallen", (t0 + 700) * NS), "run": "run01", "gt_typ": "ziel_unsicher:shock"}])
    b = pd.DataFrame(e7.referenzbilanz(labels, anker, roots, ent, iv, "E-V-B", "run01")).set_index("phase")
    assert b.loc["alle", "labels_ziel"] == 4 and b.loc["alle", "zigbee_meldungen_ziel"] == 3 and b.loc["alle", "labels_ohne_zigbee"] == 1
    assert b.loc["alle", "anker_ok"] == 2 and b.loc["alle", "anker_zeitunsicher"] == 1
    assert b.loc["alle", "a1_roots_ziel"] == 3 and b.loc["alle", "a1_alerts_ziel"] == 2 and b.loc["alle", "ziel_ohne_alert"] == 1
    assert b.loc["alle", "entscheidungen_ziel"] == 1          # nur gt_typ ziel:* mit Alert
    assert b.loc["verfallen", "labels_ziel"] == 2 and b.loc["verfallen", "labels_ohne_zigbee"] == 1 and b.loc["gueltig", "entscheidungen_ziel"] == 1


def test_hypothesen_vollstaendig():
    h = e7.lies_hypothesen(HIER.parent / "docs" / "e7_hypothesen.csv")
    assert set(zip(h["phase"], h["variante"])) == {(p, v) for p in konfig.E7_PHASEN for v in konfig.VARIANTEN}
    assert set(h.loc[h["phase"] == "verfallen"].set_index("variante")["erwarteter_ausgang"].items()) == {
        ("IDS0", "alarm"), ("IDS0_naiv", "konsistent"), ("IDS1", "nicht_entscheidbar")}
    ent = pd.DataFrame([_entscheidung({"IDS0": "alarm", "IDS0_naiv": "konsistent", "IDS1": "nicht_entscheidbar"}, "ja", "nein", "unzuverlaessig", "verfallen")])
    ent["phasenrand"] = False; ent["ref_subscription_beleg"] = "belegt"
    p = e7.hypothesen_pruefung(ent, h, "t")
    assert len(p) == 3 and p["treffer_ausgang"].all() and p["treffer_bewertung"].all() and not p["phasenrand"].any()


def test_mechanik_holdoutpfad_gegen_e0():
    """Der Holdout-Pfad auf einer Entwicklungsbedingung (E-W-B, nur Mechanik, keine Evaluation):
    Oracle x Detektor muss dieselben Entscheidungen und Bewertungen liefern wie die E0-Zelle mit
    derselben (finalen) Nutzlasttabelle, d. h. die Diagnosezelle oraclexdetektor_insample (Protokoll v2)."""
    import eval_holdout as eh
    manifest = json.loads(eh.MANIFEST_JSON.read_text(encoding="utf-8"))
    tmp = Path(tempfile.mkdtemp())
    t = eh.werte_aus(["E-W-B"], False, manifest, tmp)
    roots_o = e7.oracle_aus_anker(t["anker_voll"])
    a3_d = e7.a3_aus_holdout(t["a3_kandidaten"])
    r = pd.read_csv(konfig.RUN_INDEX, keep_default_na=False)
    r = r[(r["condition"] == "E-W-B") & (r["usable"].astype(str) == "True")]
    api = pd.concat([e7.api_zustellungen("E-W-B", run) for run in r["run"]], ignore_index=True)
    zyk = client_zyklen(r)
    e0 = pd.read_csv(OUT / "e0_entscheidungen.csv", keep_default_na=False)
    e0 = e0[(e0["zelle"] == "oraclexdetektor_insample") & (e0["condition"] == "E-W-B")]
    teile = []
    for _, run in r.iterrows():
        key = ("E-W-B", run["run"])
        zig = zigbee_frames(*key)
        z = Zustand(eth_frames(*key), zig)
        roots = roots_o[roots_o["run"] == key[1]]
        a3 = a3_d[a3_d["run"] == key[1]]
        kn = e7.knoten_adressen(zig, roots["root_ns"].astype("int64").tolist())
        e = bewerte(entscheide(roots, a3, z, {rid: kn.get(int(tt), "") for rid, tt in zip(roots["root_id"], roots["root_ns"])}), api, zyk)
        teile.append(e)
    e = pd.concat(teile, ignore_index=True)
    m = e0.merge(e, on="root_id", suffixes=("_e0", "_e7"))
    assert len(m) == len(e0) == len(e) > 0
    for s in ("IDS0", "IDS0_naiv", "IDS1", "a3_id", "ref_zustellung", "ref_pfad", "bewertung_IDS0", "bewertung_IDS1"):
        assert (m[f"{s}_e0"].astype(str) == m[f"{s}_e7"].astype(str)).all(), s
    rc = e7.roots_aus_holdout(t["a1_roots"], "lr")
    assert set(rc.columns) >= {"root_id", "root_ns", "klasse", "alert", "unterdrueckt", "knoten_im_run", "gt_typ", "gt_klasse", "gt_primaer_id"}
    me = pd.read_csv(konfig.MELDUNGEN, keep_default_na=False)
    me = me[(me["schema"] == "pooled") & (me["modell"] == "lr") & (me["variante"] == "B1_trigger") & (me["condition"] == "E-W-B")]
    assert len(rc) == len(me) and int(rc["alert"].sum()) == int((me["gemeldet"].astype(str) == "True").sum())


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    fehler = 0
    for t in tests:
        try:
            t()
            print(f"ok    {t.__name__}")
        except Exception as ex:  # noqa: BLE001
            fehler += 1
            print(f"FEHL  {t.__name__}: {type(ex).__name__}: {ex}")
    print(f"{len(tests) - fehler}/{len(tests)} bestanden")
    sys.exit(1 if fehler else 0)
