#!/usr/bin/env python3
"""FF2-Staerkung, Pruefung Teil A (29.10.2026): Nachpruefung der Phase-2-Ergebnisse, nur Diagnose.

Aufruf aus 03_IDS/:  python scripts/ff2s_pruefung_a.py          (Elternprozess, Unterprozess je Run)
                     python scripts/ff2s_pruefung_a.py --teil E-M-B/run01
Keine Definition, keine Regel, kein eingefrorenes Ergebnis wird geaendert. Ausgaben nur unter
output/ff2_staerkung/pruefung_a/; vor und nach dem Lauf werden die geschuetzten Ausgaben und alle uebrigen
Dateien unter ff2_staerkung per SHA-256 verglichen.

A1 Nebenwirkungen   je Szenario mit Nebenwirkung: Neuaufbau mit den eingefrorenen Funktionen wie
                    ff2s_messluecke, je betroffene Entscheidung der urspruengliche Block, sein 8444-Strom
                    (SYN, Ende, Blockpakete) und ob diese in der Luecke liegen; Kandidat vorhanden?
                    DIAGNOSEEINGRIFF (nur Ursachenpruefung, kein Ergebnis fuer FF2): dieselbe Luecke, aber
                    SYN-, FIN- und RST-Pakete auf tcp/8444 bleiben erhalten. Kehrt die Entscheidung dann
                    zur urspruenglichen zurueck, ist der Verlust von Aufbau/Abbau als Ursache belegt.
A3 kausal           je Szenario der Hauptzelle Oracle x Det: V2 rueckblickend (wie praeregistriert) und
                    eine kausal-passive Diagnosevariante (nur eth0-Pakete <= t_dec, kein Client-Log, also
                    nur P-a und P-b); dazu, ob der Befund die konstruierte Luecke trifft.
A4 Selbsttest       L = 0 erneut, getrennt von den Ergebnissen der Phase 2.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ids import konfig  # noqa: E402
from ids import referenzstatus as rs  # noqa: E402
import ff2s_gemeinsam as gm  # noqa: E402
import ff2s_messluecke as ml  # noqa: E402

AUS = gm.FF2S / "pruefung_a"
ARB = AUS / "arbeit"
ML = gm.FF2S / "kontrafaktisch" / "messluecke"
NS = 1_000_000_000


def strom_info(r: ml.Run, a3_ns: int) -> dict:
    """Urspruenglicher Block -> 8444-Strom mit SYN, Ende und Blockpaketen (unausgeduennte eth0-CSV)."""
    pk = r.pk
    p = pk[(pk["t"] == int(a3_ns)) & (~pk["c2s"])]
    if p.empty:
        return {}
    s = p["strom"].iloc[0]
    g = pk[pk["strom"] == s]
    syn = g[g["c2s"] & ((g["fl"] & 0x12) == 0x02)]["t"]
    ende = g[(g["fl"] & 0x05) > 0]["t"]
    nach = g[g["t"] >= int(a3_ns)]
    block = nach[(~nach["c2s"]) & (nach["len"] > 0)]
    return {"strom": s, "t_syn": int(syn.min()) if len(syn) else None, "t_ende": int(ende.min()) if len(ende) else None,
            "t_erstes": int(g["t"].min()), "t_letztes": int(g["t"].max()), "t_block_von": int(a3_ns),
            "t_block_bis": int(block["t"].max()) if len(block) else int(a3_ns)}


def in_luecke(t, a: int, b: int) -> bool:
    return t is not None and a <= int(t) < b


def mechanismus(si: dict, a: int, b: int) -> str:
    if not si:
        return "kein_gepaarter_block_vorher"
    if in_luecke(si["t_block_von"], a, b) or in_luecke(si["t_block_bis"], a, b):
        return "eigener_block_in_luecke"
    if in_luecke(si["t_syn"], a, b):
        return "syn_der_verbindung_in_luecke"
    if in_luecke(si["t_ende"], a, b):
        return "ende_der_verbindung_in_luecke"
    return "sonstiges"


def nebenwirkungen(r: ml.Run, basis_a3: pd.DataFrame, basis: pd.DataFrame) -> list[dict]:
    nb = pd.read_csv(ML / "nebenwirkungen.csv", keep_default_na=False)
    nb = nb[(nb["condition"] == r.c) & (nb["run"] == r.run)]
    if nb.empty:
        return []
    sz = pd.read_csv(ML / "entscheidungen.csv", keep_default_na=False)
    sz = sz[(sz["condition"] == r.c) & (sz["run"] == r.run)]
    t_eth = r.eth_roh["epoch_ns"].to_numpy(dtype="int64")
    flags = rs._flags(r.eth_roh["tcp_flags"])
    an_8444 = ((r.eth_roh["tcp_srcport"] == konfig.PORT_A3) | (r.eth_roh["tcp_dstport"] == konfig.PORT_A3)).to_numpy()
    steuer = an_8444 & ((flags & 0x07) > 0)                    # SYN, FIN, RST auf tcp/8444
    cache: dict[tuple[int, int], tuple] = {}
    zeilen = []
    for x in nb.to_dict("records"):
        s = sz[(sz["zelle"] == x["zelle"]) & (sz["root_id"] == x["ziel_root"]) & (sz["L_s"] == x["L_s"]) & (sz["P"] == x["P"])].iloc[0]
        a, b = int(s["luecke_von_ns"]), int(s["luecke_bis_ns"])
        if (a, b) not in cache:
            weg = (t_eth >= a) & (t_eth < b)
            eth = r.eth_roh[~weg]
            eth_k = r.eth_roh[~(weg & ~steuer)]
            a3, a3_k = r.a3(eth), r.a3(eth_k)
            e = r.entscheidungen(eth, a3).set_index(["zelle", "root_id"])
            e_k = r.entscheidungen(eth_k, a3_k).set_index(["zelle", "root_id"])
            eb, _, _, _ = rs.eth_befunde(eth, r.antworten)
            cache[(a, b)] = (a3, e, e_k, eb, int(weg.sum()), int((weg & steuer).sum()))
        a3, e, e_k, eb, n_weg, n_steuer = cache[(a, b)]
        k = (x["zelle"], x["andere_root"])
        o = basis.loc[k]
        si = strom_info(r, int(o["a3_ns"])) if str(o["a3_id"]) else {}
        n, nk = e.loc[k], e_k.loc[k]
        v2, v2b = rs.v2_status(int(n["t_dec_ns"]), eb, (int(t_eth.min()), int(t_eth.max())), True)
        ref = lambda t: round((int(t) - int(o["root_ns"])) / NS, 3) if t is not None else np.nan  # noqa: E731
        zeilen.append({
            "zelle": x["zelle"], "condition": r.c, "run": r.run, "ziel_root": x["ziel_root"], "L_s": x["L_s"], "P": x["P"],
            "luecke_von_ns": a, "luecke_bis_ns": b, "pakete_entfernt": n_weg, "steuerpakete_8444_entfernt": n_steuer,
            "andere_root": x["andere_root"], "andere_gt_typ": o["gt_typ"], "abstand_root_s": x["abstand_s"],
            "abstand_zum_lueckenende_s": round((int(o["root_ns"]) - b) / NS, 3),
            "vorher_IDS0": o["IDS0"], "vorher_IDS1": o["IDS1"], "vorher_a3_id": o["a3_id"],
            "nachher_IDS0": n["IDS0"], "nachher_IDS1": n["IDS1"], "nachher_IDS1_grund": n["IDS1_grund"], "nachher_a3_id": n["a3_id"],
            "nachher_a3_pfad": n["a3_pfad"], "nachher_eth0_still": n["eth0_still"],
            "strom": si.get("strom", ""), "syn_rel_root_s": ref(si.get("t_syn")), "ende_rel_root_s": ref(si.get("t_ende")),
            "block_rel_root_s": ref(si.get("t_block_von")), "erstes_paket_strom_rel_root_s": ref(si.get("t_erstes")),
            "syn_in_luecke": in_luecke(si.get("t_syn"), a, b), "ende_in_luecke": in_luecke(si.get("t_ende"), a, b),
            "block_in_luecke": in_luecke(si.get("t_block_von"), a, b) or in_luecke(si.get("t_block_bis"), a, b),
            "kandidat_vorhanden_nachher": bool(len(si)) and int(o["a3_ns"]) in set(a3["a3_ns"]),
            "mechanismus": mechanismus(si, a, b),
            "eingriff_IDS0": nk["IDS0"], "eingriff_IDS1": nk["IDS1"], "eingriff_IDS1_grund": nk["IDS1_grund"],
            "eingriff_wie_vorher": all(str(nk[v]) == str(o[v]) for v in ("IDS0", "IDS0_naiv", "IDS1", "IDS1_grund", "a3_id")),
            "V2_rueckblickend_bei_t_dec": v2, "V2_beleg": v2b})
    return zeilen


def kausal(r: ml.Run) -> list[dict]:
    sz = pd.read_csv(ML / "entscheidungen.csv", keep_default_na=False)
    sz = sz[(sz["condition"] == r.c) & (sz["run"] == r.run) & (sz["zelle"] == "oraclexdetektor")]
    t_eth = r.eth_roh["epoch_ns"].to_numpy(dtype="int64")
    t0 = int(t_eth.min())
    zeilen, cache = [], {}
    for s in sz.to_dict("records"):
        a, b = int(s["luecke_von_ns"]), int(s["luecke_bis_ns"])
        t_dec = int(s["t_dec_ns_nachher"])
        eth = r.eth_roh[(t_eth < a) | (t_eth >= b)]
        if (a, b) not in cache:
            cache[(a, b)], _, _, _ = rs.eth_befunde(eth, r.antworten)
        eb = cache[(a, b)]
        von, bis = t_dec - konfig.A3_PFAD_INAKTIV_NS, t_dec
        im = eb[(eb["t_a"] >= von) & (eb["t_b"] <= bis)]
        trifft = im[(im["t_a"] <= b) & (im["t_b"] >= a)]
        ec = eth[eth["epoch_ns"].to_numpy(dtype="int64") <= t_dec]
        if ec.empty:                         # bis t_dec kein einziges eth0-Paket uebrig
            ebc = pd.DataFrame(columns=["art", "t_a", "t_b", "strom", "detail"])
            st_c = rs.NICHT_PRUEFBAR
        else:
            ebc, _, _, _ = rs.eth_befunde(ec, np.array([], dtype="int64"))
            st_c = rs.fensterstatus(list(zip(ebc["t_a"], ebc["t_b"])), von, bis, (t0, t_dec))
        imc = ebc[(ebc["t_a"] >= von) & (ebc["t_b"] <= bis)]
        trifft_c = imc[(imc["t_a"] <= b) & (imc["t_b"] >= a)]
        zeilen.append({"condition": r.c, "run": r.run, "root_id": s["root_id"], "L_s": s["L_s"], "P": s["P"],
                       "luecke_in_W2": bool(a < bis and b > von), "luecke_endet_vor_t_dec": b <= t_dec,
                       "V2_rueckblickend": s["V2_ausgeduennt"], "V2_rueckblickend_arten": ";".join(sorted(set(im["art"]))),
                       "V2_rueckblickend_trifft_luecke": bool(len(trifft)), "V2_nur_P-c": bool(len(im)) and set(im["art"]) == {"P-c"},
                       "V2_kausal_passiv": st_c, "V2_kausal_arten": ";".join(sorted(set(imc["art"]))),
                       "V2_kausal_trifft_luecke": bool(len(trifft_c)),
                       "IDS1_nachher": s["IDS1_nachher"], "IDS1_grund_nachher": s["IDS1_grund_nachher"],
                       "a3_pfad_bei_t_dec": s["a3_pfad_nachher"], "eth0_still_bei_t_dec": s["eth0_still_nachher"]})
    return zeilen


def eingriffe(r: ml.Run) -> list[dict]:
    """A1, zweite Diagnose (nach dem Befund, dass SYN/FIN/RST allein nicht reichen): je Nebenwirkungszeile
    (i) dieselbe Luecke, aber alle Pakete der Verbindung des betroffenen Blocks bleiben erhalten -> stellt das
    die urspruengliche Entscheidung her, liegt die Ursache allein in dieser Verbindung;
    (ii) keine Luecke, nur die Pakete dieser Verbindung vor dem Block, die in der Luecke lagen, werden entfernt
    (der Anfang der Verbindung) -> reproduziert das die Entscheidung mit Luecke, reicht der Verlust des
    Verbindungsanfangs allein;
    (iii) keine Luecke, nur der SYN des Clients dieser Verbindung wird entfernt."""
    nb = pd.read_csv(ML / "nebenwirkungen.csv", keep_default_na=False)
    nb = nb[(nb["condition"] == r.c) & (nb["run"] == r.run)]
    if nb.empty:
        return []
    sz = pd.read_csv(ML / "entscheidungen.csv", keep_default_na=False)
    sz = sz[(sz["condition"] == r.c) & (sz["run"] == r.run)]
    e = r.eth_roh
    t = e["epoch_ns"].to_numpy(dtype="int64")
    fl = rs._flags(e["tcp_flags"])
    strom = e["tcp_stream"].to_numpy()
    an = ((e["tcp_srcport"] == konfig.PORT_A3) | (e["tcp_dstport"] == konfig.PORT_A3)).to_numpy()
    basis = r.entscheidungen(e, r.a3(e)).set_index(["zelle", "root_id"])
    cache: dict = {}

    def entscheidung(maske: np.ndarray, k: tuple) -> pd.Series:
        schl = maske.tobytes()
        if schl not in cache:
            eth = e[~maske]
            cache[schl] = r.entscheidungen(eth, r.a3(eth)).set_index(["zelle", "root_id"])
        return cache[schl].loc[k]

    zeilen = []
    for x in nb.to_dict("records"):
        s = sz[(sz["zelle"] == x["zelle"]) & (sz["root_id"] == x["ziel_root"]) & (sz["L_s"] == x["L_s"]) & (sz["P"] == x["P"])].iloc[0]
        a, b = int(s["luecke_von_ns"]), int(s["luecke_bis_ns"])
        k = (x["zelle"], x["andere_root"])
        o = basis.loc[k]
        weg = (t >= a) & (t < b)
        z = {"zelle": x["zelle"], "condition": r.c, "run": r.run, "ziel_root": x["ziel_root"], "L_s": x["L_s"], "P": x["P"], "andere_root": x["andere_root"],
             "vorher_IDS0": o["IDS0"], "vorher_IDS1": o["IDS1"], "nachher_IDS0": x["IDS0_nachher"], "nachher_IDS1": x["IDS1_nachher"]}
        si = strom_info(r, int(o["a3_ns"])) if str(o["a3_id"]) else {}
        if not si:
            zeilen.append({**z, "mechanismus": "kein_gepaarter_block_vorher"})
            continue
        ms = an & (strom == si["strom"])
        anfang = ms & weg & (t < si["t_block_von"])
        block_weg = bool((ms & weg & (t >= si["t_block_von"]) & (t <= si["t_block_bis"])).any())
        mech = ("eigener_block_in_luecke" if block_weg else "verbindungsanfang_in_luecke" if anfang.any()
                else "ende_der_verbindung_in_luecke" if (ms & weg).any() else "andere_verbindung")
        syn = ms & ((fl & 0x12) == 0x02) & (e["ip_src"] == konfig.CLIENT_IP).to_numpy()
        n1 = entscheidung(weg & ~ms, k)
        z |= {"mechanismus": mech, "syn_in_luecke": bool((syn & weg).any()), "pakete_verbindung_in_luecke": int((ms & weg).sum()),
              "davon_vor_dem_block": int(anfang.sum()),
              "i_verbindung_behalten_wie_vorher": all(str(n1[v]) == str(o[v]) for v in ("IDS0", "IDS0_naiv", "IDS1", "IDS1_grund", "a3_id"))}
        if mech == "verbindungsanfang_in_luecke":
            n2 = entscheidung(anfang, k)
            n3 = entscheidung(syn, k)
            z |= {"ii_nur_anfang_entfernt_wie_luecke": str(n2["IDS0"]) == str(x["IDS0_nachher"]) and str(n2["IDS1"]) == str(x["IDS1_nachher"]),
                  "iii_nur_syn_entfernt_wie_luecke": str(n3["IDS0"]) == str(x["IDS0_nachher"]) and str(n3["IDS1"]) == str(x["IDS1_nachher"])}
        zeilen.append(z)
    return zeilen


def teil(c: str, run: str) -> None:
    ml.ARB = ARB
    r = ml.Run(c, run)
    st = ml.selbsttest(r)
    pd.DataFrame([st]).to_csv(ARB / f"selbsttest_{c}_{run}.csv", index=False, lineterminator="\n")
    r.pk = rs.pakete_8444(r.eth_roh)
    basis_a3 = r.a3(r.eth_roh)
    basis = r.entscheidungen(r.eth_roh, basis_a3).set_index(["zelle", "root_id"])
    pd.DataFrame(nebenwirkungen(r, basis_a3, basis)).to_csv(ARB / f"nebenwirkungen_{c}_{run}.csv", index=False, lineterminator="\n")
    if c.startswith("E-"):
        pd.DataFrame(kausal(r)).to_csv(ARB / f"kausal_{c}_{run}.csv", index=False, lineterminator="\n")


VERGLEICH_RS = ["V1", "V2", "V3", "V4", "V4_beleg", "R1", "R1_zusatz", "U", "beobachtungsstatus", "anlass_enthaltung",
                "T1_IDS0", "T1_IDS0_naiv", "T1_IDS1", "T2_IDS0", "T2_IDS0_naiv", "T2_IDS1", "T3a_IDS1", "T3b_IDS1", "T3c_IDS1"]


def zeitstempel() -> None:
    """A4: Referenzstatus ohne die Zuordnung API -> Client-Antwort (< 1 us), also wie im ersten Lauf, gegen
    den heutigen Stand; dazu je geaenderter Entscheidung Block, Strom, Antwort und API-Zeit."""
    import ff2s_referenzstatus as frs
    from ids.eingaben import runs
    ziel = AUS / "zeitstempel"
    original = rs.Lauf._schluessel

    def laeufe() -> dict[str, list]:
        l_e0, _ = frs.laeufe_e0(runs())
        return {"E0": l_e0, "E7": [frs.lauf_e7()], "Pilot": [frs.lauf_pilot()]}

    neu = laeufe()
    rs.Lauf._schluessel = lambda self, t: rs.us(int(t))
    try:
        alt = laeufe()
    finally:
        rs.Lauf._schluessel = original
    diff, bloecke, zus = [], [], []
    for satz in neu:
        ent = pd.read_csv(frs.TABELLEN[satz], keep_default_na=False)
        a = pd.concat([rs.bewerte(ent, l) for l in alt[satz]], ignore_index=True).set_index(["zelle", "root_id"])
        n = pd.concat([rs.bewerte(ent, l) for l in neu[satz]], ignore_index=True).set_index(["zelle", "root_id"])
        heute = pd.read_csv(gm.FF2S / "empirisch" / f"referenzstatus_{satz.lower()}.csv", keep_default_na=False).set_index(["zelle", "root_id"])
        gleich_heute = all((n[s].astype(str) == heute.loc[n.index, s].astype(str)).all() for s in VERGLEICH_RS)
        je_lauf = {(l.condition, l.run): l for l in neu[satz]}
        for k in n.index:
            for s in VERGLEICH_RS:
                if str(a.loc[k, s]) != str(n.loc[k, s]):
                    diff.append({"satz": satz, "zelle": k[0], "root_id": k[1], "spalte": s, "ohne_zuordnung": a.loc[k, s], "mit_zuordnung": n.loc[k, s]})
            if str(a.loc[k, "V4"]) != str(n.loc[k, "V4"]) and str(n.loc[k, "a3_id"]):
                l = je_lauf[(n.loc[k, "condition"], n.loc[k, "run"])]
                a3 = int(n.loc[k, "a3_ns"])
                p = l.pk[(l.pk["t"] == a3) & (~l.pk["c2s"])]
                s_ = p["strom"].iloc[0] if len(p) else ""
                t_ant = l.antwort_je_strom.get(s_)
                api = l.api[l.api["event_id"] == n.loc[k, "meldung_event_id"]]
                t_api = int(api["t_ns"].iloc[0]) if len(api) else None
                bloecke.append({"satz": satz, "zelle": k[0], "root_id": k[1], "meldung": n.loc[k, "meldung_event_id"], "a3_ns": a3,
                                "strom": s_, "antwort_ns": t_ant, "api_ns": t_api,
                                "api_minus_antwort_ns": (t_api - t_ant) if t_api is not None and t_ant is not None else None,
                                "us_api": rs.us(t_api) if t_api else None, "us_antwort": rs.us(t_ant) if t_ant else None,
                                "antworten_innerhalb_1us": int(((l.antworten > t_api - 1000) & (l.antworten < t_api + 1000)).sum()) if t_api else None,
                                "naechste_andere_antwort_s": round(float(np.sort(np.abs(l.antworten - t_api))[1]) / NS, 3) if t_api else None,
                                "V4_ohne": a.loc[k, "V4"], "V4_mit": n.loc[k, "V4"], "T1_IDS0_ohne": a.loc[k, "T1_IDS0"], "T1_IDS0_mit": n.loc[k, "T1_IDS0"]})
        zus.append({"satz": satz, "entscheidungen": len(n), "geaenderte_entscheidungen": len({(d["zelle"], d["root_id"]) for d in diff if d["satz"] == satz}),
                    "geaenderte_werte": sum(d["satz"] == satz for d in diff), "neu_gleich_heutige_ausgabe": gleich_heute})
    gm.schreibe(ziel, "zeitstempel_unterschiede.csv", pd.DataFrame(diff))
    gm.schreibe(ziel, "zeitstempel_bloecke.csv", pd.DataFrame(bloecke))
    gm.schreibe(ziel, "zeitstempel_zusammenfassung.csv", pd.DataFrame(zus))


def ff2s_schnappschuss() -> dict[str, str]:
    return {str(p.relative_to(gm.FF2S)): gm.sha(p) for p in sorted(gm.FF2S.rglob("*")) if p.is_file() and AUS not in p.parents}


def nur_eingriffe() -> None:
    t0 = time.time()
    gm.pruefe_praeregistrierung()
    vorher, vorher_ff2s = gm.schnappschuss(), ff2s_schnappschuss()
    nb = pd.read_csv(ML / "nebenwirkungen.csv", keep_default_na=False)
    for c, run in sorted(set(zip(nb["condition"], nb["run"]))):
        print(f"   {c}/{run} ...", flush=True)
        p = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--eingriffe", f"{c}/{run}"], cwd=konfig.IDS_ROOT, capture_output=True, text=True)
        if p.returncode != 0:
            raise SystemExit(f"ABBRUCH {c}/{run}:\n{p.stdout[-2000:]}\n{p.stderr[-4000:]}")
    t = [pd.read_csv(f, keep_default_na=False) for f in sorted(ARB.glob("eingriffe_*.csv")) if f.stat().st_size > 2]
    gm.schreibe(AUS / "nebenwirkungen", "nebenwirkungen_eingriffe.csv", pd.concat(t, ignore_index=True))
    gm.pruefe_unveraendert(vorher)
    if ff2s_schnappschuss() != vorher_ff2s:
        raise SystemExit("ABBRUCH: Dateien unter ff2_staerkung ausserhalb von pruefung_a veraendert")
    gm.schreibe_manifest(AUS / "laeufe", {"skript": "scripts/ff2s_pruefung_a.py --nur-eingriffe", "art": "Diagnose (zweite Ursachenpruefung)",
                                          "laufzeit_s": round(time.time() - t0, 1)}, "manifest_eingriffe.json")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--teil", default=None)
    ap.add_argument("--eingriffe", default=None, help="nur die zweite Diagnose der Nebenwirkungen fuer einen Run")
    ap.add_argument("--nur-eingriffe", action="store_true")
    arg = ap.parse_args()
    if arg.teil:
        teil(*arg.teil.split("/"))
        return
    if arg.eingriffe:
        ml.ARB = ARB
        c, run = arg.eingriffe.split("/")
        r = ml.Run(c, run)
        r.pk = rs.pakete_8444(r.eth_roh)
        pd.DataFrame(eingriffe(r)).to_csv(ARB / f"eingriffe_{c}_{run}.csv", index=False, lineterminator="\n")
        return
    if arg.nur_eingriffe:
        nur_eingriffe()
        return
    t0 = time.time()
    sha_prae = gm.pruefe_praeregistrierung()
    vorher, vorher_ff2s = gm.schnappschuss(), ff2s_schnappschuss()
    ARB.mkdir(parents=True, exist_ok=True)
    zeitstempel()
    ml.ARB = ARB
    ml.kurzadressen()
    gleich_kurz = gm.sha(ARB / "kurzadressen.json") == gm.sha(ML / "arbeit" / "kurzadressen.json")
    st0 = pd.read_csv(ML / "selbsttest.csv")
    laeufe = list(zip(st0["condition"], st0["run"]))
    for c, run in laeufe:
        print(f"   {c}/{run} ...", flush=True)
        p = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--teil", f"{c}/{run}"], cwd=konfig.IDS_ROOT,
                           capture_output=True, text=True)
        if p.returncode != 0:
            raise SystemExit(f"ABBRUCH {c}/{run}:\n{p.stdout[-2000:]}\n{p.stderr[-4000:]}")

    def sammle(muster: str) -> pd.DataFrame:
        t = [pd.read_csv(f, keep_default_na=False) for f in sorted(ARB.glob(muster)) if f.stat().st_size > 2]
        return pd.concat(t, ignore_index=True) if t else pd.DataFrame()

    st = sammle("selbsttest_*.csv")
    gm.schreibe(AUS / "selbsttest_l0", "selbsttest.csv", st)
    gm.schreibe(AUS / "nebenwirkungen", "nebenwirkungen_rekonstruiert.csv", sammle("nebenwirkungen_*.csv"))
    gm.schreibe(AUS / "kausal", "v2_kausal_oraclexdetektor.csv", sammle("kausal_*.csv"))
    gm.pruefe_unveraendert(vorher)
    if ff2s_schnappschuss() != vorher_ff2s:
        raise SystemExit("ABBRUCH: Dateien unter ff2_staerkung ausserhalb von pruefung_a veraendert")
    gm.schreibe_manifest(AUS / "laeufe", {
        "skript": "scripts/ff2s_pruefung_a.py", "praeregistrierung_sha256": sha_prae, "art": "Diagnose (keine neue FF2-Groesse)",
        "kurzadressen_gleich_wie_phase2": gleich_kurz, "selbsttest_l0_bestanden": int(st["bestanden"].sum()), "runs": len(laeufe),
        "eingaben_sha256": {str(p.relative_to(gm.FF2S)): gm.sha(p) for p in (ML / "nebenwirkungen.csv", ML / "entscheidungen.csv",
                                                                             ML / "selbsttest.csv")},
        "geschuetzte_dateien_unveraendert": len(vorher), "ff2s_dateien_unveraendert": len(vorher_ff2s),
        "laufzeit_s": round(time.time() - t0, 1)})


if __name__ == "__main__":
    main()
