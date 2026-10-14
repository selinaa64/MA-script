#!/usr/bin/env python3
"""QC: Drift der Zigbee-Zeit gegen die Systemzeit des Raspberry Pi.

NUR LESEND. Das Skript misst; es korrigiert keinen Zeitstempel, aendert
weder D6 (+-0,5 s) noch eine andere Festlegung, rechnet nichts von Problem A
oder B neu und ueberschreibt keine bestehende Ausgabe. E-W-B-GEN und E-COMBI
werden nicht gelesen.

WARUM
    Zwei Uhren stempeln die Aufnahmen:
        eth0, API, Labels, Live-Protokoll   Systemzeit des Pi, bei jedem Paket
                                            bzw. jeder Meldung neu gelesen
        Zigbee                              Systemzeit NUR beim ersten Frame,
                                            danach zaehlt der Timer des
                                            nRF-Sticks weiter
                                            (sniffer_file/nrf802154_sniffer.py,
                                            correct_time)
    Laufen beide Uhren verschieden schnell, wandert der Versatz zwischen
    Zigbee und allem anderen mit der Laufzeit der Aufnahme. Der Live-Lauf vom
    02.10.2026 hat das gezeigt. Hier wird am vorhandenen Datensatz gemessen,
    wie gross, wie linear und wie sicher bestimmbar diese Drift ist. Welche
    der beiden Uhren "richtig" geht, laesst sich daraus nicht sagen; gemessen
    wird die Differenz.

VORZEICHEN (gilt fuer jede Zahl in jeder Ausgabe)
    offset_s  = Referenzzeit (Pi / eth0) - Zigbee-Zeit
    drift_ppm = Aenderung von offset_s je Sekunde Laufzeit, mal 10^6
    Negative Drift heisst: die Zigbee-Zeit laeuft der Systemzeit voraus, und
    der Vorsprung waechst. Die Laufzeit t zaehlt ab dem ersten Zigbee-Frame
    der rohen Aufnahme (dort setzt der Sniffer seine Uhr).

REFERENZQUELLEN je Run, in fester Rangfolge (nicht nach Ergebnis gewaehlt)
    a3_paket     Beginn des 8444-Blocks auf eth0, der die Meldung traegt,
                 minus Zigbee-Anker (events_folgeverkehr.csv,
                 a3_ref_versatz_s). Nur Konfiguration B und D
    a2_block     Beginn des eigenen 443-Blocks auf eth0 minus Zigbee-Anker
                 (a2_versatz_s, nur a2_eigener). Nur C und D
    api          Empfangszeit der Long-Poll-Meldung minus Zigbee-Anker
                 (events_anker.csv, api_minus_zigbee_s). Enthaelt den
                 Zustellverzug, deshalb letzter Rang
    live_verzug  Live-Laeufe: Systemzeit bei Ankunft im Tracker minus
                 Frame-Zeitstempel, Median je 10 s (live_logs/*/diagnose.csv).
                 Enthaelt den Transportverzug (Millisekunden)
    Der Versatz enthaelt immer auch die Reaktionszeit der Zentrale. Die
    Drift ist seine STEIGUNG; ein konstanter Anteil stoert sie nicht.
    Jede vorhandene Quelle wird geschaetzt; die ranghoechste ist die
    Hauptquelle des Runs, die anderen dienen dem Vergleich.
    a3_paket, a2_block und api sind KEINE unabhaengigen Uhren: alle drei
    lesen dieselbe Systemzeit des Pi und beziehen sich auf denselben
    Zigbee-Anker. Es sind verschiedene Cross-Layer-Signaturen desselben
    Ereignisses. Stimmen ihre Steigungen ueberein, zeigt das, dass die
    Schaetzung nicht an einer Signatur haengt - nicht, dass zwei Uhren
    dasselbe messen.

SCHAETZUNG
    Hauptschaetzer ist Theil-Sen (Median aller paarweisen Steigungen) mit dem
    95-%-Konfidenzintervall nach Sen (1968). Grund: einzelne Meldungen werden
    verspaetet zugestellt (Zehntelsekunden); die gewoehnliche Regression
    kippt daran, der Median nicht. Die gewoehnliche Regression (OLS) steht
    nur zum Vergleich daneben.
    Ausreisser werden MARKIERT und gezaehlt, nie entfernt: ein Punkt, dessen
    Rest groesser ist als AUSREISSER_MAD_FAKTOR robuste Streuungen
    (1,4826 * MAD), mindestens aber AUSREISSER_MIN_S. Alle Zahlen eines Runs
    stammen aus ALLEN seinen Punkten.

FIT_OFFSET_START_S UND FIT_OFFSET_ENDE_S
    sind die Werte der Theil-Sen-Geraden am ersten Zigbee-Frame und am Ende
    der Aufnahme. Sie enthalten den konstanten Reaktions- bzw. Zustellversatz
    der jeweiligen Quelle (Zentrale, Long-Poll, Transport) und sind deshalb
    NICHT der physikalische Versatz der beiden Uhren. Der Uhrenversatz ist
    am ersten Frame per Konstruktion null und waechst mit der Drift; die
    Groesse, auf die es ankommt, ist die Steigung (drift_theilsen_ppm). Die
    Differenz fit_offset_ende_s - fit_offset_start_s ist der ueber die
    Aufnahme aufgelaufene Uhrenversatz laut Fit.

BELASTBAR ist ein Fit nur, wenn alle vier Bedingungen gelten (Festlegung vom
04.10.2026):
    mindestens MIN_PUNKTE Vergleichspunkte            (unter 5 Punkten gibt es
                                                      kein 95-%-Intervall
                                                      nach Sen)
    Punkte decken MIN_ANTEIL der Run-Dauer ab ODER MIN_SPANNE_S
    Rest-MAD hoechstens MAX_MAD_S
    Konfidenzintervall hoechstens MAX_KI_BREITE_PPM breit
    Sonst steht in grund, woran es scheitert. Ein Run ohne gemeinsame
    Referenz bekommt keinen Fit.
    Das Intervall nach Sen ist bei 5 Punkten sehr weit (es umfasst fast alle
    der 10 paarweisen Steigungen); die Grenze von MAX_KI_BREITE_PPM ist dort
    konservativ. Das ist gewollt und wird nicht gelockert.

AUFNAHMEENDE (nur Baselines; KEIN Fit)
    Die Baselines haben keine Ereignisse, also keine Vergleichspunkte. Es
    bleibt eine Schranke: der Sniffer wird per timeout nach Systemzeit
    beendet (capture_baseline.sh), spaetestens bei capture_start +
    Nenndauer. Traegt der letzte Zigbee-Frame einen SPAETEREN Zeitstempel,
    war die Zigbee-Zeit dort mindestens um diesen Ueberhang voraus (harte
    Schranke). Wie lange vor dem Stopp der letzte Frame wirklich kam, ist
    unbekannt; angenommen wird hoechstens die groesste Luecke zwischen zwei
    Frames dieses Runs. Daraus folgt die zweite Schranke - sie ist eine
    Annahme, keine Messung. Ergebnis ist ein Intervall, kein Driftwert.
    Gelesen wird die ROHE Aufnahme (pipeline_output/extracted/zigbee): die
    aufbereiteten Tabellen sind auf das Gueltigkeitsfenster beschnitten und
    enden frueher (bei B-LONG 14,5 s vor dem letzten rohen Frame).

AUSGABE: pipeline_output/qc/clock_drift/
    drift_je_run.csv        je Run und Quelle eine Zeile
    drift_punkte.csv        jeder Vergleichspunkt mit Rest und Markierung
    drift_aufnahmeende.csv  Schranken der Baselines
    drift_erwartung.csv     Versatz nach 15 min bis 24 h fuer die gemessene Drift
    drift_verlauf.png       Versatz ueber die Laufzeit je Run (Hauptquelle)
    drift_ppm_je_run.png    Drift mit Intervall je Run, nach Aufnahmezeit
    drift_reste.png         Reste der belastbaren Fits

Aufruf: python NEW_analysis_captures/analyse_clock_drift.py   (aus 02_BL_events/)
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import theilslopes

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import ANALYSIS_NEW_DIR, DATASET_ROOT, EXTRACTED_ZIGBEE_DIR, QC_DIR

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyse_kern import lies_tabelle, plt, schreibe_csv

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "features"))
from build_windows import AUSGESCHLOSSEN, lade_runs

EREIGNIS_DIR = ANALYSIS_NEW_DIR / "events"
LIVE_DIR = Path(__file__).resolve().parents[1] / "live_logs"
AUS_DIR = QC_DIR / "clock_drift"

RANGFOLGE = ("a3_paket", "a2_block", "api")

# Live-Laeufe des eingefrorenen Stands (04.10.2026). Fest aufgezaehlt statt
# live_logs/*/diagnose.csv zu globben: spaetere Live-Logs (z. B. die Laeufe vom
# 04.10. nachmittags) wuerden sonst die Zahl der belastbaren Fits und den Bereich
# der Makros UhrDriftPpmMin/Max veraendern, ohne dass der Entwicklungssatz sich
# geaendert hat. Neue Laeufe hier bewusst eintragen.
LIVE_LAEUFE = ("20261002_091552_funktion", "20261002_091803_funktion")

# --- Kriterien fuer "belastbar" (Festlegung der Nutzerin, 04.10.2026) ---
MIN_PUNKTE = 5
MIN_ANTEIL = 0.5            # Anteil der Run-Dauer, den die Punkte abdecken ...
MIN_SPANNE_S = 300.0        # ... oder mindestens diese Spanne
MAX_MAD_S = 0.005
MAX_KI_BREITE_PPM = 30.0
KONFIDENZ = 0.95

# --- Markierung von Ausreissern (nur Kennzeichnung, nie Entfernen) ---
# 5 robuste Streuungen; die Untergrenze von 10 ms verhindert, dass bei sehr
# ruhigen Runs (MAD unter 1 ms) gewoehnliches Paketrauschen markiert wird.
AUSREISSER_MAD_FAKTOR = 5.0
AUSREISSER_MIN_S = 0.010
MAD_ZU_SIGMA = 1.4826

# Nenndauer der Baselines aus capture_baseline.sh (DURATION je Bedingung)
NENNDAUER_S = {"B-LONG": 86400, "B-LONG-A": 43200}
NENNDAUER_KURZ_S = 900

ERWARTUNG_DAUERN = (("15 min", 900), ("1 h", 3600), ("6 h", 21600), ("12 h", 43200),
                    ("24 h", 86400))
BEISPIEL_PPM = 160.0


# ----------------------------------------------------------------- Schaetzung
def schaetze(t: np.ndarray, y: np.ndarray) -> dict:
    """Theil-Sen (Hauptschaetzer, mit Intervall nach Sen) und OLS (Vergleich)
    fuer offset_s = y ueber der Laufzeit t. Reste und Ausreisser beziehen
    sich auf die Theil-Sen-Gerade."""
    steigung, _, tief, hoch = theilslopes(y, t, alpha=KONFIDENZ)
    achse = float(np.median(y - steigung * t))
    rest = y - (steigung * t + achse)
    mad = float(np.median(np.abs(rest)))
    grenze = max(AUSREISSER_MAD_FAKTOR * MAD_ZU_SIGMA * mad, AUSREISSER_MIN_S)
    ols_steigung, ols_achse = np.polyfit(t, y, 1)
    ols_rest = y - (ols_steigung * t + ols_achse)
    ols_se = (np.sqrt(ols_rest.var(ddof=2) / ((t - t.mean()) ** 2).sum())
              if len(t) > 2 else np.nan)
    return {"steigung": float(steigung), "achse": achse, "ki_tief": float(tief),
            "ki_hoch": float(hoch), "rest": rest, "mad": mad, "ausreisser": np.abs(rest) > grenze,
            "ols_steigung": float(ols_steigung), "ols_se": float(ols_se),
            "ols_rest_sd": float(ols_rest.std(ddof=2)) if len(t) > 2 else np.nan}


def beurteile(n: int, spanne_s: float, anteil: float, mad: float, ki_breite_ppm: float) -> str:
    """Leerer Text = belastbar; sonst die Gruende, an denen es scheitert."""
    gruende = []
    if n < MIN_PUNKTE:
        gruende.append(f"nur {n} Vergleichspunkte (mindestens {MIN_PUNKTE})")
    if not (anteil >= MIN_ANTEIL or spanne_s >= MIN_SPANNE_S):
        gruende.append(f"Punkte decken {anteil:.0%} der Dauer und {spanne_s:.0f} s ab "
                       f"(mindestens {MIN_ANTEIL:.0%} oder {MIN_SPANNE_S:.0f} s)")
    if not mad <= MAX_MAD_S:
        gruende.append(f"Rest-MAD {mad * 1000:.1f} ms (hoechstens {MAX_MAD_S * 1000:.0f} ms)")
    if not ki_breite_ppm <= MAX_KI_BREITE_PPM:
        gruende.append(f"Konfidenzintervall {ki_breite_ppm:.0f} ppm breit "
                       f"(hoechstens {MAX_KI_BREITE_PPM:.0f})")
    return "; ".join(gruende)


def zeile_fuer(kopf: dict, quelle: str, haupt: bool, t: np.ndarray, y: np.ndarray,
               dauer_s: float) -> tuple[dict, dict | None]:
    """Eine Zeile von drift_je_run.csv und, wenn geschaetzt wurde, der Fit."""
    zeile = kopf | {"referenzquelle": quelle, "hauptquelle": haupt, "n_punkte": len(t)}
    leer = dict.fromkeys(
        ["t_erster_punkt_s", "t_letzter_punkt_s", "spanne_punkte_s", "anteil_der_dauer",
         "drift_theilsen_ppm", "ki95_tief_ppm", "ki95_hoch_ppm", "ki95_breite_ppm",
         "drift_ols_ppm", "ols_standardfehler_ppm", "fit_offset_start_s", "fit_offset_ende_s",
         "rest_mad_ms", "ols_rest_sd_ms", "n_ausreisser"], "")
    if len(t) < 3 or np.ptp(t) == 0:
        grund = ("keine gemeinsame Referenz zwischen Zigbee und Systemzeit" if len(t) == 0
                 else f"nur {len(t)} Vergleichspunkte, kein Fit")
        return zeile | leer | {"belastbar": False, "grund": grund}, None
    f = schaetze(t, y)
    spanne = float(np.ptp(t))
    anteil = spanne / dauer_s
    breite = (f["ki_hoch"] - f["ki_tief"]) * 1e6
    grund = beurteile(len(t), spanne, anteil, f["mad"], breite)
    return zeile | {
        "t_erster_punkt_s": round(float(t.min()), 1), "t_letzter_punkt_s": round(float(t.max()), 1),
        "spanne_punkte_s": round(spanne, 1), "anteil_der_dauer": round(anteil, 3),
        "drift_theilsen_ppm": round(f["steigung"] * 1e6, 1),
        "ki95_tief_ppm": round(f["ki_tief"] * 1e6, 1), "ki95_hoch_ppm": round(f["ki_hoch"] * 1e6, 1),
        "ki95_breite_ppm": round(breite, 1),
        "drift_ols_ppm": round(f["ols_steigung"] * 1e6, 1),
        "ols_standardfehler_ppm": round(f["ols_se"] * 1e6, 1),
        "fit_offset_start_s": round(f["achse"], 4),
        "fit_offset_ende_s": round(f["achse"] + f["steigung"] * dauer_s, 4),
        "rest_mad_ms": round(f["mad"] * 1000, 2), "ols_rest_sd_ms": round(f["ols_rest_sd"] * 1000, 2),
        "n_ausreisser": int(f["ausreisser"].sum()),
        "belastbar": grund == "", "grund": grund}, f


# ------------------------------------------------------------------- Eingaben
def lade_vergleichspunkte(runs: pd.DataFrame) -> pd.DataFrame:
    """Je Zigbee-Anker der Ereignisruns die vorhandenen Versaetze, lang:
    condition, run, quelle, t_s (ab erstem Zigbee-Frame), offset_s."""
    anker = pd.DataFrame(lies_tabelle(EREIGNIS_DIR / "events_anker.csv"))
    folge = pd.DataFrame(lies_tabelle(EREIGNIS_DIR / "events_folgeverkehr.csv"))
    if set(anker["condition"]) & set(AUSGESCHLOSSEN):
        raise ValueError("Ausgeschlossene Aufnahme in der Ankertabelle")
    a = anker.merge(folge[["condition", "run", "event_id", "a3_ref_versatz_s", "a2_versatz_s",
                           "a2_eigener"]], on=["condition", "run", "event_id"], how="left")
    a = a[a["anchor_status"] == "ok"]
    erster = {(r.condition, r.run): int(r.zigbee_first_ns) for r in runs.itertuples()}
    a["t_s"] = [(int(ns) - erster[(c, r)]) / 1e9
                for c, r, ns in zip(a["condition"], a["run"], a["anker_ns"])]
    teile = []
    for quelle, spalte, maske in (
            ("a3_paket", "a3_ref_versatz_s", a["a3_ref_versatz_s"] != ""),
            ("a2_block", "a2_versatz_s", (a["a2_versatz_s"] != "") & (a["a2_eigener"] == "True")),
            ("api", "api_minus_zigbee_s", a["api_minus_zigbee_s"] != "")):
        g = a.loc[maske, ["condition", "run", "event_id", "anker_ns", "t_s", spalte]].copy()
        g = g.rename(columns={spalte: "offset_s"}).assign(quelle=quelle)
        g["offset_s"] = g["offset_s"].astype(float)
        # zwei Meldungen koennen denselben Funkframe als Anker haben: ein Punkt
        teile.append(g.drop_duplicates(["condition", "run", "anker_ns"]))
    return pd.concat(teile, ignore_index=True)


def lade_live() -> list[dict]:
    """Je Live-Lauf die Diagnosezeilen mit gemessenem Verzug."""
    laeufe = []
    for pfad in (LIVE_DIR / name / "diagnose.csv" for name in LIVE_LAEUFE):
        if not pfad.exists():
            raise FileNotFoundError(f"Live-Lauf aus LIVE_LAEUFE fehlt: {pfad}")
        z = [r for r in lies_tabelle(pfad) if r["verzug_median_s"] != ""]
        alle = lies_tabelle(pfad)
        if not alle:
            continue
        laeufe.append({"name": pfad.parent.name,
                       "t": np.array([float(r["laufzeit_s"]) for r in z]),
                       "y": np.array([float(r["verzug_median_s"]) for r in z]),
                       "dauer_s": float(alle[-1]["laufzeit_s"])})
    return laeufe


# ------------------------------------------------------------- Aufnahmeende
def rohe_framezeiten_ns(cond: str, run: str) -> np.ndarray:
    """Zeitstempel aller Frames der rohen Zigbee-Aufnahme, in Nanosekunden.
    Aus dem Text gerechnet, nicht ueber eine Gleitkommazahl."""
    roh = pd.read_csv(EXTRACTED_ZIGBEE_DIR / cond / run / f"{cond}_{run}_ZIGBEE.csv",
                      usecols=["frame_time_epoch"], dtype=str)["frame_time_epoch"]
    teile = roh.str.split(".", n=1, expand=True)
    return (teile[0].astype("int64") * 10**9
            + teile[1].str.ljust(9, "0").str[:9].astype("int64")).to_numpy()


def aufnahmeende(runs: pd.DataFrame) -> list[dict]:
    """Schranke fuer den Versatz am Ende jeder Baseline. Kein Fit."""
    zeilen = []
    for r in runs[runs["art"] == "baseline"].itertuples():
        labels = {z["action"]: float(z["epoch"]) for z in lies_tabelle(
            DATASET_ROOT / "baselines" / r.condition / r.run / "labels.csv")}
        nenn = NENNDAUER_S.get(r.condition, NENNDAUER_KURZ_S)
        gemessen = labels["capture_end"] - labels["capture_start"]
        if not nenn <= gemessen < nenn + 120:
            raise ValueError(f"{r.condition}/{r.run}: Nenndauer {nenn} s passt nicht zu den "
                             f"Labels ({gemessen:.0f} s)")
        stopp = labels["capture_start"] + nenn
        zeiten = rohe_framezeiten_ns(r.condition, r.run)
        if (zeiten[0], zeiten[-1]) != (int(r.zigbee_first_ns), int(r.zigbee_last_ns)):
            raise ValueError(f"{r.condition}/{r.run}: rohe Aufnahme und Run-Index nennen "
                             f"verschiedene erste/letzte Frames")
        erster, letzter = zeiten[0] / 1e9, zeiten[-1] / 1e9
        laufzeit = letzter - erster
        luecke = float(np.diff(zeiten).max()) / 1e9
        ueberhang = letzter - stopp
        # offset = wahre Systemzeit des letzten Frames - sein Zigbee-Stempel;
        # wahre Zeit <= stopp (hart) und >= stopp - luecke (Annahme)
        oben, unten = -ueberhang, -ueberhang - luecke
        zeilen.append({
            "condition": r.condition, "run": r.run, "nenndauer_s": nenn,
            "laufzeit_zigbee_s": round(laufzeit, 1), "frames_roh": len(zeiten),
            "letzter_zigbee_stempel_minus_sniffer_stopp_s": round(ueberhang, 3),
            "groesste_frame_luecke_s": round(luecke, 2),
            "offset_ende_hoechstens_s": round(oben, 3),
            "offset_ende_mindestens_s_annahme": round(unten, 3),
            "drift_schranke_hart_ppm": round(oben / laufzeit * 1e6, 1),
            "drift_schranke_annahme_ppm": round(unten / laufzeit * 1e6, 1),
            "intervallbreite_ppm": round(luecke / laufzeit * 1e6, 1),
            "zigbee_stempel_nach_stopp": ueberhang > 0,
            "bewertung": "nicht per Fit bestimmbar; nur Schranke aus dem Aufnahmeende"})
    return zeilen


# --------------------------------------------------------------------- Plots
def plot_verlauf(fits: list[dict]) -> None:
    """Versatz ueber der Laufzeit, je Run mit Fit ein Feld (Hauptquelle)."""
    spalten = 5
    zeilen = int(np.ceil(len(fits) / spalten))
    fig, achsen = plt.subplots(zeilen, spalten, figsize=(3.4 * spalten, 2.5 * zeilen),
                               squeeze=False)
    for ax, f in zip(achsen.ravel(), fits):
        t, y, fit = f["t"], f["y"], f["fit"]
        gerade = fit["steigung"] * t + fit["achse"]
        hoehe = max(0.02, 8 * MAD_ZU_SIGMA * fit["mad"])
        unten, oben = gerade.min() - hoehe, gerade.max() + hoehe
        normal = ~fit["ausreisser"]
        ax.plot(t[normal], y[normal], "o", ms=3, color="tab:blue")
        aus = fit["ausreisser"]
        ax.plot(t[aus], np.clip(y[aus], unten, oben), "x", ms=6, color="tab:red")
        ax.plot(t, gerade, "-", lw=1, color="black")
        ax.set_ylim(unten, oben)
        ax.set_title(f"{f['name']}\n{f['quelle']}, {fit['steigung'] * 1e6:.0f} ppm"
                     f"{'' if f['belastbar'] else ' (nicht belastbar)'}", fontsize=8)
        ax.tick_params(labelsize=7)
    for ax in achsen.ravel()[len(fits):]:
        ax.axis("off")
    fig.supxlabel("Laufzeit seit dem ersten Zigbee-Frame (s)")
    fig.supylabel("offset_s = Referenzzeit - Zigbee-Zeit (s); rote Kreuze: markierte "
                  "Ausreisser, am Rand abgeschnitten")
    fig.tight_layout()
    fig.savefig(AUS_DIR / "drift_verlauf.png", dpi=130)
    plt.close(fig)


def plot_ppm(tabelle: pd.DataFrame) -> None:
    """Drift mit 95-%-Intervall je Run (Hauptquelle), nach Aufnahmezeit."""
    g = tabelle[(tabelle["hauptquelle"]) & (tabelle["drift_theilsen_ppm"] != "")].copy()
    g = g.sort_values("aufnahme_beginn_utc").reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(max(8, 0.42 * len(g)), 4.5))
    farbe = {"a3_paket": "tab:blue", "a2_block": "tab:orange", "api": "tab:green",
             "live_verzug": "tab:purple"}
    for i, r in g.iterrows():
        ppm = float(r["drift_theilsen_ppm"])
        ax.errorbar(i, ppm, yerr=[[ppm - float(r["ki95_tief_ppm"])],
                                  [float(r["ki95_hoch_ppm"]) - ppm]],
                    fmt="o" if r["belastbar"] else "x", color=farbe[r["referenzquelle"]],
                    capsize=3, ms=5)
    ax.set_xticks(range(len(g)))
    ax.set_xticklabels([f"{r.run_name}\n{r.aufnahme_beginn_utc[:10]}" for r in g.itertuples()],
                       rotation=90, fontsize=7)
    belastbar = g[g["belastbar"]]["drift_theilsen_ppm"].astype(float)
    if len(belastbar):
        ax.set_ylim(belastbar.min() - 60, belastbar.max() + 60)
        ax.axhline(belastbar.median(), color="grey", lw=0.8, ls="--")
    ax.set_ylabel("Drift (ppm), Theil-Sen mit 95-%-Intervall")
    ax.set_title("Drift je Run (Hauptquelle); Punkt = belastbar, Kreuz = nicht belastbar; "
                 "blau a3_paket, orange a2_block, gruen api, violett live", fontsize=9)
    fig.tight_layout()
    fig.savefig(AUS_DIR / "drift_ppm_je_run.png", dpi=130)
    plt.close(fig)


def plot_reste(punkte: pd.DataFrame, tabelle: pd.DataFrame) -> None:
    """Reste der belastbaren Fits je Quelle, in Millisekunden."""
    gut = {(r.run_name, r.referenzquelle) for r in tabelle.itertuples() if r.belastbar}
    p = punkte[[(n, q) in gut for n, q in zip(punkte["run_name"], punkte["referenzquelle"])]]
    quellen = [q for q in (*RANGFOLGE, "live_verzug") if (p["referenzquelle"] == q).any()]
    if not quellen:
        return
    fig, achsen = plt.subplots(1, len(quellen), figsize=(4.2 * len(quellen), 3.4), squeeze=False)
    for ax, q in zip(achsen.ravel(), quellen):
        rest = p.loc[p["referenzquelle"] == q, "rest_ms"].astype(float)
        ax.hist(rest.clip(-25, 25), bins=np.arange(-25, 25.5, 1), color="tab:blue")
        ax.set_title(f"{q}: {len(rest)} Punkte, MAD {rest.abs().median():.2f} ms; "
                     f"|Rest| > 25 ms am Rand", fontsize=8)
        ax.set_xlabel("Rest zur Theil-Sen-Geraden (ms)")
    fig.tight_layout()
    fig.savefig(AUS_DIR / "drift_reste.png", dpi=130)
    plt.close(fig)


# ---------------------------------------------------------------------- main
def main() -> None:
    runs = lade_runs()
    runs = runs[runs["rolle"] == "entwicklung"]
    if set(runs["condition"]) & set(AUSGESCHLOSSEN):
        raise ValueError("Ausgeschlossene Aufnahme in der Runliste")
    AUS_DIR.mkdir(parents=True, exist_ok=True)
    vergleich = lade_vergleichspunkte(runs)

    tabelle, punkte, fits = [], [], []

    def nimm(kopf: dict, quelle: str, haupt: bool, t, y, dauer_s: float) -> None:
        zeile, fit = zeile_fuer(kopf, quelle, haupt, np.asarray(t, float), np.asarray(y, float),
                                dauer_s)
        tabelle.append(zeile)
        if fit is None:
            return
        for ti, yi, ri, ai in zip(t, y, fit["rest"], fit["ausreisser"]):
            punkte.append({"run_name": kopf["run_name"], "referenzquelle": quelle,
                           "hauptquelle": haupt, "t_s": round(float(ti), 3),
                           "offset_s": round(float(yi), 4), "rest_ms": round(float(ri) * 1000, 2),
                           "ausreisser": bool(ai)})
        if haupt:
            fits.append({"name": kopf["run_name"], "quelle": quelle, "t": np.asarray(t, float),
                         "y": np.asarray(y, float), "fit": fit, "belastbar": zeile["belastbar"]})

    for r in runs.itertuples():
        dauer = (int(r.zigbee_last_ns) - int(r.zigbee_first_ns)) / 1e9
        kopf = {"run_name": f"{r.condition}/{r.run}", "art": r.art,
                "konfiguration": r.konfiguration,
                "aufnahme_beginn_utc": pd.Timestamp(int(r.zigbee_first_ns), unit="ns",
                                                    tz="UTC").isoformat(timespec="seconds"),
                "dauer_s": round(dauer, 1)}
        g = vergleich[(vergleich["condition"] == r.condition) & (vergleich["run"] == r.run)]
        vorhanden = [q for q in RANGFOLGE if (g["quelle"] == q).any()]
        if not vorhanden:
            nimm(kopf, "keine", True, [], [], dauer)
            continue
        for q in vorhanden:
            p = g[g["quelle"] == q].sort_values("t_s")
            nimm(kopf, q, q == vorhanden[0], p["t_s"].to_numpy(), p["offset_s"].to_numpy(), dauer)

    for lauf in lade_live():
        kopf = {"run_name": f"live/{lauf['name']}", "art": "live", "konfiguration": "",
                "aufnahme_beginn_utc": pd.Timestamp(
                    lauf["name"][:15].replace("_", "T")).isoformat(timespec="seconds"),
                "dauer_s": round(lauf["dauer_s"], 1)}
        nimm(kopf, "live_verzug", True, lauf["t"], lauf["y"], lauf["dauer_s"])

    ende = aufnahmeende(runs)
    schreibe_csv(AUS_DIR / "drift_je_run.csv", tabelle)
    schreibe_csv(AUS_DIR / "drift_punkte.csv", punkte)
    schreibe_csv(AUS_DIR / "drift_aufnahmeende.csv", ende)

    t = pd.DataFrame(tabelle)
    gut = t[(t["belastbar"]) & (t["hauptquelle"])]
    ppm = gut["drift_theilsen_ppm"].astype(float)
    erwartung = [{"dauer": name, "sekunden": s,
                  f"offset_bei_{BEISPIEL_PPM:.0f}_ppm_s": round(s * BEISPIEL_PPM / 1e6, 2),
                  "offset_median_belastbar_s": round(s * ppm.median() / 1e6, 2),
                  "offset_kleinste_drift_s": round(s * ppm.max() / 1e6, 2),
                  "offset_groesste_drift_s": round(s * ppm.min() / 1e6, 2)}
                 for name, s in ERWARTUNG_DAUERN]
    schreibe_csv(AUS_DIR / "drift_erwartung.csv", erwartung)

    plot_verlauf(fits)
    plot_ppm(t)
    plot_reste(pd.DataFrame(punkte), t)

    # ------------------------------------------------------------ Bericht
    print("Clock-Drift (nur lesend). offset_s = Referenzzeit(Pi/eth0) - Zigbee-Zeit; "
          "negative Drift = Zigbee-Zeit laeuft voraus\n")
    haupt = t[t["hauptquelle"]]
    print(f"Runs: {len(haupt)} ({(haupt['art'] != 'live').sum()} Entwicklungssatz, "
          f"{(haupt['art'] == 'live').sum()} live); belastbar {int(haupt['belastbar'].sum())}, "
          f"nicht belastbar {int((~haupt['belastbar']).sum())}")
    spalten = ["run_name", "referenzquelle", "n_punkte", "anteil_der_dauer",
               "drift_theilsen_ppm", "ki95_breite_ppm", "drift_ols_ppm", "fit_offset_start_s",
               "fit_offset_ende_s", "rest_mad_ms", "n_ausreisser", "belastbar"]
    with pd.option_context("display.width", 250, "display.max_rows", 200):
        print("\nHauptquelle je Run mit Fit:")
        print(haupt[haupt["drift_theilsen_ppm"] != ""][spalten].to_string(index=False))
        print("\nNicht belastbar oder ohne Fit (Hauptquelle), nach Grund:")
        for grund, g in haupt[~haupt["belastbar"]].groupby("grund"):
            print(f"   {len(g):>2}  {grund}\n       {', '.join(g['run_name'])}")
        neben = t[(~t["hauptquelle"]) & (t["drift_theilsen_ppm"] != "")]
        print("\nWeitere Quellen (Vergleich):")
        print(neben[spalten].to_string(index=False))
    if len(ppm):
        print(f"\nBelastbare Hauptfits: n = {len(ppm)}, Drift Median {ppm.median():.1f} ppm, "
              f"Bereich {ppm.min():.1f} bis {ppm.max():.1f} ppm")
        for quelle, g in gut.groupby("referenzquelle"):
            w = g["drift_theilsen_ppm"].astype(float)
            print(f"   {quelle:<12} n = {len(w):>2}  Median {w.median():.1f}  "
                  f"Bereich {w.min():.1f} bis {w.max():.1f}")
    print("\nAufnahmeende der Baselines (Schranke, kein Fit):")
    with pd.option_context("display.width", 250):
        print(pd.DataFrame(ende)[["condition", "run", "laufzeit_zigbee_s",
                                  "letzter_zigbee_stempel_minus_sniffer_stopp_s",
                                  "groesste_frame_luecke_s", "drift_schranke_hart_ppm",
                                  "drift_schranke_annahme_ppm", "zigbee_stempel_nach_stopp"]]
              .to_string(index=False))
    print("\nErwarteter Versatz:")
    print(pd.DataFrame(erwartung).to_string(index=False))
    print(f"\nAusgabe: {AUS_DIR}")


if __name__ == "__main__":
    main()
