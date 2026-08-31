# Analyse E-M-B run01

## Ergebnis

**E-M-B run01 ist gültig und für das Training nutzbar.**

## Ground Truth

- 5 geplante Motion-Trials
- 5 manuelle `motion`-Labels
- 5 nicht-leere Local-API-Events
- Alle 5 API-Events: `LatestMotion`
- Keine zusätzlichen Motion-Events zwischen den Trials

## Zigbee

- Bewegungsmelder: `0x7995`
- 230 Frames vom Bewegungsmelder
- 9 × 52-B-Frames
- Die 52-B-Heuristik ist bei Motion nicht 1:1 eventsemantisch

Typisches Muster:

```text
52 B
51 B
~0,53 s später:
43 B
43 B

teilweise ~3,8–3,9 s später:

52 B
51 B
~0,53 s später:
43 B
43 B
```

- Der erste 52-B-Frame liegt eng am `LatestMotion`-Zeitpunkt
- Bei Trials 2–5 tritt etwa 3,8–3,9 s später ein zweiter ähnlicher Burst auf
- Trial 1 zeigt den zweiten 52-B-Frame nicht vollständig
- Deshalb gilt für Motion **nicht**: `52 B = ein Motion-Event`

## Ethernet / Local API

- 2825 Ethernet-Pakete
- 1682 Pakete auf TCP/8444
- Local-API-/Long-Poll-Verkehr vorhanden
- 5 Motion-Ereignisse zeigen dieselbe ETH-Signatur:

```text
kein Event:    597 -> 159
LatestMotion:  597 -> 409
```

- Die 5 `409`-Antworten stimmen mit den 5 `LatestMotion`-Events überein

## Capture / QC

- Alle 5 Trials vollständig innerhalb der PCAPs
- Trial-Abstände jeweils >220 s
- Keine zusätzlichen semantischen Motion-Events
- Fensterkontakt nur als Hintergrundgerät sichtbar, ohne Fensterereignisse
- Aufnahme insgesamt gültig

## Relevante Schlussfolgerung für die Pipeline

Motion darf nicht über jeden einzelnen 52-B-Frame als separates Ereignis segmentiert werden.

Ein physisches Motion-Ereignis erzeugt eine **mehrteilige Zigbee-Sequenz**, bei der teilweise nach etwa 3,8–3,9 s ein zweiter ähnlicher Burst folgt. Diese Frames müssen später als zusammengehöriges Ereignis behandelt werden.

Die direkte ETH-Signatur `597 -> 409` ist sehr stark und sollte weiterhin getrennt als Signatur-/Baseline-Merkmal behandelt werden.
