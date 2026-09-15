# Analyse E-S-B run04

## Ergebnis

**Ja, der Run hat wie erwartet funktioniert.** QC gesamt `OK`, beide Kanäle vollständig, alle fünf Erschütterungen erfasst, Ground Truth 10 zu 10, keine Retransmissions. Der Ethernet-Kanal ist nahezu deckungsgleich mit `run03`.

Eine Beobachtung, die kein Fehler ist, aber eine Entscheidung verlangt: **in zwei von fünf Trials wurde die Erschütterung nachgerüttelt** (T3 und T5). Über die letzten drei Runs steigt dieser Anteil stetig an — Details unten.

## Aufnahme

- 2026-09-15, 12:05:30 bis 12:15:41 UTC
- Ethernet: 1309 Pakete über 605,5 s, 326 482 Byte, 539,2 Byte/s
- Zigbee: 627 Frames über 604,1 s
- Config B: App geschlossen, lokaler API-Client an
- Nachlauf nach der letzten Erschütterung: 221,6 s (Zigbee), 226,2 s bis `capture_end`

Vergleich mit den beiden anderen aktuellen Erschütterungs-Runs:

| | E-S-B run02 | E-S-B run03 | E-S-B run04 |
|---|---:|---:|---:|
| ETH-Pakete | 1380 | 1305 | 1309 |
| Zigbee-Frames | 600 | 605 | 627 |
| 52-B-Anker | 10 | 10 | 10 |
| Pakete auf 8444 | 856 | 896 | 896 |

Damit stehen für die B-Zelle drei Runs im aktuellen Protokoll zur Verfügung, gleichauf mit `E-W-B`.

## Zigbee

- 627 Frames, 1,04 Frames/s
- Absender: `0x748c` 188, `0x0000` 94, `0x7995` 70
- MAC-Typen: 275 Bestätigungen, 241 Polls, 111 NWK-Frames
- **10 rohe 52-B-Anker**, exakt zwei je Trial
- 0 Retransmissions

| Trial | Auslösung nach Label | Rückstellung nach Auslösung |
|---|---:|---:|
| 1 | +0,990 s | 30,011 s |
| 2 | +1,022 s | 30,011 s |
| 3 | +0,066 s | **33,521 s** |
| 4 | +2,841 s | 30,004 s |
| 5 | −0,102 s | **32,822 s** |

### Die beiden verlängerten Erschütterungsphasen

Die Haltezeit des Sensors beträgt 30,0 s. Eine längere Phase bedeutet, dass während der laufenden Phase erneut ausgelöst wurde — die Meldung bleibt aus, aber der Timer startet neu. Aus den Werten folgt ein zweites Rütteln bei **+3,47 s** (T3) und **+2,77 s** (T5) nach dem ersten.

Das ist technisch unkritisch, aber der Anteil steigt über die Runs:

| Run | Trials mit verlängerter Phase |
|---|---|
| E-S-B run02 | 0 von 5 |
| E-S-B run03 | 1 von 5 |
| **E-S-B run04** | **2 von 5** |

Über alle drei Runs: 12 von 15 Trials liegen bei 30,00–30,02 s, drei zwischen 32,75 und 33,52 s. Das ist keine Streuung, sondern eine Zweiteilung — einmal kurz angeklopft gegenüber zweimal angeklopft.

**Warum das zählt:** die Dauer der Erschütterungsphase ist einer der wenigen stabilen zeitlichen Merkmale des Ereignistyps. Wenn sie in einem Teil der Trials 30 s und im anderen 33 s beträgt, wird aus einem Konstantwert ein bimodales Merkmal — und zwar aus Gründen der Ausführung, nicht des Ereignisses.

Zwei mögliche Umgänge:

1. **Ausführung vereinheitlichen** — bewusst einmal kurz anklopfen und die Hand danach wegnehmen. Dann bleibt die Phase bei 30,0 s.
2. **Bewusst variieren und dokumentieren** — dann ist die Phasendauer explizit Teil der Ereignisvariabilität und darf im Modell nicht als Konstante angenommen werden.

Mischen ist die schlechteste Variante, weil die Variation dann unkontrolliert und ungleich über die Runs verteilt ist. Ich würde Variante 1 nehmen, weil die Erschütterung ohnehin der Ereignistyp mit der geringsten Eigenstruktur ist.

### Versatz zwischen Label und Auslösung

−0,102 s bis +2,841 s, Spanne 2,94 s. Passt zu `run02` (2,90 s) und `run03` (3,14 s). Der leicht negative Wert in Trial 5 ist unauffällig — das Label wird von Hand gesetzt, und bei sofortiger Sensorreaktion kann der Frame knapp davor liegen.

Die Konsequenz bleibt dieselbe wie bei `run03`: **bei E-S-Runs muss das Fenster am Zigbee-Anker ausgerichtet werden, nicht am Label.**

## Ethernet

```text
1289 TCP, davon 524 TLS-Records
   8 DNS, 2 NTP, 10 ARP

622 × ACK
498 × PSH+ACK
 65 × RST
 52 × FIN-ACK
 26 × SYN
 26 × SYN-ACK
  0 Retransmissions
```

Mittlere Paketgröße 249,4 Byte, größtes Paket 1514 Byte.
**896 Pakete (68,4 %) und 273 432 Byte (83,7 %) auf Port 8444.** 24 der 26 SYN gehen an `192.168.4.25:8444`, alle 65 RST kommen vom Raspberry Pi an Port 8444 — dasselbe Verbindungsmuster des lokalen Clients wie in den vorigen Runs.

Gegenstellen: 139.15.9.199 (244), 18.159.29.175 (60), 3.73.110.61 (34), 3.67.219.152 (30), 63.183.45.32 (20), 18.199.196.115 (5), 91.99.137.1 (2).

539,2 Byte/s liegen im B/D-Band von 460–606 Byte/s.

### K35 ein viertes Mal

Port 443, 30-s-Bins: Spitzen bei +30 s (46 Pakete) und +330 s (49 Pakete), Abstand exakt 300 s.

## Long-Poll-Blöcke

21 Blöcke bei 25 Long-Poll-Antworten, davon 15 leer. Blockgrößen 38 (15×), 36 (3×), 74 (2×), 70 (1×) — die großen sind zwei verschmolzene Zyklen.

```text
Abstand vor leerem Block:      31,29 – 31,31 s (9 von 10), einmal 32,73 s
Abstand vor Ereignisblock:     11,36 / 14,06 / 28,64 / 30,00 / 30,00 /
                               30,71 / 30,86 / 31,32 / 31,34 / 33,44 s
```

Das bestätigt K41 und zeigt zugleich dessen Grenze deutlicher als `run03`:

- Die **Meldungen** brechen das Raster klar (11,36 / 14,06 / 28,64 s).
- Die **Rückstellungen** liegen bei 30,0 s und damit 1,3 s neben dem Leerlaufraster von 31,3 s — noch trennbar, aber knapp.
- **Zwei von zehn Ereignisblöcken liegen mit 31,32 und 31,34 s exakt im Leerlaufband** und sind über den Blockabstand allein nicht von einem Leerlaufzyklus zu unterscheiden.

Für RQ1 heißt das: über den IP-Kanal allein bleibt ein Rest an prinzipiell unsichtbaren Ereignissen. Diese Obergrenze ist jetzt an zwei Runs unabhängig belegt (hier 2 von 10, in `E-W-B-GEN/run01` 7 von 16).

## Ground Truth

10 Zigbee-Anker, 10 nicht-leere Long-Poll-Zustellungen, eindeutig zuordenbar.

```text
Latenz Zigbee -> Zustellung:  min 0,054 s   Median 0,125 s   max 0,624 s
```

Der Maximalwert von 0,624 s liegt über dem der bisherigen Erschütterungs-Runs (max 0,160 s), aber weit unter dem bekannten Ausreißer von 1,314 s aus den Fenster-Runs. Unauffällig.

## Gap-Zeiten

| Gap | geplant | tatsächlich | Abweichung |
|---|---:|---:|---:|
| 1 | 70 s | 72,653 s | +2,65 s |
| 2 | 105 s | 107,642 s | +2,64 s |
| 3 | 60 s | 62,712 s | +2,71 s |
| 4 | 90 s | 92,884 s | +2,88 s |

Alle vier einseitig positiv und in einem Band von nur 0,24 s Breite — der Auslöseversatz ist bei Erschütterungen sehr reproduzierbar. Deckt sich mit `run03` (+2,57 bis +3,07 s).

## Capture / QC

- `qc.csv`: `E-S-B,4,1309,627,10,896,NA,NA,OK` — **Gesamt-QC `OK`**
- `window_trial_qc` und `motion_trial_qc` sind `NA`, korrekt für einen Erschütterungslauf
- Synchronität: Paketspannen 605,5 s (Ethernet) gegen 604,1 s (Zigbee), Differenz 1,40 s bei 15 s Toleranz
- 896 Pakete auf 8444 — korrekt für Config B

## Schlussfolgerung

1. **Der Run ist gültig und verwendbar.** Damit hat die Erschütterungs-B-Zelle drei Runs im aktuellen Protokoll.
2. **Die Ausführung der Erschütterung vereinheitlichen** — einmal kurz anklopfen, Hand weg. Der Anteil nachgerüttelter Trials steigt über die Runs (0 → 1 → 2 von 5) und macht aus der konstanten 30-s-Phase ein bimodales Merkmal.
3. **Trials 3 und 5 vermerken**, aber nicht ausschließen. Sie sind vollständig erfasst.
4. **K41 ist an einem zweiten Run bestätigt**, inklusive der Grenze: 2 von 10 Ereignisblöcken sind über den Blockabstand nicht vom Leerlauf zu unterscheiden.
5. **K35 gilt auch hier** — das 300-s-Cloud-Raster ist jetzt in vier Runs belegt.
