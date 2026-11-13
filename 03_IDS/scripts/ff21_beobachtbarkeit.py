#!/usr/bin/env python3
"""FF2.1: Beobachtbarkeit von Stoerungen der Melde- und Beobachtungskette (Phase 6, 25.10.2026).

Fuehrt die Befunde zu einer Matrix je Stoerart zusammen und rechnet zwei bisher nur explorativ
gezaehlte Groessen reproduzierbar nach. Belegtyp je Zeile:
    A  empirisch   an eigenen Aufnahmen gemessen (E0, E7, E1, EU, B-LONG)
    B  ablativ     kontrollierter Eingriff in vorhandene Daten (Frame-Drop-Ablation FF1.1; Wegfall des
                   A3-Nachweises in E0 gezaehlt, nicht simuliert)
    C  analytisch  aus Protokoll, Indikatordefinition oder Topologie abgeleitet, nicht gemessen
Keine neue Regel, kein neuer Indikator, keine Schwelle; MAC-Sequenzluecken und Orphan-ACKs werden
nur gezaehlt (sie sind keine Eingabe des IDS).

Rechnet neu (E0, 27 Runs B/D, eingaben.runs()):
    Funkverlust je Run und Knoten: sichtbare Frames, Luecken der MAC-Sequenznummer (2..19, modulo
    256, ohne direkte Wiederholungen), fehlende Nummern, Zeit bis zum naechsten sichtbaren Frame
    des Knotens; Counter-Spruenge (e0_counter_spruenge.csv); Luecken im Kontext eines Ziel-Ereignisses
    desselben Knotens ([-0,5; +4,5) s, kandidaten_gt.csv).
    Orphan-ACKs: MAC-ACK ohne sichtbaren Nicht-ACK-Frame gleicher MAC-Sequenz in den 50 ms davor,
    heuristisch typisiert (Absender ueber die ausgelassene MAC-Sequenz, Sensorknoten zusaetzlich
    ueber den Security-Counter).
    eth0-Mitschnitt: Interface Statistics Blocks der pcapng-Dateien (ifrecv, ifdrop, osdrop) aller
    Aufnahmen ausser GEN/COMBI.
Liest fuer die Matrix: e0_indikatoren.csv, e0_counter_spruenge.csv, g1/g1_episoden.csv,
e7/E-V-B/e7_indikator_latenz.csv, e1/E-C-B/e1_stopp_signatur.csv, e1/E-C-B/e1_indikator_latenz.csv,
g1/g1_e1_phasen.csv, ff22/ff22_e1_zaehlungen.csv, eu/E-U-B/eu_uplink_signatur.csv, eu/E-U-B/eu_zustellung.csv,
02_BL_events/pipeline_output/evaluation/ff1/ff1_framedrop.csv. Der E1-Pilot (A3-PILOT, explorativ) wird seit
13.11.2026 nicht mehr herangezogen; seine Befunde sind durch E1 (drei Laeufe, Prozesslog) abgedeckt.

    Einzelunterdrueckung bei normalem Pfad (hergeleitete Schranke statt Experiment E2, Protokoll v2
    Abschnitt 15): fuer jede konsistente Zielentscheidung der Detektorzellen (LR, Oracle; OOF), was nach
    Wegfall ihres A3-Nachweises im Fenster [-0,5; +1,5] s noch laege (weiterer tabellenbekannter Block ->
    Maskierung; beliebiger Block -> Maskierung fuer IDS0_naiv) und ob IDS1 sich enthielte (a1_funk,
    a3_pfad, eth0_still zum Entscheidungszeitpunkt). Gezaehlt, nicht simuliert.
Ausgaben unter output/ff21/: ff21_funkverlust.csv, ff21_mac_luecken.csv, ff21_orphan_acks.csv,
ff21_eth0_isb.csv, ff21_einzelunterdrueckung.csv, ff21_matrix.csv, manifest.json;
output/thesis/tab_ff21_beobachtbarkeit.tex.
Aufruf aus 03_IDS/:  python scripts/ff21_beobachtbarkeit.py
"""
from __future__ import annotations

import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ids import konfig  # noqa: E402
from ids.eingaben import a3_detektor, runs  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_thesis_material import tex  # noqa: E402

from utils.configs import DATASET_ROOT, PREPARED_ZIGBEE_DIR  # noqa: E402

OUT = konfig.OUTPUT_DIR
AUS = OUT / "ff21"
FRAMEDROP = konfig.BL_ROOT / "pipeline_output" / "evaluation" / "ff1" / "ff1_framedrop.csv"
ORPHAN_FENSTER_NS = 50_000_000
KONTEXT_VOR_NS, KONTEXT_NACH_NS = 500_000_000, 4_500_000_000   # Merkmalskontext FF1 (build_windows VOR_NS/NACH_NS)
KOORDINATOR = "0x0000"
NS = 1_000_000_000
ISB_OPT = {4: "ifrecv", 5: "ifdrop", 7: "osdrop"}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def schreibe(name: str, df: pd.DataFrame) -> None:
    AUS.mkdir(parents=True, exist_ok=True)
    df.to_csv(AUS / name, index=False, encoding="utf-8", lineterminator="\n")
    print(f"   geschrieben: output/ff21/{name} ({len(df)} Zeilen)")


def frames(c: str, r: str, von: int, bis: int) -> pd.DataFrame:
    z = pd.read_csv(PREPARED_ZIGBEE_DIR / c / r / f"{c}_{r}_ZIGBEE.csv", dtype=str, keep_default_na=False)
    z["t"] = z["epoch_ns"].astype("int64")
    z = z[(z["t"] >= von) & (z["t"] <= bis)].sort_values("t", kind="stable").reset_index(drop=True)
    z["seq"] = z["wpan_seq_no"].astype(int)
    return z


def vorwaerts(a: int, b: int) -> int:
    return (b - a) % 256


def mac_folge(na: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Sichtbare MAC-Sequenzfolge je Absender, direkte Wiederholungen (gleiche Nummer) entfernt."""
    return {src: g[g["seq"].diff().fillna(1) != 0] for src, g in na[na["wpan_src16"] != ""].groupby("wpan_src16")}


def funkverlust(r: pd.DataFrame, ziele: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    spr = pd.read_csv(OUT / "e0_counter_spruenge.csv")
    knoten_z, luecken, orphans = [], [], []
    for _, run in r.iterrows():
        c, ru = run["condition"], run["run"]
        z = frames(c, ru, int(run["valid_from_ns"]), int(run["valid_to_ns"]))
        na, ac = z[z["wpan_frame_type"] != "0x0002"], z[z["wpan_frame_type"] == "0x0002"]
        folge = mac_folge(na)
        zr = ziele[(ziele["condition"] == c) & (ziele["run"] == ru)]
        for src, g in folge.items():
            s, t = g["seq"].to_numpy(), g["t"].to_numpy()
            n_l = n_f = 0
            for i in range(1, len(s)):
                d = vorwaerts(int(s[i - 1]), int(s[i]))
                if 1 < d < 20:
                    n_l += 1
                    n_f += d - 1
                    imk = zr[(zr["wpan_src16"] == src) & (zr["kandidat_ns"] - KONTEXT_VOR_NS <= t[i])
                             & (zr["kandidat_ns"] + KONTEXT_NACH_NS > t[i - 1])]
                    luecken.append({"condition": c, "run": ru, "knoten": src, "seq_vorher": int(s[i - 1]), "seq_nachher": int(s[i]),
                                    "fehlend": d - 1, "t_vorher_ns": int(t[i - 1]), "t_nachher_ns": int(t[i]),
                                    "sichtbar_nach_s": round((int(t[i]) - int(t[i - 1])) / NS, 3),
                                    "im_kontext_eines_ziels": ";".join(imk["kandidat_id"])})
            js = spr[(spr["condition"] == c) & (spr["run"] == ru) & (spr["knoten"] == src)]
            knoten_z.append({"condition": c, "run": ru, "knoten": src, "frames_sichtbar": len(s), "mac_luecken": n_l, "mac_fehlend": n_f,
                             "counter_spruenge": len(js), "counter_fehlend": int(js["fehlend"].sum()) if len(js) else 0})
        # Orphan-ACKs
        byseq = {s: g["t"].to_numpy() for s, g in na.groupby("seq")}
        jj = spr[(spr["condition"] == c) & (spr["run"] == ru)]
        for _, a in ac.iterrows():
            arr = byseq.get(a["seq"], np.array([], dtype="int64"))
            i = np.searchsorted(arr, a["t"], side="right")
            if i > 0 and a["t"] - arr[i - 1] <= ORPHAN_FENSTER_NS:
                continue
            kand = []
            for src, g in folge.items():
                prv, nxt = g[g["t"] < a["t"]].tail(1), g[g["t"] > a["t"]].head(1)
                if prv.empty or nxt.empty:
                    continue
                p, n = int(prv["seq"].iloc[0]), int(nxt["seq"].iloc[0])
                if 0 < vorwaerts(p, int(a["seq"])) < vorwaerts(p, n):
                    kand.append(src)
            typ = "nicht_bestimmbar"
            if len(kand) == 1:
                src = kand[0]
                if src == KOORDINATOR:
                    typ = "koordinator"
                else:
                    d = na[(na["wpan_src16"] == src) & (na["wpan_frame_type"] == "0x0001") & (na["zbee_sec_counter"] != "")
                           & (na["is_retransmission"] != "True")]
                    cp, cn = d[d["t"] < a["t"]].tail(1), d[d["t"] > a["t"]].head(1)
                    if len(cp) and len(cn):
                        sprung = int(cn["zbee_sec_counter"].iloc[0]) - int(cp["zbee_sec_counter"].iloc[0]) - 1
                        typ = "gesicherter_datenframe" if sprung > 0 else "mac_kommando_vermutet"
                    else:
                        typ = "absender_bekannt_counter_nicht_pruefbar"
            elif len(kand) > 1:
                typ = "mehrdeutig"
            im = jj[(jj["t_vorher_ns"] <= a["t"]) & (jj["t_sichtbar_ns"] >= a["t"])]
            orphans.append({"condition": c, "run": ru, "t_ack_ns": int(a["t"]), "ack_seq": int(a["seq"]),
                            "absender_kandidaten": ";".join(kand), "typ": typ, "in_counter_sprung": ";".join(im["knoten"])})
    return pd.DataFrame(knoten_z), pd.DataFrame(luecken), pd.DataFrame(orphans)


def isb(pfad: Path) -> list[dict]:
    """Interface Statistics Blocks einer pcapng-Datei (leer bei klassischem pcap)."""
    data, pos, endian, aus = pfad.read_bytes(), 0, "<", []
    if data[:4] != b"\x0a\x0d\x0d\x0a":
        return aus
    while pos + 12 <= len(data):
        btyp = struct.unpack(endian + "I", data[pos:pos + 4])[0]
        if btyp == 0x0A0D0D0A:
            endian = "<" if data[pos + 8:pos + 12] == b"\x4d\x3c\x2b\x1a" else ">"
        blen = struct.unpack(endian + "I", data[pos + 4:pos + 8])[0]
        if blen < 12:
            break
        if btyp == 5:
            body, o, w = data[pos + 8:pos + blen - 4], 12, {}
            while o + 4 <= len(body):
                code, ln = struct.unpack(endian + "HH", body[o:o + 4])
                if code == 0:
                    break
                if code in ISB_OPT and ln == 8:
                    w[ISB_OPT[code]] = struct.unpack(endian + "Q", body[o + 4:o + 12])[0]
                o += 4 + ((ln + 3) // 4) * 4
            aus.append(w)
        pos += blen
    return aus


def eth0_isb() -> pd.DataFrame:
    zeilen = []
    for p in sorted(DATASET_ROOT.glob("*/*/*/*_ETH0.pcap*")):
        cond, run = p.parts[-3], p.parts[-2]
        if cond in ("E-W-B-GEN", "E-COMBI"):
            continue
        b = isb(p)
        letzte = b[-1] if b else {}
        zeilen.append({"condition": cond, "run": run, "datei": p.name, "pcapng": bool(b) or p.read_bytes()[:4] == b"\x0a\x0d\x0d\x0a",
                       "isb": len(b), "ifrecv": letzte.get("ifrecv", np.nan), "ifdrop": letzte.get("ifdrop", np.nan),
                       "osdrop": letzte.get("osdrop", np.nan)})
    return pd.DataFrame(zeilen)


def einzelunterdrueckung(r: pd.DataFrame) -> pd.DataFrame:
    """Je konsistenter Zielentscheidung (Detektorzellen, OOF): was ohne ihren A3-Nachweis im Fenster bliebe."""
    e = pd.read_csv(OUT / "e0_entscheidungen.csv", keep_default_na=False)
    a3 = a3_detektor(r, "oof")
    zeilen = []
    for zelle in ("classifier_lrxdetektor", "oraclexdetektor"):
        d = e[(e["zelle"] == zelle) & (e["IDS0"] == "konsistent") & e["gt_typ"].str.startswith("ziel:")]
        for _, x in d.iterrows():
            t = int(x["root_ns"])
            a = a3[(a3["condition"] == x["condition"]) & (a3["run"] == x["run"]) & (a3["a3_id"] != x["a3_id"])]
            w = a[(a["a3_ns"] >= t - konfig.FENSTER_VOR_NS) & (a["a3_ns"] <= t + konfig.FENSTER_NACH_NS)]
            bek = w[w["meldungsart"] != "unknown"]
            pfad = x["a3_pfad"] != "aktiv" or str(x["eth0_still"]) == "True"
            zeilen.append({"zelle": zelle, "condition": x["condition"], "run": x["run"], "root_id": x["root_id"], "gt_klasse": x["gt_klasse"],
                           "maskiert_ids0": len(bek) > 0, "maskiert_naiv": len(w) > 0,
                           "maskierende_meldung": ";".join(bek["meldungsart"]) if len(bek) else ";".join(w["meldungsart"]),
                           "maskierend_versatz_s": ";".join(f"{(v - t) / NS:.3f}" for v in (bek if len(bek) else w)["a3_ns"]),
                           "ids1_enthaltung": (x["a1_funk"] == "luecke") or pfad,
                           "ids1_grund": "funk:luecke" if x["a1_funk"] == "luecke" else ("pfad" if pfad else "")})
    return pd.DataFrame(zeilen)


def matrix(kz: pd.DataFrame, lu: pd.DataFrame, orph: pd.DataFrame, isbt: pd.DataFrame, eu: pd.DataFrame) -> pd.DataFrame:
    ind = pd.read_csv(OUT / "e0_indikatoren.csv")
    spr = pd.read_csv(OUT / "e0_counter_spruenge.csv")
    epi = pd.read_csv(OUT / "g1" / "g1_episoden.csv")
    lat7 = pd.read_csv(OUT / "e7" / "E-V-B" / "e7_indikator_latenz.csv").set_index("marke")
    fd = pd.read_csv(FRAMEDROP, keep_default_na=False)
    fd = fd[(fd["klasse"] == "alle") & (fd["modell"] == "lr")].set_index(["szenario", "typ"])   # Matrix nennt LR (Hauptmodell)
    expo = float(ind["dauer_h"].sum())
    betrieb = epi[epi["lage"] == "betrieb"]
    # E1 (Client-Stopp, drei Laeufe 02.11.2026) und EU (Uplink-Trennung, ein Lauf 02.11.2026): nur gelesen,
    # wenn die Auswertungen vorliegen (run_e1.py, run_eu.py, g1_pfadbaseline.py, ff22_kennzahlen.py).
    e1s_p, e1l_p = OUT / "e1" / "E-C-B" / "e1_stopp_signatur.csv", OUT / "e1" / "E-C-B" / "e1_indikator_latenz.csv"
    e1s = pd.read_csv(e1s_p) if e1s_p.exists() else None
    e1l = pd.read_csv(e1l_p) if e1l_p.exists() else None
    g1e1_p = OUT / "g1" / "g1_e1_phasen.csv"
    g1e1 = pd.read_csv(g1e1_p) if g1e1_p.exists() else None
    eus_p, euz_p = OUT / "eu" / "E-U-B" / "eu_uplink_signatur.csv", OUT / "eu" / "E-U-B" / "eu_zustellung.csv"
    eus = pd.read_csv(eus_p) if eus_p.exists() else None
    euz = pd.read_csv(euz_p) if euz_p.exists() else None
    z22_p = OUT / "ff22" / "ff22_e1_zaehlungen.csv"
    z22 = pd.read_csv(z22_p) if z22_p.exists() else None
    mac = kz[kz["knoten"] != "0x0000"]
    sicht = lu[lu["knoten"] != "0x0000"]["sichtbar_nach_s"]
    im_ziel = int((lu["im_kontext_eines_ziels"] != "").sum())
    ot = orph["typ"].value_counts()
    ifdrop_n = int(isbt["ifdrop"].notna().sum())
    lr = eu[eu["zelle"] == "classifier_lrxdetektor"]
    lr_erk0 = int((~lr["maskiert_ids0"]).sum())
    lr_erk1 = int((~lr["maskiert_ids0"] & ~lr["ids1_enthaltung"]).sum())
    p = lambda x: f"{100 * float(x):.0f} %"  # noqa: E731
    de = lambda x, n=1: f"{float(x):.{n}f}".replace(".", ",")  # noqa: E731
    if e1s is not None:
        e1_stopp = (f"E1: {de(e1s['latenz_inaktiv_seit_stopp_s'].min())} bis {de(e1s['latenz_inaktiv_seit_stopp_s'].max())} s nach Stopp "
                    f"({de(e1s['latenz_inaktiv_seit_letztem_syn_s'].min())} s nach letztem SYN, {len(e1s)}/{len(e1s)} Laeufe, SIGTERM und SIGKILL gleich); ")
        e1_beleg, e1_quelle = "E1, ", "e1/E-C-B/e1_stopp_signatur.csv; "
        e1_fin = (f"FIN/RST des Clients {de(1000 * e1s['erstes_fin_rst_nach_signal_s'].min(), 0)} bis "
                  f"{de(1000 * e1s['erstes_fin_rst_nach_signal_s'].max(), 0)} ms nach dem Signal sichtbar, aber nicht genutzt")
        e1_sendung = (f"E1: {int(e1s['sendungen_controller_im_stopp'].min())} Sendungen je Lauf ({int(e1s['nutzlast_controller_im_stopp'].min())} B), "
                      f"erste {de(e1s['erste_sendung_controller_rel_stopp_s'].min())} bis {de(e1s['erste_sendung_controller_rel_stopp_s'].max())} s nach dem Stopp")
        e1_sendung_beleg, e1_sendung_quelle = f"A (E1, {len(e1s)} Laeufe)", "e1/E-C-B/e1_stopp_signatur.csv"
    else:
        e1_stopp, e1_beleg, e1_quelle = "", "", ""
        e1_fin, e1_sendung, e1_sendung_beleg, e1_sendung_quelle = "FIN des Clients sichtbar, aber nicht genutzt", "-", "-", "-"
    e1_neustart = ("" if e1l is None else
                   f"; E1 {de(e1l.loc[e1l['marke'] == 'client_restart_ready', 'latenz_s'].max())} s")
    if g1e1 is not None:
        st = g1e1[g1e1["phase"] == "gestoppt"]["zeit_eth0_still_s"]
        e1_eth0 = f"; E1-Stopp: eth0_still {de(st.min())} bis {de(st.max())} s je Lauf wahr (kein Client, Firmware ohne 10-s-Takt)"
        e1_eth0_grenze = "; im Client-Stopp mit der Firmware ab 02.11. wahr, von 'kein Verkehr' nicht unterscheidbar (E1)"
        e1_eth0_quelle = "; g1/g1_e1_phasen.csv"
    else:
        e1_eth0, e1_eth0_grenze, e1_eth0_quelle = "", "", ""
    e1_fk = ("" if z22 is None else
             f"; E1: {int(z22[(z22['zelle'] == 'classifier_lrxdetektor') & (z22['variante'] == 'IDS0')]['fehlende_korrespondenz_korrekt_pfad_gestoppt'].iloc[0])} "
             f"im Stopp gemeldet (Pfad gestoppt)")
    if eus is not None:
        u = eus.iloc[0]
        zg = (euz[(euz["zelle"] == "oraclexoracle") & (euz["phase"] == "getrennt") & (euz["variante"] == "IDS0")].iloc[0]
              if euz is not None else None)
        uplink_latenz = (f"EU: a2_luecke schon bei Trennungsbeginn wahr (Latenz {de(u['latenz_a2_luecke_seit_trennung_s'])} s), in der Trennung nur "
                         f"{p(u['anteil_zeit_a2_luecke_in_trennung'])} der Zeit; a3_pfad {u['a3_zustaende_in_trennung']}; erstes Cloud-Paket "
                         f"{de(u['erstes_cloudpaket_nach_wiederherstellung_s'])} s nach Wiederherstellung")
        uplink_befund = (f"{ind['a2_luecke_episoden'].sum():.0f} Episoden im Betrieb (E0, bis 29.10.); EU ({de(u['trenndauer_s'], 0)} s Trennung): "
                         f"{int(u['n443_cloud_in_trennung'])} Cloud-Pakete, {int(u['n443_controller_in_trennung'])} Controller-Pakete "
                         f"({int(u['n443_controller_syn_in_trennung'])} SYN-Wiederholungen)"
                         + ("" if zg is None else f"; lokale Zustellung {int(zg['zugestellt'])}/{int(zg['zielentscheidungen'])} in der Trennung"))
        uplink_beleg = "A (EU, 1 Lauf) + C"
        uplink_quelle = "e0_indikatoren.csv; eu/E-U-B/eu_uplink_signatur.csv, eu_zustellung.csv"
        uplink_grenze = ("Trennung am Pi (FORWARD-DROP): lokaler Pfad vom Uplink unabhaengig; a2_luecke zeigt die Trennung mit dieser Firmware "
                         "nicht an (seit E1 auch im verbundenen Zustand wahr); Blockade upstream ununterscheidbar von Cloud-Ausfall (C)")
    else:
        uplink_latenz, uplink_befund, uplink_beleg = "30 s (Definition)", f"{ind['a2_luecke_episoden'].sum():.0f} Episoden im Betrieb", "C"
        uplink_quelle = "e0_indikatoren.csv"
        uplink_grenze = "keine reale Uplink-Stoerung aufgenommen; Blockade upstream ununterscheidbar von Cloud-Ausfall (C)"
    z = [
        {"stoerart": "Client-Stopp", "punkt": "A3 (eth0, 8444)", "signatur": "keine 8444-Aufbauten des Clients; FIN ohne neuen Aufbau",
         "indikator": "a3_pfad = inaktiv (40 s ohne SYN)", "latenz": f"{e1_stopp}E7: Stopp 7,1 s nicht erkannt (kuerzer als 40 s); analytisch 8,7 bis 40 s nach Stopp (31,31-s-Takt)",
         "fehlausloesung_e0": f"0 im Betrieb ({ind['zeit_a3_inaktiv_nach_startphase_s'].sum():.0f} s nach Startphase)", "belegtyp": f"A ({e1_beleg}E7) + C",
         "quelle": f"{e1_quelle}e7_indikator_latenz.csv; zustand.py", "grenze": f"{e1_fin}; ununterscheidbar von OUTPUT-DROP am Pi (C)"},
        {"stoerart": "Neustart/Erneuerung", "punkt": "A3 (eth0, 8444)", "signatur": "erster 8444-Aufbau, Anmeldeblock", "indikator": "a3_pfad = aktiv",
         "latenz": f"E7 {de(lat7.loc['client_restart_ready', 'latenz_s'])} s{e1_neustart}", "fehlausloesung_e0": "-", "belegtyp": "A",
         "quelle": "e7_indikator_latenz.csv" + ("; e1/E-C-B/e1_indikator_latenz.csv" if e1l is not None else ""), "grenze": "-"},
        {"stoerart": "Abonnementverfall", "punkt": "A3 (eth0, 8444)", "signatur": ">= 4 Aufbauten in 10 s, 1630-B-Fehlerantwortbloecke",
         "indikator": "a3_pfad = fehlerschleife", "latenz": f"E7 {de(lat7.loc['verfall_beobachtet', 'latenz_s'])} s; B-LONG 3,0 s",
         "fehlausloesung_e0": f"{int((betrieb['ursache'] == 'syn_burst_koinzident_zustellungen').sum())} Episode (3,1 s, SYN-Burst koinzident mit Zustellungen), {de(len(betrieb) / expo, 3)} Episoden/h im Betrieb",
         "belegtyp": "A", "quelle": "e7_indikator_latenz.csv; g1/g1_episoden.csv", "grenze": "Ursache nur mit Client-Log belegbar (Fehlercode -32001)"},
        {"stoerart": "Sendung des Controllers in geschlossene Verbindung", "punkt": "A3 (eth0, 8444)", "signatur": "Nutzlast vom Controller nach Client-FIN, RST des Pi",
         "indikator": "keiner (nicht implementiert)", "latenz": e1_sendung,
         "fehlausloesung_e0": "-", "belegtyp": e1_sendung_beleg, "quelle": e1_sendung_quelle,
         "grenze": "nicht als Zustellung gewertet (kein A3-Kandidat, Stoppphase 9/9 Alarm bzw. Enthaltung); Empfang am Client passiv nicht sichtbar"},
        {"stoerart": "Funkverlust beim Sniffer (gesicherter Frame)", "punkt": "A1 (Zigbee)", "signatur": "Sprung des NWK-Security-Counters eines Knotens",
         "indikator": "a1_funk = luecke (60 s rueckblickend)", "latenz": f"erst beim naechsten Datenframe des Knotens: {de(spr['latenz_seit_vorherigem_frame_s'].min())} bis {de(spr['latenz_seit_vorherigem_frame_s'].max(), 0)} s (obere Schranke, {len(spr)} Faelle)",
         "fehlausloesung_e0": f"{len(spr)} Spruenge = {len(spr)} GT-Luecken, keine falschen", "belegtyp": "A",
         "quelle": "e0_counter_spruenge.csv", "grenze": "nur rueckblickend; Inhalt des verlorenen Frames unbekannt (E-W-B run04 k00004)"},
        {"stoerart": "Funkverlust beim Sniffer (jeder Frame eines Knotens)", "punkt": "A1 (Zigbee)", "signatur": "Luecke der MAC-Sequenznummer",
         "indikator": "keiner (nur gezaehlt)", "latenz": f"naechster Frame des Knotens: Median {de(sicht.median())} s, max. {de(sicht.max(), 0)} s",
         "fehlausloesung_e0": f"Sensorknoten: {int(mac['mac_fehlend'].sum())} fehlende von {int(mac['frames_sichtbar'].sum() + mac['mac_fehlend'].sum())} Nummern ({de(100 * mac['mac_fehlend'].sum() / (mac['frames_sichtbar'].sum() + mac['mac_fehlend'].sum()), 2)} %); {im_ziel} Luecken im Kontext eines Ziel-Ereignisses",
         "belegtyp": "A", "quelle": "ff21_mac_luecken.csv, ff21_funkverlust.csv",
         "grenze": "Ursache (Sniffer vs. nicht gesendet) nicht trennbar (C)"},
        {"stoerart": "Funkverlust (ACK sichtbar, Frame nicht)", "punkt": "A1 (Zigbee)", "signatur": "MAC-ACK ohne zugehoerigen Frame (Orphan-ACK)",
         "indikator": "keiner (nur gezaehlt)", "latenz": "sofort (beim ACK)",
         "fehlausloesung_e0": f"{len(orph)} Orphan-ACKs: " + ", ".join(f"{k} {v}" for k, v in ot.items()) + f"; {int((orph['in_counter_sprung'] != '').sum())} in Counter-Sprung-Intervallen",
         "belegtyp": "A (Typisierung heuristisch)", "quelle": "ff21_orphan_acks.csv", "grenze": "ACK traegt keine Adresse; Absender nur ueber MAC-Sequenz"},
        {"stoerart": "Wirkung eines Funkverlusts auf die A1-Meldung", "punkt": "A1 (Zigbee)", "signatur": "-", "indikator": "-",
         "latenz": "-", "fehlausloesung_e0": (f"Kandidat fehlt: {p(fd.loc[('einzel', 'primaer_52'), 'anteil_meldung_geaendert'])} geaendert; zweiter 52-B: {p(fd.loc[('einzel', 'weitere_52'), 'anteil_meldung_geaendert'])}; "
                                              f"einzelner Data Request/ACK/Koordinatorframe: {p(fd.loc[('einzel', 'data_requests'), 'anteil_meldung_geaendert'])}/{p(fd.loc[('einzel', 'acks_data_requests'), 'anteil_meldung_geaendert'])}/{p(fd.loc[('einzel', 'koordinator_daten'), 'anteil_meldung_geaendert'])}"),
         "belegtyp": "B", "quelle": "02_BL_events/pipeline_output/evaluation/ff1/ff1_framedrop.csv", "grenze": "Verlust als Entfernen modelliert"},
        {"stoerart": "eth0-Mitschnittverlust", "punkt": "eth0 (Pi)", "signatur": "Kernel-Drops; keine Pakete", "indikator": "eth0_still (30 s ohne Paket)",
         "latenz": "30 s (Definition)", "fehlausloesung_e0": f"0 im Betrieb ({de(ind['zeit_eth0_still_s'].sum())} s nur vor dem ersten Paket); ifdrop = 0 in {ifdrop_n} pcapng-Dateien (osdrop nicht protokolliert){e1_eth0}",
         "belegtyp": "A + C", "quelle": f"ff21_eth0_isb.csv; e0_indikatoren.csv{e1_eth0_quelle}", "grenze": f"Pi ist Router, Client und Messpunkt: Paketverlust zwischen Messpunkt und Client ist ausgeschlossen, Verlust im Client nicht sichtbar (C){e1_eth0_grenze}"},
        {"stoerart": "Cloud-/Uplink-Luecke", "punkt": "A2 (eth0, 443)", "signatur": "keine 443-Pakete", "indikator": "a2_luecke (30 s, nur Kontext)",
         "latenz": uplink_latenz, "fehlausloesung_e0": uplink_befund, "belegtyp": uplink_beleg,
         "quelle": uplink_quelle, "grenze": uplink_grenze},
        {"stoerart": "Ausbleibende Sensormeldung (Sensor sendet nicht, Funk vollstaendig gestoert)", "punkt": "A1 (Zigbee)", "signatur": "keine",
         "indikator": "keiner moeglich", "latenz": "-", "fehlausloesung_e0": "-", "belegtyp": "C", "quelle": "-",
         "grenze": "ohne Frame kein A1-Ereignis, also auch kein Abgleich; nur die periodischen Berichte (2 h) zeigen spaeter, dass ein Knoten lebt"},
        {"stoerart": "Zustellung fehlt bei angezeigtem Pfad (eigentliche Inkonsistenz)", "punkt": "A1 <-> A3", "signatur": "A1-Ereignis ohne tabellenbekannten A3-Block im Fenster",
         "indikator": "IDS0 (Abgleich)", "latenz": "4,6 s nach dem Kandidaten (Entscheidungszeit)", "fehlausloesung_e0": f"E0: 0 reale Faelle; E7: 8/8 gemeldet (Verfall, zwei Laeufe){e1_fk}",
         "belegtyp": "A", "quelle": "ff22/ff22_e7_zaehlungen.csv" + ("; ff22/ff22_e1_zaehlungen.csv" if z22 is not None else ""), "grenze": "unterdrueckte Zustellung bei sonst normalem Pfad nie aufgenommen"},
        {"stoerart": "Einzelne Zustellung fehlt bei normalem Pfad (vor dem Messpunkt)", "punkt": "A1 <-> A3", "signatur": "kein A3-Block der Meldung; uebriger Verkehr normal",
         "indikator": "IDS0 / IDS1 (Abgleich)", "latenz": "4,6 s nach dem Kandidaten",
         "fehlausloesung_e0": (f"hergeleitet aus E0 (LR x Detektor, {len(lr)} konsistente Zielentscheidungen): IDS0 meldete {lr_erk0}, "
                               f"{int(lr['maskiert_ids0'].sum())} maskiert durch eine Folgemeldung im Fenster ({', '.join(sorted(set(';'.join(lr.loc[lr['maskiert_ids0'], 'maskierende_meldung']).split(';')) - {''}))}); "
                               f"IDS0_naiv {int((~lr['maskiert_naiv']).sum())}; IDS1 {lr_erk1} (zusaetzlich {int((lr['ids1_enthaltung'] & ~lr['maskiert_ids0']).sum())} Enthaltungen wegen Funkluecke)"),
         "belegtyp": "B (Wegfall des A3-Nachweises in E0 gezaehlt, nicht simuliert; Zuordnung nicht neu ausgefuehrt, obere Schranke der Maskierung)", "quelle": "ff21_einzelunterdrueckung.csv; Protokoll v2 Abschnitt 15",
         "grenze": "klassenagnostischer Abgleich: eine Folgemeldung kann die fehlende Meldung decken; Verlust hinter dem Messpunkt (am Client) ist unsichtbar, eth0 sieht den Block (E1: Sendungen in die geschlossene Verbindung)"},
    ]
    return pd.DataFrame(z)


def main() -> None:
    r = runs()
    zi = pd.read_csv(konfig.KANDIDATEN_GT, keep_default_na=False)
    zi = zi[~zi["condition"].isin(konfig.NICHT_ENTWICKLUNG) & zi["gt_typ"].str.startswith("ziel")]
    zi = zi[[x in set(zip(r["condition"], r["run"])) for x in zip(zi["condition"], zi["run"])]].copy()
    # Knotenadresse des Ziel-Kandidaten aus den aufbereiteten Frames (52-B-Datenframe zum Zeitpunkt)
    adr = []
    for (c, ru), g in zi.groupby(["condition", "run"], sort=False):
        z = pd.read_csv(PREPARED_ZIGBEE_DIR / c / ru / f"{c}_{ru}_ZIGBEE.csv", dtype=str, keep_default_na=False,
                        usecols=["epoch_ns", "frame_len", "wpan_frame_type", "wpan_src16"])
        z = z[(z["frame_len"] == "52") & (z["wpan_frame_type"] == "0x0001")]
        m = dict(zip(z["epoch_ns"].astype("int64"), z["wpan_src16"]))
        adr += [(i, m.get(int(t), "")) for i, t in zip(g.index, g["kandidat_ns"])]
    zi.loc[[i for i, _ in adr], "wpan_src16"] = [a for _, a in adr]
    zi["kandidat_ns"] = zi["kandidat_ns"].astype("int64")
    kz, lu, orph = funkverlust(r, zi)
    isbt = eth0_isb()
    eu = einzelunterdrueckung(r)
    schreibe("ff21_einzelunterdrueckung.csv", eu)
    schreibe("ff21_funkverlust.csv", kz)
    schreibe("ff21_mac_luecken.csv", lu)
    schreibe("ff21_orphan_acks.csv", orph)
    schreibe("ff21_eth0_isb.csv", isbt)
    mx = matrix(kz, lu, orph, isbt, eu)
    schreibe("ff21_matrix.csv", mx)
    (OUT / "thesis").mkdir(parents=True, exist_ok=True)
    tex(mx.assign(stoerart=mx["stoerart"].str.replace("<->", "↔")), "tab_ff21_beobachtbarkeit.tex",
        "FF2.1: Beobachtbarkeit von Störungen am passiven Messpunkt (Pi = Router, Client und Messpunkt). Belegtyp A empirisch "
        "(E0, E7, E1, EU, B-LONG), B ablativ (Frame-Drop-Ablation; Wegfall des A3-Nachweises gezählt), C analytisch. Kein Indikator wurde nach diesen Befunden "
        "geändert oder ergänzt.", "tab:ff21_beobachtbarkeit",
        {"stoerart": "Störart", "punkt": "Messpunkt", "indikator": "Indikator", "latenz": "Latenz", "fehlausloesung_e0": "Normalbetrieb / Befund",
         "belegtyp": "Beleg"})
    eingaben = [OUT / f for f in ("e0_indikatoren.csv", "e0_counter_spruenge.csv", "g1/g1_episoden.csv", "e7/E-V-B/e7_indikator_latenz.csv",
                                  "e0_entscheidungen.csv")] + [FRAMEDROP, konfig.KANDIDATEN_GT]
    # E1/EU/FF2.2 nur, wenn vorhanden (dieselben Dateien wie in matrix())
    eingaben += [q for q in (OUT / "e1" / "E-C-B" / "e1_stopp_signatur.csv", OUT / "e1" / "E-C-B" / "e1_indikator_latenz.csv",
                             OUT / "g1" / "g1_e1_phasen.csv",
                             OUT / "eu" / "E-U-B" / "eu_uplink_signatur.csv", OUT / "eu" / "E-U-B" / "eu_zustellung.csv",
                             OUT / "ff22" / "ff22_e1_zaehlungen.csv", OUT / "ff22" / "ff22_e7_zaehlungen.csv") if q.exists()]
    man = {"eingaben_sha256": {str(p.relative_to(konfig.IDS_ROOT.parent)): sha(p) for p in eingaben},
           "ausgaben_sha256": {p.name: sha(p) for p in sorted(AUS.glob("ff21_*.csv"))},
           "hinweis": "Nur Zaehlung und Zusammenfuehrung; keine Regel, kein Indikator, keine Schwelle geaendert. GEN/COMBI ausgeschlossen."}
    (AUS / "manifest.json").write_text(json.dumps(man, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    pd.set_option("display.width", 250)
    pd.set_option("display.max_colwidth", 120)
    print(kz.groupby("knoten")[["frames_sichtbar", "mac_luecken", "mac_fehlend", "counter_spruenge"]].sum())
    print(orph["typ"].value_counts().to_dict(), "in Counter-Sprung:", int((orph["in_counter_sprung"] != "").sum()))
    print(isbt[["ifdrop", "osdrop"]].describe().loc[["count", "max"]])
    print(mx[["stoerart", "latenz", "fehlausloesung_e0", "belegtyp"]].to_string(index=False))


if __name__ == "__main__":
    main()
