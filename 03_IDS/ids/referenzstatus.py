#!/usr/bin/env python3
"""FF2-Staerkung: Referenzstatus V1-V4, R1, Ursachenklasse U0-U5 und Zielgroessen T1-T3.

Umsetzung der Praeregistrierung 1.0 (output/ff2_staerkung/praeregistrierung.json, eingefroren
29.10.2026). Reine Bewertungsfunktionen: Sie werden nie von entscheider.py oder zustand.py
importiert, keine Regel, kein Fenster und keine Schwelle der Spezifikation v1 wird veraendert.
Alle Fenster stammen aus konfig.py (es gibt keinen neuen Zahlenwert).

LOKALISIERUNG   Jeder Beobachtungsbefund hat eine Klammer (t_a, t_b): die beiden mitgeschnittenen
                Pakete bzw. Rahmen, zwischen denen der Verlust liegt. Status je Fenster W:
                nachgewiesen (eine Klammer ganz in W), nicht_pruefbar (eine Klammer schneidet W,
                W nicht ganz in der Aufnahme, Kanal fehlt), sonst ohne_befund.
V1 Funk         Befunde am Knoten des Roots ueber alle Rahmen des Knotens, egal mit welchem Ziel:
                F-a Sprung des Sicherheitszaehlers > 1, F-b MAC-Sequenzsprung > 1 (mod 256),
                F-c API-Meldung desselben Geraets ohne Funkmeldung (Punktklammer). Fenster W1.
V2 eth0         je 8444-Strom ueber die ganze Lebensdauer: P-a Bytelucke, P-b fehlender SYN bzw.
                fehlendes Ende (nur, wenn ein frueherer bzw. spaeterer Strom existiert), P-c
                Client-Antwort im Aufnahmeintervall ohne zuordenbaren Strom. Fenster W2.
V3 Bereitschaft fuenf Regeln in fester Reihenfolge (Praeregistrierung); nur Information bis
                root - 0,5 s belegt Bereitschaft, spaetere Information stuft nur herab.
V4 Identitaet   Block -> Strom -> zugeordnete Antwort -> API-Meldungen -> Funkmeldungen (L);
                gleiche_meldung nur ohne FIN/RST des Clients vor dem Block. Nur fuer T1.
R1              meldungsbezogene Uebertragung: im_fenster | verspaetet | nicht_uebertragen |
                unbestimmt (Abdeckung des Client-Logs fuer [root - 0,5 s; root + 60 s]).
U, T1-T3        Entscheidungsbaum U0-U5, Anlass der Enthaltung, T1 Sachaussage, T2 sicherheits-
                orientierte Einordnung, T3a/b/c Entscheidungsgrund von IDS1.
Zeitvergleiche zwischen API-Meldungen und Client-Log auf Mikrosekunden (Aufloesung des Logs).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .konfig import (A1_FUNK_LUECKE_NS, A3_PFAD_INAKTIV_NS, CLIENT_IP, CLIENTLOG_VERFUEGBAR_NS, CONTROLLER_IP, FENSTER_NACH_NS,
                     FENSTER_VOR_NS, PORT_A3, ZUSTELL_NACHLAUF_NS)
from .zustand import _flags

NACHGEWIESEN, OHNE_BEFUND, NICHT_PRUEFBAR = "nachgewiesen", "ohne_befund", "nicht_pruefbar"
STOPPMARKEN = ("stopp", "exit", "halt")
NEUSTARTMARKEN = ("neustart", "fortsetzung")
FEHLER_T2 = ("fehlalarm_typ1", "fehlalarm_typ2", "uebersehen", "uebersehen_durch_enthaltung")


def us(t_ns: int) -> int:
    return int(round(int(t_ns) / 1000))


def meldungsart(service: str, state: str) -> str:
    """Abbildung wie eingaben.a3_oracle."""
    if service == "LatestMotion":
        return "motion"
    if service == "ShutterContact":
        return "window_open" if state == "OPEN" else "window_close"
    return "shock" if state == "VIBRATION_DETECTED" else "restore"


def fensterstatus(klammern: list[tuple[int, int]], von: int, bis: int, aufnahme: tuple[int, int] | None) -> str:
    if aufnahme is None:
        return NICHT_PRUEFBAR
    if any(von <= a and b <= bis for a, b in klammern):
        return NACHGEWIESEN
    if any(a < bis and b > von for a, b in klammern) or von < aufnahme[0] or bis > aufnahme[1]:
        return NICHT_PRUEFBAR
    return OHNE_BEFUND


# ----------------------------------------------------------------------------- V1 Funk

def funk_befunde(zig: pd.DataFrame) -> pd.DataFrame:
    """F-a und F-b je Knoten (wpan_src16), alle Ziele, ohne markierte Wiederholungen."""
    z = zig[(zig["wpan_src16"] != "") & (zig["is_retransmission"].astype(str) != "True")]
    zeilen = []
    for knoten, g in z.groupby("wpan_src16"):
        g = g.sort_values("epoch_ns")
        t = g["epoch_ns"].to_numpy(dtype="int64")
        for art, spalte in (("F-a", "zbee_sec_counter"), ("F-b", "wpan_seq_no")):
            m = (g[spalte] != "").to_numpy()
            if m.sum() < 2:
                continue
            w = pd.to_numeric(g[spalte][m]).to_numpy(dtype="int64")
            tt = t[m]
            d = np.diff(w) if art == "F-a" else np.mod(np.diff(w), 256)
            for i in np.flatnonzero(d > 1):
                zeilen.append({"knoten": knoten, "art": art, "t_a": int(tt[i]), "t_b": int(tt[i + 1]),
                               "detail": f"{int(w[i])}->{int(w[i + 1])} ({int(d[i]) - 1} fehlend)"})
            if art == "F-a":
                for i in np.flatnonzero(d < 0):
                    zeilen.append({"knoten": knoten, "art": "F-a_ruecksprung", "t_a": int(tt[i]), "t_b": int(tt[i + 1]),
                                   "detail": f"{int(w[i])}->{int(w[i + 1])} (kein Verlustbefund)"})
    return pd.DataFrame(zeilen, columns=["knoten", "art", "t_a", "t_b", "detail"])


def v1_status(root: int, t_dec: int, knoten: str, geraet: str, fb: pd.DataFrame, fc: pd.DataFrame,
              aufnahme: tuple[int, int] | None) -> tuple[str, str]:
    if not knoten:
        return NICHT_PRUEFBAR, "kein_knoten"
    k = fb[(fb["knoten"] == knoten) & fb["art"].isin(["F-a", "F-b"])]
    kl = list(zip(k["t_a"], k["t_b"]))
    arten = list(k["art"])
    if geraet and len(fc):
        c = fc[fc["geraet"] == geraet]
        kl += list(zip(c["t_a"], c["t_b"]))
        arten += ["F-c"] * len(c)
    von, bis = root - A1_FUNK_LUECKE_NS, t_dec
    st = fensterstatus(kl, von, bis, aufnahme)
    beleg = ";".join(sorted({a for (x, y), a in zip(kl, arten) if (von <= x and y <= bis) or (x < bis and y > von)}))
    return st, beleg


# ----------------------------------------------------------------------------- V2 eth0

def pakete_8444(eth: pd.DataFrame) -> pd.DataFrame:
    m = (((eth["ip_src"] == CLIENT_IP) & (eth["ip_dst"] == CONTROLLER_IP) & (eth["tcp_dstport"] == PORT_A3))
         | ((eth["ip_src"] == CONTROLLER_IP) & (eth["ip_dst"] == CLIENT_IP) & (eth["tcp_srcport"] == PORT_A3)))
    e = eth[m]
    return pd.DataFrame({"t": e["epoch_ns"].to_numpy(dtype="int64"), "strom": e["tcp_stream"].to_numpy(),
                         "c2s": (e["ip_src"] == CLIENT_IP).to_numpy(), "fl": _flags(e["tcp_flags"]),
                         "seq": pd.to_numeric(e["tcp_seq"], errors="coerce").to_numpy(),
                         "len": pd.to_numeric(e["tcp_len"], errors="coerce").fillna(0).astype("int64").to_numpy()}
                        ).sort_values("t", kind="stable").reset_index(drop=True)


def _bytelucken(g: pd.DataFrame) -> list[tuple[int, int, str]]:
    """P-a einer Richtung: nicht belegte Bereiche unterhalb des hoechsten seq, mit Klammer."""
    g = g[~np.isnan(g["seq"].to_numpy())]
    if g.empty:
        return []
    s = g["seq"].to_numpy(dtype="int64")
    e = s + g["len"].to_numpy() + ((g["fl"].to_numpy() & 0x02) > 0) + ((g["fl"].to_numpy() & 0x01) > 0)
    t = g["t"].to_numpy(dtype="int64")
    iv = sorted(zip(s, e))
    luecken, ende = [], iv[0][0]
    for a, b in iv:
        if a > ende:
            luecken.append((ende, a))
        ende = max(ende, b)
    if s.max() > ende:
        luecken.append((ende, int(s.max())))
    aus = []
    for x, y in luecken:
        vor = t[(s <= x - 1) & (e > x - 1)]
        nach = t[s >= y]
        ta = int(vor.min()) if len(vor) else int(t.min())
        tb = int(nach.min()) if len(nach) else int(t.max())
        aus.append((min(ta, tb), max(ta, tb), f"bytes {x}..{y}"))
    return aus


def stroeme(pk: pd.DataFrame) -> pd.DataFrame:
    zeilen = []
    for s, g in pk.groupby("strom", sort=False):
        c, sc = g[g["c2s"]], g[~g["c2s"]]
        ende = g[(g["fl"] & 0x05) > 0]
        fin_client = c[(c["fl"] & 0x05) > 0]
        daten = sc[sc["len"] > 0]
        zeilen.append({"strom": s, "t_erstes": int(g["t"].min()), "t_letztes": int(g["t"].max()),
                       "syn_client": bool(((c["fl"] & 0x02) > 0).any()), "ende_sichtbar": bool(len(ende)),
                       "t_fin_client": int(fin_client["t"].min()) if len(fin_client) else None,
                       "t_daten_s2c_letzt": int(daten["t"].max()) if len(daten) else None, "pakete": int(len(g))})
    spalten = ["strom", "t_erstes", "t_letztes", "syn_client", "ende_sichtbar", "t_fin_client", "t_daten_s2c_letzt", "pakete"]
    return pd.DataFrame(zeilen, columns=spalten).sort_values("t_erstes").reset_index(drop=True)   # leer: keine 8444-Pakete


def zuordnung_antworten(antworten: np.ndarray, pk: pd.DataFrame) -> dict[int, object]:
    """Antwortindex -> Strom: noch freier Strom mit dem spaetesten Controller->Client-Datenpaket in
    (Antwort i-1; Antwort i]. Kein Toleranzparameter."""
    d = pk[(~pk["c2s"]) & (pk["len"] > 0)]
    dt, ds = d["t"].to_numpy(dtype="int64"), d["strom"].to_numpy()
    frei, aus = set(pk["strom"].unique()), {}
    vorher = np.iinfo(np.int64).min
    for i, t in enumerate(antworten):
        lo, hi = np.searchsorted(dt, vorher, side="right"), np.searchsorted(dt, t, side="right")
        for j in range(hi - 1, lo - 1, -1):
            if ds[j] in frei:
                aus[i] = ds[j]
                frei.discard(ds[j])
                break
        vorher = t
    return aus


def eth_befunde(eth: pd.DataFrame, antworten: np.ndarray) -> tuple[pd.DataFrame, pd.DataFrame, dict[int, object], pd.DataFrame]:
    """P-a, P-b, P-c eines Runs. Rueckgabe: Befunde, Stromtabelle, Zuordnung Antwort -> Strom, 8444-Pakete."""
    pk = pakete_8444(eth)
    st = stroeme(pk)
    t_alle = np.sort(eth["epoch_ns"].to_numpy(dtype="int64"))
    t0, t1 = int(t_alle[0]), int(t_alle[-1])
    zeilen = []
    for (s, c2s), g in pk.groupby(["strom", "c2s"], sort=False):
        for a, b, det in _bytelucken(g):
            zeilen.append({"art": "P-a", "t_a": a, "t_b": b, "strom": s, "detail": ("c2s " if c2s else "s2c ") + det})
    erster = st["t_erstes"].min() if len(st) else None
    for x in st.itertuples(index=False):
        if not x.syn_client and x.t_erstes > erster:
            i = np.searchsorted(t_alle, x.t_erstes, side="left")
            zeilen.append({"art": "P-b_anfang", "t_a": int(t_alle[i - 1]) if i > 0 else t0, "t_b": x.t_erstes, "strom": x.strom,
                           "detail": "ohne SYN des Clients"})
        if not x.ende_sichtbar and (st["t_erstes"] > x.t_letztes).any():
            i = np.searchsorted(t_alle, x.t_letztes, side="right")
            zeilen.append({"art": "P-b_ende", "t_a": x.t_letztes, "t_b": int(t_alle[i]) if i < len(t_alle) else t1, "strom": x.strom,
                           "detail": "ohne FIN/RST, spaeterer Strom vorhanden"})
    zu = zuordnung_antworten(antworten, pk)
    for i, t in enumerate(antworten):
        if t0 <= t <= t1 and i not in zu:
            zeilen.append({"art": "P-c", "t_a": int(antworten[i - 1]) if i > 0 else t0, "t_b": int(t), "strom": "",
                           "detail": "Antwort ohne zuordenbaren Strom"})
    return pd.DataFrame(zeilen, columns=["art", "t_a", "t_b", "strom", "detail"]), st, zu, pk


def v2_status(t_dec: int, eb: pd.DataFrame, aufnahme: tuple[int, int] | None, clientlog: bool) -> tuple[str, str]:
    von, bis = t_dec - A3_PFAD_INAKTIV_NS, t_dec
    kl = list(zip(eb["t_a"], eb["t_b"]))
    st = fensterstatus(kl, von, bis, aufnahme)
    if st == OHNE_BEFUND and not clientlog:
        st = NICHT_PRUEFBAR
    beleg = ";".join(sorted({a for a, x, y in zip(eb["art"], eb["t_a"], eb["t_b"]) if x < bis and y > von}))
    return st, beleg


# ----------------------------------------------------------------------------- V3 Bereitschaft

def _letzte_stoppmarke_ohne_bereitschaft(bis: int, zyk: pd.DataFrame, marken: pd.DataFrame) -> int | None:
    """Letzte Stopp-/Halt-/Exit-Marke < bis, nach der der Client bis 'bis' nicht wieder bereit war
    (erste fehlerfreie Antwort nach einer Neustart-/Fortsetzungsmarke)."""
    s = marken[marken["art"].isin(STOPPMARKEN) & (marken["t_ns"] < bis)]
    if s.empty:
        return None
    m = int(s["t_ns"].max())
    n = marken[marken["art"].isin(NEUSTARTMARKEN) & (marken["t_ns"] > m) & (marken["t_ns"] < bis)]
    if n.empty:
        return m
    r = int(n["t_ns"].min())
    ok = zyk[(zyk["t_ns"] > r) & (zyk["t_ns"] < bis) & (~zyk["fehlerantwort"])]
    return None if len(ok) else m


def v3_status(root: int, zyk: pd.DataFrame | None, marken: pd.DataFrame, eth_ende: int | None) -> tuple[str, str]:
    if zyk is None or zyk.empty:
        return "unbestimmt", "R1_kein_clientlog"
    t = zyk["t_ns"].to_numpy(dtype="int64")
    fe = zyk["fehlerantwort"].to_numpy(dtype=bool)
    if _letzte_stoppmarke_ohne_bereitschaft(root, zyk, marken) is not None:
        return "nicht_bereit", "R2_stoppmarke"
    if fe[(t >= root - CLIENTLOG_VERFUEGBAR_NS) & (t <= root + FENSTER_NACH_NS)].any():
        return "nicht_bereit", "R2_fehlerantwort"
    w3 = (t >= root - CLIENTLOG_VERFUEGBAR_NS) & (t <= root - FENSTER_VOR_NS)
    if (w3 & ~fe).any():
        if ((marken["t_ns"] >= root - FENSTER_VOR_NS) & (marken["t_ns"] <= root + FENSTER_NACH_NS)).any():
            return "unbestimmt", "R3a_wechsel"
        if eth_ende is not None and eth_ende > root + CLIENTLOG_VERFUEGBAR_NS \
                and not ((t > root) & (t <= root + CLIENTLOG_VERFUEGBAR_NS)).any():
            return "unbestimmt", "R3b_luecke_danach"
        return "bereit", "R3"
    start = marken[marken["art"] == "prozessstart"]["t_ns"]
    if not w3.any() and ((t <= root - CLIENTLOG_VERFUEGBAR_NS).any() or (start <= root - CLIENTLOG_VERFUEGBAR_NS).any()):
        return "nicht_bereit", "R4_keine_antwort"
    return "unbestimmt", "R5"


def pfad_t3a(t_dec: int, zyk: pd.DataFrame | None, marken: pd.DataFrame) -> str:
    """T3a fuer IDS1-Gruende pfad:inaktiv / pfad:fehlerschleife (Fenster W2 wie der Indikator)."""
    if zyk is None or zyk.empty:
        return NICHT_PRUEFBAR
    von, bis = t_dec - A3_PFAD_INAKTIV_NS, t_dec
    t = zyk["t_ns"].to_numpy(dtype="int64")
    fe = zyk["fehlerantwort"].to_numpy(dtype=bool)
    w = (t >= von) & (t <= bis)
    marke_in_w2 = (marken["art"].isin(STOPPMARKEN) & (marken["t_ns"] >= von) & (marken["t_ns"] <= bis)).any()
    if marke_in_w2 or _letzte_stoppmarke_ohne_bereitschaft(bis, zyk, marken) is not None or fe[w].any():
        return "zutreffend"
    start = marken[marken["art"] == "prozessstart"]["t_ns"]
    if not w.any() and ((t < von).any() or (start < von).any()):
        return "zutreffend"
    if (w & ~fe).any():
        return "nicht_zutreffend"
    return NICHT_PRUEFBAR


# ----------------------------------------------------------------------------- R1, Abdeckung

def abdeckung(zyk: pd.DataFrame | None, marken: pd.DataFrame) -> list[tuple[int, int]]:
    """(a) zwischen aufeinanderfolgenden Antworten derselben Log-Datei ohne Stopp-, Exit- oder
    Neustartmarke dazwischen (Halt unterbricht nicht); (b) Stopp-/Exit-Marke bis Neustartmarke."""
    iv = []
    brechen = marken[marken["art"].isin(("stopp", "exit", "neustart"))]["t_ns"].to_numpy(dtype="int64")
    if zyk is not None and len(zyk):
        for _, g in zyk.groupby("datei"):
            t = np.sort(g["t_ns"].to_numpy(dtype="int64"))
            for a, b in zip(t[:-1], t[1:]):
                if not ((brechen > a) & (brechen < b)).any():
                    iv.append((int(a), int(b)))
    for m in marken[marken["art"].isin(("stopp", "exit"))]["t_ns"]:
        n = marken[(marken["art"] == "neustart") & (marken["t_ns"] > m)]["t_ns"]
        iv.append((int(m), int(n.min()) if len(n) else np.iinfo(np.int64).max))
    iv.sort()
    zus = []
    for a, b in iv:
        if zus and a <= zus[-1][1]:
            zus[-1] = (zus[-1][0], max(zus[-1][1], b))
        else:
            zus.append((a, b))
    return zus


def abgedeckt(von: int, bis: int, iv: list[tuple[int, int]]) -> bool:
    return any(a <= von and bis <= b for a, b in iv)


# ----------------------------------------------------------------------------- Lauf-Kontext

@dataclass
class Lauf:
    """Alle Referenzen eines Runs. anker: event_id, anker_ns, service, meldungsart, primaer_event_id,
    empfang_ns (ueber L verknuepfte API-Meldung oder <NA>). api: t_ns, service, meldungsart, geraet,
    event_id (verknuepfte Funkmeldung oder ''). marken: t_ns, art."""
    condition: str
    run: str
    anker: pd.DataFrame
    api: pd.DataFrame
    zyk: pd.DataFrame | None
    marken: pd.DataFrame
    zig: pd.DataFrame | None
    eth: pd.DataFrame | None
    fc: pd.DataFrame = field(default_factory=lambda: pd.DataFrame(columns=["geraet", "t_a", "t_b", "detail"]))

    def __post_init__(self) -> None:
        self.marken = self.marken.sort_values("t_ns").reset_index(drop=True) if len(self.marken) else \
            pd.DataFrame({"t_ns": pd.Series(dtype="int64"), "art": pd.Series(dtype=str)})
        self.antworten = np.sort(self.zyk["t_ns"].to_numpy(dtype="int64")) if self.zyk is not None and len(self.zyk) else np.array([], dtype="int64")
        self.fehler_je_antwort = dict(zip(self.zyk["t_ns"].astype("int64"), self.zyk["fehlerantwort"])) if self.zyk is not None and len(self.zyk) else {}
        self.zig_aufnahme = (int(self.zig["epoch_ns"].min()), int(self.zig["epoch_ns"].max())) if self.zig is not None and len(self.zig) else None
        self.fb = funk_befunde(self.zig) if self.zig is not None else funk_befunde(pd.DataFrame(columns=["wpan_src16", "is_retransmission", "epoch_ns", "zbee_sec_counter", "wpan_seq_no"]))
        if self.eth is not None and len(self.eth):
            self.eth_aufnahme = (int(self.eth["epoch_ns"].min()), int(self.eth["epoch_ns"].max()))
            self.eb, self.st, self.zu, self.pk = eth_befunde(self.eth, self.antworten)
        else:
            self.eth_aufnahme, self.eb, self.st, self.zu, self.pk = None, pd.DataFrame(columns=["art", "t_a", "t_b", "strom", "detail"]), \
                pd.DataFrame(), {}, pd.DataFrame(columns=["t", "strom", "c2s", "fl", "seq", "len"])
        self.antwort_je_strom = {s: int(self.antworten[i]) for i, s in self.zu.items()}
        self.fin_je_strom = dict(zip(self.st["strom"], self.st["t_fin_client"])) if len(self.st) else {}
        self.abdeckung = abdeckung(self.zyk, self.marken)
        self.anker_je_ns: dict[int, list[dict]] = {}
        for t, r in zip(self.anker["anker_ns"], self.anker.to_dict("records")):
            self.anker_je_ns.setdefault(int(t), []).append(r)
        self.meldungen_je_us: dict[int, list[dict]] = {}
        for r in self.api.to_dict("records"):
            self.meldungen_je_us.setdefault(self._schluessel(int(r["t_ns"])), []).append(r)
        self.primaer = dict(zip(self.anker["event_id"], self.anker["primaer_event_id"]))

    def _schluessel(self, t: int) -> int:
        """Antwortzeit in Mikrosekunden. api_events.csv und das Client-Log stellen denselben Gleitkomma-
        Zeitstempel verschieden dar (Abweichung < 1 us, z. B. ...807500 gegenueber ...807360 ns); eine
        Zeit wird deshalb der Client-Antwort zugeordnet, die weniger als 1 us entfernt liegt."""
        i = np.searchsorted(self.antworten, t)
        for j in (i - 1, i):
            if 0 <= j < len(self.antworten) and abs(int(self.antworten[j]) - t) < 1000:
                return us(int(self.antworten[j]))
        return us(t)

    # --- Bausteine
    def eigene_meldung(self, root: int, root_id: str = "", gt_typ: str = "", gt_primaer_id: str = "") -> tuple[dict | None, bool]:
        """Funkmeldung am Rahmen des Roots. Tragen mehrere Meldungen denselben Rahmen (E0: E-W-B run04, Schliessen
        und induzierte Erschuetterung), entscheidet die Referenz der Entscheidung: Oracle-Root = event_id, Ziel-Root
        = gt_primaer_id, Folgemeldung = passende ereignisart (Berichtigung 2, 29.10.2026). Rueckgabe: (Meldung, mehrdeutig)."""
        k = self.anker_je_ns.get(int(root), [])
        if len(k) <= 1:
            return (k[0] if k else None), False
        for bed in (lambda r: r["event_id"] == root_id,
                    lambda r: gt_typ.startswith("ziel") and r["event_id"] == gt_primaer_id,
                    lambda r: gt_typ.startswith("folge_") and r.get("ereignisart", "") == gt_typ):
            t = [r for r in k if bed(r)]
            if len(t) == 1:
                return t[0], True
        return k[0], True

    def geraet(self, m: dict | None) -> str:
        if m is None:
            return ""
        a = self.api[self.api["event_id"] == m["event_id"]]
        if len(a):
            return str(a["geraet"].iloc[0])
        g = self.api[self.api["service"] == m["service"]]["geraet"].unique()
        return str(g[0]) if len(g) == 1 else ""

    def meldungen_der_antwort(self, t_antwort: int) -> list[dict]:
        return self.meldungen_je_us.get(self._schluessel(int(t_antwort)), [])

    def _v4_aus_meldungen(self, m: dict | None, liste: list[dict]) -> str:
        if m is None:
            return "andere_oder_keine_referenzmeldung"
        ids = {x["event_id"] for x in liste if x["event_id"]}
        if m["event_id"] in ids:
            return "gleiche_meldung"
        p = self.primaer.get(m["event_id"], "")
        if p and any(self.primaer.get(i, "") == p for i in ids):
            return "gleiche_handlung_andere_meldung"
        return "andere_oder_keine_referenzmeldung"

    def v4_block(self, m: dict | None, a3_ns: int) -> tuple[str, str]:
        """Detektorzellen: Block (a3_ns) -> Strom -> Antwort -> Meldungen."""
        if self.zyk is None or not len(self.antworten):
            return NICHT_PRUEFBAR, "kein_clientlog"
        p = self.pk[(self.pk["t"] == int(a3_ns)) & (~self.pk["c2s"])]
        if p.empty:
            return NICHT_PRUEFBAR, "kein_strom"
        s = p["strom"].iloc[0]
        fin = self.fin_je_strom.get(s)
        nach_fin = fin is not None and not pd.isna(fin) and int(fin) < int(a3_ns)
        if nach_fin:
            return "andere_oder_keine_referenzmeldung", "in_beendete_verbindung"
        t = self.antwort_je_strom.get(s)
        if t is None:
            return NICHT_PRUEFBAR, "keine_zugeordnete_antwort"
        return self._v4_aus_meldungen(m, self.meldungen_der_antwort(t)), f"antwort_{(t - int(a3_ns)) / 1e9:+.3f}s"

    def v4_oracle(self, m: dict | None, a3_ns: int) -> tuple[str, str]:
        liste = self.meldungen_der_antwort(int(a3_ns))
        if not liste:
            return NICHT_PRUEFBAR, "keine_meldung_zur_zeit"
        return self._v4_aus_meldungen(m, liste), "anwendungsempfang"

    def transportbeleg(self, m: dict, root: int) -> bool:
        """Ein Strom mit Controller->Client-Daten im Paarungsfenster, dessen zugeordnete Antwort diese
        Meldung enthaelt, ohne FIN/RST des Clients vor den Daten (zellenunabhaengig)."""
        if self.pk.empty:
            return False
        d = self.pk[(~self.pk["c2s"]) & (self.pk["len"] > 0) & (self.pk["t"] >= root - FENSTER_VOR_NS) & (self.pk["t"] <= root + FENSTER_NACH_NS)]
        for s, g in d.groupby("strom"):
            fin = self.fin_je_strom.get(s)
            if fin is not None and not pd.isna(fin) and int(fin) < int(g["t"].min()):
                continue
            t = self.antwort_je_strom.get(s)
            if t is not None and self._v4_aus_meldungen(m, self.meldungen_der_antwort(t)) == "gleiche_meldung":
                return True
        return False

    def r1(self, root: int, m: dict | None) -> tuple[str, str, int | None]:
        """(Wert, Zusatz, Empfangszeit)."""
        if m is None:
            return "nicht_uebertragen", "keine_meldung_zu_erwarten", None
        e = m.get("empfang_ns")
        e = None if e is None or pd.isna(e) else int(e)
        im = e is not None and root - FENSTER_VOR_NS <= e <= root + FENSTER_NACH_NS
        zus = []
        if self.transportbeleg(m, root):
            return "im_fenster", "" if im else "transportbeleg", e
        if im:
            return "im_fenster", "", e
        if e is not None and root + FENSTER_NACH_NS < e <= root + ZUSTELL_NACHLAUF_NS:
            return "verspaetet", "", e
        von, bis = root - FENSTER_VOR_NS, root + ZUSTELL_NACHLAUF_NS
        a = self.antworten[(self.antworten >= von) & (self.antworten <= bis)]
        if len(a) and all(bool(self.fehler_je_antwort.get(int(x), False)) for x in a):
            zus.append("nicht_gesendet")
        if not self.pk.empty:
            d = self.pk[(~self.pk["c2s"]) & (self.pk["len"] > 0) & (self.pk["t"] >= von) & (self.pk["t"] <= bis)]
            if any((self.fin_je_strom.get(s) is not None and not pd.isna(self.fin_je_strom.get(s))
                    and int(self.fin_je_strom[s]) < int(g["t"].min())) for s, g in d.groupby("strom")):
                zus.append("in_beendete_verbindung_gesendet")
        spaet = self.api[(self.api["event_id"] == "") & (self.api["service"] == m["service"]) & (self.api["meldungsart"] == m["meldungsart"])
                         & (self.api["t_ns"] > bis)]
        if len(spaet):
            zus.append(f"moegliche_nachlieferung_nach_{(int(spaet['t_ns'].min()) - root) / 1e9:.1f}s")
        if abgedeckt(von, bis, self.abdeckung):
            return "nicht_uebertragen", ";".join(zus), e
        return "unbestimmt", ";".join(zus), e


# ----------------------------------------------------------------------------- Klassen und Zielgroessen

def ursachenklasse(ref_sensormeldung: str, r1: str, v3: str) -> str:
    if ref_sensormeldung not in ("ja", "unsicher"):
        return "U0"
    if r1 == "im_fenster":
        return "U1"
    if r1 == "verspaetet":
        return "U2"
    if r1 == "nicht_uebertragen":
        return "U3" if v3 == "nicht_bereit" else "U4"
    return "U5"


def beobachtungsstatus(v1: str, v2: str) -> str:
    if v1 == OHNE_BEFUND and v2 == OHNE_BEFUND:
        return "geprueft_ohne_befund"
    if NACHGEWIESEN in (v1, v2):
        return "eingeschraenkt"
    return "ungeprueft"


def anlass(v1: str, v2: str, v3: str) -> str:
    if v1 == NACHGEWIESEN or v2 == NACHGEWIESEN or v3 == "nicht_bereit":
        return "begruendet"
    if v1 == OHNE_BEFUND and v2 == OHNE_BEFUND and v3 == "bereit":
        return "ohne_anlass"
    return "anlass_nicht_pruefbar"


def t1(ausgang: str, v4: str, r1: str) -> str:
    if ausgang == "konsistent":
        return "nicht_bewertet" if v4 == NICHT_PRUEFBAR else ("richtig" if v4 == "gleiche_meldung" else "falsch")
    if ausgang == "alarm":
        return "nicht_bewertet" if r1 == "unbestimmt" else ("falsch" if r1 == "im_fenster" else "richtig")
    return ""


def t2(ausgang: str, u: str, anl: str) -> str:
    if u == "U5":
        return "nicht_bewertet"
    if u == "U0":
        return {"konsistent": "kein_fehler", "alarm": "fehlalarm_typ1"}.get(ausgang, "kein_fehler")
    if u == "U1":
        return {"konsistent": "richtig", "alarm": "fehlalarm_typ2"}.get(ausgang, "enthaltung_kostet_abdeckung")
    if ausgang == "konsistent":
        return "uebersehen"
    if ausgang == "alarm":
        return {"U2": "zutreffend_frist", "U3": "zutreffend_erklaert"}.get(u, "zutreffend")
    if u == "U3":
        return "enthaltung_begruendet"
    return {"begruendet": "enthaltung_begruendet", "ohne_anlass": "uebersehen_durch_enthaltung"}.get(anl, "nicht_bewertet")


def komponente(grund: str) -> str:
    if grund == "funk:luecke":
        return "funk"
    if grund == "pfad:eth0_still":
        return "mitschnitt"
    return "pfad" if grund.startswith("pfad:") else ""


def t3a(grund: str, v1: str, v2: str, pfad: str) -> str:
    k = komponente(grund)
    if k == "pfad":
        return pfad
    v = v1 if k == "funk" else v2
    return {NACHGEWIESEN: "zutreffend", OHNE_BEFUND: "nicht_zutreffend"}.get(v, NICHT_PRUEFBAR)


def t3b(r1: str) -> str:
    return {"im_fenster": "nicht_ursaechlich", "verspaetet": "nicht_ursaechlich", "nicht_uebertragen": "moeglich"}.get(r1, "unbestimmt")


def t3c(ids1: str, grund: str, v1: str, v2: str, v3: str) -> str:
    belegt = {k for k, ok in (("funk", v1 == NACHGEWIESEN), ("mitschnitt", v2 == NACHGEWIESEN), ("pfad", v3 == "nicht_bereit")) if ok}
    if not belegt:
        return ""
    if ids1 != "nicht_entscheidbar":
        return "keine_reaktion"
    return "passende_komponente" if komponente(grund) in belegt else "andere_komponente"


def bewerte(ent: pd.DataFrame, lauf: Lauf) -> pd.DataFrame:
    """Referenzstatus und Zielgroessen fuer alle Entscheidungen (Alert-Roots) eines Runs; die
    Entscheidungsspalten werden unveraendert uebernommen."""
    e = ent[(ent["condition"] == lauf.condition) & (ent["run"] == lauf.run) & (ent["IDS0"] != "keine_entscheidung")].copy()
    zeilen = []
    cache: dict[int, dict] = {}
    for x in e.to_dict("records"):
        root, t_dec = int(x["root_ns"]), int(x["t_dec_ns"])
        m, mehrdeutig = lauf.eigene_meldung(root, str(x["root_id"]), str(x["gt_typ"]), str(x["gt_primaer_id"]))
        schl = (root, m["event_id"] if m else "")
        if schl not in cache:
            g = lauf.geraet(m)
            r1, r1z, empf = lauf.r1(root, m)
            v3, v3r = v3_status(root, lauf.zyk, lauf.marken, lauf.eth_aufnahme[1] if lauf.eth_aufnahme else None)
            cache[schl] = {"meldung_event_id": m["event_id"] if m else "", "meldung_mehrdeutig": mehrdeutig, "geraet": g, "R1": r1, "R1_zusatz": r1z,
                           "empfang_versatz_s": round((empf - root) / 1e9, 4) if empf is not None else np.nan, "V3": v3, "V3_regel": v3r}
        c = dict(cache[schl])
        v1, v1b = v1_status(root, t_dec, str(x["knoten"]), c["geraet"], lauf.fb, lauf.fc, lauf.zig_aufnahme)
        v2, v2b = v2_status(t_dec, lauf.eb, lauf.eth_aufnahme, lauf.zyk is not None and len(lauf.antworten) > 0)
        if x["a3_id"] == "" or pd.isna(x["a3_ns"]) or x["a3_ns"] == "":
            v4, v4b = "", "kein_gepaarter_eintrag"
        elif str(x["zelle"]).endswith("oracle"):
            v4, v4b = lauf.v4_oracle(m, int(x["a3_ns"]))
        else:
            v4, v4b = lauf.v4_block(m, int(x["a3_ns"]))
        u = ursachenklasse(str(x["ref_sensormeldung"]), c["R1"], c["V3"])
        an = anlass(v1, v2, c["V3"])
        z = {**x, **c, "V1": v1, "V1_beleg": v1b, "V2": v2, "V2_beleg": v2b, "V4": v4, "V4_beleg": v4b,
             "beobachtungsstatus": beobachtungsstatus(v1, v2), "U": u, "anlass_enthaltung": an,
             "T3a_pfad_referenz": pfad_t3a(t_dec, lauf.zyk, lauf.marken)}
        for v in ("IDS0", "IDS0_naiv", "IDS1"):
            z[f"T1_{v}"] = t1(x[v], v4, c["R1"])
            z[f"T2_{v}"] = t2(x[v], u, an)
        g1 = str(x["IDS1_grund"])
        z["T3a_IDS1"] = t3a(g1, v1, v2, z["T3a_pfad_referenz"]) if x["IDS1"] == "nicht_entscheidbar" else ""
        z["T3b_IDS1"] = t3b(c["R1"]) if x["IDS1"] == "nicht_entscheidbar" else ""
        z["T3c_IDS1"] = t3c(x["IDS1"], g1, v1, v2, c["V3"])
        zeilen.append(z)
    return pd.DataFrame(zeilen)


# ----------------------------------------------------------------------------- Verknuepfung L

def verknuepfe_m(anker: pd.DataFrame, api: pd.DataFrame) -> dict[str, int]:
    """Regel M (Funkreferenz ohne API-Bezug, E7 und Pilot; auf E0 nur zur Pruefung): Funkmeldungen in
    Zeitfolge; jede erhaelt die frueheste noch nicht vergebene API-Sensormeldung mit gleichem Dienst und
    gleicher Meldungsart in [anker - 0,5 s; anker + 60 s]. Rueckgabe: event_id -> Index in api."""
    frei = set(api.index)
    aus = {}
    for a in anker.sort_values("anker_ns", kind="stable").itertuples(index=False):
        t = int(a.anker_ns)
        k = api[(api["service"] == a.service) & (api["meldungsart"] == a.meldungsart)
                & (api["t_ns"] >= t - FENSTER_VOR_NS) & (api["t_ns"] <= t + ZUSTELL_NACHLAUF_NS)]
        k = k[k.index.isin(frei)].sort_values("t_ns", kind="stable")
        if len(k):
            aus[a.event_id] = int(k.index[0])
            frei.discard(int(k.index[0]))
    return aus
