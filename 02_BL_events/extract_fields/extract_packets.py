#Umsetzung in Stufe 2: nach dem Einlesen jeder Paket-CSV sort_values("frame_time_epoch", kind="stable"), danach erst IAT und Fensterzuordnung.
## -->  alle Kanäle, nicht nur die fünf auffälligen Dateien 

##Umsetzung: frame_time_epoch als Text einlesen und in Integer-Nanosekunden umrechnen, oder mit Decimal arbeiten. Für pandas ist pd.to_datetime(..., unit=None) mit datetime64[ns] ebenfalls exakt.

##Für jeden Run gilt:

##gueltig_von  = max(erster ETH0-Zeitstempel, erster Zigbee-Zeitstempel)
##gueltig_bis  = min(letzter ETH0-Zeitstempel, letzter Zigbee-Zeitstempel##)
##Dieses Fenster wird in Stufe 2 als zwei Spalten je Run geführt und in der QC ausgegeben. Alle Fenster für Ereignisse und für die Nullverteilung werden darauf beschnitten.


##Grundgesamtheit nicht die ETH0-Dauer sein, sondern der gemeinsame Bereich. Sonst entstehen Fenster ohne Zigbee-Abdeckung, in denen zigbee-basierte Merkmale strukturell leer sind — das Modell würde „kein Zigbee-Frame" als Signal lernen, obwohl es ein Aufnahmeartefakt ist.

#Betroffene Runlängen: 0,0–7,5 s Abzug je Run, bei B-LONG 1,9 s von 86 400 s.


import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import CAPTURE_META_CSV, DATASET_ROOT
from utils.utils import identify_capture, tool_version

# Die Feldlisten aus deiner bisherigen Datei hierher kopieren.
from utils.fields import ETH0_FIELDS, ZIGBEE_FIELDS
import csv

from datetime import datetime, timezone

from utils.configs import (
    DATASET_ROOT,
    CAPTURE_META_CSV,
    EXTRACTED_ETH_DIR,
    EXTRACTED_ZIGBEE_DIR,
    EXTRACTION_MANIFEST_CSV,
    ensure_dirs,
    validate_paths,
)

# Wireshark-Profil OHNE Zigbee-Schluessel: Kopie des Standardprofils (gleiche
# Decode-As-Regeln), nur ohne zigbee_pc_keys. Damit enthaelt Stufe 1 genau das,
# was ein passiver Angreifer sieht. Mit Schluessel war zbee_nwk_cmd_id befuellt
# (NWK-Kommandos liegen im verschluesselten Teil); alle anderen Felder sind
# mit und ohne Schluessel identisch. Der Schluessel liegt nur im Profil
# "zigbee_gt" und wird ausschliesslich fuer die Ground Truth benutzt
# (prepare/build_zigbee_ground_truth.py).
TSHARK_PROFILE = "angreifer"

def build_cmd(pcap: Path, fields: list, channel: str) -> list[str]:
    """Baut die tshark-Kommandozeile aus der Feldliste."""
    return ["tshark", "-r", str(pcap)] + build_args(fields, channel)


def build_args(fields: list, channel: str) -> list[str]:
    """Alles hinter '-r <pcap>': Profil, Optionen, Feldliste.

    Getrennt vom Eingabepfad, damit sich die Argumente mit denen im
    Manifest vergleichen lassen - der Pfad ist auf jedem Rechner anders.
    """
    cmd = []

    if TSHARK_PROFILE:
        cmd += ["-C", TSHARK_PROFILE]

    # Ohne dieses Flag hängt tshark die TLS-Felder an den letzten Frame eines
    # über mehrere Segmente verteilten Records - dann entspricht eine Zeile
    # nicht mehr einem Paket. Nur für ETH0 relevant.
    if channel == "ETH0":
        cmd += ["-o", "tcp.desegment_tcp_streams:FALSE"]

    cmd += [
        "-T", "fields",
        "-E", "header=n",        # Kopfzeile schreiben wir selbst, mit unseren Namen
        "-E", "separator=,",
        "-E", "quote=d",
        "-E", "occurrence=a",    # mehrwertige Felder vollständig ...
        "-E", "aggregator=|",    # ... mit | verbunden
    ]
    for _, tshark_name in fields:
        cmd += ["-e", tshark_name]

    return cmd


PROVENANCE = ["group", "condition", "run", "channel", "source_file"]


def csv_header(fields: list) -> list[str]:
    """Kopfzeile einer Paket-CSV: Provenienz, dann unsere Feldnamen."""
    return PROVENANCE + [name for name, _ in fields]


def output_path(pcap: Path, provenance: dict) -> Path:
    """Zielpfad der CSV, gespiegelte Struktur unter extracted/."""
    base = EXTRACTED_ETH_DIR if provenance["channel"] == "ETH0" else EXTRACTED_ZIGBEE_DIR
    return base / provenance["condition"] / provenance["run"] / f"{pcap.stem}.csv"


def extract_to_csv(pcap: Path, out_csv: Path, fields: list,
                   provenance: dict) -> tuple[int, str]:
    """Schreibt eine Zeile je Paket.

    Gibt die Zahl der geschriebenen Datenzeilen und die verwendete
    Kommandozeile zurück - Letztere kommt später ins Extraktionsmanifest.
    """
    cmd = build_cmd(pcap, fields, provenance["channel"])

    header = csv_header(fields)
    prov_row = [provenance[key] for key in PROVENANCE]

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    rows = 0

    with out_csv.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(header)

        # Popen statt run: die Ausgabe wird zeilenweise verarbeitet und nicht
        # komplett im Speicher gesammelt. Bei B-LONG sind das 202 446 Zeilen.
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, bufsize=1)

        # csv.reader versteht die Anführungszeichen von tshark und lässt
        # Kommas innerhalb eines Feldes unangetastet.
        for record in csv.reader(proc.stdout):
            if record:
                writer.writerow(prov_row + record)
                rows += 1

        proc.stdout.close()
        err = proc.stderr.read()
        proc.wait()

    if proc.returncode != 0:
        raise RuntimeError(f"tshark ({pcap.name}): {err.strip()}")

    return rows, " ".join(cmd)
def load_expected() -> dict:
    """Sollwerte aus capture_meta.csv.

    Schlüssel: (condition, run, channel) -> Paketzahl laut capinfos.
    Die Prüfung ist eine Konsistenzprüfung, keine unabhängige Verifikation -
    capinfos und tshark stammen aus demselben Wireshark-Paket. Sie fängt
    abgebrochene Ausgaben, falsche Pfade und verlorene Zeilen ab.
    """
    with CAPTURE_META_CSV.open(encoding="utf-8") as fh:
        return {
            (row["condition"], row["run"], row["channel"]): int(row["packet_count"])
            for row in csv.DictReader(fh)
            if row["source_file"]          # leere Schlusszeile überspringen
        }


def load_manifest() -> dict:
    """Jüngster Manifest-Eintrag je (condition, run, channel).

    Das Manifest wird angehängt. Bei mehreren Einträgen zu einer Datei gilt
    der letzte, denn nur er beschreibt die CSV, die gerade vorliegt.
    Geschlüsselt über die Provenienz statt über output_csv, weil der Pfad
    unter Windows mit Backslash protokolliert wird.
    """
    if not EXTRACTION_MANIFEST_CSV.exists():
        return {}
    with EXTRACTION_MANIFEST_CSV.open(encoding="utf-8", newline="") as fh:
        return {(row["condition"], row["run"], row["channel"]): row
                for row in csv.DictReader(fh)}


def profile_of(cmd: str) -> str:
    """Profilname aus einer protokollierten Kommandozeile, "" ohne -C."""
    treffer = re.search(r"(?:^|\s)-C\s+(\S+)", cmd)
    return treffer.group(1) if treffer else ""


def reextract_reason(out_csv: Path, fields: list, args: list[str],
                     expected: int, entry: dict | None,
                     tshark_version: str) -> str:
    """Grund, eine vorhandene CSV neu zu erzeugen; "" heißt: aktuell.

    Die Zeilenzahl allein reicht nicht. Sie bleibt gleich, wenn sich Profil,
    tshark-Optionen, Feldliste oder tshark-Version ändern - so war der
    gemischte Stand entstanden, bei dem eth0 ohne und Zigbee mit Profil
    "angreifer" extrahiert war. Deshalb wird zusätzlich gegen den jüngsten
    Manifest-Eintrag verglichen. Ohne Eintrag ist die Herkunft der Datei
    unbekannt, dann wird ebenfalls neu extrahiert.

    Die Version zählt mit, weil sie das Ergebnis ändert: tshark 4.2.2 setzt
    tcp_analysis_retransmission an 997 statt 1178 Paketen und füllt die
    TLS-Felder wiederholter Segmente anders als 4.6.6.
    """
    with out_csv.open(encoding="utf-8", newline="") as fh:
        header = next(csv.reader(fh), [])
        have = sum(1 for _ in fh)

    if header != csv_header(fields):
        return "Kopfzeile passt nicht zur Feldliste"
    if have != expected:
        return f"{have} Zeilen statt {expected}"
    if entry is None:
        return "kein Manifest-Eintrag, Herkunft unbekannt"
    if entry["tshark_version"] != tshark_version:
        return (f"extrahiert mit {entry['tshark_version'] or 'unbekannter Version'}, "
                f"installiert ist {tshark_version}")
    alt = profile_of(entry["tshark_cmd"])
    if alt != TSHARK_PROFILE:
        return f"Profil {alt or '(keins)'} statt {TSHARK_PROFILE or '(keins)'}"
    # Der Eingabepfad steht vor den Argumenten und bleibt beim Vergleich
    # außen vor.
    if not entry["tshark_cmd"].endswith(" " + " ".join(args)):
        return "tshark-Optionen oder Feldliste weichen vom Manifest ab"
    return ""


def main() -> int:
    validate_paths()
    ensure_dirs()

    expected_by_key = load_expected()
    manifest_by_key = load_manifest()
    tshark_version = tool_version("tshark")
    # Ohne Version wäre jede vorhandene CSV "veraltet", und das Manifest
    # bekäme Einträge ohne Herkunft. Dann lieber gar nicht extrahieren.
    if not tshark_version:
        print("tshark-Version nicht ermittelbar ('tshark -v'), Abbruch.",
              file=sys.stderr)
        return 1
    extracted_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    manifest = []      # eine Zeile je tatsächlich extrahierter Datei
    failures = []      # Dateien mit abweichender Zeilenzahl

    # Beide Endungen, damit Stufe 0 und Stufe 1 dieselbe Dateimenge sehen
    # (extract_metadata.py akzeptiert .pcap UND .pcapng; Audit P2-3).
    captures = sorted(list(DATASET_ROOT.glob("*/*/*/*.pcap"))
                      + list(DATASET_ROOT.glob("*/*/*/*.pcapng")))
    for pcap in captures:
        provenance = identify_capture(pcap)
        fields = ETH0_FIELDS if provenance["channel"] == "ETH0" else ZIGBEE_FIELDS
        out_csv = output_path(pcap, provenance)

        key = (provenance["condition"], provenance["run"], provenance["channel"])
        ## expected packet count aus capture_meta.csv 
        expected = expected_by_key.get(key)
        label = f"{key[0]}/{key[1]}/{key[2]}"

        if expected is None:
            print(f"FEHLT    {label}  kein Eintrag in capture_meta.csv")
            failures.append((label, None, None))
            continue

        # Idempotenz: eine vorhandene CSV wird übersprungen, wenn sie zu den
        # aktuellen Einstellungen passt (reextract_reason). Damit ist ein
        # abgebrochener Lauf einfach fortsetzbar, ohne dass ein Wechsel von
        # Profil, Feldliste oder Version unbemerkt bleibt.
        if out_csv.exists():
            grund = reextract_reason(out_csv, fields,
                                     build_args(fields, provenance["channel"]),
                                     expected, manifest_by_key.get(key),
                                     tshark_version)
            if not grund:
                print(f"SKIP     {label}  {expected} Zeilen, Manifest passt")
                continue
            print(f"NEU      {label}  {grund}")

        rows, cmd = extract_to_csv(pcap, out_csv, fields, provenance)

        ok = rows == expected
        print(f"{'OK      ' if ok else 'ABWEICH.'} {label}  "
              f"{rows} Zeilen / {expected} Pakete")
        if not ok:
            failures.append((label, rows, expected))

        manifest.append({
            **provenance,
            "output_csv": str(out_csv.relative_to(EXTRACTED_ETH_DIR.parent)),
            "rows": rows,
            "expected_packets": expected,
            "extracted_at": extracted_at,
            "tshark_version": tshark_version,
            "tshark_cmd": cmd,
        })

    # Anhängen statt überschreiben: so bleibt nachvollziehbar, wann welche
    # Datei erzeugt wurde - auch bei Teilläufen.
    if manifest:
        is_new = not EXTRACTION_MANIFEST_CSV.exists()
        EXTRACTION_MANIFEST_CSV.parent.mkdir(parents=True, exist_ok=True)
        with EXTRACTION_MANIFEST_CSV.open("a", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(manifest[0].keys()))
            if is_new:
                writer.writeheader()
            writer.writerows(manifest)

    print(f"\n{len(manifest)} Dateien extrahiert, "
          f"{len(expected_by_key)} erwartet")

    if failures:
        print("\nAbweichungen:", file=sys.stderr)
        for label, rows, expected in failures:
            print(f"  {label}: {rows} != {expected}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())