# Masterarbeit – Prüf- und Versuchsplan zur zustandsbasierten Nachklassifikation N2

**Stand:** 19.10.2026  
**Status:** Diskussions- und Prüfvorlage, **kein** verabschiedetes Forschungsdesign und **kein** validiertes Ergebnis  
**Adressat:** Claude mit Zugriff auf Masterarbeits-Repository, aktuelle Literaturübersicht, Originalpaper, Forschungsfragen und Auswertungen

> **Zentrale Arbeitsanweisung:** Behandle dieses Dokument als **kritisch zu prüfende Hypothesensammlung**, nicht als Auftrag, die Methode zu rechtfertigen. Stelle auch die Sinnhaftigkeit des ganzen Vorhabens infrage. Wenn der zusätzliche wissenschaftliche Erkenntnisgewinn gering, nicht sauber belegbar oder für die verbleibende Masterarbeitszeit unverhältnismäßig ist, empfehle ausdrücklich, **keine** zusätzlichen Experimente durchzuführen. Widersprich allen Annahmen und Empfehlungen in diesem Dokument, wenn Repository, Daten, Originalpublikationen oder Methodik dagegensprechen.

## 1. Anlass und Fragestellung

Im aktuellen schlüssellosen Zigbee-Klassifikator sind bestimmte Ereignisse des **Bosch Tür-/Fensterkontakts II Plus mit integriertem Erschütterungssensor** schwer unterscheidbar. Bei `window_open` und `window_close` können ein Kontaktwechsel und eine Erschütterungsanzeige zu zwei beobachteten **52-Byte-Frames** führen. Ist der Erschütterungsalarm noch aktiv, erscheint teilweise nur ein 52-Byte-Frame. Innerhalb des bisherigen isolierten Ereignisfensters ähneln sich dann `window_open`, `window_close`, `shock` und ggf. weitere Statusmeldungen stark.

**Wichtig:** Die 52 Byte sind ein Befund der aktuellen Aufnahme-/Extraktionsumgebung, keine von der Zigbee-Spezifikation vorgegebene Länge jeder IAS-Zone-Meldung. Die Bedeutung der Alarmbits, die genaue Timerlogik und die Ableitung von `folge_restore` aus schlüssellosen Metadaten müssen anhand der echten Daten geprüft werden.

**Arbeitshypothese:** Die Klassentrennung ist nicht ausschließlich ein Problem der im 5-s-Fenster gewählten Features. Zusätzliche **Vergangenheits- und Zustandsinformation** könnte bei bestimmten Ereignisfolgen eine vorher nicht mögliche Unterscheidung erlauben. Ein späteres Restore-Ereignis könnte ebenfalls nützlich sein, erwies sich im bisherigen Test aber nicht als robuster Zusatznutzen.

**Eigentliche Frage dieses Dokuments:** Stärkt die experimentelle Untersuchung solcher Bedingungen und Grenzen den **eigenständigen empirischen Beitrag** der Masterarbeit – gemessen am vorhandenen Stand der Forschung und den tatsächlichen Forschungsfragen – oder ist N2 lediglich eine nützliche, aber wissenschaftlich nachrangige Implementierungsverbesserung?

## 2. Bisheriger N2-Test: Befund, nicht Validierung

Vom vorangegangenen Claude-Test **berichtet** (hier nicht unabhängig gegen Skript und CSV nachgerechnet): 336 bewertete Roots; bestehende gepoolte LR-OOF-Prognosen; Entwicklungsmaterial; keine unabhängige N2-Testmenge. Keine Repository-Änderung, kein neues ML-Training, keine Nutzung von GEN/COMBI im Test laut Bericht.

| Variante | Accuracy | Macro-F1 | Recall `window_close` | Recall `window_open` | Recall `shock` | Restore unterdrückt | Neue Fehler | Verzögerung |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| N0b = LR + bestehendes B1 | 0,801 | 0,807 | 0,612 | 0,898 | 0,900 | 101/118 | Referenz | 4,6 s |
| N1 = nur zukünftiges Restore | 0,872 | 0,872 | 0,959 | 0,898 | 0,720 | 118/118 | 14 | bis 33,6 s |
| **N2 = nur vergangener Zustand** | **0,905** | **0,905** | **0,959** | **0,898** | **0,920** | **118/118** | **0** | **4,6 s** |
| N3 = Zustand + Zukunft | 0,899 | 0,892 | 0,959 | 0,918 | 0,880 | 118/118 | 7 | bis 33,6 s |

Berichtete N2-Mechanik: pro Sensor mutmaßlich aktiven Erschütterungsalarm und Kontaktparität seit einem identifizierten Doppelframe mitführen; Einzelframe während aktiven Alarms als Kontaktwechsel behandeln und Richtung aus der Parität ableiten; Einzelframe ca. 29,9–33,6 s nach Auslöser als Rückstellung einordnen; Kontaktwechsel aktualisiert das Zeitmodell; ansonsten ursprüngliche LR-Vorhersage verwenden. Exakte Implementation **nicht** allein aus dieser Paraphrase ableiten: `nachklass/nachklassifikation_test.py` und `ergebnis_varianten.csv` im bisherigen Scratchpad sowie aktuelle B1-Implementierung selbst prüfen.

**Grenzen aus dem Testbericht:**

- Alle Fensterruns beginnen offenbar mit einem Doppelframe-Open, wodurch die Initialisierung ungewöhnlich einfach wird. Bei mitten im Betrieb beginnender Beobachtung kann der absolute Zustand unbekannt bleiben.
- Ein verpasster oder falsch zugeordneter Kontaktwechsel kann die Parität und Folgevorhersagen verfälschen. Berichtet: ein solcher Fall; angegebener Sniffer-Verlust etwa 0,4 % – Definition und Messbasis prüfen.
- Drei sanfte `window_open` ohne Erschütterung bleiben als `shock` fehlklassifiziert.
- Zwei-Stunden-Berichte bleiben FP-Quelle; genannt: 18 Berichte sowie zwei Fälle ohne Referenz. Metrikdefinition und Nenner prüfen.
- Ein wiederholter physischer Shock während der aktiven Erschütterungsphase wurde bisher **nicht direkt** experimentell untersucht.
- Einzelframe-Close-Fälle folgen im bisherigen Versuchsplan begrenzten Haltezeiten (5/15/28 s); Shock-Abstände liegen überwiegend weit auseinander.
- Die OOF-Eigenschaft der *ursprünglichen LR-Prognosen* ist **keine OOF-Validierung** der nachträglich entwickelten N2-Logik.

**Zwingend prüfen:** Sind die genannten Zeitgrenzen tatsächlich „eingefrorene B1-Grenzen“? Sind sie Daten-/Versuchsplan-Proxies? Werden Roots nach dem Unterdrücken von `folge_restore` korrekt und für N0/N2 gleich gezählt, oder ist eine Metrik durch veränderte Fallmenge begünstigt? Führt N2 nur Umklassifikation/Unterdrückung aus oder erkennt es neue physische Ereignisse? Wurden Zustände und Start-Labels irgendwo implizit mit Ground Truth initialisiert? Kann ein Beobachter die postulierten Doppelframes überhaupt **schlüssellos** eindeutig als `open` identifizieren?

## 3. Vorhandenes Testbed und strikt getrennte Wissensstände

Nach bisherigem Projektstand: **ein** Bosch Smart Home Controller II, **ein** Bosch Tür-/Fensterkontakt II Plus (Kontakt + Erschütterung) und **ein** Bewegungsmelder, Raspberry Pi mit Funk-/Netzmitschnitten, nRF52840 auf Zigbee-Kanal 11; passiver Zigbee-Kanal **A1** ohne Netzwerkschlüssel; IP-Beobachtungspfade u. a. Cloud-TLS **A2** und lokaler autorisierter TLS-API-Client **A3** unter separaten Beobachtervoraussetzungen. A–D bezeichnen verschiedene App-/Client-Konfigurationen. Prüfe aktuell gültige Benennungen, Codepfade und Bedingungen im Repository.

**Daten- und Rollenregel:**

- **Zum Klassifizieren erlaubt:** ausschließlich die dem festgelegten Beobachter im Zielbetrieb tatsächlich vorliegenden schlüssellosen Metadaten, deren zeitliche Folge und daraus kausal ableitbare Zustände.
- **Nur als Bewertungsreferenz erlaubt:** entschlüsselter Zigbee-`ZoneStatus`, API-Klartext, manuelle Ereignisprotokolle, Versuchsskripte/Trial-Identitäten, Dateinamen mit Klasse, physische Anfangszustände, soweit der Angreifer sie nicht selbst sehen kann.
- Die Aussage „Restore erkannt“ ist **nicht** automatisch ein zulässiges Eingabemerkmal, solange die Erkennung aus passiv sichtbaren Metadaten nicht demonstriert ist.
- Kein zweiter identischer Fensterkontakt vorhanden; „zwei Fensterkontakte gleichzeitig testen“ ist ohne neue Hardware **keine** realistisch verfügbare Mindestanforderung.

**Trenne zwei Zielgrößen:** (a) korrekte Zuordnung *beobachteter Kandidaten* zu Klassen und (b) *vollständige Erkennung aller physischen Aktionen*. Wenn ein zweiter Shock während aktivem Alarm tatsächlich **keinen** unterscheidbaren Frame erzeugt, kann ein auf Ereigniskandidaten beschränkter Klassifikator diesen Vorgang nicht einfach durch bessere Klassifikation „finden“. Diese Beobachtbarkeitsgrenze muss separat berichtet werden.

## 4. Abgleich mit Literatur und Forschungsfragen – vorläufige Hypothesen

### 4.1 Literatur: mögliche Gegenbelege, die explizit geprüft werden müssen

| Arbeit / Bereich | Vorläufige Relevanz | Kritische Prüfaufgabe für Claude |
|---|---|---|
| **HoMonit (2018)** | Bereits zustandsbasierte Trennung gleichartiger verschlüsselter On/Off-Fingerprints mittels Gerätezustand | Originalpaper und Implementationsdetails lesen: Ist N2 methodisch nur eine gerätespezifische Anwendung? Welche Voraussetzungen, Startzustände und Fehlerrobustheit wurden dort bereits untersucht? **Keine Neuheit des Zustandsbits behaupten.** |
| **ZLeaks (2022)** | Zustandsrichtung aus verschlüsselten Zigbee-Metadaten teils nicht getrennt | Prüfen, *welche* Ereignisse tatsächlich getrennt/nicht getrennt und welche Metriken verwendet wurden; nicht pauschal „Open/Close unmöglich“ behaupten. |
| **ZPA (2023)** | Unterscheidet bei bestimmten Türsensoren Zustandsänderung, nicht deren Richtung | Genaue Geräteklassen, Segmentierung/Oracle-Annahmen und Ergebnisse gegenlesen; berichtete Gesamtleistung nicht fälschlich als Open-vs-Close-Leistung interpretieren. |
| **IoTGaze, IoTAthena, PINGPONG, weitere passende Papers aus Excel** | Ereignissequenzen, Signaturen, Stream-Bewertung, Regel/ML | Prüfen, welche zeit-/zustandsabhängigen Verfahren und Robustheitstests bereits vorliegen; weitere direkte Gegenbelege aktiv suchen, statt selektiv die Lücke zu bestätigen. |
| **Zigbee ZCL/IAS Zone und gerätespezifische Dokumentation** | Gleich lange verschlüsselte Meldungen können unterschiedliche Statusbits enthalten | Standardisierte Felder von *Bosch-spezifischem* Bit-Mapping und Timerverhalten trennen; keine unbewiesene Silent-Reset-Behauptung als Protokollfakt übernehmen. |

Nutze die **aktuellste** Literatur-Excel (u. a. `related_work_literaturuebersicht_IDS_classifier_geprueft_v3_2026-10-17.xlsx`), `LITERATURSYNTHESE_FORSCHUNGSFRAGEN_2026-10-17_v3.md`, die aktuellen Forschungsfragen, Paper-PDFs und ggf. neuere einschlägige Originalveröffentlichungen. **Die Excel und frühere Synthesen sind Sekundärnotizen, keine Autorität über die Primärtexte.** Prüfe den tatsächlichen Versionsstand und gib konkrete Belege (Publikation, Abschnitt/Seite, Autorenaussage vs. Experiment vs. eigene Schlussfolgerung).

**Explizite Gegenfrage:** Ist die postulierte „Forschungslücke“ bereits durch HoMonit oder andere Arbeiten hinreichend abgedeckt? Bleibt nur eine Bosch-spezifische technische Verbesserung? Wenn ja, offen sagen. Nicht aus „noch nicht genau mit meinem Gerät getestet“ automatisch eine allgemein wissenschaftlich offene Lücke machen.

### 4.2 Forschungsfragen: tatsächliche Passung kritisch prüfen

Bisherige **Arbeitsfassungen**, nicht als endgültig eingefroren voraussetzen:

- **FF1:** Unter welchen Betriebs- und Beobachtungsbedingungen und mit welcher Zuverlässigkeit lassen sich ausgewählte Smart-Home-Sensorereignisse anhand verschlüsselter Zigbee- und Ethernet-Metadaten erkennen?
- **FF1.1:** Welche ereignisspezifischen Metadatenmuster lassen sich identifizieren, und welche Grenzen ergeben sich bei der Unterscheidung von Sensoraktionen in Abhängigkeit vom Sensorzustand und zeitlichen Ereigniskontext?
- **FF1.2:** Wie unterscheiden sich regelbasierte und ML-basierte Verfahren bei der Klassifikation lokalisierter Ereignisse und bei der vollständigen Erkennung im kontinuierlichen Zigbee-Verkehr hinsichtlich Erkennungsleistung, Fehlalarmen und Fehlerursachen?
- **FF1.3:** Wie unterscheiden sich Erkennbarkeit, Verfügbarkeit und erforderliche Beobachtervoraussetzungen zwischen Zigbee-Funk, Cloud-Kommunikation und lokalem TLS-Verkehr, und welchen zusätzlichen Nutzen bietet deren Kombination?
- **FF2.3 (IDS, je nach neuestem Wortlaut):** Einfluss von Fehlern der vorgeschalteten Ereignisinferenz auf Konsistenz-/IDS-Entscheidungen; Abgleich mit Oracle bzw. gezieltem Komponenten-Tausch.

**Vorläufige Einschätzung, die Claude widerlegen dürfen soll:** N2 berührt **FF1.1 unmittelbar**, FF1.2 durch Vergleich eines zustandsbehafteten Nachverarbeitungsschritts mit der Baseline, FF2.3 **nur dann**, wenn tatsächlich dessen Wirkung auf spätere IDS-Entscheidungen evaluiert wird; FF1.3 kaum. Unterscheide „mehr Accuracy“ von „zusätzlichem Forschungswissen über Informationsgrenzen, Initialisierung und Fehlermodi“.

**Erforderliche Bewertung pro FF:** (1) Forschungsbedarf nach Originalquellen? (2) welche konkrete Teilbehauptung neu bzw. nur überprüft? (3) mit diesem Testbed und Zeitbudget beantwortbar? (4) was wäre ein mögliches negatives, dennoch informatives Ergebnis? (5) Wie viel trägt die N2-Studie gegenüber den bereits vorhandenen Ergebnissen tatsächlich bei? Falls vorhandene FF umformuliert werden müssten, nur begründet vorschlagen; nicht die Fragen nachträglich auf ein erwünschtes N2-Ergebnis zuschneiden.

## 5. Kandidaten für einen eigenständigen *empirischen* Beitrag

**Nicht** behaupten: neuer Algorithmus; erstmalige Zustandsrekonstruktion; allgemein gültige Lösung für verschlüsseltes Zigbee; nachgewiesene Übertragbarkeit auf andere Firmware, Montageorte, Sensoren oder Installationen.

**Möglicherweise belegbar – erst nach geeigneten Tests:**

1. Quantifizierung, unter welchen konkreten Sensor- und Beobachtungsbedingungen ein isolierter Metadatenklassifikator scheitert, während ein schlüsselloses Zustandsmodell einen Teil der Fälle korrekt rekonstruieren kann.
2. Direkter experimenteller Test der Annahmen über Erschütterungsalarm, Cooldown, wiederholte Auslösung und Restore-Verhalten eines kombinierten Kontakt-/Erschütterungssensors.
3. Messung der **Grenzen** von Zustandstracking: unbekannter Startzustand, ausgelassene/falsch klassifizierte Statusmeldungen, sanftes Öffnen ohne Erschütterung, zeitlich überlappende Ereignisse und ggf. Recovery.
4. Gepaarter N0b-vs.-N2-Vergleich auf **wirklich neuen, nicht zur Methodenwahl benutzten Runs** mit verschiedenen Ereignisabständen; neben Qualitätsgewinn auch Fehlalarme, Abstention/`unknown` und Latenz berichten.
5. **Optional:** Quantifizieren, ob ein N2-bereinigter A1-Ereignisstrom zu anderen Entscheidungen des späteren A1↔A3-Konsistenzprüfers führt (FF2.3). Bessere Klassifikation allein ist **kein** Nachweis besserer IDS-Erkennung.

Ein **negativer Befund** (z. B. N2 profitiert nur vom bekannten Startzustand und vom Trial-Raster, fällt bei echten Neuaufnahmen auseinander oder erzeugt nach Paketverlust lange Fehlerketten) ist ebenfalls ein relevanter empirischer Beitrag, sofern sauber untersucht und offengelegt. Er wäre ggf. wichtiger als die ursprünglichen 0,905 Accuracy.

## 6. Kritischer Prüfprozess für Claude – zuerst Entscheidung, erst dann Experimentplan

### Phase 0: Bestandsaufnahme (nur lesen)

- Aktuelle Forschungsfragen, Literatur-Excel, `LITERATURSYNTHESE`-Versionen, relevante Originalpaper und `FF1_TECHNISCHE_BESTANDSAUFNAHME` identifizieren. Versionskonflikte benennen.
- N0b/N1/N2/N3-Scratch-Code, CSVs und den tatsächlichen Ausführungspfad reproduzierbar prüfen; falls Scratchpad nicht verfügbar ist, dies klar sagen und keine angeblich verifizierten Resultate behaupten.
- Anhand echten Codes feststellen: Klassen, Zeitanker, Kandidatengenerator, B1, OOF-Folds, Zustandsinitialisierung, Restore-Logik, Reihenfolge/Sitzungsgrenzen, Eingabefeatures und Quellen der Labels. Laufzeit-Perspektive des Angreifers **an jeder Regel** prüfen.
- Prüfen, ob B1/N2 den Kandidatenstrom verändert und ob sich Nenner durch Restore-Unterdrückung ändern. N0 und N2 auf *derselben physisch begründeten Referenzmenge* vergleichbar machen.
- In der Ausgabe klar markieren: **belegt / plausibel, aber ungeprüft / widerlegt / nicht beurteilbar**.

### Phase 1: Literatur- und Forschungsfragen-Abgleich – **Go/No-Go**

Bevor neue Aufnahmen empfohlen werden, diese Fragen beantworten:

1. Ist eine **wirklich offene, testbare empirische Frage** identifizierbar, die nicht lediglich „HoMonit auf Bosch implementieren“ lautet?
2. Liefert N2 gegenüber den vorhandenen FF1.1-Stratifizierungen und vorhandenen Fehleranalysen **zusätzliche** Erkenntnis, die den Aufwand wert ist?
3. Werden alternative einfache Erklärungen ausreichend kontrolliert (Versuchsplan-Zeitmuster, Beginn mit Doppel-Open, Restore-Timing, Klassendefinition, GT-Leakage)?
4. Kann bei verfügbarer Hardware und verbleibender Zeit ein fairer unabhängiger Test gelingen? Ist das Testbed nur zu begrenzten Aussagen geeignet?
5. Steht der Nutzen für FF1.1 gegen die Priorität des noch offenen IDS-Teils (FF2) in einem sinnvollen Verhältnis?

**Erlaubte Ergebnisse:** **GO** (mit enger, begründeter Fragestellung), **NUR DISKUSSION/AUSBLICK** (kein zusätzlicher Versuchsaufwand), **NO-GO** (kein wissenschaftlicher Mehrwert bzw. methodisch nicht sauber testbar). Kein impliziter Zwang zu GO.

### Phase 2: Falls GO – Vorprüfung des Gerätemodells (explorativ)

**Pilot, der offen als Methodenentwicklung gilt und nicht als unabhängiger Holdout ausgegeben wird:**

- **Wiederholter Shock innerhalb aktiver Haltezeit:** z. B. erste physische Erschütterung, zweite nach 10/20 s; Variationen und ggf. vorherige Kontaktwechsel. Prüfen, ob zusätzliche Statusframes entstehen und wann tatsächlich eine Rückstellung folgt.
- **Kontaktwechsel während aktiven Erschütterungsalarms:** Öffnen/Schließen mit wechselnden Abständen; prüfen, ob und wann durch Kontaktbewegung eine zusätzliche Erschütterung ausgelöst wird. Sanfte Betätigung als Gegenkontrolle.
- **Schlüssellose Beobachtbarkeit:** Mit Ground Truth **nachträglich** kontrollieren, welchen der beobachteten gleich langen Frames der Kandidatenstrom überhaupt zuordnen konnte. Trennung von Shock, Kontakt, Restore und periodischem Bericht prüfen.
- Echte Geräte-Zeitstempel, eventuelle Uhrdrift und Sniffer-Verluste untersuchen. Kein Interpretieren eines ausbleibenden Sniffer-Frames als definitiv „nicht gesendet“, ohne Erfassungsqualität zu berücksichtigen.

Falls das Pilot-Modell eine zentrale Annahme von N2 widerlegt, **nicht** stillschweigend weiteroptimieren: Ursache analysieren, Methode neu festlegen oder N2 als gescheitert dokumentieren. Änderungen **nach** dem Pilot machen spätere, neue Bestätigungsdaten erforderlich.

### Phase 3: Falls weiter sinnvoll – **vorab festgeschriebener** unabhängiger Vergleich

**Zuerst schriftlich einfrieren:** N0b und N2, Modell-/Feature-Stand, B1-/N2-Regeln samt Schwellen, Start-/Reset- und Recovery-Strategie, `unknown`-Policy, Umgang mit unerkannten physischen Ereignissen, Kandidatendefinition, Auswertungsschema, Run-Grenzen und Ausschlusskriterien. Versions-/Code-Hashes, Aufnahmedatum und Gerätefirmware dokumentieren. Keine Holdout-Einsicht zur Nachjustierung.

**Kernbedingungen (nach Testbarkeit und Priorität):**

| Block | Variation / Kontrollfrage | Zweck | Methodische Besonderheit |
|---|---|---|---|
| **A – neue Haltezeiten** | Neue, nicht nur bisherige 5/15/28/40/120-s-Raster; z. B. um 10/20/35/60 s, Reihenfolge und Pausen variieren | Prüfen, ob Verbesserung über Trialschema hinausgeht | Haltezeiten/Montage- und Auslöseart protokollieren; mehrere **unabhängige Runs**, nicht nur mehr Trials in einem Run |
| **B – Shock-Cooldown** | Mehrfach-Shock in unter 30 s sowie Shock↔Kontaktwechsel-Folgen | Kernannahme zu Alarm2, fehlenden Folgeframes und Reset falsifizierbar machen | Physische Aktion separat zählen, auch wenn kein Frame sichtbar; Pilot-Erkenntnisse vs. Bestätigung getrennt halten |
| **C – unbekannter Start** | Aufnahmen mitten in geöffnetem Fenster/aktivem Alarm beginnen; zusätzlich Offline-Schnitte an neuen vollständigen Logs | Anfangszustand, `unknown`-Abdeckung, Synchronisierung | Offline-Schnitt ist **Robustheitstest**, keine neue unabhängige Feldaufnahme; keine GT-Injektion zur Initialisierung |
| **D – Verlust/Mehrdeutigkeit** | Sanftes Open/Close ohne Shock; auf **Kopien** vollständiger neuer Mitschnitte ausgewählte relevante Frames entfernen | Paritätsfehler, Fehlerfortpflanzung und Recovery | Simulierter Verlust ≠ experimentell gemessener Funkverlust; Art und Zeitpunkt der Manipulation offenlegen |

**Umfang:** Früherer grober Arbeitswert von etwa 100–150 physischen Aktionen ist **keine begründete Power-Berechnung** und keine feste Mindestanforderung. Claude soll einen zeitlich machbaren Versuchsplan mit *Anzahl unabhängiger Runs und Anzahl der kritischen Fälle je Bedingung* vorschlagen, erwartete Präzision/Konfidenzintervalle darstellen und bei kleinen Zahlen ausdrücklich nur explorative Aussagen zulassen. Zeit zwischen Aktionen teilweise randomisieren, ohne die physische Versuchskontrolle zu verlieren.

**Sauberer Split:** Pilot-/Entwicklungsdaten dürfen Regeln beeinflussen; ein *danach separat aufgenommenes und nicht eingesehenes Bestätigungsset* nicht. GEN/COMBI und schon betrachtete/mitentwickelte Runs nicht als unabhängig/blind bezeichnen. Wenn während des Bestätigungstests ein Problem sichtbar wird: Ergebnis dokumentieren, aber nicht am selben Satz nachbessern und ihn danach erneut als unabhängige Bestätigung ausgeben.

### Phase 4: Auswertung – Nicht nur Accuracy

**Mindestens berichten:**

- Gepaarte **N0b vs. N2**-Metriken auf identischen Testereignissen: Klassen-Precision/-Recall/-F1, Macro-F1, Accuracy und Konfusionsmatrizen.
- **Anzahl und Typ korrigierter sowie neu eingeführter Fehler** – insbesondere `window_close`, `window_open`, `shock`, `folge_restore`, Zwei-Stunden-Bericht.
- Physische Ereignisse insgesamt; Kandidaten gefunden/verpasst; Kandidatenklassen; Meldungen korrekt herausgefiltert; `unknown`-Anzahl; **Coverage** plus Qualitätsmetriken auf entschiedenen *und* allen Fällen. „118 Restores unterdrückt“ ist nicht gleichbedeutend mit 118 zusätzlich korrekt klassifizierten physischen Handlungen.
- Falschalarme **pro Stunde** über repräsentative Normal- und Langzeitabschnitte, wenn echte Stream-Erkennung bewertet wird; nicht nur Oracle-/vorsegmentierte Event-Windows.
- Zeit bis erster Prognose, bis zu einer ggf. revidierten Prognose, und kausale Verfügbarkeit der verwendeten Information. N2 darf nur als **ohne Zukunftsblick** gelten, wenn Implementierung das tatsächlich erfüllt.
- Ergebnisse **stratifiziert** nach vorherigem Erschütterungszustand, Haltezeit, Startzustandskenntnis, Mehrfach-Shock, komplettem/verlorenem Frame, Konfiguration und Run; keine gewichteten Gesamtmetriken als Ersatz für Fehleranalyse.
- Paardifferenzen mit Unsicherheitsintervallen; Abhängigkeit innerhalb eines Runs/Sessions berücksichtigen (z. B. gruppiertes Bootstrap als Kandidat), bei wenigen Runs Präzision nicht überinterpretieren. Kein willkürlicher Signifikanzschwellen-Fetisch.
- Trennung: beobachtbare Statusframes vs. physische Ereignisse ohne Frame. Grenzen der Rekonstruierbarkeit explizit angeben.

Falls ein Ergebnis auf exakt **einem** Gerät, einer Firmware und einem Montageort beruht, die Aussage entsprechend eingrenzen. Konfiguration, Datum und Firmware können miteinander konfundiert sein.

### Phase 5: Verbindung zu FF2.3 (optional, nur bei realistischem Aufwand)

Nur falls IDS bereits sinnvoll vergleichbar implementiert und Daten vorhanden sind: **identische** A1↔A3-Szenarien mit N0b und N2 durchlaufen lassen; gleiche IDS-Regeln und Zuordnungs-/Zeitgrenzen; zusätzlich Oracle als Referenzobergrenze. Berichten, welche A1-Fehler tatsächlich IDS-Fehlalarme oder versäumte Konsistenzalarme verursachen. Andere Pfade dürfen nicht stillschweigend mit zusätzlichem Klartext privilegiert werden. **Keine** IDS-Verbesserung allein aus dem besseren Close-Recall ableiten. FF2.3 nicht als Hauptmotivation für einen zusätzlichen FF1-Datensatz missbrauchen.

## 7. Entscheidungskriterien für den wissenschaftlichen Nutzen

| Möglicher Befund | Tragfähige Aussage | Konsequenz |
|---|---|---|
| N2 verbessert N0b auch in **neuen**, anders strukturierten Runs; Annahmen überprüft | Zustandskontext ist **unter definierten Bedingungen** ein nutzbarer Zusatz zur schlüssellosen Ereignisinferenz in diesem Testbed | Eigenständiger **empirischer Vergleich**, begrenzte FF1.1-Ergänzung; nicht Methoden-Neuheit |
| Verbesserung nur bei bekanntem Start, vollständigen Frames, bestimmten Betätigungen | Bedingungen/Grenzen der Zustandstrennbarkeit sind quantifiziert | Ebenfalls wertvoll, wenn systematisch gemessen; ggf. als Grenzanalyse stärker als als Leistungs-Upgrade |
| N2 profitiert hauptsächlich vom Trial-Raster oder implizitem GT-Wissen | Entwicklungsverbesserung nicht auf reales Angreifermodell übertragbar | Keine Behauptung eines erfolgreichen schlüssellosen Ansatzes; dokumentierte methodische Negativkontrolle |
| Neue Fälle widerlegen Alarm2-/Restore-Modell | Die aus Entwicklung abgeleitete Regel ist nur eingeschränkt gültig | N2 nicht übernehmen; Ursachen und Grenzen offen darstellen |
| Vergleich methodisch unmöglich / kaum zusätzlicher Erkenntnisgewinn gegenüber HoMonit und bestehendem FF1.1 | Nice-to-have oder lokaler Engineering-Fix | Freeze beibehalten, N2 als post-hoc Diskussion/Ausblick, Zeit für FF2 priorisieren |

Wissenschaftlicher Nutzen hängt an einer **klaren Abgrenzung zum Stand der Technik, sauberer Falsifizierbarkeit und unabhängiger Evidenz**, **nicht** daran, dass die Accuracy zwingend über 0,905 liegen muss.

## 8. Gewünschte Antwort von Claude – *vorerst keine Implementierung*

**Arbeite in dieser Reihenfolge und gib ein nachvollziehbares Urteil ab:**

1. **Audit (Faktencheck):** Welche Befunde, Zeitgrenzen und Laufzeit-Annahmen lassen sich aus dem echten Code und den echten Aufnahmen belegen? Welche sind ungeprüft/widerlegt? Wo droht Data Leakage oder Trial-/Run-Proxy-Verhalten?
2. **Literaturgegenprüfung:** Welche Primärarbeiten haben Problem, Zustandslösung, Robustheits-/Initialisierungsproblem bereits untersucht? Nenne Paper, exakte Stellen und was dort tatsächlich gezeigt wurde. Schlage zusätzliche relevante Arbeiten vor, wo echte Lücken bestehen. Widersprich ggf. der bisherigen Excel-Synthese.
3. **FF-/Lücken-Matrix:** Je FF1.1, FF1.2, FF1.3, FF2.3: bereits durch bestehende Arbeit beantwortet? Zusatznutzen N2? potenziell eigenständige neue empirische Aussage? Gegenbelege? Aufwand und Grenzen?
4. **GO / NUR DISKUSSION / NO-GO** für die zusätzliche N2-Studie, mit Priorisierung gegenüber IDS. **Nicht automatisch GO.**
5. **Nur bei GO:** Konkret reduzierter, realistisch durchführbarer Versuchsentwurf mit Aufnahmereihenfolge, Ground-Truth-Plan, Regeln zur Trennung Pilot/Holdout, Kriterien zur Interpretation, grobem Aufwand und expliziten Risiken. Die Blöcke A–D nach wirklichem Mehrwert priorisieren; wenn nötig kleiner planen.
6. **Eindeutiges Fazit:** Was wäre bei positivem **und** negativem Ausgang der eigenständige Erkenntnisbeitrag, den man wissenschaftlich **ohne Neuheitsübertreibung** vertreten könnte?

**Arbeitsregeln:** Vorläufig **nur lesen und kritisch beurteilen**. Keine Änderungen am Repository, keine neuen ML-Trainingsläufe, keine Nachjustierung auf GEN/COMBI oder einem anderen zurückgehaltenen Satz, keine Erfindung von Experimenten oder Messergebnissen. Physische Neuaufnahmen kann Claude nur vorschlagen, nicht als durchgeführt behaupten. Unvollständig belegte Aussagen ausdrücklich als solche kennzeichnen. Bei Widersprüchen Primärdaten/-paper vor alten Zusammenfassungen priorisieren und Konflikte sichtbar machen. Schreibe klar, knapp und belegorientiert; lieber einen überzeugenden NO-GO-Befund als einen künstlich konstruierten Forschungsbeitrag.

---

# TEIL II – N4: Lernende Periodenregel für Zwei-Stunden-Berichte

**Stand der Informationen:** 19.10.2026. **Status:** N4 bisher ausschließlich explorativ auf Entwicklungsdaten getestet, **nicht im Repository implementiert**, **nicht unabhängig validiert**. Der bisherige Event-Classifier-Freeze bleibt bestehen. Die in Teil I festgehaltenen Trennungs-, Holdout- und Vertraulichkeitsregeln gelten unverändert.

> **Zusätzliche kritische Arbeitsanweisung an Claude:** Prüfe N4 zunächst als möglicherweise **rein testbedspezifischen Fehlalarmfilter** und versuche aktiv, den behaupteten Forschungsmehrwert zu widerlegen. Insbesondere sind **Periodizitätserkennung, schlüsselloses Fingerprinting, Timer-basiertes Normalverhalten und Heartbeat-/Liveness-Monitoring nicht neu**. Die Aufgabe besteht darin, allenfalls einen **eng definierten, empirisch nachweisbaren Restbeitrag** gegenüber diesen Vorarbeiten zu identifizieren. Falls dieser zusätzliche Erkenntnisgewinn ausbleibt, bewerte N4 ausdrücklich als **Nice-to-have** für die konkrete Bosch-Implementierung und rate von einem eigenen größeren Forschungsexperiment ab. Gehe nicht davon aus, dass N2 und N4 gemeinsam zwingend Teil der Thesis-Hauptpipeline werden müssen.

## II.1 Problem und Motivation – strikt getrennt von einem Neuheitsanspruch

Im untersuchten Testbed sendet der **Bosch Tür-/Fensterkontakt II Plus** nach den bisher ausgewerteten Daten ungefähr alle zwei Stunden unaufgefordert einen **52-Byte-Frame** an den Koordinator. Die Ground Truth klassifiziert diese Kandidaten als `bericht_2h`. Der schlüssellose Kandidatengenerator verwendet 52-Byte-Frames als Trigger. Deshalb gelangen normale periodische Statusmeldungen in dieselbe Klassifikationsstrecke wie physische Aktionen (`shock`, `window_open`, `window_close`) und verursachen dort False Positives.

Laut vorliegendem Testbericht sind 52-Byte-Bericht und Einzelframe-Ereignis **innerhalb des betrachteten 5-Sekunden-Fensters** bezüglich der bisher untersuchten 13 Merkmale und der verglichenen unverschlüsselten Kopffelder nicht unterscheidbar. Als Beispiel wurden `MAC-FCF=0x8861`, `NWK-FCF=0x2248`, Radius 30, Security Control `0x28`, 17 Byte verschlüsselte Nutzlast sowie ähnliche nachfolgende Poll-/Antwort-Muster genannt. Die zwei tatsächlich feldweise verglichenen Rohframes und verwendeten Wireshark-Felder sind im Repository/PCAP zu verifizieren. Die identische **Länge** beweist nicht identische verschlüsselte Nutzdaten oder dieselbe Anwendungskommandoart.

**Kernaussage, die erst überprüft werden muss:** Die bisherige Klassifikation stößt hier an eine *lokale* Metadaten-Trennbarkeitsgrenze; eine **längere Beobachtung der zeitlichen Wiederholung** kann die Aussagekraft verbessern. Das ist eine bekannte Prinzipienklasse, keine neue grundlegende Erkennungsmethode.

**Forschungsrelevante Frage (nur Hypothese):** Welche Wirkung hat die kausal lernbare Trennung periodischer Normalmeldungen von echten Sensorevents auf die Fehlalarmrate einer kontinuierlichen schlüssellosen Zigbee-Ereigniserkennung – insbesondere bei unterbrochenen Perioden, physischer Aktivität, unbekannter Anfangsphase und möglicher zeitlicher Koinzidenz von Bericht und Aktion?

### II.1.1 Die Zigbee-Spezifikation: Was sie erlaubt und was sie **nicht** belegt

- **ZCL Revision 8 (Dokument 07-5123-08, Kapitel 8, Abschnitt 8.2.2.1.1.3.1 `Supervision Notify`):** Bit 4 des `ZoneStatus` kennzeichnet, ob die Zone periodische `Zone Status Change Notification`-Meldungen sendet. Diese können vom CIE als Hinweis auf die Betriebsfähigkeit der Zone verwendet werden. Das Meldeintervall ist **herstellerspezifisch**, nicht eine universelle Zigbee-Konstante. Das ist die **zutreffende** in der N4-Notiz genannte Abschnittsnummer für Rev. 8. Quelle: https://zigbeealliance.org/wp-content/uploads/2021/10/07-5123-08-Zigbee-Cluster-Library.pdf
- **ZCL Revision 6 (Dokument 07-5123-06):** Die entsprechende Aussage steht unter **8.2.2.2.1.3**, Tabelle 8-6, *Note 1*. Die Abschnittsnummer weicht versionsbedingt ab; **nicht** die Rev.-8-Angabe als falsch korrigieren. Quelle: https://zigbeealliance.org/wp-content/uploads/2019/12/07-5123-06-zigbee-cluster-library-specification.pdf
- Das Standarddokument stützt **die Möglichkeit** periodischer IAS-Zone-Statusmeldungen, aber **nicht** die Behauptung, dass der beobachtete Bosch-Frame sicher genau eine solche Meldung ist oder dass dieser Sensor immer in 7201,34 s meldet. Bosch-spezifische Zuordnung nach Möglichkeit in **entschlüsselten Referenzaufnahmen** prüfen (nur Ground-Truth-Beweis, nie Laufzeit-Feature); Rev.-8-Bit-4-Status und den entschlüsselten ZCL-Command-Type belegen.
- Bei **fehlenden** periodischen Frames ist eine *ausbleibende Beobachtung* nicht automatisch ein ausgefallener Sensor: andere Erklärungen umfassen Sniffer-Verlust, Funkstörung, verschobene Phase, Reset/Rejoin, Firmware-Verhalten oder tatsächlich ausbleibende Übertragung. `Supervision Notify` ist zudem geräteabhängig, daher keine universelle Heartbeat-Pflicht ableiten.

## II.2 Vorbefunde und bisheriger N4-Test – **nicht als neue Validierung ausgeben**

Die folgenden Angaben stammen **ausschließlich aus dem übergebenen Claude-Testbericht**. Sie wurden für dieses Dokument **nicht unabhängig** anhand von `n4/n4_test.py`, `ergebnis_varianten.csv` oder den Roh-PCAPs reproduziert. Claude muss die Angaben prüfen und Abweichungen offenlegen.

### II.2.1 Exploration, die zu N4 geführt hat

| Untersuchte Möglichkeit | Berichteter Befund | Vorläufige Konsequenz |
|---|---|---|
| 13 Features im 5-s-Fenster | `shock`, `window_close`, `folge_restore`, `bericht_2h` bei Einzelframes praktisch identisch | Keine belegte kurzfristige Trennung mit diesen Features; **kein** Beweis für jede denkbare Featuremenge |
| Unverschlüsselte Frame-Header | Zwei beispielhaft verglichene Frames stimmen in den angegebenen Feldern überein | An den verglichenen Feldern keine Trennung; Samplezahl beachten |
| Andere periodische 50-/46-/57-B-Frames | 50 B mit gleicher Periode, aber unterschiedliche relative Phase in den Langzeitmitschnitten; außerdem 46 B (~1620 s), 57 B (~28807 s) | Nicht ohne Weiteres als zeitlich stabiler Vorbote des 52-B-Berichts verwendbar |
| Festes 2-h-Intervall | 16/18 Berichte erkannt, allerdings nur ein Gerät / zwei Langzeitaufnahmen | Als Sensitivitätsbaseline zulässig, **nicht** als allgemein verlässliche Konstante |
| Intervall **zwischen** Berichten | Nach Bericht 7201,27–7201,39 s, laut Notiz 16 Abstände (Spannweite ca. 0,12 s) | Taktmodell plausibel, aber Stichprobe klein; Zeitskala, Drift und Zuordnung prüfen |
| Abstand voriger 52-B-Frame zum nächsten Root | Bei anderen bewerteten Entwicklungs-Roots laut Notiz nie >1 h | Vorsicht: eventuelle **Run-Längen-/Versuchsplan-Korrelation**; nicht als Naturgesetz behandeln |

**N4-Regel laut Bericht (zu auditieren, nicht blind zu übernehmen):** Für einen Sensor wird ein Einzelframe mit mehr als einer Stunde Abstand zum letzten 52-Byte-Frame des Knotens als *Takt-Kandidat* betrachtet. Der erste wird als unbekannter Takt belassen (LR-Prognose gilt weiter), beim zweiten wird eine Periode aus dem Abstand zum ersten gelernt und die Meldung bereits als periodischer Bericht interpretiert. Weitere passende Kandidaten werden relativ zu Anker + geschätzter Periode mit Toleranz herausgefiltert; nach Abweichungen wird neu initialisiert. Als `bericht_2h` erkannte Frames sollen **weder** Alarm2-Zustand **noch** Kontaktparität von N2 verändern. Die Entscheidung erfolgt ohne weitere Zukunftsbeobachtung, nach der normalen Kandidaten-/ML-Latenz.

**Kritischer Punkt:** Zwei zeitlich passende Kandidaten ergeben noch keinen verlässlich bestätigten Takt. Die Regel kann echte isolierte Aktionen unterdrücken, die zufällig in ein erwartetes Taktfenster fallen. Der Startfilter `>1 h` könnte gerade deshalb im Entwicklungsdatensatz funktionieren, weil Ereignisruns kurz sind und dort wiederholte Ereignisse in engen Versuchsabständen ausgelöst wurden.

### II.2.2 Resultate (336 Roots, gleiche Entwicklungsauswertung, kein Holdout)

| Variante | Accuracy | Macro-F1 | Recall `close` | Recall `shock` | Precision `shock` | Berichte herausgefiltert | Falschalarme (wie im Test definiert) | Neue Fehler | Latenz |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| N0b = LR + B1 | 0,801 | 0,807 | 0,612 | 0,900 | 0,446 | 0/18 | 37 | Referenz | 4,6 s |
| N4 allein | 0,842 | 0,823 | 0,612 | 0,900 | 0,511 | 14/18 | 23 | 0 | 4,6 s |
| N2 allein | 0,905 | 0,905 | 0,959 | 0,920 | 0,667 | 0/18 | 20 | 0 | 4,6 s |
| **N2 + N4** | **0,946** | **0,931** | **0,959** | **0,920** | **0,821** | **14/18** | **6** | **0** | **4,6 s** |

- **Differenz N2 → N2+N4:** +0,041 Accuracy, +0,026 Macro-F1; 14 von 18 bekannten periodischen Meldungen wurden laut Bericht unterdrückt. **Das ist eine Verbesserung der Fehlerzuordnung/Unterdrückung in der gewählten Root-Auswertung, nicht der Erkennung zusätzlicher physischer Handlungen.**
- **„0 neue Fehler“ gilt nur auf dem bisherigen Entwicklungssatz.** Das belegt keine Unschädlichkeit bei anderen Aktivitätsmustern. In 318 Nicht-Bericht-Roots stimmten laut Bericht N2 und N2+N4 überein; exakt diese Fälle schließen Kollisionen im Realbetrieb noch nicht ein.
- Laut Bericht blieben **vier Start-/Einlernberichte** und **zwei Roots ohne Referenz** als Fehlalarme; zusätzlich aufklären, was „ohne Referenz“ bedeutet und ob diese zwei tatsächlich physisch falsche Alarme sind oder unvollständige Ground Truth.
- Bei einer festen geschätzten Periode ~7201,34 s ergaben sich 16/18, allerdings ebenfalls aus denselben Entwicklungsaufnahmen. Toleranzen von 0,2 bis 10 s änderten dort nichts; **keine Generalisierbarkeitsaussage**.
- **Metrikunterschied:** 37 bzw. 6 „Fehlalarme“ sind **Anzahlen in 336 bewerteten Roots**, nicht ohne weiteres Fehlalarme/Stunde. Für FF1.2 einen **vollständigen unbegrenzten Zigbee-Strom** inklusive Hintergrund- und Nicht-Kandidaten auswerten; Root-Klassifikation allein reicht nicht.

**Offene Reproduktionsfragen:** Exakte Zeitstempel und Periode pro Langzeitaufnahme? Werden 16 Differenzen aus 18 Berichten oder andere Ereignisabstände verwendet? Sind die OOF-Vorhersagen wirklich identisch eingelesen? Werden False Positives, unterdrückte Reports und `unknown` im Nenner **gleich** behandelt? Zählt N4 einen bereits bestehenden B1-Statuskandidaten als Bericht, ohne den N2-Zustand zu korrumpieren? Kausale Echtzeit-Implementierbarkeit (kein Blick auf späteren Frame) prüfen.

## II.3 Stand der Forschung: Direkte Gegenbelege gegen eine pauschale „N4-Forschungslücke“

**Wichtigster Literaturbefund:** Die Nutzung von Periodenmustern im verschlüsselten Zigbee-Traffic ist **nicht neu**. Das kann man nicht als offene Lücke bezeichnen, nur weil die bisherige lokale LR-Pipeline es noch nicht verwendet.

| Literatur / Bereich | Primärquellenbasierter Stand | Was dort **nicht ohne Weiteres** für N4 gezeigt ist | Bedeutung für die Neuheitsfrage |
|---|---|---|---|
| **ZLeaks – Shafqat et al., ACNS 2022** (bereits in Excel) | Abschn. 3.4, Fig. 5, Abschn. 4.5: periodische Zigbee-Berichtssignaturen aus zeitlichen Intervallen und Metadaten; zum Signaturaufbau mindestens **drei** wiederkehrende Bursts; zur Zuordnung bekannter Signaturen mindestens zwei passende Bursts. Anwendungsziel ist **Geräteidentifikation im Idle**, nicht ein Bosch-spezifischer Fehlalarmfilter im 52-B-Event-Stream. | Kein direkter Nachweis, dass genau identisch aussehende IAS-Statusmeldungen im aktiven gemischten Event-Stream unter Kollisionen sicher als Normalberichte abgezogen werden. Auch keine universelle Bestätigung der konkreten N4-Regel. | **Starker Gegenbeleg** gegen „Periodenerkennung als neue Methode“. Dient als priorisierte zeitbasierte Baseline und als methodischer Vergleich zur Mindestzahl benötigter Berichte. [PDF](https://cseweb.ucsd.edu/~schulman/docs/acns22-zleaks.pdf) |
| **BehavIoT – Hu et al., IMC 2023** (bereits in Excel) | Periodisches Normalverhalten wird über **Timer** und andere einfache Modelle aus verschlüsseltem Geräteverkehr gelernt; Verhaltensabweichungen und Ausfälle werden beobachtet. | Nicht automatisch gleichwertig zu einer klassenweisen Messung der Fehlerreduktion für einen schlüssellosen Zigbee-Kontaktsensor, dessen periodischer Bericht ein physisches Event im kurzen Fenster imitiert. | **Starker Gegenbeleg** gegen „Timer-Modellierung“ und „Lebenszeichen-Anomalieerkennung“ als neue Grundidee. [Publikationsseite](https://moniotrlab.khoury.northeastern.edu/behaviot-imc23/) |
| **Passino & Heard, Statistics and Computing 2020** (zusätzliche, nicht vorausgesetzte Literatur) | Explizites statistisches Trennen **periodischer automatisierter Netzwerkereignisse** von nicht-periodischen, potenziell nutzerbezogenen Ereignissen für realistische Netzwerk-Normalmodelle. | Andere Domäne und Methode; nicht unmittelbar der Bosch-Zigbee-IAS-Fall oder dieselbe Root-/FPS-Auswertung. | **Sehr naher konzeptioneller Gegenbeleg** gegen „periodische Hintergrundaktivität von Ereignissen filtern“ als eigenständige neue Problemidee. [Open-Access-Artikel](https://link.springer.com/article/10.1007/s11222-020-09943-9) |
| **Cheng et al., 2022 – Fault Detection Method for Wi-Fi-Based Smart Home Devices** (zusätzliche Literatur) | Verwendet periodisches Heartbeat-Verhalten und Abweichungen zur Fehler-/Ausfallerkennung in Smart-Home-Netzwerken, unter Berücksichtigung möglicher Paketverluste. | Wi-Fi statt Zigbee; andere Signaltypen und andere Fehlerdefinition. | **Direkter Gegenbeleg**, dass „ausbleibender periodischer Report = potenzielles Liveness-Signal“ als Prinzip neu sei. [Publikation](https://onlinelibrary.wiley.com/doi/10.1155/2022/4328307) |
| **PINGPONG / IoTAthena / Ahsan u. a.** (Excel) | Erkennung von Geräteereignissen aus Paketfolgen und kontinuierlichen Traces; Fehlalarme und Negativverkehr sind etablierte Evaluationsaufgaben (je Paper die Voraussetzungen prüfen). | Hieraus folgt nicht automatisch, dass Berichte eines IAS-Kontaktsensors mit **identischer lokaler Signatur** verlässlich von physischer Aktion getrennt wurden. | Belegt, dass **Stream-FP-Reduktion als Ziel** etabliert ist; kein pauschaler Neuheitsanspruch. |
| **Period-Adaptive Traffic Fingerprinting (ACSAC 2025, IEEE-Veröffentlichung 2026)** (zusätzliche neuere Literatur) | Periodenadaptive Fingerprints für **Geräteidentifikation**; laut Abstract periodische Muster und adaptive Zeitpartitionierung; verwendet teils Header- **und Payload-Merkmale**, deren Angreiferverfügbarkeit gesondert geprüft werden müsste. | Nicht belegt: exakt dieselbe Aufgabe wie N4 oder schlüssellose On/Off/Report-Unterscheidung beim Bosch-Fensterkontakt. | Weitere Bestätigung, dass Periodizität aktuell als Merkmal erforscht ist; **keine** automatische N4-Lösung. [IEEE](https://ieeexplore.ieee.org/abstract/document/11391884) |
| **ZCL Rev. 8 – IAS Zone Supervision Notify** | Periodische Zone-Status-Benachrichtigungen und ihre potenzielle Funktion als Lebenszeichen sind **bereits standardisiert**; das Intervall ist herstellerspezifisch. | Nicht beweisbar allein aus Standard: konkretes Timer-Reset-Verhalten und 2-h-Periode des Bosch-Sensors. | Kein eigener Protokoll-Neuheitsanspruch; realer Sensormechanismus ist zu auditieren. [ZCL Rev. 8](https://zigbeealliance.org/wp-content/uploads/2021/10/07-5123-08-Zigbee-Cluster-Library.pdf) |

**Aktuelle, bewusst enge Abgrenzung:** Es ist auf Basis dieser Quellen *nicht direkt belegt*, dass ein paperübergreifend etabliertes Verfahren exakt deine **kurzfristig indistinguishablen 52-B-Zone-Statusmeldungen** im **durchmischten**, kontinuierlichen Bosch-Zigbee-Stream als periodische Nichtaktionen unter variierenden Betriebsbedingungen mit gemessenen **FP/h** herausfiltert. **Das ist höchstens ein testbedspezifischer, empirisch prüfbarer Restbereich**, keine gesicherte allgemeine Forschungslücke. Claude soll in der gesamten vorhandenen Excel sowie in Primärtexten aktiv nach Gegenbelegen suchen (insbesondere Periodenerkennung, Overlap von Heartbeat- und Event-Signaturen, Anomalieerkennung unter periodischem Hintergrund, Ereignis-/Berichtsentflechtung).

## II.4 Forschungsfragen-/Lückenabgleich: Was N4 beitragen **könnte** und was nicht

Die folgende Matrix richtet sich an den bisherigen FF-Arbeitsfassungen aus `LITERATURSYNTHESE_FORSCHUNGSFRAGEN_2026-10-17_v3.md` und den Übergaben aus; **Claude muss den aktuellen, ggf. inzwischen geänderten FF-Stand selbst prüfen**. Dies ist eine vorläufige Interpretation, keine Festlegung.

| Frage / Lücke | Zusammenhang mit N4 | Möglicher überprüfbarer empirischer Beitrag | Was wäre nur Nice-to-have? | Vorläufige Bewertung |
|---|---|---|---|---|
| **FF1.1 / L1.1 – Trennbarkeit und Sensorzustand** | Periodischer Bericht hat dieselbe kurzfristige Signatur wie reale Aktionen; Identität wird erst im **Langzeitkontext** besser beobachtbar. | Grenzen der *kurzfristigen* vs. *periodenbewussten* Trennbarkeit quantifizieren. Falls die FF bewusst auf physischen Fenster-/Erschütterungszustand zielt, ist N4 hier eher **Randbedingung** als Kernbeitrag. | Nur bessere Zahlen für `shock`-Precision ohne Untersuchung einer fachlichen Hypothese. | **Gering bis mittel**, schwächer als N2 für FF1.1. |
| **FF1.2 / L1.2 – Kontinuierliche Zigbee-Erkennung, FPR, Regel vs. ML** | N4 beseitigt eine konkrete, seltene aber dominante **Langzeit-FP-Quelle** bei unveränderter Kurzfenster-LR. | Gepaarter Vergleich N0b / N2 / N4 / N2+N4 auf **neuen gemischten Langzeit-Traces**, Berichtsfilter-Fehlerrate, echte FP/h, Recall physischer Aktionen, Einlern- und Kollisionsfehler, Latenz. | Eingeführter Spezialfilter ohne unabhängige Stream-Auswertung; Nachbesserung einer selbst gewählten Kandidatenheuristik. | **Höchste N4-Relevanz**, aber **nicht** Neuheit der Filtertechnik. |
| **FF1.3 / L1.3 – Beobachtungsposition und Cross-Layer-Fusion** | Falls der Zweistundenbericht je Position unterschiedlich sichtbar ist, könnte ein zusätzlicher Kontrast entstehen. | Allenfalls kleiner Kontrollbefund bei bereits verfügbaren Parallelaufnahmen. | Einen neuen Fusion-Anspruch aus N4 ableiten, ohne Unterschied in der IP-Beobachtung zu zeigen. | **Sehr gering**. |
| **FF2.1 – Beobachtbarkeit/Beobachtungsqualität** | Periodischer 52-B-Report könnte – nach gesicherter Identifikation – als schwaches Lebenszeichen dienen; seine Nichtbeobachtung könnte die Erfassbarkeit beeinträchtigen. | Klar eingrenzen, ob tatsächliche Sensorstörung, Funkverlust und Sniffer-Blindheit **unterscheidbar** sind; Ereignisprognosen unter schlechter Beobachtung qualifizieren. | „Heartbeat fehlt = Angreifer/Sensor offline“; ein weiteres statisches Schwellenalarmchen ohne Negativkontrolle. | **Optionaler Anwendungsfall**, kein Angriffsnachweis. |
| **FF2.2 – IDS unter unsicherer Beobachtung** | Ausfall eines periodischen Berichtes könnte als zusätzlicher unsicherheits-/qualitätsbezogener Eingang gelten. | Ob sich Abdeckung, FP/h oder `nicht beurteilbar` bei identischen Störfällen messbar ändern, **nur** falls ein vergleichbares IDS existiert. | Ohne IDS-Test behaupten, N4 verbessere dessen Entscheidungen. | **Niedrig bis mittel, nur mit konkreter IDS-Studie**. |
| **FF2.3 – Fehlerfortpflanzung Classifier → IDS** | N4 reduziert vermutlich falsche `shock`-Events im A1-Strom; diese können sonst A1/A3-Inkonsistenzalarme erzeugen. | Kontrollierter N0b/N2/N4-Vorstufentausch bei **gleichen** IDS-Regeln/Szenarien und Oracle-Referenz: welche A1-Berichts-FPs werden tatsächlich zu IDS-FPs? | Annehmen, dass +0,041 Accuracy automatisch bessere IDS-TPR bedeutet. | **Optional, abhängig von IDS-Reife und vorhandenen Daten**. |

**Wissenschaftliche Kerneinordnung:** N2 trägt direkter zur Frage der **zustandsabhängigen Rekonstruierbarkeit** bei; N4 trägt direkter zur **Falschalarmlast im kontinuierlichen Betrieb** bei. Die zwei Verbesserungen müssen nicht gemeinsam eine neue Hauptforschungsfrage erzwingen. Eine N4-Integration nur zur Glättung deiner Entwicklungsmetriken wäre ein **Engineering-Fix / Nice-to-have**. Eine systematische, unabhängige Untersuchung, **wann lernbare periodische Meldungen trotz lokaler Signaturgleichheit gefahrlos von physischen Ereignissen separiert werden können**, wäre ein **enger empirischer Vergleich innerhalb des Testbeds**, sofern die Literatur diesen konkreten Aspekt nicht schon erschöpfend untersucht hat.

## II.5 Acht Risiken, die Claude vor jedem zusätzlichen Versuch aktiv falsifizieren soll

1. **Ereignisse verschieben den Takt:** Es ist unbekannt, ob `window_open`, `window_close`, `shock`, Restore oder erneutes Enrolling den Takt neu beginnen lassen oder phasenstabil weiterlaufen. Aufnahmen ohne Events beantworten diese Frage nicht. Auch die 50-B-Frames können andere Timer besitzen.
2. **Takt–Event-Kollision:** Ein echtes physisches Ereignis innerhalb der erwarteten Toleranz kann als periodischer Bericht unterdrückt werden. Ziel ist nicht nur `bericht_2h`-Trefferquote, sondern insbesondere **FN-Rate physischer Ereignisse nahe den Reportzeiten**.
3. **Zwei-Punkte-Scheinperiode:** N4 macht bereits den zweiten Kandidaten zum Bericht. Wie häufig entstehen zufällige Abstandspaare? Vergleiche **Bestätigung erst ab drei** sowie Unsicherheitsausgabe statt voreiliger Unterdrückung.
4. **`>1 h` als Entwicklungs-/Versuchsplan-Proxy:** Der Abstand wurde auf einem Datensatz gewählt, in dem Event-Runs typischerweise nur 15 Minuten dauern. Lange Ruhepause gefolgt von einem echten Ereignis ist im Feld möglich. Für unabhängige Runs mit wechselnden Ruhezeiten gezielt testen.
5. **Ruhige Phase ≠ regelmäßiger Ereignisabstand:** Ein Bericht kann nach einem echten Event **innerhalb** einer Stunde kommen. Das Filtergate darf nicht dazu führen, dass periodische Berichte nur im vollständig ereignisfreien Idealfall gefunden werden. Prüfe Ankerdefinition („letzter 52-B-Frame“ vs. „letzter sicherer Bericht“) und Wiederanlauf.
6. **Sniffer-Lücken, Adresswechsel, Rejoin, Firmware, Phase:** Verlust oder Reset muss entweder explizit behandelt oder als Grenze dokumentiert werden. Uhrdrift und PCAP-Zeitstempelgenauigkeit von „0,12 s Streuung“ trennen. Keine Versionen mehrerer Firmwarestände unbemerkt mischen.
7. **Fehletikettierung / Unterdrücken echter Statusänderungen:** Gleicher verschlüsselter Header beweist nicht, dass `bericht_2h` keinen `Alarm1`/`Alarm2`-Wert ändert. Wird eine Statusmeldung, die zugleich eine echte Zustandsänderung enthält, fälschlich verworfen, verliert N2 seine Parität. Prüfe mit GT, ob Berichte rein wiederholte Statuswerte sind; nur die **Auswertung**, nicht der Beobachter, darf GT-Status sehen. Unterdrücken im Classifier ist nicht dasselbe wie aus den Forensik-Logs löschen.
8. **Verzerrte Erfolgsmetriken und vermeintliche Robustheit:** 14/18, 0 neue Fehler, 0,946 Accuracy aus **denselben** Entwicklungsdaten sind post hoc. Seltene Berichte und sehr lange Takte können ohne unabhängige lange Beobachtungszeit nicht präzise bewertet werden. Berichtsquote/FNR, Unterdrückungs-FP, Aktion-Recall und FP/h **gemeinsam** berichten.

## II.6 Prüfung und möglicher Validierungsplan – **nur bei bestätigtem wissenschaftlichem Mehrwert**

### Stufe 0: Literatur- und Implementationsaudit, **ohne neue Aufnahmen**

**Zwingend zuerst:**

- Exakte Originalquellen für ZLeaks §3.4/§4.5, BehavIoT, statistisches Periodic-Arrival-Filtering, Zigbee ZCL Rev. 8 und ggf. neuere Publikationen vergleichen. Sind Definitionen (Signatur aus Bericht, Liveness, Event-Filter) vielleicht bereits äquivalent zu N4? Selbstbewussten Neuheitsanspruch **zurückweisen**, wenn sich ein eindeutiger Gegenbeleg findet.
- Excel vollständig nach `periodic`, `reporting`, `heartbeat`, `supervision`, `timer`, `idle`, `false positive` und verwandten Konzepten prüfen; Paper mit relevanten Verfahrensdetails im Original nachlesen. Den schon vorhandenen VGL-Punkt **I4 (Periodik/Normalverhalten, BehavIoT)** und den ZLeaks-Eintrag explizit einbeziehen.
- N4-Scratchcode, B1/N2-Interaktion, PCAPs, Ground-Truth-Definition und Tests **lesend** auditieren. Prüfen, ob 52 B wirklich IAS-Zone-Statusmeldung ist und ob periodische Meldungen im Controller dieselbe interne Aktion wie ein Event erzeugen. Analysiere zugleich, wie die bestehende Kandidatenlogik den reportartigen Frame überhaupt erst zu einem Root macht.
- Anhand belegter Daten beurteilen, ob N4 auf dem bestehenden kurzen **15-Minuten-Ereignisraster** ein Artefakt ist, und ob eine einfachere, wohldefinierte Vergleichsregel aus der Literatur sinnvoller ist.
- Ergebnisse liefern: **(a) bereits erforscht**, **(b) am Bosch-System bisher ungetestet**, **(c) mit realistischem Aufwand sauber prüfbar**. Wenn nur (b) zutrifft und (c) kaum, ausdrücklich **„Nice-to-have“**.

### Stufe 1: Kleiner Klärungspilot – nur wenn die Taktsemantik tatsächlich eine interessante offene Bedingung ist

**Ziel:** nicht gleich „N4 beweisen“, sondern **Falsifikation** von Timer-Annahmen, die die N4-Interpretation tragen.

- Eine **neue** Langzeitaufnahme mit sauberer Ground Truth und mindestens einem definierten Fensterereignis **zwischen** erwarteten zwei Berichten. Ein Event etwa eine Stunde nach einem Bericht ist als erster Pilot geeignet. Messung: bleibt die ursprüngliche nächste Berichtzeit bestehen oder verschiebt sie sich nach dem Event? Weitere Perioden danach beobachten.
- Die frühere Faustregel „eine Aufnahme >4 h reicht“ **nicht** als garantiert ausreichend verwenden: Bei unbekannter Startphase, benötigter Einlernphase und eventuellen Timer-Resets können >4 h weiterhin zu wenig sein. Messzeit anhand der Zahl **tatsächlich beobachtbarer vollständiger Berichtsintervalle** festlegen; z. B. eher ≥6–8 h, wenn die reale Phase und Einlernzeit dies erfordern, nicht starr garantieren.
- Ereignistyp und Zeitpunkt variieren, wenn Pilot zeigt, dass Timer-Reset vom Status abhängen könnte. Sanfte Open/Close bzw. Shock als getrennte Ursachen markieren. Zeitliche Nähe zu einem erwarteten Bericht als späterer Risiko-Stresstest gesondert betrachten.
- **Wissenschaftliche Etikettierung:** Falls nach dem Pilot N4 geändert wird, sind die Pilotdaten *Entwicklung*, **nicht** der unabhängige Leistungsnachweis.

### Stufe 2: Unabhängiger, eingefrorener Vergleich – falls der Pilot und Literaturabgleich GO begründen

**Vor dem unabhängigen Test schriftlich einfrieren:** N0b, N2, N4 (optional N2+N4), Regeln, Lern-/Warm-up-Zustände, Anker-/Reset-Verhalten, Toleranzen, `unknown`-Ausgabe, Aufnahmekonfiguration, Zeit- und Firmwareinformationen, GT-Abgleich und **Metrikdefinitionen**. Kein weiteres Nachjustieren nach Testeinsicht; bereits eingesehene GEN/COMBI-Daten nicht als blind nutzen.

**Benötigte neue Testszenarien – priorisiert, nicht alles zwingend:**

| Priorität | Testblock | Konkrete Variation | Welche Hypothese kann scheitern? |
|---|---|---|---|
| **P1** | **Aktivität zwischen Berichten** | Mehrere reale Aktionen in einem sonst langen Idle-Strom; Ruheintervalle auch >1 h; unterschiedliche Reihenfolge | Berichtstakt und Erkennung bleiben nicht stabil, `>1 h` missklassifiziert |
| **P1** | **Kollision mit erwarteter Periode** | Einzelne Aktion kurz vor/um/kurz nach erwartetem Bericht, ohne in Laufzeitdaten GT zu verwenden | Echter Event wird von N4 als Bericht unterdrückt (False Negative) |
| **P1** | **Unbekannte Phase / Warm-up** | Beginn zwischen zwei Berichten; pro Run Zustandsreset; verschiedene Aufnahmestartpunkte | 2-Punkte-Scheinperiode, lange Anlauf-FPs, keine sofortige Nutzbarkeit |
| **P2** | **Lücken und Phasenänderung** | Auf Kopien Einzel-Reports ausblenden; Replay unverändert ausführen; optional echter Sniffer-Neustart | Phasenverlust, endlose falsche Suppression, unbrauchbare liveness-Signale |
| **P2** | **Zustandsüberschneidung N2** | Periodischer Bericht bei offenem Kontakt bzw. aktivem Alarm2 | Falsch unterdrückte Zustandsänderung beschädigt Kontaktparität |

**Sinnvolle Varianten:**

- **V0:** eingefrorene N0b-Baseline.
- **V1:** N4 allein (einfrierbare minimale Periode/Unsicherheitslogik).
- **V2:** N2 allein.
- **V3:** N2 + N4.
- **V4 (optional, vorab festgelegt):** Zweipunkt-Vermutung gegenüber **Dreipunkt-Bestätigung** bzw. streng konservativer Nicht-Unterdrückung, mit identischen Testdaten. Die Explorationsvarianten sind nicht kostenlos auf eine Testmenge optimierbar; eventuelle Variantenwahl ausschließlich vorher.
- **Literatur-Baseline, wenn realistisch:** eine klar spezifizierte ZLeaks-inspirierte Folge aus periodischen Bursts/Signaturen. Nicht als 1:1-Reimplementierung deklarieren, wenn wesentliche Komponenten fehlen; die Abgrenzung von N4 zur genannten Methode begründen.

**Auswertung:** Strikt identische zeitliche Beobachtungsfenster und GT-physische Ereignisse; tatsächliche **False Positives pro Stunde**, auch nach 2/4/6/12 h, Erkennung und Recall echter Aktionen (insbes. nahe Berichtszeit), Zahl unterdrückter echter Events, berichtsbezogene Precision/Recall, Macro-F1/Accuracy auf **festem Nenner**, `unknown`/Abstention und Coverage, initiale Einlernzeit bis zur zuverlässigen Periode, Verarbeitungs-/Entscheidungslatenz, Störfall-Recovery, getrennte Resultate je Run und Zustandskonstellation. Paarweise Differenzen mit angemessen vorsichtigen Unsicherheitsintervallen; Berichte innerhalb desselben Gerätes/Runs sind **nicht unabhängig**. Keine übertriebene p-Wert-Rhetorik bei sehr kleinem n.

**Ressourcenprüfung:** Zwei lange Aufnahmen mit anders gewählten Startzeiten und tatsächlich veränderten Bedingungen sind mehr wert als viele identische 15-Minuten-Trials. Wenn Ressourcen für einen unabhängigen N4-Holdout fehlen, N4 lieber als Diskussionsbefund stehen lassen. Eine einzelne weitere lange Aufnahme kann den *Mechanismus* klären, aber kaum belastbar die *Robustheit* des Filters nachweisen.

### Stufe 3: IDS-Lebenszeichen-Idee – **separat entscheiden**

Ein regelmäßig erkannter Report kann theoretisch ein **schwaches passives Liveness-/Beobachtbarkeitsmerkmal** sein. Der Standard erlaubt dem IAS-CIE, periodische Reports als Betriebsindikator zu verwenden; ZLeaks nutzt Periodizität für Device-Fingerprinting; BehavIoT und Cheng et al. behandeln zeitabhängiges Verhalten bzw. Heartbeat-Ausfall. Daher ist die Grundidee **kein neuer IDS-Ansatz**.

- Mögliche beobachtete Größen: `time_since_last_valid_periodic_report`, Phase/Perioden-Konfidenz, fehlende erwartete Berichte, weitere beobachtete Frames desselben Knotens, Sniffer-/Capture-Qualität, bekannte Restart-/Rejoin-Informationen. **Fehlender Report allein identifiziert keinen Angriff**.
- Alternative Erklärungen separat bewerten: Sensor offline, Funkstörung, Abschattung, Sniffer offline, geänderter Timer, unbekannter Status. Beim 2-h-Takt liegt die **Mindestbeobachtungsverzögerung** für eine fehlende Meldung größenordnungsmäßig bei bis zu einem Berichtintervall plus Toleranz/Bestätigung; für sofortige Angriffsdetektion sehr schwach.
- IDS-Variante nur als **ergänzende Beobachtungsqualitäts-Kontrolle** innerhalb FF2.1/FF2.2 prüfen, nicht mit N4-Classifier-Filter gleichsetzen. Eine tatsächlich verbesserte IDS-Entscheidungsqualität erst nach gepaarter Evaluation behaupten; beim Fehlen unabhängiger Negativkontrollen kein Sicherheitseffekt.
- Zusätzlicher kritischer Effekt: Ein Angreifer kann nach periodischem Beobachtungsmuster seine Aktionen auf vermutete Ruhe-/Berichtsfenster legen; per Takt vorhersagbare Aktivitäten sind auch **Privacy-Leakage** (ZLeaks), nicht nur eine bessere Detektionsbasis. Nur als Literatur-/Bedrohungsmodellhinweis, nicht als nachgewiesener Bosch-Angriff.

## II.7 Entscheidung: Wann N4 mehr als ein Nice-to-have wäre

| Ergebnis der Gegenprüfung und Tests | Bewertung des wissenschaftlichen Eigenbeitrags | Empfehlung |
|---|---|---|
| Literatur zeigt eine bereits direkt gleichwertige Methode für Event-vs-periodic bei identischen Zigbee-Frames; N4 bringt nur eine Anwendung auf eine weitere Marke | **Kein eigenständiger Methoden- oder Forschungs-Lückenschluss**; **Bosch-spezifische Engineering-Verbesserung** | **NUR DISKUSSION** / höchstens dokumentierter Zusatzvergleich |
| Keine unabhängige neue Langzeit-Evaluation; Entwicklungswerte 0,946/14 von 18 sind alleinige Evidenz | **Noch kein belegter eigenständiger empirischer Mehrwert** | **NUR DISKUSSION**, Modell-Freeze respektieren |
| Neuer, unabhängiger gemischter Zigbee-Stream zeigt robust weniger FP/h, **ohne** Event-FN bei zufälliger Takt-Kollision; bekannte Literatur deckt diese konkrete Bedingung nicht ausreichend ab | **Enger, reproduzierbarer empirischer Beitrag** zur Bedingtheit kontinuierlicher Zigbee-Event-Inferenz, vor allem **FF1.2** | **GO** für klar eingegrenzte Ergänzungsstudie, **keine** generelle Methoden-Neuheit |
| N4 hilft im Idle, scheitert jedoch bei realen Aktionen oder Timer-Reset | **Messbare Einsatzgrenze** eines bekannten periodischen Filters; kann FF1.2 diskussionsfähig vertiefen | Je nach Qualität als negative Sensitivitäts-/Grenzanalyse, nicht als Verbesserung vermarkten |
| Zusätzlicher Langzeittest verdrängt wesentliche IDS-Evaluation, während FF1.2 bereits ausreichend belegt ist | **Opportunitätskosten größer als zusätzlicher Forschungsnutzen** | **NO-GO** für neuen Aufnahmeblock; als Nice-to-have benennen |

**Vorläufiges Urteil für die Priorisierung (zu widerlegen):** **N4 allein ist zunächst eher ein Nice-to-have / lokaler Fehlalarmfilter als eine eigenständige Forschungslücke.** Für **FF1.2** kann die direkte Konfrontation *lokal ununterscheidbarer periodischer Statusmeldungen vs. physischer Events* trotzdem einen sauberen **empirischen Robustheits-/Grenzvergleich** ergeben, **falls** die Literatur diesen spezifischen Fall nicht bereits voll abdeckt und **falls** unabhängige gemischte Langzeit-Traces die Methode wirklich fordern. **Für FF1.1 ist N2 wissenschaftlich näher am Kern; für IDS ist N4-Heartbeat allenfalls ein schwaches Zusatzsignal.** Die Explorationsverbesserung von 0,905 auf 0,946 darf diese Priorisierung nicht allein bestimmen.

## II.8 Konkreter Prüfauftrag an Claude: Erst entscheiden, **dann** eventuell planen

1. **Originaldaten-Audit:** Stelle die N4-Zahlen, 52-B-Frames und Taktperioden **selbst** anhand des Repositories, Scratchpads, PCAPs und der GT nach. Finde systematische Alternativerklärungen; vergleiche echten Frameinhalt im entschlüsselten GT-Profil ausschließlich zur Validierung. Bei fehlenden Dateien unprüfbare Aussagen markieren, **nicht** erfinden.
2. **Aktualisierte Literaturinventur:** Prüfe **sämtliche** relevanten Einträge der vorhandenen Literatur-Excel, insbesondere ZLeaks, BehavIoT, Mainuddin, PINGPONG, HoMonit, IoTGaze, SeIoT; zusätzlich die hier genannten Passino & Heard, Cheng et al. und neuere Periodenarbeiten. Für jeden *wirklich relevanten* Gegenbeleg: Fundstelle/Seite, tatsächliches Evaluationsziel, Datentyp/Beobachterrechte, ob **Event-vs-Report** unter gleicher Signatur gezeigt wurde, und Übertragbarkeit auf den Bosch-Aufbau. **Nicht** nur die bisherigen Zusammenfassungen abschreiben.
3. **Zigbee-Standard/Auflösung:** Kläre ausdrücklich **Rev. 6 vs. Rev. 8** (`8.2.2.2.1.3` vs. `8.2.2.1.1.3.1`), Bit 4, IAS-Zone-Command, echte Bosch-Report-Felder, Verhalten bei aktivem Alarm und unbekannter Berichtstakt-Resetlogik. Verwechslung mit **ZCL Report Attributes** vermeiden.
4. **Forschungsfragen prüfen, nicht voraussetzen:** Lies die **tatsächlich aktuellste** Formulierung von FF1.1/FF1.2/FF1.3 und FF2.1–FF2.3, auch wenn sie von der v3-Synthese abweicht. Entscheide, ob N4 eine bisher offene empirische Frage beantwortet, eine schon gut abgedeckte Frage weiter illustriert oder bloß ein selbst geschaffenes Pipeline-Problem reduziert. Vergleiche N4 **mit N2** beim Erkenntnisgewinn und den zeitlichen Ressourcen für FF2.
5. **Entscheidungsmatrix:** Je Teilfrage: direkter Mehrwert, Literaturgegenbeleg, empirische Falsifizierbarkeit, Umfang, Risiko, mögliche Nullresultate. **Eindeutige Einstufung „Forschungsbeitrag“ oder „Nice-to-have“, nicht nur Accuracy loben.**
6. **GO / NUR DISKUSSION / NO-GO** für N4 gesondert von N2. **Bei GO** minimalen Pilot-/Bestätigungsplan vorlegen, mit Messdauer, erforderlicher Zahl unabhängiger Reports/Runs, Takt-Kollisionsfällen, Ground Truth und Entscheidungskriterien; vorab plausiblen Aufwand vs. IDS-Aufwand vergleichen. **Bei NUR DISKUSSION** konkret sagen, welche bereits vorhandenen Befunde in Ergebnisse/Diskussion passen und welche Behauptungen ausgeschlossen sind.
7. **Kein stiller Umbau:** Bis zu einer ausdrücklichen Entscheidung der Nutzerin **nichts im Repository ändern, keine Modelle neu trainieren, keine neuen Regeln in die eingefrorene FF1-Pipeline übernehmen, keine GEN/COMBI-Nachjustierung, keine simulierten Experimente als echte Ergebnisse ausgeben**. Jetzt zunächst eine nachvollziehbare **kritische Entscheidungsvorlage** liefern.

### Pflichtformat für Claudes Ergebnis

1. **Faktenstatus N4:** bestätigt / widerlegt / ungeprüft (mit Datei-/Zeilen-/PCAP-Belegen).
2. **Literatur-Gegenbelegmatrix:** Paper, genaue Stelle, Untersuchungsproblem, bereits vorhandene Methode, **welcher behauptete N4-Mehrwert dadurch entfällt**.
3. **FF-/Lückenmatrix:** FF1.1/FF1.2/FF1.3/FF2.1/FF2.2/FF2.3; Stärkung oder nur lokale Engineering-Korrektur.
4. **Urteil:** **GO / NUR DISKUSSION / NO-GO**, Begründung auch relativ zu N2 und verbleibendem IDS-Arbeitsaufwand.
5. **Bei GO:** kleiner, *falsifizierbarer* Versuchsentwurf und genaue Metriken; bei NO-GO oder NUR DISKUSSION: welche Aussagen trotzdem sauber in die Thesis gehören.
6. **Eindeutige Schlussantwort:** *Welche neue Erkenntnis würde N4 tatsächlich hervorbringen, die ZLeaks, BehavIoT und andere Literatur nicht schon geliefert haben? Falls keine, nenne N4 ausdrücklich „Nice-to-have“.*

**Schlussmaßstab für N2 und N4 gemeinsam:** Ein eigenständiger empirischer Beitrag besteht nur dann, wenn der Versuch eine **begründete und unabhängig untersuchte offene Bedingung oder Grenze** sichtbar macht. **Eine höhere Entwicklungs-Accuracy allein, auch 0,946, ist weder Forschungslückenschluss noch Neuheitsnachweis.**
