#!/usr/bin/env python3
"""Analyse, Teil 3: Struktur des Ethernet-Verkehrs.

Gegenstueck zu analyze_event_structure.py (Teil 2, Zigbee) fuer die
eth0-Seite. Macht die bisher nur in Notizen behaupteten ETH-Groessen
reproduzierbar - einschliesslich einer, die dort ausdruecklich als
"nicht bestaetigt, muss man pruefen" markiert war (300-s-Cloud-Takt):

    [1] Grundtakt des Hintergrundverkehrs in den Baselines OHNE Client
        (A-/C-Konfigurationen: dort existiert nur der Cloud-Verkehr,
        der ~10-s-Takt ist also dem 443-Kanal zuzuordnen)
    [2] Long-Poll-Leerlaufzyklus auf Port 8444 (Baselines MIT Client):
        Zykluslaenge, Pakete und Bytes je Leerlaufblock
    [3] Cloud-Bursts auf Port 443: Abstaende der Blockanfaenge
        (Pruefung der 300-s-Behauptung aus den Notizen)
    [4] Ereigniszustellung auf 8444: Pakete/Bytes je Zustellblock im
        Vergleich zum Leerlaufzyklus (Beleg fuer "Blockgroesse traegt
        keine Information")
    [5] Versatz manuelles Label -> Beginn des zugehoerigen 8444-Blocks
        (der "ETH-Block beginnt bis X s VOR dem Label"-Wert der
        Fensterbildung, bisher hartkodiert 3,6 s)

Blockbildung: aufeinanderfolgende Pakete desselben Kanals gehoeren zum
selben Block, solange die Luecke unter der jeweiligen Schwelle liegt.
Die Schwellen sind Konventionen (dokumentiert), keine Messungen.

Nur lesen. Ausgabe:
    pipeline_output/analysis/eth_structure.json
    Konsolenreport

Aufruf aus 02_BL_events/:
    python analysis_pipeline/analyze_eth_structure.py
"""
from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import OUTPUT_ROOT, PREPARED_DIR, PREPARED_ETH_DIR

GT = PREPARED_DIR / "ground_truth"
AUSGABE = OUTPUT_ROOT / "analysis" / "eth_structure.json"

NS = 1_000_000_000

# Blockbildungs-Schwellen (Konventionen): Pakete mit kleinerer Luecke
# gehoeren zum selben Block. 8444-Bloecke sind kompakt (<1 s innere
# Luecken), 443-Bloecke koennen laengere TLS-Handshakepausen enthalten.
BLOCK_GAP_8444_S = 2.0
BLOCK_GAP_443_S = 5.0
# Zyklusabstaende oberhalb dieser Schwelle sind keine Takte mehr.
ZYKLUS_MAX_S = 600.0
# Suchfenster fuer den Zustellblock um ein Label bzw. eine Meldung.
SUCHFENSTER_S = 10.0

# Baselines mit laufendem Long-Poll-Client, OHNE App-Phasenwechsel.
# B-SESSION bleibt bewusst draussen: dort wechselt der App-Zustand
# innerhalb der Aufnahme, der Leerlauf ist nicht durchgehend.
IDLE_CLIENT_BASELINES = {"B-B", "B-D", "B-LONG"}
# Baselines ohne Client: nur Cloud-Verkehr.
OHNE_CLIENT_BASELINES = {"B-A", "B-C", "B-LONG-A"}


def kopf(nr: int, text: str) -> None:
    print(f"\n=== [{nr}] {text} " + "=" * max(1, 62 - len(text)))


def stat(werte: list[float], nachkomma: int = 2) -> dict:
    if not werte:
        return {"n": 0}
    return {
        "n": len(werte),
        "min": round(min(werte), nachkomma),
        "median": round(statistics.median(werte), nachkomma),
        "max": round(max(werte), nachkomma),
    }


def lade_eth(condition: str, run: str) -> pd.DataFrame:
    p = PREPARED_ETH_DIR / condition / run / f"{condition}_{run}_ETH0.csv"
    d = pd.read_csv(p, low_memory=False)
    d["t"] = d["epoch_ns"].astype("int64") / NS
    sp = pd.to_numeric(d.tcp_srcport, errors="coerce")
    dp = pd.to_numeric(d.tcp_dstport, errors="coerce")
    d["p8444"] = (sp == 8444) | (dp == 8444)
    d["p443"] = (sp == 443) | (dp == 443)
    return d


def bloecke(zeiten: list[float], laengen: list[int], gap: float) -> list[dict]:
    """Zerlegt eine Zeitreihe in Bloecke; Luecke > gap beginnt einen neuen."""
    out: list[dict] = []
    for t, ln in zip(zeiten, laengen):
        if out and t - out[-1]["ende"] <= gap:
            out[-1]["ende"] = t
            out[-1]["n"] += 1
            out[-1]["bytes"] += ln
        else:
            out.append({"start": t, "ende": t, "n": 1, "bytes": ln})
    return out


def main() -> None:
    run_index = pd.read_csv(PREPARED_DIR / "run_index.csv")
    runs = [(r.condition, r.run) for r in run_index.itertuples() if r.usable]
    # ENTWICKLUNGSSATZ (25.09., nachgezogen wie in Teil 2/4): die
    # GEN-Aufnahmen bleiben aus den ereignisbezogenen Bloecken [4] und [5]
    # draussen -- aus deren Ergebnissen (Zustellbloecke, Blockstart-Versatz)
    # wird der Fenster-Vorlauf in Kapitel "Entwicklung" begruendet.
    api = pd.read_csv(GT / "api_events.csv")
    api = api[(api.kind == "sensor_report")
              & (~api.condition.str.endswith("-GEN"))]
    labels = pd.read_csv(GT / "events.csv")
    labels = labels[(labels.kind == "sensor_event")
                    & (~labels.condition.str.endswith("-GEN"))]
    ergebnis: dict = {}

    # ------------------------------------------------------------------ [1]
    kopf(1, "Grundtakt ohne Client (A-/C-Baselines, nur Cloud-Verkehr)")
    takt_iats: list[float] = []
    takt_443: list[float] = []
    p443_anteil = []
    for c, r in [x for x in runs if x[0] in OHNE_CLIENT_BASELINES]:
        d = lade_eth(c, r)
        iats = d.t.diff().dropna()
        takt_iats += [x for x in iats if 5.0 < x < 20.0]
        # Zusaetzlich REIN auf Port-443-Paketen (25.09.): erst damit ist
        # der Takt direkt dem Cloud-Kanal zugeschrieben, nicht nur ueber
        # den Paketanteil indirekt.
        iats443 = d[d.p443].t.diff().dropna()
        takt_443 += [x for x in iats443 if 5.0 < x < 20.0]
        p443_anteil.append(100.0 * d.p443.mean())
    s = stat(takt_iats)
    s443 = stat(takt_443)
    ergebnis["grundtakt_ohne_client"] = {
        **s, "nur_port443": s443,
        "anteil_port443_prozent": round(statistics.median(p443_anteil), 1)}
    print(f"   IATs im 5-20-s-Band (alle Pakete): n={s['n']}  "
          f"median {s['median']} s  ({s['min']}-{s['max']} s)")
    print(f"   IATs im 5-20-s-Band (nur 443):     n={s443['n']}  "
          f"median {s443['median']} s  ({s443['min']}-{s443['max']} s)")
    print(f"   Anteil Port-443-Pakete in diesen Runs: "
          f"{ergebnis['grundtakt_ohne_client']['anteil_port443_prozent']} %")

    # ------------------------------------------------------------------ [2]
    kopf(2, "Long-Poll-Leerlaufzyklus (8444, Baselines mit Client)")
    zyklus: list[float] = []
    idle_n: list[float] = []
    idle_bytes: list[float] = []
    for c, r in [x for x in runs if x[0] in IDLE_CLIENT_BASELINES]:
        d = lade_eth(c, r)
        lp = d[d.p8444]
        bl = bloecke(list(lp.t), list(lp.frame_len.astype(int)),
                     BLOCK_GAP_8444_S)
        zyklus += [b2["start"] - b1["start"] for b1, b2 in zip(bl, bl[1:])
                   if b2["start"] - b1["start"] < ZYKLUS_MAX_S]
        idle_n += [b["n"] for b in bl]
        idle_bytes += [b["bytes"] for b in bl]
    ergebnis["longpoll_zyklus"] = stat(zyklus)
    ergebnis["longpoll_idle_pakete"] = stat(idle_n, 0)
    ergebnis["longpoll_idle_bytes"] = stat(idle_bytes, 0)
    s = ergebnis["longpoll_zyklus"]
    print(f"   Zyklus (Blockanfang->Blockanfang): n={s['n']}  "
          f"median {s['median']} s  ({s['min']}-{s['max']} s)")
    print(f"   Pakete je Leerlaufblock: median "
          f"{ergebnis['longpoll_idle_pakete']['median']}, "
          f"Bytes median {ergebnis['longpoll_idle_bytes']['median']}")

    # ------------------------------------------------------------------ [3]
    kopf(3, "Cloud-Bursts auf 443 (alle Baselines) - 300-s-Behauptung")
    abstaende: list[float] = []
    for c, r in [x for x in runs
                 if x[0] in IDLE_CLIENT_BASELINES | OHNE_CLIENT_BASELINES]:
        d = lade_eth(c, r)
        cl = d[d.p443]
        bl = bloecke(list(cl.t), list(cl.frame_len.astype(int)),
                     BLOCK_GAP_443_S)
        # Nur groessere Bursts: der 10-s-Keepalive-Takt (Block [1]) soll
        # hier nicht mitzaehlen, sonst misst man ihn doppelt.
        gross = [b for b in bl if b["n"] >= 10]
        abstaende += [b2["start"] - b1["start"]
                      for b1, b2 in zip(gross, gross[1:])
                      if b2["start"] - b1["start"] < 3600]
    s = stat(abstaende, 1)
    ergebnis["cloud_burst_abstand"] = s
    print(f"   Abstaende groesserer 443-Bursts (>=10 Pakete): n={s['n']}  "
          f"median {s['median']} s  ({s['min']}-{s['max']} s)")
    print("   -> Bewertung der 300-s-Notiz siehe Konsolenwerte; die Notiz "
          "galt als unbestaetigt.")

    # ------------------------------------------------------------------ [4]
    kopf(4, "Ereigniszustellung auf 8444 vs. Leerlaufzyklus")
    zustell_n: list[float] = []
    zustell_bytes: list[float] = []
    ev_runs = sorted({(c, r) for c, r in zip(api.condition, api.run)}
                     & set(runs) - {(c, r) for c, r in runs
                                    if c in IDLE_CLIENT_BASELINES})
    for c, r in ev_runs:
        d = lade_eth(c, r)
        lp = d[d.p8444]
        bl = bloecke(list(lp.t), list(lp.frame_len.astype(int)),
                     BLOCK_GAP_8444_S)
        zeiten = api[(api.condition == c) & (api.run == r)] \
            .received_epoch_ns.astype("int64") / NS
        for t in zeiten:
            passend = [b for b in bl
                       if b["start"] - SUCHFENSTER_S <= t <= b["ende"] + 1.0]
            if passend:
                b = min(passend, key=lambda b: abs(b["start"] - t))
                zustell_n.append(b["n"])
                zustell_bytes.append(b["bytes"])
    ergebnis["zustellung_pakete"] = stat(zustell_n, 0)
    ergebnis["zustellung_bytes"] = stat(zustell_bytes, 0)
    print(f"   Pakete je Zustellblock:  median "
          f"{ergebnis['zustellung_pakete']['median']} "
          f"({ergebnis['zustellung_pakete']['min']}-"
          f"{ergebnis['zustellung_pakete']['max']})")
    print(f"   Leerlauf zum Vergleich:  median "
          f"{ergebnis['longpoll_idle_pakete']['median']} "
          f"({ergebnis['longpoll_idle_pakete']['min']}-"
          f"{ergebnis['longpoll_idle_pakete']['max']})")
    print("   -> ueberlappen die Bereiche, traegt die Blockgroesse allein "
          "keine Ereignisinformation")

    # ------------------------------------------------------------------ [5]
    kopf(5, "Versatz Label -> Beginn des 8444-Zustellblocks")
    # Zuordnung ueber die Bewertungsreferenz statt "naechster Block zum
    # Label": massgeblich ist der Block, der die TATSAECHLICHE Zustellung
    # des Ereignisses enthaelt. Ein nearest-Ansatz wuerde bei dicht
    # aufeinanderfolgenden Ereignissen (Open -> induzierter Shock) den
    # Block des vorherigen Ereignisses erwischen.
    ev = pd.read_csv(GT / "eval_events.csv")
    ev = ev[(ev.origin == "labeled")
            & (~ev.condition.str.endswith("-GEN"))]
    versatz: list[float] = []
    for c, r in ev_runs:
        d = lade_eth(c, r)
        lp = d[d.p8444]
        bl = bloecke(list(lp.t), list(lp.frame_len.astype(int)),
                     BLOCK_GAP_8444_S)
        for e in ev[(ev.condition == c) & (ev.run == r)].itertuples():
            t_label = int(e.label_epoch_ns) / NS
            t_zustell = int(e.event_epoch_ns) / NS
            passend = [b for b in bl if b["start"] <= t_zustell <= b["ende"]]
            if passend:
                versatz.append(round(passend[0]["start"] - t_label, 3))
    s = stat(versatz)
    ergebnis["label_blockstart_versatz"] = s
    vorlauf = round(max(0.0, -(s.get("min") or 0.0)), 2)
    ergebnis["block_vorlauf_max_s"] = vorlauf
    print(f"   n={s['n']}  median {s['median']} s  ({s['min']} bis {s['max']} s)")
    print(f"-> Zustellblock beginnt bis {vorlauf} s VOR dem Label "
          f"(Fensterbildungs-Vorlauf; Notizwert war 3,6 s)")

    # ------------------------------------------------------------------ [6]
    kopf(6, "Paketraten je Konfiguration, nach Port aufgeschluesselt")
    # Belegt die Mechanismen hinter den Gesamtraten von Teil 1: der Client
    # traegt den 8444-Anteil, die offene App erhoeht den Cloud-Verkehr.
    def konfiguration(condition: str) -> str:
        if condition == "B-LONG-A":
            return "A"
        if condition in ("B-LONG", "B-SESSION", "E-COMBI") \
                or condition.endswith("-GEN"):
            return "B"
        return condition.rsplit("-", 1)[-1]

    ri = pd.read_csv(PREPARED_DIR / "run_index.csv")
    dauer = {(r.condition, r.run): (int(r.valid_to_ns) - int(r.valid_from_ns)) / NS
             for r in ri.itertuples() if r.usable}
    je_cfg: dict[str, dict[str, list[float]]] = {}
    for c, r in runs:
        d = lade_eth(c, r)
        cfg = konfiguration(c)
        ziel = je_cfg.setdefault(cfg, {"p443": [], "p8444": [], "rest": []})
        sek = dauer[(c, r)]
        ziel["p443"].append(int(d.p443.sum()) / sek)
        ziel["p8444"].append(int(d.p8444.sum()) / sek)
        ziel["rest"].append(int((~d.p443 & ~d.p8444).sum()) / sek)
    ergebnis["raten_je_konfiguration"] = {}
    for cfg in ("A", "B", "C", "D"):
        if cfg not in je_cfg:
            continue
        z = je_cfg[cfg]
        ergebnis["raten_je_konfiguration"][cfg] = {
            "n_runs": len(z["p443"]),
            "p443": round(statistics.median(z["p443"]), 2),
            "p8444": round(statistics.median(z["p8444"]), 2),
            "rest": round(statistics.median(z["rest"]), 2),
        }
        e = ergebnis["raten_je_konfiguration"][cfg]
        print(f"   {cfg}: 443 {e['p443']:>5}/s   8444 {e['p8444']:>5}/s   "
              f"Rest {e['rest']:>5}/s   ({e['n_runs']} Runs)")

    AUSGABE.parent.mkdir(parents=True, exist_ok=True)
    with AUSGABE.open("w", encoding="utf-8") as fh:
        json.dump(ergebnis, fh, ensure_ascii=False, indent=2)
    print(f"\ngeschrieben: {AUSGABE}")


if __name__ == "__main__":
    main()
