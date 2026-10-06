# Problem B: Plan für den Stresstest `E-COMBI`

**Status: Entscheidungen C1 bis C7 am 05.10.2026 festgelegt; Umsetzung in
`problem_b/eval_combi.py`, Trockenlauf bestanden. `E-COMBI` ist
ungeöffnet.** Für Plan, Code und Trockenlauf wurde nichts aus `E-COMBI`
gelesen. Was über die Aufnahme feststeht (C1), stammt aus der
Versuchsplanung und Aufnahmedokumentation, nicht aus einer Einsicht in die
Daten. Der bekannte Vorfall vom 04.10.2026 (eine Zeile versehentlich
angezeigt) steht unverändert in `docs/holdout_protokoll.md`.

## 1. Zweck und Grenze

- `E-COMBI` ist ein **separater Stresstest**: Wie verhalten sich die
  eingefrorenen Verfahren, wenn Ereignisse verschiedener Sensoren dicht und
  kombiniert auftreten?
- Er ist **keine weitere Modellwahl**. Nach der Einsicht wird nichts
  geändert an: Merkmalen, Modellen, Trainingsdaten, Modellwahl, Regeln, D6
  (±0,5 s), R1, B1_trigger, A3-Follow-up, strict/fallback, A2-Generatoren.
- Das Ergebnis wird als Stresstest berichtet, getrennt von Entwicklungssatz
  und Holdout. Development, GEN und COMBI werden nicht zu einer gemeinsamen
  Kennzahl vermischt. Keine Rangfolge der Verfahren, keine nachträgliche
  Auswahl.

## 2. Entscheidungen C1 bis C7 (ENTSCHIEDEN am 05.10.2026)

| Nr. | Frage | Entscheidung |
|---|---|---|
| C1 | Aufnahme | **ENTSCHIEDEN.** Konfiguration B (App geschlossen, lokaler API-/Long-Poll-Client aktiv); genau ein tatsächlicher Run, `run01`; 4 Trials mit kombinierten Fenster-/Bewegungsabläufen, je Trial OPEN, MOTION, CLOSE; Rohdaten unter `dataset/events/E-COMBI/run01/`. Der frühere Plan mit zwei Runs ist nicht maßgeblich. Beim Öffnen wird hart geprüft: genau `E-COMBI/run01`, Konfiguration B; bei Abweichung Abbruch, keine Anpassung |
| C2 | Varianten | **ENTSCHIEDEN.** A1 und A1+A2: primary = pooled, secondary = B-spezifisch; LR Hauptmodell, RF sekundär, D7 Regelbaseline; B0 und B1_trigger. A2: RegelA2 pooled primary, B-spezifisch secondary. Keine Variante wird aufgrund von COMBI ausgewählt |
| C3 | A3 und A1+A3 | **ENTSCHIEDEN: auswerten.** A3 primary = Tabelle B+D, secondary = Tabelle B. A1+A3 primary = A1 pooled LR + A3 primary, secondary = A1 B LR + A3 secondary; strict **und** fallback berichten, keine Auswahl |
| C4 | A2 allein | **ENTSCHIEDEN: nur G1 + RegelA2** (primary, secondary). Kein G2, kein G3; sie bleiben auf C/D beschränkt, nichts wird nachträglich für B gebaut |
| C5 | Trockenlauf | **ENTSCHIEDEN.** Eigener mechanischer Trockenlauf auf den Entwicklungsruns der Konfiguration B (Abschnitt 5). `E-W-B-GEN` wird nicht erneut ausgewertet; unter dem eingefrorenen GEN-Ergebnis entsteht keine Datei neu |
| C6 | Skript | **ENTSCHIEDEN: eigenes Skript `problem_b/eval_combi.py`.** `eval_holdout.py` bleibt unverändert; seine Funktionen werden importiert. Eigene Befehlszeile, eigener Trockenlauf, eigener Öffnungsmarker, eigene Ausgabe `pipeline_output/holdout/combi/`, eigene Zusatzanalysen. Das Manifest der Artefakte (SHA-256 `0773f261…`) wird unverändert verwendet; nichts wird trainiert |
| C7 | Dokumentation | **ENTSCHIEDEN.** Nach dem Öffnen: `docs/problem_b_combi.md` und ein eigener Abschnitt „Stresstest E-COMBI“ in `docs/problem_b_freeze.md` |

Weitere Festlegungen:

- `Macro-F1_observed` wie bei GEN nur über die tatsächlich vorhandenen
  Zielklassen; der Klassensatz kommt aus den Labels und steht nicht im Code.
- Enthält COMBI wie geplant keine Baseline, wird keine Fehlalarmrate je
  Stunde berichtet, nur absolute Fehlalarme mit Herkunft.
- Fehlalarm = jeder Alert, der kein korrekt gemeldetes Zielereignis ist.
- Wilson-Intervalle nur beschreibend.

## 3. Sichten und Varianten auf COMBI

| Sicht | primary | secondary | Modelle / Ausgänge |
|---|---|---|---|
| A1 | pooled | B | LR (Haupt), RF, D7; je B0 und B1_trigger |
| A1+A2 | pooled | B | LR, RF, D7; je B0 und B1_trigger |
| A3 | Tabelle B+D | Tabelle B | Nutzlasttabelle + Follow-up-Regel |
| A1+A3 | A1 pooled LR + A3 primary | A1 B LR + A3 secondary | strict und fallback |
| A2 | G1 + RegelA2 pooled | G1 + RegelA2 B | – |

Das sind 32 Ergebniszeilen, dieselben wie bei GEN. Nicht gerechnet: G2, G3.

## 4. Zusatzanalysen (vorab festgelegt, nur beschreibend)

Sie ändern keine Entscheidung und leiten keine Schwelle ab; sie zeigen, wo
die bekannten Grenzen greifen.

1. **Abstand zur unmittelbar vorigen Zielhandlung im Run, unabhängig vom
   Sensor:** unter 4,5 s | 4,5 bis 34 s | über 34 s | erste Handlung des
   Runs. COMBI prüft gerade dichte Folgen verschiedener Sensoren (Fenster
   und Bewegung); eine Definition je Sensor würde OPEN → MOTION nicht als
   dichte Folge erfassen. Die Grenzen sind fest: 4,5 s ist die Kontextlänge
   von R1, 34 s liegt knapp über dem Ende des Rückstellungsfensters von
   B1_trigger (33,6 s). R1 selbst bleibt je Knoten und unverändert.
2. **Vibrationszustand:** Zielereignisse zwischen dem Beginn einer
   Erschütterungsmeldung und ihrer Rückstellung (laut Referenz) gegen die
   übrigen.
3. **R1:** Zielereignisse, deren A1-Kandidat `immediate_followup` ist oder
   fehlt.
4. **B1_trigger:** unterdrückte Zielereignisse und nicht unterdrückte
   Rückstellungen, einzeln aufgelistet.
5. **A1+A3:** Wettbewerb um A3-Kandidaten und kausale gegen gierige
   Zuordnung. Nur Bericht; die Auswertung nutzt die eingefrorene gierige
   Zuordnung.
6. **A3-Follow-up-Regel gegen die Referenz.**

Je Gruppe von 1 und 2 und je Ergebniszeile: Zielereignisse, mit Kandidat,
richtig (mit Wilson-Intervall), Alert mit falscher Klasse, kein Alert.

## 5. Umsetzung und Trockenlauf (Stand 05.10.2026)

`problem_b/eval_combi.py` ruft `eval_holdout.werte_aus` unverändert auf und
rechnet danach die Zusatzanalysen aus dessen Tabellen. `eval_holdout.py`
ist seit dem GEN-Lauf nicht verändert.

**Protokollmanifest** `pipeline_output/holdout/combi_manifest.json` (vom
Trockenlauf geschrieben, ohne Zeit): Prüfsumme des Basis-Manifests,
Prüfsummen von `eval_combi.py` und `eval_holdout.py`, Bedingung, erwarteter
Run, Konfiguration, Analysegrenzen 4,5 s und 34 s, Sichten und Varianten.
Geöffnet wird nur mit genau dem Code, der den Trockenlauf bestanden hat.

**Trockenlauf** auf den 19 Entwicklungsruns der Konfiguration B
(`pipeline_output/holdout/combi_trockenlauf/pruefungen.csv`), alle bestanden:

| Nr. | Prüfung | Ergebnis |
|---|---|---|
| K1 | die neun Basistabellen bytegleich mit dem eingefrorenen Trockenlauf des Holdout-Pfads (Ströme, Regeln, Artefakte, Vorhersagen, Kennzahlen) | 9 von 9 |
| K2 | die Gleichheitsprüfungen des Holdout-Pfads gegen die eingefrorenen Entwicklungstabellen | 16 von 16 |
| K3a, K3b | Zusatz 1 und 2 zerlegen die Kennzahlen jeder Ergebniszeile vollständig | je 32 von 32 |
| K3c | je Run genau eine erste Handlung; Gruppen nach den festen Grenzen | 80 Zielereignisse |
| K4 | R1: Ziele als `immediate_followup` wie in `kandidaten_gt.csv`; jedes Ziel hat einen A1-Kandidaten am Anker | 0 (eingefroren 0); 0 von 80 ohne Kandidat |
| K5 | einzeln gelistete nicht unterdrückte Rückstellungen = Kennzahlen | 12 von 12 Zeilen |
| K6 | Wettbewerb und kausale Zuordnung = `fusion_a1a3/zuordnung_qc.csv` | identisch (141 Roots, 234 Kandidaten, 126 zugeordnet, kein Wettbewerb) |
| K7 | A3-Follow-up gegen Referenz: jeder Kandidat genau einmal | 466 |
| K8 | Sperren greifen | acht Fälle gesperrt, erfüllter Fall frei |
| K9 | zweiter Lauf bytegleich | ja (alle 18 Tabellen) |

Der Zweig `--oeffnen` läuft in einer Invariante mit `E-W-B` als
Stellvertreter in einem temporären Verzeichnis: Abbruch bei unsauberem
Arbeitsstand und bei anderen Runs als erwartet (jeweils bevor etwas geladen
oder geschrieben wird), erste Öffnung mit allen 17 Tabellen, bytegleiche
Reproduktion, technischer Rerun.

Die Kennzahlen des Trockenlaufs sind keine Evaluation.

## 6. Sicherungen beim Öffnen

| Wann | Prüfung | Bei Abweichung |
|---|---|---|
| vor allem anderen | Prüfsummen des Basis-Manifests; Protokollmanifest = aktueller Code und aktuelle Festlegungen; Trockenlauf bestanden und bytegleich wiederholt; sauberer Arbeitsstand; Markierung `problem-b-combi-bereit` auf dem aktuellen Commit | Abbruch, nichts geschrieben |
| vor dem Laden | im Run-Index genau `E-COMBI/run01`; alle Eingabedateien vorhanden; Long-Poll-Mitschnitt im Ordner des Runs (lokaler Client) | Abbruch, nichts geschrieben |
| dann | `combi/oeffnung.json` mit Status `begonnen` | |
| vor jeder Entscheidung | Verkehr auf tcp_8444 im Mitschnitt (lokaler Client) | Abbruch, Status vermerkt, nichts ausgewertet |
| nach dem Lauf | geladen genau `E-COMBI/run01`, Konfiguration B, Sicht A3 vorhanden | Abbruch |

**Grenze der Konfigurationsprüfung:** Am Verkehr hart prüfbar ist der lokale
Client. Ob die App geschlossen war, lässt sich nicht ohne eine neue Schwelle
prüfen; dass COMBI Konfiguration B ist, stammt aus der
Aufnahmedokumentation (C1). Die Zahl der G1-Kandidaten steht im Ergebnis
(in B bisher praktisch 0, mit App rund 158 je Stunde) und macht eine
Abweichung sichtbar.

Technische Fehler nach dem Öffnen werden wie bei GEN behandelt (E7):
Korrektur nur der Umsetzung, neuer Commit, `--technischer-rerun NAME`,
ursprüngliche `oeffnung.json` bleibt, Eintrag im Protokoll.

## 7. Erwartungen (vor dem Öffnen notiert)

Aus dem Entwicklungssatz, dem Live-Stresslauf und GEN:

- A1 benennt Fensterhandlungen ohne zweiten 52-B-Frame als `shock`; im
  aktiven Vibrationszustand fehlt dieser Frame. Bei OPEN → MOTION → CLOSE
  in dichter Folge liegt das Schließen voraussichtlich im aktiven Zustand.
- B1_trigger verfehlt Rückstellungen, wenn eine richtig benannte Handlung
  den Zustand nicht erneuert, und kann ein Ziel unterdrücken, das zufällig
  ins Rückstellungsfenster fällt.
- A3-Blöcke können verschmelzen oder später als 0,5 s kommen; Nutzlasten mit
  +781 B sind `unknown`.
- Die Zuordnung der Fusion kann bei dichter Folge erstmals Wettbewerb
  zeigen.
- A2 (G1) liefert in Konfiguration B voraussichtlich keinen Kandidaten.

Treffen diese Erwartungen ein, ist das ein Befund des Stresstests und kein
Anlass für eine Änderung.

## 8. Öffnen

In `02_BL_events`, auf dem markierten Commit mit sauberem Arbeitsstand:

```bash
python problem_b/eval_combi.py --oeffnen
```

Ausgabe nach `pipeline_output/holdout/combi/`. Danach: Eintrag in
`docs/holdout_protokoll.md`, `docs/problem_b_combi.md`, Abschnitt
„Stresstest E-COMBI“ in `docs/problem_b_freeze.md`. Bis dahin den
Trockenlauf nicht erneut starten (er schreibt sein Protokoll neu, der
Arbeitsstand wäre nicht mehr sauber).

### Nachtrag: COMBI abgeschlossen (06.10.2026)

`E-COMBI` wurde am 06.10.2026 um 09:45:19 auf Commit `f0f7bee` einmal
geöffnet; alle Sperren und Vorprüfungen waren erfüllt, der Lauf ist
abgeschlossen. Ergebnisse: `docs/problem_b_combi.md`; Ablauf:
`docs/holdout_protokoll.md`. Der Plan ist abgearbeitet; nach dem Lauf wurde
nichts an Verfahren oder Artefakten geändert.

