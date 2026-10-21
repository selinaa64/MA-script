#!/usr/bin/env python3
"""G2: Populations- und Ausschlussbilanz des FF2-Abgleichs auf E0 (nur lesend).

Aufruf aus 03_IDS/:  python scripts/g2_abdeckung.py
Eingaben: eingefrorene FF1-Ausgaben (events.csv, events_anker.csv, kandidaten_gt.csv,
dedup/meldungen.csv, a3/kandidaten_roh.csv, a3/kandidaten_gt.csv, api_events.csv) und
output/e0_entscheidungen.csv. Ausgaben unter output/g2/ und output/thesis/tab_g2_*.tex.
Nenner getrennt (Handlungen, Sensormeldungen, Entscheidungen); siehe ids/g2.py.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ids import g2, konfig  # noqa: E402
from ids.eingaben import a1_classifier, a3_detektor, a3_oracle, anker, runs  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_thesis_material import tex  # noqa: E402

OUT = konfig.OUTPUT_DIR / "g2"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    r = runs()
    ent = pd.read_csv(konfig.OUTPUT_DIR / "e0_entscheidungen.csv", keep_default_na=False)
    ank = anker(r)
    anker_ok = ank[(ank["anchor_status"] == "ok") & (ank["ereignisart"] == "primaer")].copy()
    anker_ok["klasse"] = anker_ok["event_class"].replace({"shock_standalone": "shock"})
    roots_c = a1_classifier(r, "lr")
    a3q = {"oracle": a3_oracle(r), "detektor": a3_detektor(r)}

    b = g2.bilanz_ziele(r, ank, roots_c, ent)
    h = g2.alerts_herkunft(ent)
    v, vd = g2.vierfelder(ent, anker_ok, a3q, roots_c)
    u = g2.a3_ohne_a1(ent, a3q["detektor"], r)

    def schreibe(name, df):
        df.to_csv(OUT / name, index=False, encoding="utf-8", lineterminator="\n")
        print(f"   geschrieben: output/g2/{name} ({len(df)} Zeilen)")

    schreibe("g2_bilanz_ziele.csv", b)
    schreibe("g2_alerts_herkunft.csv", h)
    schreibe("g2_vierfelder.csv", v)
    schreibe("g2_vierfelder_detail.csv", vd)
    schreibe("g2_a3_ohne_a1.csv", u)

    ges = b[b["condition"] == "alle"].iloc[0]
    kette = pd.DataFrame([
        {"stufe": "gelabelte Zielhandlungen (B/D)", "anzahl": ges["handlungen"], "ausfall": ""},
        {"stufe": "referenzierte Sensormeldungen der Zielklassen (Zigbee-Frame)", "anzahl": ges["sensormeldungen_ziel"], "ausfall": f"ohne Funkframe {ges['anker_kein_zigbee']}"},
        {"stufe": "sichere Anker (anchor_status ok)", "anzahl": ges["anker_ok"], "ausfall": f"zeitunsicher {ges['anker_zeitunsicher']}"},
        {"stufe": "52-B-Kandidaten am Ziel", "anzahl": ges["kandidaten_ziel"], "ausfall": f"immediate_followup (R1) {ges['kandidaten_ziel_followup']}"},
        {"stufe": "R1-Roots am Ziel", "anzahl": ges["roots_ziel"], "ausfall": f"idle {ges['roots_ziel_idle']}, B1 unterdrueckt {ges['roots_ziel_unterdrueckt']}"},
        {"stufe": "A1-Alerts am Ziel (LR, B1_trigger)", "anzahl": ges["alerts_ziel"], "ausfall": ""},
        {"stufe": "Entscheidungen an sicheren Zielen (LR x Detektor)", "anzahl": ges["entscheidungen_ziel"], "ausfall": f"konsistent {ges['ziel_konsistent']}, alarm {ges['ziel_alarm']}, Klassenkonflikt {ges['ziel_klassenkonflikt']}"},
        {"stufe": "A1-Alerts gesamt / davon nicht am sicheren Ziel", "anzahl": ges["alerts_gesamt"], "ausfall": f"nicht Ziel {ges['alerts_nichtziel']} (Rueckstellung, 2-h-Bericht, ohne Referenz, zeitunsicher)"},
    ])
    schreibe("g2_kette.csv", kette)
    tex(kette, "tab_g2_kette.tex", "G2: Populationskette von der Handlung zur IDS-Entscheidung (E0, 27 B/D-Runs)", "tab:g2_kette",
        {"stufe": "Stufe", "anzahl": "Anzahl", "ausfall": "Ausfall / Zerlegung"})
    tex(v, "tab_g2_vierfelder.tex",
        "G2: bidirektionale Abdeckung der 117 sicheren Zielmeldungen je Eingabezelle (E0). A1+: Alert der A1-Quelle an der Meldung; "
        "A3+: tabellenbekannter Eintrag der A3-Quelle im Fenster $[-0{,}5;\\,+1{,}5]$\\,s um den Zigbee-Anker "
        "(Oracle: Klartext-Zustellung; Detektor: Metadatensignatur, kein Empfangsnachweis); unknown-Einträge zählen nie als A3+.",
        "tab:g2_vierfelder",
        {"zelle": "Zelle", "A1+A3+": "A1+A3+", "A1+A3-": "A1+A3-", "A3+A1-": "A3+A1-", "A1-A3-": "A1-A3-",
         "A1+A3-_unknown": "A1+ nur unknown", "A1-_nur_unknown_im_fenster": "A1- nur unknown", "A1-_unterdrueckt": "A1 unterdr.",
         "A1+A3+_klassenkonflikt": "Klassenkonflikt"})
    man = {"eingaben_sha256": {str(p.name): hashlib.sha256(p.read_bytes()).hexdigest() for p in
                               [konfig.OUTPUT_DIR / "e0_entscheidungen.csv", konfig.MELDUNGEN, konfig.KANDIDATEN_GT, konfig.EVENTS_ANKER,
                                konfig.A3_KANDIDATEN_ROH, konfig.API_EVENTS, konfig.PREPARED_DIR / "ground_truth" / "events.csv"]},
           "spezifikation": konfig.SPEZIFIKATION_VERSION, "runs": int(len(r)), "sensormeldungen_sicher": int(len(anker_ok)),
           "fenster_ns": [int(konfig.FENSTER_VOR_NS), int(konfig.FENSTER_NACH_NS)]}
    (OUT / "manifest.json").write_text(json.dumps(man, indent=2) + "\n", encoding="utf-8")
    pd.set_option("display.width", 220)
    print("\n   Kette (gesamt):\n" + kette.to_string(index=False).replace("\n", "\n      "))
    print("\n   Vierfelder:\n" + v[["zelle", "A1+A3+", "A1+A3-", "A3+A1-", "A1-A3-", "A1+A3-_unknown", "A1-_nur_unknown_im_fenster", "A1-_unterdrueckt",
                                      "A1+A3+_klassenkonflikt", "ids0_abweichung", "anker_root_abstand_max_s", "summe"]]
          .to_string(index=False).replace("\n", "\n      "))
    print("\n   A3 ohne A1 (Detektor, LR-Zelle):\n" + u.to_string(index=False).replace("\n", "\n      "))


if __name__ == "__main__":
    main()
