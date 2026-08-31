# Analyse E-W-B run03

## Ergebnis

**E-W-B run03 ist gültig und für die weitere Auswertung nutzbar.**

## Ground Truth

- 5 × `Fenster_Auf`
- 5 × `Fenster_Zu`
- 7 × `Erschuetterung_An`
- 7 × `Erschuetterung_Aus`
- Insgesamt **24 semantische API-Events**

## Zigbee

- 1175 Frames insgesamt
- Fensterkontakt: `0x748c`
- **24 × 52-B-Frames**
- Keine identischen 52-B-Retransmissions
- 24 API-Events ↔ 24 Zigbee-Eventanker

Die unterschiedlichen Hold-Zeiten erzeugen erwartungsgemäß unterschiedliche Sequenzen:
- kurze Hold-Zeiten: meist 4 Events
- längere Hold-Zeiten: 6 Events durch Vibration-Restore und erneute Vibration beim Schließen

## Ethernet / Local API

- 2589 Ethernet-Pakete
- 1826 Pakete auf TCP/8444

Direkte 8444-Signaturen:

```text
kein Event:          597 -> 159
Fenster_Auf:         597 -> 376
Fenster_Zu:          597 -> 378
Erschuetterung_An:   597 -> 432
Erschuetterung_Aus:  597 -> 426
```

Die Signaturanzahl stimmt mit der API-Ground-Truth überein.

## Capture / QC

- Alle 5 Trials vollständig enthalten
- Variable Inter-Trial-Gaps vollständig protokolliert
- `window_trial_qc`: `OK`
- Gesamt-QC: `OK`
- Zigbee-Nachlauf nach letztem Close: ca. **315 s**

## Schlussfolgerung

Der Run ist konsistent und bestätigt die bereits beobachteten Zigbee- und ETH-Muster auch bei veränderten Hold-Zeiten und variablen Trial-Abständen.
