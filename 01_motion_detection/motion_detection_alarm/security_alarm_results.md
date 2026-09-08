# Bosch Motion Detector – Security / Alarm Experiment

## 1. Ziel

Untersucht wird, ob die bereits charakterisierte Bewegungs-Sperrphase des Bosch Motion Detectors bestehen bleibt, wenn das Bosch-Alarmsystem **nach einer ersten Bewegung scharfgeschaltet** wird.

Zentrale Frage:

> Kann eine reale Bewegung nach dem Scharfschalten des Alarmsystems unerkannt bleiben, wenn der Bewegungsmelder durch eine unmittelbar vorherige erkannte Bewegung noch in seiner sensorseitigen Sperrphase ist?

---

## 2. Versuchsaufbau

Ausgewertete Session:

```text
security_alarm/20260814_001138/
```

Enthaltene Runs:

- `SA01 R01`: positive Alarmkontrolle
- `SA02 R01`: Lockout-Security-Test
- `SA02 R02`: Wiederholung

Beobachtungsebenen:

1. manuelle Ground-Truth-Labels (`labels.csv`)
2. Zigbee IAS Zone Motion Events
3. Bosch Local API / `LatestMotion`
4. Intrusion Detection System (`SYSTEM_ARMED`, `INTRUSION_DETECTED`)
5. Alarmzustand (`ALARM_ON`)

Die aktive Zigbee-Motion wird wie in der vorherigen Lockout-Charakterisierung über IAS Zone Cluster `0x0500` mit aktivem Status `0x0021` identifiziert. Mehrere eng aufeinanderfolgende Paketdarstellungen desselben Ereignisses werden dedupliziert.

---

## 3. Validierung der positiven Kontrolle – SA01 R01

| Merkmal | Ergebnis |
|---|---:|
| System vor Kontrollbewegung `SYSTEM_ARMED` | Yes |
| Kontrollbewegung in Zigbee erkannt | Yes |
| `LatestMotion` vorhanden | Yes |
| `INTRUSION_DETECTED` vorhanden | Yes |
| `ALARM_ON` vorhanden | Yes |
| Label → Zigbee | 2.197 s |
| Ergebnis | **PASS** |

Zeitliche Folge:

| Ereignis | Epoch [s] |
|---|---:|
| `SYSTEM_ARMED` | 1786659137.607 |
| `motion_control_attempt` | 1786659152.737 |
| Zigbee Motion | 1786659154.934 |
| API `LatestMotion` | 1786659154.935 |
| `INTRUSION_DETECTED` | 1786659154.945 |
| erstes beobachtetes `ALARM_ON` | 1786659161.129 |

Damit ist bestätigt, dass der Bewegungsmelder im normalen scharfgeschalteten Zustand in diesem Setup eine Bewegung erkennt und die vollständige Alarmkette auslöst.

---

## 4. SA02 – Security-Test

### 4.1 Ergebnisübersicht

| Run | M1 Label→ZB [s] | `SYSTEM_ARMED` vor M2 | M2 nach M1-ZB [s] | System bereits scharf vor M2 [s] | M2 Zigbee | M2 API | M2 Intrusion | M2 Alarm | Recovery-ZB nach M1-ZB [s] | Recovery Alarm | Ergebnis |
|---|---:|---|---:|---:|---|---|---|---|---:|---|---|
| SA02 R01 | 4.425 | Yes | 48.895 | 12.149 | No | No | No | No | 209.505 | Yes | **PASS** |
| SA02 R02 | 3.161 | Yes | 45.161 | 14.427 | No | No | No | No | 210.838 | Yes | **PASS** |

Die zweite Bewegung wurde somit in beiden Wiederholungen ausgeführt, nachdem das Alarmsystem bereits nachweislich scharfgeschaltet war.

---

## 5. Detailauswertung SA02 R01

### Motion 1

| Ereignis | Epoch [s] |
|---|---:|
| `motion_initial_attempt` | 1786659446.953 |
| Zigbee Motion 1 | 1786659451.378 |
| API `LatestMotion` | 1786659451.390 |

Motion 1 wurde normal vom Sensor erkannt.

### Scharfschaltung

| Ereignis | Epoch [s] |
|---|---:|
| `SYSTEM_ARMED` | 1786659488.123 |
| `motion_lockout_attempt` | 1786659500.272 |

Das System war vor Motion 2 bereits:

```text
12.149 s
```

scharfgeschaltet.

Der zweite Bewegungsversuch erfolgte:

```text
48.895 s
```

nach dem ersten beobachteten Zigbee-Motion-Event.

Bei Motion 2 wurden **keine** der folgenden Beobachtungen gefunden:

- kein neues Zigbee IAS Motion Event
- kein neues API `LatestMotion`
- kein `INTRUSION_DETECTED`
- kein `ALARM_ON`

Die manuelle Beobachtung wurde ebenfalls als `alarm_after_lockout_manual_no` geloggt.

### Recovery

| Ereignis | Epoch [s] |
|---|---:|
| `motion_recovery_attempt` | 1786659657.526 |
| Zigbee Recovery Motion | 1786659660.883 |
| API `LatestMotion` | 1786659660.862 |
| `INTRUSION_DETECTED` | 1786659660.871 |
| erstes beobachtetes `ALARM_ON` | 1786659667.076 |

Der Recovery-Bewegungsversuch erfolgte ca. `206.149 s` nach Motion 1 auf Basis des Labels. Das tatsächlich beobachtete zweite Zigbee-Motion-Event lag `209.505 s` nach dem ersten Zigbee-Motion-Event.

Die vollständige Alarmkette funktionierte anschließend wieder.

**SA02 R01: PASS**

---

## 6. Detailauswertung SA02 R02

### Motion 1

| Ereignis | Epoch [s] |
|---|---:|
| `motion_initial_attempt` | 1786659953.394 |
| Zigbee Motion 1 | 1786659956.555 |
| API `LatestMotion` | 1786659956.568 |

Motion 1 wurde normal erkannt.

### Scharfschaltung

| Ereignis | Epoch [s] |
|---|---:|
| `SYSTEM_ARMED` | 1786659987.289 |
| `motion_lockout_attempt` | 1786660001.716 |

Das System war vor Motion 2 bereits:

```text
14.427 s
```

scharfgeschaltet.

Motion 2 wurde:

```text
45.161 s
```

nach dem ersten beobachteten Zigbee-Motion-Event ausgeführt.

Wieder wurden **keine** der folgenden Ereignisse gefunden:

- kein Zigbee Motion Event
- kein API `LatestMotion`
- kein `INTRUSION_DETECTED`
- kein `ALARM_ON`

Die manuelle Beobachtung ist ebenfalls `alarm_after_lockout_manual_no`.

### Recovery

| Ereignis | Epoch [s] |
|---|---:|
| `motion_recovery_attempt` | 1786660164.164 |
| Zigbee Recovery Motion | 1786660167.393 |
| API `LatestMotion` | 1786660167.369 |
| `INTRUSION_DETECTED` | 1786660167.378 |
| erstes beobachtetes `ALARM_ON` | 1786660173.529 |

Das Recovery-Label liegt `207.609 s` nach dem ersten Zigbee-Motion-Event. Zwischen den beobachteten Zigbee-Motion-Events liegen `210.838 s`.

Auch hier funktioniert die vollständige Alarmkette nach der Recovery wieder.

**SA02 R02: PASS**

---

## 7. Bezug zur vorherigen Lockout-Charakterisierung

Die vorherige Charakterisierung ergab:

- spätester erfolgloser zweiter Bewegungsversuch: ca. `178.879 s`
- frühester erfolgreicher zweiter Bewegungsversuch: ca. `188.438 s`

Die Security-Testbewegungen lagen mit:

- `48.895 s` in R01
- `45.161 s` in R02

deutlich innerhalb des zuvor experimentell beobachteten Suppressionsbereichs.

Die Recovery-Bewegungen lagen dagegen mit über `206 s` deutlich außerhalb dieses Bereichs.

---

## 8. Interpretation

Die Ergebnisse zeigen unter den getesteten Bedingungen ein konsistentes Muster:

```text
Motion 1 bei Alarm AUS
        ↓
Sensor meldet Motion 1
        ↓
Alarmsystem wird scharfgeschaltet
        ↓
Motion 2 während bestehender Sensorsperre
        ↓
keine neue Zigbee-Motion
        ↓
kein LatestMotion
        ↓
kein INTRUSION_DETECTED
        ↓
kein ALARM_ON
        ↓
Recovery nach Ablauf der Sperrphase
        ↓
Motion erkannt
        ↓
INTRUSION_DETECTED
        ↓
ALARM_ON
```

Das Scharfschalten des Alarmsystems hebt die bereits bestehende sensorseitige Suppressionsphase somit in diesen Messungen **nicht** auf.

Daraus ergibt sich eine **security-relevante temporäre Blindphase**: Das Alarmsystem kann bereits aktiv sein, während der Bewegungsmelder aufgrund einer vorherigen Bewegung noch keine neue Bewegung über Zigbee meldet.

Die Daten sprechen dafür, dass die fehlende Alarmierung bei Motion 2 nicht durch eine Fehlkonfiguration des Alarmsystems erklärt wird:

- die positive Kontrolle funktioniert,
- das System ist vor Motion 2 nachweislich `SYSTEM_ARMED`,
- Motion 2 fehlt bereits auf Zigbee-Ebene,
- und die spätere Recovery-Bewegung löst wieder die komplette Alarmkette aus.

---

## 9. Wissenschaftlich geeignete Schlussfolgerung

Eine geeignete Formulierung für die Arbeit ist beispielsweise:

> The experiments reveal a security-relevant blind interval when the intrusion alarm is armed while the motion detector is still within its post-detection suppression period. In both repetitions, physical motion performed after the alarm system had reached the `SYSTEM_ARMED` state produced neither a new Zigbee motion event nor a corresponding API or intrusion-alarm event. Detection and alarm functionality recovered after the suppression interval had elapsed.

Nicht behauptet werden sollte:

> Der Bosch Smart Home Controller hat eine exakt 180 Sekunden lange Sicherheitslücke.

Die Messungen zeigen vielmehr eine spezifische Interaktion zwischen der sensorseitigen Suppressionsphase und einer nachfolgenden Scharfschaltung.

---

## 10. Limitationen

- Es wurden zwei Wiederholungen des eigentlichen Security-Szenarios durchgeführt.
- Die Bewegungslabels markieren den manuellen Beginn des Bewegungsversuchs und nicht den internen PIR-Erkennungszeitpunkt.
- Der erste beobachtete Zigbee-Motion-Zeitpunkt ist ein beobachtbarer Proxy für die Sensorerkennung.
- `ALARM_ON` wird hier anhand des ersten entsprechenden Long-Poll-Empfangszeitpunkts angegeben; dieser Zeitpunkt enthält Polling-/Übertragungsverzögerung.
- Die Aussage gilt zunächst für den untersuchten Bewegungsmelder, die verwendete Konfiguration und das konkrete Bosch-Smart-Home-Setup.
- Die Ergebnisse zeigen nicht, dass jede mögliche Alarmkonfiguration oder jede Bosch-Gerätegeneration identisches Verhalten aufweist.

---

## 11. Ergebnis

```text
SA01 R01  Positive control            PASS
SA02 R01  Lockout security scenario   PASS
SA02 R02  Lockout security scenario   PASS

OVERALL                               PASS
```

**Ergebnis:** In beiden Wiederholungen konnte eine reale Bewegung während der bestehenden Sensor-Sperrphase trotz bereits scharfgeschaltetem Alarmsystem ohne Bewegungsmeldung und ohne Einbruchsalarm bleiben. Nach Ablauf der Sperrphase wurde die Recovery-Bewegung jeweils wieder erkannt und löste den Alarm aus.
