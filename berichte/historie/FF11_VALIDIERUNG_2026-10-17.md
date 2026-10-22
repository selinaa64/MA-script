# Kritische Validierung von FF1.1 (17.10.2026)

**Geprüfte Frage (Vorschlag):** *Inwiefern beeinflussen der vorherige Sensorzustand
und der zeitliche Ereigniskontext die metadatenbasierte Unterscheidbarkeit von
Öffnungs-, Schließ- und Erschütterungsereignissen eines Zigbee-Kontaktsensors?*

**Grundlage.** Vier Paper im Volltext am Original (ZLeaks, ZPA, IoTAthena,
ChatterHub), ergänzend HoMonit (Tab. 2 visuell geprüft), IoTGaze, Chen, Peek-a-Boo
(aus der geprüften Excel), Excel v3 (VGL C2/C5, classifier-detail, paper-FF),
Synthese v3; Repository `02_BL_events` nur lesend (Dokus, Capture-Skripte,
Ground-Truth-Builder, Ausgabedateien), tragende Zahlen an den Originaldateien
nachgeprüft. Kein Experiment ausgeführt, nichts verändert. Seitenangaben sind
PDF-Seiten. Kennzeichnung: [E] experimentell gezeigt, [A] Autorenaussage,
[eA] eigene Ableitung.

**Vorab zwei Korrekturen zur Vorlage.** (1) Die Datei
`FF1_TECHNISCHE_BESTANDSAUFNAHME.md` existiert nicht; gemeint ist
`MA-script/repo-analyse.md` (Titel „FF1 – Technische Bestandsaufnahme“); die
Synthese v3 verweist in Zeile 17 auf den alten Namen. (2) Mehrere Seitenangaben
der Vorlage sind verschoben (siehe A.4).

---

## A. Literaturprüfung

### A.1 Bereits erforscht (Kat. 1)

| Befund | Status | Beleg |
|---|---|---|
| Ereignisart (Kontakt, Bewegung, Wasser, Schalten) ist aus verschlüsselten Zigbee-Metadaten erkennbar | [E] | ZLeaks Tab. 1 S. 8, Tab. 3/4 S. 13; ZPA Tab. 9 S. 14; HoMonit Tab. 2 S. 8, Fig. 7 S. 9; IoTGaze S. 6; Chen Tab. S. 14 („Open&Close“ als eine Klasse) |
| **Zustandsrichtung open/close ist aus Metadaten allein nicht trennbar** (mehrere Geräte, Funk und IP) | [E] bei HoMonit und ZLeaks, [A] bei ZPA | HoMonit Tab. 2 S. 8: contact.open und contact.closed identisch „54↑“ (Multipurpose 2016) bzw. „54↑ 45↑“ (2015); ZLeaks ET = 1,5 = „indistinct“ (Tab. 2 S. 12) für SMT Multisensor (Tab. 3 S. 13) und Visonic (Tab. 4 S. 13); ZPA S. 10: Klasse II, Begründung „differ by only one byte“ aus dem Klartext, nicht gemessen; IoTGaze S. 6: Paare gleicher Länge; IoTAthena Fn. 2 S. 4 (Lock, IP) |
| **Vorheriger Zustand als Mittel zur Richtungsauflösung** ist bekannt: ein Zustandsbit je Gerät | [A], im System implementiert, nicht als Faktor evaluiert | HoMonit S. 9: „we use one bit to trace the current state of each device to differentiate these events“; IoTGaze S. 6: „we can use one variable to record the device's status“ |
| Zustand kann die Metadatensignatur desselben Kommandos verändern | [E], n = 2 Versuche, Aktor-Kommando über den Hub | HoMonit S. 13 Tab. 5: switch.on bei bereits eingeschaltetem Outlet erzeugt (50↓ 47↑) statt (50↓ 47↑ 47↓ 52↑); Deutung der Autoren: Hub verwirft das Duplikat |
| Zustand ohne Metadatenspur (Gegenbeispiel) | [E] | IoTAthena Fn. 2 S. 4: locking und unlocking „exhibit the same packet sequences and inter-packet time intervals“, obwohl 100 Trigger zwangsläufig zwischen beiden Zuständen wechseln (S. 6) |
| Zeitlicher Kontext in der Erkennung: Inter-Packet-Intervalle, Toleranz r, Hintergrund | [E] | IoTAthena S. 5–6 (Definition), S. 9–11 (r-Sensitivität, Fig. 6, Tab. II); ChatterHub S. 5–6 (CPD-Segmentierung), S. 11 (Überlappung als Fehlerquelle) |
| Erschütterungs- und Kontaktmeldung desselben Geräts haben getrennte Signaturen; „acceleration.inactive“ ist keine eigene Meldung | [E] (Fingerprint-Tabelle) | HoMonit Tab. 2 S. 8: acceleration.active „69↑ 65↑ 65↑ 65↑ …“, acceleration.inactive „Occur after event acceleration.active finishes“; Peek-a-Boo: ST-Multisensor nur acceleration active/inactive (Excel Zeile 7); ZPA Tab. 9 S. 14: Aqara-Vibrationssensor Shock/Drop/Tilt 93,77 % (eigenes Gerät) |

### A.2 Innerhalb der Sammlung plausibel offen (Kat. 2)

- **Sensorzustand und Ereignisabstand als kontrollierte Faktoren** der Trennbarkeit:
  keine der Arbeiten variiert den Vorzustand (Vibration aktiv/abgeklungen) oder
  den Abstand zum Vorereignis und berichtet die Trennbarkeit stratifiziert. ZLeaks
  löst Ereignisse „randomly“ aus und bewertet je Gerät-Ereignis-Paar einmal
  (S. 12); ZPA klassifiziert 5-s-Fenster je Zustand mit zufälliger 5-fold-CV
  (S. 9, 11); IoTAthena randomisiert Trigger-Abstände 3–60 s nur, um App-Freezes
  zu vermeiden (S. 6), ohne Auswertung als Faktor; ChatterHub erzeugt
  Sensorereignisse manuell ohne Zustandsplan (S. 4–5).
- **Kosten der Zustandsverfolgung**: HoMonit und IoTGaze setzen das Zustandsbit als
  gegeben voraus; wie oft es bei Paketverlust, Verzögerung oder unbeobachtetem
  Start falsch liegt, misst niemand (HoMonit S. 11 nennt Paketverlust nur
  qualitativ; S. 13 Double-Sending).
- **Zigbee-IAS-Zone-Verhalten** (Meldung nur bei Bitwechsel, Rückstellzeit) ist in
  der Sammlung nicht beschrieben; die ZCL-Spezifikation ist nicht geprüft. [eA]
  Der im Testbed beobachtete Mechanismus (keine neue Erschütterungsmeldung, wenn
  das Vibrationsbit schon gesetzt ist) ist mit der ZCL-Regel vereinbar, dass eine
  „Zone Status Change Notification“ bei Bitänderung erzeugt wird (ZCL Rev. 8,
  8.2.2.3.1.6, PDF 534; geprüft 17.10.2026). Der Standard fordert bei unverändertem
  Bit keine weitere Meldung, erlaubt aber periodische Notifications (8.2.2.1.1.3.1).
  Das Ausbleiben ist daher standardkonformes, empirisch beobachtetes Bosch-Verhalten,
  keine zwingende Spezifikationsfolge; Rückstellzeit und Verlängerung sind
  gerätespezifisch (Korrektur 17.10.2026, siehe FF1_ABSCHLUSS A).

### A.3 Gegenbelege und Einschränkungen für die vorgeschlagene FF1.1

1. „Der vorherige Zustand beeinflusst die Unterscheidbarkeit“ ist als Idee kein
   Beitrag: Zustandsverfolgung ist seit HoMonit (2018) und IoTGaze (2020) das
   Standardmittel gegen die Richtungsambiguität. Neu wäre nur die Messung, wie
   der Zustand die *Signatur* und die *Klassifikationsleistung* verändert.
2. HoMonit S. 13 zeigt bereits, dass ein Vorzustand die Signatur desselben
   Kommandos verändert (Double-Sending). Der Bosch-Befund ist ein zweites Beispiel
   derselben Klasse (Zustand unterdrückt eine Meldung), auf Sensorseite statt
   Hub-Seite.
3. ChatterHub ist für die Zigbee-Frage nur schwacher Beleg: Beobachtung am
   Router-Uplink (TLS), nicht am Funk (S. 2, 4, 9); Labels aus Hub-Logs mit
   ±5 s Toleranz (S. 5); Sensorereignisse manuell und seltener (S. 4–5). Die
   niedrigen F1-Werte (contact-open 0,469, contact-closed 0,428, Tab. 5 S. 10)
   haben laut S. 11 mehrere Ursachen (Überlappung, kurze Sequenzen,
   Signaturkonflikte zwischen Capabilities desselben Geräts), qualitativ
   festgestellt, kein kontrollierter Faktor.
4. Chen (Tab. S. 14) und ZLeaks fassen Open/Close bewusst zu einer Klasse
   zusammen; sie belegen die Ambiguität, nicht ihre Zustandsabhängigkeit.

### A.4 Korrekturen der angegebenen Fundstellen

| Vorlage | Prüfung |
|---|---|
| ZLeaks S. 7–8, 3.3 | richtig (S. 7–8); Burst/Periodik 3.3–3.4 auf S. 8–9 |
| ZLeaks S. 8 Tab. 1 „Open/close“ gemeinsam | richtig: „Door Sensor – Open/close – Zone Status (1)“ |
| ZLeaks S. 12–13 Tab. 2–4 | Tab. 2 (Score) S. 12, Tab. 3 und 4 S. 13; ET = 1,5 bei SMT Multisensor (Tab. 3) und Visonic (Tab. 4) bestätigt; „ET 1.5 = Indistinct … same commands“ Tab. 2 |
| ZLeaks: Vorzustände variiert? | nein; Ereignisse „randomly“ (S. 12), Score je Gerät-Ereignis-Paar „irrespective of the hub“ |
| ZPA S. 10, 7.2 | richtig; Klasse I/II/III S. 10; Begründung Klartext „one byte“ S. 10 (Aussage, nicht Messung) |
| ZPA S. 13–14 Tab. 8/9 | Tab. 8 S. 13, Tab. 9 S. 14; Klasse-II-Türsensoren haben nur das Label „Status change (on/off)“, Aqara-Türsensor steht fälschlich als „Click“ (95,24 %) |
| ZPA Tab. 9 „hohe Werte ≠ getrennte OPEN/CLOSE“ | richtig; mit nur einer Zustandsklasse je Klasse-II-Gerät ist die Aufgabe keine Richtungsunterscheidung |
| IoTAthena S. 3, III | richtig |
| IoTAthena S. 5–6, V-C, Tab. I, Fig. 3 | Fig. 3 S. 5; V-C S. 6; **Tab. I S. 7**; Fn. 2 (Lock untrennbar) **S. 4** |
| IoTAthena S. 6 Variation zeitlicher Abstände | richtig: [3 s, 60 s] zufällig, Zweck App-Stabilität, nicht als Faktor ausgewertet |
| IoTAthena S. 10, VII-B | VII-B S. 9–10; Hintergrundverkehr überlagert Lock-Signaturen bei großem r (S. 10) |
| IoTAthena Lock: Richtung oder Auslöseweg? | Auslösewege (App, WiFi, Bluetooth, Autolock; Fig. 3 S. 5, Tab. I S. 7); lock vs. unlock laut Fn. 2 identisch |
| ChatterHub S. 4 Tab. 2 | richtig (contact: open, close) |
| ChatterHub S. 6, 3.3 | richtig: contact und status „concurrently occur when a user opens a door“ |
| ChatterHub S. 10 Tab. 5 | richtig: contact-open max 0,469 (seq2seq), contact-closed max 0,428 (DeepTrafficNet) |
| ChatterHub S. 11, 4.4 | richtig; Ursachen qualitativ; Vorzustand kein Faktor |

---

## B. Bewertung der Forschungsfrage

**Begründung: teilweise.** Die Prämisse (Richtungsambiguität) ist gut belegt
(Kat. 1). Die Lücke „Zustand und Zeitkontext als Faktoren nicht untersucht“ ist in
der Sammlung real (Kat. 2), aber der Teil „Zustand beeinflusst Unterscheidbarkeit“
ist konzeptionell vorweggenommen (HoMonit, IoTGaze: Zustandsbit) und einmal
experimentell gezeigt (HoMonit Double-Sending). Die Vorlage behauptet implizit zwei
unabhängige Faktoren; die eigenen Daten enthalten effektiv nur einen (siehe C).

**Beitragstyp:** empirisch ergänzend und zu einem erheblichen Teil
testbedspezifisch. Methodisch neu ist nichts: Metadaten-Klassifikation, Fenster,
LR/RF und Zustandsverfolgung sind Stand der Technik. Empirisch neu ist (a) die
Quantifizierung, dass ein aktiver Vibrationszustand die Erschütterungsmeldung
beim Schließen unterdrückt und ein Classifier ohne Zustandsmerkmal dann
systematisch versagt, und (b) der mechanistische Nachweis über entschlüsselte
Zone-Status-Bits. [eA] Teil (a) ist mit der ZCL-Regel „Notification bei Bitänderung“ vereinbar
(8.2.2.3.1.6), aber nicht durch sie erzwungen; ob andere IAS-Zone-Sensoren den
Zustand ebenso verlängern, ist ohne Beleg nicht zu behaupten (Korrektur 17.10.2026).

**Passung zum Untersuchungsgegenstand:** nur teilweise. „Vorheriger
Sensorzustand“ ist in den Daten ausschließlich der Vibrationszustand; der
Kontaktzustand ist mit der Klasse identisch (vor Schließen immer offen).
„Zeitlicher Ereigniskontext“ ist in den Daten die Haltezeit, und sie ist mit dem
Vibrationszustand fast deterministisch gekoppelt. „Erschütterungsereignisse“ als
dritte Klasse kommen nur außerhalb jedes Vorzustands vor (E-S-Runs ≥ 60 s bei
geschlossenem Fenster). Die Frage ist damit breiter als die Experimentanlage.

---

## C. Implementierungsaudit

### C.1 Vollständig beantwortet

| Aspekt | Nachweis | Fundstelle |
|---|---|---|
| Mechanismus: der zweite 52-B-Frame beim Schließen ist der Funkframe der Statusänderung VIBRATION_DETECTED (Bit 1: 0→1); ist das Bit schon gesetzt, gibt es keinen Bitwechsel und keinen Frame | Ground Truth aus entschlüsseltem Verkehr, `zone_status` absolut je Frame | `prepare/build_zigbee_ground_truth.py` Z. 10–24, 231–255; `docs/ereignis_analyse_uebersicht.md` Z. 156–162 (Rückstellung 32,2–32,5 s nach Schließen, 26 Fälle; „keine neue Beginn-Meldung“) |
| Signaturänderung je Zustand im Entwicklungssatz | Schließen ≤ 34 s nach letzter Erschütterungsmeldung: 26 von 27 ohne zweiten Frame; Schließen ohne aktive Erschütterung: 21 von 21 mit zweitem Frame | `berichte/historie/repo-analyse.md` Z. 1073–1081 (eigene Zählung der Bestandsaufnahme, keine Ausgabedatei) |
| Klassifikationsleistung nach zweitem Frame (Problem A, OOF, LR pooled) | ohne zweiten Frame 26 → 9 close / 16 shock / 1 open; mit zweitem Frame 22 → 21 / 0 / 1 | `docs/problem_a_freeze.md` Z. 123–136; Konfusion `pipeline_output/evaluation/problem_a/ablation_kern+abstand/konfusion.csv` |
| Bestätigung außerhalb des Rasters | COMBI (B, Haltezeit 10 s, Vibration aktiv): CLOSE 0/4, alle shock; Vibration aktiv 0/4 vs. außerhalb 7/7; A3 und A1+A3 11/11. Live-Stresslauf: 8 Schließen + 4 Öffnen im Vibrationszustand 0/12, erste Öffnen 4/4. GEN: alle 4 Fehler ohne zweiten Frame, 6/6 mit zweitem Frame richtig | `docs/problem_b_combi.md` Z. 87–91, 115–120; `berichte/historie/repo-analyse.md` Z. 930; `docs/problem_b_gen.md` Z. 132–146 |
| Zahlen der Übersicht | Macro-F1 0,866 = Problem A, A1, LR pooled, OOF nach Run (`metriken_set.csv` Z. 15: 0,8664, Recall close 0,625). Problem B A1 B1_trigger 0,807, close 0,61 | `docs/problem_a_freeze.md` Z. 191; `docs/problem_b_freeze.md` Z. 98, 112 |

### C.2 Teilweise beantwortet

| Aspekt | Stand | Lücke |
|---|---|---|
| Zustandsstratifizierte Auswertung | nur **in-sample**: Trockenlauf `pipeline_output/holdout/combi_trockenlauf/zusatz_vibration.csv` (19 B-Runs, 78 Ziele): LR B0 5/12 aktiv vs. 65/66, LR B1_trigger 4/12, D7 0/12, RF 11/12; Modelle haben diese Runs gesehen (`problem_b/eval_holdout.py` Z. 1052) | keine OOF-Stratifikation über den Entwicklungssatz; alle 12 „aktiv“-Ziele sind Schließen, Gruppe „4,5–34 s“ deckungsgleich mit „Vibration aktiv“ |
| Zeitkontext als Merkmal | History-Ablation OOF: CLOSE-Recall 0,625 (K+A) → 0,8125 (K+H) → 1,00 (K+A+H), Macro-F1 0,891 / 0,933; verworfen als Kodierung des Versuchsrasters | `ablation_kern+history/metriken_set.csv` Z. 15; `problem_a_freeze.md` Z. 86–94. Der Gewinn ist real, aber nicht von der Rasterkodierung trennbar |
| Zustandsmerkmal D8 (Live-Zustand OPEN/CLOSE bzw. Vibration) | geplant, nicht implementiert; Rückblickmerkmale `dt_voriger_52_s` verworfen | `feature_sets_…_v3.md` Z. 494; `bestandsaufnahme_2026-10-15.md` Z. 168 |
| Macro-F1 0,833 (4 Klassen ohne idle) | nur Nachrechnung in `berichte/historie/repo-analyse.md` Z. 113, 820; in keiner Ausgabedatei; Verwechslungsgefahr mit Precision close 0,8333 | reproduzierbare Ausgabe fehlt |

### C.3 Nicht beantwortbar mit den vorhandenen Daten

1. **Zustand und Haltezeit sind konfundiert, nicht unabhängig variiert.**
   E-W-Runs: feste Folge O-C ×5, Haltezeiten je Run eine Permutation von
   {5, 15, 28, 40, 120} s, Pausen 90–150 s (`capture_event_final.sh` Z. 243–270,
   285–313). Da 45 von 49 Öffnen eine Erschütterung auslösen und diese nach
   ~30 s zurückgesetzt wird, gilt: Haltezeit < ~30 s ⇔ Vibration beim Schließen
   aktiv. Nur die 28-s-Haltezeit liegt an der Grenze. Die Frage „Zustand oder
   Abstand?“ ist mit diesen Daten nicht entscheidbar.
2. **Kontaktvorzustand** ist mit der Klasse identisch (vor Schließen immer offen,
   vor Öffnen immer zu); er ist kein variierbarer Faktor.
3. **Öffnen im Vibrationszustand** kommt im Entwicklungssatz nicht vor (nur Live
   0/4, keine Evaluation). **Erschütterung im Vibrationszustand oder bei offenem
   Fenster** kommt nirgends vor (E-S: ≥ 60 s Abstand, Fenster zu).
4. **Nicht alle fehlenden zweiten Frames sind zustandsbedingt:** 4 von 49 Öffnen
   und 2 Öffnen in GEN lösten keine Erschütterung aus (`problem_b_gen.md`
   Z. 142–146). Der Zustand ist hinreichend, nicht notwendig für das Fehlen.
5. **Kleine n je Bedingung:** je Konfiguration 9–19 Schließen; A/C/D explorativ
   (je Klasse ein Trainingsrun). Für eine Zustand-×-Haltezeit-Aussage je
   Konfiguration reicht das nicht.
6. **Geplante Kontraste fehlen:** E-COMBI run02 (Haltezeit 40 s, Vibration durch
   Bewegung aktiv) ist geplant und nicht aufgenommen (`capture_event_final.sh`
   Z. 447–466); genau dieser Lauf würde Zustand und Haltezeit entkoppeln.
   `close_normal.csv` (Haltezeit 90 s) nicht durchgeführt.

### C.4 Methodische Einschränkungen (mit Fundstelle)

- **Design- und Auswahl-Leakage:** Merkmalsliste, Fokusregel, Regelbaum am ganzen
  Entwicklungssatz entworfen (`problem_a_freeze.md` Z. 47–50); Kern+Abstand und
  LR nach Sicht auf OOF gewählt, B1-Grenzen aus dem Entwicklungssatz
  (`berichte/historie/repo-analyse.md` 5.2, Z. 987–1017; `problem_b_freeze.md` Z. 58–59).
- **CV:** nach Run gruppiert, aber 16 von 30 Testruns haben einen Trainingsrun vom
  selben Tag; kein Validierungssatz (`berichte/historie/repo-analyse.md` Z. 975, 1024–1035).
- **Konfundierung Aufnahme ↔ Klasse** (jeder Run ein Ereignistyp) und
  **Konfiguration ↔ Monat** (`berichte/historie/repo-analyse.md` Z. 976, 1086–1087).
- **Scheinkorrelation Zustand ↔ Fehlklassifikation:** Die Kette „aktiver Zustand →
  kein Bitwechsel → kein zweiter Frame“ ist auf Meldungsebene mechanistisch
  belegt. Die Kette „kein zweiter Frame → Fehlklassifikation“ ist nur Deutung
  (`problem_b_combi.md` Z. 122–128) und mit der kurzen Haltezeit konfundiert.
  Nachgewiesen ist nur eine Korrelation: Fenster ohne zweiten Frame werden
  häufiger shock (16/26 vs. 0/22); eine isolierte kausale Wirkung des
  Vibrationszustands auf den Classifier ist wegen der Konfundierung mit der
  Haltezeit nicht belegt. Ob der Classifier bei langer Haltezeit und
  aktivem Zustand ebenso versagt, ist offen (fehlender COMBI run02).
- **Dokufehler:** Live-Stresslauf „6 Schließen und 6 Öffnen“
  (`problem_b_live_beobachtungen.md` Z. 49–52) widerspricht Plan und
  `abgleich.csv` (8 + 4, `berichte/historie/repo-analyse.md` Z. 930).
- **Robustheit:** Seeds ändern pooled kaum (0,838–0,842), aber „nicht robust ist
  der CLOSE-Recall in den kleinen Sets“ (`problem_a_freeze.md` Z. 185–195,
  226–227); Drift −165 ppm, Effekt ≤ 0,022 (`docs/clock_drift_qc.md`).

---

## D. Fehlende Maßnahmen

| Fehlende Erkenntnis | Warum für FF1.1 notwendig? | Vorhandene Daten nutzbar? | Konkrete Maßnahme | Art | Aufwand | Wissenschaftlicher Nutzen | Zwingend? |
|---|---|---|---|---|---|---|---|
| OOF-Trennbarkeit je Vibrationszustand beim Schließen mit Konfidenzintervallen | Die 26/27-vs-21/21-Zählung und die in-sample-Stratifikation sind kein evaluationsfähiger Nachweis | ja: `ablation_kern+abstand/vorhersagen.csv` + `features/_windows/windows.csv` + `features/_roh/merkmale_roh.csv` + `eval_events.csv` + `zigbee_events.csv` (`zone_status` Bit 1); Problem B: `problem_b/klassifikation/vorhersagen.csv` + `kandidaten_gt.csv`; GEN/COMBI ausschließen | Join-Skript, Recall je Stratum (Zustand aktiv / abgeklungen; Haltezeit-Klasse; Konfiguration), Wilson-Intervalle (deskriptiv; Ereignisse desselben Runs sind nicht unabhängig, daher zusätzlich Run-basierte Streuung); ausdrücklich beide Strata nebeneinander, weil konfundiert | reine Neuauswertung, kleine Skriptanpassung | 4–8 h (±2 h) | hoch: macht den Kernbefund OOF und berichtbar | **ja**, bei jeder Fassung von FF1.1 |
| Mechanismus gegen die ZCL-Spezifikation einordnen (erledigt 17.10.2026: vereinbar, nicht erzwungen) | Entscheidet, welcher Teil normativ und welcher Bosch-Verhalten ist | nein (Literatur) | ZCL-Spezifikation IAS Zone (Zone Status Change Notification, Meldung bei Änderung) prüfen und zitieren; Bosch-Rückstellzeit 30 s als Gerätekonstante dokumentieren | Literatur | 2–3 h | hoch für die Einordnung (verallgemeinerbar ist nur die Regel, nicht das Geräteverhalten) | **ja** |
| Reproduzierbare Ausgabe für Macro-F1 0,833 und die 26/27-Zählung | Zahlen stehen nur in Dokus | ja | kleines Skript, Ausgabe nach `pipeline_output/evaluation/problem_a/` | kleine Skriptanpassung | 1–2 h | mittel (Nachvollziehbarkeit) | ja |
| Dokukorrektur Live 8 + 4 | Widerspruch in den Dokus | ja | `problem_b_live_beobachtungen.md` angleichen | Doku | 0,5 h | gering, aber Pflicht | ja |
| Zustand und Haltezeit entkoppeln (langer Abstand, Zustand trotzdem aktiv; Öffnen im Vibrationszustand) | Nur so ist „Zustand“ von „Abstand“ trennbar | nein | E-COMBI run02 (Haltezeit 40 s, Bewegung dazwischen) wie geplant aufnehmen, 4–5 Trials, plus 4 Trials Öffnen nach induzierter Erschütterung; Auswertung mit eingefrorenen Modellen über die bestehende COMBI-Maschinerie (`eval_combi.py`) | zusätzliche kontrollierte Aufnahme + Holdout-Auswertung | Aufnahme 1–2 h, Auswertung 2–4 h, Doku 1 h (±50 %) | hoch für die Zwei-Faktoren-Frage; berührt aber den Freeze „keine weitere Classifier-Entwicklung“: es ist Holdout-Bewertung, kein Training; Entscheidung bei Selina | **nur**, wenn FF1.1 zwei Faktoren beansprucht; nicht nötig für die eingegrenzte Fassung |
| Zustandsbewusstes Merkmal (D8) als Vergleich | Zeigt, ob das bekannte Mittel (Zustandsbit, HoMonit/IoTGaze) den Effekt beseitigt | teilweise (Merkmal fehlt) | nicht empfohlen: erneutes Training, Freeze-Verletzung; stattdessen im Grenzen-Kapitel als Implikation nennen | erneutes Modelltraining | 1–2 Tage | mittel; widerspricht dem Freeze | nein |
| Zustandsabhängigkeit von Öffnen und eigenständiger Erschütterung | Teil der Frage „Öffnungs-, Schließ- und Erschütterungsereignisse“ | nein | mit dem vorhandenen Testbed nur über neue Aufnahmen; Erschütterung im Vibrationszustand erzeugt definitionsgemäß keine Meldung | nicht sinnvoll beantwortbar | – | gering | nein → aus der Frage streichen |

---

## E. Abschließende Entscheidung

**Empfehlung: 2. FF1.1 eingrenzen.** Nicht beibehalten (zwei Faktoren sind nicht
trennbar, Zustandsverfolgung ist Kat. 1), nicht verwerfen (der Kernbefund ist
mechanistisch belegt, dreifach außerhalb des Rasters bestätigt und in der Literatur
nicht quantifiziert), nicht zusammenlegen (die Frage hat einen eigenen,
abgeschlossenen Nachweis und braucht keine neuen Modelle).

**Alternative 1 (empfohlen):**

> *Inwiefern verändert ein zum Zeitpunkt des Schließens noch aktiver
> Erschütterungszustand des Zigbee-Kontaktsensors die funkseitige
> Metadatensignatur von Schließereignissen, und wie wirkt sich das auf die
> Erkennung von Schließereignissen gegenüber Erschütterungen und Öffnungen aus?*

Begründung: Beide Teile sind mit vorhandenen Daten beantwortbar (Mechanismus über
Zone-Status-Bits; Wirkung über OOF-Stratifikation plus COMBI/GEN/Live als
Bestätigung außerhalb des Rasters). Die Konfundierung mit der Haltezeit wird als
Grenze benannt, nicht als Faktor beansprucht. Der Bezug zur Literatur ist klar:
Richtungsambiguität bekannt (ZLeaks, ZPA, HoMonit, IoTGaze), Zustandsbit als
Gegenmittel bekannt (HoMonit S. 9, IoTGaze S. 6), zustandsbedingte
Signaturänderung einmal gezeigt (HoMonit S. 13); neu ist die Quantifizierung einer
zustandsbedingten Unterdrückung einer Sensormeldung und ihrer Wirkung auf einen
Metadaten-Classifier. Nötige Arbeiten: Zeilen 1–4 der Tabelle D (zusammen etwa
8–14 h). Öffnen und eigenständige Erschütterung werden nur als Vergleichsklassen
genannt, nicht als Untersuchungsgegenstand des Zustandseffekts.

**Alternative 2 (nur mit neuer Aufnahme):**

> *Inwiefern beeinflussen der Erschütterungszustand des Sensors und der Abstand
> zum vorausgehenden Öffnen unabhängig voneinander die Erkennung von
> Schließereignissen aus Zigbee-Metadaten?*

Diese Fassung hält den Zwei-Faktoren-Anspruch, ist aber erst mit E-COMBI run02
(40 s) und Öffnen im Vibrationszustand beantwortbar (Tabelle D, Zeile 5) und
berührt den Freeze. Sie ist nur sinnvoll, wenn Selina die Freeze-Entscheidung für
eine reine Holdout-Aufnahme öffnen will. Mit n ≈ 4–5 je Zelle bleibt die Aussage
beschreibend.

**Klare Entscheidung:** Alternative 1. Sie passt zum Forschungsstand (keine
künstliche Lücke, Zustandsbit als bekanntes Gegenmittel wird zitiert), zur
Experimentanlage (keine neuen Aufnahmen, keine Modelle) und liefert eine
belastbare, mechanistisch unterlegte Aussage.
