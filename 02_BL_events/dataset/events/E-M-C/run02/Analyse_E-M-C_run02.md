# Analyse E-M-C run02

Bewegungslauf, Config C (App offen, kein API-Client), zweiter Ablationsrun. Aufnahme 16.09.2026, 08:00–08:19 UTC.

## Ergebnis

Alle fünf Bewegungsereignisse sind vollständig und sauber erfasst — der Run ist für den Datensatz verwendbar. **Aber es ist etwas Unerwartetes passiert:** rund 44 Sekunden nach dem letzten Ereignis, um 08:19:07, ist das gesamte Netz auf beiden Kanälen gleichzeitig verstummt und bis zum Aufnahmeende (08:26) still geblieben — sieben Minuten Funkstille auf Zigbee **und** eth0. Das ist kein Aufnahmefehler: die Capture-Prozesse liefen die volle geplante Dauer durch. Es bedeutet, dass **der SHC selbst um 08:19 offline gegangen ist** — mit hoher Wahrscheinlichkeit der Neustart/Firmware-Vorgang, den du als orange blinkende Cloud-LED gesehen hast.

## Aufnahme

| | Zigbee | eth0 |
|---|---|---|
| Frames/Pakete | 1030 | 1526 |
| erstes Paket | 08:00:55 | 08:00:55 |
| letztes Paket | **08:19:07** | **08:19:05** |
| Dauer bis letztes Paket | 1092,8 s | 1090,1 s |
| geplante Capture-Dauer (Skript) | 1510 s → Ende ~08:26 | |
| `capture_end`-Label | 08:26:06 | |

Die Diskrepanz ist der Kern: Das Skript hat wie vorgesehen 1510 s aufgezeichnet (MIN_DURATION Motion), aber ab 08:19:07 kam auf keinem Kanal mehr ein Paket. Die letzten ~7 Minuten der Aufnahme sind leer.

## Zigbee

- **Pollrate `0x748c` = 7,50 s** — exakt die Invariante. Bis 08:19:04 läuft der Poll völlig normal (letzter Poll mit IAT 7,50 s).
- **Fünf Bewegungsereignisse**, alle von `0x7995`, als saubere Paare. Paarabstände: 3,89 · 3,83 · 3,80 · 3,84 · 3,89 s — alle im bekannten Band (3,78–3,89 s).
- **10 Ereignisframes mit lückenlos monotonem Sicherheitszähler** (128362 → 128405), keine Retransmission, kein Zusatzframe.
- Label → erstes Ereignisframe: −0,53 / −0,77 / +0,54 / −0,53 / −0,29 s — durchweg unter einer Sekunde, sehr präzise.

### Das unerwartete Ende

Die letzten Frames vor der Stille:

```
08:19:04.98  0x748c  10 B   (Poll, IAT 7,50 s — normal)
08:19:06.63  0x0000  45 B
08:19:06.98  0x0000  49 B
08:19:07.25  0x0000  49 B
08:19:07.55  0x0000  49 B
08:19:07.91  0x0000  49 B   <- letztes Paket, dann Stille
```

Der Koordinator `0x0000` sendet zum Schluss vier 49-Byte-Frames in schneller Folge (0,27–0,36 s Abstand) — ein untypischer Burst, der so im laufenden Betrieb nicht vorkommt. Danach nichts mehr. Ein Poll von `0x748c` müsste spätestens 7,5 s später kommen (≈ 08:19:12), bleibt aber aus. Die längste je gemessene Zigbee-Stille im Normalbetrieb ist 9,58 s — sieben Minuten sind physikalisch nur erklärbar, wenn **der Koordinator selbst aufgehört hat zu senden**, also der SHC offline ging.

## Ethernet

- **Port 8444: 0 Pakete** — korrekt, kein API-Client.
- **RST: 0** — passt zu Config C.
- Bis 08:19:05 normaler Cloud-Verkehr (Controller `192.168.4.25` ↔ Bosch-Cloud `139.15.9.199`), dann ebenfalls Stille. Der gleichzeitige Abbruch auf beiden Kanälen bestätigt: nicht der Sniffer, nicht das lokale Netz, sondern der SHC ist weg.

## Hold- und Gap-Zeiten

Geplant `220 · 250 · 280 · 230` (= E-M-D run02). Gemessen (Label zu Label): `223,8 · 253,4 · 285,5 · 235,2 s`. Abweichungen 3–6 s durch manuelle Auslösung. Kein Nachbarereignis fällt in ein 40-s-Fenster.

## Capture-QC

```
E-M-C,2,1526,1030,10,0  (eth_pkts, zigbee_frames, 52B-Anker, api8444)
```

Fünf Ereignisse × 2 Frames = 10, exakt. Kein qc.csv/motion_trial_qc.csv im Ordner (nur labels.csv + gap_plan.csv), daher aus den pcaps abgeleitet.

**Post-Roll des letzten Ereignisses:** letztes Ereignis 08:18:23, Netz aktiv bis 08:19:07 → rund 44 s sauberer Nachlauf. Das reicht für Bewegung (keine lange Rückstellung wie bei Erschütterung), die geplanten 60 s wurden aber nicht voll erreicht, weil der SHC vorher wegfiel.

## Schlussfolgerung

**Der Run ist verwendbar.** Alle fünf Bewegungspaare sind vollständig, präzise gelabelt und liegen vor dem Ausfall. Für `A-ZB-strikt`, `A-ETH` und `A-BOTH` einsetzbar. Die leeren letzten sieben Minuten kosten nur Negativ-/Freifenster, und die kommen ohnehin überwiegend aus der Langzeitbaseline.

**Das Unerwartete — und Wichtige — ist der SHC-Ausfall um 08:19:07.** Er fällt zeitlich mit deiner orange blinkenden Cloud-LED zusammen und ist damit sehr wahrscheinlich ein Neustart oder Firmware-Update. Zwei Konsequenzen:

1. **Firmware-Version prüfen, bevor du weiteraufnimmst.** Wenn der SHC ein Update eingespielt hat, können sich die Konstanten ändern, auf denen dein ganzer Ansatz beruht — Pollraten (7,49 / 15,01 s), Long-Poll-Takt (31,31 s), App-Takt (20,14 s), das 52-Byte-Signaturverhalten. Runs vor und nach einem Firmware-Wechsel sind nicht ohne Weiteres vergleichbar.

2. **Nach dem Wiederhochfahren einen kurzen Baseline-Run machen** und die Takte gegen die bekannten Werte halten. Stimmen sie, kannst du die A/C-Serie unbesorgt fortsetzen und E-M-C run02 behalten. Weichen sie ab, markiert dieser Ausfall die Grenze zwischen zwei Firmware-Ständen, und das gehört als Vermerk in die Arbeit.

Nichts an E-M-C run02 selbst ist zu wiederholen — die Ereignisse sind sauber. Es ist der **Zeitpunkt** des Ausfalls, der beobachtet werden muss: Er sagt dir, dass rund um 08:19 am SHC etwas passiert ist.
