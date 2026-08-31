# Analyse E-M-B run03

## Ergebnis

**E-M-B run03 ist gültig und final nutzbar.**

## Ground Truth

- 5 geplante Motion-Trials
- 5 nicht-leere Local-API-Events
- Alle 5 API-Events: `LatestMotion`
- Keine zusätzlichen Motion-Events zwischen den Trials

## Gap-Plan

| Gap | geplant | Label→Label tatsächlich | tatsächlicher Sensorabstand |
|---|---:|---:|---:|
| 1 | 220 s | 222,473 s | 224,394 s |
| 2 | 250 s | 254,363 s | 258,677 s |
| 3 | 280 s | 286,849 s | 278,730 s |
| 4 | 230 s | 236,969 s | 235,611 s |

- Variabler Gap-Plan wurde korrekt umgesetzt
- Kleine Abweichungen zwischen Label- und API-Zeit sind erwartbar

## Zigbee

- 1239 Frames insgesamt
- Bewegungsmelder: `0x7995`
- 10 × 52-B-Frames
- 10 × 51-B-Frames
- 22 × 43-B-Frames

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
| 1 | -0,012 s | +3,842 s |
| 2 | +0,028 s | +3,880 s |
| 3 | +0,070 s | +3,891 s |
| 4 | +0,112 s | +3,948 s |
| 5 | +0,150 s | +3,975 s |

Damit bestätigt run03 die mehrteilige Motion-Sequenz aus run01/run02.

Zusätzlich trat ein 52-B-Frame vom Fensterkontakt `0x748c` ohne zugehöriges API-Event auf. Damit ist `frame.len == 52` allein kein ausreichendes Eventkriterium.

## Ethernet / Local API

- 2921 Ethernet-Pakete
- 1886 Pakete auf TCP/8444
- 50 vollständige `597 -> X`-Antworten
- 45 × `597 -> 159` = leerer Long Poll
- 5 × `597 -> 409` = `LatestMotion`

Die 5 Motion-Signaturen stimmen vollständig mit den 5 API-Events überein.

## Capture / QC

- Alle 5 Trials vollständig enthalten
- Keine zusätzlichen Motion-Events
- Zigbee-Capture: ca. 1500,3 s
- ETH-Capture: ca. 1506,1 s
- Sync-Differenz: ca. 5,8 s
- Nachlauf nach letztem Motion-Event: ca. 455–458 s
- QC-Status: `OK`

## Schlussfolgerung

Der Run bestätigt, dass die Motion-Sequenz auch bei variierenden Inter-Trial-Abständen stabil bleibt.

Für die Pipeline gilt weiterhin:

- Nicht jeden 52-B-Frame als eigenes Motion-Event behandeln
- Motion als mehrteilige Zigbee-Sequenz segmentieren
- Direkte ETH-Signatur `597 -> 409` separat als Signature-/Baseline-Merkmal behandeln
