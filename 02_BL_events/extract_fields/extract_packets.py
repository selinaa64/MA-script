#Umsetzung in Stufe 2: nach dem Einlesen jeder Paket-CSV sort_values("frame_time_epoch", kind="stable"), danach erst IAT und Fensterzuordnung.
## -->  alle Kanäle, nicht nur die fünf auffälligen Dateien 

##Umsetzung: frame_time_epoch als Text einlesen und in Integer-Nanosekunden umrechnen, oder mit Decimal arbeiten. Für pandas ist pd.to_datetime(..., unit=None) mit datetime64[ns] ebenfalls exakt.

##Für jeden Run gilt:

##gueltig_von  = max(erster ETH0-Zeitstempel, erster Zigbee-Zeitstempel)
##gueltig_bis  = min(letzter ETH0-Zeitstempel, letzter Zigbee-Zeitstempel##)
##Dieses Fenster wird in Stufe 2 als zwei Spalten je Run geführt und in der QC ausgegeben. Alle Fenster für Ereignisse und für die Nullverteilung werden darauf beschnitten.


##Grundgesamtheit nicht die ETH0-Dauer sein, sondern der gemeinsame Bereich. Sonst entstehen Fenster ohne Zigbee-Abdeckung, in denen zigbee-basierte Merkmale strukturell leer sind — das Modell würde „kein Zigbee-Frame" als Signal lernen, obwohl es ein Aufnahmeartefakt ist.

#Betroffene Runlängen: 0,0–7,5 s Abzug je Run, bei B-LONG 1,9 s von 86 400 s.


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
    cmd = ["tshark", "-r", str(pcap)]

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

    header = PROVENANCE + [name for name, _ in fields]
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
def main() -> int:
    validate_paths()
    ensure_dirs()

    expected_by_key = load_expected()
    tshark_version = tool_version("tshark")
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

        # Idempotenz: eine vorhandene CSV mit richtiger Zeilenzahl wird
        # übersprungen. Damit ist ein abgebrochener Lauf einfach fortsetzbar.
        if out_csv.exists():
            with out_csv.open(encoding="utf-8") as fh:
                have = sum(1 for _ in fh) - 1          # Kopfzeile abziehen
            if have == expected:
                print(f"SKIP     {label}  {have} Zeilen")
                continue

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