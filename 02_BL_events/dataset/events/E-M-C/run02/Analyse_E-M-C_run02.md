# Analyse E-M-C run02

Bewegungslauf, Config C (App offen, kein API-Client), zweiter Ablationsrun. Aufnahme 16.09.2026, 08:00–08:26 UTC.

> **Korrektur 16.09.2026:** Eine frühere Fassung dieser Analyse meldete einen „SHC-Ausfall um 08:19". Das war falsch — die pcap-Datei war beim ersten Prüfen noch nicht fertig zu OneDrive synchronisiert (nur 1030 statt 1296 Zigbee-Frames hochgeladen), sodass der noch fehlende Rest wie eine 7-minütige Funkstille aussah. Die vollständige Datei zeigt keinen Ausfall. Es gab **keinen** SHC-Ausfall. Lehre: Dateien erst analysieren, wenn die OneDrive-Synchronisation abgeschlossen ist (Dateigröße stabil).

## Ergebnis

Sauberer, vollständiger Lauf. Alle fünf Bewegungsereignisse als saubere Paare, Zigbee ohne Frameverlust, Aufnahme läuft die volle Dauer bis 08:26 durch. Nichts Unerwartetes.

## Aufnahme

| | Zigbee | eth0 |
|---|---|---|
| Frames/Pakete | 1296 | 2044 |
| erstes Paket | 08:00:55 | 08:00:55 |
| letztes Paket | 08:26:01 | 08:25:55 |
| Dauer | ~1506 s | ~1501 s |
| `capture_end`-Label | 08:26:06 | |

Letztes Paket ~5 s vor `capture_end` — normaler Nachlauf. ~25 min entsprechen der Motion-Mindestdauer (MIN_DURATION 1510 s) im Skript.

## Zigbee

- **Längste Funkstille 7,77 s** — im Normalband (7,49–7,77 s), kein Ausfall.
- **Fünf Bewegungsereignisse**, alle von `0x7995`, als saubere Paare. Paarabstände: 3,89 · 3,83 · 3,80 · 3,84 · 3,89 s — alle im bekannten Band (3,78–3,89 s).
- **10 Ereignisframes, Sicherheitszähler lückenlos monoton** (128362 → 128405), keine Retransmission.
- Abstände zwischen den Ereignissen: 219,6 · 250,9 · 280,6 · 231,6 s — passt zum Plan `220 · 250 · 280 · 230` (= E-M-D run02).

## Ethernet

- **Port 8444: 0 Pakete** — korrekt, kein API-Client.
- **2044 Pakete** gegenüber 1142 in E-M-A run02 (Config A) — der Unterschied ist der offene App-Verkehr, wie für Config C erwartet.
- **RST: 0** — passt zu Config C.
- **Retransmissions: 32 (1,6 %)** — wie bei den anderen September-Runs leicht erhöht (WAN/Cloud-Rauschen), betrifft nur die Controller-Cloud-Strecke, nicht den Sensorverkehr.
- **Längste Stille 9,98 s** — im bekannten eth0-Band.

## Hold- und Gap-Zeiten

Geplant `220 · 250 · 280 · 230` (= E-M-D run02). Gemessen (Label zu Label): `223,8 · 253,4 · 285,5 · 235,2 s`. Abweichungen 3–6 s durch manuelle Auslösung. Kein Nachbarereignis fällt in ein 40-s-Fenster.

## Capture-QC

Fünf Ereignisse × 2 Frames = 10 Ereignisframes, exakt. Kein qc.csv im Ordner (nur labels.csv + gap_plan.csv), Werte aus den pcaps abgeleitet.

## Schlussfolgerung

Voll verwendbar — fünf saubere Bewegungspaare in Config C, kein Frameverlust, kein Abbruch. Für `A-ZB-strikt`, `A-ETH` und `A-BOTH` einsetzbar. Zusammen mit E-M-A run02 ist damit das A/C-Paar für Bewegung vollständig, und der SHC lief über den gesamten Vormittag stabil — den vermeintlichen 08:19-Ausfall gab es nicht.
