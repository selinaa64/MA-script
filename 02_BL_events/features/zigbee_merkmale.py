#!/usr/bin/env python3
"""Zigbee-Merkmalsberechnung - die EINE kanonische Implementierung.

Vorher existierte dieselbe Berechnung dreimal (build_features.py,
models/anker_validierung.py, models/online_klassifikator.py). Drei Kopien
liefern bei fester Saat unterschiedliche Zahlen, sobald Spaltenreihenfolge
oder eine Kopie abweicht - genau das hat die 0,929/0,934-Differenz zwischen
Anker-Experiment und train_eval.py erzeugt (Audit P1-6/P0-3).

Ab jetzt importieren alle Stufen von hier:

    from features.zigbee_merkmale import feat_zigbee, A_ZB_SPALTEN

Jedes Paket (dict) braucht nur die Metadaten-Spalten
    frame_time_epoch, frame_len, wpan_src16, wpan_frame_type, zbee_sec_counter
- kein Schluessel, kein entschluesselter Inhalt.

A_ZB_SPALTEN ist die verbindliche Spaltenliste des Feature-Sets A-ZB in
kanonischer Reihenfolge (Einfuegereihenfolge von feat_zigbee, ohne die
konstante Spalte zbREL_n_sender). Modelle werden auf dieser Reihenfolge
trainiert und angewendet.
"""

from __future__ import annotations

import collections
import statistics

# Abstand, ab dem zwei Pakete zu verschiedenen Bloecken gehoeren.
# 2 s liegt deutlich unter dem kuerzesten Hintergrundtakt (7,50 s Polling)
# und deutlich ueber der Dauer eines Bursts.
BURST_GAP_S = 2.0

# Rahmenlaenge der Sensormeldung auf dem Zigbee-Kanal.
#
# ACHTUNG, K56: dieser Wert ist KEINE reine Ereignissignatur. Der Knoten mit
# Kontakt- und Erschuetterungsdienst sendet alle 7201,35 s +- 0,02 s einen
# 52-B-Statusbericht, in 24 h also zwoelfmal ohne jedes Ereignis. Die kurzen
# Baselines (je 14,8 min) konnten das nicht finden. Fuer die Merkmalsbildung
# ist das unkritisch - die Spalten zaehlen, was da ist - aber eine
# Detektionsregel auf dieser Laenge hat 12 Fehlalarme pro Tag.
EVENT_FRAME_LEN = 52

# Laengen, die als eigene Spalte gezaehlt werden.
ZIGBEE_LENGTHS = (43, 45, 49, 52)


def stats(values: list[float]) -> tuple[float, float, float, float]:
    """Mittel, Median, Maximum, Standardabweichung. Leere Liste -> Nullen."""
    if not values:
        return (0.0, 0.0, 0.0, 0.0)
    return (
        sum(values) / len(values),
        statistics.median(values),
        max(values),
        statistics.pstdev(values) if len(values) > 1 else 0.0,
    )


def bursts(timestamps: list[float]) -> tuple[list[int], list[float]]:
    """Blockgroessen und Blockabstaende bei Luecke > BURST_GAP_S."""
    if not timestamps:
        return [], []
    groups, current = [], [timestamps[0]]
    for a, b in zip(timestamps, timestamps[1:]):
        if b - a > BURST_GAP_S:
            groups.append(current)
            current = [b]
        else:
            current.append(b)
    groups.append(current)
    starts = [g[0] for g in groups]
    gaps = [b - a for a, b in zip(starts, starts[1:])]
    return [len(g) for g in groups], gaps


def feat_common(prefix: str, packets: list[dict], duration: float) -> dict:
    """Volumen, Paketgroesse, Zwischenankunftszeit, Bloecke. Beide Kanaele."""
    f: dict[str, float] = {}
    ts = [float(r["frame_time_epoch"]) for r in packets]
    lengths = [int(r["frame_len"]) for r in packets]
    n = len(packets)

    f[prefix + "n"] = n
    f[prefix + "bytes"] = sum(lengths)
    f[prefix + "rate"] = n / duration
    f[prefix + "byterate"] = sum(lengths) / duration
    f[prefix + "len_mean"] = (sum(lengths) / n) if n else 0.0
    f[prefix + "len_max"] = max(lengths) if lengths else 0

    iat = [b - a for a, b in zip(ts, ts[1:])]
    mean, median, maximum, stdev = stats(iat)
    f[prefix + "iat_mean"] = mean
    f[prefix + "iat_med"] = median
    f[prefix + "iat_max"] = maximum
    f[prefix + "iat_std"] = stdev

    sizes, gaps = bursts(ts)
    f[prefix + "burst_n"] = len(sizes)
    f[prefix + "burst_size_mean"] = (sum(sizes) / len(sizes)) if sizes else 0.0
    f[prefix + "burst_size_max"] = max(sizes) if sizes else 0
    f[prefix + "burst_gap_min"] = min(gaps) if gaps else 0.0
    f[prefix + "burst_gap_max"] = max(gaps) if gaps else 0.0
    return f


def feat_zigbee(packets: list[dict], duration: float) -> dict:
    """Alle Zigbee-Merkmale eines Fensters, inkl. der konstanten Spalte
    zbREL_n_sender (die Feature-Sets schliessen sie aus, siehe A_ZB_SPALTEN)."""
    f = feat_common("zb_", packets, duration)

    # --- Senderstruktur, adressunabhaengig -------------------------------
    senders = collections.Counter(r["wpan_src16"] for r in packets if r["wpan_src16"])
    f["zbREL_n_sender"] = len(senders)
    f["zbREL_top_sender_n"] = senders.most_common(1)[0][1] if senders else 0

    # "Der Knoten, der den Ereignisframe geschickt hat" statt einer festen
    # Kurzadresse. zbREL_evsrc_iat_med misst dessen Paketabstand IM FENSTER.
    # Achtung Interpretation (Audit P1-1): in Ereignisfenstern dominiert die
    # Fast-Poll-Phase nach dem Ereignis - der Median liegt dann bei ~0,5 s
    # (motion ~0,46 s, Kontakt ~0,50 s), NICHT bei den Basis-Pollraten
    # 7,50/15,02 s. Beides ist Firmwareverhalten und damit auf ein
    # baugleiches Geraet uebertragbar; die Basisraten sind eine eigene,
    # getrennt gemessene Systeminvariante.
    event_src = next(
        (r["wpan_src16"] for r in packets if int(r["frame_len"]) == EVENT_FRAME_LEN),
        None,
    )
    src_packets = [r for r in packets if r["wpan_src16"] == event_src] if event_src else []
    f["zbREL_evsrc_n"] = len(src_packets)
    f["zbREL_evsrc_share"] = len(src_packets) / max(len(packets), 1)
    src_ts = sorted(float(r["frame_time_epoch"]) for r in src_packets)
    src_iat = [b - a for a, b in zip(src_ts, src_ts[1:])]
    f["zbREL_evsrc_iat_med"] = statistics.median(src_iat) if src_iat else -1.0
    f["zbREL_evsrc_iat_max"] = max(src_iat) if src_iat else -1.0

    # --- Rahmentypen ------------------------------------------------------
    types = collections.Counter(r["wpan_frame_type"] for r in packets if r["wpan_frame_type"])
    n = max(len(packets), 1)
    f["zb_share_ack"] = types.get("0x0002", 0) / n
    f["zb_share_cmd"] = types.get("0x0003", 0) / n
    f["zb_share_data"] = types.get("0x0001", 0) / n
    f["zb_sec_frames"] = sum(1 for r in packets if r["zbee_sec_counter"])

    # --- Laengenhistogramm ------------------------------------------------
    lengths = collections.Counter(int(r["frame_len"]) for r in packets)
    for length in ZIGBEE_LENGTHS:
        f[f"zbLEN_len{length}"] = lengths.get(length, 0)

    # --- Ereignisrelative Zeitstruktur ------------------------------------
    # Traegt die Klassifikation. zbEV_d1-Mediane je Klasse sind die
    # Zeitkonstanten der Geraete:
    #   window_open 1,73 s | window_close 4,65 s | motion 3,82 s | shock 30,01 s
    event_ts = sorted(
        float(r["frame_time_epoch"]) for r in packets
        if int(r["frame_len"]) == EVENT_FRAME_LEN
    )
    t0 = min((float(r["frame_time_epoch"]) for r in packets), default=0.0)
    rel = [t - t0 for t in event_ts]
    f["zbEV_n"] = len(rel)
    for i in range(3):
        f[f"zbEV_t{i + 1}"] = rel[i] if len(rel) > i else -1.0
    deltas = [b - a for a, b in zip(rel, rel[1:])]
    for i in range(2):
        f[f"zbEV_d{i + 1}"] = deltas[i] if len(deltas) > i else -1.0
    f["zbEV_d_min"] = min(deltas) if deltas else -1.0
    f["zbEV_d_max"] = max(deltas) if deltas else -1.0
    # Bewegungsmelderpaar 3,78-3,89 s und induzierte Erschuetterung 1,25-3,25 s
    f["zbEV_paar_1_5s"] = sum(1 for d in deltas if 1.0 <= d <= 5.0)
    # Rueckstellung des Erschuetterungssensors, Haltezeit 30,0 s
    f["zbEV_restore_30s"] = sum(1 for d in deltas if 28.0 <= d <= 36.0)
    return f


# Verbindliche Spaltenliste des Feature-Sets A-ZB, in kanonischer Reihenfolge
# (= Einfuegereihenfolge von feat_zigbee). zbREL_n_sender ist ausgeschlossen:
# ueber alle Fenster konstant 3, keine Information.
A_ZB_SPALTEN: list[str] = [
    c for c in feat_zigbee([], 40.0) if c != "zbREL_n_sender"
]


def merkmalsvektor(packets: list[dict], duration: float,
                   spalten: list[str]) -> list[float]:
    """Merkmale rechnen und in der geforderten Spaltenreihenfolge ausgeben.

    Wirft einen Fehler, wenn eine geforderte Spalte nicht berechnet wird -
    ein stilles Auffuellen mit 0,0 (frueher `.get(c, 0.0)`) haette ein
    Schema-Auseinanderlaufen zwischen Training und Online-Anwendung
    unbemerkt gelassen.
    """
    f = feat_zigbee(packets, duration)
    fehlend = [c for c in spalten if c not in f]
    if fehlend:
        raise KeyError(
            "Merkmalsschema stimmt nicht mit dem Modell ueberein, "
            f"fehlende Spalten: {fehlend}")
    return [float(f[c]) for c in spalten]
