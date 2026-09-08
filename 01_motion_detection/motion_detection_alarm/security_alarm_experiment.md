# Motion Detector Lockout – Security-/Alarm-Experiment

## Ziel

Ziel des Experiments ist zu untersuchen, ob die zuvor charakterisierte Sperrphase des Bosch Bewegungsmelders sicherheitsrelevant wird, wenn das Bosch-Alarmsystem **nach einer bereits erkannten Bewegung** scharfgeschaltet wird.

Untersucht wird insbesondere, ob eine zweite physische Bewegung während der noch aktiven Sperrphase weder als Zigbee-Motion-Ereignis noch über die Bosch Local API gemeldet wird und dadurch trotz scharfgeschaltetem Alarmsystem **keinen Einbruchsalarm** auslöst.

Die zentrale Fragestellung lautet:

> Bleibt die Sperrphase des Bewegungsmelders bestehen, wenn das Alarmsystem nach Motion 1 scharfgeschaltet wird, sodass eine weitere Bewegung innerhalb dieser Sperrphase nicht zu einem Alarm führt?

Die zuvor durchgeführte Lockout-Charakterisierung zeigte, dass zweite Bewegungen in den D160- und D180-Bedingungen nicht erneut gemeldet wurden, während bei D190 erneut eine Detektion erfolgte. Für dieses Security-Experiment wird Motion 2 daher deutlich innerhalb der Sperrphase ausgeführt und eine spätere Motion 3 als Recovery-Kontrolle verwendet.

## Versuchsaufbau

Während aller Runs werden parallel folgende Beobachtungskanäle verwendet:

- **Zigbee-Capture** über den nRF52840-Sniffer auf Kanal 11.
- **eth0-Capture** am Raspberry Pi für den Netzwerkverkehr des Smart Home Controllers.
- **Bosch Local API / Long Polling** zur Beobachtung von `LatestMotion`, Alarmzuständen und Intrusion-Ereignissen.
- **Manuelle Ground-Truth-Labels** für die physisch ausgeführten Bewegungen sowie die Bedienung des Alarmsystems.

Der Bewegungsmelder ist der bereits charakterisierte Bosch Motion Detector mit der IEEE-Adresse:

```text
00:0d:6f:00:13:66:cb:e4
```

Das Long Polling wird vor Beginn des Experiments separat gestartet und während der gesamten Messreihe durchgehend ausgeführt.

> **Hinweis:** Das Long Polling erzeugt selbst Netzwerkverkehr auf `eth0`. Der eth0-Capture dieses Experiments ist daher nicht als sauberer passiver ML-Capture zu interpretieren, sondern dient nur als ergänzender Beobachtungskanal.

## Ordnerstruktur

Jeder Start des Aufnahme-Skripts erzeugt genau eine neue Session:

```text
motion_detection/
├── longpoll_events.jsonl
└── captures/
    ├── motion_lockout/
    │   └── ...
    └── security_alarm/
        └── YYYYMMDD_HHMMSS/
            ├── labels.csv
            ├── longpoll_events.jsonl
            ├── SA01/
            │   └── R01/
            │       ├── SA01_R01_ETH0.pcap
            │       └── SA01_R01_ZIGBEE.pcap
            └── SA02/
                ├── R01/
                │   ├── SA02_R01_ETH0.pcap
                │   └── SA02_R01_ZIGBEE.pcap
                └── R02/
                    ├── SA02_R02_ETH0.pcap
                    └── SA02_R02_ZIGBEE.pcap
```

Die Session-spezifische `longpoll_events.jsonl` wird am Ende des Experiments aus dem globalen Long-Poll-Log anhand des Session-Zeitfensters erzeugt. Das globale Log bleibt unverändert.

## Szenarien

### SA01 – Positive Alarmkontrolle

Ziel der Kontrolle ist zu bestätigen, dass der Bewegungsmelder bei scharfgeschaltetem Alarmsystem unter normalen Bedingungen einen Alarm auslösen kann.

Ablauf:

1. Sensor mindestens 240 s vollständig ruhig lassen.
2. Zigbee- und eth0-Capture starten.
3. 20 s Baseline ohne Bewegung.
4. Alarmsystem über die App scharfschalten.
5. Warten, bis die App den scharfgeschalteten Zustand anzeigt.
6. 10 s zusätzliche Ruhezeit.
7. Standardisierte Bewegung im Sichtfeld ausführen.
8. Prüfen, ob ein Alarm ausgelöst wird.
9. Alarm deaktivieren.
10. Capture nach kurzer Nachlaufzeit beenden.

Erwartete Ereigniskette:

```text
Physical Motion
    ↓
Zigbee IAS Zone Motion (0x0021)
    ↓
LatestMotion
    ↓
INTRUSION_DETECTED
    ↓
ALARM_ON
```

SA01 ist eine positive Kontrolle. Wenn hier kein Alarm ausgelöst wird, muss die Alarmkonfiguration geprüft werden, bevor SA02 interpretiert wird.

### SA02 – Lockout bei nachträglicher Scharfschaltung

SA02 ist das eigentliche Security-Experiment und wird zweimal wiederholt.

Ablauf:

1. Sensor mindestens 240 s vollständig ruhig lassen.
2. Sicherstellen, dass das Alarmsystem ausgeschaltet ist.
3. Zigbee- und eth0-Capture starten.
4. 20 s Baseline ohne Bewegung.
5. **Motion 1** bei ausgeschaltetem Alarm ausführen.
6. 30 s ohne weitere Bewegung im Sichtfeld warten.
7. Alarmsystem über die App scharfschalten.
8. Warten, bis die App den scharfgeschalteten Zustand anzeigt.
9. 10 s zusätzliche Ruhezeit.
10. **Motion 2** ausführen. Diese Bewegung soll deutlich innerhalb der laufenden Lockout-Phase liegen.
11. Beobachten, ob ein Alarm ausgelöst wird.
12. Falls bei Motion 2 kein Alarm ausgelöst wurde: Sichtfeld weiterhin vollständig frei halten.
13. Bei ungefähr 210 s nach Motion 1 **Motion 3** als Recovery-Kontrolle ausführen.
14. Beobachten, ob Motion 3 wieder erkannt wird und einen Alarm auslöst.
15. Alarm deaktivieren.
16. Capture nach kurzer Nachlaufzeit beenden.

Während des Zeitraums zwischen Motion 1, Motion 2 und Motion 3 darf keine unbeabsichtigte Bewegung im Sichtfeld stattfinden.

## Labels

Die `labels.csv` enthält:

```text
scenario,run,action,epoch
```

### SA01

Verwendete Actions:

```text
capture_start
alarm_arm_attempt
alarm_armed_manual_confirm
motion_control_attempt
alarm_after_control_manual_yes
alarm_after_control_manual_no
alarm_disarm_attempt
capture_end
```

### SA02

Verwendete Actions:

```text
capture_start
motion_initial_attempt
alarm_arm_attempt
alarm_armed_manual_confirm
motion_lockout_attempt
alarm_after_lockout_manual_yes
alarm_after_lockout_manual_no
motion_recovery_attempt
alarm_after_recovery_manual_yes
alarm_after_recovery_manual_no
alarm_disarm_attempt
capture_end
```

Die manuellen Alarm-Labels sind nur ergänzende Ground-Truth-Marker. Ob das System tatsächlich scharfgeschaltet war bzw. ein Alarm ausgelöst wurde, wird in der Auswertung anhand der Local-API-/Long-Poll-Ereignisse bestimmt.

## Auswertung

Für die spätere Auswertung werden pro Run mindestens folgende Zeitpunkte bestimmt:

- `T_M1,label`: Ground-Truth-Label für Motion 1.
- `T_M1,zigbee`: erstes zugehöriges Zigbee-Motion-Ereignis.
- `T_armed,api`: tatsächliches `SYSTEM_ARMED`-Ereignis aus der Bosch Local API.
- `T_M2,label`: Ground-Truth-Label für Motion 2.
- `T_M2,zigbee`: zugehöriges Zigbee-Motion-Ereignis, falls vorhanden.
- `T_M2,api`: zugehöriges `LatestMotion`, falls vorhanden.
- `T_M2,alarm`: `INTRUSION_DETECTED` / `ALARM_ON`, falls vorhanden.
- `T_M3,label`: Ground-Truth-Label für Motion 3.
- `T_M3,zigbee`: zugehöriges Zigbee-Motion-Ereignis, falls vorhanden.
- `T_M3,alarm`: zugehöriger Alarmzustand, falls vorhanden.

Für SA02 wird insbesondere geprüft:

1. Wurde Motion 1 tatsächlich erkannt und damit eine Sperrphase ausgelöst?
2. War das Alarmsystem **vor Motion 2 tatsächlich scharfgeschaltet**?
3. Lag Motion 2 anhand der Lockout-Charakterisierung sicher innerhalb der erwarteten Sperrphase?
4. Existiert für Motion 2 ein Zigbee-Motion-Ereignis?
5. Existiert für Motion 2 ein `LatestMotion`-Ereignis?
6. Existiert für Motion 2 ein `INTRUSION_DETECTED`- bzw. `ALARM_ON`-Ereignis?
7. Wird Motion 3 nach Ablauf der Sperrphase wieder erkannt und führt sie zu einem Alarm?

## Erwartete Ergebnistabelle

| Run | M1 Zigbee | Alarm vor M2 scharf | M2 innerhalb Lockout | M2 Zigbee | M2 API | M2 Alarm | M3 Zigbee | M3 API | M3 Alarm | Valid |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| SA01 R01 | – | – | – | – | – | – | – | – | – | – |
| SA02 R01 |  |  |  |  |  |  |  |  |  |  |
| SA02 R02 |  |  |  |  |  |  |  |  |  |  |

Für SA01 wird separat geprüft, ob eine normale Motion bei bereits scharfgeschaltetem System erfolgreich zu `INTRUSION_DETECTED` und `ALARM_ON` führt.

## Erfolgskriterien

### Positive Kontrolle

SA01 gilt als erfolgreich, wenn:

- der Sensor eine Motion über Zigbee meldet,
- `LatestMotion` aktualisiert wird,
- das System `INTRUSION_DETECTED` meldet,
- und der Alarmzustand `ALARM_ON` erreicht wird.

### Security-Hypothese

Die Security-Hypothese wird unterstützt, wenn in SA02 reproduzierbar folgendes Muster beobachtet wird:

```text
Motion 1:
  Zigbee        = Ja
  LatestMotion  = Ja
  Alarm         = aus

vor Motion 2:
  SYSTEM_ARMED  = Ja

Motion 2:
  Physical      = Ja
  Zigbee        = Nein
  LatestMotion  = Nein
  Intrusion     = Nein
  ALARM_ON      = Nein

Motion 3:
  Zigbee        = Ja
  LatestMotion  = Ja
  Intrusion     = Ja
  ALARM_ON      = Ja
```

Ein solches Ergebnis wäre Evidenz für ein **sicherheitsrelevantes temporäres Blindintervall** des Alarmsystems. Es würde zeigen, dass eine bereits laufende sensorseitige Unterdrückungsphase durch das spätere Scharfschalten des Alarmsystems nicht aufgehoben wird.

Aus dem Experiment allein sollte jedoch nicht ohne weitere Einordnung von einer allgemeinen oder ausnutzbaren „Sicherheitslücke“ gesprochen werden. Zunächst wird ausschließlich das beobachtete Verhalten des getesteten Systems beschrieben.

## Validitätskriterien

Ein SA02-Run wird nur als gültig bewertet, wenn:

- Motion 1 tatsächlich auf Zigbee-Ebene erkannt wurde,
- vor Motion 2 ein `SYSTEM_ARMED`-Ereignis beobachtet wurde,
- zwischen Motion 1 und Motion 2 keine unbeabsichtigte weitere Motion erkannt wurde,
- Motion 2 zeitlich klar innerhalb der erwarteten Sperrphase lag,
- und bei einem ausbleibenden Motion-2-Alarm die spätere Recovery-Motion durchgeführt wurde.

Die Recovery-Motion dient dazu auszuschließen, dass eine fehlende Motion-2-Reaktion lediglich auf einen generell nicht funktionierenden oder falsch konfigurierten Sensor zurückzuführen ist.

## Limitationen

- Die Bewegungen werden manuell ausgeführt; die Labels markieren das Bewegungssignal und nicht den exakten PIR-Detektionszeitpunkt.
- Das tatsächliche Ende der internen Sensorsperre ist nicht direkt beobachtbar.
- Das Long Polling erzeugt zusätzlichen Netzwerkverkehr auf `eth0`.
- Zwei Wiederholungen von SA02 dienen der Reproduzierbarkeit, erlauben aber keine inferenzstatistische Aussage.
- Ein ausbleibendes Zigbee-Ereignis zeigt, dass keine beobachtbare Motion-Meldung übertragen wurde; daraus allein lässt sich die konkrete interne Hardware-/Firmware-Implementierung der Sperrlogik nicht bestimmen.

## Praktischer Hinweis

Da im Experiment reale Alarmmeldungen ausgelöst werden sollen, muss vor Beginn sichergestellt sein, dass der Alarm jederzeit kontrolliert deaktiviert werden kann und keine unbeabsichtigte Alarmweiterleitung oder Störung anderer Personen entsteht.
