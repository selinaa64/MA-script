#!/usr/bin/env python3
"""FF2-Staerkung, kontrafaktisch (Belegtyp C): Luecke im eth0-Mitschnitt vor der Entscheidung.

Aufruf aus 03_IDS/:
    python scripts/ff2s_messluecke.py --selbsttest        Pflicht zuerst: L = 0 je Run (bitgleiche Reproduktion)
    python scripts/ff2s_messluecke.py                     Lauf aller Szenarien (nur nach bestandenem Selbsttest)
    python scripts/ff2s_messluecke.py --teil E-M-B/run01 [--nur-l0]   ein Run (Unterprozess)
Praeregistrierung 1.0, Abschnitt messluecke_kontrafaktisch. Szenario (Root, L, P): alle eth0-Zeilen mit
epoch_ns in [a; b) werden entfernt, b - a = L; P1 a = root - 1 s, P2 b = t_dec der eingefrorenen Entscheidung.
L in {2, 5, 10, 20, 29, 31, 45} s. Zigbee, Client-Log und API bleiben unveraendert.
Neuaufbau mit eingefrorenen Funktionen wie problem_b/build_candidates_a3.py und fold_bezug.lade_aufnahmen:
    U1 (Zigbee mit den Kurzadressen der ganzen Liste, eth0), S (Ereignisse: s_stoerintervalle, Baselines:
    s3_sonderintervalle), Z3, fold_bezug.wende_an mit dem Bezug der Testfalte (Schema pooled_BD),
    kandidaten_der_aufnahmen; Meldungsart aus der Tabelle der Testfalte (a3/tabelle.csv); danach Zustand mit
    der ausgeduennten eth0-CSV und entscheide fuer alle Roots des Runs (Zellen oraclexdetektor, primaer, und
    classifier_lrxdetektor, sekundaer).
Referenz je Szenario: R1, U, V1, V3 unveraendert aus empirisch/referenzstatus_e0.csv; V2 auf den
ausgeduennten Daten (erkennt die Referenz die Luecke?). Die Kernschritte schreiben nur nach
output/ff2_staerkung/kontrafaktisch/messluecke/arbeit/.
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import io
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ids import e7, konfig  # noqa: E402
from ids import referenzstatus as rs  # noqa: E402
from ids.eingaben import a1_classifier, a1_oracle, runs  # noqa: E402
from ids.entscheider import entscheide  # noqa: E402
from ids.zustand import Zustand  # noqa: E402
import ff2s_gemeinsam as gm  # noqa: E402

BL = konfig.BL_ROOT
for p in (BL / "models", BL / "features"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
import analyse_kern as kern  # noqa: E402
import analyze_baseline as ab  # noqa: E402
import analyze_events as ae  # noqa: E402
import fold_bezug as fb  # noqa: E402
from build_candidates_a3 import DIENST, kandidaten_der_aufnahmen  # noqa: E402

AUS = gm.FF2S / "kontrafaktisch" / "messluecke"
ARB = AUS / "arbeit"
NS = 1_000_000_000
L_S = (2, 5, 10, 20, 29, 31, 45)
ZELLEN = ("oraclexdetektor", "classifier_lrxdetektor")
SCHEMA = "pooled_BD"
VERGLEICH = ["IDS0", "IDS0_naiv", "IDS1", "IDS1_grund", "a3_id", "t_dec_ns"]


def still(f, *a):
    with contextlib.redirect_stdout(io.StringIO()):
        return f(*a)


# ----------------------------------------------------------------------------- Vorbereitung (Elternprozess)

def kurzadressen() -> None:
    """Rueckfall der Kurzadressen je Liste wie fold_bezug.lade_aufnahmen (Ereignisse, Baselines getrennt)."""
    ziel = ARB / "kurzadressen.json"
    if ziel.exists():
        return
    aus = {}
    for name, lade in (("ereignis", ae.lade_ereignisse), ("baseline", ab.lade_baselines)):
        rueck: dict[str, set[str]] = {}
        for a in still(lade):
            for kurz, euis in kern.lerne_kurzadressen(a.zigbee).items():
                rueck.setdefault(kurz, set()).update(euis)
        aus[name] = {k: sorted(v) for k, v in rueck.items()}
    ARB.mkdir(parents=True, exist_ok=True)
    ziel.write_text(json.dumps(aus, indent=1), encoding="utf-8")


# ----------------------------------------------------------------------------- ein Run (Unterprozess)

class Run:
    def __init__(self, c: str, run: str) -> None:
        self.c, self.run = c, run
        # Wegwerftabellen der Kernschritte (bei jedem Neuaufbau neu geschrieben) ausserhalb von OneDrive:
        # im Ordner unter OneDrive brach ein Lauf am 29.10.2026 mit OSError 22 ab (Datei waehrend der Synchronisation)
        kern_dir = Path(tempfile.gettempdir()) / "ff2s_kern" / f"{c}_{run}"
        kern_dir.mkdir(parents=True, exist_ok=True)
        kern.setze_ausgabe(kern_dir, f"{c}_{run}_")
        ae.BEOBACHTUNGEN_CSV = kern_dir / f"{c}_{run}_beobachtungen.csv"
        idx = pd.read_csv(konfig.RUN_INDEX, dtype=str, keep_default_na=False)
        r = idx[(idx["condition"] == c) & (idx["run"] == run)].iloc[0]
        self.ereignis = c.startswith("E-")
        self.vf, self.vt = int(r["valid_from_ns"]), int(r["valid_to_ns"])
        self.konf = c.split("-")[-1] if self.ereignis else ab.KONFIGURATION[c]
        self.rolle = "ereignis" if self.ereignis else ab.ROLLE[c]
        self.zig_roh = kern.lade_kanal(konfig.PREPARED_ZIGBEE_DIR / c / run / f"{c}_{run}_ZIGBEE.csv")
        self.eth_roh = kern.lade_kanal(konfig.PREPARED_ETH_DIR / c / run / f"{c}_{run}_ETH0.csv")
        rueck = json.loads((ARB / "kurzadressen.json").read_text(encoding="utf-8"))["ereignis" if self.ereignis else "baseline"]
        self.zig = self.zig_roh.copy()
        a = self._aufnahme(self.eth_roh)
        still(kern.u1_zigbee_einordnen, a, {k: set(v) for k, v in rueck.items()})
        self.zig = a.zigbee
        # Bezug der Testfalte
        laeufe = pd.read_csv(konfig.A3_RUNS, keep_default_na=False)
        t = laeufe[(laeufe["auswertung"] == konfig.AUSWERTUNG) & (laeufe["rolle"] == "test") & (laeufe["condition"] == c) & (laeufe["run"] == run)]
        self.falte = int(t["falte"].iloc[0])
        zu = pd.DataFrame(kern.lies_tabelle(fb.ZUORDNUNG_CSV))
        z = zu[(zu["schema"] == SCHEMA) & (zu["falte"].astype(int) == self.falte)].iloc[0]
        if z["kennung"] != t["kennung_bezug"].iloc[0]:
            raise SystemExit(f"ABBRUCH {c}/{run}: Bezug der Falte {z['kennung']} != kandidaten_runs {t['kennung_bezug'].iloc[0]}")
        self.bezug_pfad = fb.BEZUG_DIR / z["bezug"]
        self.blockpause = json.loads(self.bezug_pfad.read_text(encoding="utf-8"))["blockpause_s"][DIENST]
        tab = pd.read_csv(konfig.A3_TABELLE_FALTEN)
        tab = tab[(tab["auswertung"] == konfig.AUSWERTUNG) & (tab["falte"] == self.falte)]
        self.tabelle = {int(n): str(m) for n, m in zip(tab["nutzlast_vom"], tab["meldungsart"])}
        roh = pd.read_csv(konfig.A3_KANDIDATEN_ROH, keep_default_na=False)
        self.roh = roh[(roh["auswertung"] == konfig.AUSWERTUNG) & (roh["rolle"] == "test") & (roh["condition"] == c) & (roh["run"] == run)]
        self.id_je_ns = dict(zip(self.roh["kandidat_ns"].astype("int64"), self.roh["kandidat_id"]))
        rr = runs()
        rr = rr[(rr["condition"] == c) & (rr["run"] == run)]
        self.roots = {"oracle": a1_oracle(rr), "classifier_lr": a1_classifier(rr, "lr")}
        ent = pd.read_csv(konfig.OUTPUT_DIR / "e0_entscheidungen.csv", keep_default_na=False)
        self.ent = ent[(ent["condition"] == c) & (ent["run"] == run) & ent["zelle"].isin(ZELLEN)]
        self.knoten = {z_: dict(zip(g["root_id"], g["knoten"])) for z_, g in self.ent.groupby("zelle")}
        self.zyk = e7.lies_clientlog(e7.run_verzeichnis(c, run))
        self.antworten = np.sort(self.zyk["t_ns"].to_numpy(dtype="int64"))

    def _aufnahme(self, eth: pd.DataFrame) -> kern.Aufnahme:
        return kern.Aufnahme(condition=self.c, run=self.run, konfiguration=self.konf, rolle=self.rolle, valid_from_ns=self.vf,
                             valid_to_ns=self.vt, zigbee=self.zig.copy(), eth=eth.copy())

    def a3(self, eth_roh: pd.DataFrame) -> pd.DataFrame:
        """A3-Kandidaten des Runs mit den eingefrorenen Funktionen, Meldungsart der Testfalte."""
        a = self._aufnahme(eth_roh)
        still(kern.u1_eth_einordnen, a)
        still(ae.s_stoerintervalle if self.ereignis else ab.s3_sonderintervalle, [a])
        still(kern.z3_laengen, [a])
        still(fb.wende_an, self.bezug_pfad, [a])
        k = kandidaten_der_aufnahmen([a], self.blockpause)
        kern.BEZUG = None
        ids = [self.id_je_ns.get(int(t), f"neu_{int(t)}") for t in k["kandidat_ns"]]
        return pd.DataFrame({"quelle": "detektor", "condition": self.c, "run": self.run, "a3_id": ids,
                             "a3_ns": k["kandidat_ns"].astype("int64"), "entscheidbar_ns": k["entscheidbar_ns"].astype("int64"),
                             "nutzlast": k["nutzlast_vom"].astype(int), "meldungsart": [self.tabelle.get(int(n), "unknown") for n in k["nutzlast_vom"]],
                             "sonderintervall": k["sonderintervall"].astype(str)}).sort_values("a3_ns").reset_index(drop=True)

    def entscheidungen(self, eth_roh: pd.DataFrame, a3: pd.DataFrame) -> pd.DataFrame:
        zu = Zustand(eth_roh, self.zig_roh)
        teile = []
        for zelle in ZELLEN:
            roots = self.roots[zelle.split("x")[0]]
            if roots.empty:
                continue
            e = entscheide(roots, a3, zu, self.knoten.get(zelle, {}))
            e.insert(0, "zelle", zelle)
            teile.append(e)
        return pd.concat(teile, ignore_index=True) if teile else pd.DataFrame()


def selbsttest(r: Run) -> dict:
    t0 = time.time()
    a3 = r.a3(r.eth_roh)
    t_a3 = time.time() - t0
    soll = r.roh.sort_values("kandidat_ns")
    gleich_kand = (len(a3) == len(soll)
                   and (a3["a3_ns"].to_numpy() == soll["kandidat_ns"].astype("int64").to_numpy()).all()
                   and (a3["nutzlast"].to_numpy() == soll["nutzlast_vom"].astype(int).to_numpy()).all()
                   and (a3["entscheidbar_ns"].to_numpy() == soll["entscheidbar_ns"].astype("int64").to_numpy()).all()
                   and (a3["sonderintervall"].to_numpy() == soll["sonderintervall"].astype(str).to_numpy()).all())
    al = pd.read_csv(konfig.A3_ALERTS_OOF, keep_default_na=False)
    al = al[(al["auswertung"] == konfig.AUSWERTUNG) & (al["rolle"] == "test") & (al["condition"] == r.c) & (al["run"] == r.run)]
    oof = dict(zip(al["kandidat_id"], al["meldungsart"]))
    gleich_art = all(oof.get(i) == m for i, m in zip(a3["a3_id"], a3["meldungsart"])) and len(oof) == len(a3)
    e = r.entscheidungen(r.eth_roh, a3)
    abw = 0
    if len(e):
        alt = r.ent.set_index(["zelle", "root_id"])
        for x in e.to_dict("records"):
            o = alt.loc[(x["zelle"], x["root_id"])]
            for k in VERGLEICH:
                a, b = str(x[k]), str(o[k])
                if k == "t_dec_ns":
                    a, b = str(int(x[k])), str(int(o[k]))
                if a != b:
                    abw += 1
    return {"condition": r.c, "run": r.run, "falte": r.falte, "kandidaten_soll": len(soll), "kandidaten_ist": len(a3),
            "kandidaten_gleich": bool(gleich_kand), "meldungsart_gleich": bool(gleich_art), "entscheidungen": len(e),
            "entscheidungen_abweichend": abw, "bestanden": bool(gleich_kand and gleich_art and abw == 0),
            "laufzeit_a3_s": round(t_a3, 2), "laufzeit_gesamt_s": round(time.time() - t0, 2)}


def szenarien(r: Run) -> tuple[list[dict], list[dict]]:
    ref = pd.read_csv(gm.FF2S / "empirisch" / "referenzstatus_e0.csv", keep_default_na=False)
    ref = ref[(ref["condition"] == r.c) & (ref["run"] == r.run) & ref["zelle"].isin(ZELLEN)].set_index(["zelle", "root_id"])
    basis_a3 = r.a3(r.eth_roh)
    basis = r.entscheidungen(r.eth_roh, basis_a3).set_index(["zelle", "root_id"])
    t_eth = r.eth_roh["epoch_ns"].to_numpy(dtype="int64")
    aufn = (int(t_eth.min()), int(t_eth.max()))
    luecken: dict[tuple[int, int], tuple] = {}
    zeilen, neben = [], []
    alerts = r.ent[r.ent["IDS0"] != "keine_entscheidung"]
    for x in alerts.sort_values(["zelle", "root_ns"]).to_dict("records"):
        root, t_dec = int(x["root_ns"]), int(x["t_dec_ns"])
        for L in L_S:
            for P in ("P1", "P2"):
                a, b = (root - NS, root - NS + L * NS) if P == "P1" else (t_dec - L * NS, t_dec)
                if (a, b) not in luecken:
                    eth = r.eth_roh[(t_eth < a) | (t_eth >= b)]
                    a3 = r.a3(eth)
                    e = r.entscheidungen(eth, a3).set_index(["zelle", "root_id"])
                    eb, _, _, _ = rs.eth_befunde(eth, r.antworten)
                    weg = sorted(set(basis_a3["a3_ns"]) - set(a3["a3_ns"]))
                    neu = sorted(set(a3["a3_ns"]) - set(basis_a3["a3_ns"]))
                    m = basis_a3.merge(a3, on="a3_ns", suffixes=("", "_neu"))
                    geaendert = int(((m["nutzlast"] != m["nutzlast_neu"]) | (m["entscheidbar_ns"] != m["entscheidbar_ns_neu"])).sum())
                    luecken[(a, b)] = (e, eb, len(weg), len(neu), geaendert,
                                       ";".join(sorted(set(a3[a3["a3_ns"].isin(neu)]["meldungsart"]))))
                e, eb, n_weg, n_neu, n_ge, art_neu = luecken[(a, b)]
                y = e.loc[(x["zelle"], x["root_id"])]
                rf = ref.loc[(x["zelle"], x["root_id"])]
                v2, v2b = rs.v2_status(int(y["t_dec_ns"]), eb, aufn, True)
                an = rs.anlass(rf["V1"], v2, rf["V3"])
                z = {"zelle": x["zelle"], "condition": r.c, "run": r.run, "root_id": x["root_id"], "gt_typ": x["gt_typ"], "L_s": L, "P": P,
                     "luecke_von_ns": a, "luecke_bis_ns": b, "U": rf["U"], "R1": rf["R1"], "V1": rf["V1"], "V3": rf["V3"],
                     "V2_ausgeduennt": v2, "V2_beleg": v2b, "anlass_enthaltung": an,
                     "a3_kandidaten_entfernt": n_weg, "a3_kandidaten_neu": n_neu, "a3_kandidaten_geaendert": n_ge, "meldungsart_neu": art_neu}
                for k in ("IDS0", "IDS0_naiv", "IDS1", "IDS1_grund", "a3_id", "a3_meldungsart", "a3_pfad", "eth0_still", "t_dec_ns"):
                    z[f"{k}_vorher"], z[f"{k}_nachher"] = x[k], y[k]
                for v in ("IDS0", "IDS0_naiv", "IDS1"):
                    z[f"T2_{v}"] = rs.t2(str(y[v]), rf["U"], an)
                g = str(y["IDS1_grund"])
                z["T3a_IDS1"] = (rs.pfad_t3a(int(y["t_dec_ns"]), r.zyk, pd.DataFrame({"t_ns": pd.Series(dtype="int64"), "art": pd.Series(dtype=str)}))
                                 if rs.komponente(g) == "pfad" else rs.t3a(g, rf["V1"], v2, "")) if y["IDS1"] == "nicht_entscheidbar" else ""
                z["IDS1_geaendert"] = str(y["IDS1"]) != str(x["IDS1"]) or str(y["IDS1_grund"]) != str(x["IDS1_grund"])
                zeilen.append(z)
                andere = [k for k in e.index if k[0] == x["zelle"] and k[1] != x["root_id"] and k in basis.index
                          and any(str(e.loc[k][v]) != str(basis.loc[k][v]) for v in ("IDS0", "IDS0_naiv", "IDS1", "IDS1_grund"))]
                for k in andere:
                    neben.append({"zelle": x["zelle"], "condition": r.c, "run": r.run, "ziel_root": x["root_id"], "L_s": L, "P": P,
                                  "andere_root": k[1], "abstand_s": round((int(basis.loc[k]["root_ns"]) - root) / NS, 3),
                                  **{f"{v}_vorher": basis.loc[k][v] for v in ("IDS0", "IDS1", "IDS1_grund")},
                                  **{f"{v}_nachher": e.loc[k][v] for v in ("IDS0", "IDS1", "IDS1_grund")}})
    return zeilen, neben


def teil(c: str, run: str, nur_l0: bool) -> None:
    r = Run(c, run)
    st = selbsttest(r)
    pd.DataFrame([st]).to_csv(ARB / f"selbsttest_{c}_{run}.csv", index=False, lineterminator="\n")
    if nur_l0 or not st["bestanden"]:
        return
    z, n = szenarien(r)
    pd.DataFrame(z).to_csv(ARB / f"szenarien_{c}_{run}.csv", index=False, lineterminator="\n")
    pd.DataFrame(n).to_csv(ARB / f"nebenwirkungen_{c}_{run}.csv", index=False, lineterminator="\n")


# ----------------------------------------------------------------------------- Auswertung (Elternprozess)

def vorhersage(L: int, P: str) -> dict:
    """Praeregistrierte Vorhersage fuer IDS1 in Oracle x Detektor (Meldung real zugestellt)."""
    if P == "P1":
        return {"ids1_alarm": np.nan if L == 2 else 1.0, "ids1_ne_inaktiv": np.nan if L == 2 else 0.0, "ids1_ne_eth0_still": np.nan if L == 2 else 0.0,
                "text": "meist Alarm" if L == 2 else "immer Alarm"}
    if L == 2:
        return {"ids1_alarm": np.nan, "ids1_ne_inaktiv": 0.0, "ids1_ne_eth0_still": 0.0, "text": "keine Aenderung"}
    if L >= 31:
        return {"ids1_alarm": 0.0, "ids1_ne_inaktiv": 0.0, "ids1_ne_eth0_still": 1.0, "text": "100 % eth0_still"}
    p = max(0.0, (L - 8.7) / 31.3)
    return {"ids1_alarm": round(1 - p, 3), "ids1_ne_inaktiv": round(p, 3), "ids1_ne_eth0_still": 0.0, "text": f"inaktiv ~{p:.0%}"}


def zusammenfassen(sz: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    zeilen, vg = [], []
    for (zelle, L, P), g in sz.groupby(["zelle", "L_s", "P"]):
        n = len(g)
        z = {"zelle": zelle, "L_s": L, "P": P, "szenarien": n,
             "ids1_alarm": round((g["IDS1_nachher"] == "alarm").mean(), 4),
             "ids1_konsistent": round((g["IDS1_nachher"] == "konsistent").mean(), 4),
             "ids1_ne_inaktiv": round((g["IDS1_grund_nachher"] == "pfad:inaktiv").mean(), 4),
             "ids1_ne_fehlerschleife": round((g["IDS1_grund_nachher"] == "pfad:fehlerschleife").mean(), 4),
             "ids1_ne_eth0_still": round((g["IDS1_grund_nachher"] == "pfad:eth0_still").mean(), 4),
             "ids1_ne_funk": round((g["IDS1_grund_nachher"] == "funk:luecke").mean(), 4),
             "ids0_alarm": round((g["IDS0_nachher"] == "alarm").mean(), 4),
             "ids1_geaendert": int(g["IDS1_geaendert"].sum()),
             "v2_nachgewiesen": round((g["V2_ausgeduennt"] == rs.NACHGEWIESEN).mean(), 4),
             "v2_nicht_pruefbar": round((g["V2_ausgeduennt"] == rs.NICHT_PRUEFBAR).mean(), 4),
             "t3a_zutreffend": int((g["T3a_IDS1"] == "zutreffend").sum()), "t3a_nicht_zutreffend": int((g["T3a_IDS1"] == "nicht_zutreffend").sum()),
             "T2_IDS1_fehler": int(g["T2_IDS1"].isin(rs.FEHLER_T2).sum()), "T2_IDS0_fehler": int(g["T2_IDS0"].isin(rs.FEHLER_T2).sum()),
             "a3_entfernt_mittel": round(g["a3_kandidaten_entfernt"].mean(), 3), "a3_neu_summe": int(g["a3_kandidaten_neu"].sum()),
             "a3_geaendert_summe": int(g["a3_kandidaten_geaendert"].sum())}
        zeilen.append(z)
        if zelle == "oraclexdetektor":
            v = vorhersage(int(L), P)
            vg.append({"L_s": L, "P": P, "vorhersage": v["text"], **{f"{k}_vorhergesagt": v[k] for k in ("ids1_alarm", "ids1_ne_inaktiv", "ids1_ne_eth0_still")},
                       **{f"{k}_beobachtet": z[k] for k in ("ids1_alarm", "ids1_ne_inaktiv", "ids1_ne_eth0_still")},
                       "abweichung": any(not np.isnan(v[k]) and abs(v[k] - z[k]) > 0.10 for k in ("ids1_alarm", "ids1_ne_inaktiv", "ids1_ne_eth0_still"))})
    return pd.DataFrame(zeilen), pd.DataFrame(vg)


def eltern(nur_l0: bool) -> None:
    t0 = time.time()
    sha_prae = gm.pruefe_praeregistrierung()
    vorher = gm.schnappschuss()
    ARB.mkdir(parents=True, exist_ok=True)
    kurzadressen()
    ent = pd.read_csv(konfig.OUTPUT_DIR / "e0_entscheidungen.csv", keep_default_na=False)
    mit = ent[ent["zelle"].isin(ZELLEN) & (ent["IDS0"] != "keine_entscheidung")][["condition", "run"]].drop_duplicates()
    laeufe = sorted(zip(mit["condition"], mit["run"]))
    if not nur_l0:
        st = pd.read_csv(AUS / "selbsttest.csv")
        if not st["bestanden"].all() or len(st) != len(laeufe):
            raise SystemExit("ABBRUCH: Selbsttest L = 0 nicht fuer alle Runs bestanden")
    for c, run in laeufe:
        print(f"   {c}/{run} ...", flush=True)
        befehl = [sys.executable, str(Path(__file__).resolve()), "--teil", f"{c}/{run}"] + (["--nur-l0"] if nur_l0 else [])
        p = subprocess.run(befehl, cwd=konfig.IDS_ROOT, capture_output=True, text=True)
        if p.returncode != 0:
            raise SystemExit(f"ABBRUCH {c}/{run}:\n{p.stdout[-2000:]}\n{p.stderr[-4000:]}")
    st = pd.concat([pd.read_csv(ARB / f"selbsttest_{c}_{run}.csv") for c, run in laeufe], ignore_index=True)
    if nur_l0:
        gm.schreibe(AUS, "selbsttest.csv", st)
        print(st.to_string(index=False))
    else:
        sz = pd.concat([pd.read_csv(ARB / f"szenarien_{c}_{run}.csv", keep_default_na=False) for c, run in laeufe], ignore_index=True)
        nb = [pd.read_csv(p, keep_default_na=False) for c, run in laeufe if (p := ARB / f"nebenwirkungen_{c}_{run}.csv").stat().st_size > 2]
        nb = pd.concat(nb, ignore_index=True) if nb else pd.DataFrame()
        zus, vg = zusammenfassen(sz)
        gm.schreibe(AUS, "szenarien.csv", sz[["zelle", "condition", "run", "root_id", "L_s", "P", "luecke_von_ns", "luecke_bis_ns"]])
        gm.schreibe(AUS, "entscheidungen.csv", sz)
        gm.schreibe(AUS, "nebenwirkungen.csv", nb)
        gm.schreibe(AUS, "zusammenfassung.csv", zus)
        gm.schreibe(AUS, "vorhersage_vs_beobachtet.csv", vg)
    gm.pruefe_unveraendert(vorher)
    gm.schreibe_manifest(AUS, {
        "skript": "scripts/ff2s_messluecke.py", "praeregistrierung_sha256": sha_prae, "belegtyp": "kontrafaktisch (C)",
        "modus": "selbsttest L = 0" if nur_l0 else "lauf", "L_s": list(L_S), "positionen": {"P1": "a = root - 1 s", "P2": "b = t_dec"},
        "zellen": {"oraclexdetektor": "primaer", "classifier_lrxdetektor": "sekundaer"}, "schema_bezug": SCHEMA, "runs": len(laeufe),
        "selbsttest_bestanden": int(st["bestanden"].sum()), "eingaben_sha256": {
            str(p.relative_to(konfig.BL_ROOT.parent)): gm.sha(p) for p in (konfig.OUTPUT_DIR / "e0_entscheidungen.csv", konfig.A3_KANDIDATEN_ROH,
                                                                          konfig.A3_ALERTS_OOF, konfig.A3_TABELLE_FALTEN, konfig.A3_RUNS, fb.ZUORDNUNG_CSV,
                                                                          gm.FF2S / "empirisch" / "referenzstatus_e0.csv")},
        "geschuetzte_dateien_unveraendert": len(vorher), "laufzeit_s": round(time.time() - t0, 1)},
        "manifest_selbsttest.json" if nur_l0 else "manifest.json")   # Selbsttest ueberschreibt das Laufmanifest nicht


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selbsttest", action="store_true")
    ap.add_argument("--teil", default=None)
    ap.add_argument("--nur-l0", action="store_true")
    a = ap.parse_args()
    if a.teil:
        c, run = a.teil.split("/")
        teil(c, run, a.nur_l0)
    else:
        eltern(a.selbsttest)


if __name__ == "__main__":
    main()
