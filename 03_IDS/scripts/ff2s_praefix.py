#!/usr/bin/env python3
"""FF2-Staerkung, Kausalitaetspruefung (29.10.2026): Praefixlauf je Root, nur Diagnose.

Aufruf aus 03_IDS/:
    python scripts/ff2s_praefix.py                     Lauf 1 nach output/ff2_staerkung/pruefung_kausal/lauf1/
    python scripts/ff2s_praefix.py --aus lauf2         Wiederholung (Reproduzierbarkeit)
    python scripts/ff2s_praefix.py --vergleiche lauf1 lauf2
    python scripts/ff2s_praefix.py --teil E0/E-M-B/run01 --aus lauf1   ein Run (Unterprozess)
Frage: Entstehen die eingefrorenen A3-Kandidaten und IDS-Entscheidungen auch dann, wenn fuer jeden Root
nur die eth0-Pakete bis zu seinem t_dec vorliegen?
    1. Selbsttest volle Laenge je Run: A3-Neuaufbau und Entscheidungen aller Detektorzellen bitgleich zu
       den eingefrorenen Tabellen (sonst Abbruch).
    2. Je eindeutigem Root (E0 6 Detektorzellen, E7 und Pilot je 2): eth0 und Zigbee bis t_dec abschneiden,
       A3 mit den eingefrorenen Funktionen neu aufbauen (E0: Bezug und Tabelle der Testfalte bzw. finale
       Tabelle fuer *_insample; E7/Pilot: Holdout-Pfad wie eval_holdout.lade/werte_aus und pilot_e1.py,
       finale Tabelle), Zustand aus den abgeschnittenen Daten, entscheide fuer die Roots der Zelle; der
       Root wird mit der eingefrorenen Zeile verglichen.
    3. Kandidatenvergleich je Schnitt: eingefrorene Kandidaten mit entscheidbar_ns <= Schnitt gegen die
       Kandidaten des Praefixes; jede Abweichung mit Verbindungszeiten aus der vollen eth0-CSV, damit
       Zukunftsinformation (Verbindungsende nach dem Schnitt) von Schnittartefakten getrennt wird.
Die A1-Roots stammen unveraendert aus den eingefrorenen Entscheidungstabellen (A1-Kausalitaet: Replay
problem_b/live/replay_vergleich.json). Keine Regel, Schwelle, Tabelle, Definition oder eingefrorene
Ausgabe wird geaendert; geschuetzte Ausgaben und alle uebrigen Dateien unter ff2_staerkung werden vor und
nach dem Lauf per SHA-256 verglichen.
"""
from __future__ import annotations

import argparse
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
from ids import konfig  # noqa: E402
from ids import referenzstatus as rs  # noqa: E402
from ids.entscheider import entscheide  # noqa: E402
from ids.zustand import Zustand  # noqa: E402
import ff2s_gemeinsam as gm  # noqa: E402
import ff2s_messluecke as ml  # noqa: E402

BL = konfig.BL_ROOT
for p in (BL / "models", BL / "features", BL / "problem_b", BL / "prepare", BL / "extract_fields"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
import analyse_kern as kern  # noqa: E402
import analyze_events as ae  # noqa: E402
import eval_holdout as eh  # noqa: E402
import fold_bezug as fb  # noqa: E402
from build_candidates_a3 import kandidaten_der_aufnahmen  # noqa: E402

AUS = gm.FF2S / "pruefung_kausal"
PILOT = konfig.OUTPUT_DIR / "pilot_e1"
E7_DIR = konfig.OUTPUT_DIR / "e7" / "E-V-B"
TABELLEN = {"E0": konfig.OUTPUT_DIR / "e0_entscheidungen.csv", "E7": E7_DIR / "e7_entscheidungen.csv",
            "Pilot": PILOT / "pilot_entscheidungen.csv"}
VERGLEICH = ["IDS0", "IDS0_naiv", "IDS1", "IDS1_grund", "a3_id", "a3_meldungsart", "t_dec_ns", "a3_pfad", "eth0_still", "a1_funk"]
KAND = ["a3_ns", "nutzlast", "entscheidbar_ns", "meldungsart"]


def still(f, *a):
    return ml.still(f, *a)


def finale_tabelle() -> dict[int, str]:
    t = pd.read_csv(konfig.A3_TABELLE)
    return {int(n): str(m) for n, m in zip(t["nutzlast_vom"], t["meldungsart"])}


# ----------------------------------------------------------------------------- Holdout-Pfad (E7, Pilot)

class HRun:
    """A3 wie eval_holdout.lade/werte_aus (E7) bzw. pilot_e1.py (Pilot): Kurzadressen des Runs, U1, S, Z3,
    fold_bezug.wende_an mit dem Bezug aller Baselines, kandidaten_der_aufnahmen, finale Tabelle."""

    def __init__(self, satz: str, c: str, run: str) -> None:
        self.c, self.run = c, run
        kern_dir = Path(tempfile.gettempdir()) / "ff2s_kern" / f"praefix_{c}_{run}"
        kern_dir.mkdir(parents=True, exist_ok=True)
        kern.setze_ausgabe(kern_dir, f"{c}_{run}_")
        ae.BEOBACHTUNGEN_CSV = kern_dir / "beobachtungen.csv"
        manifest = json.loads(eh.MANIFEST_JSON.read_text(encoding="utf-8"))
        self.blockpause = json.loads(eh.BEZUG_JSON.read_text(encoding="utf-8"))["blockpause_s"][eh.DIENST_A3]
        if satz == "E7":
            idx = pd.read_csv(konfig.RUN_INDEX, dtype=str, keep_default_na=False)
            r = idx[(idx["condition"] == c) & (idx["run"] == run)].iloc[0]
            self.vf, self.vt, self.konf = int(r["valid_from_ns"]), int(r["valid_to_ns"]), manifest["holdout"]["konfiguration"]
            self.zig_roh = kern.lade_kanal(konfig.PREPARED_ZIGBEE_DIR / c / run / f"{c}_{run}_ZIGBEE.csv")
            self.eth_roh = kern.lade_kanal(konfig.PREPARED_ETH_DIR / c / run / f"{c}_{run}_ETH0.csv")
            ae.EREIGNIS_ROHDATEN = eh.rohdaten_verzeichnis(c, run).parents[1]
            k = pd.read_csv(E7_DIR / "holdoutpfad" / "a3_kandidaten.csv", keep_default_na=False)
            k = k[k["variante"] == "primary"]
            self.soll = pd.DataFrame({"a3_id": k["kandidat_id"], "a3_ns": k["kandidat_ns"].astype("int64"), "nutzlast": k["nutzlast_vom"].astype(int),
                                      "entscheidbar_ns": k["entscheidbar_ns"].astype("int64"), "meldungsart": k["meldungsart"]})
        else:
            pm = json.loads((PILOT / "manifest.json").read_text(encoding="utf-8"))
            self.vf, self.vt, self.konf = int(pm["gueltig_von_ns"]), int(pm["gueltig_bis_ns"]), "B"
            self.zig_roh = kern.lade_kanal(PILOT / "arbeit" / "prepared" / f"{c}_{run}_ZIGBEE.csv")
            self.eth_roh = kern.lade_kanal(PILOT / "arbeit" / "prepared" / f"{c}_{run}_ETH0.csv")
            ae.ZIGBEE_GAPS_CSV, ae.API_EVENTS_CSV = PILOT / "arbeit" / "zigbee_counter_gaps.csv", PILOT / "arbeit" / "api_events.csv"
            ae.EREIGNIS_ROHDATEN = PILOT / "rohdaten" / "attacks"
            k = pd.read_csv(PILOT / "pilot_a3_kandidaten.csv", keep_default_na=False)
            self.soll = pd.DataFrame({"a3_id": k["a3_id"], "a3_ns": k["a3_ns"].astype("int64"), "nutzlast": k["nutzlast"].astype(int),
                                      "entscheidbar_ns": k["entscheidbar_ns"].astype("int64"), "meldungsart": k["meldungsart"]})
        self.id_je_ns = dict(zip(self.soll["a3_ns"], self.soll["a3_id"]))
        self.tabelle = finale_tabelle()
        z = self.zig_roh.copy()
        a = kern.Aufnahme(condition=c, run=run, konfiguration=self.konf, rolle="ereignis", valid_from_ns=self.vf, valid_to_ns=self.vt,
                          zigbee=z, eth=self.eth_roh.copy())
        rueck: dict[str, set[str]] = {}
        for kurz, euis in kern.lerne_kurzadressen(a.zigbee).items():
            rueck.setdefault(kurz, set()).update(euis)
        still(kern.u1_zigbee_einordnen, a, rueck)
        self.zig_u1 = a.zigbee

    def a3(self, eth: pd.DataFrame) -> pd.DataFrame:
        a = kern.Aufnahme(condition=self.c, run=self.run, konfiguration=self.konf, rolle="ereignis", valid_from_ns=self.vf,
                          valid_to_ns=self.vt, zigbee=self.zig_u1.copy(), eth=eth.copy())
        still(kern.u1_eth_einordnen, a)
        still(ae.s_stoerintervalle, [a])
        still(kern.z3_laengen, [a])
        still(fb.wende_an, eh.BEZUG_JSON, [a])
        k = kandidaten_der_aufnahmen([a], self.blockpause)
        kern.BEZUG = None
        return _a3_tabelle(self.c, self.run, k, self.id_je_ns, self.tabelle)


def _a3_tabelle(c: str, run: str, k: pd.DataFrame, id_je_ns: dict, tabelle: dict) -> pd.DataFrame:
    return pd.DataFrame({"quelle": "detektor", "condition": c, "run": run,
                         "a3_id": [id_je_ns.get(int(t), f"neu_{int(t)}") for t in k["kandidat_ns"]],
                         "a3_ns": k["kandidat_ns"].astype("int64"), "entscheidbar_ns": k["entscheidbar_ns"].astype("int64"),
                         "nutzlast": k["nutzlast_vom"].astype(int), "meldungsart": [tabelle.get(int(n), "unknown") for n in k["nutzlast_vom"]],
                         "sonderintervall": k["sonderintervall"].astype(str)}).sort_values("a3_ns").reset_index(drop=True)


# ----------------------------------------------------------------------------- ein Run

class Pruefling:
    def __init__(self, satz: str, c: str, run: str) -> None:
        self.satz, self.c, self.run = satz, c, run
        if satz == "E0":
            self.r = ml.Run(c, run)
            self.soll = self.r.roh.sort_values("kandidat_ns")
            self.soll = pd.DataFrame({"a3_id": self.soll["kandidat_id"], "a3_ns": self.soll["kandidat_ns"].astype("int64"),
                                      "nutzlast": self.soll["nutzlast_vom"].astype(int), "entscheidbar_ns": self.soll["entscheidbar_ns"].astype("int64"),
                                      "meldungsart": [self.r.tabelle.get(int(n), "unknown") for n in self.soll["nutzlast_vom"]]})
        else:
            self.r = HRun(satz, c, run)
            self.soll = self.r.soll
        self.final = finale_tabelle()
        ent = pd.read_csv(TABELLEN[satz], keep_default_na=False)
        self.ent = ent[(ent["condition"] == c) & (ent["run"] == run) & ent["zelle"].str.contains("detektor")].copy()
        self.zellen = sorted(self.ent["zelle"].unique())
        self.roots, self.knoten = {}, {}
        for z, g in self.ent.groupby("zelle"):
            self.roots[z] = pd.DataFrame({"condition": g["condition"], "run": g["run"], "root_id": g["root_id"], "root_ns": g["root_ns"].astype("int64"),
                                          "alert": g["a1_alert"].astype(str) == "True", "klasse": g["a1_klasse"], "herkunft": g["herkunft"],
                                          "gt_typ": g["gt_typ"], "gt_klasse": g["gt_klasse"], "gt_primaer_id": g["gt_primaer_id"]})
            self.knoten[z] = dict(zip(g["root_id"], g["knoten"]))
        self.pk = rs.pakete_8444(self.r.eth_roh)
        self.ende = self.pk[(self.pk["fl"] & 0x05) > 0].groupby("strom")["t"].min().to_dict()
        self.strom_je_t = self.pk.groupby("t")["strom"].first().to_dict()

    def a3_fuer(self, a3: pd.DataFrame, zelle: str) -> pd.DataFrame:
        if zelle.endswith("insample"):
            a3 = a3.assign(meldungsart=[self.final.get(int(n), "unknown") for n in a3["nutzlast"]])
        return a3

    def entscheidungen(self, eth: pd.DataFrame, zig: pd.DataFrame, a3: pd.DataFrame) -> pd.DataFrame:
        zu = Zustand(eth, zig)
        teile = []
        for z in self.zellen:
            e = entscheide(self.roots[z], self.a3_fuer(a3, z), zu, self.knoten[z])
            e.insert(0, "zelle", z)
            teile.append(e)
        return pd.concat(teile, ignore_index=True).set_index(["zelle", "root_id"])

    @staticmethod
    def wert(x, spalte):
        v = x[spalte]
        if spalte == "t_dec_ns":
            return str(int(v))
        return "" if (v is None or (isinstance(v, float) and np.isnan(v))) else str(v)

    def selbsttest(self) -> dict:
        a3 = self.r.a3(self.r.eth_roh)
        s = self.soll.sort_values("a3_ns").reset_index(drop=True)
        kand_gleich = len(a3) == len(s) and all((a3[k].astype(str).to_numpy() == s[k].astype(str).to_numpy()).all() for k in KAND + ["a3_id"])
        e = self.entscheidungen(self.r.eth_roh, self.r.zig_roh, a3)
        alt = self.ent.set_index(["zelle", "root_id"])
        abw = sum(self.wert(e.loc[k], sp) != self.wert(alt.loc[k], sp) for k in alt.index for sp in VERGLEICH)
        return {"satz": self.satz, "condition": self.c, "run": self.run, "kandidaten_soll": len(s), "kandidaten_ist": len(a3),
                "kandidaten_gleich": bool(kand_gleich), "entscheidungen": len(alt), "werte_abweichend": int(abw),
                "bestanden": bool(kand_gleich and abw == 0)}

    def praefix(self) -> tuple[list[dict], list[dict]]:
        alert = self.ent[self.ent["IDS0"] != "keine_entscheidung"]
        schnitte = alert.groupby("root_ns")["t_dec_ns"].agg(lambda x: sorted(set(x.astype("int64"))))
        t_eth, t_zig = self.r.eth_roh["epoch_ns"].to_numpy(dtype="int64"), self.r.zig_roh["epoch_ns"].to_numpy(dtype="int64")
        alt = self.ent.set_index(["zelle", "root_id"])
        zeilen, kand = [], []
        for root_ns, cuts in schnitte.items():
            if len(cuts) != 1:
                raise SystemExit(f"ABBRUCH {self.c}/{self.run}: Root {root_ns} hat je Zelle verschiedene t_dec {cuts}")
            t = cuts[0]
            eth, zig = self.r.eth_roh[t_eth <= t], self.r.zig_roh[t_zig <= t]
            a3 = self.r.a3(eth)
            e = self.entscheidungen(eth, zig, a3)
            # Kandidatenvergleich: eingefroren entscheidbar bis t gegen Praefix
            # beide Seiten nur bis t entscheidbar; Bloecke, deren Blockpause bei t noch laeuft, getrennt ausweisen
            s = self.soll[self.soll["entscheidbar_ns"] <= t].set_index("a3_ns")
            p = a3[a3["entscheidbar_ns"] <= t].set_index("a3_ns")
            offen = a3[a3["entscheidbar_ns"] > t].set_index("a3_ns")
            alle_soll = self.soll.set_index("a3_ns")
            fehlend, neu, geaendert = sorted(set(s.index) - set(p.index)), sorted(set(p.index) - set(s.index)), []
            for x in sorted(set(s.index) & set(p.index)):
                if any(str(s.loc[x, k]) != str(p.loc[x, k]) for k in ("nutzlast", "entscheidbar_ns", "meldungsart")):
                    geaendert.append(x)
            offen_gleich = [x for x in offen.index if x in alle_soll.index
                            and all(str(alle_soll.loc[x, k]) == str(offen.loc[x, k]) for k in ("nutzlast", "entscheidbar_ns", "meldungsart"))]
            offen_anders = [x for x in offen.index if x not in offen_gleich]
            for art, liste, quelle in (("fehlend_im_praefix", fehlend, s), ("neu_im_praefix", neu, p), ("geaendert", geaendert, p),
                                       ("bei_schnitt_noch_nicht_entscheidbar_gleich", offen_gleich, offen),
                                       ("bei_schnitt_noch_nicht_entscheidbar_anders", offen_anders, offen)):
                for x in liste:
                    strom = self.strom_je_t.get(int(x))
                    te = self.ende.get(strom)
                    kand.append({"satz": self.satz, "condition": self.c, "run": self.run, "schnitt_ns": t, "art": art, "a3_ns": int(x),
                                 "a3_id": quelle.loc[x, "a3_id"] if "a3_id" in quelle.columns else "", "nutzlast": quelle.loc[x, "nutzlast"],
                                 "entscheidbar_ns": quelle.loc[x, "entscheidbar_ns"], "strom": strom, "verbindungsende_ns": te,
                                 "verbindungsende_nach_schnitt_s": round((te - t) / 1e9, 3) if te is not None else np.nan})
            for z in self.zellen:
                k = (z, alt[(alt.index.get_level_values(0) == z) & (alt["root_ns"].astype("int64") == root_ns)].index.get_level_values(1))
                for rid in k[1]:
                    o, n = alt.loc[(z, rid)], e.loc[(z, rid)]
                    if o["IDS0"] == "keine_entscheidung":
                        continue
                    abw = [sp for sp in VERGLEICH if self.wert(o, sp) != self.wert(n, sp)]
                    zeilen.append({"satz": self.satz, "zelle": z, "condition": self.c, "run": self.run, "root_id": rid, "root_ns": int(root_ns),
                                   "schnitt_ns": t, "gleich": not abw, "abweichende_spalten": ";".join(abw),
                                   **{f"{sp}_eingefroren": self.wert(o, sp) for sp in VERGLEICH}, **{f"{sp}_praefix": self.wert(n, sp) for sp in VERGLEICH},
                                   "kandidaten_eingefroren_bis_schnitt": len(s), "kandidaten_praefix": len(p),
                                   "kandidaten_fehlend": len(fehlend), "kandidaten_neu": len(neu), "kandidaten_geaendert": len(geaendert)})
        return zeilen, kand


def teil(satz: str, c: str, run: str, aus: Path) -> None:
    ml.ARB = AUS / "arbeit"
    p = Pruefling(satz, c, run)
    st = p.selbsttest()
    arb = aus / "arbeit"
    arb.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([st]).to_csv(arb / f"selbsttest_{satz}_{c}_{run}.csv", index=False, lineterminator="\n")
    if not st["bestanden"]:
        return
    z, k = p.praefix()
    pd.DataFrame(z).to_csv(arb / f"entscheidungen_{satz}_{c}_{run}.csv", index=False, lineterminator="\n")
    pd.DataFrame(k, columns=["satz", "condition", "run", "schnitt_ns", "art", "a3_ns", "a3_id", "nutzlast", "entscheidbar_ns", "strom",
                             "verbindungsende_ns", "verbindungsende_nach_schnitt_s"]).to_csv(arb / f"kandidaten_{satz}_{c}_{run}.csv", index=False, lineterminator="\n")


def ff2s_schnappschuss(aus: Path) -> dict[str, str]:
    return {str(p.relative_to(gm.FF2S)): gm.sha(p) for p in sorted(gm.FF2S.rglob("*")) if p.is_file() and aus not in p.parents
            and (AUS / "arbeit") not in p.parents}


def eltern(aus: Path) -> None:
    t0 = time.time()
    sha_prae = gm.pruefe_praeregistrierung()
    vorher, vorher_ff2s = gm.schnappschuss(), ff2s_schnappschuss(aus)
    ml.ARB = AUS / "arbeit"
    ml.ARB.mkdir(parents=True, exist_ok=True)
    ml.kurzadressen()
    laeufe = []
    for satz, f in TABELLEN.items():
        e = pd.read_csv(f, keep_default_na=False)
        e = e[e["zelle"].str.contains("detektor") & (e["IDS0"] != "keine_entscheidung")]
        laeufe += [(satz, c, r) for c, r in sorted(set(zip(e["condition"], e["run"])))]
    for satz, c, run in laeufe:
        print(f"   {satz} {c}/{run} ...", flush=True)
        p = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--teil", f"{satz}/{c}/{run}", "--aus", str(aus)],
                           cwd=konfig.IDS_ROOT, capture_output=True, text=True)
        if p.returncode != 0:
            raise SystemExit(f"ABBRUCH {satz} {c}/{run}:\n{p.stdout[-2000:]}\n{p.stderr[-4000:]}")

    def sammle(muster: str) -> pd.DataFrame:
        t = [pd.read_csv(f, keep_default_na=False) for f in sorted((aus / "arbeit").glob(muster)) if f.stat().st_size > 2]
        return pd.concat(t, ignore_index=True) if t else pd.DataFrame()

    st = sammle("selbsttest_*.csv")
    gm.schreibe(aus, "selbsttest_volle_laenge.csv", st)
    if not st["bestanden"].astype(str).eq("True").all():
        raise SystemExit("ABBRUCH: Selbsttest volle Laenge nicht in allen Runs bestanden")
    e, k = sammle("entscheidungen_*.csv"), sammle("kandidaten_*.csv")
    gm.schreibe(aus, "praefix_entscheidungen.csv", e)
    gm.schreibe(aus, "praefix_kandidaten_abweichungen.csv", k)
    eindeutig = e.drop_duplicates(["satz", "condition", "run", "root_ns"])
    zus = []
    for satz, g in e.groupby("satz"):
        u = g.groupby(["condition", "run", "root_ns"])["gleich"].apply(lambda x: x.astype(str).eq("True").all())
        ks = k[k["satz"] == satz] if len(k) else pd.DataFrame(columns=["art"])
        zus.append({"satz": satz, "zellen": g["zelle"].nunique(), "entscheidungen": len(g), "entscheidungen_gleich": int(g["gleich"].astype(str).eq("True").sum()),
                    "eindeutige_roots": len(u), "roots_gleich_in_allen_zellen": int(u.sum()),
                    **{f"kandidaten_{art}": int((ks["art"] == art).sum()) for art in ("fehlend_im_praefix", "neu_im_praefix", "geaendert",
                                                                                     "bei_schnitt_noch_nicht_entscheidbar_gleich",
                                                                                     "bei_schnitt_noch_nicht_entscheidbar_anders")}})
    gm.schreibe(aus, "zusammenfassung.csv", pd.DataFrame(zus))
    gm.pruefe_unveraendert(vorher)
    if ff2s_schnappschuss(aus) != vorher_ff2s:
        raise SystemExit("ABBRUCH: Dateien unter ff2_staerkung ausserhalb dieses Laufs veraendert")
    gm.schreibe_manifest(aus, {"skript": "scripts/ff2s_praefix.py", "art": "Diagnose: Kausalitaet (Praefix je Root)", "praeregistrierung_sha256": sha_prae,
                               "eindeutige_roots": int(len(eindeutig)), "laeufe": len(laeufe), "vergleichsspalten": VERGLEICH,
                               "eingaben_sha256": {str(f.relative_to(konfig.BL_ROOT.parent)): gm.sha(f) for f in TABELLEN.values()},
                               "geschuetzte_dateien_unveraendert": len(vorher), "laufzeit_s": round(time.time() - t0, 1)})


def vergleiche(a: Path, b: Path) -> None:
    namen = ["selbsttest_volle_laenge.csv", "praefix_entscheidungen.csv", "praefix_kandidaten_abweichungen.csv", "zusammenfassung.csv"]
    erg = [{"datei": n, "sha_" + a.name: gm.sha(a / n), "sha_" + b.name: gm.sha(b / n), "gleich": gm.sha(a / n) == gm.sha(b / n)} for n in namen]
    df = pd.DataFrame(erg)
    gm.schreibe(AUS, "reproduzierbarkeit.csv", df)
    print(df.to_string(index=False))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--teil", default=None)
    ap.add_argument("--aus", default="lauf1")
    ap.add_argument("--vergleiche", nargs=2, default=None)
    a = ap.parse_args()
    if a.vergleiche:
        vergleiche(AUS / a.vergleiche[0], AUS / a.vergleiche[1])
        return
    aus = Path(a.aus) if Path(a.aus).is_absolute() else AUS / a.aus
    if a.teil:
        satz, c, run = a.teil.split("/")
        teil(satz, c, run, aus)
        return
    eltern(aus)


if __name__ == "__main__":
    main()
