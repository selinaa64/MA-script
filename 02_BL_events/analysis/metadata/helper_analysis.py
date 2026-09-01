import subprocess
from decimal import Decimal
from pathlib import Path
import sys
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils.configs import DATASET_ROOT, CAPTURE_META_CSV


def check_time_order(pcap: Path) -> pd.Series:
    """Misst Rückwärtsschritte und Gleichstände in den Zeitstempeln einer Datei."""
    out = subprocess.run(
        ["tshark", "-r", str(pcap), "-T", "fields", "-e", "frame.time_epoch"],
        capture_output=True, text=True, check=True,
    ).stdout.split()

    ts = [Decimal(x) for x in out]      # Decimal, nicht float - sonst gehen ns verloren
    back = [ts[i] - ts[i - 1] for i in range(1, len(ts)) if ts[i] < ts[i - 1]]
    equal = sum(1 for i in range(1, len(ts)) if ts[i] == ts[i - 1])

    return pd.Series({
        "packets": len(ts),
        "backward": len(back),
        "equal": equal,
        "max_backward_us": float(min(back) * 1_000_000) if back else 0.0,
    })


df = pd.read_csv(CAPTURE_META_CSV)

# Robuster als "== False": greift auch, wenn pandas die Spalte als Text einliest.
mask = df["strict_time_order"].astype(str).str.strip().str.lower().eq("false")
filtered_df = df[mask].reset_index(drop=True)
print(f"{len(filtered_df)} Dateien mit strict_time_order = False\n")

# apply auf eine Funktion, die eine Series zurückgibt -> ergibt direkt einen DataFrame
checks = filtered_df["source_file"].apply(lambda rel: check_time_order(DATASET_ROOT / rel))
report = pd.concat(
    [filtered_df[["condition", "run", "channel"]], checks], axis=1
).astype({"packets": int, "backward": int, "equal": int})

print(report.to_string(index=False))

times = df[["condition", "run", "channel", "start_time_local", "end_time_local"]].copy()

# Aus Text echte Zeitstempel machen - sonst scheitert die Subtraktion unten.
# .str.replace fängt ein evtl. noch vorhandenes Dezimalkomma ab.
for col in ("start_time_local", "end_time_local"):
    times[col] = pd.to_datetime(
        times[col].astype(str).str.replace(",", ".", regex=False)
    )

# Je Run eine Zeile, die beiden Kanäle nebeneinander.
wide = times.pivot(index=["condition", "run"], columns="channel",
                   values=["start_time_local", "end_time_local"])

coverage = pd.DataFrame({
    "start_offset_s": (wide[("start_time_local", "ZIGBEE")]
                       - wide[("start_time_local", "ETH0")]).dt.total_seconds(),
    "end_offset_s":   (wide[("end_time_local", "ZIGBEE")]
                       - wide[("end_time_local", "ETH0")]).dt.total_seconds(),
}).reset_index()

coverage["zigbee_endet_frueher"] = coverage["end_offset_s"] < 0

print(coverage.describe().loc[["min", "max"]].to_string())
print(f"\nZigbee endet früher in {coverage['zigbee_endet_frueher'].sum()} "
      f"von {len(coverage)} Runs")
print(coverage[coverage["zigbee_endet_frueher"]].to_string(index=False))