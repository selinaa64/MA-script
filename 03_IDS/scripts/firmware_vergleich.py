#!/usr/bin/env python3
"""Veraenderung des Controller-Verkehrs ueber die Aufnahmezeitraeume (Firmware-Vergleich), 03.11.2026.

Reproduziert die Zahlen, die am 02.11.2026 bei der E1-Auswertung auffielen (DOKU_FF2.md E.20):
nach der Controller-Aktualisierung sind alle 8444-Nutzlasten kleiner und der 443-Hintergrund-
verkehr ist duenner. Das Skript vergleicht drei Zeitraeume anhand der aufbereiteten Paketdaten
und der Client-Logs, ohne eine Regel, Tabelle oder Schwelle zu aendern:
    entwicklung  B/D-Aufnahmen des Entwicklungssatzes (14.08.-15.09.2026, Firmware 10.35.5876-5372)
    e7           E-V-B run01/run03 (22.10./29.10.2026)
    e1           E-C-B run01-run03 (02.11.2026, Firmware 10.36.6123-5928 laut App)
    eu           E-U-B run01 (02.11.2026), nur wenn im Run-Index
Holdout und Stresstest (E-W-B-GEN, E-COMBI) werden nicht gelesen.
Vier Messungen:
    1. 8444-Nutzlast vom Controller je Referenzklasse (Zustellbloecke): Entwicklung aus
       problem_b/a3/kandidaten_gt.csv, FF2-Laeufe aus output/<e7|e1|eu>/*/holdoutpfad/a3_kandidaten.csv
    2. Leere Long-Poll-Antwort (haeufigster 8444-Block vom Controller je Lauf) direkt aus den
       aufbereiteten eth0-Paketen; Blockgrenze = Blockpause tcp_8444 aus baseline_bezug.json;
       dazu die Periode des Leerlaufzyklus (Aufbau -> Subscribe -> leere Antwort -> naechster Aufbau)
    3. 443-Hintergrundverkehr je Lauf: Pakete/min, groesste Luecke, Median-Abstand, SYN/h
    4. Client-Log: Subscription-Praefix, Laenge der Klartextobjekte je Dienst (JSON ohne
       Leerzeichen), Felddifferenz des VibrationSensor-Objekts gegen E-W-B run01,
       Systemmeldungen zu Softwareaktualisierungen
Ausgaben: 03_IDS/output/firmware/fw_*.csv und manifest.json. Aufruf aus 03_IDS/:
    python scripts/firmware_vergleich.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ids import konfig  # noqa: E402

OUT = konfig.OUTPUT_DIR / "firmware"
BL = konfig.BL_ROOT
PREPARED_ETH = konfig.PREPARED_ETH_DIR
RUN_INDEX = konfig.RUN_INDEX
KANDIDATEN_GT = BL / "pipeline_output" / "problem_b" / "a3" / "kandidaten_gt.csv"
BEZUG = BL / "pipeline_output" / "analysis_new" / "baseline" / "baseline_bezug.json"
DATASET = konfig.DATASET_ROOT
NS = 1_000_000_000
AUSGESCHLOSSEN = {"E-W-B-GEN", "E-COMBI"}
FF2 = {"E-V-B": "e7", "E-C-B": "e1", "E-U-B": "eu"}
# Versionen laut SoftwareUpdate-Meldungen der Client-Logs (fw_clientlog.csv, Spalten sw_*), Stand 04.11.2026:
#   B-LONG (19.08.):  installiert 10.35.5820-5158; 10.35.5876-5372 empfangen 19.08. 10:24 UTC, activationDate 26.08. 10:24 UTC
#                     (Praefixwechsel g5891k2l2 -> g5ika84md zwischen E-W-B run03 09:17 UTC und E-W-D run02 13:15 UTC;
#                     E-V-B run01 meldet 10.35.5876-5372 als installiert)
#   E-V-B run01 (22.10.): installiert 10.35.5876-5372; 10.36.6123-5928 empfangen 22.10. 11:11 UTC, activationDate 29.10. 11:11 UTC
#                     = Ankuendigung, Aktivierung nicht protokolliert (dasselbe Log meldet 10.36.6098-5807 mit activationDate
#                     13.10., am 22.10. nicht installiert). Belegt: E-V-B run03 (Ende 29.10. 09:34 UTC) alter Verkehr,
#                     E-C-B (02.11.) neuer Verkehr, Praefixwechsel -> g6nieim25 dazwischen, Version laut App-Anzeige.
FW_VERSION = {"entwicklung": "10.35.5820-5158 bis 26.08. (activationDate 10:24 UTC, Praefixwechsel), danach 10.35.5876-5372 (Client-Log B-LONG, E-V-B run01)",
              "e7": "10.35.5876-5372 (Client-Log E-V-B run01: installiert; 10.36.6123-5928 zur Aktivierung 29.10. 11:11 UTC angekuendigt, Aktivierung nicht protokolliert)",
              "e1": "10.36.6123-5928 (App-Anzeige Selina 02.11.; Aktivierungszeitpunkt zwischen 29.10. 09:34 UTC und 02.11. nicht protokolliert, Praefixwechsel)",
              "eu": "10.36.6123-5928 (wie e1)"}
REFERENZLAUF_JSON = ("E-W-B", "run01")
DIENSTE = ("ShutterContact", "VibrationSensor", "LatestMotion")
SYSTEMDIENSTE = ("SoftwareUpdate",)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def gruppe(condition: str) -> str | None:
    if condition in AUSGESCHLOSSEN:
        return None
    if condition in FF2:
        return FF2[condition]
    if condition.endswith(("-B", "-D")) or condition in ("B-LONG", "B-SESSION"):
        return "entwicklung"
    return None            # A/C: kein lokaler Pfad; 443 wird trotzdem in Teil 3 mitgefuehrt (eigene Gruppe)


def gruppe443(condition: str) -> str | None:
    g = gruppe(condition)
    if g is None and condition not in AUSGESCHLOSSEN:
        return "entwicklung_ac"
    return g


def laeufe() -> pd.DataFrame:
    ri = pd.read_csv(RUN_INDEX, keep_default_na=False)
    ri = ri[ri["usable"].astype(str) == "True"].copy()
    ri["gruppe"] = ri["condition"].map(gruppe)
    ri["gruppe443"] = ri["condition"].map(gruppe443)
    ri["datum"] = pd.to_datetime(ri["valid_from_ns"].astype("int64"), unit="ns").dt.strftime("%Y-%m-%d")
    ri["dauer_h"] = ri["valid_duration_s"].astype(float) / 3600
    return ri[ri["gruppe443"].notna()].reset_index(drop=True)


def eth_datei(condition: str, run: str) -> Path | None:
    d = PREPARED_ETH / condition / run
    k = sorted(d.glob("*ETH0*.csv")) if d.exists() else []
    return k[0] if k else None


# ------------------------------------------------------------------ Teil 1: Nutzlast je Referenzklasse
KLASSE = {"ziel:window_open": "window_open", "ziel:window_close": "window_close", "ziel:motion": "motion", "ziel:shock": "shock",
          "folge_restore": "folge_restore", "folge_induziert": "folge_induziert", "baseline": "ohne_referenz", "ohne_referenz": "ohne_referenz"}


def nutzlast_je_klasse(ri: pd.DataFrame) -> pd.DataFrame:
    rows = []
    g = pd.read_csv(KANDIDATEN_GT, keep_default_na=False)
    g = g[(g["rolle"].astype(str) != "holdout") & ~g["condition"].isin(AUSGESCHLOSSEN)] if "rolle" in g else g
    g = g.drop_duplicates(["kandidat_id"])
    for (typ, n), k in g.groupby(["gt_typ", "nutzlast_vom"]).size().items():
        rows.append({"gruppe": "entwicklung", "klasse": KLASSE.get(str(typ), str(typ)), "nutzlast_vom": int(n), "n": int(k),
                     "quelle": "problem_b/a3/kandidaten_gt.csv"})
    for cond, kuerzel in FF2.items():
        gesehen: set[str] = set()      # ein Lauf nur einmal, auch wenn er in mehreren Ausgabeordnern liegt (e7/E-V-B und e7/E-V-B_run03)
        for d in sorted((konfig.OUTPUT_DIR / kuerzel).glob(f"{cond}*")):
            p = d / "holdoutpfad" / "a3_kandidaten.csv"
            if not p.exists():
                continue
            a = pd.read_csv(p, keep_default_na=False)
            a = a[a["variante"] == a["variante"].iloc[0]].drop_duplicates(["kandidat_id"])
            a = a[~a["run"].astype(str).isin(gesehen)]
            gesehen.update(a["run"].astype(str).unique())
            for (run, kl, n), k in a.groupby(["run", "gt_klasse", "nutzlast_vom"]).size().items():
                rows.append({"gruppe": kuerzel, "run": run, "klasse": KLASSE.get(str(kl), str(kl)), "nutzlast_vom": int(n), "n": int(k),
                             "quelle": str(p.relative_to(konfig.OUTPUT_DIR))})
    t = pd.DataFrame(rows)
    # Vergleichstabelle: je Klasse und Gruppe der haeufigste Wert (nur echte Zustellbloecke, ohne Fehlerschleife 1630 und leere Antworten)
    z = t[~t["klasse"].isin(["ohne_referenz"]) & ~t["klasse"].str.startswith("ziel_unsicher") & (t["nutzlast_vom"] != FEHLERANTWORT_B)]
    haupt = (z.groupby(["gruppe", "klasse", "nutzlast_vom"])["n"].sum().reset_index()
             .sort_values(["gruppe", "klasse", "n"], ascending=[True, True, False]).drop_duplicates(["gruppe", "klasse"]))
    piv = haupt.pivot(index="klasse", columns="gruppe", values="nutzlast_vom").astype("Int64")
    for g_ in [c for c in piv.columns if c != "entwicklung"]:
        piv[f"diff_{g_}_minus_entwicklung"] = piv[g_] - piv["entwicklung"]
    return t, piv.reset_index()


# ------------------------------------------------------------------ Teil 2: leere Long-Poll-Antwort und Teil 3: 443-Hintergrund
FEHLERANTWORT_B = 1630      # Fehlerantwortblock der Fehlerschleife nach Abonnementverfall (E7, B-LONG)


def paketmessung(ri: pd.DataFrame, blockpause_s: float, zyklus: tuple[int, int, int]) -> tuple[pd.DataFrame, pd.DataFrame]:
    zyklus_aufbau, zyklus_subscribe, zyklus_leer = zyklus
    leer, hinter = [], []
    for _, r in ri.iterrows():
        p = eth_datei(r["condition"], r["run"])
        if p is None:
            continue
        e = pd.read_csv(p, keep_default_na=False, usecols=["epoch_ns", "ip_src", "ip_dst", "tcp_srcport", "tcp_dstport", "tcp_stream", "tcp_flags", "tcp_len"])
        t = e["epoch_ns"].astype("int64").to_numpy()
        fl = np.array([int(x, 16) if x else 0 for x in e["tcp_flags"].astype(str)], dtype=np.int64)
        tlen = pd.to_numeric(e["tcp_len"], errors="coerce").fillna(0).to_numpy(dtype="int64")
        basis = {"gruppe": r["gruppe443"], "condition": r["condition"], "run": r["run"], "datum": r["datum"], "dauer_h": round(r["dauer_h"], 3)}
        # --- 443
        p443 = ((e["tcp_srcport"].astype(str) == konfig.PORT_A2) | (e["tcp_dstport"].astype(str) == konfig.PORT_A2)).to_numpy()
        t443 = np.sort(t[p443])
        gaps = np.diff(t443) / NS if len(t443) > 1 else np.array([])
        syn = p443 & ((fl & 0x12) == 0x02) & (e["ip_src"] == konfig.CONTROLLER_IP).to_numpy()
        vom_c = p443 & (e["ip_src"] == konfig.CONTROLLER_IP).to_numpy()
        dauer_min = r["dauer_h"] * 60
        hinter.append({**basis, "pakete_443": int(p443.sum()), "pakete_443_je_min": round(p443.sum() / dauer_min, 2) if dauer_min else np.nan,
                       "groesste_luecke_443_s": round(float(gaps.max()), 2) if len(gaps) else np.nan,
                       "median_abstand_443_s": round(float(np.median(gaps)), 3) if len(gaps) else np.nan,
                       "luecken_ueber_30s": int((gaps > 30).sum()), "anteil_vom_controller": round(float(vom_c.sum() / max(p443.sum(), 1)), 3),
                       "syn_443_controller_je_h": round(float(syn.sum() / r["dauer_h"]), 2) if r["dauer_h"] else np.nan,
                       "bytes_443_je_h": int(tlen[p443].sum() / r["dauer_h"]) if r["dauer_h"] else 0})
        # --- 8444 leere Antwort: Bloecke der Controller->Client-Nutzlast je TCP-Verbindung
        if r["gruppe"] is None:
            continue
        c2k = ((e["ip_src"] == konfig.CONTROLLER_IP).to_numpy() & (e["tcp_srcport"].astype(str) == konfig.PORT_A3).to_numpy() & (tlen > 0))
        d = pd.DataFrame({"t": t[c2k], "stream": e["tcp_stream"].to_numpy()[c2k], "len": tlen[c2k]}).sort_values(["stream", "t"])
        bloecke = []                       # (Startzeit, Nutzlastsumme) je Block
        for _, s in d.groupby("stream"):
            tt, ll = s["t"].to_numpy(), s["len"].to_numpy()
            start = 0
            for i in range(1, len(tt) + 1):
                if i == len(tt) or (tt[i] - tt[i - 1]) / NS > blockpause_s:
                    bloecke.append((int(tt[start]), int(ll[start:i].sum())))
                    start = i
        bloecke.sort()
        summen = [b for _, b in bloecke]
        cnt = Counter(summen)
        # Leerlaufzyklus laut Bezug (Controller-Seite): Aufbau 4226, Subscribe-Antwort 781, leere Long-Poll-Antwort 787.
        # Die leere Antwort der jeweiligen Aufnahme = haeufigster Block < 1000 B, der weder Aufbau, Subscribe
        # noch Fehlerantwort (1630) ist; so wird 787 (Entwicklung, E7) bzw. 760 (E1) ohne Vorgabe gefunden.
        kandidaten_leer = [(b, n) for b, n in cnt.most_common() if b < 1000 and b not in (zyklus_aufbau, zyklus_subscribe, FEHLERANTWORT_B)]
        syn8444 = int((((fl & 0x12) == 0x02) & (e["tcp_dstport"].astype(str) == konfig.PORT_A3).to_numpy() & (e["ip_src"] == konfig.CLIENT_IP).to_numpy()).sum())
        # Periode des Leerlaufzyklus: Abstand zweier Aufbaubloecke (4226), zwischen denen genau Subscribe-Antwort (781)
        # und die leere Antwort dieser Aufnahme (787 bzw. 760) liegen; zeitlich sortiert ueber alle Verbindungen.
        leer_b = kandidaten_leer[0][0] if kandidaten_leer else None
        auf = [i for i, (_, b) in enumerate(bloecke) if b == zyklus_aufbau]
        perioden = [(bloecke[j][0] - bloecke[i][0]) / NS for i, j in zip(auf, auf[1:])
                    if j - i == 3 and summen[i + 1] == zyklus_subscribe and summen[i + 2] == leer_b]
        leer.append({**basis, "bloecke_8444_vom_controller": len(summen), "aufbauten_8444_client": syn8444,
                     "leerzyklus_n": len(perioden), "leerzyklus_median_s": round(float(np.median(perioden)), 2) if perioden else np.nan,
                     "aufbau_block_n": cnt.get(zyklus_aufbau, 0), "subscribe_block_n": cnt.get(zyklus_subscribe, 0),
                     "leere_antwort_bezug_n": cnt.get(zyklus_leer, 0), "fehlerantwort_1630_n": cnt.get(FEHLERANTWORT_B, 0),
                     "leere_antwort_b": kandidaten_leer[0][0] if kandidaten_leer else np.nan, "leere_antwort_n": kandidaten_leer[0][1] if kandidaten_leer else 0,
                     "haeufigste_bloecke": ";".join(f"{b}:{n}" for b, n in cnt.most_common(6))})
    return pd.DataFrame(leer), pd.DataFrame(hinter)


# ------------------------------------------------------------------ Teil 4: Client-Log
def objekte(pfad: Path):
    for line in pfad.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            o = json.loads(line)
        except Exception:  # noqa: BLE001
            continue
        for r in o.get("response", [{}])[0].get("result", []):
            yield r


def struktur(o, p=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from struktur(v, p + "/" + k)
    else:
        yield p, (len(str(o)) if not isinstance(o, (int, float, bool)) else o)


def clientlog(ri: pd.DataFrame) -> pd.DataFrame:
    rows, referenz = [], {}
    for _, r in ri[ri["gruppe"].notna()].iterrows():
        treffer = sorted(p for p in DATASET.glob(f"*/{r['condition']}/{r['run']}") if p.is_dir())
        if not treffer:
            continue
        d = treffer[0]
        jsonl = sorted(d.glob("longpoll_events*.jsonl"))
        if not jsonl:
            continue
        praefixe, laengen, sysmeld, vib_obj, sensitivity = set(), {}, Counter(), None, ""
        sw = {k: set() for k in ("swInstalledVersion", "swUpdateAvailableVersion", "updateReceived", "activationDate")}
        for log in list(d.glob("longpoll_process*.log")) + list(d.glob("longpoll_prozess*.log")):
            for z in log.read_text(encoding="utf-8", errors="replace").splitlines():
                if "Subscription ID:" in z:
                    praefixe.add(z.split("Subscription ID:")[1].strip().rsplit("-", 1)[0])
        for j in jsonl:
            for o in objekte(j):
                svc = str(o.get("path", "")).split("/")[-1]
                if svc in DIENSTE:
                    laengen.setdefault(svc, set()).add(len(json.dumps(o, separators=(",", ":"), ensure_ascii=False)))
                    if svc == "VibrationSensor" and vib_obj is None:
                        vib_obj = o
                        sensitivity = str(o.get("state", {}).get("sensitivity", ""))
                elif svc in SYSTEMDIENSTE:
                    st = o.get("state", {})
                    sysmeld[str(st.get("swUpdateState", "?"))] += 1
                    for k in ("swInstalledVersion", "swUpdateAvailableVersion"):
                        if st.get(k):
                            sw[k].add(str(st[k]))
                    akt = st.get("swActivationDate", {}) if isinstance(st.get("swActivationDate"), dict) else {}
                    for k in ("updateReceived", "activationDate"):
                        if akt.get(k):
                            sw[k].add(str(akt[k]))
        rows.append({"gruppe": r["gruppe"], "condition": r["condition"], "run": r["run"], "datum": r["datum"],
                     "subscription_praefix": ";".join(sorted(praefixe)),
                     **{f"json_laenge_{s}": ";".join(str(x) for x in sorted(laengen.get(s, ()))) for s in DIENSTE},
                     "vibrationsensor_sensitivity": sensitivity,
                     "softwareupdate_meldungen": ";".join(f"{k}:{v}" for k, v in sorted(sysmeld.items())),
                     **{f"sw_{k}": ";".join(sorted(v)) for k, v in sw.items()}, "_vib": vib_obj})
        if (r["condition"], r["run"]) == REFERENZLAUF_JSON:
            referenz = dict(struktur(vib_obj)) if vib_obj else {}
    t = pd.DataFrame(rows)
    diffs = []
    for _, z in t.iterrows():
        s = dict(struktur(z["_vib"])) if isinstance(z["_vib"], dict) else {}
        neu = sorted(set(s) - set(referenz))
        weg = sorted(set(referenz) - set(s))
        laenger = sorted(k for k in set(s) & set(referenz) if isinstance(s[k], int) and isinstance(referenz[k], int) and s[k] != referenz[k] and not k.endswith("/id"))
        diffs.append("; ".join(x for x in [f"neu:{','.join(neu)}" if neu else "", f"weg:{','.join(weg)}" if weg else "",
                                            f"laenge:{','.join(f'{k}({referenz[k]}->{s[k]})' for k in laenger)}" if laenger else ""] if x) or "gleich")
    t["vibrationsensor_felder_gegen_referenz"] = diffs
    return t.drop(columns=["_vib"])


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    ri = laeufe()
    bezug = json.loads(BEZUG.read_text(encoding="utf-8"))
    bp = bezug.get("blockpause_s", bezug.get("blockpause", {}))
    blockpause = float(bp["tcp_8444"]) if isinstance(bp, dict) and "tcp_8444" in bp else 0.2371373706
    print(f"Firmware-Vergleich: {len(ri)} Laeufe, Blockpause tcp_8444 = {blockpause:.4f} s")

    zyklus_text = str(bezug.get("leerlauf_zyklus", "4226|1551 > 781|1457 > 787|31"))
    zyklus = tuple(int(teil.strip().split("|")[0]) for teil in zyklus_text.split(">"))
    print(f"   Leerlaufzyklus laut Bezug (Controller-Seite): {zyklus}")
    nutz, nutz_piv = nutzlast_je_klasse(ri)
    leer, hinter = paketmessung(ri, blockpause, zyklus)
    cl = clientlog(ri)

    def schreibe(name, df):
        df.to_csv(OUT / name, index=False, encoding="utf-8", lineterminator="\n")
        print(f"   geschrieben: output/firmware/{name} ({len(df)} Zeilen)")

    schreibe("fw_nutzlast_klassen.csv", nutz)
    schreibe("fw_nutzlast_vergleich.csv", nutz_piv)
    schreibe("fw_leere_antwort_8444.csv", leer)
    schreibe("fw_hintergrund_443.csv", hinter)
    schreibe("fw_clientlog.csv", cl)
    # Zusammenfassung je Gruppe
    zs = []
    for g_, h in hinter.groupby("gruppe"):
        le = leer[leer["gruppe"] == g_] if len(leer) else pd.DataFrame()
        c = cl[cl["gruppe"] == g_] if len(cl) else pd.DataFrame()
        zs.append({"gruppe": g_, "laeufe": len(h), "datum_von": h["datum"].min(), "datum_bis": h["datum"].max(),
                   "firmware": FW_VERSION.get(g_, "wie entwicklung (Konfiguration A/C)"),
                   "pakete_443_je_min_median": round(float(h["pakete_443_je_min"].median()), 2),
                   "groesste_luecke_443_s_median": round(float(h["groesste_luecke_443_s"].median()), 2),
                   "groesste_luecke_443_s_max": round(float(h["groesste_luecke_443_s"].max()), 2),
                   "syn_443_controller_je_h_median": round(float(h["syn_443_controller_je_h"].median()), 2),
                   "leere_antwort_8444_b": ";".join(str(int(x)) for x in sorted(le["leere_antwort_b"].dropna().unique())) if len(le) else "",
                   "vibrationsensor_sensitivity": ";".join(sorted(set(x for x in c.get("vibrationsensor_sensitivity", pd.Series(dtype=str)) if x))) if len(c) else "",
                   "subscription_praefixe": ";".join(sorted(set(p for s in c.get("subscription_praefix", pd.Series(dtype=str)) for p in str(s).split(";") if p))) if len(c) else "",
                   "json_laenge_vibrationsensor": ";".join(sorted(set(x for s in c.get("json_laenge_VibrationSensor", pd.Series(dtype=str)) for x in str(s).split(";") if x), key=int)) if len(c) else ""})
    zsd = pd.DataFrame(zs)
    schreibe("fw_zusammenfassung.csv", zsd)
    eingaben = {str(p.relative_to(BL)): sha(p) for p in [RUN_INDEX, KANDIDATEN_GT, BEZUG]}
    (OUT / "manifest.json").write_text(json.dumps({"skript": "scripts/firmware_vergleich.py", "blockpause_tcp_8444_s": blockpause, "leerlauf_zyklus": zyklus_text,
                                                   "gruppen": FW_VERSION, "ausgeschlossen": sorted(AUSGESCHLOSSEN), "eingaben_sha256": eingaben,
                                                   "hinweis": "Beschreibende Messung; keine Regel, Tabelle oder Schwelle wird geaendert."},
                                                  indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    pd.set_option("display.width", 250)
    print("\n   Nutzlast vom Controller je Referenzklasse (haeufigster Wert):")
    print(nutz_piv.to_string(index=False).replace("\n", "\n      "))
    print("\n   Zusammenfassung je Gruppe:")
    print(zsd.to_string(index=False).replace("\n", "\n      "))


if __name__ == "__main__":
    main()
