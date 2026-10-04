# Vorgehensplan Problem B: A3, Fusion, A2 und Live-Validierung

## Ziel

Nach dem Abschluss von Problem A, Problem B/A1 und der Drift-QC wird Problem B auf die weiteren Beobachtungssichten erweitert.

Die Reihenfolge ist bewusst:
1. technischen Stand sichern,
2. Live-Infrastruktur vervollständigen,
3. fehlende A1-Live-Tests durchführen,
4. A3 kontinuierlich auswerten,
5. A1+A3-Fusion,
6. A1+A2-Fusion,
7. A2-only mit vorab festgelegten Generatorfamilien,
8. gesamtes Problem B einfrieren,
9. erst danach GEN einmalig öffnen,
10. COMBI als Stresstest,
11. anschließend IDS.

Wichtig: Problem A, Problem B/A1, D6 = ±0,5 s und die bestehende Drift-QC bleiben unverändert.

## Warum diese Reihenfolge?

### A3 vor A2
A3 ist bereits gut verstanden:
- `lp_zyklus` existiert als kontinuierlicher Kandidatengenerator,
- die 8444-Nutzlasten sind im Entwicklungssatz stark klassenspezifisch,
- eine regelbasierte Klassifikation ist bereits vorhanden.

Damit kann zuerst sauber gezeigt werden, wie eine zweite Beobachtungssicht von Problem A nach Problem B übertragen wird.

### Fusion vor A2-only-G2/G3
A1+A2 braucht keinen perfekten A2-only-Generator:
- A1 liefert den beobachtbaren Root,
- A2 dient nur als zusätzlicher Kontext.

Deshalb wird A1+A2 mit dem bestehenden G1-Kontext eingefroren, bevor neue A2-Hypothesen G2/G3 untersucht werden. So kann G2/G3 die Fusion nicht nachträglich beeinflussen.

### GEN erst ganz am Ende
GEN ist der finale Holdout. Alle Regeln, Kandidatengeneratoren, Features, Dedup-Logik und Modelle müssen vorher feststehen. Das GEN-Auswertungsskript wird vorher ausschließlich auf Entwicklungsruns getestet. Danach wird GEN genau einmal geöffnet.

# Phase 0 – bestehenden Stand sichern

## Drift-QC finalisieren
Die Drift-QC ist abgeschlossen:
- systematischer Drift ca. −165 ppm,
- keine zentrale Cross-Layer-Aussage bei ±0,5 s kippt,
- keine nachträgliche Driftkorrektur der bestehenden Pipeline.

Der Block wird final dokumentiert und committet.

## `fold_bezug.py` absichern
`fold_bezug.py` schreibt derzeit beim Lauf `events_beobachtungen.csv` in eine bereits eingefrorene Analyseausgabe. Das soll umgeleitet werden, ohne Berechnungen zu verändern.

Danach:
- Tests ausführen,
- nachweisen, dass alle bisherigen Faltenmatrizen unverändert bleiben.

### Prüfung am 04.10.2026: die Nebenwirkung gibt es nicht

Die Annahme oben war falsch. `events_beobachtungen.csv` wird in
`analyze_events.py` von Schritt A (`a_ankertabelle`) geschrieben.
`fold_bezug.py` ruft aus der Ereignisanalyse nur `s_stoerintervalle` auf
(in `lade_aufnahmen`), nicht Schritt A, und schreibt die Datei deshalb nicht.

Nachweis durch einen vollständigen Lauf von `fold_bezug.py`:

| Prüfung | Ergebnis |
|---|---|
| `analysis_new/events/events_beobachtungen.csv` | Änderungszeit unverändert (01.10.2026 20:08), Prüfsumme unverändert |
| alle Analyseausgaben unter `analysis_new/` | Prüfsumme unverändert |
| 12 Faltenmatrizen, 15 Bezugsdateien, `bezug_zuordnung.csv` | bytegleich (28 von 28) |
| Problem-A-Ausgaben (123 Dateien) | bytegleich |
| `qc/folds/folds_bezug.csv` | nur die Spalte `sekunden` (Laufzeit) anders; Datei auf den committeten Stand zurückgesetzt |
| Selbsttest von `fold_bezug.py`, Invariantentests | bestanden, 31 von 31 |

`fold_bezug.py` ist deshalb **unverändert** geblieben (eine zunächst
eingefügte Umlenkung wurde wieder entfernt, weil sie nichts bewirkt). Die
Schreibzugriffe von `fold_bezug.py` gehen in `features/_folds/` (Arbeits- und
Ergebnisordner dieses Schritts) und in `qc/folds/`.

Tatsächlich nötig ist die Umlenkung nur dort, wo Schritt A läuft: in
`analyse_drift_sensitivitaet.py` (dort vorhanden).

# Phase 1 – Live-Infrastruktur

Vor den nächsten Live-Tests soll der Lauf vollständig reproduzierbar aufgezeichnet werden.

Zu speichern:
- Zigbee-PCAP
- eth0-PCAP/PCAPNG
- Live-Tracker-Logs
- Long-Poll-Referenz
- Ground-Truth-/Versuchsprotokoll
- Pi-Ankunftszeit der Zigbee-Frames zusätzlich zum Sniffer-Zeitstempel

Die zusätzliche Pi-Ankunftszeit wird nur geloggt. A1 selbst bleibt vollständig auf Zigbee-Zeit.

Für spätere Live-Fusion kann Pi-Ankunftszeit gegen eth0-Systemzeit verwendet werden, wodurch der nRF-Clock-Drift nicht in das Live-Matching eingeht.

## Smoke-Test
Vor einem Langzeitlauf:
- wenige Minuten aufnehmen,
- PCAP mit Wireshark/tshark öffnen,
- prüfen, ob `tee`/Pipeline keine Frames verliert oder blockiert,
- Live-Tracker gegen gespeicherte Frames prüfen,
- Framezahlen und Logs plausibilisieren.

# Phase 2 – fehlende A1-Live-Validierung

## Normaler CLOSE-Test
Ziel: Die bekannte Offline-Schwäche untersuchen: CLOSE ohne induzierte Erschütterung bzw. ohne zweiten 52-B-Frame kann als SHOCK klassifiziert werden.

Geplant:
- ca. 12 OPEN/CLOSE-Paare,
- ungefähr 90 s Abstand,
- jedes zweite CLOSE bewusst sanft,
- keine Anpassung des Modells oder der Regeln nach dem Test.

Je Handlung protokollieren:
- Aktion,
- Abstand zur vorherigen Aktion,
- sanft ja/nein,
- zweiter 52-B-Frame ja/nein,
- Modellklasse,
- B0,
- B1_trigger,
- R1-/Follow-up-Status.

Der Test ist eine Robustheitsbeobachtung, keine neue Modellentwicklung.

## Schneller Cooldown-/Stresslauf
Separater Log-Ordner.

Ziel: OPEN und CLOSE gezielt untersuchen, während die ungefähr 30-s-Sperre der Erschütterungsmeldung aktiv sein kann - ausgelöst durch die induzierte Erschütterung des **vorherigen** Öffnens oder Schließens.

Geändert am 04.10.2026: keine gezielte Erschütterung bei offenem Fenster mehr. Der Lauf besteht nur aus kurzen Auf/Zu-Segmenten.

Segment:

```text
OPEN
10 s
CLOSE
10 s
OPEN
10 s
CLOSE
```

Danach 90 s Pause. Vier solche Segmente (Plan `problem_b/testplaene/close_stress.csv`, rund 9 min).

Diese Sequenzen sind ein Stressszenario und werden nicht mit dem Normaltest vermischt.

Wegen der kurzen Abstände erfolgt die Auswertung segmentweise:
- bekannte Handlungsfolge,
- beobachtete Kandidatenfolge,
- vorhergesagte Klassenfolge.

Zusätzliche Felder:
- `shock_lock_planned`: aus dem Versuchsplan - weniger als 30 s davor wurde ein Öffnen, Schließen oder eine Erschütterung angesagt. Die Sperre **kann** dann aktiv sein; Öffnen und Schließen induzieren nicht immer eine Erschütterung.
- `shock_lock_observed`: aus dem beobachteten/zugeordneten vorherigen Shock.

Keine Nachoptimierung nach dem Test.

## Langer Leerlauf-Lauf
Bevorzugt ca. 12 h.

Rolle: **Live-Validierungsaufnahme, keine Entwicklungsdaten.**

Absicherung:
- Bewegungsmelder zuverlässig abdecken,
- Kontakt fixieren,
- Raum nicht benutzen,
- Long-Poll-Client als reine Referenz aktiv.

Auswertung:
- Kandidaten/h,
- B0- und B1-Alerts/h,
- FP/h,
- 2-h-Berichte,
- Speicher,
- Puffer,
- CPU,
- Drift über Stunden,
- Langzeitstabilität.

Die Aufnahme wird vollständig mit Zigbee und eth0 gespeichert, damit sie später auch für A3/Fusion reproduzierbar bleibt.

# Phase 3 – Problem B / A3

## Kandidatengenerator
`lp_zyklus` wird unverändert als kontinuierlicher A3-Kandidatengenerator verwendet.

Unbekannte Nutzlasten bleiben Kandidaten. Deshalb getrennt berichten:
- **Candidate FP/h**
- **Alert FP/h**

Eine unbekannte Nutzlast kann ein Fehlkandidat sein, auch wenn die Regel keinen Klassenalert ausgibt.

## Ground Truth für Candidate Recall
Nicht API-Meldungen direkt als Recall-Referenz verwenden, weil API und A3 aus demselben Long-Poll-Kanal stammen.

Stattdessen:

```text
manuell gelabelte Zielhandlung
→ zugehöriger Zigbee-Anker
→ A3-Kandidat innerhalb ±0,5 s
```

## Klassifikation
Primär regelbasiert.

Die A3-Regeltabelle wird nur aus im jeweiligen Trainingsbezug beobachteten Nutzlasten gebildet. Keine synthetischen oder abgeleiteten Größen ergänzen.

Unbekannte Größe:

```text
candidate
→ unknown / abstain
→ kein Klassenalert
```

## A3-Dedup / Follow-up
Nicht pauschal anhand von Nähe unterdrücken.

Festgelegte Logik:
- `restore` ist nie ein Zielalert.
- `shock` wird als Follow-up behandelt, wenn innerhalb der vorherigen 4,5 s ein `open` oder `close` lag.
- Das `open/close` muss nicht unmittelbar der vorherige Kandidat sein.
- Andere Übergänge werden nicht allein wegen zeitlicher Nähe unterdrückt.

4,5 s wird aus A1 übernommen und nicht weiter optimiert.

### Beleg: Übergangstabelle der A3-Kandidaten (Entwicklungssatz, geprüft am 04.10.2026)

Grundmenge: 235 A3-Kandidaten (`lp_zyklus`) in den 18 B/D-Ereignisruns. Je
Run bilden aufeinanderfolgende Kandidaten ein Paar; das sind 235 − 18 =
**217 Paare**. Davon haben **44 Paare** einen Abstand von 1 bis 4,5 s; unter
1 s liegt kein Paar (kleinster Abstand 1,18 s).

| Übergang (Nutzlast des vorigen → des folgenden Kandidaten) | Paare mit 1–4,5 s | Abstand |
|---|---|---|
| auf → Erschütterung | 27 | 1,24 bis 2,12 s |
| zu → Erschütterung | 14 | 2,23 bis 2,49 s |
| Erschütterung → zu | 1 | 4,36 s |
| zu → Rückstellung | 1 | 1,91 s |
| Rückstellung → Erschütterung | 1 | 1,18 s |
| Summe | 44 | |

Die übrigen 173 Paare liegen über 4,5 s auseinander (22 in 4,5–29 s, 78 in
29–34 s, 73 darüber).

- „Erschütterung → zu“ (4,36 s) ist ein Zielereignis; eine pauschale
  Unterdrückung nach Nähe hätte es getroffen.
- „zu → Rückstellung → Erschütterung“ gehört zusammen: die Rückstellung einer
  älteren Erschütterung liegt zwischen dem Schließen und der neuen
  induzierten Erschütterung (3,09 s nach dem Schließen). Deshalb muss das
  `open/close` nicht der unmittelbar vorige Kandidat sein.
- Die festgelegte Regel trennt im Entwicklungssatz 41 von 41 induzierten und
  30 von 30 eigenständigen Erschütterungen. Der größte Abstand einer
  induzierten Erschütterung zum auslösenden auf/zu ist 3,09 s; ein
  Gegenbeispiel zwischen 3,09 und 4,5 s gibt es nicht. Die 4,5 s sind damit
  gestützt, aber nicht scharf bestimmt.

## A3-Metriken
Generator:
- Candidate Recall
- Candidate FP/h
- Kandidaten/Zielereignis
- jeweils mit und ohne Sonderintervalle

Event-Ebene:
- Precision/Recall je Klasse
- Macro-F1
- Alert FP/h
- Alerts/Zielereignis
- Latenz
- getrennt nach B, D und geeigneter kombinierter Auswertung.

# Phase 4 – A1+A3

Zwei vorab feste Varianten.

## Strict
- A1-Root vorhanden,
- A3 innerhalb ±0,5 s,
- A3 liefert Zielklasse,
- kein oder unbekannter A3-Kandidat → kein Alert.

## Fallback
- A3 vorhanden und klassifizierbar → A3 übernimmt/bestätigt,
- A3 fehlt oder ist unbekannt → Rückfall auf den finalen A1-Ausgang **nach `B1_trigger`**.

Beide Varianten werden berichtet. Es wird nicht nach Ergebnis eine Variante ausgewählt.

# Phase 5 – A1+A2-Fusion

Die Fusion wird vor A2-only-G2/G3 abgeschlossen.

A1 liefert den Root. A2-Kontext ist endgültig der bestehende G1-Generator `cloud_block`.

Primärer Fusionssatz:
- eingefrorene 13 A1-Features `kern+abstand`,
- plus genau ein A2-Koinzidenzfeature.

Keine erneute Suche `kern` vs. `kern+abstand`.

Modelle:
- LR primär,
- RF sekundär,
- bestehender Regelvergleich/D7 entsprechend der bisherigen Methodik.

G2/G3 dürfen diese Fusion später nicht rückwirkend verändern.

# Phase 6 – Problem B / A2-only

A2 wird in zwei Aufgaben getrennt:

```text
1. Kandidatenerzeugung:
Ist hier event-artiger A2-Verkehr?

2. Klassenstufe:
Falls ja, kann OPEN/CLOSE/MOTION/SHOCK unterschieden werden?
```

## Klassenstufe
Keine neue Vierklassen-Modellsuche. Es wird ausschließlich die bestehende `RegelA2` aus Problem A verwendet.

## G1 – bestehender Generator
`cloud_block` bleibt unverändert die Regelbaseline.

Bewertung kontinuierlich:
- Candidate Recall
- False Candidates/h
- Kandidaten/Zielereignis

## G2 – eine vorab festgelegte Taktabweichung
Nur vergangene Blöcke derselben Verbindung verwenden.

Vorgesehene Einheit:
- tcp_443,
- keine Takt-Verbindung,
- nicht angeschnitten,
- keine reine Wiederholung,
- Nutzlast > 0.

Historie:
- letzte 5 gültigen Blöcke/Abstände,
- mindestens 3 historische Werte nötig.

Primäre Idee:
Inter-Block-Abstand relativ zum lokalen historischen Takt.

Bevorzugte robuste Referenz:
Median der letzten 5 Abstände.

Kandidatenregel:
Quotient < 0,95.

Vor Implementierung nur noch prüfen, ob Connection-Neustarts oder ungewöhnlich lange Lücken die Historie verzerren. Keine Schwellenoptimierung nach Betrachtung des Ergebnisses.

## G3 – genau ein binärer ML-Vergleich
Binäre LR:

```text
event_like vs background
```

Fest:
- L2,
- C = 1,
- gleiche Imputation/Skalierung/klassengewichtete Methodik wie bisher,
- Wahrscheinlichkeitsschwelle 0,5.

Relative Merkmale gegenüber Median der letzten 5 Blöcke derselben Verbindung:
1. Inter-Block-Abstand,
2. Nutzlast vom Controller,
3. Nutzlast zum Controller,
4. Paketzahl,
5. Blockdauer,
6. TLS-Datenbytes.

Positiv:
Block beginnt innerhalb ±0,5 s eines Zigbee-Ankers.

Negativ:
- Baseline-Blöcke,
- Ereignisrun-Blöcke weiter als 5 s von jedem Anker.

Zwischen 0,5 und 5 s:
- nicht im Training,
- in kontinuierlicher Auswertung trotzdem als potenzielle Fehlkandidaten relevant.

Folds strikt nach Run. Zusätzlich PR-AUC.

## Konfigurationsbezeichnungen
`pooled` bleibt für A+B+C+D reserviert.

Falls G2/G3 nur C und D untersuchen, heißt die gemeinsame Variante z. B. `C+D combined` und nicht `pooled`.

# Phase 7 – Problem B Freeze

Nach A3, A1+A3, A1+A2 und A2-only werden gemeinsam eingefroren:
- Kandidatengeneratoren
- Dedup-/Follow-up-Regeln
- Features
- Folds
- Modelle
- Schwellen
- Metriken
- Konfigurations-/Kombinationsschema
- Live-Regeln

`problem_b_freeze.md` wird erweitert, der bestehende A1-Teil bleibt unverändert.

# Phase 8 – Holdout

Vor dem Öffnen von GEN:
1. finales GEN-Auswertungsskript schreiben,
2. auf Entwicklungsruns trocken testen,
3. sicherstellen, dass keine Entwicklungsentscheidung mehr offen ist.

Dann:
- GEN genau einmal öffnen und auswerten,
- danach nichts retunen.

COMBI anschließend separat als Stresstest. Danach IDS.

# Kompakte Reihenfolge

1. Drift-QC final committen
2. `fold_bezug.py` Schreibzugriff absichern
3. Live-Infrastruktur erweitern
4. Smoke-Test
5. normaler CLOSE-Test
6. schneller Cooldown-/10-s-Stresslauf
7. 12-h-Leerlauf starten
8. Problem B / A3
9. A1+A3 strict + fallback
10. A1+A2 mit G1-Kontext
11. A2-only: RegelA2 + G1/G2/G3
12. Problem B komplett einfrieren
13. GEN-Skript fertigstellen und auf Development testen
14. GEN einmalig öffnen
15. COMBI-Stresstest
16. IDS
