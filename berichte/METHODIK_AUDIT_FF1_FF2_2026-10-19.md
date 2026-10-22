# Wissenschaftlich-methodisches Audit der Implementierung gegen die Forschungsfragen (19.10.2026)

Auftrag: „Wissenschaftlich-methodisches Audit meiner Masterarbeit anhand des Implementierungsrepositorys“. Geprüft wurde, ob die vorhandene (FF1) und geplante (FF2) Implementierung die Forschungsfragen der aktuellen Thesis-Fassung tragen kann. Nichts wurde verändert, nichts implementiert; nur gelesen und vorhandene Tests ausgeführt.

**Verbindliche Grundlagen:** `BA-latex/content/01_einleitung.tex` (Working Tree 19.10., FF1/FF1.1/FF1.2, FF2/FF2.1–2.3), `012_related_works.tex`, `thesis.bib`, `berichte/historie/IDS_PLANUNG_UND_UMSETZUNG.md` (Stand 18.10.), `FF2_FINALER_SCOPE_UND_WISSENSCHAFTLICHER_BEITRAG.md`, `FF2_MACHBARKEIT_EVENT_INTERCEPTION_2026-10-17.md`, `FF1_ABSCHLUSS_2026-10-17.md`, `berichte/historie/FF11_VALIDIERUNG_2026-10-17.md`, `berichte/historie/repo-analyse.md` (17.10.), `docs/problem_a_freeze.md`, `docs/problem_b_freeze.md`, Code und Ausgaben in `02_BL_events/`. Die Berichte vom 19.10. (`FF1_AUDIT…`, `FF1_P0_UMSETZUNG…`, `FF1_PRUEFUNG_ZUSATZ…`) gehen ein.

**Kennzeichnung:** [V] verifiziert (Datei gelesen, Zahl nachgerechnet oder Test heute ausgeführt), [P] plausibel (aus Code/Doku abgeleitet, nicht ausgeführt), [U] unklar, [W] widerlegt. Pfade relativ zu `02_BL_events/`, wenn nicht anders angegeben. Zeilenangaben nur, wo sie heute gelesen wurden.

**Heute ausgeführt:** `python tests/test_invarianten.py` → 58 von 58 bestanden [V]; `python ff1_auswertung/test_ff1_auswertung.py` → 14 von 14 bestanden [V] (führt alle fünf FF1-Skripte erneut aus, Eingaben per SHA-256 unverändert, Ausgaben byteidentisch); mehrere lesende Auswertungen auf `pipeline_output/` (Zahlen unten mit [V]). `pytest` ist nicht installiert; die Tests laufen über ihren eigenen Runner.

---

## A. Executive Summary

**Gesamtbewertung.** FF1 ist mit der vorhandenen Implementierung und den seit 19.10. ergänzten Auswertungen **belastbar beantwortbar, mit klar zu benennenden Grenzen** (Design- und Auswahl-Leakage, Konfundierungen des Versuchsplans, eine Installation). FF2 ist **nur mit zusätzlichen Experimenten und Implementierung beantwortbar**; das IDS-Konzept ist methodisch durchdacht, hat aber drei ungelöste Definitionsprobleme, die vor der Implementierung zu klären sind, und sein zentraler Vergleich (IDS-0 gegen IDS-1) ist auf den vorhandenen Daten konstruktionsbedingt leer.

**Wichtigste wissenschaftliche Risiken.**

1. **FF2.2 ist auf E0 leer** [V]: Auf den 18 Ereignisruns und 9 Baselines B/D erzeugt ein A1→A3-Abgleich nach B1_trigger 143 Entscheidungen; 16 davon haben keinen A3-Kandidaten (12 2-h-Berichte, 2 Ziele, 2 ohne Referenz). Keine dieser Entscheidungen liegt in einem Sonderintervall (`baseline_sonderintervalle.csv`), also entscheiden IDS-0 und IDS-1 auf E0 identisch. Der gesamte Kontrast von FF2.2 hängt an zwei neuen E1-Läufen mit 8–12 Entscheidungen und an synthetischen Fällen.
2. **„Unbegründeter Alarm“ ist im Plan nicht definiert** [V, Abschn. 6 des IDS-Plans]: Bei Client-Stopp (E1) erreicht die Meldung den Client wirklich nicht. Nach den Metrikdefinitionen des Plans („Alarm richtig: Referenz 1 Ereignis und Referenz 2 keine Zustellung“) wäre jeder IDS-0-Alarm in E1 **richtig** und jedes „nicht entscheidbar“ von IDS-1 eine **übersehene Inkonsistenz**. Das ist das Gegenteil dessen, was FF2.2 zeigen will. Ohne eine Definition, die Nichtzustellung bei tragfähigem Pfad von Nichtzustellung bei nicht tragfähigem Pfad trennt, lässt sich FF2.2 nicht auswerten.
3. **Design- und Auswahl-Leakage in FF1** [V, `05c_evaluation.tex` Z. 227–247; `berichte/historie/repo-analyse.md` 5.2]: Merkmalsliste, Regelblätter, Schwellen (52 B, D6, R1, B1) und die Wahl „Kern + Abstand“/LR wurden am gesamten Entwicklungssatz bzw. nach Sicht auf OOF-Ergebnisse festgelegt. OOF-Zahlen (0,866 / 0,807) sind daher „beste von mehreren“, nicht vorab festgelegt. Unabhängig sind nur GEN (6/10), COMBI (7/11) und Live (0/12 im Vibrationszustand), beschreibend.
4. **Der Versuchsplan erzeugt die Erkennbarkeit mit** [V, `FF1_PRUEFUNG_ZUSATZ…`]: Die 9 richtig erkannten Schließungen bei aktivem Erschütterungszustand (5-s-Stufe) sind auf die überlappende Poll-Kette des Öffnens zurückzuführen, nicht auf eine eigene Signatur; zwei Erschütterungen mit demselben Muster werden als window_close fehlklassifiziert. Ohne Vorereignis bleiben bei aktivem Zustand 0 von 17 richtig.
5. **Kleine, abhängige Stichproben** [V]: 200 Zielereignisse, je Klasse 50, ein Bediener, ein Gerät je Typ, feste Haltezeitpermutation; Konfiguration ist mit Monat und Firmware-Update (26.08.) gekoppelt; 16 von 30 Testruns haben einen Trainingsrun desselben Tages. Alle Intervalle sind deskriptiv.

**Stärken der Implementierung.** Strikte Trennung nach Aufnahme in allen Falten, fold-lokales Lernen aller angepassten Größen, GEN/COMBI in keiner Entwicklungsdatei (Tests heute grün) [V]; Ground Truth nachweislich nicht im Erkennungspfad (Profil ohne Schlüssel, Adressverbot, `test_verbotene_spalten`) [V]; eingefrorene Regeln an genau einer Stelle, Live-Replay identisch zur Offline-Pipeline (`replay_vergleich.json`: `identisch: true`, 43 Runs) [V]; Holdout mit Manifest, Trockenlauf, Protokoll [V]; vollständige Reproduzierbarkeit der FF1-Nachauswertungen (byteidentisch) [V]; die A3-Sicht ist mit 0,975 Macro-F1 und 0 Baseline-Alerts auf 26 h ein belastbarer zweiter Kanal für FF2 [V].

**Wesentliche Defizite.** (a) Thesis-Kapitel 5/5c beschreiben die archivierte Vorgänger-Pipeline (40-s-Fenster, RF, Merkmalsstufen, alte IDS-Regeln wie „Frame-Counter-Rücksprung“, „unbekannte Geräte“) und enthalten keine Ergebniszahl der aktuellen Pipeline; `zahlen.tex`-Makros sind „NICHT NEU BERECHNET“ [V, `berichte/historie/repo-analyse.md` Abschn. 6; heute Kap. 5 gelesen]. (b) Für FF2 fehlen die Störläufe (E1, E3) vollständig; `dataset_pilots/` existiert nicht [V]. (c) Die passiven Qualitätsindikatoren des IDS-Plans sind nur an natürlichen Einzelfällen validierbar (eine Client-Fehlerschleife, vier Verbindungsversuche, Counter-Lücken des Kontaktsensors nur in drei Ereignisruns) [V]. (d) Uhrdrift −165 ppm ist für 15-min-Runs vernachlässigbar, für die 24-h-Baseline nicht (≈ 14 s nach 24 h); der IDS-Plan rechnet nur mit 15-min-Runs [V, `clock_drift_qc.md`; eigene Rechnung].

**Empfohlenes Vorgehen.** FF1 ohne weitere Experimente abschließen (nur Text und die unter F genannten zwingenden Posten, davon sind drei bereits am 19.10. umgesetzt). Für FF2 **zuerst** die Entscheidungen in Abschnitt I treffen (insbesondere die Alarmdefinition und die Rolle der E1-Läufe), dann die Rückfragen in H an die Literaturprüfung geben, dann S1–S6 des IDS-Plans mit den in G genannten Änderungen umsetzen. Realistischer Aufwand FF2: 44–52 h statt 36 h, wenn Thesis-Text und die Pflichtkontrollen eingerechnet werden.

---

## B. Verifizierter Implementierungsstand

### B.1 Aktive Verarbeitungskette (Stufen 0–4, `run_pipeline.py`) [V]

| Stufe | Skript | Eingabe → Ausgabe | Status |
|---|---|---|---|
| 0 | `extract_fields/extract_metadata.py` | `dataset/**/*.pcap` → `pipeline_output/extracted/capture_meta.csv` | aktiv |
| 1 | `extract_fields/extract_packets.py` | pcap → Paket-CSV je Run, Wireshark-Profil `angreifer` (ohne Zigbee-Schlüssel) | aktiv |
| 2a/2b | `prepare/build_run_index.py`, `build_prepared_packets.py` | Gültigkeitsfenster; `prepared/run_index.csv`, `prepared/{eth,zigbee}/<cond>/<run>/` | aktiv |
| 3a–3d | `prepare/build_ground_truth.py`, `build_api_ground_truth.py`, `build_zigbee_ground_truth.py` (Profil `zigbee_gt`, Schlüssel außerhalb des Repos), `build_eval_reference.py`, `build_busy_intervals.py` | `prepared/ground_truth/{events,api_events,zigbee_events,eval_events,busy_intervals,zigbee_counter_gaps}.csv` | aktiv |
| 4a | `analysis_pipeline/analyze_traffic.py` | Verkehrskennzahlen | aktiv |
| Analyse | `NEW_analysis_captures/analyse_kern.py`, `analyze_baseline.py`, `analyze_events.py`, `analyse_clock_drift.py`, `analyse_drift_sensitivitaet.py` | `pipeline_output/analysis_new/{baseline,events}/…`, `qc/clock_drift/` | aktiv (Konstanten D6, 52 B, ACK-Frist stehen hier) |
| 5 Merkmale | `features/build_windows.py` (−0,5/+4,5 s), `build_features.py` (13 Merkmale Kern + Abstand), `make_feature_set.py` | `pipeline_output/features/a1_*/…`, `manifest.json` | aktiv, eingefroren 02.10. |
| 6 Modelle | `models/build_folds.py`, `train_eval.py`, `robustheit.py`, `drift_sensitivitaet_stufe2.py` | `pipeline_output/evaluation/problem_a/…` | aktiv, eingefroren |
| 7 Problem B | `problem_b/build_candidates.py`, `regeln.py` (R1, B1), `classify_candidates.py`, `dedup_eval.py`, `build_candidates_a3.py`, `regeln_a3.py`, `eval_a3.py`, `regeln_fusion.py`, `fusion_a1a3.py`, `build_candidates_a2.py`, `regeln_a2.py`, `eval_a2.py`, `fusion_a1a2.py`, `train_final.py`, `live_modell.py`, `live_tracker.py`, `replay_test.py`, `eval_holdout.py`, `eval_combi.py` | `pipeline_output/problem_b/{kandidaten_*.csv, klassifikation, dedup, a3, a2, fusion_a1a3, fusion_a1a2, live, live_modell}`, `pipeline_output/holdout/{gen,combi,…}` | aktiv, eingefroren 02.–06.10. (Tag `event-classifier-abgeschlossen`) |
| FF1-Nachauswertung | `ff1_auswertung/*.py` (5 Skripte, 14 Tests) | `pipeline_output/evaluation/ff1/*.csv` (12 Dateien) | aktiv, neu 19.10., untracked |
| Tests | `tests/test_invarianten.py` (58 Tests, heute grün) | – | aktiv |

### B.2 Nicht mehr oder noch nicht aktive Teile [V]

| Pfad | Einstufung | Beleg |
|---|---|---|
| `_features/`, `_models/`, `pipeline_output/_features`, `_models`, `_evaluation`, `_analysis`, `_archiv`, `tests/archiv_test_invarianten_v01.py`, `docs/evt-old/` | **veraltet** (Vorgänger-Pipeline, Stand `freeze-angreifer-v2`, 18.09.) | `README.md` Abschnitt „Archiv“; letzte Änderung 26.09. |
| `analysis_pipeline/_analyze_*.py` | veraltet (Unterstrich-Konvention) | Dateinamen |
| `analysis_pipeline/make_thesis_numbers.py`, `pipeline_output/thesis/zahlen.tex` | **noch benötigt, nicht aktuell**: Ergebnismakros als „NICHT NEU BERECHNET“ markiert; `HOLDOUT = {"E-W-B-GEN"}` zählt E-COMBI zum Entwicklungssatz | `berichte/historie/repo-analyse.md` Abschn. 6, Zeile 16 |
| `problem_b/live_*.py`, `live_logs/` (4 Läufe 02.–04.10.) | **experimentell/abgeschlossen**: nur A1, Funktions-, Smoke- und Stresslauf; kein Dauerbetrieb | `docs/problem_b_live_beobachtungen.md` |
| `capture_pilot.sh` (P-CLIENT-B, P-ETHBLOCK-B, P-DELAY-B) | **geplant**: Skript vorhanden, keine Aufnahme (`dataset_pilots/` fehlt) | heute geprüft |
| `03_IDS/` | **geplant**, leer | `ls 03_IDS` |
| `MA-script/01_motion_detection/` (08.09.), `04_anlernen_key/` (14.09., Zigbee-Join-Analyse), `live_files/LIVE_ZIGBEE.pcapng` | separate Vorarbeiten; `04_anlernen_key` speist `04b_sicherheitsanalyse.tex`; für FF1/FF2 ohne Rolle | Verzeichnisse, Datumsstempel |
| `02_BL_events.zip`, `dataset/events.zip` | Archive, Status nicht sicher bestimmbar [U] | – |

### B.3 Daten, Referenzen, Modelle [V]

- **Aufnahmen:** 45 (`prepared/run_index.csv`): 13 Baselines 38,72 h (A 12,49 h; B 25,48 h; C 0,25 h; D 0,50 h), 30 Ereignisruns 8,5 h, Holdout `E-W-B-GEN` (1 080 s), Stresstest `E-COMBI` (1 315 s). Entwicklungssatz 43.
- **Zielereignisse Entwicklungssatz:** 200 (je 50 open/close/motion/shock), 197 mit sicherem Anker, 3 `ziel_unsicher`; 118 Rückstellungen; 18 2-h-Berichte (`kandidaten_gt.csv`).
- **Referenzen:** Labels per Tastendruck (`events.csv`), entschlüsselte Zigbee-Statusreports mit absolutem `zone_status` (`zigbee_events.csv`, 430 Change Notifications, 32 mit `startannahme`), Long-Poll-Klartext (`api_events.csv`, nur B/D), Bewertungsreferenz je Run genau eine Quelle (`eval_events.csv`: 276 API, 156 Zigbee). Zuordnung Label↔Meldung ≤ 15 s, Kopplung Anker↔Kandidat ±0,5 s (D6).
- **Modelle:** LR (C = 1, multinomial, klassenbalanciert 1/(5·n), Median-Imputation, StandardScaler), RF (500 Bäume, Seed 20261002), Regelbaum D7; 13 Merkmale; Falten A/C/D 2, B 4, pooled 2 nach Aufnahme; finales LR-Modell `live_modell/lr_kern_abstand.joblib` (SHA-256 `712513…`, Manifest) [V].
- **Ergebnisse (eingefroren, heute gegengelesen):** Problem A LR pooled Macro-F1 0,866 (5 Klassen) / 0,833 (4 Klassen); Problem B A1 B1_trigger 0,807, 168/197 richtig gemeldet, 37 Fehlalarme eng / 64 weit, 0,465 FA/h Baseline (18 2-h-Berichte); A3 0,975 (117 Ziele), 0 Baseline-Alerts/26 h, Latenz Median 0,25 s; A1+A3 strict 0,987 / 0 FP, fallback 0,953 / 14 FP; A2 0,33–0,48, ohne App 0/118; GEN A1 6/10, A3 9/10, Fusion 10/10; COMBI A1 7/11 (close 0/4), A3 11/11 [V aus `ff1_stufen*.csv`, `ff1_positionen.csv`, `a3/zusammenfassung.csv`, `problem_b_gen.md`, `problem_b_combi.md`].

### B.4 Wo Thesis und Implementierung auseinanderliegen [V]

`05_resultate.tex` und `05c_evaluation.tex` (letzte Commits 25./26.09.) beschreiben die Vorgänger-Pipeline: Fenster [−5; +35] s, RF mit `class_weight balanced`, Merkmalsstufen/-sätze, „initiale Segmentierung aus 40-s-Bereichen“, Explainable-AI, und ein IDS mit Regeln „Rücksprung des Zigbee-Frame-Counters als Replay-Indikator“, „Unbekannte Geräte im Funknetz“. Der aktive Text enthält keine Ergebniszahl der aktuellen Pipeline (einzige Fundstelle „Macro-F1“ Z. 118 ohne Wert). Der Leakage-Kommentarblock (05c Z. 227–247, 18.10.) ist die einzige aktuelle Passage. Die Einleitung (FF, Beobachtermodelle) ist aktuell. Für FF2 widerspricht der IDS-Abschnitt in Kap. 5 dem IDS-Plan (andere Regeln, andere Zielsetzung).

---

## C. Forschungsfragen-Nachweismatrix

| Forschungsfrage | Erforderlicher Nachweis | Vorhandene Daten/Implementierung | Vorhandene Evaluation | Fehlender Nachweis | Bewertung | Empfohlene Maßnahme |
|---|---|---|---|---|---|---|
| **FF1 (Haupt)**: Zuverlässigkeit der Rekonstruktion im fortlaufenden Betrieb aus Funk- und IP-Metadaten; Begrenzung durch Metadaten und Beobachtungsbedingungen | Stromauswertung (nicht nur Oracle-Fenster) mit Recall/Precision je Klasse, Fehlalarme je Zeit im Leerlauf, Latenz; je Position; Grenzen benannt | Problem B (A1, A3, A2, Fusionen), 43 Runs, 38,7 h Baseline, OOF | `dedup/*.csv`, `a3/`, `fusion_*`, `ff1_stufen*.csv`, `ff1_positionen.csv` [V] | Thesis-Text; unabhängige Bestätigung nur GEN/COMBI/Live (klein) | **Bereits belastbar beantwortbar** (für diese Installation; Leakage als Grenze) | Kapitel 5/5c neu schreiben; Entdeckungs- und Bestätigungsphase trennen |
| **FF1.1**: Grenzen durch mehrdeutige/ausbleibende Meldungen, Hintergrundverkehr, Verarbeitungsschritte | Fehlerzerlegung je Stufe; Mehrdeutigkeit im Merkmalsraum; Zustands-/Haltezeit-Stratifikation; Periodik; Fehlerursachen | `ff1_stufen.csv` (Kandidat/Klassifikation/Nachverarbeitung), `ff1_primaersignatur.csv` (49/49/49 identisch), `ff1_zustand_haltezeit*.csv`, `ff1_haltezeit5*.csv`, `ff1_sensitivitaet_*.csv` | vollständig, reproduzierbar, getestet [V] | Kausalaussage Zustand vs. Haltezeit (Versuchsplan konfundiert); Live-Leerlauf mit App (C/D nur 0,74 h) | **Bereits belastbar beantwortbar**, mit Korrelations- statt Kausalaussage | Text; 5-s-Befund und B1-Randlage als Grenzen aufnehmen; optional CLOSE-Normaltest/COMBI run02 |
| **FF1.2**: Erkennbarkeit/Zuverlässigkeit derselben Ereignisse entlang Zigbee und IP; Einfluss Position, Pfad, Voraussetzungen | Vergleich auf identischen Ereignismengen; Beobachtung (Sicht) getrennt von Erkennung; Voraussetzungen je Position; Latenz | `ff1_positionen.csv` (D 39, B+D 117, C+D 79, pooled 197; Ebenen Beobachtung/Erkennung; Voraussetzung je Zeile) | vorhanden [V]; A2 nur mit App ereignisgekoppelt (79/79 vs. 0/118) | Konfundierung Konfiguration ↔ Monat ↔ Firmware nur als Text auflösbar; A1-Latenz Konstruktionsgröße | **Bereits belastbar beantwortbar**, Vergleich nur innerhalb derselben Menge | Text; Firmware-/Datums-Tabelle; A2-Negativbefund als App-Indikator einordnen (Rückfrage H-6) |
| **FF2 (Haupt)**: Unter welchen Beobachtungsbedingungen Inkonsistenzen feststellbar; Einfluss Beobachtungsqualität und Vorstufenfehler | IDS auf A1↔A3, Normalbetrieb + Störungen + kontrollierte Inkonsistenzen; Oracle/Classifier | Alle Eingaben vorhanden (`meldungen.csv`, `a3/alerts.csv`, `kandidaten_roh.csv`, `regeln_fusion.paare`), Störläufe fehlen, `03_IDS/` leer | keine | IDS-Code, E1 (2 Läufe), E2, Auswertung, Alarmdefinition | **Nur mit zusätzlichen Experimenten/Implementierung beantwortbar** | Abschnitt G |
| **FF2.1**: Erkennbare Einschränkungen der Funk-/lokalen IP-Beobachtung aus passiven Metadaten; Auswirkung auf Beurteilbarkeit | Indikatoren je Pfad mit Fehlerrate und Latenz; Szenarien × Positionen | Taktkatalog (8444 31,31 s, 443 10,00 s), Sonderintervalle (1 Fehlerschleife, 4 Verbindungsversuche, 4 Neuaufbauten, 5 Sniffer-Verluste), Security-Counter ohne Schlüssel; Counter-Lücken am Kontaktsensor nur 3 (Ereignisruns) | keine ereignisweise Zustandsreihe | Modul `beobachtung.py`; E1; Validierung der Indikatoren an Störläufen; Sniffer-Ausfall nicht erzeugt | **Mit dem aktuellen Design nur eingeschränkt beantwortbar** (Fallstudie, n = 1–4 je Störart) | E1 mit 2 Läufen; Indikator-Latenz und Fehlauslösung auf 26 h Baseline berichten; Sniffer-Verlust nur aus natürlichen Fällen |
| **FF2.2**: Wirkung der Beobachtungsqualität auf Fehlalarme, Erkennung, Nicht-entscheidbar-Anteil gegenüber einfachem Abgleich | IDS-0 vs. IDS-1 auf denselben Entscheidungen; definierte „unbegründete“ Alarme | siehe oben; auf E0 identisch (0 Entscheidungen in Sonderintervallen) [V] | keine | Alarmdefinition (Abschn. I-1); E1; E2 auch auf E1-Läufen | **Derzeit nicht belastbar beantwortbar**; nach Klärung und E1: eingeschränkt (Fallstudie) | I-1 entscheiden; E1 auf 3 Läufe erhöhen, wenn möglich; E2 mit Entfernung während und außerhalb Störungen |
| **FF2.3**: Fehler der Vorstufe gegenüber Referenzereignissen | vier Zellen Oracle/Classifier × IDS-0/1 auf denselben Runs; Fehlerzerlegung; A1-Fehlen und A1-Fehlalarm getrennt | OOF-Vorhersagen (`vorhersagen.csv`, LR/RF/D7), GT-Anker, `fusion_a1a3/roots.csv` enthält bereits `a3_fall` je Root | `fusion_a1a3` ist de facto die Classifier-Zelle von IDS-0 (strict/fallback) [V] | Oracle-Zelle (Definition der Oracle-Roots offen, I-2); Fehlerzerlegung je Entscheidung | **Mit zusätzlichen Auswertungen beantwortbar** (ohne neue Aufnahmen) | Oracle-Roots definieren; RF/D7 als weitere Eingaben (günstigster Zusatz) |

---

## D. FF1 – Wissenschaftliches Audit

### D.1 FF1.1 – Grenzen der kontinuierlichen Rekonstruktion

| Prüfpunkt | Befund | Bewertung | Beleg |
|---|---|---|---|
| Kontinuierliche Zeiträume? | Ja: Problem B läuft auf dem vollständigen Kandidatenstrom aller 43 Runs; 38,7 h Baseline (davon 36 h Langzeit A/B) und 8,5 h Ereignisruns. Keine Aufnahme mit natürlicher Nutzung; C/D-Baselines zusammen 0,74 h ohne 2-h-Bericht. | erfüllt, mit Grenze (Leerlauf mit App kaum gemessen) | `kandidaten_runs.csv` [V] |
| Ereignisfenster und Hintergrundverkehr | Kandidat = 52-B-Datenframe Knoten→Koordinator; in Problem A ist „Ereignis gegen Ruhe“ durch die Sperrregel vorentschieden (alle 439 52-B-Frames der Ereignisruns in Sperrintervallen; 18 2-h-Berichte als einzige 52-B-Negative). In Problem B ist das Problem real: Hintergrund = Rückstellungen (118), 2-h-Berichte (18), 51-B-Attributberichte sind keine Kandidaten. | Problem-A-Macro-F1 ist für „Ereignis vs. Ruhe“ nicht aussagekräftig; Problem B ist die richtige Ebene | `berichte/historie/repo-analyse.md` 5.4 [V, Zählung dort] |
| Fehlalarme im Leerlauf | 18 Meldungen in 38,72 h, alle 2-h-Berichte, nur in A/B-Langzeit; 0,465/h, 11,2/Tag ist Extrapolation. Baseline-FA hängen in keiner B1-Variante vom Fenster ab. | aussagekräftig für A/B ohne App; für C/D nicht messbar (0,74 h) | `ff1_stufen_uebersicht.csv`, `ff1_sensitivitaet_b1.csv` [V] |
| Mehrdeutig / fehlend / falsch getrennt? | Ja, seit 19.10.: Primärsignatur `K>C:52 C>K:43` identisch für 49 open/49 close/49 shock; zweiter 52-B-Frame fehlt bei close im aktiven Zustand 26/27, vorhanden im inaktiven 21/22; Stufen Kandidat (200/200, definitorisch), Klassifikation (169/197 LR), Nachverarbeitung (168 gemeldet, 2 unterdrückt, 17 Rückstellungen übrig). | erfüllt | `ff1_primaersignatur.csv`, `ff1_zustand_haltezeit.csv`, `ff1_stufen.csv` [V] |
| Ursachen nachvollziehbar? | Teilweise: Kette „aktiver Zustand → kein Bitwechsel → kein zweiter Frame“ ist mechanistisch belegt (ZCL 8.2.2.3.1.6, `zone_status`). Kette „kein zweiter Frame → shock“ ist Korrelation (18 der 19 LR-close-Fehler). **Neu:** die 9 richtigen close bei aktivem Zustand (5-s-Stufe) beruhen auf überlappenden Polls des Öffnens (`n_polls` 10 statt 8, `erster_poll_s` < 0,5); zwei Erschütterungen mit demselben Muster werden als window_close vorhergesagt. | Ursachen sind nachvollziehbar, aber Kausalität ist durch den Versuchsplan begrenzt | `ff1_haltezeit5*.csv`, `FF1_PRUEFUNG_ZUSATZ…` Abschn. 4 [V] |
| Zeitbezogene Kennwerte | A1-Latenz 4,6 s ist Konstruktion (Kontext + ACK-Frist), Replay bis 5,1 s; A3-Latenz gemessen (0,25 s Median); Fehlalarme je Stunde; Erkennungszeitverteilung je Klasse nicht ausgewiesen. | ausreichend für die Frage; A1-Latenz im Text als Konstruktion kennzeichnen | `problem_b_freeze.md` Z. 321; `ff1_positionen.csv` [V] |
| Robustheit | B1-Fenster: ±0,05 s ohne Wirkung; untere Grenze +0,2 s → Macro-F1 0,807 → 0,752 (Rückstellungen beginnen bei 29,9999 s); −1,0 s → 7 Ziele unterdrückt (28-s-Stufe). Obere Grenze bis +1,0 s ohne Wirkung. D6: Fusion invariant 0,45–0,75 s; max. A3-Versatz 0,443 s. | Robustheit ist am Versuchsplan begrenzt (Rückstellzeit 30 s vs. 28-s-Stufe 0,03 s Abstand) | `ff1_sensitivitaet_*.csv` [V] |

**Methodische Validität FF1 (Prüfliste des Auftrags):**

| Aspekt | Befund | Einstufung |
|---|---|---|
| Data Leakage (Daten) | Trennung nach Aufnahme in allen Schemata; Imputation, Skalierung, Gewichte, A3-Tabelle, A2-Bezug fold-lokal; Tests `test_kandidaten_ohne_holdout_und_stresstest`, `test_problem_b_ohne_holdout_und_stresstest`, `test_verbotene_spalten` grün. | eingehalten [V] |
| Data Leakage (Design/Auswahl) | Merkmalsliste, Fokusregel, D7-Blätter am ganzen Satz; 52 B aus allen 388 Referenzframes; D6 aus 225/228 Ankern; B1 aus OOF-Restore-Analyse mit GT; **Kern + Abstand nach OOF-Ablation (0,768 → 0,866) und LR nach OOF-Vergleich gewählt.** | nicht vermeidbar mehr, aber als Grenze zu berichten; OOF-Zahlen sind optimistisch, Ausmaß unbelegt [V, `05c` Z. 227–247] |
| Aufteilung | Nach Aufnahme; kein Validierungssatz; 16/30 Testruns mit Trainingsrun desselben Tages; kein LOCO, kein Datums-Holdout; pooled mischt alle Konfigurationen. | akzeptabel für Fallstudie; keine Übertragbarkeitsaussage zwischen Konfigurationen [V, `build_folds.py`] |
| Abhängigkeiten Fenster/Runs | Ereignisse eines Runs: ein Bediener, festes Raster, Permutation der Haltezeiten; jeder Run ein Ereignistyp (Aufnahme ↔ Klasse). | Wilson deskriptiv; Run-Streuung mitführen (geschieht in `ff1_*`) [V] |
| Modell-/Merkmalauswahl | 13 Merkmale aus Geräteverhalten begründet; History-Variante verworfen als Rasterkodierung; aber **`n_polls`/`erster_poll_s` kodieren ebenfalls Rasternähe** (5-s-Stufe). | Grenze benennen: Merkmale sind nicht frei von Versuchsplan-Effekten [V] |
| Optimierung auf Testdaten | Keine Hyperparametersuche; Varianten-/Modellwahl nach OOF (s. o.); Freeze seit 02./06.10. eingehalten (Tag, Manifest, kein Retraining). | Freeze eingehalten; frühere Wahl als Grenze [V] |
| Unabhängigkeit der Ground Truth | Labels (Taster), entschlüsselte Zigbee-Reports, Long-Poll-Klartext: drei unabhängige Quellen; GT nie Merkmal; `startannahme` für 32 Reports; 4 `zeit_unsicher`, 2 `kein_zigbee`; Referenzzuordnung ±0,5 s über zwei Uhren. | zuverlässig; Zeitunsicherheit dokumentiert [V] |
| Synchronisation | Sniffer-Uhr setzt beim ersten Frame, −165 ppm; für ≤ 25-min-Runs ≤ 0,25 s; D6 0,5 s deckt das; Sensitivität (V0–V3) ohne Umschlag. Für 24-h-Baseline ≈ 14 s Drift, nur relevant für Zuordnungen in Baselines (dort keine Zielereignisse). | eingehalten; im IDS-Plan nachzutragen (E.3) [V, eigene Rechnung] |
| Vergleichbarkeit Konfigurationen | A/C/D: je Klasse ein Trainingsrun; Konfiguration ↔ Monat ↔ Firmware (26.08.) gekoppelt; A/B September vs. B/D August; Gateway-Reparatur 15.09. | nur pooled belastbar; Einzelschemata explorativ [V, `berichte/historie/repo-analyse.md` 2.6] |
| Reproduzierbarkeit | Pipeline per `run_pipeline.py`, Manifeste, SHA-256, Replay identisch; FF1-Nachauswertungen byteidentisch; Schlüssel außerhalb des Repos (nötig für GT, nicht für Erkennung). | hoch; Veröffentlichung reproduzierbar bis auf den GT-Schritt mit Schlüssel [V] |
| Unsicherheit/Generalisierbarkeit | Ein Gerät je Typ, eine Installation, ein Bediener; GEN/COMBI/Live bestätigen den close-Befund (0/4, 0/12), kleine n. | nur Fallstudienaussagen zulässig [V] |

**Übereinstimmung Implementierung ↔ berichtete Ergebnisse ↔ Versuchsdesign:** Die Artefakte sind konsistent (heute gegengeprüft). Der Thesis-Text ist nicht konsistent (Vorgänger-Pipeline, s. B.4). Keine berichtete Zahl im aktiven Text ist falsch, weil keine berichtet wird.

### D.2 FF1.2 – Vergleich der Beobachtungspositionen

| Prüfpunkt | Befund | Bewertung |
|---|---|---|
| Fair vergleichbar? | Nur innerhalb identischer Ereignismengen: D (39 Ziele, alle drei Pfade), B+D (117, A1/A3), C+D (79, A1/A2). `ff1_positionen.csv` trennt Beobachtung (Sicht vorhanden) und Erkennung. | erfüllt, wenn der Text Mengen nicht vermischt [V] |
| Dieselben physischen Aktionen? | Ja: Zuordnung über `gt_primaer_id`/Anker; A3-Kandidaten per D6 an denselben Anker. | erfüllt [V] |
| Zugriffsvoraussetzungen | A1 schlüssellos; A2 ohne Entschlüsselung, ereignisgekoppelt nur mit App; A3 nur mit authentifiziertem Client; Spalte `voraussetzung` je Zeile; Einleitung benennt es. | erfüllt [V] |
| Referenzen zuverlässig? | API-Referenz nur B/D; sonst Zigbee; je Run genau eine Quelle (`test_eval_reference_eine_quelle_je_run`). A3-Latenz mischt zwei Uhren (unkorrigiert, Driftvarianten berichtet). | erfüllt [V] |
| Leistung, Verfügbarkeit, Latenz dokumentiert? | Ja; A1-Latenz Konstruktion, A3 gemessen; Verfügbarkeit (Sicht) je Pfad: A3 116/117, A2 79/79 mit App, 0/118 ohne. | erfüllt [V] |
| Nichtbeobachtbarkeit vs. fehlende Meldung vs. Fehlerkennung | getrennt in `ff1_positionen.csv` (Beobachtung) und `ff1_stufen.csv` (Erkennung); „fehlende Meldung“ = kein zweiter Frame (Zustand) in `ff1_zustand_haltezeit*`. | erfüllt [V] |
| Schwachstelle | A2-Macro-F1 0,33–0,48 trotz vollständiger Sicht widerspricht dem Bild starker Cloud-Signaturen in der Literatur (PINGPONG, BehavIoT); die Ursache (App-Abfragezyklus statt Push, Bosch-spezifisch?) ist nicht untersucht. | Rückfrage H-6 |

### D.3 Weitere Befunde mit Auswirkung auf die Aussagen

1. **Zwei Fehlalarmdefinitionen** in eingefrorenen Ausgaben (eng 37 / weit 64, LR B1); beide liegen jetzt nebeneinander vor. Der Text muss eine wählen und die andere nennen [V].
2. **Candidate Recall 1,0 ist definitorisch** (Anker ist selbst ein 52-B-Frame); darf nicht als Leistung berichtet werden [V].
3. **Macro-F1 dreifach** (0,866 / 0,833 / 0,807) mit verschiedenen Nennern; `ff1_stufen.csv` trennt sie [V].
4. **D7 ist Ablation, keine Literatur-Baseline**; ZLeaks-Regeln sind nicht nachgebaut. „Regel vs. ML“ darf nur als Ablation berichtet werden [V].
5. **Holdout-Integrität:** GEN wurde am 17.09. in der Vorgänger-Pipeline ausgewertet, COMBI war bis 14.10. Teil der Zigbee-Referenzabnahme, Ad-hoc-Prüfung 29.09. schloss beide ein; protokolliert ist nur der Vorfall vom 04.10. [V, `holdout_protokoll.md`, `berichte/historie/repo-analyse.md` 5.8]. Die eingefrorenen Artefakte sind davon unberührt (Tests), die Formulierung „nie verwendet“ in `03_Daten.tex` ist nicht haltbar.
6. **Dokuwidersprüche:** Live-Stresslauf „6 + 6“ vs. 8 + 4 (`problem_b_live_beobachtungen.md` gegen `abgleich.csv`); Entwicklungssatz 43 vs. 44 in `04_implementierung.tex`/`make_thesis_numbers.py` [V, `berichte/historie/repo-analyse.md` Abschn. 6].

---

## E. FF2 – Konzeptaudit (`berichte/historie/IDS_PLANUNG_UND_UMSETZUNG.md`, Stand 18.10.)

### E.1 FF2.1 – Beobachtungsqualität

| Frage des Auftrags | Befund | Einstufung |
|---|---|---|
| Welche Beobachtungsprobleme sind aus den Metadaten erkennbar? | Plan: `a3_pfad` (8444-SYN in 40 s; Fehlerschleife ≥ 4 Aufbauten/10 s), `a2_pfad` (443-Lebenszeichen 10 s, SYN ohne Antwort), `a1_funk` (Security-Counter-Sprung), `eth0_still`. Grundlage im Testbed: Taktkatalog (8444-Zyklus 31,31 s, 100 % der 40-s-Fenster; 443 10,00 s), Sonderintervalle. | technisch begründet [V, `baseline_analyse_uebersicht.md` Z. 165–175] |
| Welche Zustände sind zuverlässig unterscheidbar? | Client-Stopp (8444 still, 443 läuft) vs. Uplink-Blockade (443 gestört, 8444 läuft) vs. eth0 tot: nach Machbarkeitsmatrix trennbar [P]. Keine der drei Signaturen ist bisher in einem kontrollierten Lauf beobachtet; natürliche Fälle: 1 Fehlerschleife, 4 Verbindungsversuche, 4 Neuaufbauten. | plausibel, empirisch unbelegt bis E1 |
| Welche Ursachen bleiben mehrdeutig? | Uplink-Blockade vs. Upstream-Ausfall; Client-Stopp vs. DROP in OUTPUT; fehlende physische Aktion vs. fehlende Sensormeldung (A1 sieht beides nicht); Beobachtungsverlust am Funk vs. fehlende Meldung nur über Counter-Lücke. Der Plan unterscheidet diese Fälle in Abschnitt 4 und der Entscheidungstabelle. | erfüllt im Konzept |
| Qualitätsindikatoren technisch und empirisch begründet? | Schwellen 40/30/60 s vorab aus Takten; Sensitivität ±1 Takt vorgesehen. **Lücke:** `a1_funk` kann für den Kontaktsensor in Baselines nie ausgelöst haben: alle 5 Baseline-Counter-Lücken betreffen den Bewegungsmelder; Lücken des Kontaktsensors gibt es nur in E-W-B run03/04 und E-W-D run01 (je 1 Frame). Die Fehlauslöserate des Indikators auf 26 h ist damit nur für den Bewegungsmelder schätzbar. | begründet; Validierungsbasis dünn [V, `zigbee_counter_gaps.csv`] |
| Fehler und Erkennungslatenz bestimmbar? | Latenz des Client-Stopp-Indikators ≤ 40 s ist eine Konstruktionsgröße (Takt), keine Messung; der Plan weist „Alarm innerhalb der Erkennungslatenz“ gesondert aus. Fehlauslösung der Indikatoren auf E0 ist messbar (Baselines). | bestimmbar, wenn E1 stattfindet |
| Szenarien ausreichend? | E0 (vorhanden), E1 Client-Stopp (2 Läufe), E2 synthetisch, E3 Uplink optional. Nicht erzeugt: Sniffer-Ausfall, Verzögerung, Paketverlust. Die Machbarkeitsprüfung (Ergebnis B) begründet das. Für FF2.1 in der Thesis-Fassung („Einschränkungen der Funk- **und** lokalen IP-Beobachtung“) fehlt der Funkteil als kontrollierter Fall. | für die lokale IP-Seite ausreichend als Fallstudie; für die Funkseite nur natürliche Lücken |
| Zusätzliche Versuche notwendig? | Zwingend: E1 (sonst keine einzige kontrollierte Störung). Stark empfohlen: E3 Uplink (kostet 1–2 h Aufnahme, liefert den einzigen Fall, in dem IDS-1 einen Alarm bei angriffsförmiger Störung unterdrückt) und ein Sniffer-Stopp während Ereignissen (1 Lauf, 5 min; erzeugt `a1_funk`-Fälle am Kontaktsensor). | siehe G |

Trennung der vier Nichtbeobachtungsarten (Auftrag): fehlende physische Aktion (kein Label, kein Frame), fehlende Sensormeldung (Label, kein Frame; im Testbed nur bei aktivem Erschütterungszustand), fehlende Netzwerkbeobachtung (Frame laut Referenz, Counter-Lücke), nicht verfügbarer Pfad (8444/443 still). Der Plan trennt die letzten beiden; die ersten beiden sind für ein A1-getriebenes IDS unsichtbar und müssen als Grenze stehen (das IDS reagiert nur auf A1-Alerts; „Ausbleiben erwarteter Sensormeldungen“ aus dem alten Kap. 5 ist mit diesem Design nicht prüfbar).

### E.2 FF2.2 – Qualitätsbewusster Konsistenzabgleich

| Frage des Auftrags | Befund | Einstufung |
|---|---|---|
| Fairer Vergleich IDS-0/IDS-1? | Gleiche Eingaben, gleiches Fenster, gleiche Entscheidungseinheit; Unterschied nur im Zustandsarm. **Auf E0 ist der Vergleich leer** (s. A.1): 143 Entscheidungen, 16 ohne A3, 0 in Sonderintervallen → IDS-0 = IDS-1. FP/h auf 26 h ist für beide identisch. | fair, aber ohne Kontrast auf vorhandenen Daten [V] |
| Entscheidungsregeln sinnvoll? | Ja; Kausalität (nur Daten ≤ t_dec), kein rückwirkendes Umdeuten, Alarm innerhalb der Latenz gesondert. | sinnvoll |
| Zustände eindeutig definiert? | Konsistent / Alarm / nicht entscheidbar / unerwartet; **offen:** A3 `unknown` im Fenster (in der Fusion eigener Fall, in der IDS-Tabelle nicht aufgeführt; bei Auftretensabgleich zählt ein unknown-Kandidat als Zustellung?); Klassenkonflikt nur als Zusatz (O7 offen). | zwei Definitionslücken (I-3, I-4) |
| Erfassen Referenzlabels reale Inkonsistenzen? | Referenz 2 (`longpoll_events.jsonl`/`api_events.csv`) ist der Klartext-Empfang beim Client, nicht die Verarbeitung in einer Anwendung; für A1↔A3 ist das die richtige Referenz. **Reale Inkonsistenz bei tragfähigem Pfad kommt in keinem Experiment vor**: E1 erzeugt Nichtzustellung bei nicht tragfähigem Pfad, E2 ist synthetisch. | die Erkennung „realer“ Inkonsistenzen ist nicht prüfbar; nur Funktionskontrolle |
| Synthetisch entfernte Kandidaten als reale Nichtzustellung? | Der Plan bewertet E2 gegen die Liste der entfernten Kandidaten, nicht gegen Referenz 2. **Gefahr:** nach den Metrikdefinitionen in Abschnitt 6 (Referenz 2 = zugestellt) wäre jeder E2-Alarm ein „A3-Beobachtungsfehler“. Die Metriken brauchen einen E2-Schalter. | im Plan erkannt, in den Definitionen nicht umgesetzt |
| Anteil nicht entscheidbar berücksichtigt? | Ja, als Pflichtausgabe neben Fehlalarmen und übersehenen Inkonsistenzen. | erfüllt |
| Weniger Fehlalarme nur durch weniger Entscheidungen? | Der Plan verlangt gemeinsame Berichterstattung. **Aber:** ohne Definition von „unbegründet“ (A.2) ist nicht entscheidbar, ob ein IDS-1-„nicht entscheidbar“ in E1 ein vermiedener Fehlalarm oder eine übersehene Inkonsistenz ist. Beides ist dieselbe Beobachtung. | Kernproblem; I-1 |
| Zeitfenster und Schwellen gerechtfertigt? | Fenster [−0,5; +1,5] s aus A3-Latenz (max. 0,80 s), +781-B-Blöcken (bis 1,1 s) und Drift (≤ 0,15 s je 15 min). Heutige D6-Sensitivität: Paarung invariant 0,45–0,75 s, bei 1,0 s ein zusätzliches Ziel; nicht zugeordnete Kandidaten ≥ 0,752 s entfernt. **Lücke:** Drift für 24-h-Baseline (B-LONG) beträgt rechnerisch ≈ 14 s; betrifft die Zuordnung „unerwarteter“ A3-Kandidaten in Baselines und die zeitliche Lage der Zustandsreihe relativ zu A1-Roots in Langzeitaufnahmen. | gerechtfertigt für Ereignisruns; Drift in Baselines zu behandeln (I-6) [V] |
| Kausaler Replay? | `paare_kausal` vorhanden; Plan schreibt eigene Variante mit `entscheidbar_ns`; Classifier-Eingaben sind OOF-Vorhersagen aus Modellen anderer Runs (zeitlich nicht kausal trainiert, aber ohne Sicht auf den Testrun) – zulässig, zu benennen. Zustandsreihe nur aus Daten ≤ t: Plan verlangt es; Implementierung offen. | konzeptionell erfüllt |
| Reichen Kontrollfälle? | Positiv: E2 (n = 20, synthetisch) und E1 (8–12 Entscheidungen bei gestörtem Pfad). Negativ: E0 (26 h, 143 Entscheidungen), E3 optional. Für die Schlussfolgerung „IDS-1 reduziert unbegründete Alarme“ tragen nur E1/E3; Fallstudie mit n = 2 Läufen. | ausreichend für Funktionsnachweis, nicht für quantitative Aussagen |

**Reale vs. synthetische Befunde:** Real nachweisbar sind nur Störungen des Pfads (E1, E3) und natürliche Sonderintervalle. Jede „erkannte Inkonsistenz“ bei funktionierendem Pfad ist synthetisch (E2). Der Text muss das so trennen; der Plan tut es.

### E.3 FF2.3 – Fehlerfortpflanzung

| Frage des Auftrags | Befund |
|---|---|
| A1-Fehler, die das IDS beeinflussen | Klassenverwechslung (close→shock 18, shock→close 4), 2-h-Berichte als Ereignis (18/18), Rückstellungen nicht unterdrückt (17), fälschlich unterdrückte Ziele (2), A1-Fehlen (0 Kandidaten-, aber 29 Klassifikations-/Nachverarbeitungsverluste); bei Auftretensabgleich wirken nur Fehlalarme und Fehlen, bei klassenbewusstem Abgleich auch Verwechslungen [V]. |
| A3-Fehler | `unknown` (82 in B+D, 79 davon Baselines), 2 Ziele ohne Kandidat, Follow-up-Regel (27 B), +781-B-Verschiebung; Referenz 2 unabhängig vorhanden [V]. |
| Getrennt messbar? | Ja: Zelle Oracle×IDS isoliert A3- und Regelfehler, Classifier×IDS addiert A1-Fehler; Fehlerzerlegung je Entscheidung ist im Plan definiert. |
| Unabhängige Referenzen beide Seiten? | A1: Zigbee-GT (Schlüssel); A3: Long-Poll-Klartext; beide nicht im Erkennungspfad [V]. |
| Oracle vs. Classifier fair? | Dieselben Runs, Zeitbasis, Zeitregeln; Entscheidungseinheit absichtlich verschieden. **Offen:** Was ist ein Oracle-Root (nur Ziele? auch Rückstellungen und induzierte Erschütterungen, die A1 als Roots sieht)? Ohne Festlegung sind A1-Fehlalarm und A1-Fehlen nicht abgrenzbar (I-2). |
| Nicht erkannte A1-Ereignisse? | Kategorie `A1-Fehlen` vorgesehen (GT-Ereignis ohne Alert): 29 von 197 bei LR [V]. |
| Ursachen eingrenzbar? | Ja, über die FF1-Fehlerzerlegung (Stufe, Zustand, Überlappung). |
| Zusätzliche Oracle-Kombinationen? | Sinnvoll und günstig: RF und D7 als weitere Classifier-Eingaben (Vorhersagen vorhanden; D7 nie close → extremer Fall). Ein „A3-Oracle“ (Referenz 2 statt A3-Kandidaten) würde A3-Beobachtungsfehler von Regelfehlern trennen; Aufwand gering, Nutzen für FF2.3 hoch. |

### E.4 Gesamtbeurteilung des IDS-Konzepts (neun Fragen des Auftrags)

1. **Passt das IDS zum Forschungsanspruch?** Zur Thesis-FF2 ja, sofern FF2 als Störungs-/Inkonsistenzerkennung ohne Angriffsnachweis gelesen wird (Einleitung sagt das ausdrücklich). Die Thesis-Teilfragen FF2.1–2.3 und die Planfassung in Abschnitt 2 des IDS-Plans sind inhaltlich deckungsgleich, aber nicht wortgleich; die Thesis-Fassung ist breiter („Funk- und lokale IP-Beobachtung“). Herkunft der Thesis-Fassung ist nicht dokumentiert (H-7).
2. **Zuverlässig wiederverwendbar:** `dedup/meldungen.csv` (A1-Alerts, OOF), `a3/alerts.csv`/`kandidaten_roh.csv`, `regeln_fusion.paare/paare_kausal`, Zeitregeln aus `fusion_a1a3.py`, Zigbee-GT, Long-Poll-Referenz, Sonderintervall-Logik aus `analyse_kern.py` als Vorlage, `capture_pilot.sh` P-CLIENT-B [V]. `fusion_a1a3/roots.csv` ist bereits die Classifier-Zelle von IDS-0 (strict ≈ IDS-0 mit Klassen).
3. **Wissenschaftlich notwendig:** Entscheider IDS-0/IDS-1, Zustandsmodul (8444, 443, Counter), kausaler Replay, E1-Aufnahmen, E2-Schalter, Fehlerzerlegung, Oracle-Zelle. 
4. **Nur technische Zusätze:** Client-Härtung ist **kein** reiner Zusatz (s. I-5), HAWatcher-60-s-Baseline, Live-Betrieb, Conformance-Formalisierung, A2-Ereignisarm.
5. **Fehlende Experimente:** E1 (zwingend), E3 (stark empfohlen), Sniffer-Stopp (empfohlen), E2 auch auf E1-Läufen (zwingend für die Frage „verliert IDS-1 etwas“).
6. **Unbelegte Annahmen:** Client stirbt bei Transportfehler (`set -e`, Inferenz) [P]; Controller liefert nach Blockade nicht nach [U]; Egress-Capture vor/nach qdisc [U]; Pi-Konfiguration (iptables, dnsmasq) seit September unverändert [U]; Firmware der Zentrale seit 26.08. unverändert [U]; die Signaturen des Normalbetriebs (31,31-s-Zyklus) gelten auch nach Client-Härtung [U].
7. **Methodische Risiken:** leerer E0-Kontrast; undefinierter „unbegründeter Alarm“; Client-Härtung verändert die A3-Signatur zwischen E0 (alter Client) und E1 (neuer Client); Drift in Langzeitbaselines; n = 2 Läufe je Störung; Oracle-Root-Definition; Verwechslung von Funktionskontrolle (E2) und Erkennungsleistung.
8. **Mit dem Design mögliche Aussagen:** „Auf 26 h Normalbetrieb und 18 Ereignisruns erzeugt der Abgleich x Alarme je Stunde, davon y durch A1-Fehlalarme“; „Bei Client-Stopp alarmiert IDS-0 in a von b Fällen, IDS-1 stuft c als nicht entscheidbar ein, nach Ablauf der Indikatorlatenz d“; „Synthetisch entfernte Zustellungen werden von beiden in e von 20 Fällen gemeldet“; „Classifier-Fehler ändern f Entscheidungen, davon g durch Fehlalarme, h durch Fehlen, i durch Klassenverwechslung“; „Uplink-Blockade und Client-Stopp sind an A3 unterscheidbar, Blockade und Upstream-Ausfall nicht“. Nicht möglich: Angriffserkennung, Erkennungsrate realer Inkonsistenzen, Übertragbarkeit.
9. **Minimaler belastbarer Umfang:** IDS-0 und IDS-1 (Auftreten), Oracle und LR-Classifier, E0 + E1 (≥ 2 Läufe) + E2 (auf E0- und E1-Läufen) + E3 (1 Lauf), Fehlerzerlegung, Indikator-Fehlauslösung auf E0, Beobachtbarkeitsmatrix mit natürlichen Fällen. Klassenbewusst nur als Zusatz. Alles als Fallstudie mit Spannen je Run.

**Aufwand:** Die 36 h des Plans decken S1–S7 knapp; nicht enthalten sind die Pflichtentscheidungen (I), die Metrik-Umstellung (E2-Schalter, Alarmdefinition), E3 und der Sniffer-Stopp (≈ 4 h), ein Vorlauf-Test am Pi (Ist-Stand, `iptables -S`, `tc`, tshark-Version; ≈ 2 h), Drift-Behandlung für Baselines (≈ 2 h) und der Kapiteltext in Thesis-Qualität (S7 mit 5 h ist zu knapp; ≈ 10 h). Realistisch **44–52 h**. Wenn das Budget bindend ist: E3 und RF/D7 streichen, nicht E1, E2-auf-E1 oder die Fehlerzerlegung.

---

## F. Konkreter Ergänzungsplan für FF1

| Nr | Maßnahme | FF | Problem, das behoben wird | Daten | Implementierung | Aufwand | Konsequenz bei Verzicht | Einstufung |
|---|---|---|---|---|---|---|---|---|
| F1 | Kapitel 5/5c auf die aktuelle Pipeline umschreiben: Methode (Problem A/B, R1/B1, A3/A2, Fusion), Ergebnisse aus `ff1_*.csv`, `dedup/`, `fusion_*`; Entdeckungs- und Bestätigungsphase trennen; Leakage-Block als Grenze | FF1 | Thesis beschreibt die Vorgänger-Pipeline; keine Ergebniszahl | vorhanden | keine (nur `zahlen.tex`-Makros neu erzeugen) | 12–16 h | FF1 ist im Text nicht beantwortet | **Zwingend** |
| F2 | Fehlerzerlegung je Stufe, Zustands-/Haltezeit-Stratifikation, Primärsignatur, Positionsvergleich, Sensitivität B1/D6, 5-s-Befund: in Tabellen übernehmen | FF1.1/1.2 | Kern der Teilfragen | `pipeline_output/evaluation/ff1/` | **erledigt 19.10.** | 3–4 h Text | – | **Zwingend** (Text) |
| F3 | Grenzen explizit: Candidate Recall definitorisch; drei Macro-F1; zwei Fehlalarmdefinitionen; D7 als Ablation; A1-Latenz Konstruktion; Wilson deskriptiv; Konfundierung Zustand/Haltezeit; Versuchsraster in `n_polls`/`erster_poll_s`; B1-Rand am Raster; Konfiguration↔Monat↔Firmware | FF1 | Überinterpretation | – | – | 3–4 h | Aussagen angreifbar | **Zwingend** |
| F4 | Holdout-Formulierung korrigieren (GEN 17.09. Archiv, COMBI bis 14.10. in Abnahme); Entwicklungssatz 43 konsistent (`make_thesis_numbers.py` E-COMBI ausschließen) | FF1 | widersprüchliche Angaben | – | kleine Skriptänderung | 1–2 h | Integritätsaussage falsch | **Zwingend** |
| F5 | Dokukorrektur Live 8 + 4; A2-Negativbefund als App-Indikator einordnen (nach H-6) | FF1.2 | Dokuwiderspruch; Literaturkonflikt | – | – | 1–2 h | geringer Schaden | Stark empfohlen |
| F6 | CLOSE-Normaltest (Haltezeit 90 s, 1 h) und/oder E-COMBI run02 (40 s, Vibration durch Bewegung) als Holdout mit eingefrorenen Modellen | FF1.1 | entkoppelt Zustand und Haltezeit | neue Aufnahme | `eval_combi.py`-Pfad | 2–4 h + 2–4 h | Kausalaussage bleibt offen (ist mit eingegrenzter FF1.1 zulässig) | Optional |
| F7 | 12-h-Leerlauf mit App (C/D) | FF1.1 | FP/h mit App unbekannt (0,74 h) | neue Aufnahme | vorhanden | 12 h + 2 h | FP/h gilt nur ohne App | Optional |
| F8 | LOCO-/Datums-Holdout, ZLeaks-/PINGPONG-Nachbau | FF1 | Generalisierung, Literatur-Baselines | – | Retraining / Nachbau | je 1–2 Tage | Fallstudienstatus bleibt (ist deklariert) | Optional, nicht empfohlen |

Keine Modelländerung, kein Retraining; alle zwingenden Posten sind Text und Korrekturen.

---

## G. Implementierungs- und Evaluationsplan für FF2

Voraussetzung: Abschnitt I entschieden, Rückfragen H-3/H-4 beantwortet oder bewusst offen gelassen.

| Nr | Aufgabe | Abhängigkeit | h | Überprüfbares Abschlusskriterium |
|---|---|---|---|---|
| G0 | Entscheidungen I-1 bis I-7 schriftlich im IDS-Plan (Abschn. 9) | – | 2 | jede Entscheidung mit Begründung und Datum |
| G1 | Pi-Ist-Stand dokumentieren (`iptables -S`, `-t nat -S`, `tc qdisc show`, tshark, Firmware der Zentrale per API); Client-Härtung **als Kopie** in `03_IDS/scripts/` (O5), 5-min-Probelauf; prüfen, ob die 31,31-s-Signatur erhalten bleibt | G0 | 4 | Protokoll in `03_IDS/docs/`; Blocksignatur des gehärteten Clients gleich der alten (Vergleich mit `baseline_analyse_uebersicht.md`) |
| G2 | `03_IDS/ids/eingaben.py`, `entscheider.py` (IDS-0, `paare_kausal_fenster`, `t_dec`), `synthetik.py` (E2-Schalter in den Metriken), `metriken.py` mit Alarmdefinition nach I-1 | G0 | 7 | Selbsttest: symmetrisches Fenster ≡ `regeln_fusion.paare_kausal`; IDS-0 Classifier auf E0 reproduziert `fusion_a1a3` strict-Paarung (189 Paare, 16 kein_a3); E2: 20/20 Alarme; Metriken unterscheiden E2-Referenz von Referenz 2 |
| G3 | `beobachtung.py`: Zustandsreihe je Zeitpunkt aus eth0-Feldern (8444-SYN, 443-Lebenszeichen, SYN ohne Antwort, Neuaufbau) und Zigbee-Security-Counter; Drift-Behandlung nach I-6 | G2 | 6 | reproduziert alle 8 Client-/Uplink-Sonderintervalle in B-LONG/B-B (Beginn ±1 Takt); Fehlauslösungen auf 26 h Baseline gezählt; Ereignisantworten lösen keinen Wechsel aus |
| G4 | IDS-1 im selben Treiber; Oracle-Zelle nach I-2; RF/D7 optional | G3 | 3 | E0 ohne Sonderintervalle: IDS-1 ≡ IDS-0; in Sonderintervallen „nicht entscheidbar“ |
| G5 | Aufnahmen: E1 ×2 (B, 10–15 min, 4–6 Ereignisse, P-CLIENT-B-Zeitlinie), E3 ×1 (Uplink 90 s, B), Sniffer-Stopp ×1 (60 s bei Ereignissen); GT-Pipeline (`run_pipeline.py --ab 2a`, Profil `zigbee_gt`) | G1 | 7 | Runs im `prepared`-Schema, `anchor_status` geprüft, Zeitlinien in `03_IDS/docs/`; Holdout-Protokoll ergänzt |
| G6 | E2 auch auf E1-Läufen (Entfernung während und außerhalb des Client-Stopps) | G2, G5 | 1 | Liste je Lauf mit Seed |
| G7 | Auswertung: vier Zellen × E0/E1/E2/E3; Fehlerzerlegung; Beobachtbarkeitsmatrix (kontrollierte + natürliche Fälle); Indikator-Fehlauslösung; Latenz; Spannen je Run | G4–G6 | 8 | CSV + MD in `03_IDS/output/`; Tests: Nenner vollständig, GEN/COMBI ausgeschlossen, Reproduzierbarkeit byteidentisch |
| G8 | Thesis-Kapitel FF2 (Methode, Ergebnisse, Grenzen); alten IDS-Abschnitt in Kap. 5 ersetzen | G7 | 10 | Text mit allen Grenzen aus E.4 |
| R | Reserve | – | 4 | – |

Summe 52 h (ohne E3 und Sniffer-Stopp 47 h; ohne RF/D7 unverändert, da optional). Kritischer Pfad: G0 → G1 → G5 (Pi muss funktionieren) parallel zu G2 → G3 → G4.

---

## H. Offene wissenschaftliche Rückfragen an die Literaturprüfung / ChatGPT

| ID | Technischer/empirischer Befund | Betroffene FF | Warum Literaturprüfung nötig ist | Konkrete Frage an ChatGPT | Belege |
|---|---|---|---|---|---|
| H-1 | Die Erkennbarkeit von Schließungen bei aktivem Erschütterungszustand hängt im Entwicklungssatz an der Überlappung mit der Poll-Kette des vorigen Ereignisses (5-s-Stufe 9/10, sonst 0/17); zwei Erschütterungen mit demselben Muster werden als window_close fehlklassifiziert. | FF1.1 | Betrifft die Lücke „Verarbeitungsschritte/Versuchsdesign als Fehlerquelle“ (G2/G3) und den Neuheitsanspruch der zustandsbedingten Unterdrückung. | Behandelt die Literatur zur Zigbee-/IoT-Ereignisinferenz (HoMonit, ZLeaks, IoTGaze, PacketLevelSignatures) Ereignisabstand bzw. überlappende Nachlaufmuster als Störgröße oder als Merkmal? Muss FF1.1 oder die Lückenformulierung um „Abhängigkeit vom Ereignisabstand“ ergänzt werden? | `ff1_haltezeit5*.csv`; `FF1_PRUEFUNG_ZUSATZ…` Abschn. 1/4 |
| H-2 | Der Primäraustausch ist für open/close/shock identisch (49/49/49); die Trennung entsteht nur aus Folgeframe und Poll-Timing. | FF1.1 | Die Literatur berichtet Richtungsambiguität (ZLeaks Tab. 6; HoMonit S. 13) für andere Geräte. | Ist eine vollständige Signaturgleichheit dreier Aktionen auf dem Primäraustausch in der Literatur dokumentiert, oder ist das ein neuer, Bosch-spezifischer Befund? Wie ist er gegen „mehrdeutiger Zustand“ bei ZLeaks abzugrenzen? | `ff1_primaersignatur.csv` |
| H-3 | FF2.2 braucht eine Definition von „unbegründeter Alarm“: Nichtzustellung bei tragfähigem Pfad vs. bei nicht tragfähigem Pfad (Client-Stopp). Nach der Planmetrik wäre jeder IDS-0-Alarm im Client-Stopp „richtig“. | FF2.2 | Die Standardregel „fehlend = Alarm“ (Jiang, Sadikin, Lara) und „fehlend = normal“ (CP-IoT) müssen daraufhin gelesen werden, wie die Autoren Alarme während Kanalausfällen zählen. | Wie bewerten die zitierten Arbeiten Alarme während eines Kanal-/Clientausfalls (Fehlalarm, True Positive, ausgeschlossen)? Gibt es eine etablierte Definition von „begründetem“ Alarm unter unvollständiger Beobachtung (van der Aa, Pegoraro: „potentially conforming“)? | IDS-Plan Abschn. 6; A.2 dieses Berichts |
| H-4 | Auf E0 sind IDS-0 und IDS-1 identisch; der Kontrast entsteht nur in kontrollierten Störläufen (n = 2–3). | FF2.2 | Ob eine Fallstudie mit so kleinem n als Beitrag zur Lücke L2.2 trägt, ist eine Frage des Forschungsstands. | Welche Fallzahlen und Störszenarien verwenden vergleichbare Arbeiten (HAWatcher, CP-IoT, IoTGaze) für Event-Loss-Szenarien? Reicht „ein Störtyp, 2–3 Läufe“ als empirischer Beitrag, oder ist L2.2 enger zu fassen? | A.1; `baseline_sonderintervalle.csv` |
| H-5 | Counter-Lücken am Kontaktsensor nur in 3 Ereignisruns; Sniffer-Verlust wird nicht erzeugt. FF2.1 in der Thesis nennt „Funk- und lokale IP-Beobachtung“. | FF2.1 | Ob der Funkteil von FF2.1 ohne kontrollierten Beobachtungsverlust haltbar ist, hängt davon ab, was die Literatur zu Sniffer-Verlust (Dash, Boranbay) als Mindestnachweis verlangt. | Genügt für den Funkteil von FF2.1 die passive Counter-Lücke mit natürlichen Fällen, oder verlangt die Lücke L2.5 einen kontrollierten Beobachtungsverlust? | `zigbee_counter_gaps.csv`; `FF2_MACHBARKEIT` C |
| H-6 | A2 erreicht trotz vollständiger Sicht nur Macro-F1 0,33–0,48; ereignisgekoppelter Cloud-Verkehr existiert nur mit verbundener App (79/79 vs. 0/118). | FF1.2 | Steht im Widerspruch zu Arbeiten mit starken Cloud-Signaturen (PINGPONG, BehavIoT, HomeSnitch); die Einordnung (Push vs. App-Abfrage, Bosch-spezifisch) braucht Literatur. | Berichten die Cloud-Signatur-Arbeiten Fälle, in denen Ereignisse ohne verbundene App nicht im Cloud-Verkehr erscheinen? Ist der A2-Negativbefund ein Gegenbeleg zur Literatur oder eine Geräteeigenschaft, die die Lücke G5/G6 präzisiert? | `ff1_positionen.csv`; `problem_b_a2.md` |
| H-7 | Die Thesis-Teilfragen FF2.1–2.3 (Working Tree) kommen in keinem Repo-Dokument vor; der IDS-Plan führt eine andere Fassung („vorläufig, nicht in der Thesis geändert“). | FF2 | Die verbindliche Fassung ist die Thesis; die Ableitung aus den Lücken muss für genau diese Fassung geprüft sein. | Wurden FF2.1–2.3 in der Thesis-Fassung aus den Lücken L2.2/L2.3/L2.5 abgeleitet und geprüft? Falls nicht: welche der beiden Fassungen ist literaturgestützt? | `01_einleitung.tex` Z. 228–248; IDS-Plan Abschn. 2 |

---

## I. Entscheidungen, die vor der Implementierung zu treffen sind

| Nr | Entscheidung | Warum vorher | Optionen (keine Empfehlung ohne H-3) |
|---|---|---|---|
| I-1 | **Alarmdefinition in E1/E3:** Ist ein Alarm bei Nichtzustellung wegen Client-Stopp „begründet“ (reale Nichtzustellung) oder „unbegründet“ (Pfad trägt nicht)? Folge für „übersehene Inkonsistenz“ bei IDS-1. | Bestimmt alle FF2.2-Kennzahlen; derzeit widersprüchlich zwischen Zielsetzung und Metrikdefinition | (a) zweistufige Referenz: Zustellbarkeit (Pfad tragfähig laut Zeitlinie) × Zustellung; Alarm begründet nur bei tragfähigem Pfad; (b) Plan-Definition beibehalten und FF2.2 als „Alarmverschiebung“ statt „Fehlalarmreduktion“ formulieren |
| I-2 | **Oracle-Roots:** nur Zielereignisse der vier Klassen, oder alle Zigbee-Statuswechsel (inkl. Rückstellungen, induzierte Erschütterungen), die A1 als Roots sähe? | Bestimmt Nenner von A1-Fehlen/A1-Fehlalarm | (a) Ziele + induzierte Erschütterungen mit A3Folge-Regel; (b) nur Ziele |
| I-3 | **A3 `unknown` im IDS:** Zustellung ja (Auftreten) oder eigener Zustand? | Entscheidungstabelle unvollständig | (a) Auftreten: unknown = Kandidat vorhanden; (b) wie Fusion: nicht entscheidbar |
| I-4 | **Haupt-Abgleich Auftreten oder klassenbewusst (O7)** | Bestimmt, ob FF2.3 die Khan-Hypothese prüft | Haupt Auftreten, Zusatz klassenbewusst (Plan), oder beide gleichrangig |
| I-5 | **Client-Härtung:** E0 wurde mit dem alten Client (kein Retry) gemessen; E1 mit gehärtetem Client. | Vergleichbarkeit der A3-Signatur und der Indikatoren zwischen E0 und E1 | (a) E1 mit altem Client (Client-Stopp = Prozessende, kein Neustart), (b) gehärteter Client + Nachweis gleicher Signatur in G1 |
| I-6 | **Drift in Langzeitbaselines** (≈ 14 s/24 h): Zuordnung in B-LONG/B-LONG-A korrigieren (Driftvarianten V1–V3 aus `analyse_drift_sensitivitaet.py`) oder nur Ereignisruns und kurze Baselines für Zuordnungen nutzen, Langzeit nur für Fehlalarme ohne Zuordnung? | Beeinflusst FP/h und „unerwartete A3-Ereignisse“ | – |
| I-7 | **E2-Umfang:** nur E0-Läufe (Plan) oder auch E1-Läufe (Entfernung während Störung) | Ohne E1-Variante ist „verliert IDS-1 etwas“ nicht prüfbar | E0 + E1 |
| I-8 | **E3 und Sniffer-Stopp durchführen?** | Budget | ja (empfohlen) / nein |
| I-9 | **FF2-Teilfragen:** Thesis-Fassung beibehalten oder Planfassung übernehmen (nach H-7) | Verbindlichkeit | – |
| I-10 | **Alter IDS-Abschnitt in Kap. 5** (Frame-Counter-Replay, unbekannte Geräte) streichen oder als verworfene Alternativen dokumentieren | Konsistenz der Thesis | – |

---

## J. Gesamturteil

**Können FF1 und FF2 mit vertretbarem Aufwand belastbar beantwortet werden?** FF1: ja, ohne weitere Experimente; der Aufwand ist Text (F1–F4, ≈ 20–26 h). FF2: ja als Fallstudie, wenn die Definitionsprobleme (I-1 bis I-3) vorher gelöst werden und E1 stattfindet; Aufwand 44–52 h. Ohne E1 ist FF2.2 nicht beantwortbar; ohne Klärung von I-1 ist sie auch mit E1 nicht interpretierbar.

**Zwingend noch erforderlich:** (1) I-1 bis I-3 entscheiden; (2) E1 mit mindestens zwei Läufen; (3) E2 auch auf E1-Läufen; (4) Metriken mit E2-Schalter und Alarmdefinition; (5) Oracle-Zelle; (6) Kapitel 5/5c für FF1 neu schreiben, alten IDS-Abschnitt ersetzen; (7) Leakage-, Konfundierungs- und Fallstudiengrenzen im Text.

**Aussagen der Einleitung / des Related Work, die durch Implementierungsbefunde fraglich werden:**
- FF1.1 nennt „Verarbeitungsschritte der Erkennung“ als Begrenzung; der Befund ist stärker: der **Versuchsplan selbst** (Haltezeitraster, Poll-Überlappung) erzeugt und begrenzt die Erkennbarkeit. Das ist eine Grenze der Studie, keine der Methode, und muss in Kap. 1/6 so stehen (H-1).
- Die Abgrenzung zu Arbeiten mit Cloud-Signaturen (Kap. 3) setzt voraus, dass der Cloud-Pfad ereignisgekoppelte Metadaten trägt; im Testbed gilt das nur mit App (H-6).
- Der Satz „die zwei zurückgehaltenen Aufnahmen wurden während der Entwicklung nicht verwendet“ (`03_Daten.tex`) ist in dieser Schärfe nicht haltbar (D.3-5).
- FF2 formuliert „Erkennung von Inkonsistenzen“; im Testbed sind reale Inkonsistenzen bei tragfähigem Pfad nicht erzeugbar (Machbarkeit B). Die Einleitung sagt bereits, dass kein Angriffsnachweis beabsichtigt ist; sie sollte zusätzlich sagen, dass die Erkennung realer Inkonsistenzen nur als Funktionskontrolle (synthetisch) geprüft wird.
- FF2.1 „Funk- und lokale IP-Beobachtung“: der Funkteil ist ohne kontrollierten Beobachtungsverlust nur über natürliche Counter-Lücken belegt (H-5).

**Priorisierte Schritte für eine methodisch saubere Arbeit:**
1. Entscheidungen I-1 bis I-10 treffen; H-3, H-4, H-7 an die Literaturprüfung geben (1 Tag inkl. Rücklauf).
2. FF1-Text (F1–F4) schreiben; die 12 CSV-Dateien sind die Quelle; keine neue Auswertung (3 Tage).
3. FF2: G0–G4 implementieren (2 Tage), parallel G1/G5 am Pi (1 Tag), G6–G7 auswerten (1 Tag), G8 Text (1,5 Tage).
4. Erst danach optionale Posten (E3 ist darin enthalten, RF/D7, CLOSE-Normaltest).

Nicht verifizierbar in dieser Umgebung: Zustand des Raspberry Pi und der Zentrale (Firmware, iptables, Client), Durchführbarkeit neuer Aufnahmen, Verhalten des Controllers bei Blockade. Diese Punkte entscheiden über G5 und sind vor G2 zu prüfen.
