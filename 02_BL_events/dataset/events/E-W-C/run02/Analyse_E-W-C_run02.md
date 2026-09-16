# Analyse E-W-C run02

Fensterlauf, Config C (App offen, kein API-Client), zweiter Ablationsrun. Aufnahme 16.09.2026, 13:06–13:24 UTC.

## Ergebnis

Sauberer, vollständiger Lauf. Alle fünf Fensterzyklen erfasst, kein Frameverlust, kein Abbruch. **Bestätigt nebenbei den LED-Befund:** die App war während des Runs offen (orange Cloud-LED), und der SHC lief trotzdem stabil durch — das App-offen-Blinken ist harmlos und genau der Config-C-Zustand. Nichts Unerwartetes. **Damit ist die A/C-Serie jetzt wirklich komplett.**

## Aufnahme

| | Zigbee | eth0 |
|---|---|---|
| Frames/Pakete | 1178 | 1700 |
| erstes Paket | 13:06:26 | 13:06:26 |
| letztes Paket | 13:24:32 | 13:24:29 |
| Dauer | ~1086 s | ~1083 s |
| `capture_end`-Label | 13:24:35 | |

Letztes Paket ~3 s vor `capture_end` — normaler Nachlauf, **kein vorzeitiges Ende** (anders als E-M-C run02).

## Zigbee

- **Längste Funkstille 7,77 s** — im Normalband (7,49–7,77 s).
- **Fünf Fensterzyklen** (öffnen + schließen), alle von `0x748c`.
- **24 Ereignisframes (52 B)** — wie bei E-W-A run02, mehr als bei Erschütterung/Bewegung, weil jede Fensterbewegung zusätzlich den Erschütterungssensor auf demselben Knoten anstößt.
- **Kein Frameverlust:** voller `0x748c`-Sicherheitszähler 50019 → 50044, **streng monoton, keine Lücke, kein Rückwärtssprung** (26 gesicherte Frames, davon 24 die 52-Byte-Ereignisframes).

## Ethernet

- **Port 8444: 0 Pakete** — korrekt, kein API-Client.
- **1700 Pakete** gegenüber 816 in E-W-A run02 (Config A) — der Unterschied ist der offene App-Verkehr. Config C sauber bestätigt.
- **RST: 1** — dasselbe wie bei E-S-C run02, ein einzelnes RST (kein API-Client-Muster, das viele erzeugen würde). „C ≈ 0, gelegentlich 1".
- **Retransmissions: 14 (0,8 %)** — moderat, anteilig gering bei viel Gesamtverkehr.
- **Längste Stille 9,98 s** — im bekannten eth0-Band.

## Hold- und Gap-Zeiten

Holds gemessen: `121,7 · 6,5 · 16,6 · 29,1 · 41,4 s` — passt zum Plan `120 · 5 · 15 · 28 · 40` (= E-W-D run01). Gaps geplant `150 · 105 · 135 · 90`, gemessen `152,1 · 106,7 · 137,0 · 92,1 s`. Anchor-Deltas aller Trials unter 0,25 s. Kein Nachbarereignis fällt in ein 40-s-Fenster.

## Capture-QC

```
E-W-C,2,1700,1178,24,0,OK,NA,OK
```

Alle fünf `window_trial_qc` und `coverage_status` auf OK. Stimmig.

## Schlussfolgerung

Voll verwendbar — fünf saubere Fensterzyklen in Config C, kein Loss, kein Abbruch, präzise Labels. Für `A-ZB-strikt`, `A-ETH` und `A-BOTH` einsetzbar.

**Damit ist die komplette A/C-Serie abgeschlossen** — alle sechs zweiten A/C-Runs (Fenster, Bewegung, Erschütterung, je A und C) liegen vor:

| Typ | A run02 | C run02 |
|---|---|---|
| Fenster | E-W-A ✓ | E-W-C ✓ |
| Bewegung | E-M-A ✓ | E-M-C ✓ (mit 08:19-Ausfall, Ereignisse aber vollständig) |
| Erschütterung | E-S-A ✓ | E-S-C ✓ |

Die Datenbasis der Angreifer-Sets `A-ETH` und `A-BOTH` ist von 40 auf **80 Ereignisfenster** verdoppelt. Dieser Run bestätigt außerdem, dass der SHC im App-offen-Betrieb stabil läuft — der 08:19-Ausfall bei E-M-C bleibt ein Einzelereignis ohne Wiederholung.

**Nächster Schritt:** Pipeline über die sechs neuen Runs nachziehen und `make_feature_set` + `train_eval` neu laufen lassen, um zu sehen, wie stark die verdoppelte A/C-Basis `A-ETH` und `A-BOTH` hebt.
