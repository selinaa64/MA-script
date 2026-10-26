#!/usr/bin/env python3
"""Thesis-Material aus den FF2-Ausgaben erzeugen: LaTeX-Tabellen und Abbildungen.

Liest nur 03_IDS/output/*.csv (E0, FF2.3) und schreibt nach 03_IDS/output/thesis/.
Keine Kennzahl wird von Hand uebertragen; alle Tabellen entstehen aus den CSV.

Aufruf aus 03_IDS/:  python scripts/make_thesis_material.py
Ausgaben:
    tab_e0_zellen.tex          Zellen x Variante (Entscheidungen, Ausgaenge, Bewertung)
    tab_fehlerbilanz.tex       Stufe der Kette je Sensormeldung und Zelle
    tab_indikatoren.tex        Fehlausloesung der Indikatoren je Run-Gruppe
    abb_architektur.pdf/.png   Architektur und Datenfluss des IDS (aus Code gezeichnet)
    abb_e0_bewertung.pdf/.png  Bewertungskategorien je Zelle (IDS0)
    abb_counter_latenz.pdf/.png Latenz bis zur Sichtbarkeit der Counter-Spruenge
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ids import konfig  # noqa: E402

OUT = konfig.OUTPUT_DIR
TH = OUT / "thesis"
# Nur die primaeren Zellen (Protokoll v2, 14.5): 'Detektor' = Out-of-fold-Meldungsart. Die Diagnosezellen
# '*xdetektor_insample' (finale Tabelle aus denselben Runs) gehen in kein Thesis-Material.
ZELLEN_NAME = {"oraclexoracle": "Oracle × Oracle", "classifier_lrxoracle": "Classifier (LR) × Oracle",
               "oraclexdetektor": "Oracle × Detektor (OOF)", "classifier_lrxdetektor": "Classifier (LR) × Detektor (OOF)",
               "classifier_rfxdetektor": "Classifier (RF) × Detektor (OOF)", "classifier_d7xdetektor": "Classifier (D7) × Detektor (OOF)"}


def primaer(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["zelle"].isin(ZELLEN_NAME)].copy()


def tex(df: pd.DataFrame, name: str, caption: str, label: str, spalten: dict[str, str]) -> None:
    d = df[list(spalten)].rename(columns=spalten)

    def zelle(x) -> str:
        if isinstance(x, float):
            return (f"{x:.3f}" if abs(x - round(x)) > 1e-9 else f"{int(round(x))}").replace(".", ",")
        return str(x).replace("_", "\\_").replace("&", "\\&").replace("%", "\\%")

    kopf = " & ".join(zelle(c) for c in d.columns) + " \\\\\n"
    zeilen = "".join(" & ".join(zelle(x) for x in row) + " \\\\\n" for row in d.itertuples(index=False))
    body = "\\begin{tabular}{l" + "r" * (len(d.columns) - 1) + "}\n\\toprule\n" + kopf + "\\midrule\n" + zeilen + "\\bottomrule\n\\end{tabular}\n"
    (TH / name).write_text(f"% erzeugt von 03_IDS/scripts/make_thesis_material.py, Spezifikation {konfig.SPEZIFIKATION_VERSION}\n"
                           f"\\begin{{table}}[htbp]\n\\centering\n\\caption{{{caption}}}\n\\label{{{label}}}\n\\small\n{body}\\end{{table}}\n",
                           encoding="utf-8")
    print(f"   geschrieben: output/thesis/{name}")


def tabellen() -> None:
    z = primaer(pd.read_csv(OUT / "e0_zusammenfassung.csv"))
    z["zelle"] = z["zelle"].map(ZELLEN_NAME)
    z["unbegruendet"] = z["unbegruendete_alarme"]
    tex(z, "tab_e0_zellen.tex",
        "E0 (Normalbetrieb, 27 Runs B/D, 31,06 h): Entscheidungen und Bewertung je Eingabezelle und Variante. Entwicklungskennzahlen (Indikatorschwellen an E0 festgelegt).",
        "tab:ff2_e0_zellen",
        {"zelle": "Zelle", "variante": "Variante", "entscheidungen": "Entsch.", "konsistent": "konsistent", "alarm": "Alarm",
         "nicht_entscheidbar": "n. entsch.", "richtig": "richtig", "unbegruendet": "unbegr. Alarme", "unbegruendete_alarme_je_h": "je h",
         "a1_fehlen": "A1-Fehlen"})
    b = primaer(pd.read_csv(OUT / "e0_fehlerbilanz.csv"))
    ct = pd.crosstab(b["zelle"].map(ZELLEN_NAME), b["stufe"]).reset_index()
    for c in ("a1_fehlen", "a1_klasse_falsch", "a3_fehlt", "a3_nur_unknown", "a3_ausserhalb_fenster", "ok"):
        if c not in ct:
            ct[c] = 0
    ct["summe"] = ct[["a1_fehlen", "a1_klasse_falsch", "a3_fehlt", "a3_nur_unknown", "a3_ausserhalb_fenster", "ok"]].sum(axis=1)
    tex(ct, "tab_fehlerbilanz.tex",
        "FF2.3: Stufe der Kette je Sensormeldung der Zielklassen (117, Anker ok) und Eingabezelle; disjunkt mit Priorität A1-Fehlen > Klasse falsch > A3 fehlt > nur unknown > außerhalb Fenster > ok.",
        "tab:ff2_fehlerbilanz",
        {"zelle": "Zelle", "ok": "ok", "a1_klasse_falsch": "A1 Klasse falsch", "a1_fehlen": "A1-Fehlen", "a3_nur_unknown": "A3 nur unknown",
         "a3_ausserhalb_fenster": "A3 außerh. Fenster", "a3_fehlt": "A3 fehlt", "summe": "Summe"})
    i = pd.read_csv(OUT / "e0_indikatoren.csv")
    g = i.groupby("aufnahmeart").agg(runs=("run", "count"), stunden=("dauer_h", "sum"), syn8444=("syn8444", "sum"),
                                     luecke_max_s=("syn8444_luecke_max_s", "max"),
                                     inaktiv_start_s=("zeit_a3_inaktiv_startphase_s", "sum"), inaktiv_danach_s=("zeit_a3_inaktiv_nach_startphase_s", "sum"),
                                     fehlerschleife_s=("zeit_fehlerschleife_s", "sum"), eth0_still_s=("zeit_eth0_still_s", "sum"),
                                     a2_luecke_s=("zeit_a2_luecke_s", "sum"), counter_spruenge=("counter_spruenge", "sum")).reset_index()
    tex(g, "tab_indikatoren.tex",
        "Passive Qualitätsindikatoren auf E0: Zeitanteile je Zustand über die gesamte Laufzeit (Sekunden), getrennt nach Startphase (vor dem ersten Aufbau, ≤ 31 s) und Rest. Fehlerschleife: B-LONG (Abonnementverfall, 89,9 s im Fenster) und E-W-B run01 (Zustellburst, Fehlauslösung 3,1 s). Entwicklungsdaten der Schwellen.",
        "tab:ff2_indikatoren",
        {"aufnahmeart": "Aufnahmeart", "runs": "Runs", "stunden": "Stunden", "syn8444": "8444-Aufbauten", "luecke_max_s": "max. Lücke (s)",
         "inaktiv_start_s": "inaktiv Start (s)", "inaktiv_danach_s": "inaktiv danach (s)", "fehlerschleife_s": "Fehlerschleife (s)",
         "eth0_still_s": "eth0 still (s)", "a2_luecke_s": "443-Lücke (s)", "counter_spruenge": "Counter-Sprünge"})


def abb_architektur() -> None:
    fig, ax = plt.subplots(figsize=(11, 6.2))
    ax.set_xlim(0, 11); ax.set_ylim(0, 6.2); ax.axis("off")

    def box(x, y, w, h, text, fc="#f2f2f2", ec="#333333", fs=8.5, bold=False):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec=ec, lw=1.1))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, fontweight="bold" if bold else "normal", wrap=True)

    def arrow(x1, y1, x2, y2, text="", style="-|>", ls="-"):
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle=style, mutation_scale=12, lw=1.0, color="#333333", linestyle=ls))
        if text:
            ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 0.12, text, ha="center", va="bottom", fontsize=7.5, color="#333333")

    # Testbed
    box(0.2, 4.9, 2.2, 1.0, "Sensoren\n(Kontakt + Erschütterung,\nBewegungsmelder)", "#e8f1fb")
    box(3.0, 4.9, 2.2, 1.0, "Controller\n(Zigbee-Koordinator,\nlokale API tcp/8444)", "#e8f1fb")
    box(5.8, 4.9, 2.2, 1.0, "Raspberry Pi\nRouter/NAT, Messpunkt eth0,\nLong-Poll-Client", "#e8f1fb")
    box(8.6, 4.9, 2.2, 1.0, "Cloud (tcp/443)\nnur Kontext (A2)", "#f6f6f6")
    arrow(2.4, 5.4, 3.0, 5.4, "Zigbee")
    arrow(5.2, 5.4, 5.8, 5.4, "eth0")
    arrow(8.0, 5.4, 8.6, 5.4, "Uplink")
    # Beobachtungen (S)
    box(0.2, 3.3, 2.6, 1.0, "A1: Funk-Metadaten\n(Sniffer, ohne Schlüssel)\n→ A1-Roots/Alerts (FF1, eingefroren)", "#fff4e0")
    box(3.3, 3.3, 2.6, 1.0, "A3: tcp/8444-Metadaten\n→ A3-Kandidaten (lp_zyklus)\n+ Nutzlasttabelle\n(E0: Testfalte, E7: final)", "#fff4e0")
    box(6.4, 3.3, 2.4, 1.0, "Beobachtungsqualität\n8444-Aufbau, Fehlerschleife,\neth0-Stille, Counter-Sprung", "#fff4e0")
    arrow(1.3, 4.9, 1.5, 4.3)
    arrow(4.1, 4.9, 4.6, 4.3)
    arrow(6.9, 4.9, 7.6, 4.3)
    # IDS
    box(0.2, 1.55, 6.0, 1.25, "Entscheider (ids/entscheider.py)\nkausale Paarung [root − 0,5 s; root + 1,5 s], eins zu eins\n"
                              "t_dec = max(root + 4,6 s, entscheidbar)\nIDS0: tabellenbekannte Zustellung → konsistent, sonst Alarm\n"
                              "IDS0_naiv: jeder Block | IDS1: „nicht entscheidbar“ bei\ninaktivem/gestörtem Pfad oder Funklücke", "#e9f7ea", fs=7.5)
    arrow(1.5, 3.3, 1.5, 2.8)
    arrow(4.6, 3.3, 4.6, 2.8)
    arrow(7.6, 3.3, 6.2, 2.6, "", ls="--")
    # Referenz
    box(6.6, 1.55, 4.2, 1.25, "Referenz R (nur Bewertung, nie Eingabe)\nLabels · entschlüsselte Zigbee-Reports\nLong-Poll-Klartext (Zustellung,\nPfad je Zyklus) · Zeitlinien", "#fde9e9", fs=8)
    box(0.2, 0.2, 10.6, 0.95, "Bewertung je Entscheidung (ids/referenz.py): Sensormeldung (R) × Zustellung (R) × Pfad (R)\n"
                              "→ richtig · begründet · unbegründet (A1-Fehlalarm, Zustellung vorhanden) · Alarm bei nicht verfügbarem Pfad\n"
                              "· korrekte / unbegründete Enthaltung · übersehen; Kennzahlen mit festen Nennern (Exposition, Sensormeldungen)", "#f2f2f2", fs=8)
    arrow(3.0, 1.55, 3.0, 1.15)
    arrow(8.6, 1.55, 8.6, 1.15)
    ax.text(0.2, 6.05, f"FF2-IDS: Architektur und Datenfluss (Spezifikation {konfig.SPEZIFIKATION_VERSION}); A1/A3 passiv (S), Referenz privilegiert (R)", fontsize=9, va="center")
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(TH / f"abb_architektur.{ext}", dpi=200)
    plt.close(fig)
    print("   geschrieben: output/thesis/abb_architektur.pdf/.png")


def abb_e0() -> None:
    """Zwei getrennte Populationen: links die IDS-Entscheidungen (Roots mit Alert) nach
    Bewertung, rechts die 117 Sensormeldungen der Zielklassen nach Stufe der Kette
    (einschliesslich A1-Fehlen, das keine Entscheidung ist)."""
    z = primaer(pd.read_csv(OUT / "e0_zusammenfassung.csv"))
    z = z[z["variante"] == "IDS0"].copy()
    z["zelle"] = z["zelle"].map(ZELLEN_NAME)
    b = primaer(pd.read_csv(OUT / "e0_fehlerbilanz.csv"))
    ct = pd.crosstab(b["zelle"].map(ZELLEN_NAME), b["stufe"]).reindex(z["zelle"]).fillna(0)
    for c in ("ok", "a1_klasse_falsch", "a1_fehlen", "a3_nur_unknown", "a3_ausserhalb_fenster", "a3_fehlt"):
        if c not in ct:
            ct[c] = 0
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(12, 4), gridspec_kw={"width_ratios": [1.15, 1]})
    kat = ["richtig", "unbegruendet_a1_fehlalarm", "unbegruendet_zustellung_vorhanden"]
    namen = ["richtig (Zustellung belegt)", "unbegründet: A1-Fehlalarm", "unbegründet: Zustellung vorhanden"]
    farben = ["#4c9a4c", "#d9822b", "#c94c4c"]
    links = [0] * len(z)
    for k, n, f in zip(kat, namen, farben):
        ax.barh(z["zelle"], z[k], left=links, color=f, label=n)
        links = [a + b for a, b in zip(links, z[k])]
    ax.set_xlabel("IDS-Entscheidungen (Roots mit A1-Alert)")
    ax.set_title("E0, IDS0: Bewertung der Entscheidungen (IDS1 identisch)", fontsize=9)
    ax.set_xlim(0, 200); ax.legend(fontsize=7.5, loc="lower right"); ax.invert_yaxis()
    kat2 = ["ok", "a1_klasse_falsch", "a3_nur_unknown", "a1_fehlen"]
    namen2 = ["ok", "A1 Klasse falsch (Auftreten ok)", "A3 nur unbekannte Nutzlast", "A1-Fehlen (keine Entscheidung)"]
    farben2 = ["#4c9a4c", "#e8c547", "#c94c4c", "#8a8a8a"]
    links = [0] * len(ct)
    for k, n, f in zip(kat2, namen2, farben2):
        ax2.barh(ct.index, ct[k], left=links, color=f, label=n)
        links = [a + b for a, b in zip(links, ct[k])]
    ax2.set_xlabel("Sensormeldungen der Zielklassen (117, Anker ok)")
    ax2.set_title("FF2.3: Stufe der Kette je Sensormeldung", fontsize=9)
    ax2.set_xlim(0, 150); ax2.set_yticklabels([]); ax2.legend(fontsize=7.5, loc="lower right"); ax2.invert_yaxis()
    fig.suptitle("Entwicklungsdaten (27 B/D-Runs); links Entscheidungspopulation, rechts Ereignispopulation", fontsize=9)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(TH / f"abb_e0_bewertung.{ext}", dpi=200)
    plt.close(fig)
    print("   geschrieben: output/thesis/abb_e0_bewertung.pdf/.png")


def abb_counter() -> None:
    s = pd.read_csv(OUT / "e0_counter_spruenge.csv")
    fig, ax = plt.subplots(figsize=(7, 3.6))
    s = s.sort_values("latenz_seit_vorherigem_frame_s")
    farbe = ["#1f77b4" if k == "0x7995" else "#d62728" for k in s["knoten"]]
    ax.bar(range(len(s)), s["latenz_seit_vorherigem_frame_s"], color=farbe)
    ax.set_yscale("log")
    ax.set_xticks(range(len(s)))
    ax.set_xticklabels([f"{c}\n{r}" for c, r in zip(s["condition"], s["run"])], fontsize=7)
    ax.set_ylabel("Abstand letzter beobachteter Frame → Frame mit Sprung (s, log)")
    ax.set_title("Passiv erkannte Security-Counter-Sprünge (11, E0): Abstand zwischen letztem und nächstem beobachteten Datenframe\n"
                 "= obere Schranke der Erkennungslatenz (der Verlust liegt irgendwo im Intervall); blau Bewegungsmelder, rot Kontaktsensor", fontsize=8.5)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(TH / f"abb_counter_latenz.{ext}", dpi=200)
    plt.close(fig)
    print("   geschrieben: output/thesis/abb_counter_latenz.pdf/.png")


def main() -> None:
    TH.mkdir(parents=True, exist_ok=True)
    tabellen()
    abb_architektur()
    abb_e0()
    abb_counter()


if __name__ == "__main__":
    main()
