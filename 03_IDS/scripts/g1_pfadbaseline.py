#!/usr/bin/env python3
"""G1: Path-only-Vergleich (Informations-/Ablationsvergleich) auf E0, vorbereitet fuer E7 (nur lesend).

Aufruf aus 03_IDS/:  python scripts/g1_pfadbaseline.py
Eingaben: prepared/{eth,zigbee} der 27 B/D-Runs, dataset/**/longpoll_events*.jsonl (Referenz
der Fehlerantworten), api_events.csv (Zustellbursts), output/e0_entscheidungen.csv.
Ausgaben unter output/g1/: g1_zeitanteile.csv (je Run), g1_episoden.csv, g1_latenz.csv
(B-LONG: erste Fehlerantwort -> fehlerschleife), g1_ereignisbezug.csv (je Entscheidung),
g1_ereignisbezug_zusammenfassung.csv, g1_zusammenfassung.csv, thesis/tab_g1_*.tex.
Liegt output/e7/E-V-B/e7_phasen.csv vor, werden dieselben Kennzahlen je E7-Phase gerechnet
(g1_e7_phasen.csv, g1_e7_episoden.csv); liegt e7_entscheidungen.csv vor, zusaetzlich der
ereignisbezogene Vergleich je Phase (g1_e7_ereignisbezug.csv, _zusammenfassung.csv:
Pfadzustand, A1-Meldung, A3-Signatur, IDS0, IDS1, Empfangsreferenz getrennt). Beides ist
heute (21.10.2026) noch nicht der Fall.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ids import e7, g1, konfig  # noqa: E402
from ids.eingaben import a3_oracle, client_zyklen, eth_frames, runs, zigbee_frames  # noqa: E402
from ids.zustand import Zustand  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_thesis_material import tex  # noqa: E402

OUT = konfig.OUTPUT_DIR / "g1"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    r = runs()
    api = a3_oracle(r)
    ent = pd.read_csv(konfig.OUTPUT_DIR / "e0_entscheidungen.csv", keep_default_na=False)
    zust, zeit_rows, ep_rows, lat_rows, phasen_rows = {}, [], [], [], []
    for _, run in r.iterrows():
        key = (run["condition"], run["run"])
        z = Zustand(eth_frames(*key), zigbee_frames(*key))
        zust[key] = z
        von, bis = int(run["valid_from_ns"]), int(run["valid_to_ns"])
        d = e7.run_verzeichnis(*key)
        zyk = e7.lies_clientlog(d)
        verlauf = g1.verlauf_a3_pfad(z, von, bis)
        still = g1.verlauf_eth0_still(z, von, bis)
        api_ns = api[(api["condition"] == key[0]) & (api["run"] == key[1])]["a3_ns"].to_numpy(dtype="int64")
        ep = g1.episoden(verlauf, von, zyk, api_ns, *key)
        ep_rows += ep
        zt = g1.zeitanteile(verlauf, still, von, bis)
        zeit_rows.append({"condition": key[0], "run": key[1], "aufnahmeart": run["aufnahmeart"], **zt,
                          "episoden_nicht_aktiv": len(ep), "episoden_betrieb": sum(e["lage"] == "betrieb" for e in ep),
                          "episoden_betrieb_ursachen": ";".join(e["ursache"] for e in ep if e["lage"] == "betrieb"),
                          "fehlerantworten_im_log": int(zyk["fehlerantwort"].sum()) if len(zyk) else 0})
        lat = g1.latenz_verfall(z, zyk, von, bis)
        if lat["t_referenz_ns"] is not None:
            lat_rows.append({"condition": key[0], "run": key[1], "marke": "erste_fehlerantwort_-32001", "zielzustand": "fehlerschleife", **lat})
        for ph in g1.phasenkennzahlen(verlauf, still, ep, [("normal", von, bis)]):
            phasen_rows.append({"condition": key[0], "run": key[1], **ph})

    zeit = pd.DataFrame(zeit_rows)
    eb = g1.ereignisbezug(ent, zust)
    ebz = g1.ereignisbezug_zusammenfassung(eb)
    expo = float(r["valid_duration_s"].astype(float).sum()) / 3600
    bas = zeit[zeit["aufnahmeart"] == "baseline"]
    zus = pd.DataFrame([
        {"kennzahl": "Exposition (h)", "wert": round(expo, 2)},
        {"kennzahl": "Zeit a3_pfad inaktiv (s), gesamt / davon Startphase", "wert": f"{zeit['zeit_inaktiv_s'].sum():.1f} / {sum(e['dauer_s'] for e in ep_rows if e['zustand'] == 'inaktiv' and e['lage'] == 'startphase'):.1f}".replace(".", ",")},
        {"kennzahl": "Zeit a3_pfad fehlerschleife (s)", "wert": round(zeit["zeit_fehlerschleife_s"].sum(), 1)},
        {"kennzahl": "Zeit eth0_still (s)", "wert": round(zeit["zeit_eth0_still_s"].sum(), 1)},
        {"kennzahl": "Episoden nicht aktiv im Betrieb (ohne Startphase)", "wert": int(sum(e["lage"] == "betrieb" for e in ep_rows))},
        {"kennzahl": "davon mit Fehlerantworten im Client-Log (Verfall belegt)", "wert": int(sum(e["ursache"] == "verfall_fehlerantworten_im_log" for e in ep_rows))},
        {"kennzahl": "davon SYN-Burst koinzident mit Zustellungen (Fehlausloesung, Koinzidenz)", "wert": int(sum(e["ursache"] == "syn_burst_koinzident_zustellungen" for e in ep_rows))},
        {"kennzahl": "davon unbelegt", "wert": int(sum(e["ursache"] == "unbelegt" for e in ep_rows))},
        {"kennzahl": "Pfadalarme je Stunde im Betrieb (Episoden/Exposition)", "wert": round(sum(e["lage"] == "betrieb" for e in ep_rows) / expo, 3)},
        {"kennzahl": "Latenz Verfall -> fehlerschleife (B-LONG, s)", "wert": (lat_rows[0]["latenz_s"] if lat_rows else np.nan)},
        {"kennzahl": "Entscheidungen (LR x Detektor) mit Pfad aktiv bei t_dec", "wert": f"{int((eb['pfadmonitor_bei_t_dec'] == 'aktiv').sum())} / {len(eb)}"},
        {"kennzahl": "IDS0-Alarme bei aktivem Pfad (nur Ereignisaussage)", "wert": int(((eb["IDS0"] == "alarm") & (eb["pfadmonitor_bei_t_dec"] == "aktiv")).sum())},
        {"kennzahl": "davon A1-Fehlalarme (2-h-Bericht, ohne Referenz)", "wert": int(((eb["IDS0"] == "alarm") & ~eb["gt_typ"].astype(str).str.startswith("ziel")).sum())},
        {"kennzahl": "davon am referenzierten Ziel mit A3-Signatur unknown (Nutzlast nicht in der Tabelle der Testfalte)", "wert": int(((eb["IDS0"] == "alarm") & eb["gt_typ"].astype(str).str.startswith("ziel") & (eb["a3_meldungsart"] == "unknown")).sum())},
        {"kennzahl": "IDS1-Alarme bei aktivem Pfad", "wert": int(((eb["IDS1"] == "alarm") & (eb["pfadmonitor_bei_t_dec"] == "aktiv")).sum())},
        {"kennzahl": "IDS1-Enthaltungen", "wert": int((eb["IDS1"] == "nicht_entscheidbar").sum())},
    ])

    def schreibe(name, df):
        df.to_csv(OUT / name, index=False, encoding="utf-8", lineterminator="\n")
        print(f"   geschrieben: output/g1/{name} ({len(df)} Zeilen)")

    schreibe("g1_zeitanteile.csv", zeit)
    schreibe("g1_episoden.csv", pd.DataFrame(ep_rows))
    schreibe("g1_latenz.csv", pd.DataFrame(lat_rows))
    schreibe("g1_phasen.csv", pd.DataFrame(phasen_rows))
    schreibe("g1_ereignisbezug.csv", eb)
    schreibe("g1_ereignisbezug_zusammenfassung.csv", ebz)
    schreibe("g1_zusammenfassung.csv", zus)
    tex(zus, "tab_g1_pfadmonitor.tex",
        "G1 (Ablationsvergleich): Pfadindikatoren allein (Aufgabe 1) und A1-getriggerter Abgleich IDS0/IDS1 auf denselben Zeitpunkten (Aufgabe 2), E0. "
        "Zwei Aufgaben mit getrennten Referenzen, keine gemeinsame Kennzahl.", "tab:g1_pfadmonitor",
        {"kennzahl": "Kennzahl", "wert": "Wert"})
    # E7 (alle ausgewerteten Laeufe: output/e7/E-V-B*, seit 01.11.2026 run01 und run03) und E1
    # (Client-Stopp, output/e1/E-C-B = run01-run03, 02.11.2026): Phasenkennzahlen und
    # ereignisbezogener Vergleich je Fallstudie.
    fallstudien = {
        "e7": sorted(p for p in konfig.E7_OUTPUT_DIR.glob("E-V-B*") if (p / "e7_phasen.csv").exists()),
        "e1": sorted(p for p in (konfig.OUTPUT_DIR / "e1").glob("E-C-B*") if (p / "e1_phasen.csv").exists()),
        # E1S: Sensitivitaet E1 mit versetzter A3-Tabelle (kein Hauptergebnis)
        "e1s": sorted(p for p in (konfig.OUTPUT_DIR / "e1_sensitivitaet").glob("E-C-B*") if (p / "e1s_phasen.csv").exists()),
        # EU (Uplink-Trennung, output/eu/E-U-B*, Platzhalter bis zur Aufnahme)
        "eu": sorted(p for p in (konfig.OUTPUT_DIR / "eu").glob("E-U-B*") if (p / "eu_phasen.csv").exists()),
    }
    for kuerzel, dirs in fallstudien.items():
        if not dirs:
            print(f"   keine {kuerzel.upper()}-Phasen (output/{kuerzel}/*_phasen.csv fehlt): Stoerphasen werden nach der Aufnahme ergaenzt")
            continue
        print(f"   {kuerzel.upper()}-Phasen gefunden ({len(dirs)} Laeufe); Kennzahlen je Phase werden gerechnet")
        ph = pd.concat([pd.read_csv(d / f"{kuerzel}_phasen.csv", keep_default_na=False) for d in dirs], ignore_index=True)
        e7e_teile = [pd.read_csv(d / f"{kuerzel}_entscheidungen.csv", keep_default_na=False) for d in dirs
                     if (d / f"{kuerzel}_entscheidungen.csv").exists()]
        rows, ep_e7, zust_e7 = [], [], {}
        for (c, run), g in ph.groupby(["condition", "run"]):
            ri = pd.read_csv(konfig.RUN_INDEX, keep_default_na=False)
            ri = ri[(ri["condition"] == c) & (ri["run"] == run)].iloc[0]
            z = Zustand(eth_frames(c, run), zigbee_frames(c, run))
            zust_e7[(c, run)] = z
            von, bis = int(ri["valid_from_ns"]), int(ri["valid_to_ns"])
            verlauf, still = g1.verlauf_a3_pfad(z, von, bis), g1.verlauf_eth0_still(z, von, bis)
            d = e7.run_verzeichnis(c, run)
            api_e7 = e7.api_zustellungen(c, run)["a3_ns"].to_numpy(dtype="int64")
            ep = g1.episoden(verlauf, von, e7.lies_clientlog(d), api_e7, c, run)
            ep_e7 += ep
            iv = [(p, int(a), int(b)) for p, a, b in zip(g["phase"], g["von_ns"], g["bis_ns"])]
            for row in g1.phasenkennzahlen(verlauf, still, ep, iv):
                rows.append({"condition": c, "run": run, **row})
        schreibe(f"g1_{kuerzel}_phasen.csv", pd.DataFrame(rows))
        schreibe(f"g1_{kuerzel}_episoden.csv", pd.DataFrame(ep_e7))
        if e7e_teile:
            e7e = pd.concat(e7e_teile, ignore_index=True)
            eb7 = g1.ereignisbezug_e7(e7e, zust_e7)
            schreibe(f"g1_{kuerzel}_ereignisbezug.csv", eb7)
            schreibe(f"g1_{kuerzel}_ereignisbezug_zusammenfassung.csv", g1.ereignisbezug_e7_zusammenfassung(eb7))
        else:
            print(f"   {kuerzel}_entscheidungen.csv fehlt: ereignisbezogener Vergleich entfaellt")
    man = {"spezifikation": konfig.SPEZIFIKATION_VERSION, "runs": int(len(r)), "exposition_h": round(expo, 3),
           "e0_entscheidungen_sha256": hashlib.sha256((konfig.OUTPUT_DIR / "e0_entscheidungen.csv").read_bytes()).hexdigest(),
           "schwellen_ns": {"A3_PFAD_INAKTIV_NS": int(konfig.A3_PFAD_INAKTIV_NS), "FEHLERSCHLEIFE_FENSTER_NS": int(konfig.FEHLERSCHLEIFE_FENSTER_NS),
                            "ETH0_STILL_NS": int(konfig.ETH0_STILL_NS)}, "fehlerschleife_min": konfig.FEHLERSCHLEIFE_MIN}
    (OUT / "manifest.json").write_text(json.dumps(man, indent=2) + "\n", encoding="utf-8")
    pd.set_option("display.width", 220)
    print("\n   Zusammenfassung:\n" + zus.to_string(index=False).replace("\n", "\n      "))
    print("\n   Episoden im Betrieb:\n" + pd.DataFrame([e for e in ep_rows if e["lage"] == "betrieb"]).to_string(index=False).replace("\n", "\n      "))
    print("\n   Ereignisbezug:\n" + ebz.to_string(index=False).replace("\n", "\n      "))


if __name__ == "__main__":
    main()
