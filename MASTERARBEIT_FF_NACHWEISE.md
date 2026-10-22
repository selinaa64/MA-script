# MASTERARBEIT_FF_NACHWEISE – Forschungsfragen, wissenschaftlicher Kontext, Nachweise, Ergebniskapitel, Thesis-Zuordnung (Stand 22.10.2026)

Zweck: Je Forschungsfrage steht hier, welche Untersuchung sie beantwortet, mit welchen Skripten, Daten und Metriken, was belegt ist (mit Status), was fehlt und wo es in der Thesis hingehört. Die Literaturpositionierung folgt dem ChatGPT-Bericht `FF2_Kritische_Literaturpruefung_und_Minimalplan_2026-10-21.md` (Downloads, 21.10.2026). Die Implementierung ist in `MASTERARBEIT_PIPELINE_VERSTEHEN.md` erklärt (je Schritt mit Thesis-Zeile), die Restarbeit und Korrekturlisten stehen in `MASTERARBEIT_RESTPLAN.md`. Abschnitt 1b (wissenschaftlicher Kontext, Lücken, Beitrag) und Abschnitt 8 (Zuordnung zu den Thesis-Kapiteln 4–8) sind am 22.10.2026 ergänzt.

**Status:** **I** implementiert · **T** getestet · **E** auf Entwicklungsdaten ausgewertet · **U** unabhängig bestätigt · **G** geplant. „E“ heißt immer: Schwellen, Varianten oder Tabellen wurden an denselben Daten entwickelt; die Zahl ist eine Entwicklungskennzahl.

**Feste Nenner (nie mischen):** FF1: 197 Zielereignisse mit sicherem Anker (43 Entwicklungsruns), 38,72 h Baseline (13 Runs); B/D: 117 Ziele, 25,98 h Baseline (9 Runs). FF2 (E0): 117 Sensormeldungen, 143 A1-Entscheidungen (Classifier LR), 117 (Oracle), 31,06 h Exposition. Holdout GEN: 10 Ziele; COMBI: 11 Ziele.

---

## 1. Forschungsfragen (Wortlaut aus `01_einleitung.tex`, Working Tree 21.10.2026)

**FF1 – Ereignisrekonstruktion.** Mit welcher Zuverlässigkeit lassen sich physische Sensorereignisse eines hub-basierten Zigbee-Smart-Home-Systems im fortlaufenden Betrieb aus Metadaten des verschlüsselten Funk- und IP-Verkehrs rekonstruieren, und inwiefern wird diese Rekonstruktion durch die verfügbaren Metadaten sowie die Beobachtungsbedingungen begrenzt?
- FF1.1: Welche Grenzen ergeben sich bei der kontinuierlichen Rekonstruktion von Sensorereignissen aus verschlüsselten Zigbee-Metadaten durch mehrdeutige oder ausbleibende Meldungen, Hintergrundverkehr und die Verarbeitungsschritte der Erkennung, und wie beeinflussen diese Faktoren die Erkennungszuverlässigkeit?
- FF1.2: Welche Informationen über dieselben physischen Sensorereignisse lassen sich im Zigbee-Funkverkehr und in den untersuchten IP-Verbindungen des Smart-Home-Controllers erkennen, und wie unterscheiden sich die Möglichkeiten und Grenzen ihrer Rekonstruktion in Abhängigkeit von Beobachtungsposition, Kommunikationspfad und Beobachtervoraussetzungen?

**FF2 – Sicherheitsorientierte Konsistenzprüfung.** Unter welchen Beobachtungsbedingungen lassen sich fehlende oder abweichende Korrespondenzen zwischen aus verschlüsselten Zigbee-Metadaten rekonstruierten Sensorereignissen und ereignisbezogenen Signaturen im lokalen verschlüsselten IP-Verkehr feststellen, und wie beeinflussen die Beobachtungsqualität und Fehler der vorgeschalteten Ereignisrekonstruktion die Aussagekraft dieses Abgleichs?
- FF2.1: Welche Einschränkungen der Funk- und lokalen IP-Beobachtung lassen sich aus passiven Netzwerkmetadaten erkennen, und welche Auswirkungen haben sie auf die Beurteilbarkeit von Sensorereignissen?
- FF2.2: Wie verändert die Berücksichtigung der Beobachtungsqualität die Fehlalarmhäufigkeit, die Erkennung von Inkonsistenzen und den Anteil nicht entscheidbarer Fälle gegenüber einem einfachen ereignisbasierten Abgleich?
- FF2.3: Wie verändern Fehler der vorgeschalteten metadatenbasierten Ereignisrekonstruktion die Entscheidungen der Konsistenzprüfung gegenüber einer Auswertung mit Referenzereignissen?

Der ChatGPT-Bericht vom 21.10. lässt FF1 und FF2 unverändert (Abschnitt F). Die Forschungsfragen werden nicht von mir geändert.

---

## 1b. Wissenschaftlicher Kontext: was FF1 und FF2 untersuchen, was bekannt ist, was die Implementierung beiträgt (Stand 22.10.2026)

Grundlage: Forschungsfragen im Wortlaut (Abschnitt 1), die am Original geprüfte Literatur in `berichte/literatur/LUECKENMATRIX_2026-10-19.md` (34 Paper, Fundstellen mit Seitenangabe) und die verifizierte Implementierung in `MASTERARBEIT_PIPELINE_VERSTEHEN.md`. Nur dort belegte Aussagen; Kennzeichnung [Lit G*] = Lückenmatrix-ID, [Impl] = im Repo verifiziert, [offen] = nicht belegt. Die Literatursammlung ist nicht systematisch erhoben (Abdeckungsvorbehalt in der Lückenmatrix, Abschnitt 0); „in der gesichteten Literatur“ ist mitzulesen.

### Was FF1 konkret untersucht

FF1 fragt nach der Zuverlässigkeit der Rekonstruktion physischer Sensorereignisse (Fenster öffnen/schließen, Erschütterung, Bewegung) aus Metadaten des verschlüsselten Verkehrs eines hub-basierten Zigbee-Systems im fortlaufenden Betrieb, und nach den Grenzen dieser Rekonstruktion. Konkret untersucht die Implementierung [Impl]:
- **FF1.1 (Grenzen im Zigbee-Strom):** Der 52-B-Datenframe des Sensors an den Koordinator ist für Öffnen, Schließen und Erschütterung identisch (`ff1_primaersignatur.csv`: 49/49/49). Die Klasse folgt nur aus dem Folgeverkehr im Kontextfenster (zweiter 52-B-Frame der induzierten Erschütterung, Polls, ACK-Pending) und aus dem Zustand des Sensors (Schließen bei aktivem Erschütterungszustand löst keinen zweiten Frame aus: 26/27). Dazu kommen Hintergrundmeldungen mit derselben Signatur (2-h-Statusreports) und die Verarbeitungsstufen (Kandidat → Klasse → Nachverarbeitung R1/B1), deren Anteil an den Fehlern getrennt bilanziert wird (`ff1_stufen.csv`).
- **FF1.2 (Positionen):** Dieselben Ereignisse werden an drei Positionen beobachtet: A1 Zigbee-Funk ohne Schlüssel, A2 Cloud-Uplink tcp/443, A3 lokaler Long-Poll tcp/8444. Für jede Position werden Candidate Recall, Klassifikationsgüte, Fehlalarme und Latenz auf gemeinsamen Ereignismengen berichtet (`ff1_positionen.csv`), und die Beobachtervoraussetzungen (Schlüssel, App-Zustand, authentifizierter Client) sind je Position benannt.

### Was FF2 konkret untersucht

FF2 erweitert die Ereignisinferenz zu einer passiven Konsistenzprüfung der Meldekette: Erscheint zu jedem aus A1 rekonstruierten Ereignis die erwartete lokale Zustellung als A3-Metadatensignatur im Zeitfenster? Konkret [Impl]:
- **FF2.1:** Welche Einschränkungen der Beobachtung sind aus den Metadaten selbst erkennbar (Pfadindikatoren `a3_pfad`, `eth0_still`, `a2_luecke`; Funkindikator `a1_funk` über Sprünge des Security-Counters), wie oft lösen sie im Normalbetrieb aus, und mit welcher Latenz erkennen sie reale Störungen (Verfall in B-LONG, E7).
- **FF2.2:** Ändert ein Qualitätsarm (IDS1: Enthaltung statt Alarm, wenn kein Zustellnachweis und Pfad nicht tragfähig) Fehlalarme je Stunde, erkannte Inkonsistenzen und den Anteil nicht entscheidbarer Fälle gegenüber dem einfachen Abgleich (IDS0)?
- **FF2.3:** Wie verändern Fehler der Vorstufe (A1-Classifier statt Oracle-Anker, A3-Detektor statt Klartext) die Entscheidungen? Vier Eingabezellen auf identischen Fällen, Fehlerbilanz je Sensormeldung mit disjunkten Stufen.

### Was der Stand der Forschung bereits liefert (wird zitiert, nicht beansprucht)

| Etabliert [Lit] | Belege (Lückenmatrix Abschn. 1) | Folge für die Thesis |
|---|---|---|
| Ereignisinferenz aus verschlüsseltem IP-Verkehr (Längen, Richtung, Timing) | PINGPONG, IoTAthena, Ahsan, IoTEvent, ChatterHub, Apthorpe | „Metadaten verraten Ereignisse“ ist keine Neuheit; A2/A3 sind Anwendungen |
| Ereignis- und Zustandsinferenz aus Zigbee ohne Schlüssel | ZLeaks, ZPA, HoMonit, IoTGaze, Peek-a-Boo, Chen, Boiano | A1 ist eine etablierte Position |
| Kontinuierliche Erkennung im Strom (Burst, Fenster, Automaten) | HoMonit, IoTGaze, PINGPONG, Ahsan, ChatterHub | Stream-Prinzip bekannt; R1/B1 sind Instanzen |
| Zustandsbit gegen identische Signaturen | HoMonit (umgesetzt), IoTGaze (vorgeschlagen) | B1_trigger als Zustandsregel nicht als neu beanspruchen |
| Periodische Meldungen als Hintergrund | ZLeaks, Z-IoT, GHOST, Mainuddin | Statusreports sind Stand; neu ist nur ihre Rolle als Fehlalarmquelle je Zeit |
| Beobachtungsposition als Dimension (WAN/WLAN) | PINGPONG, IoTEvent, Apthorpe, ChatterHub | Positionsvergleich am IP-Pfad ist Stand |
| Konsistenzprüfung gegen Spezifikation, App-Logik, Logs | HoMonit, IoTGaze, CP-IoT, HAWatcher, HomeGuardian, Jiang, Sunar | Konsistenz als Prinzip ist Stand |
| Nicht-binärer Prüfausgang unter Unsicherheit | van der Aa, Pegoraro; Abstaining Classifier (Pietraszek, Bauer, Taleb laut ChatGPT-Bericht, nicht in der Lückenmatrix geprüft) | „nicht entscheidbar“ wird übernommen und zitiert |
| Fehlerfortpflanzung Vorstufe → Detektor | Khan 2024, van der Aa | Prinzip bekannt (Software-Logs) |
| Frame-Counter-Monotonie, Jamming-Wirkung, Koexistenz | Sadikin, Boranbay, Dash | Störursachen benannt |
| Event Interception als Angriffsklasse | ChatterHub, CP-IoT, HAWatcher | Motivation, keine eigene Angriffsneuheit |

### Welche offenen Fragen die Arbeit tatsächlich untersucht, und was die Implementierung dazu leistet

| Lücke [Lit] | Was die Implementierung dazu misst [Impl] | Belegstand | Grenze |
|---|---|---|---|
| **G1** Richtung binärer Zustandswechsel und Zustandsabhängigkeit aus schlüssellosen Zigbee-Metadaten | Primärsignatur identisch (49/49/49); Klasse nur aus Folgeverkehr; Schließen bei aktivem Erschütterungszustand 26/27 ohne zweiten Frame; Poll-Überlappung erklärt die 5-s-Stufe; B1_trigger als Zustandsregel mit Sensitivität (`ff1_zustand_haltezeit.csv`, `ff1_haltezeit5*.csv`, `ff1_sensitivitaet_*.csv`) | E (Entwicklungsdaten); Initialisierung/Resynchronisation des Zustands nicht untersucht | Haltezeit und Zustand sind im Testbed konfundiert (Protokoll mit fester Haltezeit) |
| **G2** Fehlalarme je Beobachtungszeit und Latenz im Zigbee-Strom | Alerts je Baselinestunde (0,465/h, 38,72 h), alle 18 Baseline-Meldungen 2-h-Berichte; Entscheidungszeit 4,6 s konstruktiv, A3-Latenz 0,248 s gemessen (`dedup/fehlalarme.csv`, `a3/latenz*`) | E; GEN/COMBI klein (U) | eine Installation, ein Gerät je Typ |
| **G3** Trennung der Fehlerquellen (Information vs. Verarbeitung) | Problem A (Oracle-Fenster) gegen Problem B (Strom) auf denselben Daten; Stufenbilanz Kandidat/Klasse/Nachverarbeitung (`ff1_stufen.csv`) | E | Problem-A-Design-Leakage (Varianten- und Modellwahl nach OOF) |
| **G4** Dieselbe Meldekette am Funk und an den IP-Pfaden mit gemeinsamer Referenz | A1/A2/A3 auf gemeinsamen Ereignismengen; A2 nur mit verbundener App ereignisgekoppelt (79/79 vs. 0/118); A3 0,975; Fusion strict 0,987; Zeitversatz Funk → Zustellung 0,107 s (`ff1_positionen.csv`, `fusion_a1a3/latenz.csv`) | E, GEN/COMBI klein | Konfiguration und Aufnahmemonat konfundiert; Mengen nicht gegeneinander vergleichbar |
| **G7** Passive, schlüssellose, ereignisweise Konsistenzprüfung derselben Meldekette an zwei Positionen | IDS0/IDS1 mit kausaler Paarung [−0,5; +1,5] s, drei getrennten Referenzen (Sensormeldung, Zustellung, Pfad) und 14 disjunkten Kategorien; E0 ohne reale Inkonsistenz; E7 liefert die erste reale Nichtzustellung (`03_IDS/output/e0_*`, `e7_*`) | I, T, E; U erst nach E7 | nur Bosch-Testbed; keine Angriffsaussage |
| **G8** Beobachtungsqualität als Entscheidungszustand im Strom, aus der Beobachtung selbst hergeleitet | Indikatoren aus Metadaten (SYN-Takt, Fehlerschleife, Stille, Counter-Sprung); IDS1 = IDS0 auf E0 (Null-Ergebnis, 0 Enthaltungen); G1 zeigt, dass die Pfadindikatoren den Verfall allein erkennen (3,0 s) (`e0_indikatoren.csv`, `g1_*`) | E; die Wirkung auf Fehlalarme je Zeit unter Störung erst E7 | Schwellen an E0 festgelegt (Zirkularität bei Fehlauslösungsraten) |
| **G9** Quantifizierte Fehlerfortpflanzung mit Oracle-Baseline auf identischen Fällen | Vier Zellen, Fehlerbilanz 98/16/2/1, alle 15 Alarme auf zwei Mechanismen zurückgeführt (Statusreport-Periodik, Blockverschmelzung); G2 Vierfelder 114/1/2/0 (`e0_fehlerbilanz.csv`, `g2_*`) | E | Fehlerverteilung aus einem Testbed |
| **G10** Beobachtbarkeit definierter Störungen je Position, legitimer Verlust vs. Eingriff | Counter-Sprünge = GT-Lücken (11/11) mit Lückenlatenz nur rückblickend; Verfall (B-LONG) am Pfad in 3,0 s; E7 als legitime Nichtzustellung mit Hypothesen vorab | E; E7 [G] | E1 (Client-Stopp) und E2 (synthetisch) nicht aufgenommen; keine Angriffsstörung |
| G11 (schwach) einfache vs. zeitbewusste Regeln | nur IDS0 vs. IDS0_naiv (unknown als Zustellung) | E | nicht als Lücke beansprucht |

### Systemspezifisch vs. methodisch übertragbar

**Systemspezifisch (nur Bosch-Testbed, eine Installation, ein Gerät je Typ):** die 52-B-Signatur und die 13 Merkmalswerte; die Nutzlasttabelle (1004/1006/1037/1054/1060/1818/1835/1841); Polltakte 7,5/15 s und 2-h-Supervision; 31,31-s-Long-Poll-Takt, 1,33-s-Fehlerschleife, 24-h-Abonnement; alle Schwellen (4,5 s, 29,9–33,6 s, ±0,5 s, 40 s, 30 s, 60 s); alle Kennzahlen (0,807, 0,975, 0,987, 0,483/h usw.).

**Methodisch übertragbar (als Verfahren, nicht als Zahl):** Oracle-Segmentierung gegen Strom zur Trennung von Informations- und Verarbeitungsfehlern (G3); Positionsvergleich auf gemeinsamen Ereignismengen mit getrennter Beobachtung und Erkennung (G4); Ereignisreferenz aus zwei unabhängigen Quellen (entschlüsselter Funk und API) mit Abnahme gegeneinander; kausale Entscheidungszeit und eins-zu-eins-Paarung; dreiteilige Referenz (Sensormeldung, Zustellung, Pfad) mit disjunkten Kategorien; Oracle-Zellen als Nullbaseline und Vierfelder-Bilanz der Vorstufe (G9); Enthaltung aus metadatenbasierten Qualitätsindikatoren (G8); Ablationsvergleich Pfadindikatoren vs. Abgleich (G1-Analyse); E7-Protokoll mit vorab registrierten Hypothesen.

### Was angesichts der Literatur nicht neu oder nicht ausreichend belegt wäre

| Behauptung | Warum nicht (Beleg) |
|---|---|
| „Metadaten verschlüsselten Verkehrs verraten Sensorereignisse“ | Kat. 1, viele Paper [Lit Abschn. 1] |
| „Cross-Layer-Abgleich Funk ↔ IP ist eine neue IDS-Idee“ | HoMonit, IoTGaze, CP-IoT, HAWatcher, IoTBystander prüfen Korrespondenzen über Kanäle; neu ist nur die enge Kombination passiv + schlüssellos + ereignisweise + zweite Beobachtung derselben Kette + evaluiert [Lit G7] |
| „Enthaltung / nicht entscheidbar ist ein neues Konzept“ | van der Aa, Pegoraro; Abstaining Classifier [Lit G8b] |
| „Fehlerfortpflanzung ist eine neue Fragestellung“ | Khan 2024, van der Aa [Lit G9]; neu ist nur die Oracle-Baseline auf identischen Fällen |
| „Zustandsverfolgung gegen identische Signaturen ist neu“ | HoMonit hat das Zustandsbit umgesetzt [Lit Abschn. 1] |
| „Das IDS erkennt Angriffe / Event Interception“ | nicht untersucht; E2 ist synthetisch und nicht aufgenommen; Pi ist Router, Client und Messpunkt, Interception am lokalen Pfad passiv nicht beobachtbar (`FF2_MACHBARKEIT_EVENT_INTERCEPTION_2026-10-17.md`); die Thesis sagt das selbst (Einleitung, letzter Satz zu FF2) |
| „IDS1 reduziert Fehlalarme“ | auf E0 nicht belegt (IDS1 = IDS0); erst E7 kann eine Enthaltung zeigen [offen] |
| „Der Abgleich leistet mehr als ein Pfadmonitor“ | auf E0 nicht belegt (G1: keine Pfadinformation über die Indikatoren hinaus); erst E7 [offen] |
| „Generalisiert über Installationen“ | ein Gerät je Typ, eine Installation; Boiano/PINGPONG/Ahsan zeigen Signaturdrift [Lit G6] |
| „Holdout nie verwendet“ | Holdout dreimal berührt (`holdout_protokoll.md`); GEN n = 10, COMBI n = 11 |
| Kennzahlen als unabhängige Schätzungen | Problem A: Varianten- und Modellwahl nach OOF (`problem_a_freeze.md`); FF2: Schwellen und Nutzlasttabelle an E0 entwickelt; alle Hauptzahlen sind Entwicklungskennzahlen (Status E) |

---

## 2. Nachweismatrix FF1

| FF | Untersuchung | Skripte | Daten | Metriken | Belegte Ergebnisse [Status] | Offene Nachweise | Thesis-Kapitel: Ist → Soll |
|---|---|---|---|---|---|---|---|
| **FF1 (Haupt)** Zuverlässigkeit im fortlaufenden Betrieb | Problem B: Kandidatenstrom A1 (R1, LR, B1_trigger), A3-Regeltabelle, Fusion A1+A3; Problem A als Separierbarkeitsgrundlage | `problem_b/build_candidates.py` → `classify_candidates.py` → `dedup_eval.py`; `build_candidates_a3.py` → `eval_a3.py`; `fusion_a1a3.py`; `models/train_eval.py` | 43 Entwicklungsruns, 197 Ziele, 38,72 h Baseline; B/D 117 Ziele | Macro-F1 Ereignisebene, Recall/Precision je Klasse, Fehlalarme eng/weit, Alerts je Baselinestunde, Latenz | A1: 0,807, 168/197, 64 FA weit (37 eng), 0,465/h, Latenz 4,6 s (Konstruktion) [E]. A3: 0,975, 114/117, 3 FA, Latenz 0,248 s [E]. A1+A3 strict 0,987 / 0 FA / 3 Ziele ohne Alert; fallback 0,953 / 14 FA [E]. Problem A pooled LR 0,866 (5 Klassen) [E]. Holdout GEN: A1 6/10, A3 9/10, strict 9/9, fallback 10/10 [U, n = 10]; COMBI: A1 7/11, A3 11/11, Fusion 11/11 [U, n = 11] | keine weiteren Rechnungen erlaubt (Freeze); Thesis-Text mit Zahlen aus `zahlen.tex`/CSV | `05_resultate` (Platzhalter, beschreibt Vorgängerpipeline), `05c_evaluation` (Platzhalter) → neues Kapitel „Ereignisrekonstruktion: Methode (Problem A/B), Ergebnisse, Holdout“ |
| **FF1.1** Grenzen: Mehrdeutigkeit, ausbleibende Meldungen, Hintergrund, Verarbeitungsschritte | Fehlerzerlegung je Stufe (Kandidat → Klasse → Nachverarbeitung); Erschütterungszustand und Haltezeit; Primärsignatur; Poll-Überlappung; Schwellensensitivität; periodische Statusreports | `ff1_auswertung/ff1_stufen.py`, `ff1_zustand_haltezeit.py`, `ff1_haltezeit5.py`, `ff1_sensitivitaet.py`; `03_IDS/scripts/phase2_statusreports.py` | 197 ok-Ziele, 118 Rückstellungen, 18 2-h-Berichte, 358 52-B-Frames des Kontaktsensors | Stufenbilanz, richtig je Stratum (Wilson deskriptiv), Periodenlänge, Rückstellspur | Primärsignatur `K>C:52 C>K:43` identisch für 49/49/49 open/close/shock [E]. Schließen bei aktivem Erschütterungszustand 26/27 ohne zweiten Frame, LR 9/27 vs. 21/22 inaktiv [E]. 5-s-Stufe nur durch Poll-Überlappung des Öffnens erkannt (2 Shocks mit demselben Muster als close) [E]. B1 untere Grenze kritisch (+0,2 s → 0,752), D6 invariant 0,45–0,75 s [E]. Hintergrund: 2-h-Statusreport (7 201,3 s, Zählerneustart je Report) ist die einzige Baseline-Fehlalarmquelle; Rückstellspur 66/67 vs. 0/20 [E, explorativ]. Verlust: Counter-Lücken, E-W-D run01 verlorener Frame (+2,2 s) erst +32,2 s sichtbar [E] | Kausalaussage Zustand vs. Haltezeit nicht möglich (konfundiert, nur 28-s-Stufe gemischt); keine neuen Aufnahmen vorgesehen | `04_implementierung` „Analyse der Sensorereignisse“ (leer) und `06_diskussion` Limitationen (Platzhalter) → Abschnitt „Grenzen der Rekonstruktion“ mit Stufenbilanz und Strata |
| **FF1.2** Positionen A1/A2/A3, Pfad, Voraussetzungen | Positionsvergleich auf gemeinsamen Ereignismengen (Beobachtung und Erkennung getrennt) | `ff1_auswertung/ff1_positionen.py`; `problem_b/eval_a2.py`, `eval_a3.py`, `fusion_a1a2.py`, `fusion_a1a3.py` | Ereignismengen D 39, B+D 117, C+D 79, pooled 197 | Anteil mit Sicht, Candidate Recall, Macro-F1, Fehlalarme, Latenz je Position | A1 passiv ohne Schlüssel: 0,807 (pooled), 0,815 (D); A3 nur mit authentifiziertem Client: 0,987 (D), 0,975 (B+D), Latenz 0,25 s; A2 passiv am Uplink: ereignisgekoppelt nur mit verbundener App (79/79 vs. 0/118), D 0,37–0,48; A1+A2 = A1; A1+A3 0,987 [E]. Zeitversatz: API-Empfang im Median 0,107 s nach dem Funkframe, A3-Block beginnt 0,15 s vor dem Empfang [E] | Mengen sind nicht gegeneinander vergleichbar (nur Zeilen derselben Menge); Konfiguration und Aufnahmemonat konfundiert | `04_implementierung` „Einfluss der Smartphone-Konfiguration“ (ausgearbeitet), „On-Demand-Synchronisation“ (Platzhalter) → Abschnitt „Beobachtungspositionen“ mit `ff1_positionen.csv` |

---

## 3. Nachweismatrix FF2

| FF | Untersuchung | Skripte | Daten | Metriken | Belegte Ergebnisse [Status] | Offene Nachweise | Thesis-Kapitel: Ist → Soll |
|---|---|---|---|---|---|---|---|
| **FF2 (Haupt)** Korrespondenzen A1 ↔ A3 feststellbar; Einfluss von Beobachtungsqualität und Vorstufenfehlern | IDS0 / IDS0_naiv / IDS1 mit kausaler Paarung, Referenzmatrix, vier Eingabezellen | `03_IDS/ids/*.py`, `scripts/run_e0_ff23.py` | E0: 27 B/D-Runs, 31,06 h, 117 Sensormeldungen, 143 Entscheidungen | 14 disjunkte Kategorien, unbegründete Alarme je Stunde, Enthaltungsanteil, Fehlerbilanz | E0: keine reale Inkonsistenz; IDS0 = IDS1 in allen 804 Entscheidungen; 15 Alarme LR×Detektor, alle erklärbar (14 Statusreports, 1 Block 1785 B) [I, T, E] | **U fehlt:** E1 (Client-Stopp) und E7 (Abonnementverfall) nicht aufgenommen; reale Nichtzustellung bisher Hypothese H7-b | `05_resultate` IDS-Abschnitt (Vorgängerkonzept: Replay, unbekannte Geräte) und `05c_evaluation` „Ergebnisse des IDS“ (Platzhalter) → eigenes Kapitel „Konsistenzprüfung“ (Struktur in `MASTERARBEIT_RESTPLAN.md` Abschnitt C (ehemals `THESIS_ABGLEICH_KAP45.md`) |
| **FF2.1** passiv erkennbare Einschränkungen der Funk- und IP-Beobachtung | Indikatoren `a3_pfad`, `eth0_still`, `a2_luecke`, `a1_funk`; Fehlauslösung und Zeitanteile auf E0; Counter-Sprünge gegen GT; Lückenlatenz | `03_IDS/ids/zustand.py`, `run_e0_ff23.py` (e0_indikatoren*, e0_counter_spruenge) | E0, 12 GT-Lücken, B-LONG (Verfall) | Zeitanteil je Zustand, Episoden, Treffer gegen GT, obere Schranke der Latenz | `inaktiv` nur in der Startphase (≤ 30,4 s je Run); Fehlerschleife: Verfall in B-LONG erkannt (89,9 s im Capture-Fenster) und eine Fehlauslösung (E-W-B run01, 3,1 s: SYN-Burst, zeitlich koinzident mit Zustellungen; keine Entscheidung betroffen); an allen 143 Entscheidungen (LR×Detektor) `aktiv` (`a1_funk = luecke` an 6 Entscheidungen ohne Wirkung, weil der Zustellnachweis vorrangig ist); 11 Counter-Sprünge = GT-Lücken; Lückenlatenz nur rückblickend, Abstand 0,5–479 s als obere Schranke, ein Fall mit 30,0 s [E] | Latenz des Pfadindikators bei realem Stopp/Verfall (E1/E7) [G]; G1 Ablationsvergleich auf E0 fertig (`scripts/g1_pfadbaseline.py`, `output/g1/`, `tab_g1_pfadmonitor.tex`): 2 Betriebsepisoden in 31,06 h, Verfall mit 3,0 s Latenz erkannt, an allen 143 Entscheidungen Pfad aktiv, Abgleich liefert auf E0 keine Pfadinformation über die Pfadindikatoren hinaus; 15 Alarme = 14 A1-Fehlalarme + 1 A3-unknown am Ziel [I, T, E]; Störphasen aus E7 je Phase vorbereitet [G] | kein Ist-Abschnitt → „Beobachtungsqualität“ mit `tab_indikatoren.tex`, `abb_counter_latenz.pdf` |
| **FF2.2** Wirkung der Beobachtungsqualität auf Fehlalarme, Inkonsistenzerkennung, nicht entscheidbare Fälle | drei Varianten auf E0, E1, E7, E2 | `entscheider.py`, `referenz.py`, `metriken.py` | E0 | unbegründete Alarme/h, korrekte/unbegründete Enthaltung, Übersehen, Anteil nicht entscheidbar | E0: Null-Ergebnis, IDS1 = IDS0 (0 Enthaltungen), 0,483 unbegründete Alarme/h, alle A1-bedingt [E] | **U fehlt:** E1/E7 sind der eigentliche Test (Enthaltung im Stopp konstruktionsbedingt; Kosten der Enthaltung bei realer Nichtzustellung). **Definitionsfrage K-1** (siehe RESTPLAN): IDS1-Enthaltung bei `ref_pfad = unzuverlaessig` und ausgebliebener Zustellung zählt nach `referenz.kategorie` als `enthaltung_korrekt`, nicht als „übersehen durch Enthaltung“; der Aufnahmeplan H7-c erwartet Letzteres | → Abschnitt „Varianten und Trade-off“ mit `tab_e0_zellen.tex`; E1/E7-Ergebnisse nach Aufnahme |
| **FF2.3** Vorstufenfehler vs. Referenzereignisse | vier Zellen (A1 Oracle/Classifier × A3 Oracle/Detektor), zusätzlich RF und D7 | `run_e0_ff23.py`, `metriken.fehlerbilanz` | E0, 117 Sensormeldungen | Entscheidungen und Kategorien je Zelle; Fehlerbilanz je Meldung (Stufe) | Oracle×Oracle 117/117 richtig; LR×Oracle 143 Entscheidungen, 14 Alarme (alle A1-Fehlalarme), 2 A1-Fehlen; Oracle×Detektor 1 Alarm (1785 B); LR×Detektor 98 ok / 16 a1_klasse_falsch / 2 a1_fehlen / 1 a3_nur_unknown; RF 150 Entscheidungen, D7 134; Klassenkonflikte 28–43 je Modell [E]. Ursachen: Statusreport-Periodik, +781-B-Verschmelzung bei Zyklusphase 1,04 s (28/28) [E, explorativ] | FF2.3 ist auf E0 beantwortbar; E7 ergänzt den Fall „reale Inkonsistenz“ [G]; G2 Populations- und Ausschlussbilanz fertig (`scripts/g2_abdeckung.py`, `output/g2/`, `tab_g2_kette.tex`, `tab_g2_vierfelder.tex`): 120 → 120 → 117 → 117 → 117 → 115 → 115 (114/1), Vierfelder LR×Detektor 114/1/2/0 (A3+ = tabellenbekannter Eintrag im Ankerfenster, unknown nie A3+, Anker = Root), A3 ohne A1 185 von 314 nie Alarm; Candidate Recall tautologisch [I, T, E] | → Abschnitt „Fehlerfortpflanzung“ mit `tab_fehlerbilanz.tex`, `abb_e0_bewertung.pdf`, `abb_statusreports.pdf`, `abb_a3_phase.pdf` |

**Nebenbefunde mit Nachweis (für Methode und Diskussion):**

| Aussage | Beleg | Status |
|---|---|---|
| Abonnement verfällt nach 24 h; Client erneuert nicht; Fehler −32001 im 1,33-s-Takt | Bosch Best Practice (GitHub `BoschSmartHome/bosch-shc-api-docs/best_practice`); B-LONG: erste Fehlerantwort 23,99 h nach erstem Zyklus; 74 Fehlerantworten im Capture-Fenster (92,5 s), 2 939 im Client-Log über 62 min | E (Beobachtung) + Hersteller; **Nichtzustellung bis E7 Hypothese** |
| Zustellung 0,107 s nach Funkframe; A3-Block 0,15 s vor Klartext-Empfang; `entscheidbar_ns` 0,075–0,175 s danach | `berichte/FF2_KRITISCHE_GEGENPRUEFUNG_UND_FINALER_PLAN.md` K6, `fusion_a1a3/latenz.csv` | E |
| Beobachtungsverlust am Funk mit unabhängiger Referenz | E-W-D run01: 2 API-Meldungen ohne Funkframe, Counter-Lücke 46621→46623 | E (Einzelfall) |
| Security-Counter nur in NWK-Datenframes (0x0001), nicht in Polls/ACKs | `zustand.py`, `03_IDS/docs/DOKU_FF2.md` Abschnitt E.7 (ehemals `PHASE2_ANALYSEN.md`) | E |
| Drift Zigbee/Pi −165 ppm, keine Aussage ändert sich | `qc/clock_drift/`, Stufe 1 und 2 | QC |
| Statusreports ohne Zustandswechsel werden nicht zugestellt (keine API-Meldung) | `api_events.csv` in Baselines, `03_IDS/docs/DOKU_FF2.md` Abschnitt E.7 (ehemals `PHASE2_ANALYSEN.md`) | E |

---

## 4. Literaturpositionierung (ChatGPT-Bericht 21.10.2026, hier nur die Konsequenzen)

**Was nach der Gegenprüfung nicht mehr als Neuheit behauptet werden darf:**

| Früherer Anspruch | Befund der Literaturprüfung | Konsequenz |
|---|---|---|
| Cross-Layer-Abgleich Funk ↔ IP als neue IDS-Idee | HoMonit, IoTGaze, CP-IoT, HAWatcher, IoTBystander (Applied Sciences 2025) prüfen Ereigniskorrespondenz über Kanäle, teils mit Zuverlässigkeitsgewichtung | Beitrag ist die Anwendung auf ein reales hub-basiertes Zigbee-System mit legitimer Nichtzustellung, nicht die Idee |
| Enthaltung / „nicht entscheidbar“ als neues Konzept | Bauer 2011, Taleb 2023, Pietraszek 2007 (Abstaining Classifier), Khan 2024 | IDS1 ist eine Instanz bekannter Enthaltungslogik; Beitrag ist die passive, metadatenbasierte Herleitung der Enthaltungsbedingung |
| Fehlerfortpflanzung aus der Vorstufe als neue Fragestellung | van der Aa 2020, Pegoraro, Khan 2024, EScope, Birnbach 2022 | FF2.3 bleibt gültig als Messung an dieser Kette (Vierfelder mit disjunkter Bilanz), nicht als neue Methode |
| „Pfadmonitor genügt nicht“ | stärkster Gutachtereinwand (Abschnitt H) | G1 muss die Aufgaben trennen: Pfadstörung erkennen (Path-only) vs. ereignisbezogene Inkonsistenz zuordnen (IDS0/IDS1) |
| Evaluation ohne A3-only-Fälle und Klassenfehler | zweitstärkster Einwand | G2: bidirektionale Abdeckung (A1+A3+, A1+A3−, A3+A1−, beide −) mit Zerlegung; A3-ohne-A1 ist nie ein Alarm |

**Formulierbare Beiträge (belastbar mit dem Stand im Repo):**
1. FF1: ein quantifizierter Vergleich dreier Beobachtungspositionen auf denselben physischen Ereignissen eines realen Zigbee-Hubs, mit Fehlerzerlegung nach Stufen und einer belegten Mehrdeutigkeit der Primärsignatur (open/close/shock identisch; Trennung nur über Folgeverkehr und Zustand). Holdout und Stresstest sind klein (10 und 11 Ziele) und als solche zu berichten.
2. FF2.1: passive Indikatoren der Beobachtungsqualität an eth0 und Funk, mit E0-Fehlauslösungsbilanz und der Grenze „Funkverlust nur rückblickend“.
3. FF2.2/2.3: ein Null-Ergebnis im Normalbetrieb (IDS1 = IDS0), eine disjunkte Fehlerbilanz der Vorstufe (alle E0-Alarme auf zwei benannte Mechanismen zurückgeführt) und, nach E7, die Bewertung einer legitimen realen Nichtzustellung durch Abonnementverfall. Ohne E1/E7 bleibt FF2.2 auf E0 ein Null-Ergebnis.
4. Methodisch: Oracle-Zellen als Nullbaseline, kausale Entscheidungszeit, nichtzirkuläre Referenz (Client-Log), getrennte Nenner.

**Nicht behaupten:** Angriffserkennung; Aussagen über Controller- oder Kryptointegrität; Generalisierung über eine Installation hinaus; „Holdout nie verwendet“ (nachweislich dreimal berührt, `holdout_protokoll.md`).

**Bibliografie-Hinweise aus dem Bericht (für Selina/ChatGPT, nicht umgesetzt):** CP-IoT ohne DOI 10.14722/ndss.2024.24003; HAWatcher ohne Seiten 4223–4240; IoTGaze als arXiv zu kennzeichnen; Excel-Korrekturen K1–K22 offen.

---

## 5. Status der Thesis-Kapitel (Scan `content/*.tex`, 21.10.2026)

Einstufung: **ausgearbeitet** (≥ 8 Textzeilen), **kurz**, **Platzhalter** (nur Stichpunkte/Kommentare), **veraltet** (beschreibt die Pipeline vor `freeze-angreifer-v2`).

| Datei | Kapitel/Abschnitt | Status | Was fehlt / Quelle im Repo |
|---|---|---|---|
| `01_einleitung.tex` | Problemstellung, Zielsetzung, Forschungsfragen, Untersuchungsrahmen, Aufbau | ausgearbeitet (5 TODO-Kommentare) | Begriff „Inkonsistenz“ definieren (Spezifikation §8); Holdout-Formulierung korrigieren |
| `02_grundlagen.tex` | Smart Home/IoT-Sicherheit, Bosch-System, Zigbee (172 Z.), Sicherheitsarchitektur | ausgearbeitet | – |
| | Long Polling, Frame-Typen, Frame Counter, ZCL/IAS Zone, IP/TCP, TLS, Verkehrsmerkmale, IDS, ML, Erklärbarkeit | Platzhalter (IDS kurz) | Long Polling und Abonnement (Bosch Best Practice, 24 h); IAS-ZoneStatus-Bits (`build_zigbee_ground_truth.py`); Security-Counter in Datenframes; Erklärbarkeit nur, falls Logit-Zerlegung (ff1_haltezeit5) verwendet wird |
| `012_related_works.tex` | alle Abschnitte | ausgearbeitet; „Beobachtungsunsicherheit und Fehlerfortpflanzung“ nur über Unterabschnitte | Positionierung nach Abschnitt 4 nachziehen (IoTBystander, Pietraszek, Bauer, Taleb); Bib-Korrekturen |
| `03_Daten.tex` | Forschungsdesign, Testumgebung, Geräte, Ablauf, Übersicht, Datensatzrollen | ausgearbeitet; „Datenerfassung und Aufnahmematrix“ Kopf leer, „Versuchskonfigurationen“ kurz | Client = curl-Skript (Widerspruch `boschshcpy`, THESIS_ABGLEICH Nr. 1/2); Abonnementdauer; FF2 nur B/D |
| `03b_aufbereitung.tex` (1 764 Z.) | Paketpfad, Zeitbasis, Referenzpfad, Reproduzierbarkeit | ausgearbeitet (viele Quellkommentare, 40 TODO) | „Ergebnis der Aufbereitung und Schnittstelle zur Analyse“ (Platzhalter); Satz zu Statusreports ohne Zustellung |
| `04_implementierung.tex` | Datengrundlage, Baseline-Analyse, Smartphone-Konfiguration | ausgearbeitet | Vorgehen (Platzhalter) |
| | Analyse der Sensorereignisse (Fensterkontakt, Erschütterung, Bewegungsmelder), On-Demand-Synchronisation, Zusammenfassung | Platzhalter | Primärsignatur, Folgeverkehr, Episoden aus `analysis_new/events/` und `ff1_primaersignatur.csv`; A2 nur mit App |
| `04b_sicherheitsanalyse.tex` | Join-Prozess, Sperrintervall Bewegungsmelder, lokale Persistenz | ausgearbeitet | – |
| `05_resultate.tex` | gesamtes Kapitel (Fensterbildung, Merkmale, Modelle, Online-Anwendung, XAI, IDS-Abschnitt) | Platzhalter, inhaltlich veraltet (Segmentierung, LSTM-Ära, IDS-Regeln Replay/unbekannte Geräte) | komplett neu aus Problem A/B und `03_IDS/docs/DOKU_FF2.md`; verworfene Regeln nur als Abgrenzung |
| `05c_evaluation.tex` | Evaluationsdesign, Ergebnisse Ereigniserkennung, XAI, Fehleranalyse, IDS-Ergebnisse, Zusammenführung | Platzhalter | neu aus `ff1_stufen.csv`, `ff1_positionen.csv`, `dedup/`, `a3/`, `fusion_a1a3/`, GEN/COMBI, `e0_*` |
| | „Ereignisbasierte Bewertungsmethodik“, „Evaluation der initialen/angepassten Segmentierung“, „Fehlalarme und Entscheidungsverzögerung“ | ausgearbeitet, aber veraltet (Vorgängerpipeline) | ersetzen oder als Vorarbeit kennzeichnen |
| `06_diskussion.tex` | alle Abschnitte | Platzhalter | Limitationen aus Abschnitt 2/3 (Geltungsgrenzen) |
| `07_zusammenfassung.tex` | alle | Platzhalter | – |
| `08_appendix.tex` | Paketfelder (ausgearbeitet); LSTM TC-2/TC-3 (16 Abbildungen) | veraltet | LSTM-Anhänge entfernen oder als Vorarbeit |

**Bekannte Widersprüche Thesis ↔ Implementierung:** zwölf FF2-Punkte in `MASTERARBEIT_RESTPLAN.md` Abschnitt C (ehemals `THESIS_ABGLEICH_KAP45.md`) (u. a. `boschshcpy`, IDS-Regeln, „Angriffsszenarien“, Klartext als Eingabe), 42 FF1-Punkte in `berichte/historie/repo-analyse.md` Abschn. 6 und `berichte/METHODIK_AUDIT_FF1_FF2_2026-10-19.md` B.4 (keine aktuelle Zahl in Kap. 5/5c; Entwicklungssatz 43 vs. 44; Holdout „nie verwendet“).

---

## 6. Direkt verwendbare Artefakte für die Thesis

| Artefakt | Pfad | Inhalt | Hinweis |
|---|---|---|---|
| Zahlenmakros FF1/Daten | `BA-latex/content/zahlen.tex` (229 `\newcommand`, aus `make_thesis_numbers.py`) | Datensatz, Aufbereitung, Referenz, Drift, Problem A/B | Block `--alte-behalten` enthält Makros der Archivpipeline, nicht neu berechnet; vor Verwendung prüfen |
| E0-Zellen | `03_IDS/output/thesis/tab_e0_zellen.tex` | Entscheidungen, Ausgänge, Kategorien je Zelle und Variante | fertig (handgeschriebener Tabular) |
| Fehlerbilanz | `03_IDS/output/thesis/tab_fehlerbilanz.tex` | Stufen je Zelle | fertig |
| Indikatoren | `03_IDS/output/thesis/tab_indikatoren.tex` | Zeitanteile je Zustand, Episoden | fertig (Caption korrigiert 21.10.: E-W-B run01 3,1 s) |
| G2 Kette, Vierfelder | `03_IDS/output/thesis/tab_g2_kette.tex`, `tab_g2_vierfelder.tex` | Handlungen → Meldungen → Anker → Roots → Alerts → Entscheidungen; Vierfeldertafel je Zelle | fertig (21.10.) |
| G1 Pfadmonitor | `03_IDS/output/thesis/tab_g1_pfadmonitor.tex` | Pfadmonitor (Aufgabe 1) und Ereignisbezug (Aufgabe 2) auf E0 | fertig (21.10.); E7-Phasen folgen |
| Architektur | `03_IDS/output/thesis/abb_architektur.pdf` | Testbed, Schichten S/R/I, Entscheidungszeitpunkte | fertig |
| E0-Bewertung | `abb_e0_bewertung.pdf` (zwei Tafeln) | Kategorien je Zelle, Populationen getrennt | fertig |
| Counter-Lückenlatenz | `abb_counter_latenz.pdf` | obere Schranke je Lücke | fertig |
| Statusreports, A3-Phase | `03_IDS/output/phase2/abb_statusreports.pdf`, `abb_a3_phase.pdf` | Periodik; Zyklusphase der +781-B-Fälle | explorativ kennzeichnen |
| FF1-Tabellen | `evaluation/ff1/ff1_stufen_uebersicht.csv`, `ff1_positionen.csv`, `ff1_zustand_haltezeit.csv`, `ff1_sensitivitaet_*.csv`, `ff1_primaersignatur.csv` | CSV | noch keine `.tex`; Tabular-Writer aus `make_thesis_material.py` wiederverwendbar |
| Holdout/COMBI | `holdout/gen_technischer_rerun_rohdatenpfad/kennzahlen.csv`, `holdout/combi/kennzahlen.csv`; Texte in `docs/problem_b_gen.md`, `problem_b_combi.md` | Wilson-Intervalle enthalten | n klein ausweisen |
| Fallbeispiele | `03_IDS/docs/FALLBEISPIELE.md`, `MASTERARBEIT_PIPELINE_VERSTEHEN.md` Abschn. 7 und 10 | vollständig nachverfolgte Fälle | – |

---

## 7. Ergebniskapitel FF2: Tabellen, Aussagekraft und Grenzen (Stand 21.10.2026, E0 und Offline-Auswertungen; E7 folgt)

Alle Zahlen stammen aus `03_IDS/output/` (E0, G1, G2); die LaTeX-Tabellen liegen in `03_IDS/output/thesis/`. Rahmen für jede Tabelle: **IDS0 ist auf E0 das Residuum der FF1-Fusion `strict`** (141 von 143 identische Paarungen; alle 15 IDS0-Alarme sind genau die A1-Alerts ohne klassifizierbaren A3-Block). Neu gegenüber FF1 sind die dreiteilige Referenz (Sensormeldung, Zustellung, Pfad), die Oracle-Zellen, die Fehlerbilanz und der Qualitätsarm. E0 ist Entwicklungsdatensatz aller Schwellen, des Fensters und der Nutzlasttabelle (die Tabelle stammt aus genau den 18 B/D-Ereignisruns von E0, 225 Trainingskandidaten, `holdout/manifest.json`); nichts davon ist unabhängig bestätigt (Status E).

| Tabelle / Abbildung | beantwortet | wichtigste Ergebnisse | wissenschaftlich ableitbar | nur Bosch-Testbed | noch nicht belegt |
|---|---|---|---|---|---|
| `tab_e0_zellen.tex` (Entscheidungen je Zelle und Variante) | FF2.2, FF2.3 | Oracle×Oracle 117 Entscheidungen, 117 konsistent. LR×Oracle 143, 14 Alarme (12 2-h-Berichte, 2 Statusreports), 2 A1-Fehlen. Oracle×Detektor 117, 1 Alarm (1785 B). LR×Detektor 143, 15 Alarme, IDS0_naiv 14. IDS1 = IDS0 in allen 804 Entscheidungen, 0 Enthaltungen. 0,483 unbegründete Alarme/h, 0,462/h auf Baseline | Im Normalbetrieb erzeugt der Abgleich keine reale Inkonsistenz; jeder Alarm hat eine benannte Vorstufenursache. Ein an Normalbetrieb kalibrierter Qualitätsarm ändert im Normalbetrieb nichts (Null-Ergebnis, kein Vorteil von IDS1 belegbar) | Alarmrate, Fenster [−0,5; +1,5] s, Nutzlasttabelle (8 Werte), 2-h-Periodik, 1785-B-Fall | Verhalten bei realer Nichtzustellung und gestörtem Pfad (E7); Übertragbarkeit der Rate |
| `tab_fehlerbilanz.tex` (Stufe je Sensormeldung, 117) | FF2.3 | LR×Detektor: 98 ok, 16 A1-Klasse falsch, 2 A1-Fehlen (B1_trigger), 1 A3 nur unknown; Oracle×Oracle 117 ok. Klassenfehler ändern keine Entscheidung (klassenagnostischer Abgleich) | Vorstufenfehler teilen sich in entscheidungsrelevante (Fehlalarme, Ausfälle) und entscheidungsirrelevante (Klassenfehler). Die Vierfelder-Oracle-Anordnung mit disjunkter Bilanz ist auf andere zweistufige Erkenner übertragbar | die konkreten Zahlen 16/2/1 | reale Inkonsistenzen (E7) |
| `tab_indikatoren.tex` (Zeitanteile der Indikatoren) | FF2.1 | `inaktiv` nur in der Startphase (358 s über 27 Runs, max. 30,4 s je Run); Fehlerschleife 89,9 s in B-LONG (Verfall, Latenz 3,0 s nach erster Fehlerantwort) und 3,1 s in E-W-B run01 (Fehlauslösung: SYN-Burst, zeitlich koinzident mit 3 Zustellungen); `eth0_still` nur vor dem ersten Paket; 11 Counter-Sprünge = GT; an allen 143 Entscheidungen `aktiv` | Passive Pfadindikatoren sind im Normalbetrieb ruhig und erkennen den Verfall binnen Sekunden; Funkverlust ist nur rückblickend sichtbar | 31,31-s-Takt, 40-s-Regel, 1,33-s-Fehlerschleife | Latenz bei Client-Stopp (E7-Erneuerung; 7 s Stoppdauer sind für die 40-s-Regel zu kurz), Fehlauslösungen unter anderen Lasten |
| `abb_counter_latenz.pdf` | FF2.1 | Abstand letzter Datenframe → nächster Datenframe als obere Schranke der Verlustlatenz, 0,5–479 s; ein Fall mit bekannter Latenz 30,0 s (E-W-D run01) | Beobachtungsverlust am Funk ist mit dem Security-Counter prinzipiell erst beim nächsten Datenframe erkennbar; die Schranke hängt vom Verkehrsmuster ab | Polltakte 7,5/15 s, Supervision 2 h | Verlust an einem Zielereignis (in E0 nicht vorhanden) |
| `tab_g2_kette.tex`, `tab_g2_vierfelder.tex` (G2) | FF2.3, Grenzen von FF2 | 120 Handlungen → 120 Zigbee-Meldungen → 117 sichere Anker → 117 Kandidaten → 117 Roots (2 B1-unterdrückt) → 115 Alerts → 115 Entscheidungen (114 konsistent, 1 Alarm; 17 Klassenkonflikte). Vierfelder LR×Detektor 114/1/2/0 mit einer Definition für alle Felder (A3+ = tabellenbekannter Eintrag der Zellenquelle im Fenster um den Zigbee-Anker; unknown nie A3+; Oracle-Zellen: Klartext-Zustellung, Detektor-Zellen: Metadatensignatur ohne Empfangsnachweis; Anker = Root in 117/117); A3-Einträge ohne A1-Alert 185 von 314 (79 Fehlerantworten, 60 Rückstellungen, 39 induzierte Erschütterungen, 6 ohne Referenz, 1 unknown), nie Alarm | Der A1-getriggerte Abgleich verliert an referenzierten Zielen nur die Vorstufenausfälle (hier 2, beide Nachverarbeitung); A3-ohne-A1 besteht aus Folgemeldungen und Fehlerantworten. Candidate Recall ist tautologisch (Anker = Frame): Funkverlust an Zielen ist in E0 unbeobachtbar | Zusammensetzung der A3-ohne-A1-Menge | Blindfleck bei realem Funkverlust (nur E-W-D run01 an Folgemeldungen) |
| `tab_g1_pfadmonitor.tex` (G1, Ablationsvergleich) | FF2.1, Einwand „Pfadmonitor genügt“ | Pfadindikatoren allein (dieselben wie der Qualitätsarm von IDS1, also kein unabhängiger Konkurrent): 2 Betriebsepisoden in 31,06 h (0,064/h), Verfall belegt mit 3,0 s Latenz (Fehlercode −32001), 1 Fehlauslösung 3,1 s (SYN-Burst, zeitlich koinzident mit 3 Zustellungen, Kausalität nicht belegt). Abgleich: an allen 143 Entscheidungen Pfad aktiv; 15 IDS0-Alarme = 15 IDS1-Alarme sind reine Ereignisaussagen: 14 A1-Fehlalarme ohne Zustellung und 1 Alarm am Ziel mit A3-Signatur unknown bei vorhandener Zustellung | Auf E0 liefert die Korrelation keine Pfadinformation über die Pfadindikatoren hinaus und keine reale Inkonsistenz. Der einzige mögliche Mehrwert des Abgleichs, eine konkrete Meldung ohne tabellenbekannte A3-Signatur zu benennen, ist erst mit E7 prüfbar | Episoden- und Latenzwerte | Mehrwert in Störphasen (E7: `g1_e7_phasen.csv`, `g1_e7_ereignisbezug.csv` vorbereitet, Empfangsreferenz getrennt) |
| `abb_e0_bewertung.pdf` (Kategorien je Zelle) | FF2.2 | zwei Tafeln: Sensormeldungen (117) und Entscheidungen (143); Kategorien richtig / unbegründet_a1_fehlalarm / unbegründet_zustellung_vorhanden; keine Enthaltung, kein Übersehen | Bewertung gegen drei getrennte Referenzen macht sichtbar, dass alle Alarme Vorstufenursachen haben | – | Kategorien begründet / Enthaltung bei Nichtzustellung (E7) |
| `abb_statusreports.pdf`, `abb_a3_phase.pdf` (Phase 2) | FF1.1, FF2.3 (Ursachen) | 2-h-Statusreport alle 7 201,3 s mit Zählerneustart je Report (21 Fälle, Rückstellspur 66/67 vs. 0/20); 1785 B = 1004 + 781 B bei Zyklusphase 1,035–1,048 s (28/28) | Supervisionsberichte sind die strukturelle Fehlalarmquelle metadatenbasierter Erkennung; größenbasierte Signaturen brechen an Zyklusgrenzen | Periode, Größen, Phase | Periodikfilter (nicht evaluiert, Freeze) |

**Zulässige Formulierung für das Kapitel:** „Im Normalbetrieb (27 B/D-Aufnahmen, 31,06 h) trat keine Inkonsistenz zwischen Funkmeldung und lokaler Zustellung auf; alle 15 Alarme des Abgleichs gehen auf zwei benannte Vorstufenmechanismen zurück (periodische Statusreports des Kontaktsensors, Blockverschmelzung am Zyklusende). Der Qualitätsarm IDS1 änderte keine Entscheidung. Ein ereignisunabhängiger Pfadmonitor erkannte den einzigen Pfadfehler (Abonnementverfall in B-LONG) binnen 3 s; die ereignisbezogene Korrelation lieferte im Normalbetrieb keine darüber hinausgehende Information.“ **Unzulässig:** Aussagen über Angriffserkennung, über die Erkennungsrate realer Nichtzustellungen (erst E7) und über herstellerübergreifende Zuverlässigkeit.

**Sprachregel für das Kapitel:** Der Ausgang `konsistent` heißt „tabellenbekannte A3-Signatur im Fenster“ (Detektor-Zellen) bzw. „Klartext-Zustellung im Fenster“ (Oracle-Zellen), der Ausgang `alarm` „ohne tabellenbekannte A3-Signatur“; „Zustellnachweis“ nur für die Referenz `ref_zustellung`. Der Begriff „Pfadmonitor“ meint die Pfadindikatoren von IDS1 (Ablation, kein unabhängiger Detektor).

**Korrektur (21.10.2026):** Die Fehlauslösung der Fehlerschleife in E-W-B run01 dauert 3,1 s (maßgeblich `e0_indikatoren.csv`, Spalten `zeit_*`, mit 0,1-s-Raster nachgerechnet und von G1 reproduziert), nicht 21,3 s wie in der veralteten Vorabdatei `e0_indikatoren_zeitanteile.csv` und in früheren Dokumentständen.

---

## 8. Zuordnung der Inhalte zu den Thesis-Kapiteln 4–8 (Stand 22.10.2026)

Grundlage: Thesis-Struktur laut `thesis.tex` (Kap. 4 = `03_Daten.tex`, Kap. 5 = `03b_aufbereitung.tex`, heutiges Kap. 6 = `04_implementierung.tex` → geplantes Kap. 6 „Charakterisierung des verschlüsselten Verkehrs“, `05_resultate.tex` + `05c_evaluation.tex` → geplante Kap. 7 (FF1) und 8 (FF2); `04b_sicherheitsanalyse.tex` hat in 6–8 keinen Platz und fehlt im Aufbau-Absatz der Einleitung: Entscheidung nötig, ob Anhang, Auflösung in 4/6/8 oder eigenes Kapitel). Die Implementierung ist in `MASTERARBEIT_PIPELINE_VERSTEHEN.md` Abschnitt 4 je Schritt mit „Thesis“-Zeile erklärt; hier die Zusammenfassung.

**Grundsatz:** Der Methodikteil erklärt Verfahren, Annahmen, Entscheidungen, Kontrollen und Bewertungsmaßstäbe, nicht Skripte. Jeder Schritt erscheint genau einmal dort, wo er begründet wird; andere Kapitel verweisen.

### 8.1 Zuordnungstabelle

| Methode / Verarbeitungsschritt | Wissenschaftlicher Zweck | Forschungsfrage | Relevante Ergebnisse | Passendes Kapitel | Notwendige Detailtiefe | Relevante Skripte |
|---|---|---|---|---|---|---|
| Testbed, Pi als Router/Messpunkt/Client, Beobachterpositionen A1/A2/A3 | Beobachtbarkeit und Perspektiven festlegen; Beobachter = Empfänger begründen | alle | – | Kap. 1 (Beobachtermodell) und 4 (Aufbau) | mittel; einmal definieren, später verweisen | `capture_*.sh`, `start_longpoll.sh` |
| Aufnahmematrix, Konfigurationen A–D, Hold-/Gap-Pläne | Konfundierung beherrschen (Haltezeit, App/Client); Klassenbalance | FF1.1, FF1.2 | 45 Runs, 43 Entwicklung, 222 Handlungen | Kap. 4 | mittel; Pläne in den Anhang; E7-Runs ergänzen; Client korrigieren (curl, keine Erneuerung) | `capture_event_final.sh` |
| Extraktion ohne Schlüssel, Feldlisten | Informationsmenge des passiven Beobachters definieren | FF1, FF2.1 | Felder; `zbee_nwk_cmd_id` leer | Kap. 5 (vorhanden) | kurz; Feldtabelle im Anhang (vorhanden) | `extract_packets.py`, `fields.py` |
| Gültigkeitsfenster, Aufbereitung, Retransmissions | Vergleichbarkeit beider Kanäle; Nenner für Raten | alle | 47,89 h; 0,12 % beschnitten | Kap. 5 (vorhanden) | kurz | `build_run_index.py`, `build_prepared_packets.py` |
| Referenzbildung: Labels, API-Klartext, entschlüsselter Zigbee, Abnahme, Episoden, Sperrintervalle | Unabhängige, mehrstufige Referenz; Trennungsprinzip | alle; FF2 (3 Referenzen) | 231/234 Abnahme, 130 Episoden, 12 Counter-Lücken | Kap. 5 (vorhanden) | mittel; ergänzen: Abonnementverfall, „Statusreports ohne Zustellung“, Zahlen 27/234/231 | `prepare/build_*.py`, Helper |
| Zeitbasis, Drift −165 ppm, Sensitivität | Zwei Uhren; Cross-Layer-Zeiten einordnen | FF1.2, FF2 | keine Aussage kippt | Kap. 5 (vorhanden); 7/8 nur Verweis | kurz | `analyse_clock_drift.py` |
| Verkehrsanalyse: Block, Blockpause, Takte, Hintergrund, Leerlaufzyklus, Generatoren | Primitive des Metadatenverkehrs; Herkunft der Kandidaten und Schwellen | FF1.2, FF2.1 | 31,31-s-Zyklus, 10-s-Lebenszeichen, 17 Hintergrundklassen, A2 nur mit App | **Kap. 6** | mittel–hoch; eine Abbildung Leerlaufzyklus, Tabelle taktfester Reihen | `analyse_kern.py`, `analyze_baseline.py` |
| Primärsignatur, Folgeverkehr, Episoden, Statusreport-Periodik | Informationsgrenze der Metadaten (Mehrdeutigkeit) als Beobachtung | FF1.1 | Signatur identisch 49/49/49; motion eigene; Berichte 7 201,3 s; Versatz Funk→A3 | **Kap. 6** | mittel; Signaturtabelle, Versatz-Abbildung | `analyze_events.py`, `ff1_primaersignatur.csv`, `phase2_statusreports.py` |
| Problem A: Fenster D1, 13 Merkmale, Falten, Gewichte, Modelle, Ablationen | Separierbarkeit als Obergrenze; Trennung Information vs. Verarbeitung (G3) | FF1.1 | LR 0,866; close 0,625; 2-h-Berichte 0/18 idle | **Kap. 7** Methode + Ergebnisse | hoch für Merkmale (Tabelle Pflicht) und Design-Leakage (ein Absatz); Ablationen als Tabelle | `features/*`, `models/*` |
| Problem B: Kandidat, R1, OOF-Klassifikation, B1_trigger | Rekonstruktion im Strom; Nachverarbeitung als Fehlerstufe | FF1.1, FF1 | 0,807; 168/197; FA 37/64; 0,465/h; 2 Ziele unterdrückt | **Kap. 7** | hoch; Pseudocode R1/B1; zentrale FF1-Tabelle B0/B1 | `problem_b/build_candidates.py`, `classify_candidates.py`, `dedup_eval.py`, `regeln.py` |
| A2 (G1/G2/G3), A3 (lp_zyklus, Nutzlasttabelle, Follow-up), Fusion strict/fallback | Positionsvergleich derselben Meldekette (G4) | FF1.2 | A2 0,33–0,48 nur mit App; A3 0,975; strict 0,987 / fallback 0,953 | **Kap. 7** | mittel für A2 (Negativbefund), hoch für A3-Tabelle und Fusionsregel; Positionstabelle | `problem_b/*_a2.py`, `*_a3.py`, `fusion_*.py` |
| Freeze, Holdout GEN, Stresstest COMBI, Live-Nachweis | Unabhängige Bestätigung; Vorab-Festlegung | FF1 | GEN 6/10, 9/10, 10/10; COMBI 7/11, 11/11; Replay identisch | **Kap. 7** Evaluationsdesign + Ergebnisse | mittel; Protokoll ehrlich (Rerun, drei Berührungen); Wilson-Intervalle | `train_final_holdout.py`, `eval_holdout.py`, `eval_combi.py`, `replay_test.py` |
| FF1-Nachauswertung: Stufen, Positionen, Zustand × Haltezeit, Sensitivität, 5-s-Stufe | Fehlerzerlegung, Grenzen, Robustheit | FF1.1, FF1.2 | 9/27 vs. 21/22; B1 +0,2 s → 0,752; Poll-Überlappung | **Kap. 7** Ergebnisse/Diskussion | mittel; Stratumtabelle, Sensitivitätsabbildung | `ff1_auswertung/*` |
| FF2 Eingaben S/R, Indikatoren, Paarung, t_dec, IDS0/naiv/IDS1, Referenzmatrix, Fehlerbilanz | Passive Konsistenzprüfung mit Enthaltung und nichtzirkulärer Bewertung (G7, G8, G9) | FF2, 2.1–2.3 | Spezifikation v1 | **Kap. 8** Methode | hoch; Indikatortabelle, Pseudocode, Referenzmatrix, Sprachregel „ohne Zustellnachweis“ | `03_IDS/ids/*` |
| E0 (6 Zellen × 3 Varianten), Phase 2 | Null-Ergebnis, Fehlerfortpflanzung mit Oracle-Baseline, Ursachen | FF2.2, FF2.3 | IDS1 = IDS0; 15 Alarme = 14 + 1; 98/16/2/1 | **Kap. 8** Ergebnisse | hoch; `tab_e0_zellen`, `tab_fehlerbilanz`, `abb_e0_bewertung`; Phase 2 als Ursachen in der Diskussion | `run_e0_ff23.py`, `phase2_*.py` |
| Indikatoren auf E0, Counter-Lückenlatenz | Beobachtungsqualität, Fehlauslösung, Blindfleck | FF2.1 | inaktiv nur Startphase; Verfall 3,0 s; 11 Sprünge = GT; Latenz nur rückblickend | **Kap. 8** Ergebnisse | mittel; `tab_indikatoren`, `abb_counter_latenz` | `zustand.py` |
| G1 Ablation, G2 Populationsbilanz | Gutachtereinwände (Pfadmonitor genügt; A3-only) | FF2.1, FF2.3 | 2 Episoden/31 h; 114/1/2/0; A3 ohne A1 185 | **Kap. 8** Ergebnisse/Diskussion | mittel; `tab_g1_pfadmonitor`, `tab_g2_kette`, `tab_g2_vierfelder` | `g1_pfadbaseline.py`, `g2_abdeckung.py` |
| E7 (Phasen, Hypothesen, K-1, Nachlieferung, Readiness) | Erste reale Nichtzustellung, vorab registriert | FF2.1, FF2.2 | nach Lauf 1 | **Kap. 8** Experimente + Ergebnisse | hoch für Protokoll und Hypothesen; Ergebnisse je Phase | `run_e7.py`, `e7.py`, `scripts/pi/*` |
| Tests, Manifeste, Reproduzierbarkeit (59/14/6/8/7) | Nachvollziehbarkeit | alle | alle grün, byteidentisch | Kap. 5 (vorhanden); 7/8 Verweis | kurz | `tests/*` |

### 8.2 Was der Leser je Bereich wissen muss

| Bereich | Nachvollziehen der Ergebnisse erfordert | Implementierungsdetails, die die Aussagekraft beeinflussen | Entscheidungen, die begründet werden müssen | gehört in Ergebnistabelle / Diskussion | technisch korrekt, aber für den Haupttext zu unwichtig |
|---|---|---|---|---|---|
| Referenz (Kap. 5) | zwei unabhängige Quellen, Abnahme 231/234, Episodenlogik, Anker = Frame | Referenz hängt am selben Sniffer; Labels sind Tastendruckzeiten; zwei Zeitbasen | Toleranzen 15 s / 5 s / −0,1…1,5 s; Sperren 60/150 s | Diskussion: Candidate Recall tautologisch | Decimal-Umrechnung, Manifestformate, Helper-Nummern |
| Verkehr (Kap. 6) | Block/Blockpause, Leerlaufzyklus, Hintergrundliste, Primärsignatur | Bezug aus 13 Baselines; Blockpause instabil je Falte | 52 B als Kandidat; D6 ±0,5 s | Ergebnis: Takte, Signaturen; Diskussion: Periodik als Fehlalarmquelle | Taktkatalog-Algorithmus, TAL_KANTEN |
| FF1 (Kap. 7) | Fenster D1, 13 Merkmale, Cross-Run-Falten, R1, B1, A3-Tabelle, Fusionsregel, Nenner 197/117/38,72 h | Design-Leakage; B1 In-sample mit Randlage; Konfundierung Zustand × Haltezeit; zwei Fehlalarm-Definitionen | Variante/Modell, B1_trigger statt previous_root, History verworfen, strict/fallback beide | Ergebnis: B0/B1-Tabelle, Positionstabelle, GEN/COMBI, Stufen; Diskussion: Mehrdeutigkeit, Übertragbarkeit, n klein | Fokus-Regel-Details, Imputation, Seeds, Bezug je Falte, Live-Parser |
| FF2 (Kap. 8) | Schichten S/R, Indikatoren mit Schwellen, Paarung/t_dec, drei Varianten, Referenzmatrix, Nenner 117/143/31,06 h, Vorab-Registrierung von E7 | Schwellen und Tabelle an E0 (In-sample); IDS0 = strict-Residuum; Fenster deckt genau den 1785-B-Fall; a1_funk ohne Wirkung | Fenster, 4,6 s, unknown ≠ Zustellung, Enthaltungsregel, K-1 | Ergebnis: Zellen, Fehlerbilanz, Indikatoren, G1/G2, E7 je Phase; Diskussion: Null-Ergebnis, nicht bewiesener Nutzen von IDS1, keine Angriffsaussage | Readiness-Prüfungen, Pi-Wrapper, Manifest-SHAs, Latenzsuchraster |

### 8.3 Unterscheidung der Textsorten

- **Methodik:** Referenzbildung, Verkehrsprimitive, Fenster/Merkmale/Modelle/Regeln, Evaluationsdesign (Falten, Freeze, Nenner), FF2-Spezifikation, E7-Protokoll.
- **Explorative Beobachtungen (als solche kennzeichnen):** Phase-2-Analysen (Statusreport-Periodik, +781 B), 5-s-Stufe (n = 2), Live-Läufe, Drift-Beobachtungen, A2-Baseline mit App (0,74 h), D-Set (0,5 h Baseline).
- **Evaluationsergebnisse:** Problem A/B-Kennzahlen, Positionstabelle, GEN/COMBI, E0-Zellen, Fehlerbilanz, Indikatoren, G1/G2, E7 je Phase. Status E/U stets ausweisen.
- **Diskussion:** Mehrdeutigkeit und Zustandsabhängigkeit (G1), Fehlalarme je Zeit (G2), Fehlerquellen getrennt (G3), Positionen (G4), Null-Ergebnis und Enthaltung (G7/G8), Fehlerfortpflanzung (G9), Störungen (G10); Grenzen: Design-Leakage, In-sample-Schwellen, eine Installation, Beobachter = Empfänger, n klein, keine Angriffsaussage.

### 8.4 Dopplungen zwischen Kapiteln (einmal besitzen, sonst verweisen)

| Thema | besitzt | verweist |
|---|---|---|
| Datensatzrollen, 43/GEN/COMBI/E7, Holdout-Berührungen | Kap. 4 (Rollen, Matrix), Kap. 7 (Berührungen einmal) | Kap. 6 Datengrundlage (dort `\NRunsEntwicklung` = 44 korrigieren), Kap. 8 (nur Nenner 27/117/143) |
| Primärsignatur, Folgeverkehr, induzierte Erschütterung, Rückstellung ~30 s, 2-h-Bericht | Kap. 5 (Episodendefinition), Kap. 6 (Beobachtung) | Kap. 7 (Erkennungsfolge), Kap. 8 (Alarmursache) |
| Long-Poll-Client, Abonnement 24 h, Fehlerschleife, Leerlaufzyklus | Kap. 4 (Client), Kap. 6 (Takte/Blöcke) | Kap. 5 (API nur Referenz), Kap. 7 (Tabelle), Kap. 8 (Indikatoren, E7) |
| Counter-Lücken, Mitschnittverlust | Kap. 5 | Kap. 8 (`a1_funk`, Latenzschranke, G2-Blindfleck) |
| Drift, D6 | Kap. 5 | Kap. 7/8 Sensitivität in einem Satz |
| Sperrintervalle, Negativklasse | Kap. 5 | Kap. 7 (Herkünfte der Negativfenster) |
| Konfigurationen, A2 nur mit App | Kap. 4, Kap. 6 | Kap. 7 (Positionstabelle) |
| Beobachterpositionen, Angreifer vs. Betreiber | Kap. 1 | Kap. 8 nur „Beobachter = Empfänger“ als Grenze |
| Tests/Reproduzierbarkeit | Kap. 5 | Kap. 7/8 |
| 40-s-Fenster, Segmentierung alt, XAI, IDS-Regeln, Angriffsszenarien, LSTM-Anhang | – | vollständig entfernen oder ein Absatz „Vorarbeit“ in Kap. 7 (Entscheidung Selina) |

### 8.5 Abbildungen und Tabellen mit Mehrwert (Empfehlung)

Vorhanden (FF2): `tab_e0_zellen`, `tab_fehlerbilanz`, `tab_indikatoren`, `tab_g1_pfadmonitor`, `tab_g2_kette`, `tab_g2_vierfelder`, `abb_architektur`, `abb_e0_bewertung`, `abb_counter_latenz`, `abb_statusreports`, `abb_a3_phase`. Zu erzeugen (FF1, nur CSV vorhanden; Tabular-Writer `make_thesis_material.tex()`): Merkmalstabelle (13 Zeilen), Ablation × Modell (pooled), Konfusion an Zielen, B0/B1-Tabelle, Positionstabelle (A1/A2/A3/Fusion je Menge), GEN/COMBI mit Wilson, Stufentabelle, Stratumtabelle Zustand × Haltezeit, Signaturtabelle; Abbildungen: Leerlaufzyklus-Blockfolge (Kap. 6), Versatz Funk→A3 (Kap. 6), Macro-F1 über B1-Untergrenze (Kap. 7). Entbehrlich: Kandidaten je Bedingung, Feature-Set-Übersicht, Falten je Run (Anhang).
