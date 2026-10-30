#!/usr/bin/env python3
"""Tests der Blockpausen-Wirkungsanalyse (python ff1_auswertung/test_ff1_blockpause_wirkung.py [--schnell]).

    a  Das Skript laeuft als Subprozess durch (Selbsttest am eingefrorenen Paar eingeschlossen); die
       eingefrorenen Eingaben (baseline_bezug.json, events_eth_bloecke.csv, events_kandidaten_zeitpunkte.csv,
       events_folgeverkehr.csv, baseline_kandidaten.csv, dazu baseline_eth_bloecke.csv und
       events_beobachtungen.csv) haben danach denselben SHA-256 wie davor; das Arbeitsverzeichnis ist weg.
    b  Die Zeilen des eingefrorenen Paars (4 je Dekade, 0,1 %) sind vorhanden und alle Differenzen sind 0;
       die 1:1-Paarung besteht dort in jedem Run; alle 9 Varianten sind da; kein GEN/COMBI; der
       Kontrollgenerator zigbee_laenge ist in keiner Variante veraendert.
    c  Plausibilitaet: je Ebene hat eine Variante mit groesserer Blockpause hoechstens so viele Bloecke des
       Dienstes wie eine mit kleinerer; neue und fehlende Blockgrenzen sind nur dort > 0, wo die Pause
       abweicht.
    d  Modul-Konstanten (TAL_KANTEN, TAL_ANTEIL, BEZUG, GELERNT, Ausgabepfade, BEOBACHTUNGEN_CSV,
       drucke_folgeverkehr) sind nach einem Lauf im Prozess (nur das eingefrorene Paar, ohne Schreiben)
       wieder wie vorher.
--schnell ueberspringt a und d (Laufzeit).
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER))
with contextlib.redirect_stdout(io.StringIO()):
    import ff1_blockpause_wirkung as bw  # noqa: E402
    from ff1_gemeinsam import NICHT_ENTWICKLUNG  # noqa: E402

EINGEFROREN = list(bw.EINGEFROREN.values()) + [bw.EVENTS_DIR / "events_beobachtungen.csv"]
STD = bw.variante_name(*bw.EINGEFRORENES_PAAR)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def arbeit_weg() -> bool:
    """OneDrive laesst den geloeschten Ordner manchmal kurz als leeren Ordner stehen; leer gilt als weg."""
    return not bw.ARBEIT.exists() or not any(bw.ARBEIT.iterdir())


def test_a_lauf_und_eingaben_unveraendert():
    vorher = {p: sha(p) for p in EINGEFROREN}
    r = subprocess.run([sys.executable, str(HIER / "ff1_blockpause_wirkung.py")], capture_output=True, text=True,
                       cwd=str(HIER.parent), timeout=6 * 3600,
                       env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"})
    assert r.returncode == 0, r.stderr[-2000:]
    assert "Selbsttest bestanden" in r.stdout
    assert {p: sha(p) for p in EINGEFROREN} == vorher, "eingefrorene Eingaben veraendert"
    assert arbeit_weg(), "Arbeitsverzeichnis nicht geloescht"
    for p in (bw.WIRKUNG_CSV, bw.PAARUNG_CSV, bw.NUTZLAST_CSV):
        assert p.exists(), p


def test_b_selbsttest_zeilen():
    w = pd.read_csv(bw.WIRKUNG_CSV, keep_default_na=False)
    p = pd.read_csv(bw.PAARUNG_CSV, keep_default_na=False)
    n = pd.read_csv(bw.NUTZLAST_CSV, keep_default_na=False)
    assert w["variante"].nunique() == 9 and set(w["variante"]) == {bw.variante_name(k, t) for k, t in bw.VARIANTEN}
    assert w["variante"].iloc[0] == STD, "eingefrorenes Paar muss zuerst laufen"
    std = w[w["variante"] == STD]
    assert len(std) > 60
    d = pd.to_numeric(std["differenz"], errors="coerce").dropna()
    assert len(d) == len(std[std["differenz"] != ""]) and (d == 0).all(), \
        std.loc[pd.to_numeric(std["differenz"], errors="coerce") != 0, ["dienst", "ebene", "kennzahl", "eingefroren", "variante_wert"]].to_string()
    assert (std["eingefroren"].astype(str) == std["variante_wert"].astype(str)).all()
    ps = p[p["variante"] == STD]
    assert len(ps) == 18 and ps["eins_zu_eins"].astype(str).eq("True").all() and (ps["fehler"] == "").all()
    assert (ps["kandidaten"] == ps["eingefroren_kandidaten"]).all()
    ns = n[n["variante"] == STD]
    assert len(ns) and (ns["eingefroren"] == ns["variante_wert"]).all()
    # eingefrorene Bezugszahlen stehen in der Spalte eingefroren
    def ein(kennzahl: str, dienst: str, ebene: str):
        z = std[(std["kennzahl"] == kennzahl) & (std["dienst"] == dienst) & (std["ebene"] == ebene)]
        assert len(z) == 1, (kennzahl, dienst, ebene)
        return z["eingefroren"].iloc[0]
    assert abs(float(ein("blockpause_s", "tcp_443", "bezug")) - 1.7783) < 1e-4
    assert abs(float(ein("blockpause_s", "tcp_8444", "bezug")) - 0.2371) < 1e-4
    assert int(ein("a3_koinzidenz_0.5s", "tcp_8444", "ereignis")) == 225 and int(ein("a3_anker_ok_mit_sicht", "tcp_8444", "ereignis")) == 228
    assert int(ein("a2_koinzidenz_cd_eigener_0.5s", "tcp_443", "ereignis")) == 130 and int(ein("a2_anker_ok_cd", "tcp_443", "ereignis")) == 153
    assert int(ein("a2_koinzidenz_ab_eigener_0.5s", "tcp_443", "ereignis")) == 0 and int(ein("a2_anker_ok_ab", "tcp_443", "ereignis")) == 231
    # kein Holdout, Kontrollgenerator unveraendert
    for df in (w, p, n):
        assert "condition" not in df.columns or not set(df["condition"]) & set(NICHT_ENTWICKLUNG)
    k = w[w["kennzahl"].str.startswith("kandidaten_zigbee_laenge")]
    assert len(k) == 9 * 2 * 3 and (pd.to_numeric(k["differenz"]) == 0).all(), "A1-Kandidaten haengen nicht an der Blockpause"


def test_c_plausibilitaet():
    w = pd.read_csv(bw.WIRKUNG_CSV, keep_default_na=False)
    for dienst in bw.DIENSTE:
        pause = w[(w["kennzahl"] == "blockpause_s") & (w["dienst"] == dienst)].set_index("variante")["variante_wert"]
        # kein Tal (None) heisst: jede Verbindung ein Block, also wie eine unendlich grosse Pause
        pause = pd.to_numeric(pause, errors="coerce").fillna(np.inf)
        assert np.isfinite(pause[STD])
        for ebene in ("baseline", "ereignis"):
            z = w[(w["kennzahl"] == "bloecke") & (w["dienst"] == dienst) & (w["ebene"] == ebene)].set_index("variante")
            bl = z["variante_wert"].astype(int).reindex(pause.sort_values().index)
            assert (np.diff(bl.to_numpy()) <= 0).all(), f"{dienst} {ebene}: Bloecke nicht monoton in der Pause\n{pd.DataFrame({'pause': pause.sort_values(), 'bloecke': bl})}"
            # gleiche Pause -> gleiche Blockmenge; abweichende Pause -> Blockmenge darf abweichen
            for kz in ("blockgrenzen_neu", "blockgrenzen_fehlend"):
                g = w[(w["kennzahl"] == kz) & (w["dienst"] == dienst) & (w["ebene"] == ebene)].set_index("variante")["variante_wert"].astype(int)
                std_pause = pause[STD]
                for var, n in g.items():
                    if abs(pause[var] - std_pause) < 1e-9:
                        assert n == 0, f"{var} {dienst} {ebene}: {kz} = {n} bei gleicher Pause"


def test_d_konstanten_zurueckgesetzt():
    kern, ae = bw.kern, bw.ae
    vorher = (kern.TAL_KANTEN.copy(), kern.TAL_ANTEIL, kern.BEZUG, dict(kern.GELERNT), kern.OUT_DIR, kern.ETH_BLOECKE_CSV,
              kern.KANDIDATEN_ZEITPUNKTE_CSV, ae.BEOBACHTUNGEN_CSV, ae.drucke_folgeverkehr, dict(ae.ANKER), dict(ae.BEOBACHTUNGEN))
    with contextlib.redirect_stdout(io.StringIO()):
        w = bw.main([bw.EINGEFRORENES_PAAR], schreiben=False)
    assert len(w) and (pd.to_numeric(w["differenz"], errors="coerce").dropna() == 0).all()
    nachher = (kern.TAL_KANTEN, kern.TAL_ANTEIL, kern.BEZUG, dict(kern.GELERNT), kern.OUT_DIR, kern.ETH_BLOECKE_CSV,
               kern.KANDIDATEN_ZEITPUNKTE_CSV, ae.BEOBACHTUNGEN_CSV, ae.drucke_folgeverkehr, dict(ae.ANKER), dict(ae.BEOBACHTUNGEN))
    assert np.array_equal(vorher[0], nachher[0]) and len(nachher[0]) == len(10.0 ** np.arange(-4, 3.01, 0.25))
    assert vorher[1:] == nachher[1:], [i for i in range(1, len(vorher)) if vorher[i] != nachher[i]]
    assert kern.TAL_ANTEIL == 0.001 and kern.BEZUG is None
    assert arbeit_weg(), "Arbeitsverzeichnis nicht geloescht"


if __name__ == "__main__":
    schnell = "--schnell" in sys.argv
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)
             and not (schnell and k in ("test_a_lauf_und_eingaben_unveraendert", "test_d_konstanten_zurueckgesetzt"))]
    fehler = 0
    for t in tests:
        try:
            t()
            print(f"ok    {t.__name__}")
        except Exception as ex:  # noqa: BLE001
            fehler += 1
            print(f"FEHL  {t.__name__}: {type(ex).__name__}: {ex}")
    print(f"{len(tests) - fehler}/{len(tests)} bestanden")
    sys.exit(1 if fehler else 0)
