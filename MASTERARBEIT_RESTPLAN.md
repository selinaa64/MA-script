# MASTERARBEIT_RESTPLAN – Thesis-Restarbeit, Korrekturlisten, E7-Rest, Nicht-mehr-tun (Stand 22.10.2026)

Zweck: Was bis zur Abgabe (23.11.2026) noch fehlt und in welcher Reihenfolge. Technisch ist FF1 eingefroren und vollständig ausgewertet; FF2 ist spezifiziert (v1), auf E0 ausgewertet, G1/G2 sind fertig, E7-Lauf 1 läuft (Client seit 21.10. 17:53:44, Aufnahme 22.10. ≈ 17:39). Die Implementierung ist in `MASTERARBEIT_PIPELINE_VERSTEHEN.md` erklärt, die Nachweise und die Kapitelzuordnung stehen in `MASTERARBEIT_FF_NACHWEISE.md` (Abschnitte 1b, 2–4, 7, 8). Keine Thesis-Datei wird ohne ausdrückliche Anweisung geändert.

---

## A. Ausgangslage

FF1 eingefroren und mit Holdout/Stresstest klein bestätigt (U, n = 10/11); offen nur der Thesis-Text. FF2: E0 Null-Ergebnis, G1/G2 abgeschlossen, E7 Lauf 1 in Aufnahme; FF2.1/FF2.2 erhalten Status U erst nach E7. Thesis: Einleitung, Stand der Forschung, Kap. 4/5 weitgehend fertig; Kap. 6 teilweise; Kap. 7/8 (heute `05_resultate.tex`, `05c_evaluation.tex`), Diskussion, Fazit sind Platzhalter oder beschreiben die Vorgängerpipeline.

---

## B. Ausstehende Thesis-Arbeit je Kapitel (Prioritäten)

| Prio | Kapitel (Datei) | Ist | Zu tun | Quelle im Repo |
|---|---|---|---|---|
| 1 | FF1 Methode + Evaluation (geplant Kap. 7; heute `05_resultate.tex`, `05c_evaluation.tex`) | Platzhalter, veraltet (40-s-Fenster, Segmentierung, XAI) | Neu schreiben: Fenster, Merkmale, Falten, Modelle; Kandidat, R1, B1; A2/A3; Fusion; Freeze/Holdout; Ergebnisse (Stufen, Positionen, Strata, Sensitivität, GEN/COMBI). FF1-Tabellen als `.tex` erzeugen | `MASTERARBEIT_PIPELINE_VERSTEHEN.md` 4 D, 5, 6; `MASTERARBEIT_FF_NACHWEISE.md` 2, 8; `docs/problem_a_freeze.md`, `problem_b_freeze.md`; `evaluation/ff1/*.csv` |
| 1 | FF2 Methode + Evaluation (geplant Kap. 8) | Platzhalter, veraltet (IDS-Regeln Replay/unbekannte Geräte, Angriffsszenarien, Klartext als Eingabe) | Neu: Schichten S/R, Indikatoren, Entscheider, Referenzmatrix, E0, G1/G2, E7-Protokoll; nach Lauf 1 Ergebnisse je Phase | `MASTERARBEIT_PIPELINE_VERSTEHEN.md` 4 E; `MASTERARBEIT_FF_NACHWEISE.md` 3, 7; `03_IDS/docs/DOKU_FF2.md`, `SPEZIFIKATION_v1.md`, `AUFNAHMEPLAN_E1_E7.md`; `03_IDS/output/thesis/*` |
| 2 | Charakterisierung des Verkehrs (geplant Kap. 6; heute `04_implementierung.tex`) | Baseline/Konfiguration ausgearbeitet, Sensorereignisse leer; „40-Sekunden-Beobachtungsfenster“ und `\NRunsEntwicklung` = 44 veraltet | Block/Takte/Leerlaufzyklus, Primärsignatur, Folgeverkehr, Episoden, Statusreport-Periodik, A2 nur mit App; eine Abbildung Leerlaufzyklus, Signaturtabelle | `docs/baseline_analyse_uebersicht.md` (§6 nicht übernehmen), `ereignis_analyse_uebersicht.md`, `ff1_primaersignatur.csv`, `03_IDS/output/phase2/` |
| 2 | Diskussion (`06_diskussion.tex`), Fazit (`07_zusammenfassung.tex`) | Platzhalter | Beantwortung je FF, Lücken G1–G10, Geltungsgrenzen (Design-Leakage, In-sample-Schwellen, Konfundierung, eine Installation, Beobachter = Empfänger, n klein, keine Angriffsaussage) | `MASTERARBEIT_FF_NACHWEISE.md` 1b, 4, 7; `berichte/GESAMTPRUEFUNG_FF1_FF2_2026-10-21.md` §3, §6 |
| 3 | Grundlagen (`02_grundlagen.tex`) | Long Polling, Frame Counter, ZCL/IAS, TLS, IDS, ML Platzhalter; Long-Polling-Kommentar „nie als Merkmal“ veraltet (A3 ist Beobachtungsposition) | kurze Abschnitte, nur was Methode/Ergebnisse brauchen; Erklärbarkeit nur, falls Logit-Zerlegung verwendet wird | Bosch Best Practice (24 h); `build_zigbee_ground_truth.py` (IAS-Bits); `02_BL_events/docs/ids/FF1_ABSCHLUSS_2026-10-17.md` A (ZCL-Beleg) |
| 3 | Daten/Aufbereitung (Kap. 4/5) | ausgearbeitet | Korrekturliste C abarbeiten | Abschnitt C |
| 3 | Einleitung, Stand der Forschung | ausgearbeitet | „Inkonsistenz“ → „ohne Zustellnachweis“ definieren; Aufbau-Absatz um Kap. 6 und Sicherheitsanalysen ergänzen; Positionierung (IoTBystander, Pietraszek/Bauer/Taleb); Bib-Korrekturen; Excel K1–K22 | `MASTERARBEIT_FF_NACHWEISE.md` 1b, 4; `berichte/literatur/*` |
| 4 | `04b_sicherheitsanalyse.tex` | ausgearbeitet (Join), Rest kurz | Entscheidung: Anhang, Auflösen in 4/6/8 oder eigenes Kapitel (verschiebt Nummerierung) | – |
| 4 | Anhang (`08_appendix.tex`) | LSTM-Altlast in `\iffalse` | entfernen; `zahlen.tex`-Altblock (76 Makros, unbenutzt) entfernen oder kennzeichnen | `make_thesis_numbers.py --alte-behalten` |

---

## C. Korrekturliste Thesis ↔ Implementierung (Status offen, bis die Stelle geändert ist)

FF2-relevante Stellen (aus dem ehemaligen `MASTERARBEIT_RESTPLAN.md` Abschnitt C (ehemals `THESIS_ABGLEICH_KAP45.md`), 20.10.2026, unverändert übernommen):

| Nr | Stelle | Aussage im Text | Befund | Vorschlag |
|---|---|---|---|---|
| 1 | `03_Daten.tex` Z. 133–142 | „Python-Bibliothek `boschshcpy`“ als Client | Laufender Client ist `02_BL_events/start_longpoll.sh` (curl, Zertifikat, ein `RE/subscribe`, `RE/longPoll` 30 s, kein Retry); Zertifikatsdateien heißen `oss_boschshcpy_client_*` (Registrierung vermutlich mit boschshcpy) | „Registrierung mit boschshcpy; Long-Poll-Client als Shell-Skript mit curl (ein Abonnement, 30-s-Anfragen, keine automatische Erneuerung)“ |
| 2 | `03_Daten.tex` Z. 133–142; `03b` Z. 1001–1056 | Client-Verhalten bei Fehlern, Abonnementdauer fehlen | Abonnement verfällt nach 24 h (Hersteller), Client erneuert nicht; B-LONG: Fehlerantworten −32001 ab 23,99 h, Indikatorzeit 89,9 s im Fenster (92,5 s ab erster Fehlerantwort), 74 Fehlerantworten im Fenster, 2 939 im 62 min längeren Log | Absatz zu Abonnementdauer und Client-Verhalten; B-LONG als Beobachtung |
| 3 | `03b` Z. 1038 | „keine Sensormeldung in Baselines mit Client“ | bestätigt; zusätzlich: 2-h-Statusreports des Kontaktsensors erzeugen keine Long-Poll-Meldung | Satz „Statusreports ohne Zustandswechsel werden nicht zugestellt“ |
| 4 | `03b` Z. 1011–1026 | Zeitstempel = Empfangszeit | bestätigt; Klartext-Empfang Median 0,107 s nach dem Funkframe, A3-Block beginnt ≈ 0,15 s vor dem Empfang | Zahlen übernehmbar |
| 5 | `03b` Z. 1051–1056 | API-Client erzeugt 8444-Verkehr | bestätigt; FF2 nutzt ihn als A3 | Verweis auf FF2 |
| 6 | `05_resultate.tex` Z. 262–322 | IDS-Regeln „Fehlendes Follow-up IP“, „Counter-Rücksprung als Replay“, „Ausbleiben erwarteter Meldungen“, „Unbekannte Geräte“; „Einbindung des Modells“, XAI | nur die erste entspricht IDS0; Rest nicht Teil von v1 und nicht prüfbar; Counter dient Lücken, nicht Rücksprüngen | durch Architektur/Regeln aus `DOKU_FF2.md` B/C ersetzen; verworfene Regeln nur als Abgrenzung |
| 7 | `05_resultate.tex` Z. 264 (Kommentar) | Betreiber sieht „Ereignisse der eigenen Schnittstelle im Klartext“ | widerspricht Einleitung und Spezifikation (Klartext nur Referenz) | streichen |
| 8 | `05c_evaluation.tex` Z. 184–207 | „Angriffs- und Anomalieszenarien“, „Laufzeit“ | FF2 untersucht Störungen, keine Angriffe; keine Laufzeitmessung | „Störungsszenarien“; Latenz = Indikator-/Entscheidungslatenz |
| 9 | `01_einleitung.tex` Z. 300–314 | Referenzen nur zur Evaluation | stimmt | – |
| 10 | `01_einleitung.tex` Z. 250–255 | „kontrolliert erzeugte Inkonsistenzen“; Begriff undefiniert | E2 nicht aufgenommen; E7 = legitime Nichtzustellung; Ausgang heißt „ohne Zustellnachweis“ | Definition aus Spezifikation §8; Formulierung anpassen |
| 11 | `03_Daten.tex` Z. 311–316 | B „isoliert den Client-Einfluss“ | bestätigt; FF2 nur B/D | Hinweis ergänzen |
| 12 | `04_implementierung.tex` Z. 47–51 | B-SESSION getrennt | in FF2 Teil der E0-Population (2 Runs, 0,5 h) | nennen |

Weitere Stellen (22.10.2026): `03_Daten.tex` „Holdout blieb während der gesamten Entwicklung unberücksichtigt“ → drei dokumentierte Berührungen (`02_BL_events/docs/holdout_protokoll.md`); `04_implementierung.tex` `\NRunsEntwicklung` = 44 (richtig 43) und „40-Sekunden-Beobachtungsfenster“; `02_grundlagen.tex` Long-Polling „nie als Merkmal“; `03b` Docstring-Zahlen 28/254/251 → 27/234/231; Testzahl 59; `03_Daten.tex` Aufnahmematrix ohne E7-Runs (`E-V-B`). FF1-bezogene Widersprüche (42 Punkte, 16.10.): `berichte/historie/repo-analyse.md` Abschnitt 6 und `berichte/METHODIK_AUDIT_FF1_FF2_2026-10-19.md` B.4. Literatur: Autorenname IoTBystander, 5 DOIs, 2 fehlende Bib-Schlüssel in Kap. 4, 12 unzitierte Einträge (`berichte/literatur/QUELLENPRUEFBERICHT_PHASE1_2026-10-19.md` 0.3); Excel-Korrekturen K1–K22 (`berichte/literatur/LITERATUR_PRUEFPROTOKOLL_2026-10-19.md` 0.2).

---

## D. E7-Rest (technisch)

1. Nach der Aufnahme am 22.10.: Checkliste `03_IDS/docs/AUFNAHMEPLAN_E1_E7.md` 2.7 (Dateien prüfen, kopieren, `run_pipeline.py --ab 0`, `--nur-pruefen`, `run_e7.py --nur-pruefen`, `run_e7.py`, `run_e0_ff23.py` wegen Eingabehashes, Tests, `g1_pfadbaseline.py`).
2. Lesen: `e7_phasen.csv`, `e7_hypothesen_pruefung.csv`, `e7_enthaltung.csv` (K-1), `e7_referenzbilanz.csv`, `e7_nachlieferung.csv`, `e7_indikator_latenz.csv`, `g1_e7_*.csv`. Abweichungen berichten, keine Schwelle anpassen.
3. Dokumentieren: `DOKU_FF2.md` E.8 (neu), `MASTERARBEIT_FF_NACHWEISE.md` 3/7 (Status U für FF2.1/FF2.2), `MA_STATUS.md`.
4. Lauf 2 nur nach ausdrücklicher Freigabe; E1 zurückgestellt (Stopp/Neustart-Phase in E7 wird mit ausgewertet, ersetzt E1 nicht); E2/E4 verworfen.
5. Commit der untracked Dateien nur auf Anweisung.

---

## E. Entscheidungen, die nur Selina treffen kann

- Umgang mit den Vorgängerabschnitten in `05_resultate.tex`/`05c_evaluation.tex` und dem LSTM-Anhang (entfernen oder „Vorarbeit“).
- Platz von `04b_sicherheitsanalyse.tex` (Anhang / auflösen / eigenes Kapitel).
- E7 Lauf 2 (Datum); E1 ja/nein.
- Excel-Korrekturen K1–K22; Bib-Korrekturen.
- Commit-Zeitpunkt.

---

## F. Nicht mehr tun

Kein neuer ML-Classifier; keine neuen Sensoren/Plattformen; keine allgemeine Fusion; keine zusätzliche Forschungsfrage; kein künstliches Angriffsszenario; keine Änderung eingefrorener Regeln, Schwellen oder der Nutzlasttabelle auf Basis von E7 (nur als v2 mit neuer Spezifikation); keine Aussagen über kryptographische oder Controller-Integrität; E4 (Sniffer-Stopp) nur, falls FF2.1 mit natürlichen Lücken nicht auswertbar bleibt; GEN/COMBI nie erneut rechnen; V2 (Klassenkonsistenz) nur als Nebenprodukt von G2. Sinnvolle, aber nicht beauftragte Zusatzauswertungen stehen in `MASTERARBEIT_PIPELINE_VERSTEHEN.md` 8.10.
