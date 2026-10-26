#!/usr/bin/env python3
"""E0 und FF2.3 offline: vier Eingabezellen x drei Varianten auf den 27 B/D-Runs.

Zellen (A1-Quelle x A3-Quelle):
    oracle x oracle          Nullbaseline: Referenz gegen Referenz
    classifier_lr x oracle   nur A1-Fehler wirken
    oracle x detektor        nur A3-Detektor-/Zuordnungsfehler wirken
    classifier_lr x detektor die reale Kette
Varianten: IDS0 (tabellenbekannte Zustellung), IDS0_naiv (jeder Block), IDS1 (mit
Beobachtungsqualitaet). Zusaetzlich classifier_rf und classifier_d7 x detektor.
Seit Protokoll v2 (25.10.2026): 'detektor' = Out-of-fold-Meldungsart je Run (primaer);
'detektor_insample' (oracle, classifier_lr) = finale Tabelle aus denselben Runs, nur Diagnose.
Zusaetzliche Ausgabe e0_a3_oof_zuordnung.csv: Run -> Testfalte -> Trainingsruns -> Tabelle,
mit Leakage-Pruefung (eingaben.a3_oof_zuordnung).

Aufruf aus 03_IDS/:   python scripts/run_e0_ff23.py
Ausgaben unter 03_IDS/output/ (deterministisch, byteidentisch bei Wiederholung):
    e0_entscheidungen.csv   eine Zeile je Root, Zelle (alle Varianten als Spalten, Referenzen, Bewertung)
    e0_zusammenfassung.csv  Kennzahlen je Zelle und Variante
    e0_fehlerbilanz.csv     eine Zeile je Sensormeldung (117) und Zelle: Stufe der Kette
    e0_indikatoren.csv      Fehlausloesung der Indikatoren je Run (Normalbetrieb)
    e0_counter_spruenge.csv Counter-Spruenge je Run und Knoten (passiv erkannt)
    e0_population.csv       Runs, Dauer, Zahl der Roots je Quelle
    manifest.json           SHA-256 der Eingaben, Spezifikationsversion, Konstanten
E0 ist Entwicklungsdatensatz der Indikatoren; alle Kennzahlen hier sind
Entwicklungskennzahlen (siehe konfig.py). Nichts wird geschrieben ausser output/.
"""
from __future__ import annotations

import hashlib
import json
import sys
from itertools import product
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ids import konfig  # noqa: E402
from ids.eingaben import (a1_classifier, a1_oracle, a3_detektor, a3_oof_zuordnung, a3_oracle, anker, client_zyklen, eingabedateien,  # noqa: E402
                          eth_frames, runs, zigbee_frames)
from ids.entscheider import entscheide  # noqa: E402
from ids.metriken import fehlerbilanz, zusammenfassung  # noqa: E402
from ids.referenz import bewerte  # noqa: E402
from ids.zustand import Zustand  # noqa: E402

OUT = konfig.OUTPUT_DIR


def schreibe(name: str, df: pd.DataFrame) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT / name, index=False, encoding="utf-8", lineterminator="\n")
    print(f"   geschrieben: output/{name} ({len(df)} Zeilen)")


def knoten_adressen(zig: pd.DataFrame, root_ns: list[int]) -> dict[int, str]:
    d = zig[(zig["wpan_frame_type"] == "0x0001") & (zig["frame_len"] == 52)]
    je_t = dict(zip(d["epoch_ns"].astype("int64"), d["wpan_src16"]))
    return {t: je_t.get(t, "") for t in root_ns}


def main() -> None:
    print(f"FF2 E0/FF2.3, Spezifikation {konfig.SPEZIFIKATION_VERSION}")
    r = runs()
    api = a3_oracle(r)
    zyk = client_zyklen(r)
    ank = anker(r)
    anker_ok = ank[(ank["anchor_status"] == "ok") & (ank["ereignisart"] == "primaer")].copy()
    anker_ok["klasse"] = anker_ok["event_class"].replace({"shock_standalone": "shock"})
    a1q = {"oracle": a1_oracle(r), "classifier_lr": a1_classifier(r, "lr"),
           "classifier_rf": a1_classifier(r, "rf"), "classifier_d7": a1_classifier(r, "d7")}
    # Protokoll v2 (14.5): 'detektor' = Out-of-fold-Meldungsart (primaer); 'detektor_insample' = finale
    # Tabelle aus denselben Runs, nur Diagnose (Reproduktion des Stands vor v2), keine FF2.2/FF2.3-Evidenz
    a3q = {"oracle": api, "detektor": a3_detektor(r, "oof"), "detektor_insample": a3_detektor(r, "in_sample")}
    zellen = [("oracle", "oracle"), ("classifier_lr", "oracle"), ("oracle", "detektor"), ("classifier_lr", "detektor"),
              ("classifier_rf", "detektor"), ("classifier_d7", "detektor"),
              ("oracle", "detektor_insample"), ("classifier_lr", "detektor_insample")]
    schreibe("e0_a3_oof_zuordnung.csv", a3_oof_zuordnung(r))

    zustaende, knoten, indik, spruenge = {}, {}, [], []
    for _, run in r.iterrows():
        key = (run["condition"], run["run"])
        eth, zig = eth_frames(*key), zigbee_frames(*key)
        z = Zustand(eth, zig)
        zustaende[key] = z
        alle_roots = pd.concat([q[(q["condition"] == key[0]) & (q["run"] == key[1])] for q in a1q.values()])
        knoten[key] = knoten_adressen(zig, alle_roots["root_ns"].astype("int64").tolist())
        f = z.fehlausloesung(int(run["valid_from_ns"]), int(run["valid_to_ns"]))
        indik.append({"condition": key[0], "run": key[1], "aufnahmeart": run["aufnahmeart"], "dauer_h": run["dauer_h"], **f})
        for d in z.luecken_detail:
            spruenge.append({"condition": key[0], "run": key[1], **d, "t_rel_s": round((d["t_sichtbar_ns"] - int(run["valid_from_ns"])) / 1e9, 3),
                             "latenz_seit_vorherigem_frame_s": round((d["t_sichtbar_ns"] - d["t_vorher_ns"]) / 1e9, 3)})

    exposition = float(r["valid_duration_s"].sum()) / 3600
    baseline_h = float(r.loc[r["aufnahmeart"] == "baseline", "valid_duration_s"].sum()) / 3600
    ent_alle, zus, bil = [], [], []
    for a1n, a3n in zellen:
        zelle = f"{a1n}x{a3n}"
        teile = []
        for _, run in r.iterrows():
            key = (run["condition"], run["run"])
            roots = a1q[a1n][(a1q[a1n]["condition"] == key[0]) & (a1q[a1n]["run"] == key[1])]
            a3 = a3q[a3n][(a3q[a3n]["condition"] == key[0]) & (a3q[a3n]["run"] == key[1])]
            kn = {rid: knoten[key].get(int(t), "") for rid, t in zip(roots["root_id"], roots["root_ns"])}
            e = entscheide(roots, a3, zustaende[key], kn)
            if e.empty:
                continue
            e = bewerte(e, api, zyk)
            e.insert(0, "zelle", zelle)
            e.insert(1, "aufnahmeart", run["aufnahmeart"])
            teile.append(e)
        ent = pd.concat(teile, ignore_index=True)
        ent_alle.append(ent)
        zus += zusammenfassung(ent, zelle, exposition, baseline_h)
        bil.append(fehlerbilanz(ent, a1q[a1n], a3q[a3n], anker_ok, zelle))

    ent = pd.concat(ent_alle, ignore_index=True).sort_values(["zelle", "condition", "run", "root_ns"]).reset_index(drop=True)
    schreibe("e0_entscheidungen.csv", ent)
    schreibe("e0_zusammenfassung.csv", pd.DataFrame(zus))
    schreibe("e0_fehlerbilanz.csv", pd.concat(bil, ignore_index=True))
    schreibe("e0_indikatoren.csv", pd.DataFrame(indik))
    schreibe("e0_counter_spruenge.csv", pd.DataFrame(spruenge).sort_values(["condition", "run", "t_sichtbar_ns"]) if spruenge else pd.DataFrame())
    pop = r.copy()
    for n, q in a1q.items():
        pop[f"roots_{n}"] = [int(((q["condition"] == c) & (q["run"] == ru)).sum()) for c, ru in zip(r["condition"], r["run"])]
        pop[f"alerts_{n}"] = [int(((q["condition"] == c) & (q["run"] == ru) & q["alert"]).sum()) for c, ru in zip(r["condition"], r["run"])]
    for n, q in a3q.items():
        pop[f"a3_{n}"] = [int(((q["condition"] == c) & (q["run"] == ru)).sum()) for c, ru in zip(r["condition"], r["run"])]
    pop["client_zyklen"] = [int(((zyk["condition"] == c) & (zyk["run"] == ru)).sum()) for c, ru in zip(r["condition"], r["run"])]
    schreibe("e0_population.csv", pop)
    manifest = {"spezifikation": konfig.SPEZIFIKATION_VERSION,
                "konstanten_ns": {k: int(getattr(konfig, k)) for k in ("FENSTER_VOR_NS", "FENSTER_NACH_NS", "ENTSCHEIDUNG_NACH_NS", "A3_PFAD_INAKTIV_NS",
                                                                      "FEHLERSCHLEIFE_FENSTER_NS", "ETH0_STILL_NS", "A2_LUECKE_NS", "A1_FUNK_LUECKE_NS",
                                                                      "CLIENTLOG_VERFUEGBAR_NS", "ZUSTELL_NACHLAUF_NS")},
                "fehlerschleife_min": konfig.FEHLERSCHLEIFE_MIN, "zellen": [f"{a}x{b}" for a, b in zellen], "varianten": list(konfig.VARIANTEN),
                "zellen_rolle": {f"{a}x{b}": ("in_sample / diagnostic only" if b == "detektor_insample" else "primaer")
                                 for a, b in zellen},
                "a3_detektor": "Out-of-fold-Meldungsart (problem_b/a3/alerts.csv, Testfalte je Run; Protokoll v2 14.5)",
                "runs": int(len(r)), "exposition_h": round(exposition, 3), "baseline_h": round(baseline_h, 3),
                "eingaben_sha256": {str(p.relative_to(konfig.BL_ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in eingabedateien()},
                "hinweis": "E0 = Entwicklungsdatensatz der Indikatoren; Kennzahlen sind Entwicklungskennzahlen."}
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    pd.set_option("display.width", 220)
    z = pd.DataFrame(zus)
    print("\n   Zusammenfassung (Auswahl):")
    print(z[["zelle", "variante", "entscheidungen", "konsistent", "alarm", "nicht_entscheidbar", "richtig", "begruendet",
             "unbegruendete_alarme", "uebersehen", "enthaltung_korrekt", "a1_fehlen"]].to_string(index=False).replace("\n", "\n      "))
    i = pd.DataFrame(indik)
    print(f"\n   Indikatoren E0: a3_inaktiv-Episoden {int(i['a3_inaktiv_episoden'].sum())}, Fehlerschleifen-Fenster {int(i['fehlerschleife_fenster10s'].sum())}, "
          f"eth0_still {int(i['eth0_still_episoden'].sum())}, a2-Luecken {int(i['a2_luecke_episoden'].sum())}, Counter-Spruenge {int(i['counter_spruenge'].sum())}")


if __name__ == "__main__":
    main()
