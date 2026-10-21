# MASTERARBEIT_FF_NACHWEISE – Forschungsfragen, Nachweise, Literaturpositionierung, Thesis-Status (Stand 21.10.2026)

Zweck: Je Forschungsfrage steht hier, welche Untersuchung sie beantwortet, mit welchen Skripten, Daten und Metriken, was belegt ist (mit Status), was fehlt und wo es in der Thesis hingehört. Die Literaturpositionierung folgt dem ChatGPT-Bericht `FF2_Kritische_Literaturpruefung_und_Minimalplan_2026-10-21.md` (Downloads, 21.10.2026). Dieses Dokument hat `THESIS_NACHWEISMATRIX.md` (20.10., am 21.10. gelöscht) als gepflegte Matrix abgelöst; die Implementierung ist in `MASTERARBEIT_PIPELINE_VERSTEHEN.md` erklärt, der Plan steht in `MASTERARBEIT_RESTPLAN.md`.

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
| **FF2 (Haupt)** Korrespondenzen A1 ↔ A3 feststellbar; Einfluss von Beobachtungsqualität und Vorstufenfehlern | IDS0 / IDS0_naiv / IDS1 mit kausaler Paarung, Referenzmatrix, vier Eingabezellen | `03_IDS/ids/*.py`, `scripts/run_e0_ff23.py` | E0: 27 B/D-Runs, 31,06 h, 117 Sensormeldungen, 143 Entscheidungen | 14 disjunkte Kategorien, unbegründete Alarme je Stunde, Enthaltungsanteil, Fehlerbilanz | E0: keine reale Inkonsistenz; IDS0 = IDS1 in allen 804 Entscheidungen; 15 Alarme LR×Detektor, alle erklärbar (14 Statusreports, 1 Block 1785 B) [I, T, E] | **U fehlt:** E1 (Client-Stopp) und E7 (Abonnementverfall) nicht aufgenommen; reale Nichtzustellung bisher Hypothese H7-b | `05_resultate` IDS-Abschnitt (Vorgängerkonzept: Replay, unbekannte Geräte) und `05c_evaluation` „Ergebnisse des IDS“ (Platzhalter) → eigenes Kapitel „Konsistenzprüfung“ (Struktur in `THESIS_ABGLEICH_KAP45.md`) |
| **FF2.1** passiv erkennbare Einschränkungen der Funk- und IP-Beobachtung | Indikatoren `a3_pfad`, `eth0_still`, `a2_luecke`, `a1_funk`; Fehlauslösung und Zeitanteile auf E0; Counter-Sprünge gegen GT; Lückenlatenz | `03_IDS/ids/zustand.py`, `run_e0_ff23.py` (e0_indikatoren*, e0_counter_spruenge) | E0, 12 GT-Lücken, B-LONG (Verfall) | Zeitanteil je Zustand, Episoden, Treffer gegen GT, obere Schranke der Latenz | `inaktiv` nur in der Startphase (≤ 30,4 s je Run); Fehlerschleife: Verfall in B-LONG erkannt (89,9 s im Capture-Fenster) und eine Fehlauslösung durch Zustellburst (E-W-B run01, 21,3 s, keine Entscheidung betroffen); an allen 205 Entscheidungszeitpunkten `aktiv`; 11 Counter-Sprünge = GT-Lücken; Lückenlatenz nur rückblickend, Abstand 0,5–479 s als obere Schranke, ein Fall mit 30,0 s [E] | Latenz des Pfadindikators bei realem Stopp/Verfall (E1/E7) [G]; G1 Path-only-Baseline [G] | kein Ist-Abschnitt → „Beobachtungsqualität“ mit `tab_indikatoren.tex`, `abb_counter_latenz.pdf` |
| **FF2.2** Wirkung der Beobachtungsqualität auf Fehlalarme, Inkonsistenzerkennung, nicht entscheidbare Fälle | drei Varianten auf E0, E1, E7, E2 | `entscheider.py`, `referenz.py`, `metriken.py` | E0 | unbegründete Alarme/h, korrekte/unbegründete Enthaltung, Übersehen, Anteil nicht entscheidbar | E0: Null-Ergebnis, IDS1 = IDS0 (0 Enthaltungen), 0,483 unbegründete Alarme/h, alle A1-bedingt [E] | **U fehlt:** E1/E7 sind der eigentliche Test (Enthaltung im Stopp konstruktionsbedingt; Kosten der Enthaltung bei realer Nichtzustellung). **Definitionsfrage K-1** (siehe RESTPLAN): IDS1-Enthaltung bei `ref_pfad = unzuverlaessig` und ausgebliebener Zustellung zählt nach `referenz.kategorie` als `enthaltung_korrekt`, nicht als „übersehen durch Enthaltung“; der Aufnahmeplan H7-c erwartet Letzteres | → Abschnitt „Varianten und Trade-off“ mit `tab_e0_zellen.tex`; E1/E7-Ergebnisse nach Aufnahme |
| **FF2.3** Vorstufenfehler vs. Referenzereignisse | vier Zellen (A1 Oracle/Classifier × A3 Oracle/Detektor), zusätzlich RF und D7 | `run_e0_ff23.py`, `metriken.fehlerbilanz` | E0, 117 Sensormeldungen | Entscheidungen und Kategorien je Zelle; Fehlerbilanz je Meldung (Stufe) | Oracle×Oracle 117/117 richtig; LR×Oracle 143 Entscheidungen, 14 Alarme (alle A1-Fehlalarme), 2 A1-Fehlen; Oracle×Detektor 1 Alarm (1785 B); LR×Detektor 98 ok / 16 a1_klasse_falsch / 2 a1_fehlen / 1 a3_nur_unknown; RF 150 Entscheidungen, D7 134; Klassenkonflikte 28–43 je Modell [E]. Ursachen: Statusreport-Periodik, +781-B-Verschmelzung bei Zyklusphase 1,04 s (28/28) [E, explorativ] | FF2.3 ist auf E0 beantwortbar; E7 ergänzt den Fall „reale Inkonsistenz“ [G]; G2 Abdeckungsdiagnose [G] | → Abschnitt „Fehlerfortpflanzung“ mit `tab_fehlerbilanz.tex`, `abb_e0_bewertung.pdf`, `abb_statusreports.pdf`, `abb_a3_phase.pdf` |

**Nebenbefunde mit Nachweis (für Methode und Diskussion):**

| Aussage | Beleg | Status |
|---|---|---|
| Abonnement verfällt nach 24 h; Client erneuert nicht; Fehler −32001 im 1,33-s-Takt | Bosch Best Practice (GitHub `BoschSmartHome/bosch-shc-api-docs/best_practice`); B-LONG: erste Fehlerantwort 23,99 h nach erstem Zyklus; 74 Fehlerantworten im Capture-Fenster (92,5 s), 2 939 im Client-Log über 62 min | E (Beobachtung) + Hersteller; **Nichtzustellung bis E7 Hypothese** |
| Zustellung 0,107 s nach Funkframe; A3-Block 0,15 s vor Klartext-Empfang; `entscheidbar_ns` 0,075–0,175 s danach | `FF2_KRITISCHE_GEGENPRUEFUNG…` K6, `fusion_a1a3/latenz.csv` | E |
| Beobachtungsverlust am Funk mit unabhängiger Referenz | E-W-D run01: 2 API-Meldungen ohne Funkframe, Counter-Lücke 46621→46623 | E (Einzelfall) |
| Security-Counter nur in NWK-Datenframes (0x0001), nicht in Polls/ACKs | `zustand.py`, `PHASE2_ANALYSEN.md` | E |
| Drift Zigbee/Pi −165 ppm, keine Aussage ändert sich | `qc/clock_drift/`, Stufe 1 und 2 | QC |
| Statusreports ohne Zustandswechsel werden nicht zugestellt (keine API-Meldung) | `api_events.csv` in Baselines, `PHASE2_ANALYSEN.md` | E |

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

**Bekannte Widersprüche Thesis ↔ Implementierung:** zwölf FF2-Punkte in `03_IDS/docs/THESIS_ABGLEICH_KAP45.md` (u. a. `boschshcpy`, IDS-Regeln, „Angriffsszenarien“, Klartext als Eingabe), 42 FF1-Punkte in `02_BL_events/docs/ids/repo-analyse.md` Abschn. 6 und `METHODIK_AUDIT_FF1_FF2_2026-10-19.md` B.4 (keine aktuelle Zahl in Kap. 5/5c; Entwicklungssatz 43 vs. 44; Holdout „nie verwendet“).

---

## 6. Direkt verwendbare Artefakte für die Thesis

| Artefakt | Pfad | Inhalt | Hinweis |
|---|---|---|---|
| Zahlenmakros FF1/Daten | `BA-latex/content/zahlen.tex` (229 `\newcommand`, aus `make_thesis_numbers.py`) | Datensatz, Aufbereitung, Referenz, Drift, Problem A/B | Block `--alte-behalten` enthält Makros der Archivpipeline, nicht neu berechnet; vor Verwendung prüfen |
| E0-Zellen | `03_IDS/output/thesis/tab_e0_zellen.tex` | Entscheidungen, Ausgänge, Kategorien je Zelle und Variante | fertig (handgeschriebener Tabular) |
| Fehlerbilanz | `03_IDS/output/thesis/tab_fehlerbilanz.tex` | Stufen je Zelle | fertig |
| Indikatoren | `03_IDS/output/thesis/tab_indikatoren.tex` | Zeitanteile je Zustand, Episoden | fertig |
| Architektur | `03_IDS/output/thesis/abb_architektur.pdf` | Testbed, Schichten S/R/I, Entscheidungszeitpunkte | fertig |
| E0-Bewertung | `abb_e0_bewertung.pdf` (zwei Tafeln) | Kategorien je Zelle, Populationen getrennt | fertig |
| Counter-Lückenlatenz | `abb_counter_latenz.pdf` | obere Schranke je Lücke | fertig |
| Statusreports, A3-Phase | `03_IDS/output/phase2/abb_statusreports.pdf`, `abb_a3_phase.pdf` | Periodik; Zyklusphase der +781-B-Fälle | explorativ kennzeichnen |
| FF1-Tabellen | `evaluation/ff1/ff1_stufen_uebersicht.csv`, `ff1_positionen.csv`, `ff1_zustand_haltezeit.csv`, `ff1_sensitivitaet_*.csv`, `ff1_primaersignatur.csv` | CSV | noch keine `.tex`; Tabular-Writer aus `make_thesis_material.py` wiederverwendbar |
| Holdout/COMBI | `holdout/gen_technischer_rerun_rohdatenpfad/kennzahlen.csv`, `holdout/combi/kennzahlen.csv`; Texte in `docs/problem_b_gen.md`, `problem_b_combi.md` | Wilson-Intervalle enthalten | n klein ausweisen |
| Fallbeispiele | `03_IDS/docs/FALLBEISPIELE.md`, `MASTERARBEIT_PIPELINE_VERSTEHEN.md` Abschn. 7 und 10 | vollständig nachverfolgte Fälle | – |
