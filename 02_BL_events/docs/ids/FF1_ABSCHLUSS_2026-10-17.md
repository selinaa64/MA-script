# FF1 abschließend: ZCL-Validierung, Festlegung, Thesis-Übernahme, Restbedarf (17.10.2026)

## A. ZCL-IAS-Zone-Validierung

**Primärquelle.** Zigbee Alliance, *Zigbee Cluster Library Specification*, Document
07-5123, **Revision 8** (Chapter Document 14-0125), Date of release December 2019,
1214 PDF-Seiten (heruntergeladen von csa-iot.org, Datei `07-5123-08-Zigbee-Cluster-
Library-1.pdf`; die in der Vorlage genannte zigbeealliance.org-URL liefert nur eine
HTML-Weiterleitung). Kapitel 8 „Security and Safety“, Cluster 8.2 IAS Zone.
Angaben als „Spec-Seite (PDF-Seite)“.

### A.1 Normative Vorgaben (wörtlich bzw. sinngemäß mit Fundstelle)

| Vorgabe | Fundstelle | Text |
|---|---|---|
| Auslöser der Notification | **8.2.2.3.1.6 „When Generated“, S. 8-12 (PDF 534)** | „The Zone Status Change Notification command is generated when a change takes place in one or more bits of the ZoneStatus attribute.“ |
| Inhalt der Notification | 8.2.2.3.1.2, S. 8-12 (PDF 534) | „The Zone Status field SHALL be the current value of the ZoneStatus attribute.“ Die Nachricht trägt also den **absoluten** Status, nicht nur das geänderte Bit. |
| Delay-Feld | 8.2.2.3.1.5, S. 8-12 (PDF 534) | Zeit in Viertelsekunden „from the moment when a change takes place in one or more bits of the Zone Status attribute and the successful transmission“. |
| Bitbelegung | **Tab. 8-6, S. 8-5 (PDF 527)** | Bit 0 Alarm1, Bit 1 Alarm2 (1 = opened/alarmed, 0 = closed/not alarmed), Bit 2 Tamper, Bit 3 Battery, **Bit 4 Supervision Notify**, **Bit 5 Restore Notify**, Bit 6 Trouble, Bit 7 AC, Bit 8 Test, Bit 9 Battery Defect. |
| Bedeutung von Alarm1/Alarm2 je Zone Type | Tab. 8-5, S. 8-4 (PDF 526) | 0x0015 Contact switch: Alarm1 „1st portal Open-Close“, Alarm2 „2nd portal Open-Close“; 0x002d Vibration/Movement sensor: Alarm1 „Movement indication“, Alarm2 „Vibration“; 0x8000–0xfffe manufacturer specific. |
| Periodische Notifications | **8.2.2.1.1.3.1 Supervision Notify, S. 8-5 (PDF 527)** | „This bit indicates whether the Zone issues periodic Zone Status Change Notification commands … The notification interval is not configurable. It is manufacturer specific and is typically determined by local regulations (e.g. UL requires a minimum of 28 minutes).“ |
| Rückstell-Notification | 8.2.2.1.1.3.2 Restore Notify, S. 8-6 (PDF 528) | „whether or not a Zone Status Change Notification command will be sent to indicate that an alarm is no longer present … Zones [ohne Rückstellerkennung] must set the ‚Restore‘ bit to zero“. |
| Weitere Auslöser | 8.2.2.2.2 / 8.2.2.2.2.7, S. 8-9 bis 8-11 (PDF 531–533) | Beim Wechsel in Test-/Normalmodus SHALL eine Notification mit geändertem Test-Bit gesendet werden; Verhalten im Testmodus herstellerspezifisch. |
| Attributberichte | ZCL Kap. 2 (Configure/Report Attributes, S. 2-18 ff., PDF 70–77) | Der ZoneStatus kann zusätzlich als normaler Attributbericht (profilweit) gesendet werden; das ist ein eigener Mechanismus mit Berichtsintervallen, keine Zone Status Change Notification. |

**TI Z-Stack API** (SS IAS Zone Status Command Generated): bestätigt denselben
Wortlaut („when a change takes place in one or more bits of the ZoneStatus
attribute“) für `COMMAND_SS_IAS_ZONE_STATUS_CHANGE_NOTIFICATION = 0x00`; keine
weiteren Bedingungen.

### A.2 Antworten auf die Prüffragen

1. **Was schreibt die Spezifikation vor?** Die Notification wird bei Änderung
   mindestens eines Bits erzeugt (8.2.2.3.1.6). Sie trägt den vollständigen
   aktuellen ZoneStatus (8.2.2.3.1.2).
2. **Notwendig und/oder hinreichend?** Eine Bitänderung ist **hinreichend**
   (jede Änderung erzeugt eine Notification). Sie ist **nicht notwendig**: Die
   Spezifikation erlaubt ausdrücklich periodische Notifications ohne Änderung
   (Supervision Notify, 8.2.2.1.1.3.1) und schreibt Notifications beim Wechsel des
   Test-Bits vor (8.2.2.2.2). Außerdem kann der ZoneStatus als Attributbericht
   gesendet werden (Kap. 2).
3. **Weitere Benachrichtigungen?** Ja: Supervision (herstellerspezifisches
   Intervall, Beispiel UL ≥ 28 min), Restore (optional, über Bit 5 angekündigt),
   Testmodus, Attributberichte. Wiederholungen bei fehlender Bestätigung sind
   Sache der unteren Schichten (APS-Retries), nicht des Clusters.
4. **Welches Bit ist der Erschütterungszustand im Testbed?** Laut Ground-Truth-
   Builder und Notizen: **Bit 1 (Alarm2)** = VibrationSensor (1 = VIBRATION_DETECTED,
   0 = NO_VIBRATION), Bit 0 (Alarm1) = ShutterContact; Bits 4 und 5 sind beim
   Bosch-Sensor immer gesetzt, Statuswerte 0x0030–0x0033
   (`prepare/build_zigbee_ground_truth.py` Z. 10–24;
   `02_BL_events/docs/PIPELINE_KONSEQUENZEN_K1-K36.md` (ehemals `notes_zigbee_ground_truth.md`) Z. 32–40, 96). Die
   Zuordnung ist **empirisch über die entschlüsselten Bits und die parallelen
   API-Meldungen** belegt (Zone-Status-Werte gegen `api_events.csv`), nicht über das
   ZoneType-Attribut: `zbee_zcl_ias.zone.type` wird nicht extrahiert (FIELDS,
   Z. 116–125). Ob Bosch den Standardtyp 0x0015 mit umgedeutetem Alarm2 oder einen
   herstellerspezifischen Typ nutzt, ist offen (kleine optionale Prüfung, siehe D).
5. **Erklärt die Spezifikation den fehlenden zweiten 52-B-Frame vollständig?** Nein,
   nicht vollständig; auf **Meldungsebene vereinbar und durch die Zone-Status-Werte
   gestützt**: Beim Schließen ändert sich
   Bit 0 (1→0), Bit 1 bleibt 1; das erzeugt genau eine Notification mit dem Status
   0x0032 (geschlossen, Vibration aktiv). Eine zweite Notification für Bit 1 ist nach
   8.2.2.3.1.6 nicht vorgesehen, weil sich Bit 1 nicht ändert. **Nicht erklärt** wird
   durch die Spezifikation, *warum* Bit 1 beim Schließen gesetzt bleibt und die
   Rückstellung 32,2–32,5 s nach dem Schließen folgt (statt 30 s nach dem
   ursprünglichen Beginn): Das ist sensorinternes Verhalten (Verlängerung des
   Vibrationszustands durch die erneute Erschütterung). Ebenfalls nicht
   ausgeschlossen durch die Spezifikation: Ein Hersteller **dürfte** zusätzliche
   Notifications senden (Supervision, Attributbericht); der Bosch-Sensor tut es beim
   Schließen nicht (beobachtet: 26 von 27 Fällen ohne zweiten Frame).
6. **Standard vs. Bosch:**

| Aussage | Einordnung |
|---|---|
| Notification bei Bitänderung (hinreichend, nicht notwendig); voller Status in jeder Notification | normativ (8.2.2.3.1.6, 8.2.2.3.1.2) |
| Periodische Notifications ohne Änderung sind zulässig | normativ (8.2.2.1.1.3.1); Intervall herstellerspezifisch |
| 2-h-Supervisionsbericht (7201 s), identische Signatur wie Ereignismeldungen | **Bosch-Verhalten**, standardkonform (Supervision Notify gesetzt) |
| 51-B-Attributberichte ~alle 540 s | Bosch-Verhalten über den allgemeinen Berichtsmechanismus |
| Rückstellzeit ~30 s, Verlängerung bei erneuter Erschütterung | **Bosch-Verhalten**; Spezifikation definiert keine Haltezeit |
| Alarm2 = Erschütterung an einem Kontaktsensor | Bosch-Belegung; Standardtyp 0x0015 sieht Alarm2 als zweites Portal vor, 0x002d als Vibration |
| „Kein zweiter 52-B-Frame beim Schließen im Vibrationszustand“ | **Interpretation**: mit der normativen Regel vereinbar, bewirkt durch Bosch-Zustandsverhalten; über die Zone-Status-Werte gestützt, nicht durch den Standard erzwungen |
| „Classifier versagt deshalb“ | **Interpretation**, mit Haltezeit konfundiert (FF11-Validierung C.3) |

**Korrektur der bisherigen Erklärung:** Die frühere Formulierung „Spezifikationsfolge“
ist zu stark, wenn sie als „der Standard verbietet eine zweite Meldung“ gelesen wird.
Richtig ist: Der Standard **fordert** keine zweite Meldung ohne Bitänderung und
**erlaubt** periodische Meldungen; dass beim Schließen im Vibrationszustand keine
zweite Meldung kommt, ist standardkonformes, aber gerätespezifisches Verhalten.
Verallgemeinerbar ist damit nur: „Ein IAS-Zone-Sensor, der nur bei Bitänderung
meldet, erzeugt für einen bereits gesetzten Alarmzustand keine erneute Meldung“;
ob andere Sensoren den Zustand ebenso verlängern, ist offen.

---

## B. FF1-Entscheidung

**Ja, endgültig festlegen**, mit dem Wortlaut der Vorlage (zwei sprachliche
Kleinigkeiten übernommen, keine Umstrukturierung).

1. **Aus dem Forschungsstand begründbar?** Ja. FF1.1: Ambiguität, Zustandsbit,
   zustandsbedingte Signaturänderung und Fehlerursachen sind bekannt (HoMonit Tab. 2
   S. 8, S. 9, S. 11, S. 13; IoTGaze S. 6–7; ZLeaks Tab. 3/4 S. 13; ZPA S. 10), aber
   nirgends wird getrennt, welche Fehler aus begrenzter Ereignisinformation und
   welche aus der Verarbeitung entstehen, und Fehlalarme je Zeit gibt es nur am
   IP-Pfad (PINGPONG S. 11, Ahsan S. 10, BehavIoT S. 7). FF1.2: Hub-Sicht schwach
   (BehavIoT S. 7, ChatterHub Tab. 5), Funk-Integration als Future Work (BehavIoT
   S. 13), mehrere IP-Pfade derselben Kette verglichen (PINGPONG Tab. IV), Mehrkanal
   mit Fusion bekannt (IoTBystander); vom Sensor ausgehende Meldungen gleichzeitig an
   Funk und IP-Pfaden mit gemeinsamer Referenz fehlen.
2. **Bloße Evaluation bekannter Methoden?** FF1.1 wäre es, wenn sie nur
   „Zuverlässigkeit + Fehlalarme je Zeit“ fragte. Die Fassung fragt nach Grenzen
   durch mehrdeutige/ausbleibende Meldungen und Hintergrundverkehr **gegenüber** der
   Verarbeitung; das ist eine Aussage über die Informationsgrenze der Metadaten, mit
   dem ZCL-Mechanismus als normativer Stütze. Damit keine bloße Evaluation.
3. **Überschneidung?** Gering und erwünscht: FF1.1 erklärt den Hauptfehler des
   Funkpfads, FF1.2 zeigt, welcher Pfad ihn trägt und ob ein zweiter Pfad ihn
   behebt oder eigene Voraussetzungen mitbringt.
4. **Durch Gegenliteratur eingeschränkt?** Ja, und so formuliert: keine Neuheit für
   kontinuierliche Erkennung, Zustandsbit, Mehrkanal, Fusion; PINGPONG als
   Teilvorwegnahme des Pfadvergleichs; IoTSpy/Z-IoT ohne Gegenbeleg. Die Lücken
   gelten innerhalb der geprüften Sammlung.
5. **Grenzen der Metadaten empirisch prüfbar?** Ja, mit zwei Mitteln: (a) der
   entschlüsselten Referenz, die zeigt, ob ein Ereignis überhaupt eine Meldung
   erzeugt hat (ausbleibende Meldung) und ob zwei Ereignisse identische Frames
   erzeugen (Mehrdeutigkeit); (b) dem Vergleich derselben Entscheidung über
   verschiedene Verfahren und mit Referenzfenstern (verarbeitungsbedingt). Die
   Vorlage hat recht: „unaufhebbar“ darf nur mit (a) behauptet werden, nicht mit dem
   Versagen eines Modells.
6. **Endgültig festlegen?** Ja.

---

## C. Thesis-Änderung

**Datei:** `C:\Users\selin\OneDrive\masterarbeit\BA-latexNEW\BA-latexNEW\BA-latex\content\01_einleitung.tex`
(eingebunden über `thesis.tex` Z. 72). **Backup:** `content/01_einleitung.tex.bak_1710`.
Geändert wurde nur der FF1-Block in `\section{Forschungsfrage und
Teilforschungsfragen}` (vorher Z. 78–95, jetzt Z. 78–152): Kommentarblock
„Wissenschaftliche Herleitung FF1“ mit Paper-Seiten und ZCL-Fundstellen, neue
Hauptfrage FF1 („FF1 -- Ereignisrekonstruktion“), FF1.1 und FF1.2 im Wortlaut der
Vorlage, alte FF1.3 entfernt. FF2-Block und alle übrigen Inhalte unverändert.
Keine neuen `\cite`-Keys. `pdflatex -draftmode` auf `thesis.tex`: Exit 0, keine
Fehler. Nicht committet (Git zeigt `01_einleitung.tex` als modifiziert, wie schon
vor dieser Änderung).

Hinweis zur Konsistenz, nicht geändert (außerhalb des Auftrags): Der Abschnitt
„Zielsetzung der Arbeit“ (Z. 50–72) nennt noch den Regel/ML-Vergleich und die
Positionen als eigene Ziele; das passt weiterhin, weil beide Untersuchungsaspekte
bleiben. `06_diskussion.tex` und `07_zusammenfassung.tex` verweisen auf „die
Forschungsfrage“ ohne Nummern.

---

## D. Offene FF1-Arbeiten

Grundlage: die beiden Repository-Audits vom 17.10. (FF11-Validierung, Neubewertung
D) und die Freeze-Dokus; keine neue Auswertung ausgeführt.

**Bereits beantwortet (nur zu berichten):** A1-Strom Macro-F1 0,807 (B1_trigger),
Fehlalarme 0,465/h, extrapoliert 11,2/Tag aus 38,7 h Baseline (nur die untersuchten
Betriebsbedingungen und diese Pipeline, keine unabhängige 24-h-Messung), Latenz 4,6 s, Replay 0 Abweichungen;
Klassifikationsstufe B = Problem A (close 0,612/0,63); 2-h-Berichte 18/18 als
Ereignis gemeldet; Rückstellungen 101/118 unterdrückt; 51-B-Attributberichte sind
keine Kandidaten (52-B-Regel) und erzeugen daher keine Fehlalarme; A3 0,975, Fusion
strikt 0,987/0 FP, Rückfall 0,953; A2 ohne App 0/118, mit App 0,33–0,45; GEN, COMBI,
Live-Stress; Mechanismus 26/27 vs. 21/21 über Zone-Status-Bits.

| FF | Fehlender Nachweis / Auswertung | Warum notwendig? | Konkrete Maßnahme | Aufwand | Priorität |
|---|---|---|---|---|---|
| FF1.1 | Fehlerzerlegung je Stufe (Kandidat / Klassifikation / Nachverarbeitung) als eine Tabelle je Verfahren | Kern von FF1.1; Bausteine liegen getrennt in `klassifikation/`, `dedup/`, `kandidaten_*.csv` | Join-Skript über vorhandene CSV; Ausgabe nach `pipeline_output/evaluation/` | 4–6 h (±2) | **zwingend** |
| FF1.1 | Signalbedingt vs. verarbeitungsbedingt: Anteil der CLOSE-Fehler mit „keine zweite Meldung laut GT“ (Bit 1 unverändert) gegenüber Fehlern trotz vorhandener Meldung; OOF-stratifiziert nach Vibrationszustand (Problem A und B), Wilson-Intervalle nur deskriptiv plus Run-basierte Streuung (Ereignisse eines Runs nicht unabhängig); keine Kausalaussage, Zustand und Haltezeit konfundiert | Ohne dies bleibt „unaufhebbar“ unbelegt; die 26/27-Zählung ist in-sample und ohne Datei | Join `vorhersagen.csv` + `windows.csv` + `zigbee_events.csv` (Bit 1) + `events.csv`; GEN/COMBI ausschließen; Haltezeit als zweites Stratum mitführen (konfundiert) | 5–8 h (±2) | **zwingend** |
| FF1.1 | Mehrdeutigkeit empirisch: identische Framefolgen für open/close/shock in der GT quantifizieren (nicht nur Konfusion) | Belegt Mehrdeutigkeit im untersuchten Merkmalsraum unabhängig vom Modell (keine grundsätzliche Informationsgrenze) | Zählung identischer Längen-/Richtungsfolgen je Klasse aus `merkmale_roh.csv`/Frames | 3–4 h | **zwingend** |
| FF1.1 | Periodik als Störquelle: 2-h-Berichte und 51-B-Berichte je Stunde, Anteil an Fehlalarmen, Einordnung als Supervision/Attributbericht (ZCL) | Teil der Frage „Hintergrundverkehr“ | Auswertung aus Baselines (vorhanden), Text mit ZCL-Fundstellen | 2–3 h | **zwingend** |
| FF1.1 | Regel vs. ML sauber einordnen: D7 als Ablation (nie `close`), keine Literatur-Baseline | Vermeidet falsche „Regel-vs-ML“-Aussage | Text; Tabelle D7/LR/RF je Stufe | 1 h | zwingend |
| FF1.1 | Reproduzierbare Ausgaben für 0,833 und die Zustandszählung; Dokukorrektur Live 8 + 4; Candidate-Recall-Definition im Text | Nachvollziehbarkeit | kleines Skript + Doku | 1–2 h | zwingend |
| FF1.2 | Positionsvergleich auf gemeinsamen Ereignissen: je Zeilengruppe (D: A1/A2/A3 auf 39 Zielen; B: A1/A3 auf 78; C+D: A1/A2 auf 79) mit Wilson (deskriptiv) und Run-basierter Streuung; Beobachtervoraussetzung als Spalte (Schlüssel, App an/aus, Client an/aus) | Kern von FF1.2; bisher nur verstreut, D nirgends nebeneinander | Neuauswertung aus `problem_b_freeze.md`-Tabellen und CSV; eine Tabelle | 3–5 h | **zwingend** |
| FF1.2 | Konfundierung Konfiguration ↔ Monat ↔ Firmware (26.08.) als Grenze; Indizien App vs. Datum (A/B 0 Kopplung in beiden Monaten, C/D 81–89 %) | Vorlage verlangt, Unterschiede nicht automatisch als Positionswirkung zu deuten | Text + Übersichtstabelle Runs/Datum/Firmware | 2–3 h | **zwingend** |
| FF1.2 | Fusion: Gewinn (16 korrigierte Klassen, strikt 0 FP) und Grenzen (D6 ±0,5 s aus 225/228 Ankern, teils Drift; Rückfall erbt A1-Fehler; A1+A2 Negativbefund = App-Indikator) berichten | „behebt oder erbt“ ist Teil der Frage | Text, vorhandene Zahlen | 1–2 h | zwingend |
| beide | Leakage (Design/Auswahl, B1-Grenzen, D7-Blätter, 16/30 gleiche Tage) und Nicht-Vergleichbarkeit Problem A/B als Grenzen | Pflicht | Text | 2–3 h | zwingend |
| FF1.1 | 12-h-Leerlauf Live (geplant, nicht aufgenommen) | FP/h mit App (C/D) nur 0,74 h; Live-FP/h fehlt | Aufnahme nach `vorgehensplan` | 12 h Aufnahme + 2 h | optional |
| FF1.1 | CLOSE-Normaltest (`close_normal.csv`) | Gegenprobe ohne Vibrationszustand live | 1 h Aufnahme + 1 h | optional |
| FF1.1 | E-COMBI run02 (40 s, Vibration durch Bewegung) + Öffnen im Vibrationszustand | Entkoppelt Zustand und Haltezeit; nur für Kausalaussage nötig | Aufnahme + Holdout mit eingefrorenen Modellen; berührt Freeze | 1–2 h + 2–4 h | optional |
| FF1.1 | ZoneType-Attribut des Bosch-Sensors (0x0015 vs. herstellerspezifisch) | Einordnung der Alarm2-Belegung | tshark-Feld `zbee_zcl_ias.zone.type` auf Enrollment/Read-Frames, nur GT-Seite | 1–2 h | optional |
| FF1.1 | ZLeaks-Regeln (Tab. 1 S. 8) als Literatur-Baseline | fairer Regel-ML-Vergleich | Nachbau auf A1-Frames | 1–2 Tage | optional |
| FF1.2 | PINGPONG-Signaturen auf dem Cloud-Pfad | Literatur-Baseline für A2 | Nachbau | 1–2 Tage | optional |
| FF1.2 | LOCO / Datums-Holdout; Live-Anbindung A3/Fusion | Generalisierung | Retraining bzw. Live-Code; Freeze | je 1–2 Tage | optional, nicht empfohlen |

**Aufwandsprüfung.** Zwingende Posten: 23–37 h, also **3–4,5 Arbeitstage** (±1 Tag).
Die bisherige Schätzung von 2–3 Tagen war zu knapp, weil die Mehrdeutigkeits-
Quantifizierung, die Periodik-Auswertung und die Fusionsgrenzen hinzukommen. Alle
zwingenden Posten sind Neuauswertungen vorhandener Daten und Text; keine neuen
Modelle, keine Aufnahmen.

---

## E. Abschluss

Teil 1 ist inhaltlich abgeschlossen: Die ZCL-Primärquelle stützt den Mechanismus
auf Meldungsebene (Notification bei Bitänderung, 8.2.2.3.1.6; periodische
Meldungen zulässig, 8.2.2.1.1.3.1) und grenzt ihn ab (Rückstellzeit, Verlängerung,
Alarm2-Belegung sind Bosch-Verhalten). FF1, FF1.1 und FF1.2 sind aus dem
Forschungsstand begründet, mit Gegenbelegen formuliert und in
`01_einleitung.tex` verankert; die Kompilierung ist fehlerfrei. Der verbleibende
Bedarf sind Neuauswertungen und Text im Umfang von 3–4,5 Arbeitstagen, keine
Grundsatzfragen. Der Übergang zur wissenschaftlichen Begründung von Teil 2 (IDS)
kann erfolgen; die dort benötigten Eingaben aus Teil 1 (Fehlerstruktur und FP/h der
A1-Rekonstruktion, Beobachtbarkeit je Position, Client-Voraussetzung) sind durch
FF1.1 und FF1.2 abgedeckt.
