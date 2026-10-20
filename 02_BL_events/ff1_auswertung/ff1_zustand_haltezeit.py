#!/usr/bin/env python3
"""FF1, P0-2: Zustand, Haltezeit, Folgeframe und Primaersignatur (19.10.2026).

Fragestellung (FF1.1): Haengen die Fehler der A1-Rekonstruktion an
mehrdeutigen oder ausbleibenden Meldungen? Dazu werden die eingefrorenen
Out-of-fold-Vorhersagen der Root-Kandidaten (Schema pooled, Modelle d7/lr/rf)
nach dem Erschuetterungszustand laut Referenz und nach der Haltezeit des
Versuchsplans aufgeschluesselt und die Primaersignatur je Klasse gezaehlt.

EINGABEN (eingefroren, nur gelesen)
    problem_b/kandidaten_gt.csv                Root-Kandidaten mit Referenz
                                               (gt_typ, gt_klasse, gt_primaer_id)
                                               und dem beobachteten Merkmal
                                               zweiter_52_vorhanden /
                                               zweiter_52_abstand_s
    problem_b/klassifikation/vorhersagen.csv   OOF-Vorhersage je Root
    problem_b/dedup/meldungen.csv              Ausgang nach B0 / B1_trigger
    prepared/ground_truth/zigbee_events.csv    Referenz: Statuswechsel des
                                               Sensors mit dem vollen IAS-
                                               zone_status (Bit 0 Kontakt,
                                               Bit 1 Erschuetterung)
    prepared/ground_truth/eval_events.csv      Ereignis-ID -> Label-Trial
    prepared/ground_truth/events.csv           Handlungsprotokoll (Labels) fuer
                                               die Haltezeit
    analysis_new/events/events_primaersignatur.csv  Primaersignatur je Ereignis
                                               (Kernanalyse Z3)

DEFINITIONEN
    Zustand           Erschuetterungsbit (Bit 1 des IAS-zone_status) des
                      Fenstersensors unmittelbar VOR dem Kandidaten.
                      Beleg je Zeile in zustand_beleg:
                        ankerframe_zone_status  (window_open/window_close) der
                            Statusreport des Ereignisses selbst traegt das
                            Bit; die vom Oeffnen/Schliessen ausgeloeste
                            Erschuetterung wird fruehestens 1,4 s spaeter als
                            eigener Report gemeldet, das Bit am Anker ist also
                            der Zustand davor. Unabhaengig von der Meldungs-
                            folge und fuer jedes Ereignis vorhanden.
                        vorheriger_report       (shock) Bit 1 des letzten
                            Statusreports des Geraets vor dem Kandidaten
                        keiner                  (shock) kein frueherer Report
                            des Geraets im Run -> 'unbekannt'. Die
                            Protokollsemantik (Change Notification nur bei
                            Wechsel) spricht fuer 'inaktiv', wird aber nicht
                            als Beleg gezaehlt (vgl. startannahme in
                            prepare/build_zigbee_ground_truth.py).
                        anderes_geraet          (motion) der Bewegungsmelder
                            ist ein anderes Geraet -> 'nicht_zutreffend'
                      Zusaetzlich zustand_vorheriger_report (Gegenprobe aus
                      der Meldungsfolge, leer ohne frueheren Report).
                      Referenzgroesse, kein Merkmal.
    Haltezeit         Label 'window_close' minus Label 'window_open' desselben
                      Trials (eval_events: gt_primaer_id -> label_trial;
                      events.csv: Zeitpunkte). Gegenprobe haltezeit_label_s:
                      naechstliegendes close-Label (<= 15 s) und dessen
                      Vorgaenger-open; n_close_labels_15s zaehlt die Labels in
                      der Toleranz (Eindeutigkeit). Klassen ~5/~15/~28/~40/
                      ~120 s nach dem Versuchsplan (naechster Nennwert).
    Folgeframe        zweiter_52_vorhanden aus kandidaten_gt.csv (beobachtbar,
                      Merkmal der Pipeline).
    richtig_klasse    Vorhersage == gt_klasse (Klassifikationsstufe, vor B1).
    richtig_gemeldet  nach B1_trigger gemeldet UND Vorhersage == gt_klasse.
    Nenner            Zielereignisse mit anchor_status ok (ziel:*); die drei
                      ziel_unsicher werden in der Detailtabelle gefuehrt und
                      aus den Aggregaten ausgeschlossen.
    Wilson            95 %, nur deskriptiv (Ereignisse eines Runs nicht
                      unabhaengig); daneben Run-Streuung (min/max je Run).

KONFUNDIERUNG (keine Kausalaussage)
    Haltezeiten {5,15,28,40,120} s sind je Run eine Permutation; der
    Zustand beim Schliessen folgt aus der Haltezeit, weil 45 von 49 Oeffnungen
    eine Erschuetterung ausloesen, die nach rund 30 s zurueckgesetzt wird.
    Die Tabelle 'zustand_x_haltezeit' zeigt, wie weit beide Faktoren
    getrennt vorkommen.

AENDERUNG 19.10.2026 (Pruefauftrag P0-1/P0-2)
    Vorher galt 'inaktiv' auch ohne frueheren Report (69 Ziele: 49 motion,
    10 shock, 9 window_open, 1 window_close). Jetzt: window_open/window_close
    ueber das Ankerframe belegt (Ergebnis unveraendert), shock ohne Vorreport
    'unbekannt' (10), motion 'nicht_zutreffend' (49). Haltezeit ueber
    Ereignis-IDs statt naechstes Label; beide Wege stimmen fuer alle 49
    window_close ueberein (Test).

AUSGABE unter pipeline_output/evaluation/ff1/
    ff1_zustand_haltezeit_roots.csv   eine Zeile je Ziel-Root (Detail)
    ff1_zustand_haltezeit.csv         Aggregate je Modell, Klasse, Stratum
    ff1_primaersignatur.csv           Signatur x Klasse (ohne/mit Wiederholung)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ff1_gemeinsam import (AUS_DIR, EVAL_EVENTS, EVENTS_LABELS, KANDIDATEN_GT, MELDUNGEN, MODELLE, PRIMAERSIGNATUR,
                           SCHEMA, VORHERSAGEN, ZIGBEE_EVENTS, nur_entwicklung, pruefe_ohne_holdout,
                           run_streuung, schreibe, wilson)

HALTEZEIT_NENN = [5, 15, 28, 40, 120]
LABEL_TOLERANZ_S = 15.0
ZUSTAENDE = ("aktiv", "inaktiv", "unbekannt")
SERVICE_JE_KLASSE = {"window_open": "ShutterContact", "window_close": "ShutterContact",
                     "shock": "VibrationSensor", "motion": "LatestMotion"}
FENSTERSENSOR = ("ShutterContact", "VibrationSensor")


def haltezeit_klasse(s: float) -> str:
    if pd.isna(s):
        return ""
    nenn = min(HALTEZEIT_NENN, key=lambda x: abs(x - s))
    return f"~{nenn}"


def erschuetterungsbit(zone_status: str) -> int:
    """Bit 1 des IAS-zone_status ('0x0032' -> 1, '0x0030' -> 0)."""
    return (int(zone_status, 16) >> 1) & 1


def zustand_vor(rep: pd.DataFrame, condition: str, run: str, t_ns: int, klasse: str) -> dict:
    """Zustand laut Referenz vor t_ns mit Beleg (siehe Modulkopf). rep: alle
    Statusreports des Fenstersensors mit Spalte bit1, zeitlich sortiert."""
    aus = {"zustand_vibration": "", "zustand_beleg": "", "zustand_vorheriger_report": "",
           "s_seit_vibration_detected": np.nan, "s_seit_no_vibration": np.nan}
    if klasse == "motion":
        aus |= {"zustand_vibration": "nicht_zutreffend", "zustand_beleg": "anderes_geraet"}
        return aus
    s = rep[(rep["condition"] == condition) & (rep["run"] == run)]
    davor = s[s["frame_epoch_ns"] < t_ns]
    det = davor[davor["state_value"] == "VIBRATION_DETECTED"]
    nov = davor[davor["state_value"] == "NO_VIBRATION"]
    if len(det):
        aus["s_seit_vibration_detected"] = round((t_ns - int(det.iloc[-1]["frame_epoch_ns"])) / 1e9, 3)
    if len(nov):
        aus["s_seit_no_vibration"] = round((t_ns - int(nov.iloc[-1]["frame_epoch_ns"])) / 1e9, 3)
    if len(davor):
        aus["zustand_vorheriger_report"] = "aktiv" if int(davor.iloc[-1]["bit1"]) == 1 else "inaktiv"

    anker = s[(s["frame_epoch_ns"] == t_ns) & (s["service"] == SERVICE_JE_KLASSE[klasse])]
    if len(anker) != 1:
        raise ValueError(f"{condition} {run} {t_ns}: {len(anker)} Ankerreports statt 1")
    if klasse in ("window_open", "window_close"):
        aus["zustand_vibration"] = "aktiv" if int(anker.iloc[0]["bit1"]) == 1 else "inaktiv"
        aus["zustand_beleg"] = "ankerframe_zone_status"
    else:  # shock: der Anker ist selbst der Wechsel des Erschuetterungsbits
        if aus["zustand_vorheriger_report"]:
            aus["zustand_vibration"] = aus["zustand_vorheriger_report"]
            aus["zustand_beleg"] = "vorheriger_report"
        else:
            aus["zustand_vibration"] = "unbekannt"
            aus["zustand_beleg"] = "keiner"
    return aus


def haltezeit_ueber_id(lab: pd.DataFrame, trial_je_id: dict, condition: str, run: str, primaer_id: str) -> float:
    """Haltezeit ueber die Ereignis-ID: Label-Trial des close-Ereignisses,
    close-Label minus open-Label desselben Trials."""
    trial = trial_je_id.get(primaer_id)
    if trial is None or pd.isna(trial):
        return np.nan
    g = lab[(lab["condition"] == condition) & (lab["run"] == run) & (lab["trial"] == trial)]
    o, c = g[g["action"] == "window_open"], g[g["action"] == "window_close"]
    if len(o) != 1 or len(c) != 1:
        raise ValueError(f"{condition} {run} Trial {trial}: {len(o)} open / {len(c)} close Labels")
    return (int(c.iloc[0]["epoch_ns"]) - int(o.iloc[0]["epoch_ns"])) / 1e9


def haltezeit_ueber_label(lab: pd.DataFrame, condition: str, run: str, t_ns: int) -> tuple[float, int]:
    """Gegenprobe: naechstes close-Label (<= 15 s) und Zahl der close-Labels in
    der Toleranz."""
    s = lab[(lab["condition"] == condition) & (lab["run"] == run) & (lab["action"] == "window_close")]
    if s.empty:
        return (np.nan, 0)
    d = (s["epoch_ns"] - t_ns).abs()
    n = int((d <= LABEL_TOLERANZ_S * 1e9).sum())
    i = d.idxmin()
    if d[i] > LABEL_TOLERANZ_S * 1e9:
        return (np.nan, n)
    return (float(s.loc[i, "haltezeit_s"]), n)


def detailtabelle() -> pd.DataFrame:
    kg = nur_entwicklung(pd.read_csv(KANDIDATEN_GT), "kandidaten_gt")
    roots = kg[kg["r1_rolle"] == "root"].copy()
    ziel = roots[roots["gt_typ"].str.startswith("ziel")].copy()
    ziel["anker_status"] = np.where(ziel["gt_typ"].str.startswith("ziel_unsicher"), "zeit_unsicher", "ok")

    v = pd.read_csv(VORHERSAGEN)
    v = v[v["schema"] == SCHEMA]
    for m in MODELLE:
        vm = v[v["modell"] == m].set_index("kandidat_id")["vorhersage"]
        ziel[f"vorhersage_{m}"] = ziel["kandidat_id"].map(vm)
        ziel[f"richtig_klasse_{m}"] = ziel[f"vorhersage_{m}"] == ziel["gt_klasse"]
    me = pd.read_csv(MELDUNGEN)
    me = me[me["schema"] == SCHEMA]
    for m in MODELLE:
        for var in ("B0", "B1_trigger"):
            g = me[(me["modell"] == m) & (me["variante"] == var)].set_index("kandidat_id")["gemeldet"]
            ziel[f"gemeldet_{var}_{m}"] = ziel["kandidat_id"].map(g).astype(bool)
            ziel[f"richtig_gemeldet_{var}_{m}"] = ziel[f"gemeldet_{var}_{m}"] & ziel[f"richtig_klasse_{m}"]

    z = nur_entwicklung(pd.read_csv(ZIGBEE_EVENTS), "zigbee_events")
    rep = z[z["service"].isin(FENSTERSENSOR)].sort_values("frame_epoch_ns").copy()
    rep["bit1"] = rep["zone_status"].map(erschuetterungsbit)
    zust = pd.DataFrame([zustand_vor(rep, c, r, int(t), k) for c, r, t, k
                         in zip(ziel["condition"], ziel["run"], ziel["kandidat_ns"], ziel["gt_klasse"])],
                        index=ziel.index)
    ziel = pd.concat([ziel, zust], axis=1)

    lab = nur_entwicklung(pd.read_csv(EVENTS_LABELS), "events.csv")
    lab = lab[lab["action"].isin(["window_open", "window_close"])].sort_values(["condition", "run", "epoch_ns"]).copy()
    lab["prev_action"] = lab.groupby(["condition", "run"])["action"].shift(1)
    lab["haltezeit_s"] = lab.groupby(["condition", "run"])["epoch_ns"].diff() / 1e9
    lab.loc[~((lab["action"] == "window_close") & (lab["prev_action"] == "window_open")), "haltezeit_s"] = np.nan
    ee = nur_entwicklung(pd.read_csv(EVAL_EVENTS), "eval_events")
    trial_je_id = ee.set_index("event_id")["label_trial"].to_dict()
    ht_id, ht_lab, n_lab = [], [], []
    for c, r, t, k, pid in zip(ziel["condition"], ziel["run"], ziel["kandidat_ns"], ziel["gt_klasse"], ziel["gt_primaer_id"]):
        if k != "window_close":
            ht_id.append(np.nan); ht_lab.append(np.nan); n_lab.append(np.nan)
            continue
        ht_id.append(round(haltezeit_ueber_id(lab, trial_je_id, c, r, pid), 3))
        hl, n = haltezeit_ueber_label(lab, c, r, int(t))
        ht_lab.append(round(hl, 3)); n_lab.append(n)
    ziel["haltezeit_s"], ziel["haltezeit_label_s"], ziel["n_close_labels_15s"] = ht_id, ht_lab, n_lab
    ziel["haltezeit_klasse"] = ziel["haltezeit_s"].map(haltezeit_klasse)

    spalten = (["kandidat_id", "condition", "run", "konfiguration", "knoten_im_run", "kandidat_ns", "t_rel_s",
                "gt_typ", "gt_klasse", "gt_primaer_id", "anker_status", "zweiter_52_vorhanden", "zweiter_52_abstand_s",
                "zustand_vibration", "zustand_beleg", "zustand_vorheriger_report",
                "s_seit_vibration_detected", "s_seit_no_vibration",
                "haltezeit_s", "haltezeit_label_s", "n_close_labels_15s", "haltezeit_klasse"]
               + [c for c in ziel.columns if c.startswith(("vorhersage_", "richtig_klasse_", "gemeldet_", "richtig_gemeldet_"))])
    return ziel[spalten].sort_values(["condition", "run", "kandidat_ns"]).reset_index(drop=True)


def aggregat(det: pd.DataFrame) -> pd.DataFrame:
    ok = det[det["anker_status"] == "ok"]
    zeilen = []

    def zeile(m: str, klasse: str, stratum_typ: str, stratum: str, g: pd.DataFrame) -> None:
        n = len(g)
        for kenn, spalte in (("richtig_klasse", f"richtig_klasse_{m}"),
                             ("richtig_gemeldet_B1_trigger", f"richtig_gemeldet_B1_trigger_{m}")):
            k = int(g[spalte].sum()) if n else 0
            von, bis = wilson(k, n)
            rmin, rmax, runs = run_streuung(g, spalte)
            zeilen.append({"modell": m, "gt_klasse": klasse, "stratum_typ": stratum_typ, "stratum": stratum,
                           "kennzahl": kenn, "n": n, "zweiter_52_ja": int(g["zweiter_52_vorhanden"].sum()) if n else 0,
                           "zweiter_52_nein": int((g["zweiter_52_vorhanden"] == 0).sum()) if n else 0,
                           "richtig": k, "anteil": round(k / n, 4) if n else np.nan,
                           "wilson_von": von, "wilson_bis": bis, "runs": runs, "anteil_run_min": rmin, "anteil_run_max": rmax,
                           "quelle": "kandidaten_gt.csv + klassifikation/vorhersagen.csv + dedup/meldungen.csv + zigbee_events.csv + eval_events.csv + events.csv",
                           "definition": ("Vorhersage == gt_klasse (OOF, vor B1)" if kenn == "richtig_klasse"
                                          else "nach B1_trigger gemeldet und Vorhersage == gt_klasse")})

    for m in MODELLE:
        for klasse in ("window_close", "window_open", "shock"):
            g = ok[ok["gt_klasse"] == klasse]
            zeile(m, klasse, "gesamt", "alle", g)
            for z in ZUSTAENDE:
                zeile(m, klasse, "zustand_vibration", z, g[g["zustand_vibration"] == z])
            for f in (0, 1):
                zeile(m, klasse, "zweiter_52_vorhanden", str(f), g[g["zweiter_52_vorhanden"] == f])
        g = ok[ok["gt_klasse"] == "window_close"]
        for hk in [f"~{x}" for x in HALTEZEIT_NENN]:
            zeile(m, "window_close", "haltezeit_klasse", hk, g[g["haltezeit_klasse"] == hk])
            for z in ("aktiv", "inaktiv"):
                zeile(m, "window_close", "zustand_x_haltezeit", f"{z}|{hk}",
                      g[(g["haltezeit_klasse"] == hk) & (g["zustand_vibration"] == z)])
    return pd.DataFrame(zeilen)


def primaersignatur() -> pd.DataFrame:
    p = nur_entwicklung(pd.read_csv(PRIMAERSIGNATUR), "events_primaersignatur")
    p = p[(p["ereignisart"] == "primaer") & (p["anchor_status"] == "ok")]
    aus = []
    for variante, spalte in (("ohne_wiederholung", "signatur_p_ohne_wdh"), ("mit_wiederholung", "signatur_p")):
        ct = pd.crosstab(p[spalte], p["event_class"])
        for sig, row in ct.iterrows():
            klassen = [k for k in ct.columns if row[k] > 0]
            aus.append({"variante": variante, "signatur": sig, **{f"n_{k}": int(row[k]) for k in ct.columns},
                        "klassen_mit_vorkommen": len(klassen), "klassen": "|".join(klassen),
                        "definition": "Signatur des Primaeraustauschs (Datenframes Knoten<->Koordinator, Laengen und Richtung) "
                                      "aus events_primaersignatur.csv; primaer, anchor_status ok, Entwicklungssatz"})
    return pd.DataFrame(aus).sort_values(["variante", "klassen_mit_vorkommen"], ascending=[True, False]).reset_index(drop=True)


def main() -> None:
    print("FF1 P0-2: Zustand, Haltezeit, Folgeframe, Primaersignatur")
    det = detailtabelle()
    pruefe_ohne_holdout(det, "Detail")
    agg = aggregat(det)
    sig = primaersignatur()
    schreibe(AUS_DIR / "ff1_zustand_haltezeit_roots.csv", det)
    schreibe(AUS_DIR / "ff1_zustand_haltezeit.csv", agg)
    schreibe(AUS_DIR / "ff1_primaersignatur.csv", sig)

    ok = det[det["anker_status"] == "ok"]
    print("\n   Zustand x Beleg je Zielklasse (ok):")
    print(pd.crosstab([ok["gt_klasse"], ok["zustand_vibration"]], ok["zustand_beleg"]).to_string().replace("\n", "\n      "))
    oc = ok[ok["gt_klasse"].isin(["window_open", "window_close"]) & (ok["zustand_vorheriger_report"] != "")]
    print(f"\n   Gegenprobe Ankerframe gegen Meldungsfolge (open/close mit Vorreport): "
          f"{int((oc['zustand_vibration'] == oc['zustand_vorheriger_report']).sum())} von {len(oc)} gleich")
    print("\n   Zustand x zweiter Frame je Zielklasse (ok):")
    for k in ("window_close", "window_open", "shock"):
        g = ok[ok["gt_klasse"] == k]
        print(f"   {k}:"); print(pd.crosstab(g["zustand_vibration"], g["zweiter_52_vorhanden"], margins=True).to_string().replace("\n", "\n      "))
    g = ok[ok["gt_klasse"] == "window_close"]
    print(f"\n   Haltezeit: ID-Weg gegen Label-Weg, groesste Abweichung "
          f"{(g['haltezeit_s'] - g['haltezeit_label_s']).abs().max():.3f} s; close-Labels in 15 s je Root: "
          f"{sorted(set(g['n_close_labels_15s'].astype(int)))}")
    print("\n   window_close: LR richtig (Klassifikation) nach Zustand:")
    print(pd.crosstab(g["zustand_vibration"], g["richtig_klasse_lr"], margins=True).to_string().replace("\n", "\n      "))
    print("\n   window_close: Zustand x Haltezeit (Konfundierung):")
    print(pd.crosstab(g["haltezeit_klasse"], g["zustand_vibration"], margins=True).to_string().replace("\n", "\n      "))
    print("\n   window_close: LR richtig nach Haltezeit:")
    print(pd.crosstab(g["haltezeit_klasse"], g["richtig_klasse_lr"], margins=True).to_string().replace("\n", "\n      "))
    s = sig[sig["variante"] == "ohne_wiederholung"]
    print(f"\n   Primaersignaturen ohne Wiederholung: {len(s)}; in mehr als einer Klasse: {int((s['klassen_mit_vorkommen'] > 1).sum())}")
    print(s.head(3).to_string(index=False).replace("\n", "\n      "))


if __name__ == "__main__":
    main()
