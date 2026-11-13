#!/usr/bin/env python3
"""Drei Analyse-Abbildungen sowie zwei FF1-Schemata fuer das Kapitel 'Analyse des Netzwerkverkehrs'.

Eingaben bleiben die vorhandenen, vorberechneten CSV-Dateien des Repositories.
Es werden keine Analyseausgaben veraendert. Die Abbildungen werden standardmaessig
im Figurenverzeichnis der LaTeX-Arbeit als HTML, PDF und PNG abgelegt.

Aus 02_BL_events/:
    python utils/plots.py       # alle Abbildungen
    python utils/plots.py 1     # nur Long-Poll-Vergleich
    python utils/plots.py 2     # nur Zeitversatz und Zyklusphase
    python utils/plots.py 3     # nur Funk-Zeitstrahl
    python utils/plots.py 4     # FF1-Verfahrensuebersicht
    python utils/plots.py 5     # FF1-R1/B1-Schema

Voraussetzungen: pandas, numpy, plotly; fuer PDF/PNG zusaetzlich kaleido.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import ANALYSIS_NEW_DIR, PROJECT_ROOT  # noqa: E402

PLOTS_DIR = Path(
    r"C:\Users\selin\OneDrive\masterarbeit\BA-latexNEW\BA-latexNEW\BA-latex\content\figures\kap-analysis"
)
BASELINE_DIR = ANALYSIS_NEW_DIR / "baseline"
EVENTS_DIR = ANALYSIS_NEW_DIR / "events"
A3_NUTZLAST_CSV = (
    PROJECT_ROOT.parent / "03_IDS" / "output" / "phase2" / "a3_nutzlast.csv"
)

# IDS-Korrespondenzfenster (03_IDS/ids/konfig.py).
FENSTER_VOR_S, FENSTER_NACH_S = -0.5, 1.5
# Symmetrische Kopplungstoleranz der vorbereitenden Verkehrsanalyse.
KOPPLUNG_TOLERANZ_S = 0.5
# In der Auswertung verwendete Unterscheidung der beiden 8444-Zustellformen.
VERSCHMOLZEN_AB_B = 1500

FARBEN = {
    "normal": "#4C72B0",
    "zustellung": "#DD8452",
    "anker": "#2C7F4E",
    "grau": "#5F6368",
    "poll": "#4C72B0",
    "induziert": "#DD8452",
    "austausch": "#8172B2",
    "restore": "#55A868",
}
KLASSE_NAME = {
    "window_open": "Fensteröffnung",
    "window_close": "Fensterschließung",
    "shock_standalone": "Erschütterung (eigenständig)",
    "motion": "Bewegung",
    "shock_from_open": "Erschütterung nach Öffnen",
    "shock_from_close": "Erschütterung nach Schließen",
}
LAYOUT = {
    "template": "simple_white",
    "font": {"family": "Arial", "size": 13},
    "paper_bgcolor": "white",
    "plot_bgcolor": "white",
}


def lies(pfad: Path) -> pd.DataFrame:
    if not pfad.exists():
        raise FileNotFoundError(f"Ergebnisdatei nicht gefunden: {pfad}")
    return pd.read_csv(pfad, keep_default_na=False)


def speichere(
    fig: go.Figure,
    name: str,
    aus_dir: Path | None = None,
    breite: int = 1150,
    hoehe: int = 630,
) -> list[Path]:
    """HTML immer, PDF/PNG mit Kaleido (ggf. zusaetzliche Chrome-Installation)."""
    ziel = Path(aus_dir) if aus_dir is not None else PLOTS_DIR
    ziel.mkdir(parents=True, exist_ok=True)
    fig.update_layout(width=breite, height=hoehe)
    geschrieben: list[Path] = []
    html = ziel / f"{name}.html"
    fig.write_html(html, include_plotlyjs="cdn")
    geschrieben.append(html)
    for endung, scale in (("pdf", 1), ("png", 2)):
        datei = ziel / f"{name}.{endung}"
        try:
            fig.write_image(datei, scale=scale)
        except (ImportError, ValueError, RuntimeError, OSError) as exc:
            print(f"   {endung.upper()} nicht erzeugt ({exc.__class__.__name__}): {exc}")
            print("   Fuer Bildexport: pip install -U kaleido; ggf. Chrome installieren.")
        else:
            geschrieben.append(datei)
    for pfad in geschrieben:
        print(f"   geschrieben: {pfad}")
    return geschrieben


# ============================== ABBILDUNG 1 ================================

def _bloecke(df: pd.DataFrame, condition: str, run: str, verbindung: int) -> pd.DataFrame:
    b = df[
        (df["condition"] == condition)
        & (df["run"] == run)
        & (df["dienst"] == "tcp_8444")
        & (pd.to_numeric(df["verbindung"], errors="coerce") == int(verbindung))
    ].copy()
    if b.empty:
        raise ValueError(
            f"Keine 8444-Bloecke fuer {condition}/{run}, Verbindung {verbindung}"
        )
    for spalte in (
        "t_rel_s", "dauer_s", "nutzlast_vom_controller", "nutzlast_zum_controller"
    ):
        b[spalte] = pd.to_numeric(b[spalte], errors="coerce")
    b["von_ns"] = b["von_ns"].astype("int64")
    return b.sort_values("t_rel_s")


def _balken(
    fig: go.Figure, b: pd.DataFrame, t0: float, zeile: int,
    kandidat_ns: set[int], gezeigte_legenden: set[str],
) -> None:
    """Ein Balken je Block; der Balken beginnt an der Zeitposition des Blocks."""
    for z in b.itertuples(index=False):
        ereignisblock = int(z.von_ns) in kandidat_ns
        name = "Abweichender Block (Zustellung)" if ereignisblock else "Regulärer Block"
        farbe = FARBEN["zustellung"] if ereignisblock else FARBEN["normal"]
        x = float(z.t_rel_s - t0)
        dauer = float(z.dauer_s)
        breite = max(dauer if np.isfinite(dauer) else 0.0, 0.25)
        fig.add_trace(
            go.Bar(
                x=[x],
                y=[z.nutzlast_vom_controller],
                width=[breite],
                offset=0,  # x = Blockbeginn, nicht Balkenmitte
                marker=dict(color=farbe),
                name=name,
                legendgroup=name,
                showlegend=name not in gezeigte_legenden,
                text=[f"{int(z.nutzlast_vom_controller)}"],
                textposition="outside",
                textfont=dict(size=11),
                cliponaxis=False,
                hovertemplate=(
                    f"Beginn: {x:.3f} s nach erstem Block<br>"
                    f"Dauer: {dauer:.3f} s<br>"
                    f"Nutzlast vom Controller: {int(z.nutzlast_vom_controller)} B<br>"
                    f"Nutzlast zum Controller: {int(z.nutzlast_zum_controller)} B"
                    "<extra></extra>"
                ),
            ),
            row=zeile, col=1,
        )
        gezeigte_legenden.add(name)


def _zugehoeriger_funkanker(
    condition: str, run: str, kandidat_ns: int,
) -> tuple[int, str, str]:
    """Funkanker ueber den Referenzblock zuordnen, NICHT nur nach Naehe.

    Die Zuordnung kommt aus a3_ref_versatz_s und einem Referenzanker derselben
    Aufnahme. Gibt es keine passende eindeutige Zuordnung, wird keine erfunden.
    """
    folge = lies(EVENTS_DIR / "events_folgeverkehr.csv")
    anker = lies(EVENTS_DIR / "events_anker.csv")
    folge = folge[
        (folge["condition"] == condition)
        & (folge["run"] == run)
        & (folge["anchor_status"] == "ok")
    ].copy()
    anker = anker[
        (anker["condition"] == condition)
        & (anker["run"] == run)
        & (anker["anchor_status"] == "ok")
    ].copy()
    if folge.empty or anker.empty:
        raise ValueError("Keine belastbaren Referenzdaten fuer die ausgewaehlte Aufnahme")

    keys = [s for s in ("condition", "run", "event_id") if s in folge and s in anker]
    ref = folge.merge(
        anker[keys + ["anker_ns"]], on=keys, how="inner", validate="many_to_one"
    )
    ref["a3_ref_versatz_s"] = pd.to_numeric(ref["a3_ref_versatz_s"], errors="coerce")
    ref = ref.dropna(subset=["a3_ref_versatz_s"])
    if ref.empty:
        raise ValueError("Kein lokaler Referenzblock mit belastbarem Funkanker vorhanden")
    ref["anker_ns"] = ref["anker_ns"].astype("int64")
    ref["referenzblock_ns"] = (
        ref["anker_ns"]
        + (ref["a3_ref_versatz_s"] * 1e9).round().astype("int64")
    )
    abstand = (ref["referenzblock_ns"] - int(kandidat_ns)).abs()
    passend = ref.loc[abstand <= 50_000_000]  # max. 50 ms nur fuer Rundung/Join
    if len(passend) != 1:
        raise ValueError(
            f"Kandidat bei {kandidat_ns}: {len(passend)} eindeutige "
            "Referenzzuordnungen innerhalb von 50 ms. "
            "Bitte Aufnahme/Verbindung anhand der CSV pruefen."
        )
    r = passend.iloc[0]
    return int(r["anker_ns"]), str(r["event_class"]), str(r["event_id"])


def plot_leerlaufzyklus(
    baseline_condition: str = "B-B",
    baseline_run: str = "run02",
    baseline_verbindung: int = 2,
    ereignis_condition: str = "E-W-B",
    ereignis_run: str = "run01",
    ereignis_verbindung: int | None = None,
    aus_dir: Path | None = None,
) -> go.Figure:
    """Zwei EXEMPLARISCHE Long-Poll-Verbindungen, kein aggregierter Nachweis."""
    bb = _bloecke(
        lies(BASELINE_DIR / "baseline_eth_bloecke.csv"),
        baseline_condition, baseline_run, baseline_verbindung,
    )
    alle = lies(EVENTS_DIR / "events_eth_bloecke.csv")
    kz = lies(EVENTS_DIR / "events_kandidaten_zeitpunkte.csv")
    k = kz[
        (kz["condition"] == ereignis_condition)
        & (kz["run"] == ereignis_run)
        & (kz["generator"] == "lp_zyklus")
    ].copy()
    k["von_ns"] = k["von_ns"].astype("int64")
    if ereignis_verbindung is None:
        ereignis_bloecke = alle[
            (alle["condition"] == ereignis_condition)
            & (alle["run"] == ereignis_run)
            & (alle["dienst"] == "tcp_8444")
        ].copy()
        regulaer = k[k["beschreibung"].str.contains("781|1457 > neu", regex=False)]
        gefunden = ereignis_bloecke[
            ereignis_bloecke["von_ns"].astype("int64").isin(regulaer["von_ns"])
        ]
        if gefunden.empty:
            raise ValueError(
                "Kein Beispiel mit Dreiblock-Zustellung gefunden; "
                "ereignis_verbindung explizit angeben."
            )
        ereignis_verbindung = int(gefunden.iloc[0]["verbindung"])

    eb = _bloecke(alle, ereignis_condition, ereignis_run, ereignis_verbindung)
    kandidat_ns = set(k["von_ns"].astype("int64"))
    zustellblock = eb[eb["von_ns"].isin(kandidat_ns)]
    if len(zustellblock) != 1:
        raise ValueError(
            "Die ausgewaehlte Beispielverbindung muss genau einen "
            "ereignisbezogenen Kandidaten enthalten."
        )
    z0 = zustellblock.iloc[0]
    anchor_ns, klasse, event_id = _zugehoeriger_funkanker(
        ereignis_condition, ereignis_run, int(z0["von_ns"])
    )

    fig = make_subplots(
        rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.18,
        subplot_titles=(
            f"Leerlauf: {baseline_condition} {baseline_run}, Verbindung {baseline_verbindung}",
            f"Mit Zustellung: {ereignis_condition} {ereignis_run}, Verbindung {ereignis_verbindung}",
        ),
    )
    t0b = float(bb["t_rel_s"].min())
    t0e = float(eb["t_rel_s"].min())
    legenden: set[str] = set()
    _balken(fig, bb, t0b, 1, set(), legenden)
    _balken(fig, eb, t0e, 2, kandidat_ns, legenden)

    # Die x-Position des Funkankers aus dem zugeordneten Referenzblock ableiten.
    # t_rel_s ist die absolute Lage des Blocks in der Aufnahme; von_ns seine
    # Unixzeit. Durch die Differenz laesst sich der Anker auf dieselbe x-Achse legen.
    zustell_x = float(z0["t_rel_s"] - t0e)
    anchor_x = zustell_x - (int(z0["von_ns"]) - anchor_ns) / 1e9
    fig.add_vline(
        x=anchor_x, row=2, col=1,
        line=dict(color=FARBEN["anker"], width=2, dash="dash"),
    )
    fig.add_annotation(
        x=anchor_x, y=0.91, xref="x2", yref="y2 domain",
        text=f"Funkanker: {KLASSE_NAME.get(klasse, klasse)}",
        font=dict(color=FARBEN["anker"], size=12),
        showarrow=False, xanchor="left", xshift=7,
        bgcolor="rgba(255,255,255,0.85)",
    )
    fig.add_trace(
        go.Scatter(
            x=[None], y=[None], mode="lines",
            line=dict(color=FARBEN["anker"], width=2, dash="dash"),
            name="Zugeordneter Funkanker", showlegend=True,
        ),
        row=2, col=1,
    )
    # Der abweichende Block wird zusaetzlich mit Text kenntlich gemacht.
    fig.add_annotation(
        x=zustell_x, y=float(z0["nutzlast_vom_controller"]),
        xref="x2", yref="y2",
        text="Ereignisbezogener Block",
        showarrow=True, arrowhead=2, ax=80, ay=-45,
        font=dict(color=FARBEN["zustellung"], size=12),
        bgcolor="rgba(255,255,255,0.85)",
    )

    xmax = max(
        float(bb["t_rel_s"].max() - t0b),
        float(eb["t_rel_s"].max() - t0e),
    ) + 3
    fig.update_xaxes(range=[-0.6, xmax], showgrid=True, gridcolor="#E7E7E7")
    fig.update_xaxes(title_text="Zeit seit Beginn des ersten Blocks [s]", row=2, col=1)
    fig.update_yaxes(
        title_text="Nutzlast vom Controller [B]", range=[0, 5200],
        row=1, col=1,
    )
    fig.update_yaxes(
        title_text="Nutzlast vom Controller [B]", range=[0, 5200],
        row=2, col=1,
    )
    fig.update_layout(
        **LAYOUT,
        title=dict(text="Long-Poll-Kommunikation: Leerlauf und Zustellung (Beispiele)", x=0.5),
        bargap=0,
        legend=dict(orientation="h", x=0, y=-0.14, xanchor="left"),
        margin=dict(l=95, r=38, t=90, b=100),
    )
    speichere(fig, "abb_leerlaufzyklus", aus_dir, breite=1150, hoehe=670)
    print(f"   Funkanker/Referenzblock: {event_id}")
    return fig


# ============================== ABBILDUNG 2 ================================

def versatz_mit_zyklusphase() -> pd.DataFrame:
    """Referenzversatz pro belastbarem Funkanker mit passend zugeordneter Zyklusphase.

    Join ueber condition, run, event_id und numerische Zeitnaehe (50 ms).
    """
    fv = lies(EVENTS_DIR / "events_folgeverkehr.csv")
    fv = fv[
        (fv["anchor_status"] == "ok")
        & fv["konfiguration"].isin(["B", "D"])
        & (fv["a3_ref_versatz_s"] != "")
    ].copy()
    an = lies(EVENTS_DIR / "events_anker.csv")
    join_keys = ["condition", "run", "event_id"]
    d = fv.merge(
        an[join_keys + ["anker_ns"]],
        on=join_keys, how="left", validate="many_to_one",
    )
    d["versatz_s"] = pd.to_numeric(d["a3_ref_versatz_s"], errors="coerce")
    d["nutzlast_vom"] = pd.to_numeric(d["a3_ref_nutzlast_vom"], errors="coerce")
    if d[["versatz_s", "nutzlast_vom", "anker_ns"]].isna().any().any():
        raise ValueError("Referenzversatz, Nutzlast oder Funkanker fehlt nach dem Join")
    d["block_ns"] = (
        d["anker_ns"].astype("int64")
        + (d["versatz_s"] * 1e9).round().astype("int64")
    )
    d["verschmolzen"] = d["nutzlast_vom"] > VERSCHMOLZEN_AB_B

    nz = lies(A3_NUTZLAST_CSV)
    nz = nz[nz["aufnahmeart"] == "ereignis"].copy()
    nz["a3_ns"] = nz["a3_ns"].astype("int64")
    nz["zyklusphase_s"] = pd.to_numeric(nz["zyklusphase_s"], errors="coerce")
    gruppen = {
        key: gruppe
        for key, gruppe in nz.groupby(["condition", "run"], sort=False)
    }
    phasen: list[float] = []
    for z in d.itertuples(index=False):
        g = gruppen.get((z.condition, z.run))
        if g is None or g.empty:
            phasen.append(np.nan)
            continue
        j = (g["a3_ns"] - int(z.block_ns)).abs().idxmin()
        delta = abs(int(g.loc[j, "a3_ns"]) - int(z.block_ns))
        phasen.append(
            float(g.loc[j, "zyklusphase_s"]) if delta <= 50_000_000 else np.nan
        )
    d["zyklusphase_s"] = phasen
    fehlend = int(d["zyklusphase_s"].isna().sum())
    if fehlend:
        raise ValueError(
            f"Fuer {fehlend}/{len(d)} Funkanker keine Zyklusphase innerhalb "
            "von 50 ms gefunden. Join/Quelldaten pruefen."
        )
    if (d["zyklusphase_s"] <= 0).any():
        raise ValueError("Nicht-positive Zyklusphase auf logarithmischer Achse")
    print(
        f"   Referenzzuordnungen: {len(d)}, "
        f"davon mit zwei Bloecken: {int(d['verschmolzen'].sum())}"
    )
    return d


def plot_versatz_zyklusphase(aus_dir: Path | None = None) -> go.Figure:
    """Zyklusphase gegen Versatz, mit beiden Grenzen des IDS-Fensters."""
    d = versatz_mit_zyklusphase()
    fig = go.Figure()
    fig.add_hrect(
        y0=FENSTER_VOR_S, y1=FENSTER_NACH_S,
        fillcolor="rgba(60, 120, 60, 0.06)", line_width=0, layer="below",
    )
    for zusammengefasst, name, farbe, symbol in (
        (False, "Zustellung mit drei Blöcken", FARBEN["normal"], "circle"),
        (True, "Zustellung mit zwei Blöcken (+781 B)", FARBEN["zustellung"], "diamond"),
    ):
        s = d[d["verschmolzen"] == zusammengefasst]
        if s.empty:
            continue
        klassen = s["event_class"].map(KLASSE_NAME).fillna(s["event_class"])
        custom = np.column_stack(
            (s["event_id"].astype(str), klassen.astype(str), s["nutzlast_vom"])
        )
        fig.add_trace(
            go.Scatter(
                x=s["zyklusphase_s"], y=s["versatz_s"], mode="markers",
                name=f"{name} (n = {len(s)})",
                marker=dict(
                    color=farbe, symbol=symbol, size=10, opacity=0.8,
                    line=dict(width=0.7, color="white"),
                ),
                customdata=custom,
                hovertemplate=(
                    "Referenzmeldung: %{customdata[0]}<br>"
                    "%{customdata[1]}<br>"
                    "Nutzlast vom Controller: %{customdata[2]} B<br>"
                    "Zyklusphase: %{x:.3f} s<br>"
                    "Blockbeginn − Funkanker: %{y:.3f} s<extra></extra>"
                ),
            )
        )
    for y, dash, farbe in (
        (0, "solid", "#7A7A7A"),
        (-KOPPLUNG_TOLERANZ_S, "dot", "#858585"),
        (+KOPPLUNG_TOLERANZ_S, "dot", "#858585"),
        (FENSTER_NACH_S, "dash", FARBEN["anker"]),
    ):
        fig.add_hline(y=y, line_dash=dash, line_color=farbe, line_width=1.25)
    # Annotationen mit Randversatz statt ueberlagerter Linienbeschriftungen.
    for y, text, farbe in (
        (FENSTER_VOR_S, "−0,5 s: untere Fenstergrenze", FARBEN["anker"]),
        (+KOPPLUNG_TOLERANZ_S, "+0,5 s: symmetrische Kopplungstoleranz", FARBEN["grau"]),
        (FENSTER_NACH_S, "+1,5 s: obere Fenstergrenze", FARBEN["anker"]),
    ):
        fig.add_annotation(
            xref="paper", x=1.0, yref="y", y=y,
            text=text, xanchor="right", yanchor="bottom",
            font=dict(size=11, color=farbe), showarrow=False,
            bgcolor="rgba(255,255,255,0.8)",
        )
    fig.update_xaxes(
        title_text="Zyklusphase: Blockbeginn seit Verbindungsaufbau [s]",
        type="log", tickmode="array",
        tickvals=[1, 1.5, 2, 3, 5, 10, 20, 30],
        ticktext=["1", "1,5", "2", "3", "5", "10", "20", "30"],
        range=[np.log10(0.85), np.log10(34)],
        showgrid=True, gridcolor="#E9E9E9",
    )
    fig.update_yaxes(
        title_text="Zeitversatz: Blockbeginn − Funkanker [s]",
        range=[-0.63, 1.7],
        tickmode="array", tickvals=[-0.5, 0, 0.5, 1, 1.5],
        ticktext=["−0,5", "0", "0,5", "1,0", "1,5"],
        showgrid=True, gridcolor="#E9E9E9",
    )
    fig.update_layout(
        **LAYOUT,
        title=dict(
            text=("Zeitversatz zum zugehörigen lokalen IP-Block "
                  f"({len(d)} belastbare Funkanker, B/D)"),
            x=0.5,
        ),
        legend=dict(
            orientation="h", x=0, y=-0.19, xanchor="left", yanchor="top"
        ),
        margin=dict(l=100, r=40, t=85, b=110),
    )
    speichere(fig, "abb_versatz_zyklusphase", aus_dir, breite=1150, hoehe=620)
    return fig


# ============================== ABBILDUNG 3 ================================

def episoden_mediane() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Einzelmediane und zugehoerige Teilstichproben je Ereignisklasse.

    Rueckstellungen und induzierte Erschuetterungen sind bedingte Merkmale;
    deren n ist NICHT automatisch das Gesamt-n der primaeren Referenzmeldungen.
    """
    ep = lies(EVENTS_DIR / "events_episode.csv")
    e = ep[
        (ep["anchor_status"] == "ok")
        & (ep["ereignisart"] == "primaer")
    ].copy()
    numerisch = (
        "erster_poll_s", "nachlauf_dauer_s", "nachlauf_polls",
        "induziert_s", "restore_s", "poll_danach_s",
    )
    for spalte in numerisch:
        e[spalte] = pd.to_numeric(e[spalte], errors="coerce")
    # 1. Element: '+Sekunden:Signatur'; Quelle nicht mit anderen
    # Auswertungen vermischen, falls die Definition abweicht.
    e["zweiter_austausch_s"] = pd.to_numeric(
        e["austausche_danach"].astype(str)
        .str.split(";").str[0].str.strip()
        .str.extract(r"^\+([0-9.]+):")[0],
        errors="coerce",
    )
    spalten = list(numerisch) + ["zweiter_austausch_s"]
    gruppen = e.groupby("event_class")
    m = gruppen[spalten].median()
    n = gruppen[spalten].count()
    m["n_gesamt"] = gruppen.size()
    return m, n


def plot_zeitstrahl_ereignis(aus_dir: Path | None = None) -> go.Figure:
    """Schematische Uebersicht aus EINZELMEDIANEN, keine reale Einzelaufnahme.

    Lineare Zeitachsen mit sichtbarer Unterbrechung: 0-8 s und 25-42 s.
    Fuer bedingte Folgemeldungen wird ihr eigenes n im Hover angezeigt.
    """
    med, anzahl = episoden_mediane()
    klassen = ["window_open", "window_close", "shock_standalone", "motion"]
    for klasse in klassen:
        if klasse not in med.index:
            raise ValueError(f"Keine primaeren Referenzmeldungen fuer {klasse}")

    fig = make_subplots(
        rows=1, cols=2, shared_yaxes=True,
        column_widths=[0.72, 0.28], horizontal_spacing=0.07,
        subplot_titles=("Früher Nachlauf (0–8 s)", "Spätere Rückstellung (25–42 s)"),
    )
    positionen = {klasse: 3 - i for i, klasse in enumerate(klassen)}
    schon_legendiert: set[str] = set()
    namen = {
        "anker": "Funkanker (52-Byte-Datenframe)",
        "poll": "Erste Datenabfrage",
        "nachlauf": "Ende des Polling-Nachlaufs",
        "induziert": "Zugeordnete Erschütterungsmeldung",
        "austausch": "Zweiter Bewegungsaustausch",
        "restore": "Rückstellung NO_VIBRATION",
    }
    farben = {
        "anker": "#333333", "poll": FARBEN["poll"],
        "nachlauf": FARBEN["poll"], "induziert": FARBEN["induziert"],
        "austausch": FARBEN["austausch"], "restore": FARBEN["restore"],
    }
    symbole = {
        "anker": "diamond", "poll": "circle", "nachlauf": "line-ns-open",
        "induziert": "star", "austausch": "square", "restore": "triangle-up",
    }

    def marker(klasse: str, spalte: str, art: str, col: int) -> None:
        wert = 0.0 if art == "anker" else med.loc[klasse, spalte]
        if pd.isna(wert):
            return
        wert = float(wert)
        n_merkmal = int(med.loc[klasse, "n_gesamt"]) if art == "anker" else int(anzahl.loc[klasse, spalte])
        if n_merkmal == 0:
            return
        y = positionen[klasse]
        name = namen[art]
        # Werte anzeigen, Stichprobengroessen im Hover; diese unterscheiden
        # sich beispielsweise fuer induzierte Erschuetterungen/Rueckstellungen.
        fig.add_trace(
            go.Scatter(
                x=[wert], y=[y], mode="markers+text",
                text=[(
                    "0 s" if art == "anker"
                    else f"{wert:.2f}".replace(".", ",") + " s"
                    + (f"<br>(n={n_merkmal})" if n_merkmal < int(med.loc[klasse, "n_gesamt"])
                       and art in ("induziert", "austausch", "restore") else "")
                )],
                textposition="top center",
                textfont=dict(size=10),
                marker=dict(color=farben[art], symbol=symbole[art], size=12),
                name=name,
                legendgroup=art,
                showlegend=art not in schon_legendiert,
                hovertemplate=(
                    f"{KLASSE_NAME[klasse]}<br>{name}: {wert:.3f} s<br>"
                    f"n = {n_merkmal} von {int(med.loc[klasse, 'n_gesamt'])}"
                    "<extra></extra>"
                ),
            ),
            row=1, col=col,
        )
        schon_legendiert.add(art)

    for klasse in klassen:
        y = positionen[klasse]
        start = med.loc[klasse, "erster_poll_s"]
        ende = med.loc[klasse, "nachlauf_dauer_s"]
        if pd.notna(start) and pd.notna(ende):
            fig.add_trace(
                go.Scatter(
                    x=[start, ende], y=[y, y], mode="lines",
                    line=dict(color=FARBEN["poll"], width=11),
                    opacity=0.25, showlegend=False,
                    hovertemplate=(
                        f"{KLASSE_NAME[klasse]}<br>"
                        "Polling-Nachlauf (aus getrennten Medianen)<br>"
                        f"Median Anzahl Abfragen: {med.loc[klasse, 'nachlauf_polls']:.1f}"
                        "<extra></extra>"
                    ),
                ),
                row=1, col=1,
            )
        marker(klasse, "", "anker", 1)
        marker(klasse, "erster_poll_s", "poll", 1)
        marker(klasse, "nachlauf_dauer_s", "nachlauf", 1)
        if klasse in ("window_open", "window_close"):
            marker(klasse, "induziert_s", "induziert", 1)
        if klasse == "motion":
            marker(klasse, "zweiter_austausch_s", "austausch", 1)
        if klasse != "motion":
            marker(klasse, "restore_s", "restore", 2)

    ytickvals = [positionen[klasse] for klasse in klassen]
    yticktext = [
        f"{KLASSE_NAME[klasse]} (n = {int(med.loc[klasse, 'n_gesamt'])})"
        for klasse in klassen
    ]
    fig.update_yaxes(
        tickmode="array", tickvals=ytickvals, ticktext=yticktext,
        range=[-0.55, 3.55], row=1, col=1,
    )
    fig.update_yaxes(
        showticklabels=False, range=[-0.55, 3.55], row=1, col=2,
    )
    fig.update_xaxes(
        title_text="Zeit nach Funkanker [s]", range=[-0.2, 8.1],
        tickmode="array", tickvals=list(range(0, 9, 2)),
        row=1, col=1,
    )
    fig.update_xaxes(
        title_text="Zeit nach Funkanker [s]", range=[25, 42],
        tickmode="array", tickvals=[25, 30, 35, 40],
        row=1, col=2,
    )
    for col in (1, 2):
        fig.update_xaxes(showgrid=True, gridcolor="#E9E9E9", row=1, col=col)
        fig.update_yaxes(showgrid=True, gridcolor="#EFEFEF", row=1, col=col)
    fig.add_annotation(
        x=0.75, y=1.08, xref="paper", yref="paper",
        text="Zeitachse unterbrochen", showarrow=False,
        font=dict(size=11, color=FARBEN["grau"]),
    )
    fig.add_annotation(
        x=0.50, y=-0.24, xref="paper", yref="paper",
        text=("Schematische Darstellung aus getrennt gebildeten Medianen; "
              "Folgemeldungen treten nicht in jedem Fall auf."),
        showarrow=False, font=dict(size=11, color=FARBEN["grau"]),
        xanchor="center",
    )
    fig.update_layout(
        **LAYOUT,
        title=dict(
            text="Funkkommunikation nach Sensorereignissen: typische Zeitabstände",
            x=0.5,
        ),
        legend=dict(
            orientation="h", x=0, y=-0.35, xanchor="left",
            font=dict(size=11),
        ),
        margin=dict(l=240, r=35, t=100, b=165),
    )
    print(
        "   Hinweis: 'zweiter Bewegungsaustausch' wird hier aus dem ersten "
        "Eintrag in austausche_danach abgeleitet. Andere Auswertungen koennen "
        "abweichende Definitionen haben; Zahl vor Thesis-Uebernahme abgleichen."
    )
    if "motion" in med.index:
        print(
            "   Median zweiter Bewegungsaustausch aus events_episode.csv: "
            f"{med.loc['motion', 'zweiter_austausch_s']:.4f} s "
            f"(n={anzahl.loc['motion', 'zweiter_austausch_s']})"
        )
    speichere(fig, "abb_zeitstrahl_ereignis", aus_dir, breite=1300, hoehe=610)
    return fig


# ======================== FF1: SCHEMATISCHE ABBILDUNGEN ======================
# Beide Darstellungen sind schematisch und benutzen keine Aufnahme-/Referenzdaten.
# Standardausgabe getrennt von den Analyseabbildungen nach kap-ff1.


def _ff1_box(fig: go.Figure, x: float, y: float, text: str,
             *, w: float = 4.15, h: float = 0.72,
             fill: str = "#F5F7FA", line: str = "#A9B4C2",
             font_size: int = 17) -> None:
    """Kasten mit Text in Datenkoordinaten der schematischen Abbildung."""
    fig.add_shape(
        type="rect", x0=x-w/2, x1=x+w/2, y0=y-h/2, y1=y+h/2,
        line=dict(color=line, width=1.5), fillcolor=fill,
        layer="below",
    )
    fig.add_annotation(
        x=x, y=y, xref="x", yref="y", text=text,
        showarrow=False, align="center",
        font=dict(family="Arial", size=font_size, color="#223043"),
    )


def _ff1_pfeil(fig: go.Figure, x0: float, y0: float,
               x1: float, y1: float, *, farbe: str = "#728093",
               gestrichelt: bool = False) -> None:
    """Pfeil zwischen Schritten der Prozessdarstellung."""
    fig.add_annotation(
        x=x1, y=y1, ax=x0, ay=y0,
        xref="x", yref="y", axref="x", ayref="y",
        showarrow=True, arrowhead=2, arrowsize=1, arrowwidth=1.7,
        arrowcolor=farbe,
    )


def plot_ff1_verfahrensuebersicht(aus_dir: Path | None = None) -> go.Figure:
    """FF1-Verfahrenswege und die tatsaechlichen EINGABEN der Fusionen.

    Schematische Darstellung, keine Messdaten. A1 ist bewusst in der Mitte,
    damit die abzweigenden Eingangssignale nicht durch die Ausgabemeldungen
    der Einzelverfahren geleitet werden muessen.

    A1+A3: A1-Roots (und A1/B1 fuer Fallback), A3-Klassifikation samt Veto.
    A1+A2: A1-Roots mit 13 Merkmalen, allein G1-Kandidat als binaeres Merkmal.
    """
    ziel = aus_dir if aus_dir is not None else PLOTS_DIR.parent / "kap-ff1"
    fig = go.Figure()
    fig.update_layout(
        **LAYOUT,
        title=dict(text="Überblick über die Verfahren zur Ereignisrekonstruktion", x=0.5),
        margin=dict(l=36, r=36, t=100, b=45),
        showlegend=False,
    )
    fig.update_xaxes(range=[0, 20], visible=False, fixedrange=True)
    fig.update_yaxes(range=[0.25, 16.30], visible=False, fixedrange=True)

    # Die oberen Boxen beschreiben das separate Problem A und die Pfade von
    # Problem B. Nur die mit Quellenkabeln versehenen Zwischenresultate fliessen
    # in die Fusionen ein, nicht die ausgegebenen Einzelmeldungen.
    _ff1_box(
        fig, 10.0, 15.45,
        "Problem A: Referenzfenster → Merkmale → Modelltraining",
        w=17.7, h=0.78, fill="#E9EEF6", font_size=19,
    )
    fig.add_annotation(
        x=10.0, y=14.63,
        text="Problem B: Rekonstruktion aus dem fortlaufenden Paketstrom",
        showarrow=False, font=dict(size=18, color="#5F6368"),
    )

    xs = [3.55, 10.0, 16.45]
    farben = ["#EAF4ED", "#E8F1FB", "#FFF1E5"]
    rand = ["#82B49B", "#7CA1D2", "#DAAA77"]
    namen = ["A3 · lokaler IP-Pfad", "A1 · Zigbee-Funk", "A2 · externer IP-Pfad"]
    schritte = [
        ["Lokaler TCP-Verkehr", "Long-Poll-Verbindungen",
         "Abweichung vom Leerlauf", "Nutzlast-Zuordnungstabelle",
         "Rückstellung / Follow-up", "A3-Einzelmeldungen"],
        ["Zigbee-Frames", "52-Byte-Kandidaten", "R1: Roots / Follow-ups",
         "13 Merkmale + LR<br>(Modell aus Problem A)",
         "B1: Nachverarbeitung", "A1-Einzelmeldungen"],
        ["Externer TCP-Verkehr", "TCP-443-Blöcke", "G1 / G2 / G3",
         "1-NN auf TCP-Nutzlast", "Keine B1-Nachverarbeitung",
         "A2-Einzelmeldungen"],
    ]
    ys = [12.60, 11.55, 10.50, 9.45, 8.40, 7.35]
    lane_w, lane_h = 5.65, 0.76
    for i, x in enumerate(xs):
        _ff1_box(fig, x, 13.63, namen[i], w=lane_w, h=0.67,
                 fill=farben[i], line=rand[i], font_size=18)
        for j, (y, text) in enumerate(zip(ys, schritte[i])):
            _ff1_box(fig, x, y, text, w=lane_w, h=lane_h,
                     fill=farben[i] if j in (2, 4) else "#FFFFFF",
                     line=rand[i], font_size=16)
            if j:
                _ff1_pfeil(fig, x, ys[j-1] - lane_h/2,
                            x, y + lane_h/2)

    fig.add_shape(type="line", x0=0.55, x1=19.45,
                  y0=6.72, y1=6.72,
                  line=dict(color="#CDD3DB", width=1.5))
    fig.add_annotation(
        x=10.0, y=6.38,
        text="Fusionen: Eingaben stammen aus Zwischenschritten, nicht aus den Einzelmeldungen",
        showarrow=False, font=dict(size=16, color="#5F6368"),
    )

    # Source ports: sources are visible in the upper pipelines.
    # A3 = Klassifikation plus Restore-/Follow-up-Status.
    # A1+A3 = R1-Roots, bei fehlendem/unknown A3 zusaetzlich A1 nach B1.
    # A1+A2 = A1-Merkmale an Roots + lediglich G1 aus A2.
    input_y = 5.05
    _ff1_box(fig, 2.75, input_y,
             "A3-Klassifikation<br>inkl. Rückstellung / Follow-up",
             w=4.4, h=0.90, fill="#EAF4ED", line=rand[0], font_size=15)
    _ff1_box(fig, 7.60, input_y,
             "A1-Roots nach R1<br>A1 nach B1 nur als Fallback",
             w=4.4, h=0.90, fill="#E8F1FB", line=rand[1], font_size=15)
    _ff1_box(fig, 12.25, input_y,
             "A1-Roots + 13 Merkmale",
             w=4.4, h=0.90, fill="#E8F1FB", line=rand[1], font_size=15)
    _ff1_box(fig, 17.10, input_y,
             "Nur A2-G1-Kandidaten<br>binäres Merkmal (±0,5 s)",
             w=4.4, h=0.90, fill="#FFF1E5", line=rand[2], font_size=15)

    # Orthogonale Quellkabel, stets VOR der Nachverarbeitung bzw.
    # den Einzelmeldungen abgezweigt. Keine Kabelverbindung von
    # A1/A2/A3-Einzelmeldungen zu einer der Fusionen.
    def quellkabel(punkte: list[tuple[float,float]], farbe: str) -> None:
        for (x0, y0), (x1, y1) in zip(punkte[:-2], punkte[1:-1]):
            fig.add_shape(type="line", x0=x0, y0=y0, x1=x1, y1=y1,
                          line=dict(color=farbe, width=1.6))
        (x0, y0), (x1, y1) = punkte[-2:]
        _ff1_pfeil(fig, x0, y0, x1, y1, farbe=farbe)

    # A3 Folgeentscheidung (links) -> A1+A3 Eingang.
    quellkabel([(6.375, 8.40), (6.55, 8.40), (6.55, 5.68),
                (2.75, 5.68), (2.75, 5.50)], rand[0])
    # A1 Roots aus R1 (links) -> A1+A3 Eingang.
    quellkabel([(7.175, 10.50), (6.81, 10.50), (6.81, 5.85),
                (7.60, 5.85), (7.60, 5.50)], rand[1])
    # A1-Root-Merkmale vor B1 (rechts) -> A1+A2 Eingang.
    quellkabel([(12.825, 9.45), (13.05, 9.45), (13.05, 5.87),
                (12.25, 5.87), (12.25, 5.50)], rand[1])
    # G1-Kandidaten direkt aus der A2-Generatorstufe (links),
    # OHNE G2/G3 oder 1-NN -> A1+A2 Eingang.
    quellkabel([(13.625, 10.50), (13.36, 10.50), (13.36, 6.07),
                (17.10, 6.07), (17.10, 5.50)], rand[2])

    # Arrowhead connectors to the two fusion results.
    _ff1_box(fig, 5.20, 3.08,
             "A1 + A3 · Root–Kandidat-Paarung (±0,5 s)<br>Strict / Fallback · A3-Klassifikation hat Vorrang",
             w=8.6, h=1.0, fill="#E9EEF6", font_size=17)
    _ff1_box(fig, 14.70, 3.08,
             "A1 + A2 · 13 + 1 Merkmale → neue LR<br>anschließend B0 / B1",
             w=8.6, h=1.0, fill="#E9EEF6", font_size=17)
    for x0, x1 in ((2.75, 3.8), (7.60, 6.6), (12.25, 13.35), (17.10, 16.1)):
        _ff1_pfeil(fig, x0, 4.59, x1, 3.61)

    fig.add_annotation(
        x=5.20, y=1.79,
        text="A3-Rückstellung / Follow-up → keine Meldung, auch bei Fallback",
        showarrow=False, font=dict(size=14, color="#5F6368"),
    )
    fig.add_annotation(
        x=14.70, y=1.79,
        text="G2, G3 und A2-1-NN sind nicht Teil dieser Fusion",
        showarrow=False, font=dict(size=14, color="#5F6368"),
    )
    fig.add_annotation(
        x=10, y=0.78, text="Schematische Darstellung der Datenflüsse; keine Messdaten",
        showarrow=False, font=dict(size=13, color="#777777"),
    )

    speichere(fig, "abb_ff1_verfahrensuebersicht_korrigiert",
              aus_dir=ziel, breite=1780, hoehe=1320)
    return fig


def plot_ff1_r1_b1_zeitstrahl(aus_dir: Path | None = None) -> go.Figure:
    """Schematische Beispiele fuer R1 und B1, KEINE gemessenen Ereigniszeiten.

    R1: Root bei 0 s, Follow-up bei 1,8 s und naechster Root bei 6,3 s.
    B1 (separates Beispiel): ausloesender Root bei 0 s, Rueckstellungs-
    kandidat bei 31,2 s. Weitere Trigger werden nicht dargestellt.
    """
    ziel = aus_dir if aus_dir is not None else PLOTS_DIR.parent / "kap-ff1"
    fig = make_subplots(
        rows=2, cols=1, shared_xaxes=False,
        vertical_spacing=0.17,
        subplot_titles=(
            "R1: Folgekandidaten innerhalb von 4,5 s",
            "B1: zeitliche Unterdrückung einer möglichen Rückstellung",
        ),
    )
    fig.update_layout(
        **LAYOUT,

        title=dict(text="Regeln R1 und B1 – schematische Beispiele", x=0.5),
        showlegend=False,
        margin=dict(l=80, r=45, t=100, b=70),
    )

    for a in fig.layout.annotations:
        if a.text in {
            "R1: Folgekandidaten innerhalb von 4,5 s",
            "B1: zeitliche Unterdrückung einer möglichen Rückstellung",
        }:
            a.font = dict(size=17, color="#30343B")

    # Zuerst die farbigen Intervalle im Hintergrund.
    fig.add_vrect(x0=0, x1=4.5, fillcolor="rgba(76,114,176,0.12)",
                  line_width=0, row=1, col=1)
    fig.add_vrect(x0=29.9, x1=33.6, fillcolor="rgba(221,132,82,0.18)",
                  line_width=0, row=2, col=1)

    # Grundlinien der beiden Zeitachsen.
    for zeile, xmax in ((1, 7.2), (2, 35.5)):
        fig.add_trace(
            go.Scatter(x=[0, xmax], y=[0.55, 0.55], mode="lines",
                       line=dict(color="#A7ADB5", width=2),
                       hoverinfo="skip", showlegend=False),
            row=zeile, col=1,
        )

    def punkt(zeile: int, x: float, text: str, farbe: str,
              *, symbol: str = "circle", textposition: str = "top center") -> None:
        fig.add_trace(
            go.Scatter(
                x=[x], y=[0.55], mode="markers+text",
                marker=dict(color=farbe, symbol=symbol, size=18,
                            line=dict(color="white", width=1.5)),
                text=[text], textposition=textposition,
                textfont=dict(size=15, color="#223043"),
                hovertemplate=f"{text.replace('<br>', ' – ')}<extra></extra>",
                showlegend=False,
            ), row=zeile, col=1,
        )

    # R1: Jeder Kandidat wird relativ zum LETZTEN Root desselben Knotens
    # beurteilt. Ein Follow-up verschiebt den Root nicht.
    punkt(1, 0, "Root<br>0,0 s", FARBEN["normal"],
          symbol="diamond", textposition="top right")
    punkt(1, 1.8, "Follow-up<br>1,8 s", FARBEN["zustellung"])
    punkt(1, 6.3, "Neuer Root<br>6,3 s", FARBEN["anker"])
    fig.add_annotation(
        x=2.25, y=1.20, xref="x", yref="y",
        text="Unterdrückungsbereich: &lt; 4,5 s ab Root",
        showarrow=False, font=dict(size=15, color="#4C72B0"),
    )
    fig.add_vline(x=4.5, line=dict(color="#4C72B0", width=1.3, dash="dash"),
                  row=1, col=1)

    # B1: Ein als ausloesend eingestufter Root setzt den Zeitbezug.
    # Der weitere Root wird unabhaengig von seiner vorhergesagten Klasse
    # unterdrueckt, wenn sein Kandidatenzeitpunkt ins B1-Fenster faellt.
    punkt(2, 0, "Auslösender Root<br>0,0 s", FARBEN["normal"],
          symbol="diamond", textposition="top right")
    punkt(2, 31.2, "Root unterdrückt<br>Zustand zurückgesetzt", FARBEN["zustellung"])
    for grenze in (29.9, 33.6):
        fig.add_vline(x=grenze, line=dict(color="#DD8452", width=1.2,
                                        dash="dash"), row=2, col=1)
    fig.add_annotation(
        x=31.75, y=1.27, xref="x2", yref="y2",
        text="B1-Fenster: 29,9–33,6 s",
        showarrow=False, font=dict(size=15, color="#B26A31"),
    )

    # fig.add_annotation(
    #     x=11.7, y=0.00, xref="x2", yref="y2",
    #     text="Zeitbezug: letzter auslösender Root; ein neuer Auslöser erneuert ihn.",
    #     showarrow=False, align="left",
    #     font=dict(size=14, color="#5F6368"),
    # )

    fig.update_xaxes(range=[-0.18, 7.2], tickmode="array",
                     tickvals=[0, 1.8, 4.5, 6.3],
                     ticktext=["0", "1,8", "4,5", "6,3"],
                     showgrid=True, gridcolor="#ECEFF1", row=1, col=1)
    fig.update_xaxes(range=[-0.7, 35.5], tickmode="array",
                     tickvals=[0, 10, 20, 29.9, 31.2, 33.6],
                     ticktext=["0", "10", "20", "29,9", "31,2", "33,6"],
                     title_text="Zeit seit dem jeweiligen auslösenden Root [s]",
                     showgrid=True, gridcolor="#ECEFF1", row=2, col=1)
    for zeile in (1, 2):
        fig.update_yaxes(range=[-0.08, 1.52], visible=False,
                         fixedrange=True, row=zeile, col=1)

    speichere(fig, "abb_ff1_r1_b1_zeitstrahl_kompakt", aus_dir=ziel,
              breite=1320, hoehe=680)
    return fig


# ================================= AUFRUF ===================================
ABBILDUNGEN = {
    "1": plot_leerlaufzyklus,
    "2": plot_versatz_zyklusphase,
    "3": plot_zeitstrahl_ereignis,
    "4": plot_ff1_verfahrensuebersicht,
    "5": plot_ff1_r1_b1_zeitstrahl,
}


def main(auswahl: list[str] | None = None, aus_dir: Path | None = None) -> None:
    for nummer in (auswahl or sorted(ABBILDUNGEN)):
        print(f"Abbildung {nummer}: {ABBILDUNGEN[nummer].__name__}")
        ABBILDUNGEN[nummer](aus_dir=aus_dir)


if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a in ABBILDUNGEN] or None)
