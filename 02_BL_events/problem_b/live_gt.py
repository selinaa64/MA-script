#!/usr/bin/env python3
"""Problem B, Live: Versuchsprotokoll der Handlungen fuer die Live-Tests.

Sagt jede Handlung mit Countdown an und schreibt den Zeitpunkt der Ansage
"JETZT" (Systemzeit des Pi) in gt_protokoll.csv. Laeuft in einem zweiten
Terminal neben live_start.sh. Der Tracker sieht dieses Protokoll nie; es
dient nur dem Abgleich danach. Das Skript deutet nichts: es schreibt auf,
was geplant und wann angesagt wurde.

    python3 problem_b/live_gt.py --plan close_normal   # Plan aus problem_b/testplaene/
    python3 problem_b/live_gt.py --plan close_stress
    python3 problem_b/live_gt.py --plan <datei.csv>
    python3 problem_b/live_gt.py --plan close_stress --zeige   # nur anzeigen, nichts schreiben
    python3 problem_b/live_gt.py --folge o,c,s          # einfache Folge mit Standardabstaenden
    python3 problem_b/live_gt.py --manuell              # Buchstabe + Enter im Moment der Handlung

PLAN (CSV): eine Zeile je Handlung
    block           Name des Blocks bzw. der Testart. Normalfaelle und
                    Stressfaelle bekommen verschiedene Namen und werden nie
                    zusammen ausgewertet
    aktion          window_open | window_close | shock | motion (oder o, c, s, m)
    warte_davor_s   gewuenschter Abstand zur vorherigen Ansage, in Sekunden
    sanft           1 = die Handlung bewusst sanft ausfuehren, sonst 0
    hinweis         freier Text, erscheint bei der Ansage

PROTOKOLL gt_protokoll.csv
    nr, block, aktion, warte_davor_s, sanft, shock_lock_planned, epoch_ns,
    zeit_lokal, hinweis

    shock_lock_planned  kommt NUR aus dem Plan: True, wenn laut Plan weniger
                        als SHOCK_SPERRE_S Sekunden vor dieser Handlung eine
                        Handlung angesagt wird, die eine Erschuetterung
                        ausloesen kann (SPERRE_AUSLOESER: Oeffnen, Schliessen
                        oder eine gezielte Erschuetterung). Das heisst nur:
                        die Sperre KANN aktiv sein. Oeffnen und Schliessen
                        induzieren nicht immer eine Erschuetterung (im
                        Entwicklungssatz 45 von 49 bzw. 23 von 49). Ob die
                        Sperre des Sensors tatsaechlich aktiv war
                        (shock_lock_observed), ergibt erst die Auswertung aus
                        den beobachteten Frames - nicht dieses Skript und
                        nicht die Modellvorhersage.

Die Zeit ist die der Ansage, nicht die des Funkframes: die Hand braucht ein
bis mehrere Sekunden. Bei Abstaenden von 5 oder 10 s ist eine Zuordnung je
Handlung ueber ein Zeitfenster deshalb nicht eindeutig; solche Bloecke werden
als Folge ausgewertet (Handlungsfolge gegen Kandidatenfolge).

ABSTAENDE der einfachen Folge (--folge) wie bei den Aufnahmen
(capture_event_final.sh): Fenster 90 s; Erschuetterung 90 s, damit die
Rueckstellung (30 s nach der Erschuetterung) vorbei ist; Bewegung 220 s,
weil der Melder nach einer Bewegung rund 180 s sperrt.
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from datetime import datetime
from pathlib import Path

AKTION = {"o": "window_open", "c": "window_close", "s": "shock", "m": "motion"}
ANWEISUNG = {
    "window_open": "Fenster OEFFNEN (Kontakt trennen)",
    "window_close": "Fenster SCHLIESSEN (Kontakt zusammenfuehren)",
    "shock": "Kontaktsensor ERSCHUETTERN (klopfen), Fenster bleibt wie es ist",
    "motion": "VOR den Bewegungsmelder treten, dann wieder aus dem Sichtfeld",
}
WARTE_DAVOR_S = {"window_open": 90, "window_close": 90, "shock": 90, "motion": 220}
STANDARDFOLGE = "o,c,o,c,o,c,s,s,s,m,m"
# So lange meldet der Sensor nach einer Erschuetterung keine neue (Rueckstellung
# 30,0 s nach der letzten Erschuetterung; docs/ereignis_analyse_uebersicht.md)
SHOCK_SPERRE_S = 30
SPERRE_AUSLOESER = {"shock", "window_open", "window_close"}
NACHLAUF_S = 60          # nach der letzten Handlung: Rueckstellung und Entscheidung abwarten
COUNTDOWN_AB_S = 10
PLAN_DIR = Path(__file__).resolve().parent / "testplaene"
LOG_WURZEL = Path(__file__).resolve().parents[1] / "live_logs"
SPALTEN = ["nr", "block", "aktion", "warte_davor_s", "sanft", "shock_lock_planned", "epoch_ns",
           "zeit_lokal", "hinweis"]


def neuester_ordner() -> Path:
    ordner = sorted(p for p in LOG_WURZEL.glob("*") if p.is_dir())
    if not ordner:
        raise SystemExit(f"Kein Log-Ordner in {LOG_WURZEL}. Erst live_start.sh starten.")
    return ordner[-1]


def lade_plan(angabe: str) -> list[dict]:
    """Plan lesen und pruefen; shock_lock_planned aus den geplanten Abstaenden."""
    pfad = Path(angabe)
    if not pfad.exists():
        pfad = PLAN_DIR / f"{angabe}.csv"
    if not pfad.exists():
        raise SystemExit(f"Plan nicht gefunden: {angabe} (auch nicht {pfad})")
    with open(pfad, newline="", encoding="utf-8") as fh:
        zeilen = list(csv.DictReader(fh))
    plan, t, letzter_ausloeser = [], 0.0, None
    for i, z in enumerate(zeilen, 1):
        aktion = AKTION.get(z["aktion"].strip(), z["aktion"].strip())
        if aktion not in ANWEISUNG:
            raise SystemExit(f"{pfad.name}, Zeile {i}: unbekannte Aktion {z['aktion']!r}")
        warte = float(z["warte_davor_s"])
        if warte < 0:
            raise SystemExit(f"{pfad.name}, Zeile {i}: negativer Abstand")
        t += warte
        plan.append({
            "block": z["block"].strip(), "aktion": aktion, "warte_davor_s": warte,
            "sanft": z.get("sanft", "0").strip() in ("1", "true", "True", "ja"),
            "shock_lock_planned": (letzter_ausloeser is not None
                                   and t - letzter_ausloeser < SHOCK_SPERRE_S),
            "hinweis": z.get("hinweis", "").strip()})
        if aktion in SPERRE_AUSLOESER:
            letzter_ausloeser = t
    return plan


def plan_aus_folge(folge: str) -> list[dict]:
    kuerzel = [k.strip() for k in folge.split(",") if k.strip()]
    if any(k not in AKTION for k in kuerzel):
        raise SystemExit(f"Unbekanntes Kuerzel in --folge; erlaubt: {AKTION}")
    return [{"block": "folge", "aktion": AKTION[k], "warte_davor_s": float(WARTE_DAVOR_S[AKTION[k]]),
             "sanft": False, "shock_lock_planned": False, "hinweis": ""} for k in kuerzel]


def anweisung(schritt: dict) -> str:
    text = ANWEISUNG[schritt["aktion"]]
    if schritt["sanft"]:
        text = text.replace("SCHLIESSEN", "SANFT SCHLIESSEN").replace("OEFFNEN", "SANFT OEFFNEN")
    return text + (f"  [{schritt['hinweis']}]" if schritt["hinweis"] else "")


def zeige(plan: list[dict]) -> None:
    t = 0.0
    print(f"{'nr':>3} {'t (s)':>7} {'warte':>6}  {'block':<22} {'aktion':<13} {'sanft':<6} "
          f"shock_lock_planned")
    for nr, s in enumerate(plan, 1):
        t += s["warte_davor_s"]
        print(f"{nr:>3} {t:>7.0f} {s['warte_davor_s']:>6.0f}  {s['block']:<22} {s['aktion']:<13} "
              f"{'ja' if s['sanft'] else '-':<6} {'ja' if s['shock_lock_planned'] else '-'}")
    print(f"Dauer mit Nachlauf: {(t + NACHLAUF_S) / 60:.1f} min ({t + NACHLAUF_S:.0f} s)")


def warte(sekunden: float, text: str) -> None:
    ende = time.monotonic() + sekunden
    while True:
        rest = ende - time.monotonic()
        if rest <= 0:
            break
        if rest <= COUNTDOWN_AB_S:
            print(f"\r   in {rest:4.0f} s: {text}          ", end="", flush=True)
        else:
            print(f"\r   in {rest:4.0f} s (nichts tun), dann: {text}          ", end="",
                  flush=True)
        time.sleep(min(1.0, rest) if rest > 1 else rest)
    print()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--log-dir", type=Path, help="Ordner des Live-Laufs (sonst der neueste)")
    parser.add_argument("--plan", help="Name unter problem_b/testplaene/ oder Pfad einer CSV")
    parser.add_argument("--folge", default=None, help=f"z. B. {STANDARDFOLGE}")
    parser.add_argument("--manuell", action="store_true")
    parser.add_argument("--zeige", action="store_true", help="Plan nur anzeigen")
    argumente = parser.parse_args()
    if argumente.plan and argumente.folge:
        parser.error("--plan und --folge schliessen sich aus")
    plan = (lade_plan(argumente.plan) if argumente.plan
            else plan_aus_folge(argumente.folge or STANDARDFOLGE))
    if argumente.zeige:
        zeige(plan)
        return

    ordner = argumente.log_dir or neuester_ordner()
    ziel = ordner / "gt_protokoll.csv"
    if ziel.exists():
        raise SystemExit(f"{ziel} gibt es schon; nicht ueberschrieben.")
    with open(ziel, "w", newline="", encoding="utf-8") as fh:
        schreiber = csv.DictWriter(fh, fieldnames=SPALTEN)
        schreiber.writeheader()
        fh.flush()

        def notiere(nr: int, schritt: dict) -> None:
            t = time.time_ns()
            zeit = datetime.fromtimestamp(t / 1e9).isoformat(timespec="milliseconds")
            schreiber.writerow({"nr": nr, "epoch_ns": t, "zeit_lokal": zeit}
                               | {k: schritt[k] for k in ("block", "aktion", "warte_davor_s",
                                                           "sanft", "shock_lock_planned",
                                                           "hinweis")})
            fh.flush()
            print(f"   notiert: {nr} {schritt['block']} {schritt['aktion']} {zeit}")

        print(f"Protokoll: {ziel}")
        if argumente.manuell:
            print("Buchstabe tippen (o/c/s/m), im Moment der Handlung Enter; q beendet.")
            nr = 0
            for zeile in sys.stdin:
                k = zeile.strip().lower()
                if k == "q":
                    break
                if k in AKTION:
                    nr += 1
                    notiere(nr, {"block": "manuell", "aktion": AKTION[k], "warte_davor_s": "",
                                 "sanft": "", "shock_lock_planned": "", "hinweis": ""})
                else:
                    print("   unbekannt; o, c, s, m oder q")
            return

        zeige(plan)
        print("Zwischen den Ansagen nichts an den Sensoren tun.\n")
        for nr, schritt in enumerate(plan, 1):
            warte(schritt["warte_davor_s"], anweisung(schritt))
            print(f"\a>>> JETZT ({nr}/{len(plan)}, {schritt['block']}): {anweisung(schritt)}")
            notiere(nr, schritt)
        warte(NACHLAUF_S, "Ende")
        print("Fertig. Der Live-Lauf endet von selbst oder mit Strg+C im ersten Terminal.")


if __name__ == "__main__":
    main()
