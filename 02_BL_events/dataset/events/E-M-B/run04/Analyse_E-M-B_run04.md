# Analyse E-M-B run04

## Ergebnis

**E-M-B run04 ist gültig und final nutzbar.**

## Ground Truth

- 5 geplante Motion-Trials
- 5 nicht-leere Local-API-Events
- Alle 5 API-Events: `LatestMotion`
- Keine zusätzlichen Motion-Events zwischen den Trials

## Gap-Plan

| Gap | geplant | Label→Label tatsächlich | tatsächlicher Sensorabstand |
|---|---:|---:|---:|
| 1 | 270 s | 271,768 s | 275,050 s |
| 2 | 225 s | 228,609 s | 225,252 s |
| 3 | 245 s | 249,112 s | 249,830 s |
| 4 | 290 s | 295,609 s | 293,630 s |

- Variabler Gap-Plan wurde korrekt umgesetzt
- Alle realen Sensorabstände liegen über dem jeweils geplanten Mindestabstand

## Zigbee

- 1265 Frames insgesamt
- Bewegungsmelder: `0x7995`
- 10 × 52-B-Frames
- 10 × 51-B-Frames
- 23 × 43-B-Frames
- Keine 52-B-Retransmissions des Bewegungsmelders

Typisches Motion-Muster:

```text
52 B
51 B
~0,5 s später:
43 B
43 B

~3,8–4,0 s später:

52 B
51 B
~0,5 s später:
43 B
43 B
```

Die beiden 52-B-Frames liegen relativ zu `LatestMotion`:

| Trial | erster 52 B | zweiter 52 B |
|---|---:|---:|
| 1 | -0,005 s | +3,847 s |
| 2 | +0,040 s | +3,818 s |
| 3 | +0,077 s | +3,954 s |
| 4 | +0,114 s | +3,920 s |
| 5 | +0,165 s | +3,945 s |

Damit bestätigt run04 die mehrteilige Motion-Sequenz aus run01–03.

Zusätzlich trat ein einzelner 52-B-Frame vom Fensterkontakt `0x748c` ohne zugehöriges API-Event auf. `frame.len == 52` allein ist daher kein ausreichendes Eventkriterium.

## Ethernet / Local API

- 3084 Ethernet-Pakete
- 1892 Pakete auf TCP/8444
- 50 vollständige `597 -> X`-Antworten innerhalb des ETH-Captures
- 45 × `597 -> 159` = leerer Long Poll
- 5 × `597 -> 409` = `LatestMotion`

Die 5 Motion-Signaturen stimmen vollständig mit den 5 API-Events überein.

Die `409`-Antwort folgt jeweils ca. **55–58 ms** nach dem `LatestMotion`-Zeitpunkt.

## Capture / QC

- Alle 5 Trials vollständig enthalten
- Keine zusätzlichen Motion-Events
- Zigbee-Capture: ca. 1502,4 s
- ETH-Capture: ca. 1504,0 s
- Differenz der Capturedauern: ca. 1,6 s
- Nachlauf nach letztem Motion-Event: ca. 413–417 s
- QC-Status: `OK`

## Schlussfolgerung

Der Run bestätigt die bisherigen Motion-Befunde auch mit einem zweiten variablen Gap-Plan.

Für die Pipeline gilt weiterhin:

- Nicht jeden 52-B-Frame als eigenes Motion-Event behandeln
- Motion als mehrteilige Zigbee-Sequenz segmentieren
- Direkte ETH-Signatur `597 -> 409` separat als Signature-/Baseline-Merkmal behandeln

Mit run01–04 ist der geplante E-M-B-Hauptdatensatz mit **20 Motion-Trials** vollständig.
