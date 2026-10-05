#!/usr/bin/env python3
"""Problem B, Sicht A3: die Regeln auf dem Kandidatenstrom des Long-Polls.

Zwei Bausteine, beide ohne Referenz und ohne Modell:

A3Tabelle   Nutzlast des Kandidatenblocks -> Meldungsart. Gelernt wird mit
            der vorhandenen Regel aus Problem A (train_eval.RegelA3: exaktes
            Nachschlagen, Mehrheit je Nutzlast) aus den Kandidaten der
            Trainingsruns einer Falte. In der Tabelle steht nur, was dort
            beobachtet wurde; es wird keine Nutzlast abgeleitet oder ergaenzt
            (auch nicht 'bekannte Nutzlast + 781 B'). Eine Nutzlast, die
            nicht in der Tabelle steht, ist 'unknown': der Kandidat bleibt
            ein Kandidat, erzeugt aber keinen Alert.

A3Folge     aus Meldungsart und Zeit der Alert, je Run in zeitlicher Folge:
              restore        nie ein Alert
              shock          Follow-up (kein Alert), wenn hoechstens FOLGE
                             davor ein Kandidat window_open oder window_close
                             lag - nicht notwendig der unmittelbar vorige
              unknown        kein Alert (abstain)
              sonst          Alert mit der Meldungsart als Klasse
            Nichts wird allein wegen zeitlicher Naehe unterdrueckt.

FOLGE ist die Kontextlaenge von R1 aus A1 (NACH_NS, 4,5 s), uebernommen und
nicht nachgestellt. Gestuetzt im Entwicklungssatz: induzierte Erschuetterungen
folgen 1,24 bis 2,49 s auf das Oeffnen oder Schliessen, in einem Fall 3,09 s
(mit einer Rueckstellung dazwischen); ein Gegenbeispiel zwischen 3,09 und
4,5 s gibt es nicht. Der Wert ist damit gestuetzt, aber nicht scharf bestimmt.

Die Regeln von A1 (regeln.py, eingefroren) bleiben unveraendert; deshalb eine
eigene Datei.
"""

from __future__ import annotations

MELDUNGSARTEN = ("window_open", "window_close", "motion", "shock", "restore")
ZIELALERTS = ("window_open", "window_close", "motion", "shock")
UNKNOWN = "unknown"
FENSTER = ("window_open", "window_close")


class A3Tabelle:
    """Nutzlast -> Meldungsart, aus den Trainingskandidaten einer Falte."""

    def __init__(self, nutzlasten: list[int], arten: list[str]) -> None:
        import numpy as np
        import pandas as pd
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "models"))
        from train_eval import RegelA3

        if set(arten) - set(MELDUNGSARTEN):
            raise ValueError(f"Unbekannte Meldungsart: {set(arten) - set(MELDUNGSARTEN)}")
        regel = RegelA3()
        self.blaetter = regel.lerne(pd.DataFrame({"a3_nutzlast_bei_fokus": nutzlasten}),
                                    pd.Series(arten, dtype=object),
                                    np.ones(len(arten)))
        # blattklasse() meldet einen exakten Gleichstand als 'idle': keine Entscheidung
        self.tabelle = {v: k for v, k in regel.tabelle.items() if k in MELDUNGSARTEN}

    def art(self, nutzlast: int) -> str:
        return self.tabelle.get(int(nutzlast), UNKNOWN)


class A3Folge:
    """Alert-Entscheidung fuer die Kandidaten EINES Runs, in zeitlicher Folge.
    Sieht nur die Zeit des Kandidaten und seine Meldungsart aus der Tabelle."""

    def __init__(self, folge_ns: int) -> None:
        self.folge_ns = folge_ns
        self.letztes_fenster_ns: int | None = None

    def schritt(self, kandidat_ns: int, art: str) -> dict:
        """Rueckgabe: rolle (alert | followup | restore | abstain), alert
        (Klasse oder ''), fenster_davor_s (Abstand zum letzten open/close)."""
        davor = (None if self.letztes_fenster_ns is None
                 else (kandidat_ns - self.letztes_fenster_ns) / 1e9)
        if art == UNKNOWN:
            rolle = "abstain"
        elif art == "restore":
            rolle = "restore"
        elif (art == "shock" and self.letztes_fenster_ns is not None
              and 0 <= kandidat_ns - self.letztes_fenster_ns < self.folge_ns):
            rolle = "followup"
        else:
            rolle = "alert"
        if art in FENSTER:
            self.letztes_fenster_ns = kandidat_ns
        return {"rolle": rolle, "alert": art if rolle == "alert" else "",
                "fenster_davor_s": davor}
