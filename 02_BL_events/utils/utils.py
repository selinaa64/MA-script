"""Gemeinsame Utilities für die Datenextraktion."""

import subprocess
import sys
from pathlib import Path
from utils.configs import DATASET_ROOT


def tool_version(tool: str) -> str:
    """Erste Zeile von '<tool> -v'.
    
    Auf manchen Systemen schreibt der Aufruf zusätzlich Warnungen, deshalb 
    gezielt die Zeile mit dem Werkzeugnamen. Hat Timeout um zu verhindern, 
    dass das Werkzeug hängen bleibt.
    """
    try:
        out = subprocess.run(
            [tool, "-v"],
            capture_output=True,
            text=True,
            timeout=5
        ).stdout
        for line in out.splitlines():
            if line.lower().startswith(tool.lower()):
                return line.strip()
    except Exception as e:
        print(f"Warning: Could not get version of {tool}: {e}", file=sys.stderr)
    return ""


def identify_capture(pcap: Path) -> dict:
    """
    Bestimmt group, condition, run und channel aus dem PCAP-Dateipfad.

    Beispiel:
        dataset/events/E-W-D/run02/E-W-D_run02_ETH0.pcap
        -> group='events', condition='E-W-D', run='run02', channel='ETH0'

    Erwartet genau dataset/<group>/<condition>/<run>/<datei>. Eine tiefer
    liegende Datei bekäme sonst stillschweigend falsche condition/run.
    """
    rel = pcap.relative_to(DATASET_ROOT)

    if len(rel.parts) != 4:
        raise ValueError(f"Unerwartete Verzeichnisstruktur: {rel}")

    group = rel.parts[0]
    condition = rel.parts[1]
    run = rel.parts[2]

    stem = pcap.stem.upper()

    if stem.endswith("_ETH0"):
        channel = "ETH0"
    elif stem.endswith("_ZIGBEE"):
        channel = "ZIGBEE"
    else:
        raise ValueError(f"Unbekannter Kanal: {pcap.name}")

    return {
        "group": group,
        "condition": condition,
        "run": run,
        "channel": channel,
        "source_file": rel.as_posix(),
    }
