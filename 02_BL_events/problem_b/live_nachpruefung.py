#!/usr/bin/env python3
"""Problem B, Live: Nachpruefung eines Laufs an seinem eigenen Mitschnitt.

Ein Live-Lauf soll nachspielbar sein. Dieses Skript prueft nach dem Lauf, ob
der Mitschnitt vollstaendig ist und ob die gespeicherte Zigbee-Aufnahme
dieselben Kandidaten und Entscheidungen ergibt wie der Live-Lauf. Es
bewertet nichts und deutet kein Ergebnis; es stellt nur fest, ob Aufnahme
und Live-Log zusammenpassen.

    python3 problem_b/live_nachpruefung.py [--log-dir <Ordner>]

PRUEFPUNKTE
    zigbee.pcap           lesbar; Zahl der Frames gegen die Zahl der Zeilen,
                          die der Tracker live bekommen hat
    Nachspielen           die Aufnahme durch denselben Parser, Tracker und
                          dasselbe Modell, Zeit nur aus den Frames. Verglichen
                          werden Kandidaten (Zeit, Knoten, R1-Rolle) und
                          Entscheidungen (Modellklasse, B0, B1, 13 Merkmale).
                          Abweichen duerfen nur Entscheidungen, die live beim
                          Abschluss des Stroms mit unvollstaendigem Kontext
                          fielen; sie werden getrennt gezaehlt
    frames_ankunft.csv    eine Zeile je Frame, Zeitstempel wie in der
                          Aufnahme; Ankunftszeit minus Zeitstempel (Verzug)
    eth0.pcapng           vorhanden, Zahl der Pakete, erste und letzte Zeit
    longpoll_events.jsonl vorhanden, Zahl der Antworten, Fehlerzeilen
    gt_protokoll.csv      vorhanden (falls ein Versuchsplan lief)

AUSGABE: nachpruefung.json im Log-Ordner und eine Zusammenfassung. Endet mit
Fehlercode, wenn die Zigbee-Aufnahme fehlt oder das Nachspielen abweicht.
Keine Adresse in der Ausgabe.
"""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from live_gt import neuester_ordner
from live_pi import lade_pipeline, parse_zeile, tshark_zeilen_pcap

MERKMAL_TOLERANZ = 1e-9
KANDIDAT_FELDER = ["timestamp_candidate", "knoten_im_run", "r1_rolle"]
ENTSCHEIDUNG_FELDER = ["timestamp_candidate", "knoten_im_run", "raw_prediction", "B0_output",
                       "B1_output", "B1_unterdrueckt"]


def lies(pfad: Path) -> list[dict]:
    with open(pfad, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def zahl(text: str) -> float:
    return float(text) if text not in ("", "nan") else float("nan")


def pruefe_zigbee(ordner: Path, ergebnis: dict) -> bool:
    pcap = ordner / "zigbee.pcap"
    if not pcap.exists() or pcap.stat().st_size == 0:
        ergebnis["zigbee"] = {"vorhanden": False}
        return False
    zeilen = [z for z in tshark_zeilen_pcap(pcap) if z.strip()]
    zusammen = json.loads((ordner / "zusammenfassung.json").read_text(encoding="utf-8"))
    live_zeilen = zusammen["zaehler"]["zeilen"]
    LiveTracker, modell = lade_pipeline()
    tracker = LiveTracker(modell.sage, modell.merkmale)
    for z in zeilen:
        tracker.frame(parse_zeile(z))
    tracker.abschluss()

    live_k, live_e = lies(ordner / "kandidaten.csv"), lies(ordner / "entscheidungen.csv")
    neu_k = [{f: str(k[{"timestamp_candidate": "kandidat_ns"}.get(f, f)])
              for f in KANDIDAT_FELDER} for k in tracker.kandidaten]
    kandidaten_gleich = [{f: k[f] for f in KANDIDAT_FELDER} for k in live_k] == neu_k

    abweichend, unvollstaendig = [], 0
    neu_e = {(str(e["timestamp_candidate"]), e["knoten_im_run"]): e for e in tracker.entscheidungen}
    for e in live_e:
        n = neu_e.get((e["timestamp_candidate"], e["knoten_im_run"]))
        gleich = n is not None and all(str(n[f]) == e[f] for f in ENTSCHEIDUNG_FELDER) and all(
            (zahl(e[m]) != zahl(e[m]) and float(n[m]) != float(n[m]))
            or abs(zahl(e[m]) - float(n[m])) <= MERKMAL_TOLERANZ for m in modell.merkmale)
        if gleich:
            continue
        if e["kontext_vollstaendig"] != "True":
            unvollstaendig += 1          # live am Stromende entschieden, Kontext abgeschnitten
        else:
            abweichend.append({"zeit_candidate": e["zeit_candidate"],
                               "knoten_im_run": e["knoten_im_run"],
                               "live": e["raw_prediction"],
                               "nachgespielt": n["raw_prediction"] if n else "(fehlt)"})
    ergebnis["zigbee"] = {
        "vorhanden": True, "groesse_bytes": pcap.stat().st_size,
        "frames_in_der_aufnahme": len(zeilen), "zeilen_im_live_tracker": live_zeilen,
        "frames_gleich": len(zeilen) == live_zeilen,
        "kandidaten_live": len(live_k), "kandidaten_nachgespielt": len(neu_k),
        "kandidaten_gleich": kandidaten_gleich,
        "entscheidungen_live": len(live_e), "entscheidungen_nachgespielt": len(neu_e),
        "entscheidungen_abweichend": abweichend,
        "entscheidungen_live_mit_abgeschnittenem_kontext_anders": unvollstaendig}

    # frames_ankunft.csv gegen die Aufnahme
    pfad = ordner / "frames_ankunft.csv"
    if pfad.exists():
        f = lies(pfad)
        zeiten = [parse_zeile(z)["epoch_ns"] for z in zeilen]
        verzug = sorted((int(r["ankunft_systemzeit_ns"]) - int(r["zeitstempel_frame_ns"])) / 1e9
                        for r in f if r["ankunft_systemzeit_ns"] != "")
        ankunft = [int(r["ankunft_systemzeit_ns"]) for r in f if r["ankunft_systemzeit_ns"] != ""]
        ergebnis["ankunftszeit"] = {
            "zeilen": len(f),
            "zeitstempel_wie_in_der_aufnahme": [int(r["zeitstempel_frame_ns"]) for r in f]
            == zeiten[:len(f)],
            "mit_ankunftszeit": len(verzug),
            "ankunft_nie_ruecklaeufig": all(b >= a for a, b in zip(ankunft, ankunft[1:])),
            "verzug_s": ({"min": round(verzug[0], 4), "median": round(verzug[len(verzug) // 2], 4),
                          "max": round(verzug[-1], 4)} if verzug else None),
            "kandidaten_mit_ankunftszeit": sum(k.get("ankunft_systemzeit_ns", "") != ""
                                               for k in live_k)}
    else:
        ergebnis["ankunftszeit"] = {"vorhanden": False}
    return kandidaten_gleich and not abweichend


def pruefe_eth(ordner: Path, ergebnis: dict) -> None:
    pcap = ordner / "eth0.pcapng"
    if not pcap.exists() or pcap.stat().st_size == 0:
        ergebnis["eth0"] = {"vorhanden": False}
        return
    lauf = subprocess.run(["tshark", "-r", str(pcap), "-n", "-T", "fields", "-e",
                           "frame.time_epoch"], capture_output=True, text=True)
    zeiten = [z for z in lauf.stdout.splitlines() if z.strip()]
    ergebnis["eth0"] = {
        "vorhanden": True, "groesse_bytes": pcap.stat().st_size, "pakete": len(zeiten),
        "erste_zeit": zeiten[0] if zeiten else None, "letzte_zeit": zeiten[-1] if zeiten else None,
        "lesbar": lauf.returncode == 0 or bool(zeiten),
        "hinweis": lauf.stderr.strip()[:200]}


def pruefe_longpoll(ordner: Path, ergebnis: dict) -> None:
    pfad = ordner / "longpoll_events.jsonl"
    if not pfad.exists():
        ergebnis["longpoll"] = {"vorhanden": False}
        return
    antworten = fehler = unlesbar = 0
    erste = letzte = None
    for zeile in pfad.read_text(encoding="utf-8").splitlines():
        if not zeile.strip():
            continue
        try:
            d = json.loads(zeile)
        except json.JSONDecodeError:
            unlesbar += 1
            continue
        antworten += "response" in d
        fehler += "error" in d
        erste = erste if erste is not None else d.get("received_epoch")
        letzte = d.get("received_epoch", letzte)
    ergebnis["longpoll"] = {"vorhanden": True, "antworten": antworten, "fehlerzeilen": fehler,
                            "unlesbare_zeilen": unlesbar, "erste_zeit": erste,
                            "letzte_zeit": letzte}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--log-dir", type=Path)
    ordner = parser.parse_args().log_dir or neuester_ordner()
    ergebnis: dict = {"lauf": ordner.name}
    in_ordnung = pruefe_zigbee(ordner, ergebnis)
    pruefe_eth(ordner, ergebnis)
    pruefe_longpoll(ordner, ergebnis)
    gt = ordner / "gt_protokoll.csv"
    ergebnis["gt_protokoll"] = {"vorhanden": gt.exists(),
                                "handlungen": len(lies(gt)) if gt.exists() else 0}
    ergebnis["nachspielen_identisch"] = bool(in_ordnung)
    (ordner / "nachpruefung.json").write_text(
        json.dumps(ergebnis, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    z = ergebnis["zigbee"]
    print(f"Nachpruefung {ordner.name}")
    if not z["vorhanden"]:
        print("   [D] zigbee.pcap fehlt oder ist leer")
        sys.exit(1)
    print(f"   zigbee.pcap: {z['frames_in_der_aufnahme']} Frames, live {z['zeilen_im_live_tracker']} "
          f"Zeilen -> {'gleich' if z['frames_gleich'] else 'VERSCHIEDEN'}")
    print(f"   Nachspielen: Kandidaten {z['kandidaten_nachgespielt']} (live {z['kandidaten_live']}) "
          f"-> {'gleich' if z['kandidaten_gleich'] else 'VERSCHIEDEN'}; Entscheidungen "
          f"{z['entscheidungen_nachgespielt']} (live {z['entscheidungen_live']}), abweichend "
          f"{len(z['entscheidungen_abweichend'])}, davon unabhaengig "
          f"{z['entscheidungen_live_mit_abgeschnittenem_kontext_anders']} live am Stromende mit "
          f"abgeschnittenem Kontext")
    a = ergebnis["ankunftszeit"]
    if a.get("zeilen") is not None:
        print(f"   Ankunftszeit: {a['mit_ankunftszeit']} von {a['zeilen']} Frames, Zeitstempel wie "
              f"in der Aufnahme: {a['zeitstempel_wie_in_der_aufnahme']}, Verzug {a['verzug_s']}")
    e = ergebnis["eth0"]
    print(f"   eth0.pcapng: " + (f"{e['pakete']} Pakete" if e["vorhanden"] else "FEHLT"))
    l = ergebnis["longpoll"]
    print(f"   Long-Poll: " + (f"{l['antworten']} Antworten, {l['fehlerzeilen']} Fehlerzeilen"
                               if l["vorhanden"] else "FEHLT"))
    print(f"   gt_protokoll.csv: {ergebnis['gt_protokoll']['handlungen']} Handlungen"
          if ergebnis["gt_protokoll"]["vorhanden"] else "   gt_protokoll.csv: keines")
    print(f"   {ordner / 'nachpruefung.json'}")
    if not in_ordnung:
        sys.exit(1)


if __name__ == "__main__":
    main()
