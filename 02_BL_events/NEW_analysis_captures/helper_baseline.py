import pandas as pd
import glob
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
PIPELINE = BASE / "pipeline_output"

ev = pd.read_csv(
    PIPELINE / "prepared" / "ground_truth" / "eval_events.csv"
)

ev = ev[ev.in_valid_window & (ev.reference_source == "api")]

out = []

for (c, r), g in ev.groupby(["condition", "run"]):

    e = pd.read_csv(
        glob.glob(str(PIPELINE / "prepared" / "eth" / c / r / "*.csv"))[0],
        dtype=str
    )

    e["t"] = e.epoch_ns.astype("int64") / 1e9

    x = e[
        (e.ip_src == "192.168.4.25")
        & (e.tcp_srcport == "8444")
        & (e.tls_record_content_type == "23|23|23|23")
    ].copy()

    x["L"] = x.tls_record_length.str.split("|").str[1].astype(int)

    for _, v in g.iterrows():

        t0 = v.event_epoch_ns / 1e9

        k = x[
            (x.t > t0 - 0.5)
            & (x.t <= t0 + 0.1)
        ]

        if len(k):
            L = k.loc[(k.t - t0).abs().idxmin(), "L"]
        else:
            L = None

        out.append((v.event_class, v.event_role, L))


o = pd.DataFrame(
    out,
    columns=["klasse", "rolle", "laenge"]
)

# Fehlende TLS-Treffer explizit anzeigen
o["laenge"] = o["laenge"].fillna("None")

print(pd.crosstab(
    [o.klasse, o.rolle],
    o.laenge
))