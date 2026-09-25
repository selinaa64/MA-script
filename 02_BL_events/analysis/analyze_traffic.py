#!/usr/bin/env python3
"""Analyse, Teil 1: Umfang des Verkehrs je Run und Kanal.

Erster Schritt der Verkehrscharakterisierung. Beantwortet nur eine Frage:
wie viel Verkehr liegt in welchem Run auf welchem Kanal, und wie dicht ist
er zeitlich? Alles Weitere (Zusammensetzung nach Frame-Typen, Poll-Takte,
Ereignissignaturen) kommt in spaeteren Teilen dazu.

NAMENSKONVENTION DER SPALTEN

Jede Kennzahl gehoert zu genau einer Stufe der Kette, und der Praefix sagt,
zu welcher. Damit ist in der CSV ohne Nachschlagen erkennbar, ob eine Zahl
die unveraenderte Aufnahme beschreibt oder erst nach dem Beschnitt gilt.

    pcap_*      unveraenderte Aufnahme, aus capinfos (capture_meta.csv).
                Das sind dieselben Zahlen, die Wireshark unter Statistik
                anzeigt.

    extract_*   nach Stufe 1 (tshark -> CSV). Hier darf gegenueber pcap_*
                nichts fehlen.

    cut_*       was der Beschnitt auf das Gueltigkeitsfenster entfernt hat.
                Das Fenster ist die Schnittmenge der Abdeckung beider
                Kanaele, siehe build_run_index.py: ein Ereignis ausserhalb
                haette auf dem anderen Kanal keine Entsprechung.

    window_*    was innerhalb des Fensters uebrig bleibt. Damit wird in
                allen spaeteren Teilen gerechnet.

    loss_*      Frames, die der Sniffer gar nicht erst empfangen hat,
                erkannt an Luecken in den Frame-Zaehlern. Nur Zigbee:
                auf ETH0 gibt es keine entsprechende Zaehlung in den
                extrahierten Spalten.

    check_*     Differenzen, die null sein muessen. Sind sie es nicht,
                steht der Grund zusaetzlich in note.

Der Unterschied zwischen check_ und loss_ ist wichtig: check_extract_delta
belegt, dass die Pipeline nichts verloren hat. Ueber das, was nie am Sniffer
ankam, sagt es nichts - dafuer sind die loss_-Spalten da (K28).

Die Bezugsdauer window_duration_s kommt aus run_index.csv und nicht aus den
Paketen selbst: ein Run, der nach dem letzten Ereignis noch minutenlang
still weiterlaeuft, haette sonst eine zu kurze Bezugsdauer und damit eine
zu hohe Rate.

Ausgabe: pipeline_output/analysis/traffic_volume.csv, eine Zeile je
Run und Kanal.
"""

from __future__ import annotations

import csv
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import (
    CAPTURE_META_CSV,
    OUTPUT_ROOT,
    PREPARED_DIR,
    PREPARED_ETH_DIR,
    PREPARED_ZIGBEE_DIR,
    ensure_dirs,
    validate_paths,
)

# Liegt bewusst hier und nicht in configs.py, solange nur dieses Skript sie
# benutzt. Sobald ein zweiter Analyseteil dazukommt, gehoert sie in die Config.
ANALYSIS_DIR = OUTPUT_ROOT / "analysis"
TRAFFIC_VOLUME_CSV = ANALYSIS_DIR / "traffic_volume.csv"

RUN_INDEX_CSV = PREPARED_DIR / "run_index.csv"
PREPARE_MANIFEST_CSV = PREPARED_DIR / "prepare_manifest.csv"

NS = 1_000_000_000

# Ab dieser Groesse wird eine einzelne Zaehlerluecke gemeldet. Der Wert ist
# eine Konvention, keine Messung: einzelne verlorene Frames liegen bei den
# beobachteten Poll-Takten im einstelligen Bereich, ein Sprung dieser
# Groessenordnung passt eher zu einem Zaehlerneustart nach einem Rejoin.
SUSPICIOUS_GAP = 100

# Ausfalldetektor K10, automatisiert (ergaenzt 25.09.): die groesste
# beobachtete eth0-Pause im gesamten Datensatz liegt bei ~9,98 s und
# entspricht dem bekannten 10-Sekunden-Takt des Hintergrundverkehrs.
# Eine deutlich groessere Pause deutet auf einen Capture-Aussetzer hin.
# Konvention wie SUSPICIOUS_GAP, keine Messgrenze.
ETH_MAX_IAT_WARN_S = 12.0


# ---------------------------------------------------------------------------
# Schritt 1: Bezugsgroessen aus den vorherigen Stufen
# ---------------------------------------------------------------------------

def read_valid_windows() -> dict[tuple[str, str], tuple[int, int]]:
    """Grenzen des Gueltigkeitsfensters je (condition, run), in Nanosekunden.

    Liefert (valid_from_ns, valid_to_ns). Die Dauer wird beim Verwenden aus
    der Differenz gerechnet und nicht aus der Spalte valid_duration_s: die
    ist auf sechs Stellen gerundet, und aus der Differenz zweier
    unterschiedlich gerundeter Werte entstehen sonst negative Restlaengen im
    Mikrosekundenbereich. Die Grenzen selbst werden zusaetzlich fuer die
    beidseitige Fensterpruefung gebraucht (ergaenzt 25.09.): der edge_gap
    allein erkennt nur den Fall Spanne > Dauer, nicht ein VERSCHOBENES
    Fenster, bei dem ein Paket ausserhalb liegt, die Spanne aber trotzdem
    kleiner als die Dauer ist.

    Nicht auswertbare Runs werden uebersprungen; sie tauchen in der Ausgabe
    dann gar nicht auf, was gewollt ist - build_run_index.py hat sie bereits
    mit Begruendung gemeldet.
    """
    out: dict[tuple[str, str], tuple[int, int]] = {}
    with RUN_INDEX_CSV.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            if row["usable"] != "True":
                continue
            key = (row["condition"], row["run"])
            out[key] = (int(row["valid_from_ns"]), int(row["valid_to_ns"]))
    return out


def read_capture_meta() -> dict[tuple[str, str, str], dict]:
    """Kennzahlen der Original-pcap je (condition, run, channel).

    Stammen aus capinfos und beschreiben die unveraenderte Aufnahme. Sie
    dienen hier ausschliesslich dem Abgleich, gerechnet wird weiter mit den
    Daten innerhalb des Fensters.
    """
    out: dict[tuple[str, str, str], dict] = {}
    with CAPTURE_META_CSV.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            key = (row["condition"], row["run"], row["channel"].upper())
            out[key] = {
                "pcap_packets": int(row["packet_count"]),
                "pcap_duration_s": round(float(row["duration_s"]), 3),
                # ETH0 wurde mit Nanosekunden aufgezeichnet, Zigbee nur mit
                # Mikrosekunden. Das ist die Aufloesungsgrenze, sobald
                # Abstaende zwischen beiden Kanaelen verglichen werden.
                "pcap_time_precision": row["time_precision"],
            }
    return out


def read_prepare_manifest() -> dict[tuple[str, str, str], dict]:
    """Zaehlungen aus Stufe 2 je (condition, run, channel).

    Der Kanal heisst dort klein geschrieben ('eth0', 'zigbee'), in
    capture_meta.csv gross. Deshalb wird beim Schluessel vereinheitlicht.
    """
    out: dict[tuple[str, str, str], dict] = {}
    with PREPARE_MANIFEST_CSV.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            key = (row["condition"], row["run"], row["channel"].upper())
            out[key] = {
                "extract_packets": int(row["n_eingelesen"]),
                "cut_before_window": int(row["n_vor_fenster"]),
                "cut_after_window": int(row["n_nach_fenster"]),
                # Laengste Pause zwischen zwei Paketen innerhalb des
                # Fensters. Wird spaeter fuer das Budget an ereignisfreien
                # Strecken gebraucht.
                "window_max_iat_s": round(float(row["max_iat_s"]), 3),
                # Wie viele Pakete in der extrahierten Datei NICHT in
                # Zeitreihenfolge standen. Kein Fehler: Stufe 2 sortiert sie
                # (K1). Die Zahl beschreibt die Eingabe, nicht das Ergebnis,
                # und gehoert deshalb zu extract_ und nicht zu check_.
                "extract_unsorted_packets": int(row["n_rueckwaertsschritte"]),
            }
    return out


# ---------------------------------------------------------------------------
# Schritt 2: Frameverlust auf dem Funkkanal
# ---------------------------------------------------------------------------

def counter_gaps(counters_by_node: dict[str, set[int]]) -> dict:
    """Luecken in den NWK-Frame-Zaehlern, je Quellknoten ausgewertet.

    Jeder Knoten zaehlt seine gesicherten Frames fortlaufend hoch. Fehlt ein
    Zaehlerstand, hat der Sniffer den Frame nicht empfangen - er wurde
    gesendet, sonst gaebe es die Nummer nicht. Das ist der einzige Weg, den
    funkseitigen Verlust zu beziffern; die Pipeline selbst verliert nichts,
    das belegen die check_-Spalten.

    Ausgewertet wird nur innerhalb des Gueltigkeitsfensters. Zaehlerstaende
    aus dem abgeschnittenen Vor- und Nachlauf fehlen zwar, erzeugen aber
    keine Scheinluecke, weil ausschliesslich aufeinanderfolgende beobachtete
    Werte verglichen werden.

    Mehrfach auftretende Zaehlerstaende sind Wiederholungen desselben Frames
    (K29) und werden durch die Mengenbildung beim Aufsammeln entfernt.

    loss_max_gap ist bewusst eigenstaendig: eine einzelne sehr grosse Luecke
    ist eher ein Zaehlerneustart nach einem Rejoin als echter Verlust, und
    das soll sichtbar bleiben statt in der Summe zu verschwinden.
    """
    gaps = 0
    missing = 0
    largest = 0

    for counters in counters_by_node.values():
        ordered = sorted(counters)
        for previous, current in zip(ordered, ordered[1:]):
            distance = current - previous - 1
            if distance > 0:
                gaps += 1
                missing += distance
                largest = max(largest, distance)

    return {
        "loss_nodes": len(counters_by_node),
        "loss_gaps": gaps,
        "loss_frames": missing,
        "loss_max_gap": largest,
    }


# ---------------------------------------------------------------------------
# Schritt 3: eine Paketdatei zusammenfassen
# ---------------------------------------------------------------------------

def summarize_file(path: Path) -> dict:
    """Paketzahl, Volumen und Zeitspanne einer aufbereiteten Paket-CSV.

    Gestreamt, weil B-LONG allein rund 56 MB je Kanal hat und die Datei
    nicht als Ganzes im Speicher liegen muss.

    epoch_ns ist in Stufe 2 bereits als Ganzzahl geschrieben worden. Trotzdem
    wird ueber Decimal eingelesen statt ueber float, damit hier dieselbe
    Genauigkeit gilt wie in build_run_index.py (K2).
    """
    packets = 0
    total_bytes = 0
    first = last = None
    group = condition = run = channel = ""
    counters_by_node: dict[str, set[int]] = {}

    with path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            if packets == 0:
                group = row["group"]
                condition = row["condition"]
                run = row["run"]
                channel = row["channel"]
            value = int(Decimal(row["epoch_ns"]))
            if first is None:
                first = value
            last = value

            # Nur gesicherte Zigbee-Frames tragen Zaehler und Quelladresse.
            # Auf ETH0 fehlen beide Spalten, dort bleibt das Dictionary leer.
            node = row.get("zbee_sec_src64") or ""
            counter = row.get("zbee_sec_counter") or ""
            if node and counter:
                counters_by_node.setdefault(node, set()).add(int(counter))
            # frame_len ist die Laenge, die auch capinfos und Wireshark
            # summieren. Auf der Zigbee-Seite ist sie in jeder Zeile gleich
            # wpan_frame_length; die Aufnahmen sind mit wpan-nofcs
            # gekapselt, es fehlt also keine Pruefsumme.
            total_bytes += int(row["frame_len"])
            packets += 1

    if packets == 0:
        raise ValueError(f"Keine Datenzeilen in {path}")

    return {
        "group": group,
        "condition": condition,
        "run": run,
        "channel": channel,
        **counter_gaps(counters_by_node),
        "window_packets": packets,
        "window_bytes": total_bytes,
        # Nur zum Abgleich mit Wireshark. Inhaltlich traegt der Mittelwert
        # wenig: die Laengen sind zweigipfelig (auf Zigbee 5-Byte-ACKs neben
        # 45-Byte-Frames), die Verteilung kommt in einem spaeteren Teil.
        "window_mean_packet_bytes": round(total_bytes / packets, 1),
        "window_first_ns": first,
        "window_last_ns": last,
        "_span_ns": last - first,
    }


# ---------------------------------------------------------------------------
# Schritt 3: alle Dateien durchlaufen und gegen die Vorstufen abgleichen
# ---------------------------------------------------------------------------

def build_rows(
    windows: dict[tuple[str, str], tuple[int, int]],
    meta: dict[tuple[str, str, str], dict],
    manifest: dict[tuple[str, str, str], dict],
) -> list[dict]:
    rows = []
    for base in (PREPARED_ZIGBEE_DIR, PREPARED_ETH_DIR):
        for path in sorted(base.glob("*/*/*.csv")):
            info = summarize_file(path)
            run_key = (info["condition"], info["run"])
            file_key = (info["condition"], info["run"], info["channel"])
            info["window_span_s"] = round(info["_span_ns"] / NS, 3)
            notes = []

            # --- Stufe pcap: unveraenderte Aufnahme -------------------------
            m = meta.get(file_key)
            if m is None:
                info["pcap_packets"] = ""
                info["pcap_duration_s"] = ""
                info["pcap_rate_per_s"] = ""
                info["pcap_time_precision"] = ""
                notes.append("kein Eintrag in capture_meta.csv")
            else:
                info["pcap_packets"] = m["pcap_packets"]
                info["pcap_duration_s"] = m["pcap_duration_s"]
                info["pcap_rate_per_s"] = (
                    round(m["pcap_packets"] / m["pcap_duration_s"], 4)
                    if m["pcap_duration_s"] > 0 else ""
                )
                info["pcap_time_precision"] = m["pcap_time_precision"]

            # --- Stufe extract und der Beschnitt ----------------------------
            p = manifest.get(file_key)
            if p is None:
                info["extract_packets"] = ""
                info["cut_before_window"] = ""
                info["cut_after_window"] = ""
                info["cut_total"] = ""
                info["window_max_iat_s"] = ""
                info["extract_unsorted_packets"] = ""
                notes.append("kein Eintrag in prepare_manifest.csv")
            else:
                info["extract_packets"] = p["extract_packets"]
                info["cut_before_window"] = p["cut_before_window"]
                info["cut_after_window"] = p["cut_after_window"]
                # Gemessen, nicht uebernommen: Differenz zwischen dem, was
                # Stufe 1 geliefert hat, und dem, was jetzt in der Datei steht.
                info["cut_total"] = p["extract_packets"] - info["window_packets"]
                info["window_max_iat_s"] = p["window_max_iat_s"]
                info["extract_unsorted_packets"] = p["extract_unsorted_packets"]

            # --- Stufe window: Rechengrundlage ------------------------------
            grenzen = windows.get(run_key)
            if grenzen is None:
                # Paketdaten ohne Eintrag im Run-Index. Darf nicht vorkommen;
                # lieber sichtbar machen als stillschweigend eine Rate aus
                # der Paketspanne rechnen.
                info["window_duration_s"] = ""
                info["window_rate_per_s"] = ""
                info["window_bytes_per_s"] = ""
                info["window_edge_gap_s"] = ""
                notes.append("kein Eintrag in run_index.csv")
            else:
                valid_from, valid_to = grenzen
                valid_ns = valid_to - valid_from
                info["window_duration_s"] = round(valid_ns / NS, 3)
                info["window_rate_per_s"] = round(
                    info["window_packets"] * NS / valid_ns, 4)
                info["window_bytes_per_s"] = round(
                    info["window_bytes"] * NS / valid_ns, 2)
                # Abstand der Fensterraender zum ersten bzw. letzten Paket.
                # Bei ETH0 mit ueber zwei Paketen je Sekunde waere ein
                # grosser Wert auffaellig; bei Zigbee ist er meist nur ein
                # angeschnittenes Poll-Intervall.
                info["window_edge_gap_s"] = round(
                    (valid_ns - info["_span_ns"]) / NS, 3)
                if info["window_edge_gap_s"] < 0:
                    notes.append("Paketspanne groesser als Fenster")
                # Beidseitige Fensterpruefung (ergaenzt 25.09.): nicht der
                # Vorstufe glauben, sondern messen. Der Beschnitt in Stufe 2B
                # sollte beides garantieren; ein VERSCHOBENES Fenster (Paket
                # ausserhalb, Spanne trotzdem kleiner als die Dauer) wuerde
                # der edge_gap-Check allein nicht erkennen.
                if info["window_first_ns"] < valid_from:
                    notes.append(
                        f"erstes Paket "
                        f"{(valid_from - info['window_first_ns']) / NS:.3f} s "
                        f"vor valid_from")
                if info["window_last_ns"] > valid_to:
                    notes.append(
                        f"letztes Paket "
                        f"{(info['window_last_ns'] - valid_to) / NS:.3f} s "
                        f"nach valid_to")

            # --- Pruefungen -------------------------------------------------
            if m and p:
                # Zwischen pcap und Extraktion darf nichts fehlen. Eine
                # Abweichung bedeutet, dass tshark Pakete verworfen hat.
                info["check_extract_delta"] = (
                    m["pcap_packets"] - p["extract_packets"])
                if info["check_extract_delta"] != 0:
                    notes.append(
                        f"Extraktion: {info['check_extract_delta']} Pakete Differenz")

                # Der gemessene Beschnitt muss dem entsprechen, was Stufe 2
                # als ausserhalb des Fensters protokolliert hat.
                info["check_cut_delta"] = info["cut_total"] - (
                    p["cut_before_window"] + p["cut_after_window"])
                if info["check_cut_delta"] != 0:
                    notes.append(
                        f"Beschnitt: {info['cut_total']} entfernt, "
                        f"{p['cut_before_window'] + p['cut_after_window']} laut Manifest")
            else:
                info["check_extract_delta"] = ""
                info["check_cut_delta"] = ""

            # Einzelne Frames gehen auf dem Funkkanal regelmaessig verloren,
            # das ist normal und kein Grund fuer einen Hinweis. Eine sehr
            # grosse Einzelluecke ist dagegen vermutlich ein Zaehlerneustart
            # und keine Uebertragung, die niemand gehoert hat.
            if info["loss_max_gap"] >= SUSPICIOUS_GAP:
                notes.append(
                    f"Zaehlersprung von {info['loss_max_gap']} - "
                    f"Neustart statt Verlust pruefen")

            # Ausfalldetektor K10 (ergaenzt 25.09.): die dokumentierte Regel
            # "groesste eth0-Pause deutlich ueber ~10 s -> Mitschnitt pruefen"
            # stand bisher nur in den Notizen. Jetzt markiert sie die Zeile.
            if (info["channel"] == "ETH0" and p
                    and p["window_max_iat_s"] > ETH_MAX_IAT_WARN_S):
                notes.append(
                    f"eth0-Pause {p['window_max_iat_s']} s ueber "
                    f"{ETH_MAX_IAT_WARN_S} s - Capture-Aussetzer pruefen (K10)")

            # Zwei Plausibilitaeten (ergaenzt 25.09.):
            # - alle 45 Zigbee-Dateien sind bisher strikt zeitgeordnet; ein
            #   neuer unsortierter Fall waere eine Neuigkeit, kein Fehler.
            # - auf ETH0 existieren die Zaehlerspalten nicht; loss_nodes > 0
            #   hiesse, dass die Spaltenlogik gebrochen ist.
            if (info["channel"] == "ZIGBEE" and p
                    and p["extract_unsorted_packets"] > 0):
                notes.append(
                    f"{p['extract_unsorted_packets']} unsortierte Zigbee-"
                    f"Pakete - bisher waren alle Zigbee-Dateien geordnet")
            if info["channel"] == "ETH0" and info["loss_nodes"] != 0:
                notes.append("loss_nodes auf ETH0 - Zaehlerspalten pruefen")

            info["note"] = "; ".join(notes)
            rows.append(info)
    return rows


COLUMNS = [
    # Identitaet
    "group", "condition", "run", "channel",

    # Unveraenderte Aufnahme, vergleichbar mit der Wireshark-Statistik
    "pcap_packets", "pcap_duration_s", "pcap_rate_per_s",
    "pcap_time_precision",

    # Nach Stufe 1
    "extract_packets", "extract_unsorted_packets",

    # Vom Beschnitt auf das Gueltigkeitsfenster entfernt
    "cut_before_window", "cut_after_window", "cut_total",

    # Innerhalb des Fensters - damit wird gerechnet
    "window_packets", "window_bytes", "window_mean_packet_bytes",
    "window_duration_s", "window_span_s", "window_edge_gap_s",
    "window_rate_per_s", "window_bytes_per_s", "window_max_iat_s",
    "window_first_ns", "window_last_ns",

    # Funkseitiger Verlust, nur Zigbee
    "loss_nodes", "loss_gaps", "loss_frames", "loss_max_gap",

    # Muessen null sein
    "check_extract_delta", "check_cut_delta",

    "note",
]


def main() -> int:
    validate_paths()
    ensure_dirs()
    ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)

    for path, hinweis in (
        (RUN_INDEX_CSV, "prepare/build_run_index.py"),
        (PREPARE_MANIFEST_CSV, "prepare/build_prepared_packets.py"),
        (CAPTURE_META_CSV, "extract_fields/extract_metadata.py"),
    ):
        if not path.is_file():
            raise SystemExit(f"Datei fehlt:\n{path}\nZuerst {hinweis} ausfuehren.")

    windows = read_valid_windows()
    meta = read_capture_meta()
    manifest = read_prepare_manifest()
    rows = build_rows(windows, meta, manifest)

    with TRAFFIC_VOLUME_CSV.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    print(f"{len(rows)} Zeilen geschrieben: {TRAFFIC_VOLUME_CSV}")

    # Vollstaendigkeit der Paarung (ergaenzt 25.09.): build_rows iteriert
    # ueber die EXISTIERENDEN prepared-Dateien. Fehlt eine Datei, fehlte
    # bisher einfach die Zeile - der einzige still verschwindende Fall.
    # Jeder auswertbare Run aus dem Run-Index muss genau eine ETH0- und
    # eine ZIGBEE-Zeile haben.
    vorhanden = {(r["condition"], r["run"], r["channel"]) for r in rows}
    fehlend = [(cond, run, kanal)
               for (cond, run) in sorted(windows)
               for kanal in ("ETH0", "ZIGBEE")
               if (cond, run, kanal) not in vorhanden]
    if fehlend:
        print("\nWARNUNG: prepared-Datei fehlt fuer auswertbare Runs:")
        for cond, run, kanal in fehlend:
            print(f"  {cond}/{run}/{kanal}")

    # Kurzuebersicht je Kanal, damit ein Fehllauf sofort auffaellt.
    for channel in ("ZIGBEE", "ETH0"):
        sel = [r for r in rows
               if r["channel"] == channel and r["window_rate_per_s"] != ""]
        if not sel:
            continue
        rates = sorted(r["window_rate_per_s"] for r in sel)
        volumes = sorted(r["window_bytes_per_s"] for r in sel)
        total = sum(r["window_packets"] for r in sel)
        mid = len(sel) // 2
        print(f"\n{channel}: {len(sel)} Runs, {total} Pakete im Fenster")
        print(f"  Pakete: min {rates[0]:.2f}/s  median {rates[mid]:.2f}/s  "
              f"max {rates[-1]:.2f}/s")
        print(f"  Bytes:  min {volumes[0]:.1f}/s  median {volumes[mid]:.1f}/s  "
              f"max {volumes[-1]:.1f}/s")

    geprueft = [r for r in rows if r["check_extract_delta"] != ""]
    print(f"\nAbgleich gegen {len(geprueft)} Original-pcap:")
    print(f"  bei der Extraktion verloren: "
          f"{sum(r['check_extract_delta'] for r in geprueft)}")
    print(f"  vom Fensterbeschnitt entfernt: "
          f"{sum(r['cut_total'] for r in geprueft)}")
    unsortiert = [r for r in rows if r.get("extract_unsorted_packets")]
    print(f"  in {len(unsortiert)} Dateien lagen Pakete nicht in "
          f"Zeitreihenfolge, von Stufe 2 sortiert (K1)")

    funk = [r for r in rows if r["channel"] == "ZIGBEE"]
    if funk:
        ohne = sum(1 for r in funk if r["loss_frames"] == 0)
        print(f"\nFunkseitiger Verlust ueber {len(funk)} Zigbee-Runs:")
        print(f"  Frames laut Zaehlerluecken nicht empfangen: "
              f"{sum(r['loss_frames'] for r in funk)}")
        print(f"  Runs ohne jede Luecke: {ohne} von {len(funk)}")
        print(f"  groesste Einzelluecke: {max(r['loss_max_gap'] for r in funk)}")

    auffaellig = [r for r in rows if r["note"]]
    if not auffaellig:
        print("  keine Auffaelligkeiten")
    for row in auffaellig:
        print(f"HINWEIS: {row['condition']}/{row['run']} {row['channel']} "
              f"- {row['note']}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
