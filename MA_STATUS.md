# MA_STATUS – Projektübersicht (Stand 21.10.2026)

**Arbeitsstand.** FF1 (Ereignisrekonstruktion) ist implementiert, eingefroren (Tag `event-classifier-abgeschlossen`, 06.10.) und mit Nachauswertungen vollständig ausgewertet (`02_BL_events/ff1_auswertung/`, 12 CSV, 14 Tests). FF2 (Konsistenzprüfung) ist spezifiziert (v1, 19.10.), die Offline-Auswertung E0/FF2.3 ist implementiert und läuft (`03_IDS/`, 6 Tests); die Störläufe E1/E7 sind geplant und warten auf Freigabe. Thesis: Einleitung und Stand der Forschung aktuell; Kapitel zu Daten/Aufbereitung weitgehend ausgearbeitet; Entwicklung/Evaluation beschreiben noch die Vorgänger-Pipeline.

**Letzter abgeschlossener Schritt (21.10., abends).** Arbeitspakete 1–3 der Freigabe „Minimaler technischer Abschluss FF2“: E7-Readiness implementiert (`03_IDS/ids/e7.py`, `scripts/run_e7.py`, `scripts/pi/*`, `tests/test_e7.py`, `docs/e7_hypothesen.csv`; R3 Option A über `utils/configs.E7_BEDINGUNGEN`; Zigbee-Referenz für E7; Zusatzkennzahl `enthaltung_bei_nichtzustellung`), Hypothesen eingefroren (`AUFNAHMEPLAN_E1_E7.md` Abschn. 2), Simulation mit Kopie eines Entwicklungsruns bestanden und rückstandsfrei entfernt; alle Tests grün (59/59, 14/14, 6/6, 6/6). E7-Aufnahme wartet auf ausdrückliche Freigabe (Go/No-Go-Bericht in der Session vom 21.10.).

**Davor (21.10.).** Bestandsaufnahme nach dem ChatGPT-Literaturbericht (`FF2_Kritische_Literaturpruefung_und_Minimalplan_2026-10-21.md`): drei zusammenhängende Dokumente `MASTERARBEIT_PIPELINE_VERSTEHEN.md` (Repository, FF1/FF2-Ketten, Skripttabellen, zwei durchverfolgte Beispiele), `MASTERARBEIT_FF_NACHWEISE.md` (Nachweismatrix je FF, Literaturpositionierung, Thesis-Status; ersetzt die gelöschte `THESIS_NACHWEISMATRIX.md`) und `MASTERARBEIT_RESTPLAN.md` (Thesis-Restarbeit, E1/E7-Readiness R1–R12, G1/G2-Plan). Alle Tests grün (58/58, 14/14, 6/6). Nichts implementiert, keine Aufnahme gestartet.

**Davor (20.10.).** Phase 2 begonnen: fünf Dokumentationshinweise geprüft und die Analysen 1 (Statusreports ohne Wechsel) und 2 (+781-B-Verschmelzung) dokumentiert (`03_IDS/docs/PHASE2_ANALYSEN.md`).

**Wichtigste neue Befunde.**
- IDS0 = IDS1 in allen 804 E0-Entscheidungen; alle 14 Classifier-Alarme sind derselbe periodische Statusreport (alle 7 201,3 s nach 2 h ohne Zustandswechsel, Zähler startet bei jedem Report neu); passiv nur rückblickend trennbar (Rückstellspur: 66/67 echte Erschütterungen vs. 0/20 Berichte).
- +781-B-Nutzlasten entstehen genau bei Zyklusphase ≈ 1,04 s (28/28), nicht durch den Abonnementbeginn.
- Fehlerschleifen-Indikator löst bei Zustellbursts falsch aus (E-W-B run01, 21,3 s); keine Entscheidung betroffen; Regel unverändert, als Grenze dokumentiert.
- Abonnementverfall nach 24 h (Hersteller-Best-Practice; B-LONG 23,99 h, Fehler −32001): belegt ist der **Fehlerzustand**; die Nichtzustellung von Sensormeldungen ist bis E7 Hypothese.
- 5-s-Schließungen werden nur durch die Poll-Kette des Öffnens erkannt; B1-Fenster an der unteren Grenze kritisch (Rückstellung ≥ 29,9999 s vs. 28-s-Stufe ≤ 29,97 s).
- Thesis-Kapitel 4 nennt `boschshcpy` als Client; der Long-Poll-Client ist ein curl-Skript ohne Erneuerung.

**Offene methodische Probleme.** E0 ist Entwicklungsdatensatz der Indikatoren und der A3-Nutzlasttabelle (In-sample); reale Nichtzustellung bisher nur erwartet (E7); Design-Leakage in FF1 (Variante/Modell nach OOF gewählt); Konfundierung Zustand/Haltezeit und Konfiguration/Monat; Beobachter = Empfänger am lokalen Pfad; Fallzahlen (2–3 Läufe je Störung).

**Nächste drei Aufgaben (priorisiert, Details in `MASTERARBEIT_RESTPLAN.md` F).**
1. E7-Aufnahme nach Freigabe: `pi_iststand.sh`, `e7_start_client.sh 1`, nach 23 h 45 min `capture_e7.sh 1`; zweiter Lauf am Folgetag; danach Stufen 0–3, `run_e7.py`, E0-Manifest aktualisieren.
2. Während E7 läuft: G2 als kompakte Populations- und Ausschlussbilanz auf E0 (A1-Frame, Kandidat, Root, Alert getrennt); G1 vorbereiten.
3. (erledigt 21.10.) E1/E7-Readiness: Entscheidungen R3 (Ausschlusslisten der FF1-Prüfkette für neue Bedingungen) und K-1 (Bewertung der IDS1-Enthaltung bei bestätigter Nichtzustellung: `referenz.kategorie` zählt sie als `enthaltung_korrekt`, Aufnahmeplan H7-c erwartet „übersehen durch Enthaltung“); `run_e1e7.py` über `eval_holdout.werte_aus`; Pi-Ist-Stand; dann E7 (2 Läufe) und E1 (2–3 Läufe).
3. Thesis Kapitel 5/5c neu aufsetzen (Methode und Ergebnisse FF1 vollständig, FF2 E0); FF1-Tabellen als `.tex`.

**Erforderliche Entscheidungen (Selina).** Freigabe E1/E7 (Datum, Läufe, alter Client ohne Härtung); E4 ja/nein; Phase-2-Reihenfolge; Excel-Korrekturen K1–K22 (Literatur); Umgang mit den Vorgängerabschnitten in `05_resultate.tex`/`05c_evaluation.tex`; Commit der untracked Dateien.

**Dokumente.** FF2: `03_IDS/docs/DOKU_FF2.md` (Einstieg), `SPEZIFIKATION_v1.md`, `FF2_EVALUATIONSPROTOKOLL.md`, `AUFNAHMEPLAN_E1_E7.md`, `FALLBEISPIELE.md`, `THESIS_ABGLEICH_KAP45.md`, Prüfberichte `FF2_*.md`, `METHODIK_AUDIT_FF1_FF2_2026-10-19.md`. FF1: `FF1_AUDIT…`, `FF1_P0_UMSETZUNG…`, `FF1_PRUEFUNG_ZUSATZ…`, `02_BL_events/ff1_auswertung/README.md`, `02_BL_events/docs/ids/repo-analyse.md`. Literatur: `QUELLENPRUEFBERICHT_PHASE1…`, `LUECKENMATRIX…`, `LITERATUR_PRUEFPROTOKOLL…`. Nachweise und Gesamtüberblick (21.10.): `MASTERARBEIT_PIPELINE_VERSTEHEN.md`, `MASTERARBEIT_FF_NACHWEISE.md`, `MASTERARBEIT_RESTPLAN.md`. Kritische Gesamtprüfung FF1/FF2 (21.10., Urteil GO MIT ANPASSUNGEN, wartet auf Freigabe): `GESAMTPRUEFUNG_FF1_FF2_2026-10-21.md`. Aufräumen 21.10.: 22 überholte Markdown-Dateien gelöscht (alte Nachweismatrix, Phase-2-Plan, N2-Vorlage, FF2-Scope/Lücken vom 17./18.10., Vorgehensplan A2/A3, Feature-Bewertung 16.09., 14 Dateien in `docs/evt-old/`); Git-Historie bewahrt sie.
