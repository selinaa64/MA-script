# Analyse B-LONG-A run01

Langzeit-Baseline, Config A (App zu, API-Client aus), 12 h. Aufnahme 16.09.2026 17:35 – 17.09.2026 05:35 UTC.

## Ergebnis

Sauberer, vollständiger 12-h-Lauf. Config A durch `api8444 = 0` bestätigt. Die zweite Langzeit-Baseline schließt den Ein-Config-Confounder von B-LONG run01 (Config B) und liefert Config-A-Normalverkehr für die IDS-Fehlalarmmessung. Nichts Unerwartetes; alle Invarianten wie erwartet, ein neuer (kleiner) Höchstwert bei der Funkstille.

## Aufnahme

| | Zigbee | eth0 |
|---|---|---|
| Frames/Pakete | 27 848 | 35 658 |
| erstes Paket | 17:35:39 | 17:35:37 |
| letztes Paket | 05:35:35 | 05:35:32 |
| Dauer | 12,00 h | 12,00 h |
| `capture_end`-Label | 05:35:43 | |

Letztes Paket wenige Sekunden vor `capture_end` — **vollständig, kein Teilsync-Problem** (die Datei war bei der Analyse fertig synchronisiert). **[gemessen]**

## Zigbee

- **Pollrate `0x748c` = 7,502 s**, **`0x7995` = 15,017 s** **[gemessen]** — exakt die bekannten Invarianten, bestätigt die Config-Unabhängigkeit auch über 12 h Config A.
- **Längste Funkstille 9,88 s** **[gemessen]** — knapp über dem bisherigen Maximum (9,58 s, E-S-B run02), aber weiterhin < 10 s. Der Watchdog-Schwellwert von 30 s behält damit deutlichen Abstand (Faktor > 3).
- **6 × 52-Byte-Frames**, alle von `0x748c`, Abstände **7201,3–7201,4 s (≈ 2 h)** **[gemessen]** — der bekannte 2-h-Statustakt (K56), jetzt auch in Config A bestätigt. In 12 h genau 6 Vorkommen (12 h / 2 h), ohne Ereignis.

## Ethernet

- **Port 8444: 0 Pakete** **[gemessen]** — korrekt, kein API-Client → Config A bestätigt.
- **Byterate ≈ 100,5 B/s** **[gemessen]** — im Config-A-Band (76–113 B/s).
- **RST: 7** über 12 h **[gemessen]** — ~0,6/h, gelegentliche Cloud-Verbindungsabbrüche; nicht das B/D-Muster (1–11 pro 15-min-Run). Unauffällig für Config A.

## Verwendung

- **Betreiber/IDS:** zweite Langzeit-Normalquelle → verbessert die Fehlalarm-Auflösung und ergänzt Config-A-Normalverkehr (löst den Ein-Config-Confounder von B-LONG).
- **Angreifer:** zusätzliche `none`-Quelle in Config A (bisher stammte `none` überwiegend aus Config B).

## Schlussfolgerung

Verwendbar und wie geplant. Bestätigt in Config A: Pollraten, 2-h-Heartbeat, Config-A-Byteband. Der neue Funkstille-Höchstwert (9,88 s) ist zu vermerken, ändert aber nichts an der 30-s-Watchdog-Schwelle. Die Pipeline muss neu laufen, damit B-LONG-A in die Merkmals- und IDS-Auswertung eingeht.
