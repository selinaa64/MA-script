#!/usr/bin/env python3
"""Problem B: die beiden Regeln auf dem Kandidatenstrom, je Knoten.

Hier stehen R1 und der Rueckstellungs-Zustand von B1 genau einmal. Die
Offline-Auswertung (build_candidates.py, dedup_eval.py) und der Live-Tracker
(live_tracker.py) benutzen dieselben Klassen; es gibt keine zweite
Implementierung.

Beide Regeln sehen nur, was ein Beobachter hat: die Zeit des Kandidaten, den
Knoten im Run (als getrennte Instanz je Knoten), die Vorhersage des Modells
und das beobachtete Merkmal zweiter_52_vorhanden. Keine Referenz.

Eingefroren am 02.10.2026 (docs/problem_b_freeze.md).
"""

from __future__ import annotations

# R1: ein Kandidat, der weniger als so lange nach dem letzten Root-Kandidaten
# desselben Knotens liegt, ist immediate_followup. Der Wert ist die
# Kontextlaenge nach dem Kandidaten (NACH_NS aus build_windows, 4,5 s) und
# wird dort importiert, wo die Regel benutzt wird.

# B1: Zeitfenster der Rueckstellung. Aus dem Entwicklungssatz
# (Rueckstellungen 30,00 bis 33,52 s nach dem vorigen Root), eingefroren; wird
# nicht nachgestellt.
RESTORE_VON_NS = 29_900_000_000
RESTORE_BIS_NS = 33_600_000_000

B1_VARIANTEN = {
    "B1_trigger": "trigger",                # Hauptvariante
    "B1_previous_root": "previous_root",    # nur Sensitivitaetsanalyse
}


class R1Knoten:
    """R1 fuer einen Knoten: Root oder immediate_followup.

    Der erste Kandidat ist Root. Ein Kandidat weniger als kontext_ns nach dem
    letzten Root ist immediate_followup und verschiebt den Root-Zeitpunkt
    nicht. Ab kontext_ns nach dem letzten Root ist ein Kandidat wieder Root.
    R1 ordnet nichts einem Elternereignis zu.
    """

    def __init__(self, kontext_ns: int) -> None:
        self.kontext_ns = kontext_ns
        self.letzter_root_ns: int | None = None

    def rolle(self, kandidat_ns: int) -> str:
        if (self.letzter_root_ns is not None
                and kandidat_ns - self.letzter_root_ns < self.kontext_ns):
            return "immediate_followup"
        self.letzter_root_ns = kandidat_ns
        return "root"


class B1Knoten:
    """Rueckstellungs-Zustand shock_active fuer einen Knoten.

    schritt() wird fuer jeden Root-Kandidaten des Knotens in zeitlicher Folge
    aufgerufen, mit seiner Vorhersage.

    bezug = 'trigger' (Hauptvariante B1_trigger)
        Aktivieren / erneuern   nach einem Root, der als shock vorhergesagt
                                wird, oder als window_open / window_close mit
                                zweitem 52-B-Frame im Kontext. Seine Zeit ist
                                state_trigger_ns; ein neuer aktivierender
                                Root ersetzt sie
        Unterdruecken           ist der Zustand aktiv und liegt der Root
                                RESTORE_VON_NS bis RESTORE_BIS_NS nach
                                state_trigger_ns, gilt er als Rueckstellung:
                                keine Meldung, Zustand geloescht. Ein
                                unterdrueckter Root aktiviert nichts
        Verfallen               liegt der Root spaeter als RESTORE_BIS_NS
                                nach state_trigger_ns, wird der Zustand
                                geloescht, bevor der Root betrachtet wird.
                                Ein fehlender Kandidat unterdrueckt deshalb
                                nichts dauerhaft
    bezug = 'previous_root' (B1_previous_root, nur Sensitivitaetsanalyse)
        wie oben, aber das Zeitfenster wird ab dem VORIGEN Root des Knotens
        gemessen, gleich ob er den Zustand ausgeloest hat.
    """

    def __init__(self, bezug: str = "trigger") -> None:
        if bezug not in ("trigger", "previous_root"):
            raise ValueError(bezug)
        self.bezug = bezug
        self.shock_active = False
        self.state_trigger_ns: int | None = None
        self.voriger_root_ns: int | None = None

    def schritt(self, kandidat_ns: int, vorhersage: str, zweiter_52_vorhanden: int) -> dict:
        """Rueckgabe: unterdrueckt, shock_active_davor, bezug_ns (der Zeitpunkt,
        gegen den gemessen wurde, oder None)."""
        bezug_ns = self.state_trigger_ns if self.bezug == "trigger" else self.voriger_root_ns
        dt = kandidat_ns - bezug_ns if bezug_ns is not None else None
        if self.shock_active and dt is not None and dt > RESTORE_BIS_NS:
            self.shock_active = False                               # verfallen
        davor = self.shock_active
        unterdrueckt = bool(self.shock_active and dt is not None
                            and RESTORE_VON_NS <= dt <= RESTORE_BIS_NS)
        if unterdrueckt:
            self.shock_active = False                               # Rueckstellung
        elif vorhersage == "shock" or (vorhersage in ("window_open", "window_close")
                                       and int(zweiter_52_vorhanden) == 1):
            self.shock_active = True                                # aktivieren, erneuern
            self.state_trigger_ns = kandidat_ns
        self.voriger_root_ns = kandidat_ns
        return {"unterdrueckt": unterdrueckt, "shock_active_davor": davor,
                "bezug_ns": bezug_ns if davor else None}
