# Problem B / A1: Live-Beobachtungen am Raspberry Pi

Hier stehen die Live-Läufe mit dem eingefrorenen A1-Tracker
(`docs/problem_b_freeze.md`). **Keiner dieser Läufe ist eine Evaluation, und
aus keinem wird eine Änderung an Merkmalen, Modell, Schwellen oder Regeln
abgeleitet.** Die Läufe sind keine Entwicklungsdaten.

| Lauf | Art | Umfang |
|---|---|---|
| `live_logs/20261002_091803_funktion` | technischer Funktionstest | n = 11 Handlungen |
| `live_logs/20261004_122733_smoke` | Smoke-Test der Mitschnitt-Kette | 2 Handlungen |
| `live_logs/20261004_132716_close_stress` | **Live-Robustheitsbeobachtung / Stressszenario, n = 16, keine Evaluation** | 4 Segmente |

## Funktionstest, 02.10.2026

1463 Frames, 0 Parserfehler, 28 Kandidaten (20 Roots, 8
`immediate_followup`), Exit-Code 0. 11 von 11 angesagten Handlungen mit der
angesagten Klasse gemeldet (3 Öffnen, 3 Schließen, 3 Erschütterung, 2
Bewegung). 9 Rückstellungen: B0 meldet alle als `shock`, B1_trigger
unterdrückt alle 9. Alle drei Schließen hatten einen zweiten 52-B-Frame; die
bekannte Schwäche wurde nicht berührt.

## Smoke-Test, 04.10.2026

Erster Lauf mit vollständigem Mitschnitt (`zigbee.pcap` über `tee`,
`eth0.pcapng`, Long-Poll-Referenz, Ankunftszeit). 267 Frames in der Aufnahme
und im Tracker, Nachspielen der Aufnahme identisch, 0 Parserfehler.

## Stresslauf, 04.10.2026: Öffnen und Schließen im aktiven Vibrationszustand

**Einordnung: Live-Robustheitsbeobachtung / Stressszenario, n = 16, keine
Evaluation.**

Plan `close_stress`: vier Segmente OPEN, 10 s, CLOSE, 10 s, OPEN, 10 s,
CLOSE; dazwischen 90 s Pause. Technik: 849 Frames, 0 Parserfehler, Nachspielen
der Aufnahme identisch, Exit-Code 0.

Alle vier Segmente verliefen gleich:

| Handlung | zweiter 52-B-Frame | Modell | B0 | B1_trigger |
|---|---|---|---|---|
| 1. OPEN (außerhalb des Vibrationszustands) | ja, induzierte Erschütterung nach rund 2,0 s | `window_open` | Alert | Alert |
| 2. CLOSE (+10 s) | nein | `shock` | Alert | Alert |
| 3. OPEN (+20 s) | nein | `shock` | Alert | Alert |
| 4. CLOSE (+30 s) | nein | `shock` | Alert | Alert |
| Rückstellung, rund 32 s nach der letzten Handlung | nein | `shock` | Alert | unterdrückt |

- Jede der 16 Handlungen erzeugte genau einen A1-Root und einen Alert.
- Außerhalb des Vibrationszustands: 4 von 4 ersten Öffnungen als
  `window_open`.
- Im aktiven Vibrationszustand: 8 Schließen und 4 Öffnen (je Segment Handlung 2 bis 4 = CLOSE, OPEN, CLOSE; korrigiert 25.10.2026, vorher „6 und 6“), alle 12 ohne
  zweiten 52-B-Frame, alle 12 vom A1-Modell als `shock` klassifiziert.
- B1_trigger unterdrückte alle 4 Rückstellungen; B0 meldete sie als `shock`.
- Die Long-Poll-Referenz zeigte für jede Handlung `OPEN` bzw. `CLOSED`.

**Vibrationszustand.** `VIBRATION_DETECTED` kam rund 2,9 s nach dem ersten
Öffnen, `NO_VIBRATION` erst 32,1 bis 32,5 s nach der **letzten** Handlung des
Segments. Die frühere vereinfachte Vorstellung „30 s Sperre ab der ersten
Erschütterung“ ist so nicht haltbar: bei wiederholter Bedienung bleibt bzw.
verlängert sich der Vibrationszustand, ohne dass eine neue sichtbare
Erschütterungsmeldung entsteht. Das passt zum Befund der Ereignisanalyse,
dass die Rückstellung nach einem Schließen während laufender Erschütterung
erst 32,2 bis 32,5 s nach dem Schließen kommt.

`shock_lock_planned` war im Protokoll für die 12 Handlungen 2 bis 4 jedes
Segments gesetzt. Laut Long-Poll-Referenz war der Vibrationszustand bei allen
12 aktiv und bei den 4 ersten Öffnungen nicht.

**Vergleich mit dem Entwicklungssatz.** Offline wurden 16 von 26 Schließen
ohne zweiten 52-B-Frame als `shock` gemeldet. Live waren es 8 von 8
Schließen, und zusätzlich 4 von 4 Öffnen (korrigiert 25.10.2026, vorher „6 von 6“ und „6 von 6“). Dass auch das Öffnen betroffen ist,
war offline kaum sichtbar, weil dort fast jedes Öffnen eine Erschütterung
induzierte (45 von 49).

## Offene Analysefrage (noch nicht bearbeiten)

Vergleich der eingefrorenen 13 A1-Merkmale von OPEN/CLOSE im aktiven
Vibrationszustand gegen eigenständige SHOCK-Fälle. Ziel: prüfen, ob eine
echte Mehrdeutigkeit der A1-Metadaten vorliegt, also ob die Merkmale diese
Fälle überhaupt unterscheiden können.

Nicht durchführen, wenn dafür der Stresslauf in die Entwicklung einfließen
müsste. Der Stresslauf ist Live-Beobachtung und bleibt es; eine solche
Analyse bräuchte entweder nur den Entwicklungssatz oder eine vorher
festgelegte Rolle für neue Aufnahmen.
