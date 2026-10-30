#!/usr/bin/env python3
"""Halt-Probelauf (Nachtrag 1.1): explorative Auswertung, getrennt von allen Evaluationsdaten.

Aufruf aus 03_IDS/:
    python scripts/ff2s_haltprobe.py --trocken  [--roh DIR]     technischer Trockenlauf (A3-HALT-TROCKEN/run01)
    python scripts/ff2s_haltprobe.py --probe    [--roh DIR]     Probelauf mit Sensorereignissen (A3-HALT-PROBE/run01)
    python scripts/ff2s_haltprobe.py --selbsttest-pilot         Pipeline-Selbsttest an A3-PILOT run01
Rohdaten (vom Pi kopiert): 02_BL_events/dataset/attacks/<Bedingung>/run01/. Ausgaben nur unter
output/ff2_staerkung/real/<Bedingung>/run01/; Kernschritte schreiben in den lokalen Temp-Ordner.

Pfad wie pilot_e1.py (dieselben Funktionen: Extraktion, Aufbereitung, Zigbee-Referenz mit Profil zigbee_gt,
Client-Log) und Holdout-Pfad (U1, S, Z3, fold_bezug.wende_an mit dem Bezug aller Baselines, A1 finales
Artefakt LR mit B1_trigger, A3 finale Tabelle). Auswertung nach Nachtrag 1.1:
    primaer        IDS-Entscheidung nur mit eth0, Zigbee und Client-Log bis t_dec (Praefix; Schnitt bei Root + 4,6 s,
                   bei einem gepaarten Kandidaten mit spaeterem entscheidbar_ns erneut bei diesem)
    rueckblickend  Gesamtauswertung; Abweichungen mit dem Zeitpunkt, ab dem der Kandidat vollstaendig war
    Referenz       V1-V4, R1, U, T1-T3 (ids/referenzstatus.py) mit Marken halt/fortsetzung
    Zustellkette   je Funkmeldung: Funkanker, offene Abfrage, Daten der Zentrale, Kernel-ACK, Verbindungsende
                   (wer), Empfang im Client-Log; Nachlieferungen auch nach mehr als 60 s
    Kontrolle      Nutzlasten der Kontrollereignisse gegen die finale A3-Tabelle (Firmware)
    Technik        Prozesszustaende (Monitor), Verbindungszustaende, Gesundheit nach der Fortsetzung
    Go/No-Go       G1-G5 und Zweig nach Nachtrag 1.1, automatisch
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ids import e7, konfig  # noqa: E402
from ids import referenzstatus as rs  # noqa: E402
from ids.entscheider import entscheide  # noqa: E402
from ids.kennzahlen_v2 import begriffe  # noqa: E402
from ids.referenz import bewerte  # noqa: E402
from ids.zustand import Zustand  # noqa: E402
import ff2s_gemeinsam as gm  # noqa: E402
import ff2s_referenzstatus as frs  # noqa: E402
import pilot_e1 as pe  # noqa: E402  (dieselben Pipeline-Funktionen wie im Pilot)

kern, ae, eh, fb = pe.kern, pe.ae, pe.eh, pe.fb
NS = 1_000_000_000
NACHTRAG = gm.FF2S / "nachtrag_1_1.json"
NACHTRAG_SHA = gm.FF2S / "nachtrag_1_1.sha256"
ZELLEN = [("oracle", "oracle"), ("classifier_lr", "oracle"), ("oracle", "detektor"), ("classifier_lr", "detektor")]
LABEL_KLASSE = {"window_open": "window_open", "window_close": "window_close", "motion": "motion", "shock": "shock_standalone",
                "control_window_open": "window_open", "control_window_close": "window_close", "attack_window_open": "window_open",
                "attack_window_close": "window_close", "post_control_window_open": "window_open", "post_control_window_close": "window_close"}
ERWARTET = {"window_open": 1004, "window_close": 1006, "motion": 1037, "shock": 1060, "restore": 1054}


def pruefe_nachtrag() -> str:
    soll = NACHTRAG_SHA.read_text(encoding="utf-8").split()[0]
    ist = gm.sha(NACHTRAG)
    if ist != soll:
        raise SystemExit(f"ABBRUCH: nachtrag_1_1.json nach dem Einfrieren veraendert ({ist} != {soll})")
    return ist


# ----------------------------------------------------------------------------- Laden

class Probe:
    def __init__(self, bed: str, run: str, roh: Path, aus: Path, mit_zigbee: bool) -> None:
        self.bed, self.run, self.d, self.aus, self.mit_zigbee = bed, run, roh, aus, mit_zigbee
        self.arb = aus / "arbeit"
        self.arb.mkdir(parents=True, exist_ok=True)
        pe.BED, pe.RUN, pe.ARB = bed, run, self.arb
        if mit_zigbee:
            self.pe, self.pz, self.von, self.bis = pe.aufbereitet(roh)
        else:
            self.pe, self.pz, self.von, self.bis = self._nur_eth()
        self.eth = kern.lade_kanal(self.pe)
        self.zig = kern.lade_kanal(self.pz) if mit_zigbee else None
        self.labels = e7.lies_labels(roh)
        self.zeitlinie = e7.lies_zeitlinie(roh)
        self.zyk = e7.lies_clientlog(roh).assign(condition=bed, run=run)
        self.api = pe.api_aus_clientlog(roh)

    def _nur_eth(self):
        from decimal import Decimal
        pcap = self.d / f"{self.bed}_{self.run}_ETH0.pcap"
        ex = self.arb / "extracted" / f"{self.bed}_{self.run}_ETH0.csv"
        pe.extract_to_csv(pcap, ex, pe.ETH0_FIELDS, {"group": "attacks", "condition": self.bed, "run": self.run, "channel": "ETH0",
                                                     "source_file": pcap.name})
        z = pd.read_csv(ex, dtype=str, usecols=["frame_time_epoch"])["frame_time_epoch"].map(lambda s: int(Decimal(s) * NS))
        von, bis = int(z.min()), int(z.max())
        out = self.arb / "prepared" / f"{self.bed}_{self.run}_ETH0.csv"
        pe.aufbereiten(ex, out, (von, bis), False)
        return out, None, von, bis

    def marken(self) -> pd.DataFrame:
        """Zeitleiste -> Marken der Referenz (Nachtrag 1.1): client_halt = halt, client_continue = fortsetzung."""
        art = {"client_halt": "halt", "client_continue": "fortsetzung", "client_continue_notfall": "fortsetzung",
               "client_stop_completed": "stopp", "client_stop_requested": "stopp"}
        z = [(int(t), art[a]) for t, a in zip(self.zeitlinie.get("epoch_ns", []), self.zeitlinie.get("action", [])) if a in art]
        if self.bed == "A3-PILOT":      # Pilot: Stopp-Label und erster 8444-SYN danach (wie ff2s_referenzstatus)
            t_stop = int(self.labels.loc[self.labels["action"] == "client_stop_requested", "epoch_ns"].iloc[0])
            syn = self.eth[(self.eth["tcp_dstport"] == "8444") & self.eth["tcp_flags"].isin(["0x0002", "0x002"])]["epoch_ns"].astype("int64")
            z += [(t_stop, "stopp"), (int(syn[syn > t_stop].min()), "neustart")]
        p = e7.lies_prozesslog(self.d / konfig.E7_PROZESSLOG)
        if p["start_ns"] is not None:
            z.append((int(p["start_ns"]), "prozessstart"))
        if p["exit_ns"] is not None:
            z.append((int(p["exit_ns"]), "exit"))
        return pd.DataFrame({"t_ns": pd.Series([t for t, _ in z], dtype="int64"), "art": [a for _, a in z]}).sort_values("t_ns").reset_index(drop=True)


# ----------------------------------------------------------------------------- Pipeline (Holdout-Pfad wie pilot_e1.py)

class Pfad:
    def __init__(self, p: Probe) -> None:
        self.p = p
        kern_dir = Path(tempfile.gettempdir()) / "ff2s_kern" / f"haltprobe_{p.bed}_{p.run}"
        kern_dir.mkdir(parents=True, exist_ok=True)
        kern.setze_ausgabe(kern_dir, f"{p.bed}_")
        ae.BEOBACHTUNGEN_CSV = kern_dir / "beobachtungen.csv"
        self.anker, gaps = pe.zigbee_referenz(p.d, p.von, p.bis)
        gaps.to_csv(p.arb / "zigbee_counter_gaps.csv", index=False)
        p.api.to_csv(p.arb / "api_events.csv", index=False)
        ae.ZIGBEE_GAPS_CSV, ae.API_EVENTS_CSV, ae.EREIGNIS_ROHDATEN = p.arb / "zigbee_counter_gaps.csv", p.arb / "api_events.csv", p.d.parents[1]
        manifest = json.loads(eh.MANIFEST_JSON.read_text(encoding="utf-8"))
        self.artefakte = {(x["sicht"], x["variante"]): eh.ARTEFAKT_DIR / x["datei"] for x in manifest["artefakte"]}
        self.blockpause = json.loads(eh.BEZUG_JSON.read_text(encoding="utf-8"))["blockpause_s"][eh.DIENST_A3]
        tab = pd.read_csv(self.artefakte[("A3", "primary")])
        self.tabelle = dict(zip(tab["nutzlast_vom"].astype(int), tab["meldungsart"]))
        a = self._aufnahme(p.eth)
        rueck: dict[str, set[str]] = {}
        for kurz, euis in kern.lerne_kurzadressen(a.zigbee).items():
            rueck.setdefault(kurz, set()).update(euis)
        eh.still(lambda: kern.u1_zigbee_einordnen(a, rueck))
        self.zig_u1 = a.zigbee
        eh.still(lambda: (kern.u1_eth_einordnen(a), ae.s_stoerintervalle([a]), kern.z3_laengen([a])))
        eh.still(fb.wende_an, eh.BEZUG_JSON, [a])
        self.roots_c, self.roots_o = self._a1(a)
        self.a3_voll = self._a3_aus([a])
        self.kn_t = e7.knoten_adressen(p.zig, pd.concat([self.roots_c, self.roots_o])["root_ns"].astype("int64").tolist())

    def _aufnahme(self, eth: pd.DataFrame, zig: pd.DataFrame | None = None):
        return kern.Aufnahme(condition=self.p.bed, run=self.p.run, konfiguration=pe.KONFIG, rolle="ereignis", valid_from_ns=self.p.von,
                             valid_to_ns=self.p.bis, zigbee=(self.p.zig if zig is None else zig).copy(), eth=eth.copy())

    def _a1(self, a):
        k1 = eh.a1_strom([a], pe.merkmalsspalten())
        roots = k1[k1["r1_rolle"] == "root"].copy()
        roots["vorhersage"], _ = joblib.load(self.artefakte[("A1", "primary")]).sage(roots)["lr"]
        roots = pd.concat([roots, eh.ausgaenge_b(roots)], axis=1)
        je_frame = {int(x.anker_ns): x for x in self.anker.itertuples(index=False)}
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
        rc = e7.roots_aus_holdout(roots.assign(sicht="A1", variante="primary", modell="lr"), "lr")
        ro = e7.oracle_aus_anker(self.anker.assign(anker_ns=self.anker["anker_ns"].astype(str)))
        return rc, ro

    def _a3_aus(self, aufnahmen) -> pd.DataFrame:
        k3 = pe.kandidaten_der_aufnahmen(aufnahmen, self.blockpause).drop(columns="kandidat_id", errors="ignore")
        kern.BEZUG = None
        k3.insert(0, "kandidat_id", [f"{self.p.bed}_{self.p.run}_a3_{i:04d}" for i in range(1, len(k3) + 1)])
        k3["variante"] = "primary"
        k3["meldungsart"] = [self.tabelle.get(int(v), eh.UNKNOWN) for v in k3["nutzlast_vom"]]
        return e7.a3_aus_holdout(k3)

    def a3_praefix(self, t: int) -> pd.DataFrame:
        a = self._aufnahme(self.p.eth[self.p.eth["epoch_ns"].to_numpy(dtype="int64") <= t], self.zig_u1)
        eh.still(lambda: (kern.u1_eth_einordnen(a), ae.s_stoerintervalle([a]), kern.z3_laengen([a])))
        eh.still(fb.wende_an, eh.BEZUG_JSON, [a])
        k = self._a3_aus([a])
        ids = dict(zip(self.a3_voll["a3_ns"], self.a3_voll["a3_id"]))   # IDs der Gesamtauswertung
        return k.assign(a3_id=[ids.get(int(x), f"neu_{int(x)}") for x in k["a3_ns"]])

    def knoten(self, roots: pd.DataFrame, zig: pd.DataFrame) -> dict:
        return {rid: self.kn_t.get(int(t), "") for rid, t in zip(roots["root_id"], roots["root_ns"])}

    def entscheide_alle(self, eth, zig, a3_det, api) -> pd.DataFrame:
        zu = Zustand(eth, zig)
        a1q, a3q = {"oracle": self.roots_o, "classifier_lr": self.roots_c}, {"oracle": api, "detektor": a3_det}
        teile = []
        for a1n, a3n in ZELLEN:
            r = a1q[a1n]
            e = entscheide(r, a3q[a3n], zu, self.knoten(r, zig))
            e.insert(0, "zelle", f"{a1n}x{a3n}")
            teile.append(e)
        return pd.concat(teile, ignore_index=True)


def praefix(pf: Pfad) -> pd.DataFrame:
    """Primaere Entscheidungen: je Alert-Root nur Daten bis t_dec (Nachtrag 1.1)."""
    p = pf.p
    voll = pf.entscheide_alle(p.eth, p.zig, pf.a3_voll, p.api)
    t_eth, t_zig = p.eth["epoch_ns"].to_numpy(dtype="int64"), p.zig["epoch_ns"].to_numpy(dtype="int64")
    zeilen = []
    cache: dict[int, tuple] = {}
    for x in voll[voll["IDS0"] != "keine_entscheidung"].to_dict("records"):
        t = int(x["root_ns"]) + int(konfig.ENTSCHEIDUNG_NACH_NS)
        for _ in range(5):
            if t not in cache:
                eth, zig = p.eth[t_eth <= t], p.zig[t_zig <= t]
                api = p.api[p.api["a3_ns"] <= t]
                cache[t] = pf.entscheide_alle(eth, zig, pf.a3_praefix(t), api).set_index(["zelle", "root_id"])
            y = cache[t].loc[(x["zelle"], x["root_id"])]
            if str(y["a3_id"]) and int(y["t_dec_ns"]) > t:
                t = int(y["t_dec_ns"])          # gepaarter Kandidat erst spaeter entscheidbar: dort erneut schneiden
                continue
            break
        zeilen.append({**{k: x[k] for k in ("zelle", "condition", "run", "root_id", "root_ns", "a1_klasse", "a1_alert", "herkunft", "gt_typ",
                                               "gt_klasse", "gt_primaer_id", "knoten")},
                       **{k: y[k] for k in ("a3_id", "a3_ns", "a3_meldungsart", "a3_versatz_s", "t_dec_ns", "a3_pfad", "eth0_still", "a2_luecke",
                                            "a1_funk", "IDS0", "IDS0_naiv", "IDS1", "IDS1_grund", "klassenkonflikt", "e2_entfernt")},
                       "schnitt_ns": t})
    return pd.DataFrame(zeilen), voll


# ----------------------------------------------------------------------------- Beschreibung

def zustellkette(pf: Pfad, lauf: rs.Lauf, marken: pd.DataFrame) -> pd.DataFrame:
    pk = lauf.pk
    st = lauf.st.set_index("strom") if len(lauf.st) else pd.DataFrame()
    ende = pk[(pk["fl"] & 0x05) > 0].groupby("strom").agg(t=("t", "min"), c2s=("c2s", "first"))
    halt = marken[marken["art"] == "halt"]["t_ns"].tolist()
    weiter = marken[marken["art"] == "fortsetzung"]["t_ns"].tolist()

    def phase(t):
        if halt and weiter and halt[0] <= t < weiter[0]:
            return "halt"
        return "vor_halt" if halt and t < halt[0] else ("nach_fortsetzung" if weiter and t >= weiter[0] else "ohne_halt")

    zeilen = []
    for a in lauf.anker.sort_values("anker_ns").to_dict("records"):
        t0 = int(a["anker_ns"])
        offen = st.iloc[0:0]
        if len(st):
            nicht_beendet = np.array([(ende.loc[s, "t"] if s in ende.index else 10**20) > t0 for s in st.index], dtype=bool)
            offen = st[(st["t_erstes"] < t0).to_numpy() & nicht_beendet]
        z = {"event_id": a["event_id"], "meldungsart": a["meldungsart"], "ereignisart": a["ereignisart"], "anker_ns": t0, "phase": phase(t0),
             "abfrage_offen_beim_ereignis": bool(len(offen))}
        e = a.get("empfang_ns")
        e = None if e is None or pd.isna(e) else int(e)
        spaet = lauf.api[(lauf.api["event_id"] == "") & (lauf.api["service"] == a["service"]) & (lauf.api["meldungsart"] == a["meldungsart"])
                         & (lauf.api["t_ns"] > t0)]
        if e is None and len(spaet):                      # Nachlieferung jenseits der 60 s von Regel M: beschreibend
            e, z["zuordnung"] = int(spaet["t_ns"].min()), "naechste_unverknuepfte_gleicher_art"
        else:
            z["zuordnung"] = "regel_m" if e is not None else ""
        if e is not None:
            t_ant = next((int(t) for t in lauf.antworten if rs.us(int(t)) == lauf._schluessel(e)), None)
            s = next((s_ for s_, t_ in lauf.antwort_je_strom.items() if t_ == t_ant), None)
            g = pk[pk["strom"] == s] if s is not None else pk.iloc[0:0]
            t_blk, nutz = _traegerblock(pf, g, t_ant)
            ack = g[g["c2s"] & (g["len"] == 0) & (g["t"] > t_blk)] if t_blk is not None else g.iloc[0:0]
            z |= {"strom": s, "uebertragung_ns": t_blk, "nutzlast_s2c": nutz,
                  "a3_meldungsart": pf.tabelle.get(int(nutz), "unknown") if nutz is not None else "",
                  "kernel_ack_ns": int(ack["t"].min()) if len(ack) else None,
                  "verbindungsende_ns": int(ende.loc[s, "t"]) if s in ende.index else None,
                  "beendet_von": ("client" if bool(ende.loc[s, "c2s"]) else "zentrale") if s in ende.index else "",
                  "anwendung_ns": e}
            for k in ("uebertragung_ns", "kernel_ack_ns", "verbindungsende_ns", "anwendung_ns"):
                z[k.replace("_ns", "_nach_anker_s")] = round((z[k] - t0) / NS, 3) if z[k] is not None else np.nan
            z["nachlieferung_ueber_60s"] = bool(z["anwendung_nach_anker_s"] > 60)
        zeilen.append(z)
    return pd.DataFrame(zeilen)


def _traegerblock(pf: Pfad, g: pd.DataFrame, t_ant: int | None) -> tuple[int | None, int | None]:
    """Block der Zentrale, der die Antwort traegt: der A3-Kandidat dieses Stroms vor der Antwort; ohne Kandidat
    der letzte zusammenhaengende Datenblock (Luecken <= Blockpause) vor der Antwort."""
    if g.empty or t_ant is None:
        return None, None
    k = pf.a3_voll[pf.a3_voll["a3_ns"].isin(g["t"]) & (pf.a3_voll["a3_ns"] <= t_ant)]
    if len(k):
        x = k.sort_values("a3_ns").iloc[-1]
        return int(x["a3_ns"]), int(x["nutzlast"])
    d = g[(~g["c2s"]) & (g["len"] > 0) & (g["t"] <= t_ant)].sort_values("t")
    if d.empty:
        return None, None
    t = d["t"].to_numpy(dtype="int64")
    i = len(t) - 1
    while i > 0 and t[i] - t[i - 1] <= pf.blockpause * NS:
        i -= 1
    return int(t[i]), int(d["len"].to_numpy()[i:].sum())


def technik(p: Probe, marken: pd.DataFrame) -> dict:
    halt = marken[marken["art"] == "halt"]["t_ns"].tolist()
    weiter = marken[marken["art"] == "fortsetzung"]["t_ns"].tolist()
    z = {"halt_marke": bool(halt), "fortsetzung_marke": bool(weiter)}
    mon = p.d / "monitor.log"
    if mon.exists() and halt and weiter:
        ps, ss = [], []
        for zeile in mon.read_text(encoding="utf-8", errors="replace").splitlines():
            t = zeile.split()
            if len(t) >= 5 and t[1] == "PS":
                ps.append((float(t[0]) * NS, t[4]))
            elif len(t) >= 3 and t[1] == "SS":
                ss.append((float(t[0]) * NS, t[2]))
        im = [s for t, s in ps if halt[0] + 0.5 * NS < t < weiter[0] - 0.5 * NS]
        danach = [s for t, s in ps if weiter[0] + 0.5 * NS < t < weiter[0] + 10 * NS]
        z |= {"monitor_zeilen_im_halt": len(im), "im_halt_nicht_T": sum(not s.startswith("T") for s in im),
              "nach_fortsetzung_T": sum(s.startswith("T") for s in danach),
              "verbindungszustaende_im_halt": ";".join(sorted({s for t, s in ss if halt[0] < t < weiter[0]}))}
    z["fehlerantworten"] = int(p.zyk["fehlerantwort"].sum()) if len(p.zyk) else 0
    z["client_exit_unbeabsichtigt"] = bool((p.zeitlinie["action"] == "client_exit_unbeabsichtigt").any()) if len(p.zeitlinie) else False
    if weiter:
        nach = p.zyk[p.zyk["t_ns"] > weiter[0]]
        z["antworten_nach_fortsetzung"] = int(len(nach))
        z["erste_antwort_nach_fortsetzung_s"] = round((int(nach["t_ns"].min()) - weiter[0]) / NS, 3) if len(nach) else np.nan
    if halt:
        pk = rs.pakete_8444(p.eth)
        st = rs.stroeme(pk)
        offen = st[(st["t_erstes"] < halt[0]) & (st["t_letztes"] > halt[0])]
        z["verbindung_offen_beim_halt"] = bool(len(offen))
        if len(offen):
            s = offen.iloc[-1]["strom"]
            g = pk[pk["strom"] == s]
            e = g[(g["fl"] & 0x05) > 0]
            z["ende_der_haltverbindung_s_nach_halt"] = round((int(e["t"].min()) - halt[0]) / NS, 3) if len(e) else np.nan
            z["ende_der_haltverbindung_von"] = ("client" if bool(e.iloc[0]["c2s"]) else "zentrale") if len(e) else ""
            z["ende_vor_fortsetzung"] = bool(len(e) and weiter and int(e["t"].min()) < weiter[0])
    return z


def go_nogo(tech: dict, kontrolle: pd.DataFrame, kette: pd.DataFrame, labels_ok: bool) -> pd.DataFrame:
    e1 = kette[(kette["phase"] == "halt") & (kette["meldungsart"] == "motion")]
    e2 = kette[(kette["phase"] == "halt") & (kette["meldungsart"] == "shock") & (kette["ereignisart"] == "primaer")]
    halt_t = None
    g = {"G1_firmware": bool(len(kontrolle)) and bool(kontrolle["wie_tabelle"].all()),
         "G2_mechanik": tech.get("im_halt_nicht_T", 1) == 0 and tech.get("monitor_zeilen_im_halt", 0) > 0 and tech.get("nach_fortsetzung_T", 1) == 0
                        and tech.get("fehlerantworten", 1) == 0 and not tech.get("client_exit_unbeabsichtigt", True),
         "G3_transport": bool(len(e1)) and bool(e1.iloc[0]["abfrage_offen_beim_ereignis"]) and pd.notna(e1.iloc[0].get("uebertragung_nach_anker_s"))
                         and -0.5 <= float(e1.iloc[0]["uebertragung_nach_anker_s"]) <= 1.5 and pd.notna(e1.iloc[0].get("anwendung_ns"))
                         and int(e1.iloc[0]["anwendung_ns"]) > int(e1.iloc[0]["anker_ns"]) + 30 * NS,
         "G4_pufferung": bool(len(e2)) and not bool(e2.iloc[0]["abfrage_offen_beim_ereignis"]) and pd.notna(e2.iloc[0].get("anwendung_ns"))
                         and e2.iloc[0].get("zuordnung") == "regel_m",
         "G5_protokolle": labels_ok and tech.get("halt_marke", False) and tech.get("fortsetzung_marke", False) and bool(len(e1)) and bool(len(e2))}
    del halt_t
    # Zweige woertlich nach Nachtrag 1.1; nicht vorgesehene Kombinationen werden nicht still einem Zweig zugeschlagen
    if not g["G5_protokolle"]:
        zweig = "wiederholen"
    elif not g["G2_mechanik"] or (not g["G3_transport"] and not g["G4_pufferung"]):
        zweig = "NO_GO"
    elif all(g.values()):
        zweig = "GO"
    elif not g["G1_firmware"] and g["G3_transport"] and g["G4_pufferung"]:
        zweig = "eingeschraenkt_a"
    elif not g["G4_pufferung"] and g["G1_firmware"] and g["G3_transport"]:
        zweig = "eingeschraenkt_b"
    else:
        zweig = "nicht_geregelt"   # z. B. nur G3 verletzt: Entscheidung gesondert begruenden, nichts nachstellen
    return pd.DataFrame([{"kriterium": k, "erfuellt": v} for k, v in g.items()] + [{"kriterium": "zweig", "erfuellt": zweig}])


# ----------------------------------------------------------------------------- Ablauf

def auswerten(bed: str, run: str, roh: Path, aus: Path, modus: str) -> None:
    t0 = time.time()
    sha_prae, sha_nach = gm.pruefe_praeregistrierung(), pruefe_nachtrag()
    vorher = gm.schnappschuss()
    p = Probe(bed, run, roh, aus, mit_zigbee=(modus != "trocken"))
    marken = p.marken()
    man = {"skript": "scripts/ff2s_haltprobe.py", "modus": modus, "bedingung": bed, "run": run, "status": "explorativ, nie Evaluationsergebnis",
           "praeregistrierung_sha256": sha_prae, "nachtrag_1_1_sha256": sha_nach,
           "rohdaten_sha256": {q.name: gm.sha(q) for q in sorted(roh.iterdir()) if q.is_file()}}
    tech = technik(p, marken) if modus != "selbsttest" else {}
    gm.schreibe(aus, "marken.csv", marken)
    if modus == "trocken":
        gm.schreibe(aus, "technik.csv", pd.DataFrame([tech]))
        ok = tech.get("im_halt_nicht_T", 1) == 0 and tech.get("nach_fortsetzung_T", 1) == 0 and tech.get("fehlerantworten", 1) == 0 \
            and tech.get("antworten_nach_fortsetzung", 0) >= 2 and not tech.get("client_exit_unbeabsichtigt", True)
        man |= {"technik": {k: (v if not isinstance(v, float) or not np.isnan(v) else None) for k, v in tech.items()}, "trockenlauf_bestanden": bool(ok)}
    else:
        pf = Pfad(p)
        prim, voll = praefix(pf)
        prim = begriffe(bewerte(prim.assign(e2_entfernt=False), p.api, p.zyk)) if len(prim) else prim
        voll = begriffe(bewerte(voll, p.api, p.zyk))
        an = pf.anker
        anker = pd.DataFrame({"event_id": an["event_id"], "anker_ns": an["anker_ns"].astype("int64"), "service": an["service"],
                              "meldungsart": [rs.meldungsart(s, v) for s, v in zip(an["service"], an["state_value"])],
                              "primaer_event_id": np.where(an["primaer_event_id"] != "", an["primaer_event_id"], an["event_id"]),
                              "ereignisart": an["ereignisart"]})
        api = pd.DataFrame({"t_ns": p.api["a3_ns"].astype("int64"), "service": p.api["service"], "meldungsart": p.api["meldungsart"],
                            "geraet": "", "event_id": ""}).sort_values("t_ns", kind="stable").reset_index(drop=True)
        anker, api = frs._verknuepfe(anker, api, rs.verknuepfe_m(anker, api))
        lauf = rs.Lauf(bed, run, anker, api, e7.lies_clientlog(roh), marken, p.zig, p.eth)
        rs_prim = rs.bewerte(prim, lauf)
        rs_voll = rs.bewerte(voll, lauf)
        sp = ["IDS0", "IDS0_naiv", "IDS1", "IDS1_grund", "a3_id", "t_dec_ns"]
        v = voll[voll["IDS0"] != "keine_entscheidung"].set_index(["zelle", "root_id"])
        vergleich = []
        for x in prim.to_dict("records"):
            y = v.loc[(x["zelle"], x["root_id"])]
            gleich = all(str(x[k]) == str(y[k]) for k in sp)
            t_verf = None
            if str(y["a3_id"]) and not gleich:
                c = pf.a3_voll[pf.a3_voll["a3_id"] == y["a3_id"]].iloc[0]
                pk = lauf.pk
                s = pk[(pk["t"] == int(c["a3_ns"])) & (~pk["c2s"])]["strom"]
                te = lauf.fin_je_strom.get(s.iloc[0]) if len(s) else None
                ende = pk[(pk["strom"] == s.iloc[0]) & ((pk["fl"] & 0x05) > 0)]["t"].min() if len(s) else None
                t_verf = max(int(c["entscheidbar_ns"]), int(ende)) if ende is not None and not pd.isna(ende) else None
                del te
            vergleich.append({"zelle": x["zelle"], "root_id": x["root_id"], "gleich": gleich,
                              **{f"{k}_echtzeit": x[k] for k in sp}, **{f"{k}_rueckblickend": y[k] for k in sp},
                              "rueckblickend_vollstaendig_ab_s": round((t_verf - int(x["root_ns"])) / NS, 3) if t_verf else np.nan,
                              "einordnung": "gleich" if gleich else "rueckblickend anders, keine Echtzeitentscheidung"})
        kette = zustellkette(pf, lauf, marken)
        kontrolle = kette[kette["phase"].isin(["vor_halt", "ohne_halt"])].copy()
        kontrolle["grundnutzlast_erwartet"] = [ERWARTET.get(m, np.nan) for m in kontrolle["meldungsart"]]
        kontrolle["wie_tabelle"] = kontrolle.get("a3_meldungsart", pd.Series("", index=kontrolle.index)) == kontrolle["meldungsart"]
        lb = p.labels[p.labels["action"].isin(LABEL_KLASSE)]
        labels_ok = all(((anker["anker_ns"] - l).abs() <= 15 * NS).any() for l in lb["epoch_ns"])
        for name, df in (("entscheidungen_primaer_echtzeit.csv", prim), ("entscheidungen_rueckblickend.csv", voll),
                         ("vergleich_echtzeit_rueckblick.csv", pd.DataFrame(vergleich)), ("referenzstatus_primaer.csv", rs_prim),
                         ("referenzstatus_rueckblickend.csv", rs_voll), ("zustellkette.csv", kette), ("kontrollnutzlasten.csv", kontrolle),
                         ("anker.csv", pf.anker), ("a3_kandidaten.csv", pf.a3_voll)):
            gm.schreibe(aus, name, df)
        if modus == "selbsttest":
            soll_e = pd.read_csv(pe.AUS / "pilot_entscheidungen.csv", keep_default_na=False).set_index(["zelle", "root_id"])
            abw = sum(str(voll.set_index(["zelle", "root_id"]).loc[k, c]) != str(soll_e.loc[k, c]) for k in soll_e.index
                      for c in ("IDS0", "IDS0_naiv", "IDS1", "IDS1_grund", "a3_id", "t_dec_ns"))
            soll_k = pd.read_csv(pe.AUS / "pilot_a3_kandidaten.csv", keep_default_na=False)
            k_gleich = list(soll_k["a3_ns"].astype("int64")) == list(pf.a3_voll["a3_ns"]) and list(soll_k["nutzlast"]) == list(pf.a3_voll["nutzlast"])
            man["selbsttest_pilot"] = {"entscheidungswerte_abweichend": int(abw), "kandidaten_gleich": bool(k_gleich),
                                       "praefix_gleich_rueckblickend": int(sum(z["gleich"] for z in vergleich)), "praefix_entscheidungen": len(vergleich),
                                       "bestanden": bool(abw == 0 and k_gleich)}
        else:
            gm.schreibe(aus, "technik.csv", pd.DataFrame([tech]))
            gn = go_nogo(tech, kontrolle, kette, labels_ok)
            gm.schreibe(aus, "go_nogo.csv", gn)
            man["go_nogo"] = dict(zip(gn["kriterium"], gn["erfuellt"].astype(str)))
    gm.pruefe_unveraendert(vorher)
    man["geschuetzte_dateien_unveraendert"] = len(vorher)
    man["laufzeit_s"] = round(time.time() - t0, 1)
    gm.schreibe_manifest(aus, man)
    print(json.dumps({k: man[k] for k in man if k in ("trockenlauf_bestanden", "selbsttest_pilot", "go_nogo", "technik")}, indent=1, ensure_ascii=False, default=str))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--trocken", action="store_true")
    g.add_argument("--probe", action="store_true")
    g.add_argument("--selbsttest-pilot", action="store_true")
    ap.add_argument("--roh", default=None)
    ap.add_argument("--run", default="run01")
    a = ap.parse_args()
    if a.selbsttest_pilot:
        bed, roh, modus = "A3-PILOT", pe.AUS / "rohdaten" / "attacks" / "A3-PILOT" / a.run, "selbsttest"
        aus = gm.FF2S / "real" / "selbsttest_pilot" / a.run
    else:
        bed = "A3-HALT-TROCKEN" if a.trocken else "A3-HALT-PROBE"
        roh = Path(a.roh) if a.roh else konfig.DATASET_ROOT / "attacks" / bed / a.run
        modus = "trocken" if a.trocken else "probe"
        aus = gm.FF2S / "real" / bed / a.run
    if not roh.is_dir():
        raise SystemExit(f"ABBRUCH: Rohdatenordner fehlt: {roh}")
    if (aus / "manifest.json").exists():
        raise SystemExit(f"ABBRUCH: {aus} enthaelt schon eine Auswertung; nichts wird ueberschrieben.")
    auswerten(bed, a.run, roh, aus, modus)


if __name__ == "__main__":
    main()
