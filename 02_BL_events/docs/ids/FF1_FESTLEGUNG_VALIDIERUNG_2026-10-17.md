# Abschließende unabhängige Validierung der Forschungsfragen – Teil 1 (17.10.2026)

**Vorgehen.** Nur Literatur; die Implementierung wurde in dieser Runde nicht
herangezogen. Geprüft am Original: ZLeaks, ZPA, IoTAthena, ChatterHub, HoMonit,
IoTGaze, PINGPONG, Ahsan, Yang, BehavIoT, Z-IoT (Volltext, `archive/`), IoTSpy
(nur Abstract über Semantic-Scholar-API und ZLeaks Tab. 10 S. 18; Volltext IEEE
PIMRC 2020 nicht frei zugänglich); IoTBystander, SeIoT, Chen, Peek-a-Boo, CP-IoT
über die geprüfte Excel v3. Seiten sind PDF-Seiten. [E] experimentell, [A]
Autorenaussage, [eA] eigene Schlussfolgerung. Keine Datei außer diesem Bericht
wurde angelegt oder geändert.

---

## A. Kritische Literatur-Gegenprüfung

### A.1 Gegenprüfung IoTSpy und Z-IoT

| Arbeit | Befund | Gegenbeleg? |
|---|---|---|
| **Z-IoT** (Babun et al. 2020, 8 S.) | Geräteklassen-Fingerprinting aus Inter-Arrival-Times des **Leerlaufverkehrs** (S. 3–4), Zigbee-Testbed 17 Geräte, 7 h Mitschnitt mit RZ-USB/Killerbee, 10-fold CV, Precision 91,2 % (S. 5–6, Tab. III). Keine Ereignisinferenz, kein IP-Verkehr, kein Positionsvergleich. Die Erfassung geschieht nur im Leerlauf, „protecting the sensitive information transmitted during the active state“ (S. 3). | Nein. Bestätigt nur, dass Zigbee-Leerlaufverkehr geräteklassenspezifisch ist (relevant für periodische Berichte als Störquelle). |
| **IoTSpy** (Gu, Fang, Abhishek, Mohapatra 2020) | Laut Abstract: Sniffer außerhalb des Hauses, Paketsequenz-Merkmale zur Ereignisidentifikation, Ableitung von Aktivitäten und Ereignisabhängigkeiten, Evaluation auf SmartThings. Laut ZLeaks Tab. 10 S. 18: 1 Hub, 5 Geräte, NLP auf Framelänge und Richtung, erkennt Ereignis- und Gerätetyp, keine unbekannten Geräte. Gleiche Autorengruppe wie IoTGaze (identische Pipeline „wireless context“). | Nein. Zigbee-Funk allein, keine IP-Sicht. Ob Fehlalarme je Zeit berichtet werden, ist ohne Volltext offen; nach der IoTGaze-Schwesterarbeit (S. 7) unwahrscheinlich. |

Die Einschätzung der Vorlage ist damit bestätigt. Beide Arbeiten verschieben keine
der beiden Fragen.

### A.2 Gegenprüfung der beiden Forschungsrichtungen

| Richtung | Stärkste Belege für Bekanntes | Gegenbelege / Teilaspekte bereits untersucht | Verbleibend offen (innerhalb der Sammlung) | Bewertung |
|---|---|---|---|---|
| **R1 Zuverlässigkeit kontinuierlicher Zigbee-Ereignisinferenz** | HoMonit S. 9 (Burst 1 s), S. 10–11 (Fig. 9a Burst-Schwelle; Inferenz F1 0,98 ZigBee, Precision 1,00, Recall ≥ 0,88 bei Abstand/Wänden; 20-min-Sitzungen, Ereignisabstand 3–10 s) [E]; IoTGaze S. 3 (Sliding Window), S. 7 (eine Woche Realzeit, 98,46 % auf den zehn häufigsten Ereignissen, Konfusionsmatrix Fig. 11e) [E]; ZLeaks S. 8–9, 14–16 (Regeln, Periodik mit TPR 0,998, Tab. 7–8) [E]; PINGPONG S. 11 (FPR 0,25 je 100 Ereignisse; 1 FP je 40 Mio. Pakete) [E]; Ahsan S. 10 [E]; BehavIoT S. 6–7 (99,8 % periodische Flows; FPR 0,09 % der Leerlauf-Ereignisse, IP) [E] | **Quantitativ bereits:** Erkennung je Ereignis auf Zigbee (HoMonit, IoTGaze), Einfluss der Segmentierung (HoMonit Fig. 9a; ChatterHub Fig. 6 S. 9 am IP-Pfad), Signaturkollisionen (ChatterHub Fig. 3 S. 6), Fehlalarme je Pakete/Ereignisse am IP-Pfad (PINGPONG, Ahsan), Periodik als Gerätesignal (ZLeaks, Z-IoT), Retransmissions-Dedup (Chen S. 8, 17). **Nur qualitativ:** Fehlerursachen auf Zigbee („packet loss, unrelated wireless traffic, traffic jam splitting a burst“, HoMonit S. 11; „mainly due to packet loss“, IoTGaze S. 7); Hintergrund wird vor der Inferenz herausgefiltert (HoMonit S. 7 Beacons/ACKs; IoTGaze S. 7 „we remove the unrelated packets“), seine Wirkung auf Fehlalarme nicht gemessen. **Stufen:** Peek-a-Boo definiert vier Stufen, misst die Fortpflanzung nicht (Excel Zeile 7: „Kaskade nicht gemessen“). | (a) Fehlalarme je Beobachtungszeit im Normalbetrieb auf Zigbee-Funk; (b) periodische Statusberichte als Störquelle der Ereigniserkennung (nicht als Signal); (c) Trennung signalbedingter Fehler (mehrdeutige oder unterdrückte Meldungen) von verarbeitungsbedingten (Segmentierung, Klassifikation, Nachverarbeitung); (d) Latenz. | (a) und (d) sind für sich Kat. 5 (fehlende Metriken). Substanz entsteht nur über (c): die Frage, welche Fehler keine Verarbeitung beheben kann, weil die Metadaten die Information nicht tragen. Dann Kat. 2 (moderat). Als „Zuverlässigkeit + Fehler je Stufe“ allein ist R1 als Teilfrage **nicht** gerechtfertigt. |
| **R2 Beobachtungspositionen derselben Meldekette** | BehavIoT S. 7 (SmartThings-Hub FNR 71,88 %: Zigbee-Ereignisse „often indistinguishable from background events that share the same TCP connection“) [E], S. 13 („could incorporate local and non-IP traffic using wireless sniffers … integrate these events“, Future Work) [A]; ChatterHub S. 2–4 (Router/Uplink/ISP), Tab. 5 S. 10 (contact F1 ≤ 0,47) [E]; PINGPONG Tab. IV S. 9–10 (WAN 97,05 % vs. Wi-Fi 97,48 %) [E]; Yang Tab. 2 S. 6 (WiFi ≈ WAN) [E] | **Entscheidende Teilbefunde:** (1) PINGPONG vergleicht bereits die Sichtbarkeit **desselben Ereignisses auf mehreren Pfaden derselben Kette** (Phone-Cloud, Device-Cloud, Phone-Device; Tab. IV S. 9–10) und findet pfadabhängige Trennbarkeit (ON/OFF auf Phone-Device nicht trennbar, S. 10); die Zigbee-Hue-Lampe hinter der Bridge ist auf dem Device-Cloud-Pfad zu 97–100 % sichtbar (S. 10, 13). (2) IoTBystander evaluiert dieselben physischen Ereignisse auf zwei Kanälen je Kanal und fusioniert (Tab. 8 S. 17–19; Excel) → Mehrkanal-Vergleich mit gemeinsamer Referenz ist als **Design** bekannt. (3) Yang S. 7 nennt Subdevice-Status am Gateway als erkennbare Information [A], evaluiert aber nur Hub-eigene Ereignisse (Tab. 2). (4) CP-IoT verfolgt dasselbe Ereignis über Funk-Hops (Excel C6). (5) Peek-a-Boo beobachtet WiFi/Zigbee/BLE getrennt, ohne Fusion. | Niemand beobachtet **vom Sensor ausgehende** Meldungen gleichzeitig am Funk und an den IP-Pfaden des Controllers mit gemeinsamer Referenz. [eA] Die Literatur legt einen Mechanismus nahe, den keine Arbeit prüft: Vom Cloud/Phone **ausgehende** Kommandos sind auf dem Cloud-Pfad gut sichtbar (PINGPONG, Hue 97–100 %), vom **Sensor ausgehende** Meldungen werden vom Hub aggregiert und sind dort schwach sichtbar (BehavIoT 71,88 % FNR, ChatterHub ≤ 0,47). Ob und wie ein Pfad eine Meldung weiterleitet (Richtung, Aggregation, Voraussetzung eines Clients) bestimmt die Erkennbarkeit, nicht die Position als Ort. | Kat. 2 (mittel-hoch), **aber nur** als Frage nach der Meldekette und den Beobachtervoraussetzungen. Als reiner Vergleich „Sniffer vs. Router vs. lokaler Pfad“ wäre R2 nahe an Kat. 4 (neue Hardwarekombination), weil PINGPONG und IoTBystander das Vergleichsdesign bereits liefern. |

### A.3 Antworten auf die Prüffragen der Vorlage

**R1.** (1) Quantitativ untersucht: Erkennung je Ereignis, Segmentierungseffekt,
Signaturkollisionen, IP-Fehlalarme je Pakete. (2) Nur qualitativ: Fehlerursachen
auf Zigbee, Wirkung von Hintergrund/Periodik, Stufenbeiträge. (3) Der Rest ist
überwiegend Metrik-Ergänzung; substanziell wird er erst als Frage nach
signalbedingten gegenüber verarbeitungsbedingten Grenzen. (4) Eine eigenständige
Teilfrage ist nur in dieser Fassung gerechtfertigt. (5) Gegenbelege: ChatterHub
Fig. 3/Fig. 6 (Kollisionen, Segmentierung quantifiziert, IP), BehavIoT (Periodik
und FPR quantifiziert, IP), Peek-a-Boo (Stufen definiert), Chen (Dedup).

**R2.** (1) Nein, nicht derselbe Sensorstrom gleichzeitig auf Funk und IP; wohl
aber dasselbe Aktorereignis auf mehreren IP-Pfaden (PINGPONG) und dieselben
Ereignisse auf zwei physischen Kanälen (IoTBystander). (2) Eigenständig nur als
Meldeketten-Frage; als Hardwarekombination nicht. (3) Ein gemeinsamer Vergleich
liefert, was Einzelanalysen nicht liefern: die Zuordnung derselben Meldung je
Pfad und damit die Trennung von „Pfad trägt die Meldung nicht“ (Aggregation, kein
Client) und „Pfad trägt sie, Signatur ist mehrdeutig“. (4) Ja, zwingend: Die
Literatur definiert Beobachter über ihre Voraussetzungen (PINGPONG WAN/Wi-Fi
S. 3; ChatterHub Router/Uplink/ISP S. 2; HoMonit Sniffer ohne Schlüssel), und der
lokale Pfad ist nur über seine Voraussetzung (authentifizierter Client)
verallgemeinerbar. (5) Fusion ist Kat. 1 als Prinzip (IoTBystander); notwendig ist
nur die Frage, ob die Kombination die signalbedingten Fehler des Funkpfads behebt
oder die Voraussetzungen des zweiten Pfads erbt; als eigener Aspekt optional.

---

## B. Bewertung der FF1-Struktur

| Kriterium | A. Zwei Teilfragen wie vorgeschlagen | B. Eine Hauptfrage mit Aspekten | C. Zwei Teilfragen entlang „Signal“ vs. „Position“ |
|---|---|---|---|
| Eigenständiger Erkenntnisgewinn | FF1.1 in der vorgeschlagenen Fassung überwiegend Kat. 5; FF1.2 gut | ein Gewinn, nicht zwei; ehrlich, aber ohne Prüfbarkeit je Teil | zwei getrennte Gewinne: Grenzen der Information in den Metadaten; Grenzen durch Meldekette und Voraussetzungen |
| Literaturbegründung | FF1.1 moderat (HoMonit, IoTGaze qualitativ); FF1.2 mittel-hoch | identisch mit A, zusammengefasst | FF1.1: HoMonit Tab. 2/S. 9/S. 13, IoTGaze S. 6, ZLeaks Tab. 2–4, ZPA S. 10, HoMonit/IoTGaze Filterung von Periodik; FF1.2: BehavIoT S. 7, 13; PINGPONG Tab. IV; ChatterHub Tab. 5 |
| Offener Bedarf | FF1.1 teils Metriken | gleich | beide Kat. 2 |
| Abgrenzung bekannter Methoden | FF1.1 muss ständig abgrenzen (Stream, Sliding Window, Regeln, Oracle) | leichter | Abgrenzung ist in der Frage angelegt: Technik ist bekannt, gefragt ist die Fehlerursache |
| Überschneidungen | mittel (der Hauptfehler des Stroms erscheint in beiden) | keine | gering: FF1.1 erklärt den Fehler, FF1.2 zeigt, welcher Pfad ihn trägt |
| Gefahr konstruierter Lücken | hoch für FF1.1 („vollständige Evaluation“) | niedrig | niedrig, wenn „ausbleibende Meldungen“ gegen die ZCL-Regel eingeordnet werden (D; vereinbar, nicht erzwungen) |
| Eignung Masterarbeit | üblich | ungewöhnlich, Prüfer erwarten Teilfragen | üblich |

**Urteil:** C. Zwei Teilfragen sind gerechtfertigt, aber nicht entlang „fortlaufend
vs. Position“, sondern entlang „was die Metadaten tragen“ vs. „was der
Beobachtungspfad trägt“. Der fortlaufende Betrieb mit Fehlalarmen je Zeit und
Latenz ist der Evaluationsrahmen der ganzen FF1, keine eigene Frage. Die alte
Zustandsfrage wird nicht wieder eigenständig: Sie ist der wichtigste Einzelfall
von FF1.1 (C), unabhängig von Implementierungsergebnissen begründet über HoMonit
Tab. 2/S. 9 (identische Fingerprints, Zustandsbit) und S. 13 (zustandsbedingte
Signaturänderung), aber als Idee Kat. 1 und daher keine Teilfrage.

---

## C. Empfohlene endgültige FF1-Forschungsfragen

### FF1 (Hauptfrage)

*Mit welcher Zuverlässigkeit lassen sich physische Sensorereignisse eines
hub-basierten Zigbee-Smart-Home-Systems im fortlaufenden Betrieb aus Metadaten
des verschlüsselten Funk- und IP-Verkehrs rekonstruieren, und wodurch wird diese
Rekonstruktion begrenzt: durch die Information, die die Metadaten tragen, oder
durch die Beobachtungsposition und ihre Voraussetzungen?*

Argumentationskette: Ereignisinferenz aus Zigbee- und IP-Metadaten ist Kat. 1
(ZLeaks Tab. 1 S. 8; HoMonit Tab. 2 S. 8; IoTGaze S. 6–7; PINGPONG Tab. IV; ZPA
Tab. 9 S. 14). Die berichteten Güten (F1 0,96–0,99; 98,46 %; 97 %) entstehen in
Sitzungen mit kontrollierten Abständen (HoMonit S. 10: 3–10 s; IoTAthena S. 6:
3–60 s) oder nach Filterung des Hintergrunds (HoMonit S. 7; IoTGaze S. 7); am
IP-Pfad sind Fehlalarme je Pakete etabliert (PINGPONG S. 11; Ahsan S. 10), am
Zigbee-Funk nicht. Die Grenzen werden qualitativ zwei Quellen zugeschrieben:
der Signatur (identische Fingerprints HoMonit Tab. 2; Paare gleicher Länge IoTGaze
S. 6; ET = 1,5 ZLeaks Tab. 3–4) und dem Pfad (Hub aggregiert, BehavIoT S. 7;
Uplink ChatterHub Tab. 5). Beide Quellen wurden nie an denselben Ereignissen
getrennt. Beitrag: eine Antwort, die sagt, welcher Anteil der Fehler im untersuchten
Merkmalsraum nicht trennbar ist und welcher durch Pfadwahl, Voraussetzungen oder
Verarbeitung beeinflussbar ist (eine grundsätzliche Informationsgrenze über
zusätzlichen zulässigen Kontext hinaus erfordert einen eigenen Nachweis). Das geht über eine Implementierungsbeschreibung hinaus, weil
es eine Aussage über die Informationsgrenze von Metadaten ist.

### FF1.1 (Signalbedingte und verarbeitungsbedingte Grenzen im Zigbee-Funk)

*Welche Fehler einer kontinuierlichen Ereignisrekonstruktion aus verschlüsseltem
Zigbee-Funk sind in den Metadaten selbst angelegt, weil Meldungen mehrdeutig
sind, zustandsbedingt ausbleiben oder periodischen Statusberichten gleichen, und
welche entstehen erst durch Segmentierung, Klassifikation und Nachverarbeitung,
gemessen an Erkennung je Ereignisklasse, Fehlalarmen je Beobachtungszeit und
Latenz im Normalbetrieb?*

1. **Forschungsstand:** Open/Closed derselben Sensoren haben identische
   Fingerprints (HoMonit Tab. 2 S. 8 „54↑“/„54↑“; ZLeaks ET = 1,5 Tab. 3–4
   S. 13; ZPA S. 10 [A]); Paare gleicher Länge werden über ein Zustandsbit
   getrennt (HoMonit S. 9; IoTGaze S. 6) [A/E]; ein Vorzustand kann die Signatur
   eines Kommandos verändern (HoMonit S. 13 Tab. 5, n = 2) [E]; periodische
   Berichte sind geräte- und intervallspezifisch (ZLeaks Tab. 7 S. 15, TPR 0,998;
   Z-IoT S. 5–6) [E] und werden vor der Ereignisinferenz entfernt (HoMonit S. 7;
   IoTGaze S. 7) [A]; Fehlerursachen auf Zigbee werden qualitativ genannt
   (HoMonit S. 11; IoTGaze S. 7) [A].
2. **Gegenbelege:** Segmentierungseffekt quantifiziert (HoMonit Fig. 9a S. 11;
   ChatterHub Fig. 6 S. 9, IP); Kollisionen quantifiziert (ChatterHub Fig. 3 S. 6,
   IP); Stufenmodell vorhanden (Peek-a-Boo, ohne Fortpflanzung); IP-Fehlalarme je
   Pakete (PINGPONG S. 11, Ahsan S. 10); Periodik-Anteil und FPR am IP-Pfad
   (BehavIoT S. 6–7).
3. **Verbleibend:** keine Trennung signalbedingter von verarbeitungsbedingten
   Fehlern auf Zigbee; keine Fehlalarme je Zeit im Normalbetrieb mit periodischen
   Berichten als Störquelle; keine Quantifizierung, wie oft das Zustandsbit
   versagt, wenn eine Meldung zustandsbedingt ausbleibt.
4. **Relevanz:** Entscheidet, ob bessere Modelle helfen können (Verarbeitung) oder
   nicht (Signal); gibt dem IDS-Teil die Fehlerstruktur, die er propagiert
   (Distinguishability-Argument, Khan 2024 S. 25).
5. **Frage:** wie oben.
6. **Erkenntnisbeitrag:** eine Fehlerzerlegung mit der Aussage „diese Verwechslung
   ist signalbedingt, jene verarbeitungsbedingt“, und eine Fehlalarmrate je Zeit
   im Normalbetrieb für Zigbee-Funk, die es in der Sammlung nicht gibt.
   Einschränkung, die zu benennen ist: Das zustandsbedingte Ausbleiben einer
   Meldung ist mit der ZCL-Regel vereinbar (8.2.2.3.1.6), aber Bosch-Verhalten;
   „signalbedingt“ meint Mehrdeutigkeit im untersuchten Merkmalsraum, nicht eine
   bewiesene grundsätzliche Informationsgrenze (Korrektur 17.10.2026).

### FF1.2 (Meldekette, Beobachtungsposition und Voraussetzungen)

*Wie verändert sich die Erkennbarkeit derselben, vom Sensor ausgehenden
Meldungen entlang der Meldekette eines Smart-Home-Controllers (Zigbee-Funk,
Cloud-Pfad, lokaler Client-Pfad), welche Beobachtervoraussetzungen (Schlüsselbesitz,
Betriebszustand von App und Client) sind je Position erforderlich, und behebt
eine Kombination der Positionen die signalbedingten Fehler des Funkpfads oder
übernimmt sie dessen Voraussetzungen?*

1. **Forschungsstand:** IP-Positionen sind gleichwertig (PINGPONG Tab. IV S. 9–10;
   Yang Tab. 2 S. 6) [E]; dasselbe Aktorereignis ist auf mehreren Pfaden derselben
   Kette unterschiedlich trennbar (PINGPONG S. 10) [E]; eine Zigbee-Lampe hinter
   der Bridge ist auf dem Cloud-Pfad zu 97–100 % sichtbar (PINGPONG S. 10, 13)
   [E]; vom Sensor ausgehende Meldungen hinter einem Hub sind am IP-Pfad schwach
   sichtbar (BehavIoT S. 7 FNR 71,88 %; ChatterHub Tab. 5 S. 10 F1 ≤ 0,47) [E];
   Mehrkanalbeobachtung derselben Ereignisse mit Fusion ist als Design bekannt
   (IoTBystander Tab. 8 S. 17–19) [E]; Beobachter werden über Voraussetzungen
   definiert (PINGPONG S. 3; ChatterHub S. 2; HoMonit ohne Schlüssel) [A].
2. **Gegenbelege:** PINGPONG (mehrere IP-Pfade derselben Kette), IoTBystander
   (zwei Kanäle, Fusion), CP-IoT (Funk-Hops), Yang S. 7 (Subdevice-Status am
   Gateway als erkennbar genannt, nicht evaluiert).
3. **Verbleibend:** kein Vergleich vom Sensor ausgehender Meldungen am Funk und an
   den IP-Pfaden des Controllers mit gemeinsamer Referenz (BehavIoT S. 13 als
   Future Work); keine Prüfung, ob die Sichtbarkeit je Pfad von Richtung und
   Aggregation der Meldekette und vom Client-Zustand abhängt [eA aus 1].
4. **Relevanz:** Für Angreifer- und Verteidigermodelle entscheidet, welche
   Position Sensormeldungen überhaupt trägt und unter welcher Voraussetzung; für
   den IDS-Teil ist das die Beobachtbarkeit je Position.
5. **Frage:** wie oben.
6. **Erkenntnisbeitrag:** eine Aussage über die Meldekette (Ursprung am Sensor,
   Aggregation durch den Controller, Weiterleitung an einen Client), die erklärt,
   warum derselbe Controller auf einem Pfad fast alles und auf einem anderen fast
   nichts preisgibt, statt einer Zahlentabelle je Hardwareposition. Keine
   Neuheitsbehauptung für „Mehrkanal“ oder „Fusion“.

**Nicht als Teilfrage:** Zustandsabhängigkeit (Einzelfall in FF1.1), Regel vs.
ML (Verfahrensvergleich innerhalb FF1.1), Oracle-Fenster vs. Strom
(Evaluationsinstrument), Fusion (Teilaspekt FF1.2), Generalisierung (Grenzen).

---

## D. Offene Literaturfragen (nur entscheidende)

1. **ZCL-Spezifikation IAS Zone (Zone Status Change Notification).** Erledigt
   17.10.2026 (FF1_ABSCHLUSS A): Eine Bitänderung löst eine Notification aus
   (8.2.2.3.1.6, PDF 534), periodische Notifications sind zulässig (8.2.2.1.1.3.1);
   das Ausbleiben der zweiten Meldung ist standardkonformes Bosch-Verhalten, keine
   Spezifikationsfolge, und nicht auf andere Sensoren zu übertragen.
2. **IoTSpy-Volltext** (nur falls über Hochschulzugang verfügbar): prüfen, ob
   Fehlalarme je Zeit oder eine IP-Sicht enthalten sind. Nach Abstract und ZLeaks
   Tab. 10 nicht zu erwarten; nicht entscheidend.

Alles Übrige ist geschlossen: Die Mehrpfad-Teilbefunde (PINGPONG Tab. IV,
IoTBystander) sind gelesen und in die Formulierung von FF1.2 eingearbeitet.

---

## E. Klare Entscheidung

Teil 1 kann wissenschaftlich fundiert festgelegt werden, **mit einer inhaltlichen
Änderung** gegenüber dem Vorschlag: Die Teilung läuft nicht entlang „fortlaufend
vs. Position“, sondern entlang „signalbedingte Grenzen der Metadaten“ (FF1.1) vs.
„Meldekette, Position und Voraussetzungen“ (FF1.2); der fortlaufende Betrieb mit
Fehlalarmen je Zeit und Latenz ist der gemeinsame Evaluationsrahmen. Grund: In der
vorgeschlagenen Fassung wäre FF1.1 überwiegend eine Metrik-Ergänzung bekannter
Verfahren (Kat. 5), und FF1.2 ohne die Meldeketten-Frage nahe an einer neuen
Hardwarekombination, weil PINGPONG (mehrere Pfade derselben Kette) und
IoTBystander (zwei Kanäle mit Fusion) das Vergleichsdesign bereits vorwegnehmen.
Mit der Umformulierung sind beide Teilfragen Kat. 2, mit Belegketten aus der
Sammlung und ohne Neuheitsanspruch für Technik oder Design. Die Zustandsfrage bleibt
Einzelfall von FF1.1. Vor der endgültigen Festlegung ist nur Punkt D.1 zu schließen.
