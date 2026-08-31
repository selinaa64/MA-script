# Analyse E-W-B run02

## Ergebnis

**E-W-B run02 ist gültig und für die weitere Auswertung nutzbar.**

## Ground Truth

- 5 × `Fenster_Auf`
- 5 × `Fenster_Zu`
- 8 × `Erschuetterung_An`
- 8 × `Erschuetterung_Aus`
- Insgesamt **26 semantische API-Events**

## Zigbee

- 1192 Frames insgesamt
- Fensterkontakt: `0x748c`
- 27 rohe 52-B-Frames
- Davon **1 Retransmission**
- Nach Dedup: **26 eindeutige 52-B-Eventanker**
- 26 API-Events ↔ 26 eindeutige Zigbee-Anker

Retransmission:

```text
2 identische 52-B-Frames
gleiche Sequence Number
Abstand: ca. 2,84 ms
```

Die Hold-Time beeinflusst die Eventreihenfolge deutlich. Der 28-s-Trial liegt nahe der Vibration-Restore-Grenze und erzeugt 6 semantische Events.

## Ethernet / Local API

- 2634 Ethernet-Pakete
- 1860 Pakete auf TCP/8444

Direkte 8444-Signaturen:

```text
kein Event:          597 -> 159
Fenster_Auf:         597 -> 376
Fenster_Zu:          597 -> 378
Erschuetterung_An:   597 -> 432
Erschuetterung_Aus:  597 -> 426
```

Die Event-Signaturen stimmen vollständig mit der API-Ground-Truth überein.

## Capture / QC

- Alle 5 Trials vollständig enthalten
- `window_trial_qc`: `OK`
- Gesamt-QC: `OK`
- Zigbee-Nachlauf nach letztem Close: ca. **323 s**

## Schlussfolgerung

Der Run bestätigt sehr sauber die 1:1-Zuordnung nach Retransmission-Dedup. Die Hold-Time darf nicht als Klassenmerkmal verwendet werden, da sie die natürliche Reihenfolge der Vibration-Events beeinflusst.
