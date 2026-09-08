# Motion Detector Lockout Characterization – Auswertung

## Long Polling aktivieren

Für das Long Polling werden zunächst Zertifikat, Schlüssel, API-Endpunkt und Log-Datei definiert:

```bash
CERT="oss_boschshcpy_client_64-da-a0-41-89-d0_cert.pem"
KEY="oss_boschshcpy_client_64-da-a0-41-89-d0_key.pem"
URL="https://192.168.4.25:8444/remote/json-rpc"
LOG=~/scripts/motion_detection/longpoll_events.jsonl

touch "$LOG"
```

### Subscription erstellen

Zuerst wird eine Subscription für Remote Events erstellt. Die zurückgegebene `POLL_ID` wird anschließend für das Long Polling verwendet.

```bash
POLL_ID=$(
  curl -sk \
    --cert "$CERT" \
    --key "$KEY" \
    -H "Content-Type: application/json" \
    -H "api-version: 3.12" \
    -d '[{
      "jsonrpc":"2.0",
      "method":"RE/subscribe",
      "params":["com/bosch/sh/remote/*",null]
    }]' \
    "$URL" |
  python3 -c 'import sys,json; print(json.load(sys.stdin)[0]["result"])'
)
```

### Long Poll starten

Anschließend wird kontinuierlich `RE/longPoll` aufgerufen. Jede Antwort wird zusammen mit dem lokalen Empfangszeitpunkt als JSON-Zeile in `longpoll_events.jsonl` gespeichert.

```bash
while true; do
  curl -sk \
    --cert "$CERT" \
    --key "$KEY" \
    -H "Content-Type: application/json" \
    -H "api-version: 3.12" \
    -d "[{
      \"jsonrpc\":\"2.0\",
      \"method\":\"RE/longPoll\",
      \"params\":[\"$POLL_ID\",30]
    }]" \
    "$URL" |
  python3 -c '
import sys, json, time

try:
    data = json.load(sys.stdin)

    print(json.dumps({
        "received_epoch": time.time(),
        "response": data
    }, separators=(",", ":")))

except Exception as e:
    print(json.dumps({
        "received_epoch": time.time(),
        "error": str(e)
    }))
' | tee -a "$LOG"
done
```
## Datenbasis

Für die finale Auswertung wurde ausschließlich die vollständige Mess-Session `20260813_180950` verwendet. 
Ausgewertet wurden sechs Runs:

- D160: 2 Wiederholungen
- D180: 2 Wiederholungen
- D190: 2 Wiederholungen

Pro Run wurden die manuellen Versuchlabels, der Zigbee-Verkehr sowie die über Long Poll beobachteten `LatestMotion`-Ereignisse verglichen.

## Auswertungsmethodik

Für jeden Run werden folgende Zeitpunkte unterschieden:

- `T_M1,label`: Zeitpunkt des Signals/Labels für die erste Bewegung. (labels.csv)
- `T_M2,label`: Zeitpunkt des Signals/Labels für die zweite Bewegung. (labels.csv)
- `T_M1,zigbee`: erstes beobachtetes Zigbee-Motion-Ereignis des Sensors nach Motion 1 (`IAS Zone`, Cluster `0x0500`, Status `0x0021`, `alarm_1 = 1`). (Zigbee-JSONs)
- `T_M2,zigbee`: entsprechendes zweites Zigbee-Motion-Ereignis, falls vorhanden. (Zigbee-JSONs)
- `T_M1,api` / `T_M2,api`: die zugehörigen `LatestMotion`-Zeitpunkte aus der Bosch Local API. (longpoll_events.jsonl)

Daraus werden drei Zeitdifferenzen gebildet:

1. **Label-Abstand**

   `Δ_label = T_M2,label - T_M1,label`

   Dieser Wert beschreibt den durch das Testskript erzeugten nominalen Abstand.

2. **Effektiver Versuchabstand relativ zum beobachteten ersten Zigbee-Ereignis**

   `Δ_attempt,proxy = T_M2,label - T_M1,zigbee`

   Dieser Wert ist für negative Runs besonders wichtig, da bei unterdrückter Motion 2 kein zweites Zigbee-Ereignis existiert.

3. **Zigbee-Abstand bei erfolgreicher zweiter Detektion**

   `Δ_zigbee = T_M2,zigbee - T_M1,zigbee`

<!-- `T_M1,zigbee` stellt dabei nur einen **beobachtbaren Proxy** für den tatsächlichen internen Beginn der Sperrphase dar. Der interne PIR-Detektionszeitpunkt ist nicht direkt messbar. Außerdem markiert `T_M2,label` das Bewegungssignal des Versuchs und nicht den exakten physikalischen Zeitpunkt, zu dem die Person im Sensorfeld detektiert wurde. Die angegebenen Grenzen dürfen daher nicht als millisekundengenaue Bestimmung der internen Sperrzeit interpretiert werden. -->

## Ergebnisse
M1 Label → Zigbee: Zeit vom Signal „jetzt Motion 1“ bis zum ersten beobachteten Zigbee-Motion-Event

 Δ_attempt,proxy: wie lange nach der tatsächlich beobachteten ersten Zigbee-Motion der zweite Bewegungsversuch gestartet wurde

| Run | Soll-Δ [s] | Δ_label [s] | M1 Label → Zigbee [s] | Δ_attempt,proxy [s] | Motion 2 Zigbee | Motion 2 API | Δ_zigbee [s] | Ergebnis |
|---|---:|---:|---:|---:|:---:|:---:|---:|---|
| D160 R01 | 160 | 160.664 | 2.360 | 158.304 | Nein | Nein | – | unterdrückt |
| D160 R02 | 160 | 160.667 | 1.977 | 158.690 | Nein | Nein | – | unterdrückt |
| D180 R01 | 180 | 180.794 | 1.916 | 178.879 | Nein | Nein | – | unterdrückt |
| D180 R02 | 180 | 180.793 | 5.761 | 175.031 | Nein | Nein | – | unterdrückt |
| D190 R01 | 190 | 190.827 | 2.213 | 188.614 | Ja | Ja | 190.814 | erkannt |
| D190 R02 | 190 | 190.745 | 2.307 | 188.438 | Ja | Ja | 189.247 | erkannt |

### Detektionsrate pro Bedingung

| Bedingung | Zweite Bewegung erkannt | Rate |
|---|---:|---:|
| D160 | 0 / 2 | 0 % |
| D180 | 0 / 2 | 0 % |
| D190 | 2 / 2 | 100 % |

## Cross-Layer-Konsistenz

Alle in Zigbee beobachteten Motion-Ereignisse mit Status `0x0021` besitzen ein korrespondierendes `LatestMotion`-Ereignis in der Local API. Umgekehrt wurde für die unterdrückten zweiten Bewegungsversuche in D160 und D180 weder ein zweites Zigbee-Motion-Ereignis noch ein zweites `LatestMotion`-Ereignis beobachtet.

Damit spricht das Experiment dafür, dass die Unterdrückung bereits vor einer beobachtbaren erneuten Ereignisübermittlung an den Controller erfolgt. Aus den Daten allein lässt sich jedoch nicht eindeutig bestimmen, ob die Sperrlogik vollständig im Sensor-Hardware-/Firmwarepfad oder an einer anderen sensorseitigen Stelle implementiert ist.

Zusätzlich sendete der Sensor nach einer erfolgreichen Motion jeweils nach etwa 3.79–3.85 s einen IAS-Zone-Restore-Status `0x0020`. Dieser kurze Restore-Zeitraum ist somit klar von der wesentlich längeren Sperrphase für erneute Motion-Detektionen zu unterscheiden.

## Interpretation der Sperrgrenze

Die D160- und D180-Runs zeigen konsistent keine zweite Detektion, während beide D190-Runs eine erneute Detektion zeigen.

Für die zeitliche Eingrenzung sind insbesondere der **späteste erfolglose** und der **früheste erfolgreiche** zweite Bewegungsversuch relevant:

- spätester erfolgloser Versuch relativ zu `T_M1,zigbee`: **178.879 s** (D180 R01)
- frühester erfolgreicher Versuch relativ zu `T_M1,zigbee`: **188.438 s** (D190 R02)

Damit liegt die Wiederherstellung der Detektionsfähigkeit in den vorliegenden Messungen innerhalb eines durch die Messmethode begrenzten Intervalls von ungefähr:

**179 s < Wiederherstellung ≤ 188.4 s**

Diese Grenze ist nicht als exakter interner Timerwert zu verstehen. Sie ergibt sich aus manueller Bewegungsausführung und einem beobachteten Zigbee-Zeitpunkt als Proxy. Die Daten sind jedoch mit einer nominellen Sperrzeit von ungefähr 180 s vereinbar: kurz vor bzw. im Bereich der 180-s-Grenze wurden zweite Bewegungen nicht erneut gemeldet, während sie bei den D190-Versuchen zuverlässig wieder erkannt wurden.

## Limitationen

- Pro Soll-Abstand wurden nur zwei Wiederholungen durchgeführt; daher wird keine inferenzstatistische Aussage getroffen.
- Die Bewegungen wurden manuell ausgeführt. Das Label markiert das Bewegungssignal, nicht den exakten PIR-Detektionszeitpunkt.
- Der interne Beginn und das interne Ende der Sperrzeit sind nicht direkt beobachtbar.
- `T_M1,zigbee` ist nur ein Proxy für den internen Sperrstart und liegt zeitlich nach der tatsächlichen physikalischen Bewegung.
- Insbesondere D180 R02 weist mit 5.761 s eine größere Verzögerung zwischen Motion-1-Label und Zigbee-Detektion auf; dieser Run entspricht daher effektiv keinem präzisen 180-s-Grenztest.
- Die Stichprobengröße reicht zur experimentellen Charakterisierung und Plausibilisierung des dokumentierten Verhaltens, aber nicht zur hochpräzisen Bestimmung einer exakten Timergrenze.

## Fazit

Die Messungen zeigen ein reproduzierbares Sperrverhalten des Bosch Motion Detectors. Eine zweite physische Bewegung führte bei den D160- und D180-Bedingungen in jeweils zwei Wiederholungen zu keinem erneuten Zigbee- oder Local-API-Motion-Ereignis. Bei den beiden D190-Runs wurde Motion 2 dagegen auf beiden Ebenen erneut erkannt.

Die Ergebnisse stützen damit die Annahme einer ungefähr 180-sekündigen sensorseitigen Unterdrückungsphase. Wissenschaftlich belastbar lässt sich aus den vorliegenden Daten jedoch nur festhalten, dass die erneute Detektionsfähigkeit zwischen dem spätesten erfolglosen Versuch bei etwa 178.9 s und dem frühesten erfolgreichen Versuch bei etwa 188.4 s wiederhergestellt wurde.
