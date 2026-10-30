#!/usr/bin/env python3
"""Phase 2, Analyse 1: Statusreports ohne Zustandswechsel (explorativ, nur lesend).

Fragestellung: Woher kommen 52-B-Datenframes des Kontaktsensors, die keinem
Statuswechsel entsprechen (A1-Fehlalarme der Kette), wie verteilen sie sich,
und kann ein passiver Beobachter sie von Ereignismeldungen unterscheiden?

Daten: alle 43 Entwicklungsruns (prepared/zigbee, Gueltigkeitsfenster aus
run_index.csv), Referenz zigbee_events.csv (Statuswechsel), kandidaten_gt.csv
(Rolle/Referenztyp), klassifikation/vorhersagen.csv (LR pooled). GEN/COMBI
ausgeschlossen. Keine Regel wird geaendert.

Ausgaben unter 03_IDS/output/phase2/
    sr_datenframes.csv        alle Datenframes Knoten -> Koordinator beider Sensoren:
                              Laenge, Statuswechsel ja/nein, Kandidatenrolle, Referenztyp
    sr_52b_ohne_wechsel.csv   die 52-B-Frames ohne Wechsel mit Abstand zum vorherigen
                              52-B-Report des Knotens (auch ueber Aufnahmen hinweg)
    sr_rueckstellspur.csv     je Root (alle LR-Vorhersagen): 52-B-Frame DESSELBEN SENDERS
                              29-35 s danach ja/nein, dazu Referenzklasse, Nachlauf,
                              weitere Frames vor dem Suchfenster (Korrektur 27.10.2026)
    sr_zusammenfassung.csv    Kennzahlen
    abb_statusreports.pdf/png Zeitlinie B-LONG und Rueckstellspur nach Referenzklasse

Korrektur 27.10.2026 (Pruefbericht Baseline-/Ereignisanalyse, Punkt B): Die Gruppe der als
shock gemeldeten Zielereignisse hiess "eigenstaendige Erschuetterung (Ziel)", enthaelt nach
Referenzklasse aber 46 shock, 17 window_close und 4 window_open; bei Schliessen/Oeffnen ist
der gefundene Frame die Rueckstellung der kontaktinduzierten Erschuetterung. Die Suche lief
unabhaengig vom Sender immer beim Kontaktknoten. Jetzt: Suche beim Knoten des Root-Frames,
Aufschluesselung nach gt_klasse, Nachlaufpruefung, "ohne zugeordneten Statuswechsel" statt
"Statusreport". Die Spur bleibt eine rueckblickende Beobachtung (Entscheidung fruehestens
35 s nach dem Root), keine validierte Regel.
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ids import konfig  # noqa: E402
from ids.eingaben import zigbee_frames  # noqa: E402

OUT = konfig.OUTPUT_DIR / "phase2"
KONTAKT, BEWEGUNG = "0x748c", "0x7995"       # Kurzadressen nur zur Gruppierung, nie Merkmal
PERIODE_S = 7201.3                           # beobachtete Periode des Berichts ohne Wechsel
RESTORE_VON_S, RESTORE_BIS_S = 29.0, 35.0    # Rueckstellspur (weiter als B1: 29,9-33,6 s)


def schreibe(name: str, df: pd.DataFrame) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT / name, index=False, encoding="utf-8", lineterminator="\n")
    print(f"   geschrieben: output/phase2/{name} ({len(df)} Zeilen)")


def main() -> None:
    ri = pd.read_csv(konfig.RUN_INDEX)
    ri = ri[~ri["condition"].isin(konfig.NICHT_ENTWICKLUNG)]
    ze = pd.read_csv(konfig.PREPARED_DIR / "ground_truth" / "zigbee_events.csv")
    kg = pd.read_csv(konfig.KANDIDATEN_GT, keep_default_na=False)
    v = pd.read_csv(konfig.PROBLEM_B_DIR / "klassifikation" / "vorhersagen.csv", keep_default_na=False)
    v = v[(v["schema"] == konfig.A1_SCHEMA) & (v["modell"] == "lr")].set_index("kandidat_id")["vorhersage"]
    zeilen = []
    for c, run, vf, vt in zip(ri["condition"], ri["run"], ri["valid_from_ns"], ri["valid_to_ns"]):
        z = zigbee_frames(c, run)
        d = z[(z["wpan_frame_type"] == "0x0001") & (z["is_retransmission"] != "True") & (z["wpan_dst16"] == konfig.KOORDINATOR)
              & (z["epoch_ns"] >= vf) & (z["epoch_ns"] <= vt)]
        wechsel = set(ze[(ze["condition"] == c) & (ze["run"] == run)]["frame_epoch_ns"].astype("int64"))
        kk = kg[(kg["condition"] == c) & (kg["run"] == run)].set_index("kandidat_ns")
        for t, src, ln in zip(d["epoch_ns"], d["wpan_src16"], d["frame_len"]):
            k = kk.loc[t] if t in kk.index else None
            zeilen.append({"condition": c, "run": run, "knoten": "kontakt" if src == KONTAKT else ("bewegung" if src == BEWEGUNG else src),
                           "laenge": int(ln), "t_abs_s": round(t / 1e9, 3), "t_rel_s": round((t - vf) / 1e9, 3), "wechsel": t in wechsel,
                           "kandidat": k["r1_rolle"] if k is not None else "", "gt_typ": k["gt_typ"] if k is not None else "",
                           "lr": v.get(k["kandidat_id"], "") if k is not None else ""})
    df = pd.DataFrame(zeilen).sort_values(["t_abs_s"]).reset_index(drop=True)
    schreibe("sr_datenframes.csv", df)

    # 52-B ohne Wechsel: Abstand zum vorherigen 52-B-Report des Kontaktknotens (ueber Aufnahmen hinweg)
    k52 = df[(df["knoten"] == "kontakt") & (df["laenge"] == 52)].sort_values("t_abs_s")
    ohne = []
    for i, x in k52[~k52["wechsel"]].iterrows():
        prev = k52[k52["t_abs_s"] < x["t_abs_s"] - 1]
        p = prev.iloc[-1] if len(prev) else None
        dt = (x["t_abs_s"] - p["t_abs_s"]) if p is not None else np.nan
        ohne.append({**x[["condition", "run", "t_rel_s", "t_abs_s", "kandidat", "gt_typ", "lr"]].to_dict(),
                     "vorheriger_report_run": f"{p['condition']} {p['run']}" if p is not None else "",
                     "vorheriger_report_wechsel": bool(p["wechsel"]) if p is not None else None,
                     "dt_vorheriger_report_s": round(dt, 1) if p is not None else np.nan,
                     "dt_in_perioden": round(dt / PERIODE_S, 4) if p is not None else np.nan,
                     "gleiche_aufnahme": bool(p is not None and p["condition"] == x["condition"] and p["run"] == x["run"])})
    ohne = pd.DataFrame(ohne)
    schreibe("sr_52b_ohne_wechsel.csv", ohne)

    # Rueckstellspur: je Root ein weiterer 52-B-Frame DESSELBEN SENDERS (Knoten des Root-Frames) 29-35 s danach.
    # Korrektur 27.10.2026, siehe Docstring. Spalten:
    #   knoten / sender_geprueft      Knoten des Root-Frames (aus sr_datenframes), gefunden ja/nein
    #   rueckstellung_29_35s          mindestens ein 52-B-Frame dieses Knotens in (t+29 s, t+35 s)
    #   frame_29_35s_mit_wechsel      der gefundene Frame ist laut Referenz ein Statuswechsel
    #   weitere_52b_vor_29s           52-B-Frames desselben Knotens zwischen Root und t+29 s (erneutes oder
    #                                 ueberlagertes Ereignis; dann ist der Frame im Fenster nicht sicher zuzuordnen)
    #   nachlauf_s / nachlauf_ausreichend   Rest der Aufnahme nach dem Root; die Spur ist nur beurteilbar,
    #                                 wenn die Aufnahme bis t+35 s reicht
    dauer = {(c, r): (vt - vf) / 1e9 for c, r, vf, vt in zip(ri["condition"], ri["run"], ri["valid_from_ns"], ri["valid_to_ns"])}
    roots = kg[(kg["r1_rolle"] == "root") & (~kg["condition"].isin(konfig.NICHT_ENTWICKLUNG))].copy()
    roots["lr"] = roots["kandidat_id"].map(v)
    d52 = df[df["laenge"] == 52]
    spur = []
    for _, x in roots.iterrows():
        g = d52[(d52["condition"] == x["condition"]) & (d52["run"] == x["run"])]
        t_abs = int(x["kandidat_ns"]) / 1e9
        t = float(x["t_rel_s"])
        eigener = g[(g["t_abs_s"] - t_abs).abs() < 0.0015]
        knoten = str(eigener["knoten"].iloc[0]) if len(eigener) else ""
        gk = g[g["knoten"] == knoten] if knoten else g.iloc[0:0]
        folg = gk[(gk["t_rel_s"] > t + RESTORE_VON_S) & (gk["t_rel_s"] < t + RESTORE_BIS_S)]
        davor = gk[(gk["t_rel_s"] > t + 0.0015) & (gk["t_rel_s"] <= t + RESTORE_VON_S)]
        typ = x["gt_typ"].split(":")[0] if ":" in x["gt_typ"] else x["gt_typ"]
        rest = dauer[(x["condition"], x["run"])] - t
        spur.append({"kandidat_id": x["kandidat_id"], "condition": x["condition"], "run": x["run"], "t_rel_s": t, "gt_typ": typ,
                     "gt_klasse": x["gt_klasse"], "lr": x["lr"], "knoten_im_run": x["knoten_im_run"], "knoten": knoten,
                     "sender_geprueft": bool(knoten), "rueckstellung_29_35s": bool(len(folg)), "n_frames_29_35s": int(len(folg)),
                     "frame_29_35s_mit_wechsel": bool(folg["wechsel"].any()) if len(folg) else "",
                     "weitere_52b_vor_29s": int(len(davor)), "nachlauf_s": round(rest, 1),
                     "nachlauf_ausreichend": bool(rest >= RESTORE_BIS_S)})
    spur = pd.DataFrame(spur)
    schreibe("sr_rueckstellspur.csv", spur)

    ct = pd.crosstab([df["knoten"], df["laenge"]], df["wechsel"]).reset_index().rename(columns={False: "ohne_wechsel", True: "mit_wechsel"})
    schreibe("sr_frames_je_laenge.csv", ct)
    sh = spur[spur["lr"] == "shock"]
    sz = sh[sh["gt_typ"] == "ziel"]
    ohne_wechsel = sh["gt_typ"].isin(["bericht_2h", "ohne_referenz"])
    zus_dict = {
        "frames_kontakt_52b": int(len(k52)), "davon_ohne_wechsel": int((~k52["wechsel"]).sum()),
        "ohne_wechsel_langzeit_7201s": int((ohne["gleiche_aufnahme"] & (ohne["dt_in_perioden"].sub(1).abs() < 0.001)).sum()),
        "ohne_wechsel_ereignisruns": int((~ohne["condition"].str.startswith("B-")).sum()),
        "periode_median_s": round(float(ohne[ohne["gleiche_aufnahme"]]["dt_vorheriger_report_s"].median()), 1),
        "b_long_a_erster_bericht_perioden_nach_letztem_wechsel": round(float(ohne[(ohne["condition"] == "B-LONG-A")].sort_values("t_abs_s")["dt_in_perioden"].iloc[0]), 4),
        "shock_alerts": int(len(sh)),
        "shock_alerts_sender_kontakt": int((sh["knoten"] == "kontakt").sum()),
        "shock_alerts_nachlauf_ausreichend": int(sh["nachlauf_ausreichend"].sum()),
        "shock_alerts_mit_weiterem_52b_vor_29s": int((sh["weitere_52b_vor_29s"] > 0).sum()),
        # als shock gemeldete ZIELEREIGNISSE, nach Referenzklasse (NICHT nur eigenstaendige Erschuetterungen)
        "shock_alerts_ziel": int(len(sz)),
        "shock_alerts_ziel_mit_rueckstellung": int(sz["rueckstellung_29_35s"].sum()),
    }
    for k in sorted(sz["gt_klasse"].unique()):
        g_ = sz[sz["gt_klasse"] == k]
        zus_dict[f"shock_alerts_ziel_{k}"] = int(len(g_))
        zus_dict[f"shock_alerts_ziel_{k}_mit_rueckstellung"] = int(g_["rueckstellung_29_35s"].sum())
    zus_dict |= {
        "shock_alerts_ohne_zugeordneten_wechsel": int(ohne_wechsel.sum()),
        "shock_alerts_ohne_zugeordneten_wechsel_mit_rueckstellung": int(sh[ohne_wechsel & sh["rueckstellung_29_35s"]].shape[0]),
        "shock_alerts_restore": int((sh["gt_typ"] == "folge_restore").sum()),
        "shock_alerts_restore_mit_rueckstellung": int(sh[(sh["gt_typ"] == "folge_restore") & sh["rueckstellung_29_35s"]].shape[0]),
    }
    zus = pd.DataFrame([zus_dict])
    schreibe("sr_zusammenfassung.csv", zus)

    # Abbildung
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 6.2), gridspec_kw={"height_ratios": [1, 1.1]})
    bl = k52[(k52["condition"] == "B-LONG")]
    a1.vlines(bl[~bl["wechsel"]]["t_rel_s"] / 3600, 0, 1, color="#d9822b", label="52-B-Report ohne Wechsel (12, Abstand 7 201,3 s)")
    c46 = df[(df["condition"] == "B-LONG") & (df["knoten"] == "kontakt") & (df["laenge"] == 46)]
    a1.vlines(c46["t_rel_s"] / 3600, 0, 0.45, color="#1f77b4", lw=0.6, label="46-B-Frame (53, Abstand 1 620,3 s), kein Kandidat")
    a1.set_xlim(0, 24); a1.set_yticks([]); a1.set_xlabel("Stunden seit Aufnahmebeginn (B-LONG, keine Ereignisse)")
    a1.set_title("Periodische Datenframes des Kontaktsensors ohne Statuswechsel", fontsize=10); a1.legend(fontsize=8, loc="upper right")
    gruppen = [(f"ziel:{k}", sz[sz["gt_klasse"] == k]) for k in ("shock", "window_close", "window_open", "motion")
               if (sz["gt_klasse"] == k).any()]
    gruppen += [("folge_restore", sh[sh["gt_typ"] == "folge_restore"]), ("bericht_2h", sh[sh["gt_typ"] == "bericht_2h"]),
                ("ohne_referenz", sh[sh["gt_typ"] == "ohne_referenz"])]
    namen = {"ziel:shock": "Ziel: eigenständige\nErschütterung", "ziel:window_close": "Ziel: Schließen\n(Rückst. der induz.\nErschütterung)",
             "ziel:window_open": "Ziel: Öffnen\n(dto.)", "ziel:motion": "Ziel: Bewegung", "folge_restore": "Rückstellung\n(als shock gemeldet)",
             "bericht_2h": "2-h-Bericht", "ohne_referenz": "52-B-Frame ohne\nzugeordneten Wechsel"}
    xs = [namen[k] for k, _ in gruppen]
    n_ = [len(g_) for _, g_ in gruppen]
    s_ = [int(g_["rueckstellung_29_35s"].sum()) for _, g_ in gruppen]
    a2.bar(xs, n_, color="#dddddd", label="LR-Alerts „shock“ (Referenztyp/-klasse)")
    a2.bar(xs, s_, color="#4c9a4c", label="davon mit 52-B-Frame desselben Senders 29–35 s später")
    for i, (si, ni) in enumerate(zip(s_, n_)):
        a2.text(i, ni + 1, f"{si}/{ni}", ha="center", fontsize=8)
    a2.set_ylabel("Roots"); a2.legend(fontsize=8); a2.tick_params(axis="x", labelsize=7)
    a2.set_title("Rückblickende Spur (explorativ, keine Regel): Frames 29–35 s nach dem Root, nach Referenzklasse", fontsize=10)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"abb_statusreports.{ext}", dpi=200)
    plt.close(fig)
    print("   geschrieben: output/phase2/abb_statusreports.pdf/.png")
    print(zus.T.to_string())


if __name__ == "__main__":
    main()
