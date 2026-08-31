# Analyse E-M-B run02

## Ergebnis

**E-M-B run02 ist gültig und muss nicht wiederholt werden.**

## Ground Truth

- 5 geplante Motion-Trials
- 5 manuelle `motion`-Labels
- 5 nicht-leere Local-API-Events
- Alle 5 API-Events: `LatestMotion`
- Keine zusätzlichen Motion-Events zwischen den Trials

## Zigbee

- 1246 Frames insgesamt
- Bewegungsmelder: `0x7995`
- 10 × 52-B-Frames vom Bewegungsmelder
- Pro physischem Motion-Event treten zwei ähnliche Zigbee-Bursts auf

Typisches Muster:

```text
52 B
51 B
~0,53 s später:
43 B
43 B

~3,8–4,0 s später:

52 B
51 B
~0,53 s später:
43 B
43 B
```

- Erster 52-B-Frame liegt sehr nahe am `LatestMotion`-Zeitpunkt
- Zweiter 52-B-Frame folgt typischerweise nach ca. 3,9 s
- Deshalb gilt für Motion **nicht**: `52 B = ein Motion-Event`

## Ethernet / Local API

- 2938 Ethernet-Pakete
- 1892 Pakete auf TCP/8444
- Local-API-/Long-Poll-Verkehr vollständig vorhanden
- 5 Motion-Ereignisse zeigen dieselbe ETH-Signatur:

```text
kein Event:    597 -> 159
LatestMotion:  597 -> 409
```

- Die 5 `409`-Antworten stimmen mit den 5 `LatestMotion`-Events überein

## Capture / QC

- Alle 5 Trials vollständig innerhalb der PCAPs
- Keine zusätzlichen Fenster- oder Motion-Events
- Ausreichender Nachlauf nach dem letzten Trial
- ETH- und Zigbee-Capture zeitlich ausreichend synchron
- QC-Status: `OK`

## Relevante Schlussfolgerung für die Pipeline

Motion sollte nicht über einen einzelnen 52-B-Frame segmentiert werden.

Ein physisches Motion-Ereignis erzeugt eine **mehrteilige Zigbee-Sequenz** mit einem zweiten ähnlichen Burst nach etwa 3,9 s. Diese Frames müssen bei der späteren Eventsegmentierung zu einem gemeinsamen Motion-Ereignis zusammengefasst werden.

Die direkte ETH-Signatur `597 -> 409` ist sehr stark und sollte weiterhin getrennt als Signatur-/Baseline-Merkmal behandelt werden.
