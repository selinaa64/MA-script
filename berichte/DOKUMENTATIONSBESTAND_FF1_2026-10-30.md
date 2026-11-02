# Dokumentationsbestand FF1: Relevanz, Dopplungen, Konsolidierungsvorschlag (30.10.2026)

Geprüft: alle 17 Markdown-Dateien in `02_BL_events/docs/` (ohne `ids/`, `evt-old/`), die 10 Dateien in `berichte/` (ohne `historie/`, `literatur/`), dazu zur Einordnung die vier Pflegedokumente der Repo-Wurzel, `02_BL_events/README.md` und `02_BL_events/ff1_auswertung/README.md`. Jede Datei wurde gelesen (die beiden größten, `selina_notes_pipeline.md` und `feature_sets_…_v3.md`, in den relevanten Abschnitten), Querverweise zwischen Dateien, aus Code und aus Tests wurden per Suche erhoben. Nichts wurde verändert.

Drei Fragen werden beantwortet: (1) Welche Dateien braucht man, um den FF1-Code und die FF1-Auswertung zu verstehen? (2) Welche braucht man zum Schreiben der Thesis-Kapitel? (3) Was ist doppelt, was ist veraltet, was sollte zusammengeführt oder archiviert werden?

---

## 1. Kurzantwort

- **Es gibt drei Schichten, und jede hat ihre Berechtigung:** (a) vier lebende Pflegedokumente in der Wurzel plus zwei READMEs, (b) eingefrorene Beleg- und Freeze-Dokumente in `docs/`, die durch Datum, Prüfsummen und teilweise durch Tests gesichert sind, (c) datierte Prüfberichte in `berichte/` als Entscheidungshistorie.
- **Zum Verstehen des FF1-Codes genügen neun Dateien** (Abschnitt 3.1). Die übrigen sind Nachschlagewerke für Einzelfälle oder Historie.
- **Zum Schreiben der Thesis-Kapitel braucht man sieben Dateien** (Abschnitt 3.3); die Prüfberichte vom 19.10. liefern nur noch Formulierungen für Grenzen und Sprachregeln.
- **Zusammenführen sollte man wenig, archivieren einiges:** Die Freeze- und Belegdokumente dürfen nicht zusammengelegt werden (Tests lesen zwei davon, Prüfsummen und Daten sind ihr Zweck). Konsolidierungskandidaten sind der Arbeitsplan v3 (Planungsstand, drei unikale Abschnitte vorher übernehmen), die drei FF1-Berichte vom 19.10. (durch README und Pflegedokument überholt) und `selina_notes_pipeline.md` (persönliche Notizen, inhaltlich in `MASTERARBEIT_PIPELINE_VERSTEHEN.md` enthalten). Vier Abschnitte in den Analyse-Übersichten sind veraltet und sollten gekürzt oder gekennzeichnet werden.

---

## 2. Bestand je Datei

Spalten: Stand = Datum im Kopf bzw. letzte inhaltliche Änderung; Status = **Pflege** (wird fortgeschrieben), **Beleg** (eingefroren, Zahlen mit Prüfsummen), **Historie** (überholt, nur Nachvollziehbarkeit); Rolle: C = Code verstehen, A = Auswertung verstehen, T = Thesis schreiben (+ wichtig, o nützlich, – entbehrlich).

### 2.1 `02_BL_events/docs/`

| Datei | Umfang | Stand | Status | C | A | T | Inhalt und Urteil |
|---|---|---|---|---|---|---|---|
| `PIPELINE_KONSEQUENZEN_K1-K36.md` | 22 KB | 22.10. (aus Notizen Sept.) | Beleg | + | o | + | 36 Entwurfsregeln der Stufen 0–3d mit Befund und Umsetzung (Sortierung, Decimal-Zeit, Gültigkeitsfenster, Referenz-Join K26, Sperren K31, B-LONG-Dominanz K32). Einzige Stelle, an der die Begründung der Aufbereitungsentscheidungen steht. Kap. 5 ist daraus geschrieben. Behalten. |
| `baseline_analyse_uebersicht.md` | 25 KB | 02.10., Nachträge 27.10. | Pflege/Beleg | + | + | + | Baseline-Analyse Schritt für Schritt mit Zahlen (Takte, Blöcke, Hintergrundliste, KR, K1, F2) und §5 „Konsequenzen für Merkmale“. Grundlage für Kap. 6. **Veraltet:** §6 „Was das für das IDS bedeutet“ (Regelideen Replay, Check-in-Ausfall, die nie Teil von FF2 wurden) und §7 „Offene Punkte“ (Pending-Bit, Arbeitsplan v3, „nichts committet“). |
| `ereignis_analyse_uebersicht.md` | 23 KB | 02.10., Nachträge 27.10. | Pflege/Beleg | + | + | + | Ereignisanalyse: Ankertabelle, Primärsignatur, Episode, Folgeverkehr (A3-Paarung, Nutzlasttabelle, +781 B), Vergleich mit Baseline, §5 Konsequenzen für Merkmale. Grundlage für Kap. 6 und für die Herkunft von 52 B, D6, D1. **Veraltet:** §6 „Offene Punkte“ (D1/D2/D9 „noch nicht festgelegt“, seit 02.10. entschieden). |
| `clock_drift_qc.md` | 9 KB | 04.10. | Beleg | o | + | + | Drift −165 ppm, Messmethode, Sensitivität S1–S7 und Stufe 2 (max. Δ 0,022). Kompakt, vollständig, von 6 Codestellen referenziert. Behalten; ein Absatz für Kap. 5 und ein Satz für Kap. 7/8. |
| `feature_sets_event_classifier_ids_aktualisiert_v3.md` | 64 KB | 26.09., Nachträge bis 02.10. | Historie (Planungsstand) | o | – | o | Arbeitsplan Phasen 1–7 vor dem Freeze; Ergebnisse sind in die Freeze-Dokumente gewandert. **Drei Abschnitte sind nur hier vorhanden:** §2.2 Verbotene Merkmale mit Begründung, §2.5 Bekannte Einschränkungen (Tabelle Datum × Konfiguration je Klasse, Übertragbarkeit), §5.1 Merkmalsliste mit Beleg-Spalte je Merkmal und §5.2 Literaturbezug. Von 9 Codestellen in Docstrings referenziert. |
| `holdout_protokoll.md` | 13 KB | 04.–06.10., Nachtrag 22.10. | Beleg | o | + | + | Jede Berührung von GEN und COMBI (vier Vorfälle), Ablauf der Öffnungen mit Zeit, Commit, Manifest. Pflichtlektüre für den Abschnitt Evaluationsdesign (Formulierung „drei dokumentierte Berührungen ohne Einfluss“). Behalten, unverändert. |
| `problem_a_freeze.md` | 15 KB | 02.10. | Beleg | + | + | + | Freeze-Spezifikation Problem A: Festlegungen, 13 Merkmale, Ergebnisse, A2-Bereinigung, Robustheit, md5-Liste der eingefrorenen Dateien. Die einzige Stelle, an der die Wahl der Hauptvariante steht (nicht im Code). Behalten. |
| `problem_b_freeze.md` | 43 KB | 02.–06.10., Nachtrag 22.10. | Beleg | + | + | + | Das zentrale FF1-Dokument: Teil 1 A1 (Kandidat, R1, B1, Ergebnisse, Grenzen, Live-Tracker), Teile 2–5 Kurzfassungen von A3, A1+A3, A1+A2, A2, Gesamtübersicht Ü.1–Ü.4, Zusammenfassungen GEN und COMBI, Abschluss. Von 4 Codestellen referenziert. Behalten. |
| `problem_b_a3.md` | 13 KB | 05.10. | Beleg | o | + | o | Vollfassung A3: Referenzzuordnung ohne API (18/18), Generator, Tabelle je Falte, Follow-up-Übergänge, Fallanalyse der 3 verfehlten Ziele und 3 Fehlalarme, Latenz mit Driftvarianten. Nachschlagen für Einzelfälle und die A3-Tabelle. |
| `problem_b_a1a3.md` | 13 KB | 05.10. | Beleg | o | + | o | Vollfassung Fusion: Zuordnung, Kausalitäts-QC, Ergebnisse B/D/B+D, „wo die Fusion hilft und schadet“ mit Falltabelle (24 Fallmuster), Latenz. Die Falltabelle ist Thesis-Material für Kap. 7. |
| `problem_b_a2.md` | 24 KB | 05.10. | Beleg | o | + | o | Vollfassung A2 allein: G1/G2/G3, Historien-QC, Live-Kausalität, RegelA2-Konfusion, Fehlfälle. Thesis braucht daraus nur den Hauptbefund und die Grenzen (ein Absatz). |
| `problem_b_a1a2.md` | 12 KB | 05.10. | Beleg | o | o | o | Vollfassung Negativbefund A1+A2: Merkmal ist Konfigurationsanzeige, 0 korrigierte Fehler, 2 verschlechterte. Thesis: ein Absatz. |
| `problem_b_gen.md` | 40 KB | 05.10., Anhang Plan | Beleg, **testgesichert** | o | + | + | Holdout-Auswertung mit Prüfsummen, Ergebnistabelle mit Wilson, Fallanalyse der 4 A1-Fehler, A3-Grenzfall 1787 B / +0,523 s, „keine nachträgliche Auswahl“; Anhang A = Vorab-Plan E1–E8. `test_holdout_gen_eingefroren` liest diese Datei. Nicht verändern. |
| `problem_b_combi.md` | 23 KB | 06.10., Anhang Plan | Beleg, **testgesichert** | o | + | + | Stresstest: 4/4 Schließen im aktiven Zustand als `shock` bei allen Modellen, A3 11/11, Zusatzanalysen 1–6; Anhang A = Plan C1–C7. `test_combi_eingefroren` liest diese Datei. Nicht verändern. |
| `problem_b_live_beobachtungen.md` | 4 KB | 02./04.10., Korrektur 25.10. | Beleg | – | o | o | Drei Live-Läufe (Funktion, Smoke, Stress 8 + 4 im Vibrationszustand), ausdrücklich keine Evaluation. Thesis: ein Absatz als Beobachtung. |
| `problem_b_live_pi_anleitung.md` | 20 KB | 02./04.10. | Anleitung (operativ) | – | – | – | Schritt-für-Schritt-Anleitung für den Pi (Einrichtung, Selbsttest, Smoke-Test, CLOSE-Tests, 12-h-Leerlauf). Kein Thesis-Inhalt; Kopf „an der Hardware noch nicht gelaufen“ ist überholt. |
| `selina_notes_pipeline.md` | 142 KB | Sept.–09.10., Dopplungsliste 09.10. | persönliche Notizen | o | – | o | Stufen 0–4a je Skript: Inputs, Code, Warum, Prüfungen, „Bezug zur Thesis“, „Ergänzung aus dem Audit 09.10.“; dazu Analyse-Notizen (U1, S3, Z2) und „Kapitel-4-Dopplungen“. Inhaltlich fast vollständig in `MASTERARBEIT_PIPELINE_VERSTEHEN.md` §4 B und `PIPELINE_KONSEQUENZEN` enthalten; Kap. 5 der Thesis ist daraus bereits geschrieben. Wert heute: Selinas eigene Lernspur und die Thesis-Hinweise je Schritt. |

### 2.2 `berichte/`

| Datei | Umfang | Stand | Status | C | A | T | Inhalt und Urteil |
|---|---|---|---|---|---|---|---|
| `FF1_AUDIT_2026-10-19.md` | 25 KB | 19.10. | Historie (Prüfbericht) | o | o | o | Ist-Stand FF1.1/FF1.2 je Aspekt mit Datei und Zahl, Kontrollauswertung Zustand × Haltezeit, fehlende Nachweise, Plan P0–P2, methodische Risiken D.1–D.10, Abschlussurteil. Auslöser der `ff1_auswertung/`. Heute überholt durch `ff1_auswertung/README.md` und `MASTERARBEIT_FF_NACHWEISE.md` §2; Abschnitt D (Risiken) ist in `METHODIK_AUDIT` §D.1 aufgegangen. Enthält eine abweichende Zahl (B1_previous_root 0,824 statt 0,818). |
| `FF1_P0_UMSETZUNG_2026-10-19.md` | 11 KB | 19.10. | Historie | – | o | o | Abschlussbericht der ersten fünf Nachauswertungsskripte („9 Tests“, heute 41), Kernzahlen, §4 „Wissenschaftliche Aussagen“, §5 Einschränkungen. §4 ist gut formuliert und steht sinngemäß in `FF_NACHWEISE` §2. |
| `FF1_PRUEFUNG_ZUSATZ_2026-10-19.md` | 15 KB | 19.10. | Historie | – | o | o | Prüfung Zustandsbeleg, Haltezeitzuordnung, Sensitivität B1/D6, 5-s-Stufe; gefundene Fehler und Korrekturen; §4 „Neue Erkenntnisse“. Dasselbe wie oben: überholt durch README, §4 für Formulierungen nützlich. |
| `METHODIK_AUDIT_FF1_FF2_2026-10-19.md` | 57 KB | 19.10. | Beleg (Entscheidungsgrundlage) | – | o | + | §D.1 Prüfliste „Methodische Validität FF1“ (Leakage Daten/Design, Aufteilung, Abhängigkeiten, Modellwahl, Referenz, Synchronisation, Vergleichbarkeit, Reproduzierbarkeit) ist die beste vorhandene Grenzen-Checkliste für Kap. 7 und Diskussion. §F Ergänzungsplan F1–F8 (F1–F4 zwingend: Text, Grenzen, Holdout-Formulierung, 43 Runs). Rest ist FF2-Konzeptaudit vor der Implementierung (historisch). |
| `GESAMTPRUEFUNG_FF1_FF2_2026-10-21.md` | 42 KB | 21.10. | Beleg (Entscheidungsgrundlage) | – | o | + | §1 Forschungsstand/Bedarf/Methode je FF; §2.3 Identität IDS0 ≡ strict-Residuum (FF1→FF2-Übergang); §3 Tabelle „systemspezifisch / Mechanismus / übertragbar / Hypothese / unbelegt“ je Thema; §5 Vorschläge (GEN/COMBI als Mechanismusbestätigung, Tautologie Candidate Recall); §6 Generalisierbarkeit A–E; §7/§8 Urteil und Prioritäten. Für Diskussion und Fazit die wichtigste Datei. |
| `FF2_FORSCHUNGSDESIGN_ENTSCHEIDUNG.md` | 35 KB | 19.10. | Historie | – | – | – | FF2-Design vor E7 (noch mit alten FF2-Formulierungen). Für FF1 irrelevant; von `DOKU_FF2.md` referenziert. |
| `FF2_KRITISCHE_GEGENPRUEFUNG_UND_FINALER_PLAN.md` | 42 KB | 19.10. | Historie | – | o | – | Gegenprüfung K1–K8; enthält nachgerechnete FF1-Zahlen (K2: 197 = 168 + 27 + 2; K6: 231/232; K7: 82 unknown; K8: die 2 „ohne Referenz“ sind Kontaktsensor-Berichte) und die Entdeckung des Abonnementverfalls. Für FF1 nur als Beleg der Nachrechnung. |
| `FF2_METHODISCHE_SCHLUSSPRUEFUNG.md` | 22 KB | 19./20.10. | Historie | – | – | – | FF2-Freigabe; FF1 nicht betroffen. |
| `BESTANDSAUFNAHME_FF1_PHASE1_2026-10-29.md` | 64 KB | 29./30.10. | Pflege (aktuell) | + | + | o | Rein lesend verifizierte Rekonstruktion (Kette, Status, Ausgaben↔Code, Risiken F.1–F.4, Vorschlag G). Ergänzt `MASTERARBEIT_PIPELINE_VERSTEHEN.md` um die Zuordnungsprüfung der Ausgaben und die Abweichungsliste. |
| `PRUEFUNG_KAP4_KAP5_2026-10-30.md` | 20 KB | 30.10. | Pflege (aktuell) | – | – | + | Befunde K4-1…K4-5, K5-1…K5-7 für die Thesis-Kapitel 4 und 5; E7-Stand. |

### 2.3 Zur Einordnung: Pflegedokumente und READMEs (nicht Gegenstand, aber Bezugspunkt)

`MASTERARBEIT_PIPELINE_VERSTEHEN.md` (Implementierung Schritt für Schritt, Konstantenliste 5.1, Ergebnisse 6, kritische Prüfung 8, Abweichungen 9), `MASTERARBEIT_FF_NACHWEISE.md` (Forschungsfragen, Kontext, Nachweismatrix §2, Kapitelzuordnung §8), `MA_STATUS.md`, `MASTERARBEIT_RESTPLAN.md`; `02_BL_events/README.md` (Ausführung, Grundsätze), `02_BL_events/ff1_auswertung/README.md` (jede Nachauswertung mit Definitionen, Nennern, Hashes; der gepflegte Nachfolger der drei FF1-Berichte).

---

## 3. Was wofür relevant ist

### 3.1 FF1-Code verstehen (Lesereihenfolge, neun Dateien)

1. `MASTERARBEIT_PIPELINE_VERSTEHEN.md` §1–§4 (A–D) mit geöffnetem Code: die Karte.
2. `02_BL_events/README.md`: Aufrufreihenfolge, Profile, Grundsätze (E-V-B, GEN, Referenz nie im Erkennungspfad).
3. `docs/PIPELINE_KONSEQUENZEN_K1-K36.md`: warum die Stufen 0–3d so gebaut sind.
4. `docs/baseline_analyse_uebersicht.md` §1–§5 und `docs/ereignis_analyse_uebersicht.md` §1–§5: woher 52 B, ±0,5 s, −0,5/+4,5 s, Blockpause, Nutzlasttabelle kommen.
5. `docs/problem_a_freeze.md`: Fenster, 13 Merkmale, Falten, Modelle, Hauptvariante.
6. `docs/problem_b_freeze.md` vollständig: Kandidat, R1, B1, A3, Fusion, A2, Übersicht, GEN/COMBI-Kurzfassung.
7. `docs/clock_drift_qc.md`: die zwei Uhren.
8. `02_BL_events/ff1_auswertung/README.md`: die Nachauswertungen und was sie neu rechnen.
9. `berichte/BESTANDSAUFNAHME_FF1_PHASE1_2026-10-29.md` §D und §F: Zuordnung Ausgaben ↔ Code und die offenen Risiken.

Nachschlagen bei Einzelfällen: `problem_b_a3.md`, `problem_b_a1a3.md` (Falltabelle), `problem_b_a2.md`, `problem_b_a1a2.md`, `problem_b_gen.md`, `problem_b_combi.md`, `holdout_protokoll.md`, `problem_b_live_beobachtungen.md`.

### 3.2 FF1-Auswertung verstehen

`problem_b_freeze.md` Ü.2 (alle Entwicklungsergebnisse auf einer Seite, mit dem Hinweis, welche Zeilen vergleichbar sind), `ff1_auswertung/README.md` (Stufen, Strata, Sensitivität, Frame-Drop, Verfahrensvalidierung, Bilanz, Kontrolle, Blockpause-Wirkung), `problem_b_gen.md` und `problem_b_combi.md` (Holdout mit Wilson und Fallanalyse), `holdout_protokoll.md` (Berührungen), `MASTERARBEIT_PIPELINE_VERSTEHEN.md` §6 (Ergebnisse mit Statuskennzeichnung E/U/T) und §8 (Leakage-Prüfung).

### 3.3 Thesis-Kapitel schreiben (sieben Dateien)

| Kapitel | Quelle für Inhalt | Quelle für Grenzen und Sprachregeln |
|---|---|---|
| Kap. 6 Analyse des Netzwerkverkehrs | `baseline_analyse_uebersicht.md` §1–§5, `ereignis_analyse_uebersicht.md` §1–§5, `PIPELINE_VERSTEHEN` §4 C; Zahlen aus `analysis_new/*` | `ereignis_analyse_uebersicht.md` §4 (Probleme), `BESTANDSAUFNAHME` F.1 Nr. 1, 6 (In-sample-Zirkel, Bezug aus allen Baselines) |
| Kap. 7 FF1 Methode | `problem_a_freeze.md` §3–§4, `problem_b_freeze.md` Teil 1–5, `problem_b_a1a3.md` §1 (Fusionsregeln), `PIPELINE_VERSTEHEN` §4 D (Pseudocode in `BESTANDSAUFNAHME` B.6) | `METHODIK_AUDIT` §D.1 Prüfliste; `problem_a_freeze.md` §1 (Design-Leakage eingeräumt) |
| Kap. 7 FF1 Evaluationsdesign | `problem_a_freeze.md` §3 (Falten), `problem_b_gen.md` Anhang A und `problem_b_combi.md` Anhang A (Vorab-Pläne), `holdout_protokoll.md` | `GESAMTPRUEFUNG` §5 Nr. 6–7 (Mechanismusbestätigung statt Leistung, Tautologie Candidate Recall) |
| Kap. 7 FF1 Ergebnisse | `problem_b_freeze.md` Ü.2, `ff1_auswertung/README.md`, `problem_b_gen.md` §3, `problem_b_combi.md` §3, `MASTERARBEIT_FF_NACHWEISE.md` §2 und §8 | `FF_NACHWEISE` §8.2/§8.3 (was Ergebnis, was explorativ), zwei Fehlalarmdefinitionen (`ff1_auswertung/README.md`) |
| Diskussion, Fazit | `GESAMTPRUEFUNG` §3 (fünf Spalten je Thema), §6 (A–E), §2.3 (Übergang zu FF2) | `GESAMTPRUEFUNG` §2.4, §7; `METHODIK_AUDIT` §J (Aussagen der Einleitung, die zu prüfen sind) |
| Kap. 4/5 Korrekturen | `PRUEFUNG_KAP4_KAP5_2026-10-30.md` | – |

Die drei FF1-Berichte vom 19.10. und die drei FF2-Berichte muss man zum Schreiben nicht mehr lesen; ihre Formulierungen zu „wissenschaftlichen Aussagen“ sind in `FF_NACHWEISE` §1b/§2 und in `GESAMTPRUEFUNG` §3 übernommen.

---

## 4. Dopplungen und veraltete Stellen

| Thema | Steht in | Bewertung |
|---|---|---|
| Stufen 0–3d (Zweck, Code, Parameter) | `PIPELINE_VERSTEHEN` §4 B · `selina_notes_pipeline.md` · `PIPELINE_KONSEQUENZEN` | dreifach, aber mit verschiedener Funktion (Rekonstruktion / Lernnotizen / Entwurfsregeln). `selina_notes` ist die einzige echte Dopplung ohne eigenen Zweck mehr, außer als persönliche Notiz. |
| Kurzfassungen A3, A1+A3, A1+A2, A2 | `problem_b_freeze.md` Teile 2–5 · `problem_b_a3/a1a3/a1a2/a2.md` | gewollt (Spezifikation vs. Vollfassung), jede Kurzfassung verweist auf die Vollfassung. Behalten. |
| GEN/COMBI-Ergebnisse | `problem_b_freeze.md` (Abschnitte GEN/COMBI) · `problem_b_gen.md` · `problem_b_combi.md` · `PIPELINE_VERSTEHEN` §6 | vierfach; die Einzeldokumente sind testgesichert, die Übersichten verweisen. Akzeptabel. |
| Ablauf der Öffnungen (Zeit, Commit, Manifest) | `holdout_protokoll.md` · `problem_b_gen.md` §1 · `problem_b_combi.md` §1 | dreifach, identische Angaben. Akzeptabel, weil Protokoll und Auswertung getrennte Zwecke haben. |
| Ergebnisse der Nachauswertung | `ff1_auswertung/README.md` · `PIPELINE_VERSTEHEN` D.13 und 5.1.8 · `FF1_P0`/`FF1_PRUEFUNG_ZUSATZ` · `FF_NACHWEISE` §2 | README ist die gepflegte Quelle; die Berichte sind Momentaufnahmen vom 19.10. („9 Tests“, „12 Dateien“). |
| Methodische Risiken FF1 | `FF1_AUDIT` §D · `METHODIK_AUDIT` §D.1 · `GESAMTPRUEFUNG` §3/§6 · `PIPELINE_VERSTEHEN` §8 · `BESTANDSAUFNAHME` §F · `FF_NACHWEISE` §1b | sechsfach, in aufsteigender Reife. Für die Thesis genügen `METHODIK_AUDIT` §D.1 (Checkliste) und `GESAMTPRUEFUNG` §3/§6 (Formulierungen); `BESTANDSAUFNAHME` §F ergänzt die Code-nahen Punkte (Imputation, Negativfenster, Zuordnung der Ausgaben). |
| Arbeitsplan vs. Ergebnis | `feature_sets_…_v3.md` · `problem_a_freeze.md`, Analyse-Übersichten | v3 ist der Plan; die Nachträge im Kopf verweisen bereits auf die Freeze-Dokumente. |
| **Veraltet:** `baseline_analyse_uebersicht.md` §6 (IDS-Regeln) und §7 (Offene Punkte) | – | §6 beschreibt verworfene Regelideen ohne Kennzeichnung; §7 nennt „Arbeitsplan v3 kennt U1 nicht“ und „nichts committet“. Kürzen oder als „Stand 02.10., überholt“ markieren. |
| **Veraltet:** `ereignis_analyse_uebersicht.md` §6 | – | „Merkmalsliste (D9) und Fenster (D1, D2) noch nicht festgelegt“ – seit 02.10. entschieden. |
| **Veraltet:** `problem_b_live_pi_anleitung.md` Kopf | – | „an der Hardware noch nicht gelaufen“; drei Läufe am 02./04.10. |
| **Veraltet:** `FF1_AUDIT` D.1 | – | B1_previous_root 0,824; eingefroren ist 0,818 (`problem_b_freeze.md` §3). |
| **Verwaiste Verweise im Code** (nur Docstrings) | `problem_b/eval_holdout.py:4, :827`, `eval_combi.py:4`, `train_final_holdout.py:7` → `docs/problem_b_gen_plan.md` / `problem_b_combi_plan.md`; `prepare/build_zigbee_ground_truth.py:10`, `build_eval_reference.py:26`, `helper_ground_truth.py:339, :585` → `notes_zigbee_ground_truth.md` / `notes_api_ground_truth.md` | Dateien existieren nicht mehr (als Anhang A in `problem_b_gen.md`/`problem_b_combi.md` bzw. in `PIPELINE_KONSEQUENZEN` aufgegangen). Kosmetische Docstring-Korrektur, nur auf Anweisung. |

Testabhängigkeiten, die eine Zusammenlegung verbieten: `tests/test_invarianten.py:1209` (`test_holdout_gen_eingefroren` liest `docs/problem_b_gen.md`), `:1448` (`test_combi_eingefroren` liest `docs/problem_b_combi.md`). Weitere Docstring-Verweise aus dem Code: 9 auf `feature_sets_…_v3.md`, 6 auf `clock_drift_qc.md`, 4 auf `problem_b_freeze.md`, 3 auf `baseline_analyse_uebersicht.md`, 2 auf `problem_a_freeze.md`, je 1 auf `problem_b_a3.md`, `holdout_protokoll.md`, `ereignis_analyse_uebersicht.md`, `problem_b_live_pi_anleitung.md`.

---

## 5. Konsolidierungsvorschlag

### 5.1 Nicht zusammenlegen (jede Datei hat ihre Berechtigung)

- **Freeze- und Belegdokumente** `problem_a_freeze.md`, `problem_b_freeze.md`, `problem_b_a2/a3/a1a2/a1a3.md`, `problem_b_gen.md`, `problem_b_combi.md`, `holdout_protokoll.md`, `clock_drift_qc.md`, `problem_b_live_beobachtungen.md`: ihr Wert ist, dass sie datiert, unverändert und mit Prüfsummen versehen sind; zwei werden von Tests gelesen; die Thesis kann sie als Protokoll der Vorab-Festlegung zitieren. Eine Zusammenlegung würde die Nachvollziehbarkeit „was wurde wann vor welchem Lauf festgelegt“ zerstören.
- **`PIPELINE_KONSEQUENZEN_K1-K36.md`**: einzige Herkunft der Aufbereitungsentscheidungen.
- **Die beiden Analyse-Übersichten**: Grundlage für Kap. 6; nur die veralteten Abschnitte §6/§7 (Baseline) und §6 (Ereignis) kürzen.
- **Die vier Pflegedokumente und die zwei READMEs**: die lebende Schicht; sie verweisen bereits auf alles andere.
- **`METHODIK_AUDIT` und `GESAMTPRUEFUNG`**: die beiden Prüfberichte, die für Diskussion und Grenzen weiter gebraucht werden.

### 5.2 Konsolidieren oder archivieren

| Datei | Vorschlag | Vorher zu sichern |
|---|---|---|
| `docs/feature_sets_event_classifier_ids_aktualisiert_v3.md` | nach `berichte/historie/` verschieben (Planungsstand 26.09., überholt) | §2.2 Verbotene Merkmale, §2.5 Tabelle Datum × Konfiguration und Übertragbarkeit, §5.1 Merkmalsliste mit Beleg-Spalte, §5.2 Literaturbezug → in `MASTERARBEIT_PIPELINE_VERSTEHEN.md` D.2 (Merkmalsherkunft) bzw. §8.2 (Konfundierung) übernehmen; die 9 Docstring-Verweise bleiben gültig, wenn der Pfad angepasst wird (nur auf Anweisung) |
| `berichte/FF1_AUDIT_2026-10-19.md`, `FF1_P0_UMSETZUNG_2026-10-19.md`, `FF1_PRUEFUNG_ZUSATZ_2026-10-19.md` | nach `berichte/historie/` (durch `ff1_auswertung/README.md`, `FF_NACHWEISE` §2 und `METHODIK_AUDIT` §D überholt) | nichts; `MA_STATUS.md` nennt sie nicht einzeln |
| `berichte/FF2_FORSCHUNGSDESIGN_ENTSCHEIDUNG.md`, `FF2_METHODISCHE_SCHLUSSPRUEFUNG.md` | nach `berichte/historie/` (FF2-Designgeschichte vor E7) | `DOKU_FF2.md` referenziert beide einmal; Pfad dort anpassen |
| `berichte/FF2_KRITISCHE_GEGENPRUEFUNG_UND_FINALER_PLAN.md` | behalten (Entdeckung des Abonnementverfalls, zweimal aus `DOKU_FF2.md` referenziert) | – |
| `docs/selina_notes_pipeline.md` | Entscheidung Selina: als persönliche Lernnotiz behalten und im Kopf als „keine Pflegedoku, Stand 09.10.“ kennzeichnen, oder nach `berichte/historie/` | die Zeilen „was in thesis anpassen“ und „Bezug zur Thesis“ je Schritt sowie der Abschnitt „Kapitel-4-Dopplungen (09.10.)“ sind Arbeitsnotizen für Kap. 5; prüfen, ob sie erledigt sind, dann entbehrlich |
| `docs/problem_b_live_pi_anleitung.md` | behalten, aber in den Kopf „drei Läufe 02./04.10. durchgeführt, siehe `problem_b_live_beobachtungen.md`“; alternativ nach `problem_b/` als operative README | – |
| `docs/baseline_analyse_uebersicht.md` §6, §7; `docs/ereignis_analyse_uebersicht.md` §6 | kürzen oder mit „Stand 02.10., überholt durch …“ kennzeichnen | – |

### 5.3 Ergebnis nach der Konsolidierung

`02_BL_events/docs/` hätte 15 Dateien in zwei klaren Gruppen: fünf Analyse-/Entwurfsdokumente (Konsequenzen, zwei Übersichten, Drift-QC, Live-Anleitung) und zehn Freeze-/Belegdokumente (Problem A, Problem B mit vier Vollfassungen, GEN, COMBI, Holdout-Protokoll, Live-Beobachtungen). `berichte/` hätte vier aktuelle Dateien (Methodik-Audit, Gesamtprüfung, Bestandsaufnahme, Kapitelprüfung) plus die FF2-Gegenprüfung; alles Ältere läge in `historie/`. Die Wurzel bleibt wie sie ist.

Nicht empfohlen: ein einziges großes FF1-Dokument. `MASTERARBEIT_PIPELINE_VERSTEHEN.md` ist dieses Dokument bereits (163 KB); die Freeze-Dokumente sind seine datierten Belege, nicht seine Konkurrenz.
