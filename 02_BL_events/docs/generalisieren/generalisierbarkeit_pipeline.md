# Generalisierbarkeit der Pipeline

## Kernaussage

Generalisierbar ist vor allem das **Analyse- und Erkennungsverfahren**, nicht automatisch die im aktuellen Bosch-Testbed erlernten Signaturen, Schwellen oder Modelle.

## Weitere Bosch-Smart-Home-Geräte

Gut wiederverwendbar sind:
- PCAP-Aufbereitung
- Baseline- und Ereignisanalyse
- Kandidatengenerator-Konzept
- Fenster-/Kontextbildung
- Feature-Pipeline
- run-basierte Cross-Validation
- LR / Random Forest / Regelbaseline
- kontinuierliche Problem-B-Auswertung
- Live- und Evaluationslogik

Auch viele Featurefamilien sind konzeptionell übertragbar:
- Frames Sensor → Koordinator / Koordinator → Sensor
- Poll-Anzahl und Poll-Abstände
- ACK-Verhalten
- Burst-/Austauschstruktur
- Folgeframes
- Zeitabstände

Nicht direkt übertragbar sind:
- konkrete Framegrößen, z. B. 52 B
- konkrete Poll-Takte
- konkrete Folgeaktivitäten
- Schwellenwerte
- Ereignissignaturen
- trainierte LR-/RF-Modelle
- A3-Blockgrößen

Für ein neues Bosch-Gerät wäre daher wahrscheinlich kein komplett neuer Ansatz nötig, aber eine neue Baseline-/Ereignisanalyse und erneutes Training.

## Andere Zigbee-Smart-Home-Systeme

Die Grundidee ist weiterhin gut übertragbar, weil A1 hauptsächlich passiv sichtbare Metadaten nutzt:
- Frame-Typ
- Richtung
- Framegröße
- Timing
- Polls
- ACKs
- Burst-/Austauschstruktur

Wahrscheinlich übertragbar:
- methodisches Vorgehen
- Aufbau der Analyse
- relative Rollen
- allgemeine Featurefamilien
- ML- und Evaluationspipeline
- Kandidat → Kontext → Klassifikation

Wahrscheinlich neu zu lernen:
- Ereignisframegrößen
- Pollmuster
- Burstsequenzen
- Kandidatenregeln
- Schwellen
- Modelle

Beispiel:

```text
Bosch:
52 B → Polls → ggf. zweiter 52-B-Frame

anderes Zigbee-System:
67 B → 41 B → Poll → ACK → ...
```

Die Pipeline-Idee bleibt verwendbar, das aktuelle Modell jedoch nicht.

## A2 / Ethernet- bzw. Cloud-Sicht

A2 ist konzeptionell relativ gut generalisierbar.

Grundprinzip:

```text
Normalverkehr lernen
→ wiederkehrende Verbindungen / Blöcke / Takte bestimmen
→ Ereignisverkehr beobachten
→ Abweichungen im verschlüsselten Verkehr suchen
```

Allgemein nutzbare Größen:
- Verbindungsaufbauten
- Richtungen
- Block-/Burstgrößen
- Timing
- Nutzlastmengen
- Wiederholungsmuster
- TLS-Record-Struktur
- Abweichungen vom Baseline-Verhalten

Bei einem anderen System müssten relevante Dienste, Ports, Hintergrundtakte, Blockklassen, Kandidatenregeln und Ereignissignaturen neu gelernt werden.

## A3 / lokaler Long-Poll-Seitenkanal

A3 ist deutlich systemspezifischer.

Im aktuellen Testbed:
- lokaler API-Kanal
- TCP 8444
- Long-Poll
- charakteristische Antwortgrößen

Die konkrete Signatur ist kaum auf andere Systeme übertragbar.

Generalisierbar ist nur das Prinzip:

```text
Lokalen Controller-/App-Kanal identifizieren
→ prüfen, ob Ereignisse trotz Verschlüsselung
  anhand von Länge und Timing sichtbar werden
→ als zusätzliche Beobachtungssicht verwenden
```

## Cross-Layer-Fusion

Die Fusion ist als Konzept gut übertragbar:

```text
Funkkandidat
+
zeitnahe Netzwerkreaktion
↓
Cross-Layer-Koinzidenz
```

Generalisierbar:
- getrennte Kandidatengeneratoren pro Ebene
- zeitliche Kopplung
- Vergleich mit zufälliger Koinzidenz aus der Baseline
- Kombination mehrerer passiver Beobachtungssichten

Nicht direkt generalisierbar:
- konkrete ±0,5-s-Toleranz
- Bosch-spezifische Kandidaten
- A3-8444-Signatur
- konkrete Driftwerte

## Andere Funktechnologien

Bei Nicht-Zigbee-Systemen ist der aktuelle A1-Code nicht direkt wiederverwendbar, da er Zigbee-Felder nutzt.

Die höhere Abstraktion könnte jedoch bleiben:

```text
timestamp
node
direction
frame_type
length
retransmission
```

Eine mögliche spätere Verallgemeinerung wäre:

```text
ZigbeeAdapter ─┐
ThreadAdapter ─┤
BLEAdapter ────┤ → NormalizedRadioTraffic
...
```

Darauf könnten anschließend dieselben Analyse- und ML-Schritte aufbauen.

## Bewertung

| Ebene | Weitere Bosch-Geräte | Anderes Zigbee-System | Andere Funktechnologie |
|---|---:|---:|---:|
| Methodik | sehr hoch | sehr hoch | hoch |
| Pipeline-Struktur | hoch | mittel–hoch | mittel |
| konkrete Features/Parameter | mittel | niedrig–mittel | niedrig |
| trainierte Modelle | niedrig | sehr niedrig | praktisch keine |
| A3-Signaturen | niedrig | praktisch keine | praktisch keine |

## Wissenschaftlich saubere Aussage

> Die entwickelte Pipeline ist methodisch so aufgebaut, dass sie auf weitere Geräte, Installationen und Smart-Home-Systeme übertragen werden kann. Die konkrete Übertragbarkeit der erlernten Signaturen, Schwellen und Modelle wurde im Rahmen dieser Arbeit jedoch nicht experimentell nachgewiesen.

Generalisierbar sind primär:
- Analyseverfahren
- Featurefamilien
- Pipeline-Architektur
- Evaluationsdesign

Nicht automatisch generalisierbar sind:
- konkrete Framegrößen
- Poll-Takte
- Blockgrößen
- Schwellen
- Ereignissignaturen
- trainierte Modelle

## Sinnvolle spätere Transfer-Evaluation

1. zweites Exemplar desselben Bosch-Geräts
2. weiterer Bosch-Gerätetyp
3. anderes Zigbee-Smart-Home-System
4. optional andere Funktechnologie

Damit ließe sich getrennt messen, wie gut Kandidatenregeln, Featuredefinitionen, Modelle und Cross-Layer-Signaturen tatsächlich übertragen werden.
