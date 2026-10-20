#!/usr/bin/env python3
"""FF1, P1-4: Die Auffaelligkeit der 5-s-Stufe bei Schliessereignissen (19.10.2026).

Ausgangsbefund (ff1_zustand_haltezeit.csv): bei aktivem Erschuetterungs-
zustand wird window_close nach ~5 s Haltezeit in 9 von 10 Faellen richtig
klassifiziert (LR), nach ~15 s in 0 von 10, obwohl in beiden Stufen kein
zweiter 52-B-Frame vorliegt. Dieses Skript prueft an den Rohframes und den
eingefrorenen OOF-Vorhersagen, ob sich der Unterschied aus Folgeframes, dem
Poll-Timing oder ueberlappenden Kommunikationsvorgaengen erklaeren laesst.

EINGABEN (eingefroren, nur gelesen)
    evaluation/ff1/ff1_zustand_haltezeit_roots.csv   Ziel-Roots mit Zustand und Haltezeit
    problem_b/kandidaten_gt.csv                       die 13 Merkmale je Root
    problem_b/klassifikation/vorhersagen.csv          OOF-Wahrscheinlichkeiten (LR pooled)
    analysis_new/events/events_folgeverkehr.csv       A2-/A3-Sicht je Ereignis
    prepared/zigbee/<cond>/<run>/<cond>_<run>_ZIGBEE.csv   Rohframes (Polls)
    problem_b/live_modell/lr_kern_abstand_parameter.json   finales LR-Modell
                                                      (NUR fuer die Zerlegung
                                                      der Logit-Differenz; es
                                                      ist nicht das OOF-Modell
                                                      der Falte, sondern ein
                                                      Stellvertreter)

DEFINITIONEN
    Poll                MAC Data Request des Sensorknotens (wie
                        features/build_features.py).
    Poll-Kette          Polls nach dem Anker, solange der Abstand zum
                        vorigen Poll unter 2 s bleibt (NACHLAUF_ABSTAND_NS in
                        build_features.py). kette_n, kette_ende_s = letzter
                        Poll der Kette relativ zum Anker.
    Kontext             [Anker - 0,5 s, Anker + 4,5 s) wie das Merkmals-
                        fenster; polls_im_kontext muss n_polls gleichen.
    polls_vor_anker     Polls im halben Sekunde VOR dem Anker (gehoeren nicht
                        zum eigenen Ereignis).
    oeffnen_kette_bis_close_s   Ende der Poll-Kette des vorangehenden
                        Oeffnens, relativ zum Schliessanker (> -0,5 s heisst:
                        die Kette des Oeffnens reicht in den Kontext des
                        Schliessens hinein).
    Logit-Zerlegung     Beitrag jedes standardisierten Merkmals zur Differenz
                        logit(window_close) - logit(window_shock) im finalen
                        LR-Modell (Koeffizientendifferenz x z-Wert); Summe
                        plus Achsenabschnittsdifferenz = Logit-Differenz.

BEFUND (belegt, siehe Ausgaben)
    - Folgeframe: in beiden Stufen 0 von 10 mit zweitem 52-B-Frame; erklaert
      den Unterschied nicht.
    - Poll-Timing: alle 10 Schliessereignisse der 5-s-Stufe liegen 6,2 bis
      6,7 s nach dem Oeffnen, dessen Poll-Kette (Oeffnen + Erschuetterungs-
      report) 7,0 bis 7,5 s dauert. Im Kontext des Schliessens liegen deshalb
      ein Poll vor dem Anker und ein frueherer erster Poll danach: n_polls
      10 statt 8, erster_poll_s 0,14 bis 0,49 statt 0,50. Bei ~15 s ist die
      Kette des Oeffnens 8 bis 12 s vorbei.
    - Diese beiden Merkmale tragen im finalen Modell den Unterschied der
      Logit-Differenz zwischen der 5-s- und der 15-s-Stufe.
    - A2-/A3-Sicht unterscheidet sich zwischen den Stufen nicht.
    - Gegenprobe an Nicht-Schliessungen: unter den Kandidaten des Fenster-
      sensors (open/close/shock/restore/2-h-Bericht) zeigen genau zwei
      Erschuetterungen dasselbe Ueberlappungsmuster (jeweils ein 46-B-
      Datenframe des Knotens 0,6 s bzw. 5,7 s davor, dessen Poll-Kette noch
      laeuft); beide werden von LR und RF als window_close vorhergesagt.
      Der Bewegungsmelder hat ein anderes Geraeteprofil (12 bis 17 Polls)
      und zaehlt hier nicht.
HYPOTHESE (mit n = 2 gestuetzt, nicht belegt)
    Das Modell erkennt die 5-s-Schliessungen ueber die Ueberlappung mit dem
    vorangehenden Verkehr des Knotens, nicht ueber eine eigene Signatur des
    Schliessens. Im Entwicklungssatz tritt die Ueberlappung beim Fenster-
    sensor fast nur bei diesen 10 Schliessungen auf (Spezifitaetstabelle),
    weil nur die 5-s-Stufe des Versuchsplans ein Ereignis in die Poll-Kette
    des vorigen legt. Die beiden Erschuetterungen mit Ueberlappung stuetzen
    die Hypothese, reichen aber nicht fuer eine Kausalaussage.

AUSGABE unter pipeline_output/evaluation/ff1/
    ff1_haltezeit5_roots.csv         Detail je Ziel-Root (open/close/shock, ok)
    ff1_haltezeit5.csv               Aggregate je Zustand x Haltezeit (window_close)
    ff1_haltezeit5_spezifitaet.csv   Ueberlappungsmuster je Kandidatentyp
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from ff1_gemeinsam import (AUS_DIR, FOLGEVERKEHR, KANDIDATEN_GT, LIVE_MODELL_PARAMETER, SCHEMA, VORHERSAGEN,
                           frames_pfad, lade_kanal, nur_entwicklung, polls_des_knotens, schreibe)

VOR_NS, NACH_NS = 500_000_000, 4_500_000_000           # Merkmalsfenster (features/build_windows.py)
KETTE_ABSTAND_NS = 2_000_000_000                        # NACHLAUF_ABSTAND_NS (features/build_features.py)
SCHWELLE_N_POLLS = 10                                   # Ueberlappungsmuster: n_polls >= 10 ...
SCHWELLE_ERSTER_POLL_S = 0.45                           # ... oder erster Poll frueher als 0,45 s
KLASSEN = ("window_open", "window_close", "shock")


def kette_nach(polls: np.ndarray, t_ns: int) -> tuple[int, float]:
    nach = polls[polls > t_ns]
    if not len(nach):
        return (0, np.nan)
    ende = nach[0]
    n = 1
    for p in nach[1:]:
        if p - ende >= KETTE_ABSTAND_NS:
            break
        ende, n = p, n + 1
    return (n, round((int(ende) - t_ns) / 1e9, 3))


def poll_kennzahlen(roots: pd.DataFrame) -> pd.DataFrame:
    zeilen = []
    cache: dict[tuple[str, str], pd.DataFrame] = {}
    for _, x in roots.iterrows():
        key = (x["condition"], x["run"])
        if key not in cache:
            cache[key] = lade_kanal(frames_pfad(*key))
        z = cache[key]
        t = int(x["kandidat_ns"])
        anker = z[(z["epoch_ns"] == t) & (z["frame_len"] == 52)]
        if len(anker) != 1:
            raise ValueError(f"{x['kandidat_id']}: {len(anker)} 52-B-Frames am Anker")
        knoten = anker["wpan_src16"].iloc[0]
        polls = polls_des_knotens(z, knoten)
        n, ende = kette_nach(polls, t)
        davor = polls[polls < t]
        nach = polls[polls > t]
        # letzter Datenframe des Knotens an den Koordinator vor dem Anker (kein Poll, keine Wiederholung)
        k2c = z[(z["wpan_frame_type"] == "0x0001") & (z["wpan_src16"] == knoten) & (z["wpan_dst16"] == "0x0000")
                & (z["is_retransmission"] != "True") & (z["epoch_ns"] < t)]
        zeilen.append({"kandidat_id": x["kandidat_id"], "kette_n": n, "kette_ende_s": ende,
                       "polls_vor_anker": int(((polls >= t - VOR_NS) & (polls < t)).sum()),
                       "polls_im_kontext": int(((polls >= t - VOR_NS) & (polls < t + NACH_NS)).sum()),
                       "erster_poll_roh_s": round((int(nach[0]) - t) / 1e9, 3) if len(nach) else np.nan,
                       "s_seit_letztem_poll": round((t - int(davor[-1])) / 1e9, 3) if len(davor) else np.nan,
                       "s_seit_letztem_k2c_frame": round((t - int(k2c["epoch_ns"].iloc[-1])) / 1e9, 3) if len(k2c) else np.nan,
                       "letzter_k2c_frame_len": int(k2c["frame_len"].iloc[-1]) if len(k2c) else np.nan})
    return pd.DataFrame(zeilen)


def logit_zerlegung(roots: pd.DataFrame, merkmale: pd.DataFrame) -> pd.DataFrame:
    p = json.loads(LIVE_MODELL_PARAMETER.read_text(encoding="utf-8"))
    M, K = p["merkmale"], p["klassen"]
    imp, mu, sd = (np.array(p[k], dtype=float) for k in ("imputer_median", "skala_mittel", "skala_streuung"))
    W, b = np.array(p["koeffizienten"], dtype=float), np.array(p["achsenabschnitt"], dtype=float)
    X = merkmale.set_index("kandidat_id").loc[roots["kandidat_id"], M].to_numpy(dtype=float)
    X = np.where(np.isnan(X), imp, X)
    Z = (X - mu) / sd
    ic, is_ = K.index("window_close"), K.index("shock")
    beitrag = Z * (W[ic] - W[is_])
    aus = pd.DataFrame({f"logit_cs_{m}": np.round(beitrag[:, j], 4) for j, m in enumerate(M)}, index=roots.index)
    aus["logit_cs_achsenabschnitt"] = round(float(b[ic] - b[is_]), 4)
    aus["logit_cs_gesamt"] = np.round(beitrag.sum(axis=1) + (b[ic] - b[is_]), 4)
    aus["vorhersage_finalmodell"] = np.array(K)[(Z @ W.T + b).argmax(axis=1)]
    return aus


def detail() -> pd.DataFrame:
    r = pd.read_csv(AUS_DIR / "ff1_zustand_haltezeit_roots.csv")
    r = r[(r["anker_status"] == "ok") & r["gt_klasse"].isin(KLASSEN)].copy()
    kg = nur_entwicklung(pd.read_csv(KANDIDATEN_GT), "kandidaten_gt")
    merk = ["n_k2c_52", "n_k2c_51", "n_k2c_43", "n_k2c_sonst", "n_c2k_43", "n_c2k_48", "n_c2k_sonst", "zweiter_52_vorhanden",
            "n_polls", "erster_poll_s", "poll_abstand_median_s", "n_ack_pending", "zweiter_52_abstand_s", "dt_voriger_s"]
    r = r.merge(kg[["kandidat_id"] + [m for m in merk if m not in r.columns]], on="kandidat_id", validate="one_to_one")
    v = pd.read_csv(VORHERSAGEN)
    v = v[(v["schema"] == SCHEMA) & (v["modell"] == "lr")].set_index("kandidat_id")
    for sp in ("p_window_close", "p_shock", "p_window_open", "dt_root_1_s", "vorhersage_root_davor_1"):
        r[sp] = r["kandidat_id"].map(v[sp])
    fv = nur_entwicklung(pd.read_csv(FOLGEVERKEHR), "events_folgeverkehr")
    fv = fv.drop_duplicates("event_id").set_index("event_id")
    for sp in ("a3_sicht_vorhanden", "a3_eigener", "a2_sicht_vorhanden", "a2_eigener"):
        r[sp] = r["gt_primaer_id"].map(fv[sp])

    pk = poll_kennzahlen(r)
    r = r.merge(pk, on="kandidat_id", validate="one_to_one")
    if (r["polls_im_kontext"] != r["n_polls"]).any():
        raise ValueError("polls_im_kontext weicht vom Merkmal n_polls ab")

    # vorangehendes Oeffnen (gleicher Run, letzter open-Root davor) und seine Poll-Kette
    o = r[r["gt_klasse"] == "window_open"].set_index("kandidat_id")
    dt_open, kette_open, bis_close = [], [], []
    for _, x in r.iterrows():
        if x["gt_klasse"] != "window_close":
            dt_open.append(np.nan); kette_open.append(np.nan); bis_close.append(np.nan)
            continue
        g = o[(o["condition"] == x["condition"]) & (o["run"] == x["run"]) & (o["kandidat_ns"] < x["kandidat_ns"])]
        if g.empty:
            dt_open.append(np.nan); kette_open.append(np.nan); bis_close.append(np.nan)
            continue
        op = g.sort_values("kandidat_ns").iloc[-1]
        dt = (int(x["kandidat_ns"]) - int(op["kandidat_ns"])) / 1e9
        dt_open.append(round(dt, 3)); kette_open.append(op["kette_ende_s"]); bis_close.append(round(op["kette_ende_s"] - dt, 3))
    r["oeffnen_dt_s"], r["oeffnen_kette_ende_s"], r["oeffnen_kette_bis_close_s"] = dt_open, kette_open, bis_close
    r["oeffnen_kette_im_kontext"] = (r["oeffnen_kette_bis_close_s"] > -VOR_NS / 1e9).astype(int)
    r["ueberlappungsmuster"] = ((r["n_polls"] >= SCHWELLE_N_POLLS) | (r["erster_poll_s"] < SCHWELLE_ERSTER_POLL_S)).astype(int)

    lz = logit_zerlegung(r, kg)
    r = pd.concat([r, lz], axis=1)
    r["gruppe"] = r["zustand_vibration"] + "|" + r["haltezeit_klasse"].fillna("")
    spalten = (["kandidat_id", "condition", "run", "konfiguration", "gt_klasse", "gt_primaer_id", "zustand_vibration", "haltezeit_s",
                "haltezeit_klasse", "gruppe", "zweiter_52_vorhanden", "zweiter_52_abstand_s", "n_polls", "erster_poll_s",
                "poll_abstand_median_s", "n_ack_pending", "dt_voriger_s", "dt_root_1_s", "vorhersage_root_davor_1",
                "kette_n", "kette_ende_s", "polls_vor_anker", "polls_im_kontext", "erster_poll_roh_s", "s_seit_letztem_poll",
                "s_seit_letztem_k2c_frame", "letzter_k2c_frame_len", "oeffnen_dt_s", "oeffnen_kette_ende_s", "oeffnen_kette_bis_close_s", "oeffnen_kette_im_kontext", "ueberlappungsmuster",
                "a3_sicht_vorhanden", "a3_eigener", "a2_sicht_vorhanden", "a2_eigener",
                "vorhersage_lr", "vorhersage_rf", "vorhersage_d7", "richtig_klasse_lr", "richtig_klasse_rf", "richtig_klasse_d7",
                "p_window_close", "p_shock", "p_window_open", "vorhersage_finalmodell"]
               + [c for c in r.columns if c.startswith("logit_cs_")])
    return r[spalten].sort_values(["gt_klasse", "condition", "run", "kandidat_id"]).reset_index(drop=True)


def aggregat(d: pd.DataFrame) -> pd.DataFrame:
    c = d[d["gt_klasse"] == "window_close"]
    zeilen = []
    gruppen = [("alle", c)] + [(g, c[c["gruppe"] == g]) for g in sorted(c["gruppe"].unique())]
    for name, g in gruppen:
        n = len(g)
        zeilen.append({"gruppe": name, "n": n,
                       "lr_richtig": int(g["richtig_klasse_lr"].sum()), "rf_richtig": int(g["richtig_klasse_rf"].sum()),
                       "d7_richtig": int(g["richtig_klasse_d7"].sum()),
                       "zweiter_52_ja": int(g["zweiter_52_vorhanden"].sum()),
                       "n_polls_mittel": round(g["n_polls"].mean(), 2), "n_polls_min": int(g["n_polls"].min()), "n_polls_max": int(g["n_polls"].max()),
                       "erster_poll_s_mittel": round(g["erster_poll_s"].mean(), 3), "erster_poll_s_min": round(g["erster_poll_s"].min(), 3),
                       "erster_poll_s_max": round(g["erster_poll_s"].max(), 3),
                       "polls_vor_anker_ja": int((g["polls_vor_anker"] > 0).sum()),
                       "kette_ende_s_mittel": round(g["kette_ende_s"].mean(), 2),
                       "s_seit_letztem_k2c_frame_min": round(g["s_seit_letztem_k2c_frame"].min(), 2),
                       "s_seit_letztem_k2c_frame_max": round(g["s_seit_letztem_k2c_frame"].max(), 2),
                       "oeffnen_dt_s_min": round(g["oeffnen_dt_s"].min(), 2), "oeffnen_dt_s_max": round(g["oeffnen_dt_s"].max(), 2),
                       "oeffnen_kette_ende_s_min": round(g["oeffnen_kette_ende_s"].min(), 2), "oeffnen_kette_ende_s_max": round(g["oeffnen_kette_ende_s"].max(), 2),
                       "oeffnen_kette_bis_close_s_min": round(g["oeffnen_kette_bis_close_s"].min(), 2),
                       "oeffnen_kette_bis_close_s_max": round(g["oeffnen_kette_bis_close_s"].max(), 2),
                       "oeffnen_kette_im_kontext": int(g["oeffnen_kette_im_kontext"].sum()),
                       "ueberlappungsmuster": int(g["ueberlappungsmuster"].sum()),
                       "a3_sicht_vorhanden": int(g["a3_sicht_vorhanden"].fillna(0).sum()), "a2_sicht_vorhanden": int(g["a2_sicht_vorhanden"].fillna(0).sum()),
                       "p_window_close_mittel": round(g["p_window_close"].mean(), 3), "p_shock_mittel": round(g["p_shock"].mean(), 3),
                       "finalmodell_gleich_oof": int((g["vorhersage_finalmodell"] == g["vorhersage_lr"]).sum()),
                       "logit_cs_gesamt_mittel": round(g["logit_cs_gesamt"].mean(), 2),
                       "logit_cs_n_polls_mittel": round(g["logit_cs_n_polls"].mean(), 2),
                       "logit_cs_erster_poll_s_mittel": round(g["logit_cs_erster_poll_s"].mean(), 2),
                       "logit_cs_zweiter_52_vorhanden_mittel": round(g["logit_cs_zweiter_52_vorhanden"].mean(), 2),
                       "logit_cs_n_k2c_52_mittel": round(g["logit_cs_n_k2c_52"].mean(), 2),
                       "quelle": "ff1_haltezeit5_roots.csv; Logit-Zerlegung mit live_modell/lr_kern_abstand_parameter.json (Stellvertreter, nicht OOF-Modell)"})
    return pd.DataFrame(zeilen)


def spezifitaet() -> pd.DataFrame:
    kg = nur_entwicklung(pd.read_csv(KANDIDATEN_GT), "kandidaten_gt")
    roots = kg[kg["r1_rolle"] == "root"].copy()
    roots["typ"] = roots["gt_typ"].str.replace(r"^ziel_unsicher:.*", "ziel_unsicher", regex=True)
    hz = pd.read_csv(AUS_DIR / "ff1_zustand_haltezeit_roots.csv").set_index("kandidat_id")["haltezeit_klasse"]
    roots["typ"] = np.where(roots["typ"] == "ziel:window_close",
                            "ziel:window_close " + roots["kandidat_id"].map(hz).fillna("").astype(str), roots["typ"])
    roots["muster"] = (roots["n_polls"] >= SCHWELLE_N_POLLS) | (roots["erster_poll_s"] < SCHWELLE_ERSTER_POLL_S)
    v = pd.read_csv(VORHERSAGEN)
    v = v[(v["schema"] == SCHEMA) & (v["modell"] == "lr")].set_index("kandidat_id")["vorhersage"]
    roots["vorhersage_lr"] = roots["kandidat_id"].map(v)
    zeilen = []
    for typ, g in roots.groupby("typ"):
        zeilen.append({"typ": typ, "roots": len(g), "n_polls_ge_10": int((g["n_polls"] >= SCHWELLE_N_POLLS).sum()),
                       "erster_poll_unter_0_45_s": int((g["erster_poll_s"] < SCHWELLE_ERSTER_POLL_S).sum()),
                       "ueberlappungsmuster": int(g["muster"].sum()),
                       "muster_als_window_close_lr": int((g["muster"] & (g["vorhersage_lr"] == "window_close")).sum()),
                       "ohne_muster_als_window_close_lr": int((~g["muster"] & (g["vorhersage_lr"] == "window_close")).sum()),
                       "n_polls_median": float(g["n_polls"].median()), "erster_poll_s_median": round(float(g["erster_poll_s"].median()), 3),
                       "definition": f"Muster = n_polls >= {SCHWELLE_N_POLLS} oder erster_poll_s < {SCHWELLE_ERSTER_POLL_S}; Root-Kandidaten des Entwicklungssatzes (kandidaten_gt.csv)"})
    return pd.DataFrame(zeilen)


def main() -> None:
    print("FF1 P1-4: 5-s-Stufe der Schliessereignisse")
    d = detail()
    a = aggregat(d)
    s = spezifitaet()
    schreibe(AUS_DIR / "ff1_haltezeit5_roots.csv", d)
    schreibe(AUS_DIR / "ff1_haltezeit5.csv", a)
    schreibe(AUS_DIR / "ff1_haltezeit5_spezifitaet.csv", s)
    pd.set_option("display.width", 220)
    print("\n   window_close je Gruppe:")
    print(a[["gruppe", "n", "lr_richtig", "zweiter_52_ja", "n_polls_mittel", "erster_poll_s_mittel", "polls_vor_anker_ja",
             "oeffnen_dt_s_min", "oeffnen_dt_s_max", "oeffnen_kette_ende_s_min", "oeffnen_kette_ende_s_max", "oeffnen_kette_im_kontext",
             "logit_cs_gesamt_mittel", "logit_cs_n_polls_mittel", "logit_cs_erster_poll_s_mittel"]].to_string(index=False).replace("\n", "\n      "))
    print("\n   Ueberlappungsmuster je Kandidatentyp:")
    print(s[["typ", "roots", "n_polls_ge_10", "erster_poll_unter_0_45_s", "ueberlappungsmuster"]].to_string(index=False).replace("\n", "\n      "))
    oc = d[d["gt_klasse"].isin(("window_open", "window_close", "shock"))]
    print(f"\n   polls_im_kontext == n_polls: {int((oc['polls_im_kontext'] == oc['n_polls']).sum())} von {len(oc)}")


if __name__ == "__main__":
    main()
