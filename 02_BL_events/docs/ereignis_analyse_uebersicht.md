# Ereignisanalyse: was gemacht wurde, warum, und was daraus folgt

Stand: 02.10.2026. Bezieht sich auf `NEW_analysis_captures/analyze_events.py`,
`NEW_analysis_captures/analyse_kern.py` und die Ausgaben unter
`pipeline_output/analysis_new/events/`. Alle Zahlen stammen aus diesen
Ausgaben. Plan dazu: `docs/feature_sets_event_classifier_ids_aktualisiert_v3.md`,
Phase 2. Gegenstück für die Baseline: `docs/baseline_analyse_uebersicht.md`.

Alle Schritte des Durchlaufs sind umgesetzt. Nach einem Audit am 02.10.2026
ist die Zuordnung der Long-Poll-Blöcke in Schritt F über die API-Referenz
geprüft; die Zahlen zu F, V und D6 unten sind die korrigierten. Deutungen sind
als Deutung gekennzeichnet: der Inhalt der Frames und Records ist verschlüsselt, gemessen
werden nur Längen, Richtungen und Zeiten.

---

## 1. Ziel und Datengrundlage

Die Ereignisanalyse beschreibt, was sich gegenüber der Baseline ändert, wenn
ein Sensor etwas meldet. Sie ist Entwurfsgrundlage für Fenster (D1, D2),
Negativklasse (D4), Cross-Layer-Toleranz (D6) und Merkmalsliste (D9); sie legt
außer D6 nichts davon selbst fest.

Ausgewertet wird nur der Entwicklungssatz: 30 Ereignisaufnahmen.

| Meldungsart | Aufnahmen | Runs (A / B / C / D) | Dauer je Run |
|---|---|---|---|
| Bewegung | E-M-A … E-M-D | 2 / 4 / 2 / 2 | 22 bis 25 min |
| Erschütterung | E-S-A … E-S-D | 2 / 4 / 2 / 2 | 8 bis 10 min |
| Fenster | E-W-A … E-W-D | 2 / 4 / 2 / 2 | 15 bis 18 min |

`E-W-B-GEN` (Holdout) und `E-COMBI` (Stresstest) werden nicht geladen; eine
unbekannte Bedingung bricht den Lauf ab.

Feste Regeln im Skript, zusätzlich zu denen der Baseline-Analyse:

- **Anker ist der Zigbee-Ereignisframe**, einheitlich für Zigbee, eth0 und
  Fusion. Fehlt er, gibt es keinen Anker; die API-Zeit ist nur zweite Referenz.
- **Die Referenz liefert nur Metadaten** (welcher Frame, welche Klasse, welche
  Rolle, welcher Vorgang). Jede Verkehrskennzahl wird aus den Paketen gemessen.
- **Fit und Apply sind getrennt:** Blockpause, Vertreter der robusten
  Blockklassen, Bezugsliste des Hintergrunds und Leerlaufzyklus des Long-Polls
  stammen aus `baseline/baseline_bezug.json` und werden nur angewendet. Ein
  Block ohne passenden Vertreter heißt `neu <vom>|<zum>`.
- **Die API ist Prüfreferenz, nie Merkmal.** In B und D sagt sie, welcher
  Long-Poll-Block zu welcher Meldung gehört (Schritt F).
- **Anker mit `zeit_unsicher`** bleiben in den Tabellen, zählen aber in keiner
  Zusammenfassung mit, die vom Zeitpunkt abhängt.
- **Kontext** um den Anker: −10 s bis +40 s (`KONTEXT_VOR_NS`,
  `KONTEXT_NACH_NS`). Das ist der Analysebereich, nicht die Fensterlänge der
  Merkmale.
- Der zeitliche Abstand der Aufnahmen (August gegen September) wird vorerst
  nicht ausgewertet.

---

## 2. Die Schritte

| Schritt | Frage | Ausgabe |
|---|---|---|
| 0 | Stimmt die Eingabe? Was liegt vor? | `events_runs.csv` |
| U1 | Was liegt je Run vor? (aus dem Kern) | `zigbee_inventar.csv`, `eth_inventar.csv`, `zeitverlauf/`, `auffaelligkeiten.csv` |
| S | Was stört unabhängig vom Ereignis, was fällt am Verkehr auf? | `events_stoerintervalle.csv` |
| A | Welcher Frame ist der Anker, und was liegt in seiner Nähe? | `events_anker.csv`, `events_beobachtungen.csv` |
| Z2–Z4, E2, E3, KR | wie in der Baseline, mit eingefrorenem Bezug | `events_zigbee_*.csv`, `events_eth_*.csv`, `events_kandidaten*.csv` |
| P | Was sieht ein Beobachter unmittelbar am Ereignis? | `events_primaersignatur.csv` |
| N | Was folgt: Pollnachlauf, abhängige Folgen, weiterer Verkehr? | `events_episode.csv` |
| F | Welcher eth0-Verkehr gehört zum Anker, mit welchem Versatz? | `events_folgeverkehr.csv` |
| V | Was unterscheidet Ereignisverkehr von der Baseline? | `events_vergleich.csv` |

Warum diese Reihenfolge: S kommt vor A, damit A Anker in einer Störung
kennzeichnen kann. P, N und F brauchen die Anker aus A, die Austausche aus Z3
und die Blöcke und Kandidaten aus E2 und KR. V stellt die Ergebnisse neben die
Dateien der Baseline.

---

## 3. Was je Schritt herauskam

### S Störintervalle
Drei Dinge werden auseinandergehalten:

| Kategorie | was | Behandlung | gefunden |
|---|---|---|---|
| Störung der Messung | Sniffer-Verlust, Fehlerschleife des Clients | Sonderintervall, im Umfang `ohne_sonderintervalle` herausgenommen | 6 Sniffer-Verluste, zusammen höchstens 0,26 % eines Runs; keine Fehlerschleife |
| bekanntes Nicht-Zielereignis | Systemmeldung der Anlage, aus der Referenz bekannt | bleibt enthalten; legitimer Verkehr und damit Hard Negative | 1 Batteriemeldung (E-M-D/run02) |
| Verkehrsbeobachtung | Cloud-Neuaufbau, Verbindung außer Takt, Verbindungsversuch; ohne Referenz | bleibt enthalten und wird markiert, weil sie die Reaktion auf ein Ereignis sein könnte | 1 Cloud-Neuaufbau (E-S-A/run02, 18,4 s nach einer Rückstellung) |

### A Ankertabelle
390 Referenzmeldungen. Jede Zuordnung Referenz → Funkframe war eindeutig.
Die 388 Ankerzeilen sind 387 verschiedene Funkframes: in E-W-B/run04 teilen
sich zwei Meldungen einen Frame.

| Status | Anzahl | Fälle |
|---|---|---|
| ok | 384 | |
| zeit_unsicher | 4 | E-M-D/run01 Bewegung; E-W-B/run03 Öffnen; E-W-B/run04 Schließen und die Erschütterung danach |
| kein_zigbee | 2 | Erschütterung nach Schließen (Beginn und Rückstellung) in E-W-D/run01 |

- In E-W-B/run04 haben „Schließen“ und „Erschütterung“ denselben Ankerframe.
  Der eigentliche Frame des Schließens fiel in eine Sniffer-Lücke; der Anker
  liegt 2,38 s nach der API-Zeit und ist als kausaler Anker unbrauchbar. Der
  Frame (Nr. 114, Zone-Status 0x0032) trägt die Bits CLOSED und VIBRATION;
  beide Anker sind `zeit_unsicher`. In Bilanzen: 388 Ankerzuordnungen, 387
  Frames, 384 zeitlich belastbar (`evaluation/ff1/ff1_referenzbilanz_*.csv`).
- API-Zeit minus Zigbee-Anker (Status ok, n = 228): Median 0,107 s, Mittel
  0,132 s, Spanne −0,020 bis 1,299 s.
- Nachbarn im Kontext (388 Anker): 138 ohne anderes Ereignis, 119 nur mit
  abhängigen Folgen, 131 mit konkurrierendem Ereignis. 250 haben also
  mindestens ein Nachbarereignis, 163 mindestens zwei.
- Unterschieden werden Primärereignis, induzierte Folge und Rückstellung.
  Der Bereich für P endet am nächsten Ereignis gleich welcher Art; die Episode
  endet erst am nächsten konkurrierenden Ereignis.

### P Primärsignatur
- **Ankerframe:** 388 von 388 haben 52 B, Datenframe vom Sensor an den
  Koordinator, mit Bestätigung, Pending-Bit im ACK nicht gesetzt. Die Länge
  52 B ist damit Messung, nicht mehr Parameter. Als ACK gilt der erste
  nachfolgende mit gleicher MAC-Sequenznummer innerhalb der Frist.
- **Gegenprobe:** 445 Frames mit 52 B von einem Sensorknoten = 387 Anker +
  6 Funkwiederholungen + 52 ohne Referenzmeldung (51 davon der zweite
  Austausch nach einer Bewegung, siehe N).

| Meldung | Primärsignatur ohne Wiederholungen | Anker | in der Baseline |
|---|---|---|---|
| Fenster auf, Fenster zu | `K>C:52 C>K:43` | 98 von 98 | 18-mal (2-h-Bericht) |
| Erschütterung, Beginn und Rückstellung, alle Arten | `K>C:52 C>K:43` | 236 von 237 | 18-mal |
| Bewegung | `K>C:52 K>C:51 C>K:43 C>K:43 C>K:48 C>K:48 K>C:43 K>C:43` | 47 von 49 | nie |

- Beim Kontaktknoten trennt die Signatur weder die Klassen noch das Ereignis
  vom 2-h-Bericht.
- Die Bewegungssignatur sieht aus wie der 52-B-Frame zusammen mit dem
  Routine-Austausch `K>C:51 C>K:43 C>K:48 K>C:43` (Baseline: 253-mal). Deutung.
- Gleiche Tokens hintereinander sind beim Bewegungsmelder verschiedene Frames
  (eigene Sequenznummern), keine Wiederholungen.

### N Episode
**Pollnachlauf** (Nachläufe, die einem Anker allein gehören, 232 von 384):

| Knoten | Polls | Dauer | nach letztem Datenframe | nächster Poll | ACKs mit Pending-Bit |
|---|---|---|---|---|---|
| Kontakt | 11 | 5,51 s | 5,51 s | 7,75 s | 186 von 2031 |
| Bewegung | 18 | 6,86 s | 2,47 s | 15,02 s | 395 von 881 |

- Jeder Anker hat einen Nachlauf; der erste Poll kommt im Median 0,50 s nach
  dem Anker. Die Werte sind in A bis D gleich.
- Folgt im Nachlauf ein weiteres Ereignis, verlängert er sich: die Dauer hängt
  am letzten Datenframe.
- Beim Kontaktknoten trägt ziemlich genau ein ACK je Ereignis das Pending-Bit.

**Abhängige Folgen:**

| | Anteil | Abstand zum Anker |
|---|---|---|
| Erschütterung nach Öffnen | 45 von 49 | 1,72 s (1,47 bis 2,12) |
| Erschütterung nach Schließen | 23 von 49 | 2,35 s (2,20 bis 2,50) |
| zweiter 52-B-Austausch nach Bewegung, ohne Referenzmeldung | 49 von 49 | rund 3,8 s (3,77 bis 3,89) |

**Rückstellung der Erschütterung:** 30,0 s nach dem Beginn, wenn nichts
dazwischenliegt (90 Fälle, ein Ausreißer mit 33,5 s). Wird das Fenster
geschlossen, während die Erschütterung vom Öffnen noch läuft, kommt keine neue
Beginn-Meldung, und die Rückstellung kommt 32,2 bis 32,5 s nach dem Schließen
(26 Fälle, bis 59,8 s nach dem Beginn). Deutung: der Sensor verlängert die
laufende Erschütterung. Das erklärt, warum nur knapp die Hälfte der
Schließungen eine eigene Erschütterung hat.

### F Folgeverkehr auf eth0
**Zuordnung auf A3 über die API-Referenz.** In den 18 Runs mit lokalem Client
gibt es 235 Long-Poll-Kandidaten und 235 API-Meldungen (234 Sensormeldungen,
1 Batteriestand). Ein Paar gilt nur, wenn Block und Meldung einander die
zeitlich nächsten sind; Reihenfolge und Anzahl gehen nicht ein. Alle 235 haben
genau einen Partner. Block minus Zustellzeit der API: Median −0,150 s, Spanne
−0,432 bis −0,106 s. Über die Referenzmeldung steht damit fest, welcher Block
zu welchem Anker gehört.

Die Paarung ist seit 27.10.2026 dauerhaft exportiert
(`ff1_auswertung/ff1_a3_paarung.py` → `evaluation/ff1/ff1_a3_paarung*.csv`: je
Kandidat und je Meldung Zeiten, nächste und zweitnächste Meldung, Status; je
Run die Mengenbilanz). Eine zusätzliche absolute Distanzgrenze ändert auf
diesen Daten nichts (keine Paarung über 0,432 s); ohne Mengenbilanz versagt die
Regel aber, wie die Baseline B-LONG zeigt (78 Kandidaten der Fehlerschleife
gegen 5 API-Meldungen). Für neue Daten ist eine Enthaltung bei fehlender
1:1-Bilanz oder eine Grenze ≤ 1 s vorzusehen.

Zwei Gegenproben sichern die Paarung ab:

- **Abstand:** Die nächste API-Meldung liegt höchstens 0,432 s vom Block
  entfernt, die zweitnächste mindestens 1,071 s (Verhältnis mindestens 2,5).
- **Dienst und Zustand gegen Blockgröße** (unabhängige Quellen: Mitschnitt des
  Clients und Paketgröße auf eth0). Jeder Zustand hat genau zwei Größen, und
  keine Größe kommt bei zwei Zuständen vor:

| Dienst, Zustand laut API | Nutzlast des Blocks | Fälle |
|---|---|---|
| ShutterContact OPEN | 1004 / 1785 B | 29 / 1 |
| ShutterContact CLOSED | 1006 B | 30 |
| LatestMotion MOTION | 1037 / 1818 B | 29 / 1 |
| VibrationSensor NO_VIBRATION | 1054 / 1835 B | 54 / 18 |
| VibrationSensor VIBRATION_DETECTED | 1060 / 1841 B | 64 / 8 |
| BatteryLevel (Systemmeldung) | 945 B | 1 |

| Sicht | Anker mit Block | in ±0,5 s | Versatz (Median, Spanne) |
|---|---|---|---|
| A3, Long-Poll (B, D), Referenz | 228 von 228 | 225 (98,7 %) | −0,033 s (−0,36 bis +1,11) |
| A2, Cloud (C, D), nächster Kandidat | 153 von 153 | 130 (85,0 %) | −0,037 s (−1,59 bis +0,15), nur eigene |
| A2, Cloud (A, B) | 0 von 231 | – | – |

Abdeckung je Toleranz:

| Toleranz | A3 (Referenz) | A2 nächster Kandidat | davon eigener |
|---|---|---|---|
| ±0,5 s | 225 von 228 | 130 von 153 | 130 |
| ±1 s | 227 | 132 | 132 |
| ±2 s | 228 | 151 | 136 |
| ±5 s | 228 | 153 | 136 |
| nur 0 bis +0,5 s | 49 | 24 | 24 |

- 77 % der Versätze auf A3 sind negativ: die Uhren von Sniffer und
  eth0-Mitschnitt laufen auseinander. Nur nach dem Anker gesucht, fände man
  rund 22 % (A3) bzw. 16 % (A2).
- Die drei A3-Fälle über 0,5 s (0,75, 0,98 und 1,11 s) haben alle eine um
  781 B größere Nutzlast (siehe unten). Hypothese, nicht belegt: die Meldung
  wird dort erst mit der nächsten Abfrage zugestellt.
- **Auf A2 steigt die Abdeckung ab ±2 s nur scheinbar:** Die 17 zusätzlichen
  Treffer sind induzierte Erschütterungen, die den Block des Öffnens erben
  (Blockpause 1,78 s). Eigene Kandidaten bleiben 136.
- **Die Regel „nächster Kandidat“ irrt bei dichten Ereignissen.** Gegen die
  Referenz geprüft (228 Anker): 1 falscher Block (E-W-B/run02, Erschütterung
  nach Schließen: eine Rückstellung mit 1054 B liegt näher als der eigene
  Block mit 1841 B) und 1 richtiger Block, der einem Nachbarereignis näher
  liegt (E-W-B/run01, erstes Öffnen).
- **A3, Nutzlast des Blocks vom Controller (Referenz):** Öffnen 1004 B,
  Schließen 1006 B, Bewegung 1037 B, Rückstellung 1054 B, Beginn der
  Erschütterung 1060 B, ohne Überschneidung. In 28 Fällen liegt der Wert
  781 B höher (1785, 1818, 1835, 1841). Gemessen ist: in genau diesen Fällen
  weicht schon der zweite Block der Verbindung ab statt des dritten, und
  781 B ist die Größe des zweiten Blocks im Leerlauf. Seit der Phase-2-Analyse
  (`03_IDS/scripts/phase2_a3_nutzlast.py`, 20.10.) ist bekannt: alle 28 Fälle
  liegen 1,035–1,048 s nach dem Verbindungsaufbau, keiner der 207
  Dreiblock-Fälle unter 1,2 s, keiner im ersten Zyklus, verteilt über alle
  Aufnahmetage. Beobachtet sind Längen- und Zeitmuster; die Erklärung
  (Zusammenfassung des regulären 781-B-Anteils mit dem ereignisbezogenen
  Anteil in einem Block) ist damit vereinbar, der Anwendungsmechanismus selbst
  ist nicht beobachtet. Alle 234 Sensor-Kandidaten liegen in dieser Menge.
- **Kein A3-Kandidat bleibt ungeklärt.** Drei gehören zu keiner Meldung mit
  Zigbee-Anker, alle drei erklärt die API: die Batteriemeldung (945 B,
  E-M-D/run02) und Beginn und Rückstellung der Erschütterung in E-W-D/run01,
  deren Funkframes in der Referenz fehlen (1060 und 1054 B). Aus dem einen
  945-B-Fall folgt keine Regel für Systemmeldungen.
- **A2:** ohne verbundene App kein Folgeverkehr. Mit App streut die Blockgröße
  stark (Öffnen 1317 bis 4980 B). 509 Kandidaten in C und D liegen nicht in
  der Nähe eines Ankers; eine Referenz zum Prüfen gibt es dort nicht.
- Der zweite Bewegungsaustausch erzeugt keinen Long-Poll-Block.

### V Vergleich mit der Baseline
Beide Seiten nur aus dem Verkehr, mit derselben Definition. Jeweils
Baseline | Ereignisaufnahmen:

| Kenngröße | A | B | C | D |
|---|---|---|---|---|
| A1-Kandidaten je h | 0,48 \| 52,9 | 0,47 \| 52,7 | 0 \| 51,3 | 0 \| 52,2 |
| A3-Kandidaten je h | – | 3,1 \| 45,9 | – | 0 \| 46,9 |
| A3 mit Ereignisgröße je h | – | 0 \| 45,9 | – | – \| 46,3 |
| A2-Kandidaten je h | 0,64 \| 0,59 | 1,81 \| 0 | 181,7 \| 194,2 | 167,1 \| 189,8 |
| Kopplung A1→A3, ±0,5 s | – | 0 von 12 \| 0,877 | – | – \| 0,875 |
| Kopplung A1→A2, ±0,5 s | 0 \| 0 | 0 \| 0 | – \| 0,730 | – \| 0,795 |
| A3-Kandidat in ±0,5 s: Zufall \| Anker | – | 0 \| 0,993 | – | 0 \| 0,987 |
| A2-Kandidat in ±0,5 s: Zufall \| Anker | 0 \| 0 | 0,0002 \| 0 | 0,051 \| 0,808 | 0,047 \| 0,893 |
| Pollfolge Kontakt (Polls, Dauer) | 13, 7,2 s \| 11, 5,5 s | 13, 7,2 \| 11, 5,5 | 12, 5,5 \| 11, 5,5 | 14, 7,7 \| 11, 5,5 |
| Pollfolge Bewegung (Polls, Dauer) | 8, 2,5 s \| 18, 6,8 s | 8, 3,2 \| 18, 6,9 | 8, 3,0 \| 18, 6,9 | 7, 2,5 \| 19, 6,8 |

- In 25,5 h Baseline hat keiner der 79 Long-Poll-Kandidaten eine
  Ereignisgröße (74 davon haben 1630 B); in den Ereignisruns 234 von 235.
- Der 2-h-Bericht erzeugt keinen Long-Poll-Block; ein Ereignis praktisch immer.
  Die fehlenden 12 % in der Zeile „Kopplung A1→A3“ sind vor allem der zweite
  Bewegungsaustausch und Funkwiederholungen.
- **Die zeitliche Kopplung sagt auf A2 mehr als die Kandidatenrate.** In
  Baseline C und D gibt es keinen 52-B-Frame, die Zeile „Kopplung A1→A2“ ist
  dort leer. Der Vergleich gegen den Zufallswert aus K1 füllt sie: Um einen
  beliebigen Zeitpunkt liegt in rund 5 % der Fälle ein A2-Kandidat, um einen
  Ereignisanker in 81 bis 89 %.
- Die Baseline-Basis ist in C und D klein (0,2 bzw. 0,5 h).

---

## 4. Probleme und wie sie gelöst wurden

| Problem | Lösung |
|---|---|
| Eingefrorener Bezug: die Ereignisanalyse hätte Blockpause und Klassen aus den Ereignisdaten neu gelernt | `baseline_bezug.json`, `lade_bezug`/`schreibe_bezug` im Kern; Baseline-Ausgaben blieben bytegleich |
| Drei Frames ohne MAC-Sequenznummer (E-W-C/run01) ließen Z4 abbrechen | Z4 behandelt sie als „nie eine Wiederholung“; Herkunft ungeklärt |
| Zwei Ereignisse näher als 2 s stehen im selben Z3-Austausch | P schneidet am nächsten Anker (`p_bis_ns`, ungerundet in ns) |
| Erster Entwurf fasste gleiche Tokens als Wiederholung zusammen | widerlegt an den Sequenznummern; entfernt werden nur Frames mit `is_retransmission` |
| `lief_schon` war zu grob (regulärer Poll zufällig kurz vor dem Anker) | zwei kurze Abstände nötig |
| Rückstellung „30 s nach Beginn“ stimmte bei Öffnen nur in 19 von 45 Fällen | getrennt nach „Ereignis dazwischen“; Regel: 30 s nach der letzten Erschütterung |
| Baseline-K1 zählte nur nach dem Anker | K1 symmetrisch, Toleranz als `KOPPLUNG_TOLERANZ_S` festgelegt |
| F ordnete jedem Anker den zeitlich nächsten Long-Poll-Block zu; bei dichten Ereignissen war das in zwei Fällen falsch oder wurde verworfen | Zuordnung über die API-Referenz (235 von 235 eindeutig); die Nächster-Kandidat-Regel bleibt als Sicht des Beobachters, mit ausgewiesenem Fehler |
| „Kandidaten ohne Anker“ hießen Fehlkandidaten, obwohl API-Meldungen sie erklären | eigene Kategorie „ohne Zigbee-Anker“, danach Prüfung gegen die API |
| Batteriemeldung war als Störintervall eingetragen | eigene Kategorie „bekanntes Nicht-Zielereignis“ (Hard Negative), getrennt von Messstörung und Verkehrsbeobachtung |

---

## 5. Was das für die Merkmale bedeutet

### Zigbee (Sicht A1)
- **Kandidat:** Datenframe von 52 B von einem Sensorknoten. Recall 100 % der
  Anker; Hintergrund 0,5 je Stunde (2-h-Bericht).
- **Sensor:** Bewegung gegen Kontaktknoten trennt die Signatur (Folgeframe
  51 B wenige ms danach).
- **Meldungsart am Kontaktknoten:** nicht aus dem Einzelframe. Nur aus der
  zeitlichen Struktur: zweiter 52-B-Frame nach 1,5 bis 2,5 s (induzierte
  Erschütterung), 52-B-Frame rund 30 s später (Rückstellung).
- **Öffnen gegen Schließen:** auf der Funkseite kein trennendes Merkmal außer
  der Verzögerung der Erschütterung (1,7 gegen 2,4 s), und die gibt es nur,
  wenn eine folgt. Kritischster Punkt für A1.
- **Pollnachlauf** ist stabil, trennt aber beim Kontaktknoten nicht vom
  Check-in. Bei der Bewegung ist er mehr als doppelt so lang wie in der
  Baseline.
- **Pending-Bit** im ACK auf den Anker ist konstant und trägt nichts.

### eth0 im lokalen Netz (Sicht A3)
- In den 18 B/D-Ereignisruns ist die Nutzlast des abweichenden Long-Poll-Blocks
  je Dienst und Zustand der API eindeutig (zwei Größen je Zustand, keine Größe
  bei zwei Zuständen; 234 Sensor-Kandidaten), auch Öffnen gegen Schließen. Das
  ist eine beobachtete Zuordnung Nutzlast → Dienst-/Zustandsklasse der API,
  keine Aussage über die physische Ursache (eine Erschütterungsmeldung kann
  eigenständig oder kontaktinduziert sein) und keine Vollständigkeitsaussage
  für andere Daten (Präzisierung 27.10.2026). Es bleibt eine Regeltabelle
  (D7), kein Modell. Die Größen müssen am Trainingsteil gelernt werden.
- Kein ungeklärter Kandidat in den B- und D-Ereignisruns; 0 mit
  Ereignisgröße in 25,5 h Baseline.
- Die Zuordnung Block → Funkframe allein über die Zeit ist bei dichten
  Ereignissen nicht sicher (1 von 228 falsch).

### eth0 am Netzübergang (Sicht A2)
- Nur mit verbundener App gibt es überhaupt Folgeverkehr.
- Die Kandidatenrate ist mit und ohne Ereignis gleich; die Blockgröße streut.
  A2 taugt nicht als eigenständiger Detektor, höchstens als Zusatzmerkmal mit
  Anker von der Funkseite.

### Fusion
- **Kopplung A1→A3 in ±0,5 s** trennt den 2-h-Bericht (0 von 12) vom Ereignis
  (98,7 % der Anker). Stärkstes Argument für ein Cross-Layer-Merkmal.
- **Kopplung A1→A2 in ±0,5 s** (nur mit App): 85 % der Anker gegen rund 5 %
  Zufall. Eine größere Toleranz vermischt Nachbarereignisse.
- „Irgendein eth0-Block in der Toleranz“ ist wertlos (Zufall 21 bis 32 % auf
  A2); nur Kandidaten zählen.

### Fenster und Negativklasse
- **Primärfenster (D1):** Die Primärsignatur ist nach rund 0,5 s vollständig,
  der Nachlauf nach 5,5 s (Kontakt) bzw. 6,9 s (Bewegung). Die induzierte
  Erschütterung liegt bei 1,5 bis 2,5 s, der zweite Bewegungsaustausch bei
  3,8 s.
- **Episodenfenster (D2):** Die Rückstellung liegt 30 s nach der letzten
  Erschütterung, also bis 60 s nach dem Beginn. Ein festes Fenster von
  30 bis 35 s schneidet sie in 26 von 45 Fällen nach dem Öffnen ab.
- **Duplikate:** Der zweite Bewegungsaustausch und Rückstellungen sind
  A1-Kandidaten ohne eigenes Primärereignis und müssen zusammengefasst werden.
- **Hard Negatives:** der 2-h-Bericht (gleiche Signatur wie ein
  Kontaktereignis) und Check-ins mit Pollfolge.

---

## 6. Offene Punkte

- Herkunft der drei Frames ohne Sequenznummer in E-W-C/run01.
- Der Funkframe einer Rückstellung in E-W-D/run01 ist im Mitschnitt vorhanden,
  fehlt aber in `zigbee_events.csv` (Pipeline nicht geändert).
- Einzelfälle: ein einzelner `C>K:43` 2,5 s nach einem Schließen; eine
  Rückstellung nach 33,5 s.
- Kopplung ohne Ereignis ist in C und D nicht gemessen (kein 52-B-Frame in den
  kurzen Baselines) und beruht für A3 auf 12 Fällen.
- Vergleich August gegen September und Unterschiede zwischen den
  Konfigurationen sind zurückgestellt; A, C und D haben je Klasse zwei Runs.
- Merkmalsliste (D9) und Fenster (D1, D2) sind noch nicht festgelegt.

---

## 7. Suchparameter im Skript

| Parameter | Wert | wofür |
|---|---|---|
| `KONTEXT_VOR_NS`, `KONTEXT_NACH_NS` | 10 s, 40 s | Analysebereich um den Anker |
| `ANKER_TOLERANZ_NS` | 10 s | Zuordnung Referenzmeldung → Funkframe |
| `ACK_FRIST_NS` | 100 ms | Zuordnung ACK → Frame (gemessen: höchstens 21,3 ms) |
| `F_SUCHE_NS` | 5 s | Suche des eth0-Kandidaten um den Anker |
| `KOPPLUNG_TOLERANZ_S` (Kern) | 0,5 s | Kopplung der Kanäle, symmetrisch (D6) |
| `KANDIDAT_LAENGEN_B` (Kern) | 52 B | A1-Kandidat; in P als Messung bestätigt |
