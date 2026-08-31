# Analyse E-W-D run02

## Ergebnis

**E-W-D run02 ist gültig und für die weitere Auswertung nutzbar.**

## Ground Truth

- 5 × `Fenster_Auf`
- 5 × `Fenster_Zu`
- 7 × `Erschuetterung_An`
- 7 × `Erschuetterung_Aus`
- Insgesamt **24 semantische API-Events**

## Zigbee

- 1152 Frames insgesamt
- Fensterkontakt: `0x748c`
- 25 rohe 52-B-Frames
- Davon **1 Retransmission**
- Nach Dedup: **24 eindeutige Eventanker**
- 24 API-Events ↔ 24 eindeutige Zigbee-Anker

Die Retransmission besteht aus zwei identischen Frames mit derselben Sequence Number im Abstand von ca. **11,9 ms**.

## Ethernet / Local API

- 3217 Ethernet-Pakete
- 1814 Pakete auf TCP/8444

Direkte Event-Signaturen bleiben identisch:

```text
kein Event:          597 -> 159
Fenster_Auf:         597 -> 376
Fenster_Zu:          597 -> 378
Erschuetterung_An:   597 -> 432
Erschuetterung_Aus:  597 -> 426
```

Die fünf Fenster-Auf-/Zu- und sieben Vibration-An-/Aus-Signaturen stimmen mit der API-Ground-Truth überein.

## Capture / QC

- Alle 5 Trials vollständig enthalten
- Variable Inter-Trial-Gaps vollständig protokolliert
- `window_trial_qc`: `OK`
- Gesamt-QC: `OK`
- Zigbee-Nachlauf nach letztem Close: ca. **353 s**

## Schlussfolgerung

Nach Retransmission-Dedup ist der Run vollständig konsistent. Die bekannten Eventsignaturen sind auch bei Config D stabil vorhanden.
