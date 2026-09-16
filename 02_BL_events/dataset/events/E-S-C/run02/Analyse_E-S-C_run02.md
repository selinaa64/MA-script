# Analyse E-S-C run02

Erschütterungslauf, Config C (App offen, kein API-Client), zweiter Ablationsrun. Aufnahme 16.09.2026, 12:14–12:24 UTC.

## Ergebnis

Sauberer, vollständiger Lauf. Alle fünf Erschütterungsereignisse mit korrekter 30-s-Rückstellung, Zigbee einwandfrei, kein Abbruch — der SHC läuft stabil (mittags, ~4 h nach dem 08:19-Ausfall). Damit ist das A/C-Quartett für Erschütterung komplett. Eine winzige Abweichung auf eth0 (1 RST), sonst nichts Unerwartetes.

## Aufnahme

| | Zigbee | eth0 |
|---|---|---|
| Frames/Pakete | 628 | 921 |
| erstes Paket | 12:14:29 | 12:14:28 |
| letztes Paket | 12:24:36 | 12:24:36 |
| Dauer | ~607 s | ~608 s |
| `capture_end`-Label | 12:24:41 | |

Letztes Paket ~4,5 s vor `capture_end` — **normaler Nachlauf, kein vorzeitiges Ende.** Beide Kanäle laufen bündig über die volle Dauer.

## Zigbee

- **Längste Funkstille 7,75 s** — im Normalband (7,49–7,77 s), Basispoll unauffällig.
- **Fünf Erschütterungsereignisse**, alle von `0x748c`, jeweils als Paar Auslösung + Rückstellung.
- **10 Ereignisframes, Sicherheitszähler lückenlos monoton** (49976 → 49985), keine Retransmission, kein Zusatzframe.

### Rückstellung: exakt 30,0 s

| Trial | Rückstellungsabstand |
|---|---|
| 1 | 30,004 s |
| 2 | 30,002 s |
| 3 | 30,008 s |
| 4 | 30,013 s |
| 5 | 30,001 s |

Alle fünf exakt auf der Haltezeit von 30,0 s, keine Ausreißer — wie schon bei E-S-A run02 eine sehr saubere Rückstellung.

### Induzierte Erschütterung nach Label

Label → erstes Ereignisframe: +2,98 / +2,64 / +2,45 / +3,27 / +3,08 s. Trial 4 mit 3,27 s knapp über dem Band (1,25–3,25 s), die übrigen innerhalb. Manuelle Auslöseverzögerung, unkritisch.

## Ethernet

- **Port 8444: 0 Pakete** — korrekt, kein API-Client.
- **921 Pakete** gegenüber 448 in E-S-A run02 (Config A) — der Unterschied ist der offene App-Verkehr, wie für Config C erwartet.
- **Längste Stille 9,98 s** — im bekannten eth0-Band.
- **Retransmissions: 7 (0,8 %)** — deutlich niedriger als in den Config-A-September-Runs (2,8–4,0 %); bei mehr Gesamtverkehr fällt das WAN-Rauschen anteilig weniger ins Gewicht.

### Kleine Abweichung: 1 RST

Ein einzelnes RST-Flag. In der bisherigen Auswertung lag Config C bei **exakt 0** RST (K39). Ein einzelnes RST ist vernachlässigbar — es liegt im Bereich von Config A (0–1) und ist mit hoher Wahrscheinlichkeit ein einmaliger Verbindungsabbruch zur Cloud, kein API-Client-Muster (das würde viele RST erzeugen, wie in B/D mit 1–11). Kein Grund zur Sorge, aber vermerkt, weil ich vorher „C = 0" geschrieben hatte — genauer ist jetzt „C ≈ 0, gelegentlich 1".

## Hold- und Gap-Zeiten

Geplant `60 · 80 · 70 · 100` (= E-S-B run02). Gemessen (Label zu Label): `62,5 · 82,3 · 72,0 · 102,1 s`. Abweichungen 2–2,5 s durch manuelle Auslösung. Kein Nachbarereignis fällt in ein 40-s-Fenster.

## Capture-QC

```
E-S-C,2,921,628,10,0,NA,NA,OK
```

Fünf Ereignisse × 2 Frames = 10, exakt. Status OK.

## Schlussfolgerung

Voll verwendbar — fünf saubere Erschütterungspaare in Config C, Rückstellung präzise auf 30,0 s, Zähler lückenlos, kein Abbruch. Für `A-ZB-strikt`, `A-ETH` und `A-BOTH` einsetzbar.

**Mit diesem Run ist das A/C-Quartett für Erschütterung vollständig** (E-S-A run02 + E-S-C run02, beide mit dem E-S-B-run02-Timing 60/80/70/100). Zusammen mit den A/C-Runs für Fenster und Bewegung verdoppelt sich damit die Datenbasis der Angreifer-Sets `A-ETH` und `A-BOTH` von 40 auf 80 Ereignisfenster — der Hebel, der diese beiden Sets bisher gebremst hat.

Der SHC ist mittags stabil, kein Abbruch, Pollrate weiter bei 7,5 s. Der 08:19-Vorfall bleibt ein Einzelereignis vom Vormittag ohne erkennbare Folgen für das Systemverhalten.
