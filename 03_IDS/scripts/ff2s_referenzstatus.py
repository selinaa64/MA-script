#!/usr/bin/env python3
"""FF2-Staerkung, empirisch: Referenzstatus V1-V4, R1, U0-U5 und Zielgroessen T1-T3 je Entscheidung.

Aufruf aus 03_IDS/:  python scripts/ff2s_referenzstatus.py
Praeregistrierung 1.0 (output/ff2_staerkung/praeregistrierung.json, SHA-256 in praeregistrierung.sha256).
Bewertet werden die eingefrorenen Entscheidungstabellen; keine Entscheidung wird neu getroffen:
    E0     output/e0_entscheidungen.csv (27 B/D-Runs, 8 Zellen; Entwicklungsdatensatz)
    E7     output/e7/E-V-B/e7_entscheidungen.csv (praeregistrierte Bestaetigung, eine Episode)
    Pilot  output/pilot_e1/pilot_entscheidungen.csv (explorativ)
Referenzen je Run (nur gelesen): aufbereitete Zigbee- und eth0-CSV, Client-Log (longpoll_events*.jsonl),
Funkmeldungen (E0 events_anker, E7 holdoutpfad/anker.csv, Pilot pilot_anker.csv), API-Meldungen
(E0/E7 api_events.csv gefiltert, Pilot aus dem Client-Log), Marken (E7 Zeitleiste und Prozesslog,
Pilot Stopp-Label und erster 8444-SYN danach). Verknuepfung L: E0 exakt ueber events_anker, E7/Pilot
Regel M; Regel M wird auf E0 gegen die exakte Verknuepfung geprueft.
Ausgaben unter output/ff2_staerkung/empirisch/.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ids import e7, konfig  # noqa: E402
from ids import referenzstatus as rs  # noqa: E402
from ids.eingaben import _nur_runs, eth_frames, runs, zigbee_frames  # noqa: E402
from ids.kennzahlen_v2 import begriffe  # noqa: E402
from analyse_kern import lade_kanal  # noqa: E402
import ff2s_gemeinsam as gm  # noqa: E402

AUS = gm.FF2S / "empirisch"
PILOT = konfig.OUTPUT_DIR / "pilot_e1"
E7_DIR = konfig.OUTPUT_DIR / "e7" / "E-V-B"
TABELLEN = {"E0": konfig.OUTPUT_DIR / "e0_entscheidungen.csv", "E7": E7_DIR / "e7_entscheidungen.csv",
            "Pilot": PILOT / "pilot_entscheidungen.csv"}
HAUPTZELLEN = {"E0": ("oraclexdetektor", "classifier_lrxdetektor")}


def _api(df: pd.DataFrame) -> pd.DataFrame:
    a = df[(df["kind"] == "sensor_report") & df["service"].isin(konfig.SENSORDIENSTE)].copy()
    return pd.DataFrame({"t_ns": a["received_epoch_ns"].astype("int64").to_numpy(), "service": a["service"].to_numpy(),
                         "meldungsart": [rs.meldungsart(s, v) for s, v in zip(a["service"], a["state_value"])],
                         "geraet": a["device_id"].to_numpy(), "event_id": ""}).sort_values("t_ns", kind="stable").reset_index(drop=True)


def _verknuepfe(anker: pd.DataFrame, api: pd.DataFrame, zuordnung: dict[str, int]) -> tuple[pd.DataFrame, pd.DataFrame]:
    api = api.copy()
    anker = anker.copy()
    anker["empfang_ns"] = pd.array([pd.NA] * len(anker), dtype="Int64")
    for eid, i in zuordnung.items():
        api.loc[i, "event_id"] = eid
        anker.loc[anker["event_id"] == eid, "empfang_ns"] = int(api.loc[i, "t_ns"])
    return anker, api


def _fc(api: pd.DataFrame, herkunft: str) -> pd.DataFrame:
    u = api[(api["event_id"] == "") & (api["geraet"] != "")]
    return pd.DataFrame({"geraet": u["geraet"], "t_a": u["t_ns"], "t_b": u["t_ns"], "detail": herkunft})


def laeufe_e0(r: pd.DataFrame) -> tuple[list[rs.Lauf], pd.DataFrame]:
    ea = pd.read_csv(konfig.EVENTS_ANKER, keep_default_na=False)
    ea = _nur_runs(ea[~ea["condition"].isin(konfig.NICHT_ENTWICKLUNG)], r)
    api_alle = pd.read_csv(konfig.API_EVENTS, keep_default_na=False)
    api_alle = _nur_runs(api_alle[~api_alle["condition"].isin(konfig.NICHT_ENTWICKLUNG)], r)
    laeufe, pruef = [], []
    for c, run in zip(r["condition"], r["run"]):
        a = ea[(ea["condition"] == c) & (ea["run"] == run)]
        mit = a[a["anker_ns"] != ""]
        anker = pd.DataFrame({"event_id": mit["event_id"].to_numpy(), "anker_ns": mit["anker_ns"].astype("int64").to_numpy(),
                              "service": mit["service"].to_numpy(),
                              "meldungsart": [rs.meldungsart(s, v) for s, v in zip(mit["service"], mit["state"])],
                              "ereignisart": mit["ereignisart"].to_numpy(),
                              "primaer_event_id": np.where(mit["primaer_event_id"] != "", mit["primaer_event_id"], mit["event_id"])})
        api = _api(api_alle[(api_alle["condition"] == c) & (api_alle["run"] == run)])
        je_us = {(rs.us(t), s): i for i, t, s in zip(api.index, api["t_ns"], api["service"])}
        exakt, kein_frame = {}, 0
        for x in a.itertuples(index=False):
            i = je_us.get((rs.us(int(x.api_ns)), x.service)) if x.api_ns != "" else None
            if x.anker_ns == "":
                kein_frame += 1
            elif i is not None:
                exakt[x.event_id] = i
        anker, api = _verknuepfe(anker, api, exakt)
        # Pruefung der Regel M gegen die exakte Verknuepfung
        m = rs.verknuepfe_m(anker, api.assign(event_id=""))
        for eid in anker["event_id"]:
            pruef.append({"condition": c, "run": run, "event_id": eid, "exakt_api_index": exakt.get(eid, -1),
                          "regel_m_api_index": m.get(eid, -1), "gleich": exakt.get(eid, -1) == m.get(eid, -1)})
        d = e7.run_verzeichnis(c, run)
        laeufe.append(rs.Lauf(c, run, anker, api, e7.lies_clientlog(d), pd.DataFrame(columns=["t_ns", "art"]),
                              zigbee_frames(c, run), eth_frames(c, run), _fc(api, "api_ohne_funkmeldung")))
        if kein_frame != len(_fc(api, "")):
            print(f"   Hinweis {c}/{run}: {kein_frame} Ankerzeilen ohne Frame, {len(_fc(api, ''))} unverknuepfte API-Meldungen")
    return laeufe, pd.DataFrame(pruef)


def _marken(eintraege: list[tuple[int | None, str]]) -> pd.DataFrame:
    z = [(int(t), a) for t, a in eintraege if t is not None and not pd.isna(t)]
    return pd.DataFrame({"t_ns": pd.Series([t for t, _ in z], dtype="int64"), "art": [a for _, a in z]})


def lauf_e7() -> rs.Lauf:
    c, run = "E-V-B", "run01"
    an = pd.read_csv(E7_DIR / "holdoutpfad" / "anker.csv", keep_default_na=False)
    an = an[(an["condition"] == c) & (an["run"] == run)]
    art = np.where(an["ereignisart"] == "folge_restore", "restore",
                   np.where(an["event_class"].str.startswith("shock"), "shock", an["event_class"]))
    dienst = {"restore": "VibrationSensor", "shock": "VibrationSensor", "window_open": "ShutterContact",
              "window_close": "ShutterContact", "motion": "LatestMotion"}
    anker = pd.DataFrame({"event_id": an["event_id"].to_numpy(), "anker_ns": an["anker_ns"].astype("int64").to_numpy(),
                          "service": [dienst[x] for x in art], "meldungsart": art,
                          "ereignisart": an["ereignisart"].to_numpy(),
                          "primaer_event_id": np.where(an["primaer_event_id"] != "", an["primaer_event_id"], an["event_id"])})
    api_alle = pd.read_csv(konfig.API_EVENTS, keep_default_na=False)
    api = _api(api_alle[(api_alle["condition"] == c) & (api_alle["run"] == run)])
    anker, api = _verknuepfe(anker, api, rs.verknuepfe_m(anker, api))
    d = e7.run_verzeichnis(c, run)
    zyk = e7.lies_clientlog(d)
    r = pd.read_csv(konfig.RUN_INDEX)
    r = r[(r["condition"] == c) & (r["run"] == run)].iloc[0]
    zp = e7.zeitpunkte(d, e7.lies_zeitlinie(d), int(r["valid_from_ns"]), int(r["valid_to_ns"]), zyk)
    p1, p2 = e7.lies_prozesslog(d / konfig.E7_PROZESSLOG), e7.lies_prozesslog(d / konfig.E7_PROZESSLOG_ERNEUERT)
    stopp = zp["t_stop_completed_ns"] if zp["t_stop_completed_ns"] is not None else zp["t_stop_requested_ns"]
    marken = _marken([(stopp, "stopp"), (zp["client_exit_ns"], "exit"), (zp["client2_exit_ns"], "exit"),
                      (zp["t_restart_requested_ns"], "neustart"), (p1["start_ns"], "prozessstart"), (p2["start_ns"], "prozessstart")])
    return rs.Lauf(c, run, anker, api, zyk, marken, zigbee_frames(c, run), eth_frames(c, run), _fc(api, "api_ohne_funkmeldung"))


def lauf_pilot() -> rs.Lauf:
    c, run = "A3-PILOT", "run01"
    an = pd.read_csv(PILOT / "pilot_anker.csv", keep_default_na=False)
    anker = pd.DataFrame({"event_id": an["event_id"].to_numpy(), "anker_ns": an["anker_ns"].astype("int64").to_numpy(),
                          "service": an["service"].to_numpy(),
                          "meldungsart": [rs.meldungsart(s, v) for s, v in zip(an["service"], an["state_value"])],
                          "ereignisart": an["ereignisart"].to_numpy(),
                          "primaer_event_id": np.where(an["primaer_event_id"] != "", an["primaer_event_id"], an["event_id"])})
    pa = pd.read_csv(PILOT / "arbeit" / "api_events.csv", keep_default_na=False)
    api = pd.DataFrame({"t_ns": pa["a3_ns"].astype("int64"), "service": pa["service"], "meldungsart": pa["meldungsart"],
                        "geraet": "", "event_id": ""}).sort_values("t_ns", kind="stable").reset_index(drop=True)
    anker, api = _verknuepfe(anker, api, rs.verknuepfe_m(anker, api))
    d = PILOT / "rohdaten" / "attacks" / c / run
    eth = lade_kanal(PILOT / "arbeit" / "prepared" / f"{c}_{run}_ETH0.csv")
    zig = lade_kanal(PILOT / "arbeit" / "prepared" / f"{c}_{run}_ZIGBEE.csv")
    labels = e7.lies_labels(d)
    t_stop = int(labels.loc[labels["action"] == "client_stop_requested", "epoch_ns"].iloc[0])
    syn = eth[(eth["tcp_dstport"] == konfig.PORT_A3) & (eth["tcp_flags"].isin(["0x0002", "0x002"]))]["epoch_ns"].astype("int64")
    marken = _marken([(t_stop, "stopp"), (int(syn[syn > t_stop].min()), "neustart")])
    return rs.Lauf(c, run, anker, api, e7.lies_clientlog(d), marken, zig, eth)


def befunde(lauf: rs.Lauf) -> pd.DataFrame:
    f = lauf.fb.assign(kanal="funk", bezug=lauf.fb["knoten"])[["kanal", "art", "bezug", "t_a", "t_b", "detail"]]
    c = lauf.fc.assign(kanal="funk", art="F-c", bezug=lauf.fc["geraet"])[["kanal", "art", "bezug", "t_a", "t_b", "detail"]]
    e = lauf.eb.assign(kanal="eth0", bezug=lauf.eb["strom"].astype(str))[["kanal", "art", "bezug", "t_a", "t_b", "detail"]]
    b = pd.concat([x for x in (f, c, e) if len(x)], ignore_index=True) if any(len(x) for x in (f, c, e)) else \
        pd.DataFrame(columns=["kanal", "art", "bezug", "t_a", "t_b", "detail"])
    b.insert(0, "run", lauf.run)
    b.insert(0, "condition", lauf.condition)
    b["dauer_s"] = (b["t_b"].astype("int64") - b["t_a"].astype("int64")) / 1e9
    return b


def zielgroessen(rsd: pd.DataFrame, satz: str) -> pd.DataFrame:
    zeilen = []
    for zelle, g in rsd.groupby("zelle", sort=False):
        for v in konfig.VARIANTEN:
            n = len(g)
            z = {"satz": satz, "zelle": zelle, "hauptzelle": zelle in HAUPTZELLEN.get(satz, (zelle,)), "variante": v,
                 "entscheidungen": n, **{a: int((g[v] == a).sum()) for a in ("konsistent", "alarm", "nicht_entscheidbar")}}
            z["abdeckung"] = round((z["konsistent"] + z["alarm"]) / n, 4) if n else np.nan
            for w in ("richtig", "falsch", "nicht_bewertet"):
                z[f"T1_{w}"] = int((g[f"T1_{v}"] == w).sum())
            for w in ("kein_fehler", "richtig", "fehlalarm_typ1", "fehlalarm_typ2", "uebersehen", "zutreffend", "zutreffend_frist",
                      "zutreffend_erklaert", "enthaltung_begruendet", "enthaltung_kostet_abdeckung", "uebersehen_durch_enthaltung",
                      "nicht_bewertet"):
                z[f"T2_{w}"] = int((g[f"T2_{v}"] == w).sum())
            z["T2_fehler"] = int(g[f"T2_{v}"].isin(rs.FEHLER_T2).sum())
            b = g[f"begriff_{v}"]
            z["v2_fehler_entschieden"] = int(b.isin(["fehlalarm_typ1", "fehlalarm_typ2", "uebersehen"]).sum())
            z["v2_ne_bei_pfadstoerung"] = int((b == "ne_bei_pfadstoerung").sum())
            z["v2_ne_bei_verfuegbarem_pfad"] = int((b == "ne_bei_verfuegbarem_pfad").sum())
            for u in ("U0", "U1", "U2", "U3", "U4", "U5"):
                z[u] = int((g["U"] == u).sum())
            for a in ("konsistent", "alarm", "nicht_entscheidbar"):
                gg = g[g[v] == a]
                z[f"belastbar_{a}"] = int((gg["beobachtungsstatus"] == "geprueft_ohne_befund").sum())
                z[f"eingeschraenkt_{a}"] = int((gg["beobachtungsstatus"] == "eingeschraenkt").sum())
            if v == "IDS1":
                for w in ("zutreffend", "nicht_zutreffend", "nicht_pruefbar"):
                    z[f"T3a_{w}"] = int((g["T3a_IDS1"] == w).sum())
                for w in ("nicht_ursaechlich", "moeglich", "unbestimmt"):
                    z[f"T3b_{w}"] = int((g["T3b_IDS1"] == w).sum())
                for w in ("passende_komponente", "andere_komponente", "keine_reaktion"):
                    z[f"T3c_{w}"] = int((g["T3c_IDS1"] == w).sum())
                for a in ("konsistent", "alarm"):    # IDS1 fragt die Indikatoren nur ohne Zustellnachweis ab
                    z[f"T3c_keine_reaktion_{a}"] = int(((g["T3c_IDS1"] == "keine_reaktion") & (g["IDS1"] == a)).sum())
            zeilen.append(z)
    return pd.DataFrame(zeilen)


def verteilung(rsd: pd.DataFrame, satz: str) -> pd.DataFrame:
    zeilen = []
    for zelle, g in rsd.groupby("zelle", sort=False):
        for gr in ("V1", "V2", "V3", "V4", "R1", "beobachtungsstatus", "U", "anlass_enthaltung"):
            for w, n in g[gr].replace("", "-").value_counts().items():
                zeilen.append({"satz": satz, "zelle": zelle, "groesse": gr, "wert": w, "anzahl": int(n)})
        for (r1, rz), n in g.groupby(["R1", "ref_zustellung"]).size().items():
            zeilen.append({"satz": satz, "zelle": zelle, "groesse": "R1_x_ref_zustellung", "wert": f"{r1}|{rz}", "anzahl": int(n)})
    return pd.DataFrame(zeilen)


def main() -> None:
    t0 = time.time()
    sha_prae = gm.pruefe_praeregistrierung()
    print(f"FF2-Staerkung Referenzstatus, Praeregistrierung {sha_prae[:12]}")
    vorher = gm.schnappschuss()
    r = runs()
    l_e0, pruef_m = laeufe_e0(r)
    saetze = {"E0": l_e0, "E7": [lauf_e7()], "Pilot": [lauf_pilot()]}
    alle_ziel, alle_vert, eingaben = [], [], {}
    for satz, laeufe in saetze.items():
        ent = pd.read_csv(TABELLEN[satz], keep_default_na=False)
        eingaben[str(TABELLEN[satz].relative_to(konfig.IDS_ROOT))] = gm.sha(TABELLEN[satz])
        teile = [rs.bewerte(ent, l) for l in laeufe]
        rsd = begriffe(pd.concat([t for t in teile if len(t)], ignore_index=True))
        rsd = rsd.sort_values(["zelle", "condition", "run", "root_ns"], kind="stable").reset_index(drop=True)
        n_ent = int((ent["IDS0"] != "keine_entscheidung").sum())
        if len(rsd) != n_ent:
            raise SystemExit(f"ABBRUCH {satz}: {len(rsd)} bewertete statt {n_ent} Entscheidungen")
        gm.schreibe(AUS, f"referenzstatus_{satz.lower()}.csv", rsd)
        gm.schreibe(AUS, f"befunde_{satz.lower()}.csv", pd.concat([befunde(l) for l in laeufe], ignore_index=True))
        alle_ziel.append(zielgroessen(rsd, satz))
        alle_vert.append(verteilung(rsd, satz))
    gm.schreibe(AUS, "zielgroessen.csv", pd.concat(alle_ziel, ignore_index=True))
    gm.schreibe(AUS, "status_verteilung.csv", pd.concat(alle_vert, ignore_index=True))
    gm.schreibe(AUS, "verknuepfung_pruefung.csv", pruef_m)
    for p in (konfig.EVENTS_ANKER, konfig.API_EVENTS, konfig.RUN_INDEX, E7_DIR / "holdoutpfad" / "anker.csv", PILOT / "pilot_anker.csv",
              PILOT / "arbeit" / "api_events.csv"):
        eingaben[str(p.relative_to(konfig.BL_ROOT.parent))] = gm.sha(p)
    gm.pruefe_unveraendert(vorher)
    gm.schreibe_manifest(AUS, {
        "skript": "scripts/ff2s_referenzstatus.py", "praeregistrierung_sha256": sha_prae, "belegtyp": "empirisch",
        "saetze": {"E0": "Entwicklungsdatensatz (27 B/D-Runs, 8 Zellen; Hauptzellen oraclexdetektor, classifier_lrxdetektor)",
                   "E7": "praeregistrierte Bestaetigung E-V-B run01 (eine Episode, keine Quote)", "Pilot": "explorativ A3-PILOT run01"},
        "verknuepfung": {"E0": "exakt (events_anker.api_ns, Mikrosekunden)", "E7": "Regel M", "Pilot": "Regel M",
                         "regel_m_auf_e0_gleich": int(pruef_m["gleich"].sum()), "regel_m_auf_e0_gesamt": int(len(pruef_m))},
        "eingaben_sha256": eingaben, "geschuetzte_dateien_unveraendert": len(vorher), "laufzeit_s": round(time.time() - t0, 1)})
    print(f"fertig in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
