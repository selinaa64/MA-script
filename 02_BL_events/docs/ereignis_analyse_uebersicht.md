# Ereignisanalyse: was gemacht wurde, warum, und was daraus folgt

Stand: 02.10.2026. Bezieht sich auf `NEW_analysis_captures/analyze_events.py`,
`NEW_analysis_captures/analyse_kern.py` und die Ausgaben unter
`pipeline_output/analysis_new/events/`. Alle Zahlen stammen aus diesen
Ausgaben. Plan dazu: `docs/feature_sets_event_classifier_ids_aktualisiert_v3.md`,
Phase 2. Gegenstück für die Baseline: `docs/baseline_analyse_uebersicht.md`.

Alle Schritte des Durchlaufs sind umgesetzt. Deutungen sind als Deutung
gekennzeichnet: der Inhalt der Frames und Records ist verschlüsselt, gemessen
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
7 Störintervalle in 30 Runs: 6 Sniffer-Verluste, 1 Systemmeldung
(Batteriestand, E-M-D/run02). Zusammen höchstens 0,26 % eines Runs. Keine
Fehlerschleife des Clients.

Am Verkehr erkannte Vorgänge (Cloud-Neuaufbau, Verbindung außer Takt,
Verbindungsversuch) gelten hier als **Beobachtung**, nicht als Störung, weil
sie die Reaktion auf ein Ereignis sein könnten. Gefunden wurde eine: ein
Cloud-Neuaufbau in E-S-A/run02, 18,4 s nach einer Rückstellung.

### A Ankertabelle
390 Referenzmeldungen. Jede Zuordnung Referenz → Funkframe war eindeutig.

| Status | Anzahl | Fälle |
|---|---|---|
| ok | 384 | |
| zeit_unsicher | 4 | E-M-D/run01 Bewegung; E-W-B/run03 Öffnen; E-W-B/run04 Schließen und die Erschütterung danach |
| kein_zigbee | 2 | Erschütterung nach Schließen (Beginn und Rückstellung) in E-W-D/run01 |

- In E-W-B/run04 haben „Schließen“ und „Erschütterung“ denselben Ankerframe.
  Der eigentliche Frame des Schließens fiel in eine Sniffer-Lücke; der Anker
  liegt 2,38 s nach der API-Zeit und ist als kausaler Anker unbrauchbar.
- API-Zeit minus Zigbee-Anker (Status ok, n = 228): Median 0,107 s, Mittel
  0,132 s, Spanne −0,020 bis 1,299 s.
- Nachbarn im Kontext (388 Anker): 138 ohne anderes Ereignis, 119 nur mit
  abhängigen Folgen, 131 mit konkurrierendem Ereignis.
- Unterschieden werden Primärereignis, induzierte Folge und Rückstellung.
  Der Bereich für P endet am nächsten Ereignis gleich welcher Art; die Episode
  endet erst am nächsten konkurrierenden Ereignis.

### P Primärsignatur
- **Ankerframe:** 388 von 388 haben 52 B, Datenframe vom Sensor an den
  Koordinator, mit Bestätigung, Pending-Bit im ACK nicht gesetzt. Die Länge
  52 B ist damit Messung, nicht mehr Parameter.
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

| Sicht | Anker mit Kandidat | in ±0,5 s | Versatz (Median, Spanne) | Kandidaten ohne Anker |
|---|---|---|---|---|
| A3, Long-Poll (B, D) | 228 von 228 | 99,1 % | −0,033 s (−0,36 bis +0,98) | 2 |
| A2, Cloud (C, D) | 153 von 153 | 85,0 % | −0,037 s (−1,59 bis +0,15) | 509 |
| A2, Cloud (A, B) | 0 von 231 | – | – | 1 |

- Rund 80 % der Versätze sind negativ: die Uhren von Sniffer und
  eth0-Mitschnitt laufen auseinander. Nur nach dem Anker gesucht, fände man
  22 % (A3) bzw. 16 % (A2).
- **A3, Nutzlast des abweichenden Blocks vom Controller:** Öffnen 1004 B,
  Schließen 1006 B, Bewegung 1037 B, Rückstellung 1054 B, Beginn der
  Erschütterung 1060 B, ohne Überschneidung. In 26 Fällen liegt der Wert
  781 B höher, weil schon der zweite Block des Zyklus abweicht.
- Die zwei A3-Kandidaten ohne Anker: die Batteriemeldung (945 B) und eine
  Rückstellung, deren Funkframe in der Referenz fehlt.
- **A2:** ohne verbundene App kein Folgeverkehr. Mit App streut die Blockgröße
  stark (Öffnen 1317 bis 4980 B). Die induzierte Erschütterung teilt sich den
  Block fast immer mit dem Öffnen (17 von 18), weil sie näher liegt als die
  Blockpause von 1,78 s.
- Der zweite Bewegungsaustausch erzeugt keinen Long-Poll-Block.

### V Vergleich mit der Baseline
Beide Seiten nur aus dem Verkehr, mit derselben Definition. Jeweils
Baseline | Ereignisaufnahmen:

| Kenngröße | A | B | C | D |
|---|---|---|---|---|
| A1-Kandidaten je h | 0,48 \| 52,9 | 0,47 \| 52,7 | 0 \| 51,3 | 0 \| 52,2 |
| A3-Kandidaten je h | – | 3,1 \| 45,9 | – | 0 \| 46,9 |
| A3 mit Ereignisgröße je h | – | 0 \| 45,6 | – | – \| 46,3 |
| A2-Kandidaten je h | 0,64 \| 0,59 | 1,81 \| 0 | 181,7 \| 194,2 | 167,1 \| 189,8 |
| Kopplung A1→A3, ±0,5 s | – | 0 von 12 \| 0,877 | – | – \| 0,875 |
| Kopplung A1→A2, ±0,5 s | 0 \| 0 | 0 \| 0 | – \| 0,730 | – \| 0,795 |
| Pollfolge Kontakt (Polls, Dauer) | 13, 7,2 s \| 11, 5,5 s | 13, 7,2 \| 11, 5,5 | 12, 5,5 \| 11, 5,5 | 14, 7,7 \| 11, 5,5 |
| Pollfolge Bewegung (Polls, Dauer) | 8, 2,5 s \| 18, 6,8 s | 8, 3,2 \| 18, 6,9 | 8, 3,0 \| 18, 6,9 | 7, 2,5 \| 19, 6,8 |

- In 25,5 h Baseline hat keiner der 79 Long-Poll-Kandidaten eine
  Ereignisgröße; in den Ereignisruns 233 von 235.
- Der 2-h-Bericht erzeugt keinen Long-Poll-Block; ein Ereignis praktisch immer.
  Die fehlenden 12 % auf der Ereignisseite sind vor allem der zweite
  Bewegungsaustausch und Funkwiederholungen.
- Die Baseline-Basis ist in C und D klein (0,2 bzw. 0,5 h, kein 52-B-Frame).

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
- Die Nutzlast des abweichenden Long-Poll-Blocks bestimmt die Meldungsart
  vollständig, einschließlich Öffnen gegen Schließen. Das bleibt eine
  Regeltabelle (D7), kein Modell. Die Größen müssen am Trainingsteil gelernt
  werden.
- Fehlkandidaten: 2 in allen B- und D-Ereignisruns, 0 mit Ereignisgröße in
  25,5 h Baseline.

### eth0 am Netzübergang (Sicht A2)
- Nur mit verbundener App gibt es überhaupt Folgeverkehr.
- Die Kandidatenrate ist mit und ohne Ereignis gleich; die Blockgröße streut.
  A2 taugt nicht als eigenständiger Detektor, höchstens als Zusatzmerkmal mit
  Anker von der Funkseite.

### Fusion
- **Kopplung A1→A3 in ±0,5 s** trennt den 2-h-Bericht (0 von 12) vom Ereignis
  (99,1 % der Anker). Stärkstes Argument für ein Cross-Layer-Merkmal.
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
