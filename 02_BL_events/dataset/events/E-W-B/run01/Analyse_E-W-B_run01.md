# Analyse E-W-B run01

## Ergebnis

**E-W-B run01 ist gültig und für die weitere Auswertung nutzbar.**

## Ground Truth

- 5 × `Fenster_Auf`
- 5 × `Fenster_Zu`
- 6 × `Erschuetterung_An`
- 6 × `Erschuetterung_Aus`
- Insgesamt **22 semantische API-Events**
- Keine zusätzlichen Fensterereignisse

## Zigbee

- 988 Frames insgesamt
- Fensterkontakt: `0x748c`
- **22 × 52-B-Frames**
- Keine identischen 52-B-Retransmissions
- 22 API-Events ↔ 22 52-B-Eventanker

Die Eventsequenz hängt von der Fenster-Hold-Time ab. Kurze Trials erzeugen typischerweise 4 Events; beim 40-s-Trial treten zusätzlich Vibration-Restore und erneute Vibration beim Schließen auf.

## Ethernet / Local API

- 2448 Ethernet-Pakete
- 1553 Pakete auf TCP/8444
- Local API / Long Poll vollständig vorhanden

Direkte 8444-Signaturen:

```text
kein Event:          597 -> 159
Fenster_Auf:         597 -> 376
Fenster_Zu:          597 -> 378
Erschuetterung_An:   597 -> 432
Erschuetterung_Aus:  597 -> 426
```

Die Anzahl der Signaturen stimmt mit den API-Events überein.

## Capture / QC

- Alle 5 Fenster-Trials vollständig enthalten
- `window_trial_qc`: `OK`
- Gesamt-QC: `OK`
- Zigbee-Nachlauf nach letztem Close: ca. **264 s**

## Schlussfolgerung

Der Run zeigt eine konsistente Zuordnung zwischen semantischen API-Events, 52-B-Zigbee-Ankern und den bekannten 8444-Signaturen. Die direkte ETH-Signatur sollte weiterhin separat als Signature-Baseline behandelt werden.
