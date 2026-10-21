#!/usr/bin/env python3


##Wie zuverlässig ist unsere Beobachtung?
# Wie lange liegt der letzte Verbindungsaufbau zum lokalen API-Port 8444 zurück?
# Gab es ungewöhnlich viele Verbindungsaufbauten?
# Ist überhaupt noch Ethernet-Verkehr sichtbar?
# Fehlt Cloud-Verkehr auf Port 443?
# Gibt es Sprünge im sichtbaren Zigbee-Security-Counter eines Sensors?

##-->Aus diesen Informationen entsteht für einen bestimmten Zeitpunkt ein Zustand.

##-->Das Modul kann nicht beweisen, dass tatsächlich ein Abonnement abgelaufen ist. Es beobachtet zunächst nur 
# ein Verkehrsverhalten, das dazu passen kann.
# #Genau deshalb ist die später entdeckte Fehlauslösung bei legitimen Ereignisbursts wichtig
"""Passive Beobachtungsqualitaet je Zeitpunkt (Schicht S), kausal: at(t) nutzt
nur Pakete mit Zeit <= t.

Indikatoren (Spezifikation v1, Startwerte aus E0-Baselines, nicht nachgestellt):
    a3_pfad      'aktiv'          8444-SYN des Clients in den letzten 40 s
                 'fehlerschleife' >= 4 Aufbauten in den letzten 10 s (Verfall
                                  des Abonnements: Fehlerantworten im 1,33-s-Takt)
                 'inaktiv'        sonst (Client gestoppt oder Pfad tot)
    eth0_still   kein eth0-Paket in 30 s (Link/Capture tot)
    a2_luecke    kein 443-Paket in 30 s (NUR Kontext, nie Veto)
    a1_funk      'luecke', wenn beim Knoten des Roots in den letzten 60 s ein
                 Sprung des NWK-Security-Counters um > 1 zwischen aufeinander-
                 folgenden Datenframes beobachtet wurde (Beobachtungsverlust am
                 Funk, nur rueckblickend sichtbar); sonst 'ok'
Der Security-Counter steht nur in Datenframes (0x0001); Polls und ACKs tragen
ihn nicht. Zeitbasis: eth0 und Client-Log = Pi-Systemzeit; Zigbee = Sniffer-Uhr.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .konfig import (A1_FUNK_LUECKE_NS, A2_LUECKE_NS, A3_PFAD_INAKTIV_NS, CLIENT_IP, CONTROLLER_IP, ETH0_STILL_NS,
                     FEHLERSCHLEIFE_FENSTER_NS, FEHLERSCHLEIFE_MIN, KOORDINATOR, PORT_A2, PORT_A3)


def _flags(s: pd.Series) -> np.ndarray:
    return np.array([int(x, 16) if x else 0 for x in s], dtype=np.int64)


class Zustand:
    def __init__(self, eth: pd.DataFrame, zigbee: pd.DataFrame) -> None:
        t = eth["epoch_ns"].to_numpy(dtype="int64")
        fl = _flags(eth["tcp_flags"])
        syn = ((fl & 0x12) == 0x02) & (eth["tcp_dstport"] == PORT_A3).to_numpy() & (eth["ip_dst"] == CONTROLLER_IP).to_numpy() \
            & (eth["ip_src"] == CLIENT_IP).to_numpy()
        self.syn8444 = np.sort(t[syn])
        a2 = ((eth["tcp_srcport"] == PORT_A2) | (eth["tcp_dstport"] == PORT_A2)).to_numpy()
        self.t443 = np.sort(t[a2])
        self.t_eth = np.sort(t)
        # Zigbee: Counter-Spruenge je Knoten (Datenframes Knoten -> Koordinator, keine Wiederholung)
        d = zigbee[(zigbee["wpan_frame_type"] == "0x0001") & (zigbee["is_retransmission"] != "True")
                   & (zigbee["wpan_dst16"] == KOORDINATOR) & (zigbee["zbee_sec_counter"] != "")]
        self.luecken: dict[str, np.ndarray] = {}
        self.luecken_detail: list[dict] = []
        for knoten, g in d.groupby("wpan_src16"):
            g = g.sort_values("epoch_ns")
            c = g["zbee_sec_counter"].astype("int64").to_numpy()
            tt = g["epoch_ns"].to_numpy(dtype="int64")
            spr = np.flatnonzero(np.diff(c) > 1) + 1
            self.luecken[knoten] = tt[spr]
            for i in spr:
                self.luecken_detail.append({"knoten": knoten, "t_sichtbar_ns": int(tt[i]), "t_vorher_ns": int(tt[i - 1]),
                                            "counter_vorher": int(c[i - 1]), "counter_nachher": int(c[i]), "fehlend": int(c[i] - c[i - 1] - 1)})

    @staticmethod
    def _alter(arr: np.ndarray, t: int) -> int | None:
        i = np.searchsorted(arr, t, side="right")
        return None if i == 0 else int(t - arr[i - 1])

    def a3_pfad(self, t: int) -> str:
        n10 = int(np.searchsorted(self.syn8444, t, side="right") - np.searchsorted(self.syn8444, t - FEHLERSCHLEIFE_FENSTER_NS, side="right"))
        if n10 >= FEHLERSCHLEIFE_MIN:
            return "fehlerschleife"
        a = self._alter(self.syn8444, t)
        return "aktiv" if a is not None and a <= A3_PFAD_INAKTIV_NS else "inaktiv"

    def eth0_still(self, t: int) -> bool:
        a = self._alter(self.t_eth, t)
        return a is None or a > ETH0_STILL_NS

    def a2_luecke(self, t: int) -> bool:
        a = self._alter(self.t443, t)
        return a is None or a > A2_LUECKE_NS

    def a1_funk(self, t: int, knoten: str) -> str:
        arr = self.luecken.get(knoten)
        if arr is None or not len(arr):
            return "ok"
        a = self._alter(arr, t)
        return "luecke" if a is not None and a <= A1_FUNK_LUECKE_NS else "ok"

    def at(self, t: int, knoten: str) -> dict:
        return {"a3_pfad": self.a3_pfad(t), "eth0_still": self.eth0_still(t), "a2_luecke": self.a2_luecke(t),
                "a1_funk": self.a1_funk(t, knoten)}

    def _zeitanteil(self, zustand, von: int, bis: int, stuetzen: np.ndarray) -> float:
        """Sekunden im Fenster, in denen zustand(t) wahr ist; stueckweise konstant
        zwischen den Stuetzstellen (Paketzeiten und ihre Ablaufzeitpunkte)."""
        p = np.unique(np.concatenate([[von], stuetzen, [bis]]))
        p = p[(p >= von) & (p <= bis)]
        return float(sum((b - a) / 1e9 for a, b in zip(p[:-1], p[1:]) if zustand(int(a) + 1)))

    def fehlausloesung(self, von: int, bis: int) -> dict:
        """Kennzahlen der Indikatoren ueber ein Gueltigkeitsfenster (E0: Normalbetrieb).
        Zwei Sichten: (a) Lueckenmetriken zwischen aufeinanderfolgenden Paketen,
        (b) Zeitanteile des Indikatorzustands ueber die GESAMTE Fensterdauer, so
        wie at(t) ihn zu jedem Zeitpunkt liefern wuerde (einschliesslich der
        Startphase vor dem ersten Paket und gleitender 10-s-Fenster)."""
        s = self.syn8444[(self.syn8444 >= von) & (self.syn8444 <= bis)]
        g = np.diff(s) / 1e9 if len(s) > 1 else np.array([])
        bins = np.bincount(((s - von) // FEHLERSCHLEIFE_FENSTER_NS).astype(int)) if len(s) else np.array([0])
        e = self.t_eth[(self.t_eth >= von) & (self.t_eth <= bis)]
        ge = np.diff(e) / 1e9 if len(e) > 1 else np.array([])
        a2 = self.t443[(self.t443 >= von) & (self.t443 <= bis)]
        ga = np.diff(a2) / 1e9 if len(a2) > 1 else np.array([])
        # (b) Zeitanteile
        st = np.concatenate([self.syn8444, self.syn8444 + A3_PFAD_INAKTIV_NS, self.syn8444 + FEHLERSCHLEIFE_FENSTER_NS])
        start = von + A3_PFAD_INAKTIV_NS
        t_inaktiv = self._zeitanteil(lambda t: self.a3_pfad(t) == "inaktiv", von, bis, st)
        t_inaktiv_start = self._zeitanteil(lambda t: self.a3_pfad(t) == "inaktiv", von, min(start, bis), st)
        t_fs = self._zeitanteil(lambda t: self.a3_pfad(t) == "fehlerschleife", von, bis, st)
        t_eth = self._zeitanteil(self.eth0_still, von, bis, np.concatenate([self.t_eth, self.t_eth + ETH0_STILL_NS]))
        t_a2 = self._zeitanteil(self.a2_luecke, von, bis, np.concatenate([self.t443, self.t443 + A2_LUECKE_NS]))
        return {"syn8444": int(len(s)), "syn8444_luecke_max_s": round(float(g.max()), 2) if len(g) else np.nan,
                "a3_inaktiv_episoden": int((g > A3_PFAD_INAKTIV_NS / 1e9).sum()),
                "a3_inaktiv_zeit_s": round(float(g[g > A3_PFAD_INAKTIV_NS / 1e9].sum()), 1) if len(g) else 0.0,
                "fehlerschleife_fenster10s": int((bins >= FEHLERSCHLEIFE_MIN).sum()),
                "eth0_still_episoden": int((ge > ETH0_STILL_NS / 1e9).sum()), "eth0_luecke_max_s": round(float(ge.max()), 2) if len(ge) else np.nan,
                "a2_luecke_episoden": int((ga > A2_LUECKE_NS / 1e9).sum()), "a2_luecke_max_s": round(float(ga.max()), 2) if len(ga) else np.nan,
                "counter_spruenge": sum(int(((v >= von) & (v <= bis)).sum()) for v in self.luecken.values()),
                "zeit_a3_inaktiv_s": round(t_inaktiv, 1), "zeit_a3_inaktiv_startphase_s": round(t_inaktiv_start, 1),
                "zeit_a3_inaktiv_nach_startphase_s": round(t_inaktiv - t_inaktiv_start, 1),
                "zeit_fehlerschleife_s": round(t_fs, 1), "zeit_eth0_still_s": round(t_eth, 1), "zeit_a2_luecke_s": round(t_a2, 1)}
