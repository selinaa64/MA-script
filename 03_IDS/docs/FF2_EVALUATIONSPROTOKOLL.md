# FF2 – Evaluationsprotokoll (Version 1, 20.10.2026; Version 2 = Abschnitt 14, 25.10.2026)

**Version 2 (25.10.2026):** verbindliche Berichtsdefinitionen für FF2.2/FF2.3 in Abschnitt 14. Sie ändern keine Regel, Schwelle, kein Fenster, keine Nutzlasttabelle und keine Kategorie in `ids/referenz.py`; sie legen fest, wie die v1-Kategorien berichtet werden. Wo Abschnitt 7 und 14 abweichen, gilt Abschnitt 14.

Verbindliches Protokoll für die Auswertung von FF2.1–FF2.3. Technische Festlegungen: `03_IDS/docs/SPEZIFIKATION_v1.md` (eingefroren 19.10.2026); Code: `03_IDS/`. Aufnahmen: `03_IDS/docs/AUFNAHMEPLAN_E1_E7.md` (Entwurf, nicht freigegeben). Änderungen am Protokoll nur mit neuer Version und Begründung; nach Beginn der Bestätigungsläufe (E1, E7) keine Änderung von Regeln, Schwellen, Fenstern, Kategorien.

## 1. Zuordnung Lücke → Forschungsfrage → Experiment → Messgröße

| Lücke (Synthese v3; Zuordnung durch die Literaturprüfung zu bestätigen) | FF | Experiment | Messgröße |
|---|---|---|---|
| L2.5 Beobachtbarkeit definierter Störungen je Position | FF2.1 | E0 (Fehlauslösung), E1 (Client-Stopp), E7 (Verfall), natürliche Counter-Lücken, E4 optional | Indikator-Fehlauslösung je h; Latenz Stopp → `inaktiv`, Verfall → `fehlerschleife`, Lücke → Counter-Sprung; Beobachtbarkeitsmatrix mit „ununterscheidbar“-Zellen |
| L2.2 Beobachtungsqualität als Entscheidungszustand im Strom gegen „fehlend = Alarm“ | FF2.2 | E0, E1, E7, E2 | je Variante: begründete/unbegründete Alarme, korrekte/unbegründete Enthaltungen, Übersehen (real, synthetisch), Anteil nicht entscheidbar, Latenz |
| L2.3 Fehlerfortpflanzung Vorstufe → Detektor mit Oracle-Baseline | FF2.3 | FF2.3-Zellen auf E0 (vorhanden), E7 | Differenzen der Zellen, disjunkte Fehlerbilanz je Sensormeldung |

## 2. Beobachterperspektive

Betreiber am Controller-Anschluss (eth0-Metadaten) mit Funksniffer; kein Zigbee-, kein TLS-Schlüssel, keine Plattformlogs; lokaler Long-Poll-Client als Voraussetzung für A3; dessen Klartext nur Referenz. Entscheidungen nur aus Daten ≤ `t_dec`.

## 3. Versionierte Regeln und Schwellen (v1)

Fenster [−0,5; +1,5] s; `t_dec = max(root + 4,6 s, entscheidbar_ns)`; `a3_pfad` 40 s / Fehlerschleife ≥ 4 Aufbauten je 10 s; `eth0_still` 30 s; `a2_luecke` 30 s (Kontext); `a1_funk` 60 s; Zustellnachweis = tabellenbekannte Nutzlast (8 Werte); Client-Log-Referenz 40 s; Nachlauf 60 s. **Alle Schwellen stammen aus E0 (Baselines B, B-LONG) und den FF1-Entwicklungsruns; E0-Kennzahlen sind Entwicklungskennzahlen.** Sensitivität (berichten, nicht wählen): Fenster ±0,5 / +3,0 s; Schwellen ±1 Takt; Nutzlasttabelle mit/ohne +781-B-Varianten (nur als Sensitivität, Regel bleibt).

## 4. Daten- und Referenzquellen

Siehe Spezifikation Abschn. 3. Entwicklungsdaten: E0 (27 B/D-Runs, 31,06 h). Bestätigungsdaten: E1 (≥ 2 Läufe), E7 (2 Läufe), E4 optional; erst nach Einfrieren (Manifest, Code-Stand) aufgenommen und ausgewertet. Ausgeschlossen überall: `E-W-B-GEN`, `E-COMBI`.

## 5. Untersuchungsbedingungen, Positiv- und Negativkontrollen

| Bedingung | Rolle | Positivkontrolle für | Negativkontrolle für |
|---|---|---|---|
| E0 Normalbetrieb | Nullbaseline; Fehlauslösung | – | Alarme (0 reale Nichtzustellungen), Enthaltungen (0) |
| E1 Client-Stopp | Pfad gestoppt | `a3_pfad = inaktiv`, korrekte Enthaltung | Enthaltung außerhalb des Stopps |
| E7 Verfall | Pfad unzuverlässig, erwartete reale Nichtzustellung | begründeter Alarm (IDS0), `fehlerschleife` (IDS1) | Zustellung vor/nach Verfall |
| E2 synthetische Nichtbeobachtung | Funktionskontrolle Matcher/Fenster | Meldequote 100 % | – |
| natürliche Counter-Lücken, E-W-D run01 | Funkseite | Counter-Sprung, A3 ohne A1 | – |
| E4 optional | Funkseite kontrolliert | Latenz | – |

## 6. Oracle- und Classifier-Vergleiche (FF2.3)

Zellen: Oracle×Oracle, Classifier×Oracle, Oracle×Detektor, Classifier×Detektor (LR; RF, D7 als Zusatz), jeweils IDS0, IDS0_naiv, IDS1, auf denselben Runs, Zeitregeln und Referenzen. Populationen unterscheiden sich absichtlich (Oracle 117 Alerts; Classifier LR 143): Unterschiede werden als A1-Fehlalarm, A1-Fehlen, Klassenverwechslung, A3-Detektor-/Zuordnungs-/Nutzlastfehler ausgewiesen (Fehlerbilanz, Priorität `a1_fehlen > a1_klasse_falsch > a3_fehlt > a3_nur_unknown > a3_ausserhalb_fenster > ok`). Zulässige Kausalaussage: „Der Wechsel genau einer Eingabe verändert die Entscheidungen um …“; unzulässig: Aussagen über Erkennung realer Inkonsistenzen außerhalb von E7.

## 7. Metriken und Nenner

| Kennzahl | Zähler | Nenner |
|---|---|---|
| unbegründete Alarme je h | `unbegruendet_*` | Exposition der Population (E0: 31,06 h) und Baseline-Stunden (25,98 h), beide |
| Erkennung (E7, E2) | begründete Alarme | Entscheidungen mit `ref_zustellung = nein` (E7) bzw. entfernte Einträge (E2) |
| Anteil nicht entscheidbar | `nicht_entscheidbar` | Entscheidungen der Variante |
| korrekte Enthaltung | `enthaltung_korrekt` | `nicht_entscheidbar` |
| Informationsverlust | Nichtzustellungen ohne Alarm (nach `ref_pfad`) | Nichtzustellungen gesamt |
| A1-Fehlen | Sensormeldungen ohne Alert | Sensormeldungen (117 in E0) |
| Indikatorlatenz | Zeit Ereignis → Zustandswechsel | je Störepisode |
| Fehlauslösung | Episoden `inaktiv`/`fehlerschleife`/`eth0_still` bei verfügbarem Pfad laut Client-Log | Stunden |

## 8. Zeitliche Entscheidungsregeln

Kausale Paarung in Zeitfolge, eins zu eins, nächster freier Eintrag; `t_dec` wie oben; Indikatoren bei `t_dec` aus Daten ≤ `t_dec`; keine rückwirkende Umdeutung; Entscheidungen innerhalb der Indikatorlatenz werden gesondert ausgewiesen.

## 9. Statistische Auswertung

Zählungen mit festen Nennern; Wilson-Intervalle nur deskriptiv; Spanne je Run; keine Signifikanztests bei ≤ 3 Läufen; Ereignisse eines Runs gelten als abhängig (ein Bediener, festes Raster). Ergebnisse werden je Lauf und gepoolt berichtet.

## 10. Sensitivitätsanalysen

Fenster (±0,5; +1,5; +3,0 s), Schwellen ±1 Takt, Nutzlasttabelle ±781-B-Varianten, Classifier LR/RF/D7, Client-Log-Referenzfenster 40 s vs. 70 s (zwei Zyklen). Keine Variante wird nach Ergebnis gewählt.

## 11. Fehlende und unsichere Referenzen

Anker `zeit_unsicher`/`kein_zigbee`: nicht in Hauptkennzahlen, in der Detailtabelle geführt. Run ohne Client-Log: `ref_pfad = unbekannt`, keine Bewertung der Enthaltung. Verspätete Zustellung (+1,5 bis +60 s): `verspaetet`, zählt als Zustellung; nach Re-Subscribe nachgelieferte Meldungen: eigene Kategorie, keine Zustellung des Ereignisses. Sniffer-Lücke im Störfenster: Ausschluss des Laufs (vorab).

## 12. Unabhängige Bestätigungsläufe

Vor der ersten Aufnahme: Spezifikation v1 und `03_IDS/output/manifest.json` (SHA-256 der Eingaben) sowie der Code-Stand werden festgehalten (Commit nur auf Anweisung). Auswertung von E1/E7 mit unveränderten Skripten; Abweichungen von den Hypothesen werden berichtet. Keine Schwellenänderung nach Sicht auf E1/E7; eine Änderung erzeugt Version v2 und erfordert neue Bestätigungsläufe.

## 13. Kriterien „Forschungsfrage beantwortet“

- **FF2.1:** beantwortet, wenn für jede Störart (Stopp, Verfall, Funklücke; Uplink aus natürlichen Fällen) Erkennbarkeit, Latenz und Fehlauslösung mit Referenz vorliegen und die Ununterscheidbarkeiten benannt sind; auch bei negativen Befunden (z. B. Funk nur rückblickend).
- **FF2.2:** beantwortet, wenn IDS0, IDS0_naiv und IDS1 auf E0, E1, E7, E2 in allen fünf Dimensionen vorliegen und E7 die Frage „Enthaltung vs. begründeter Alarm bei realer Nichtzustellung“ in eine der beiden Richtungen entschieden hat; das Null-Ergebnis auf E0 ist Teil der Antwort. Nicht beantwortet, wenn E7 ausfällt (dann Eingrenzung auf Entscheidungsverschiebung, Rückfrage L-1).
- **FF2.3:** beantwortet mit der Fehlerbilanz aller Zellen auf E0 und E7; bereits jetzt belegt für E0 (Nullbaseline, 14 A1-Fehlalarme, 2 A1-Fehlen, 16 Klassenverwechslungen, 1 Nutzlastfall).

## 14. Version 2 (25.10.2026): Berichtsdefinitionen für FF2.2 und FF2.3

**Anlass.** (a) `nicht_entscheidbar` darf nicht als Erfolg gelten. (b) Die meisten E0-Alarme haben kein physisches Ereignis als Grundlage; eine Fehlalarmdefinition, die nur „Zustellung belegt, trotzdem Alarm“ zählt, erfasst sie nicht. (c) „Kette korrekt“ und „A1-Ereignis korrekt“ sind verschiedene Aussagen. (d) Die A3-Nutzlasttabelle in E0 ist in-sample (Abschnitt 14.5).

**Geltung.** Nur Berichterstattung. Unverändert bleiben Entscheider, Ausgänge, Zeitregeln, Fenster, Indikatoren, Schwellen, Nutzlasttabelle und die Kategorien in `ids/referenz.py`; die Berichtsbegriffe werden aus diesen Kategorien und den Referenzspalten (`ref_sensormeldung`, `ref_zustellung`, `ref_pfad`, E7: `nichtzustellung_bestaetigt`, `phasenrand`) abgeleitet. Festgelegt vor jeder Neuberechnung nach Version 2.

### 14.1 Ausgänge der Konsistenzprüfung (je A1-Alert, unverändert aus v1)

| Ausgang | Bedeutung |
|---|---|
| konsistent | Für das A1-Ereignis liegt im Fenster [−0,5; +1,5] s ein A3-Zustellnachweis vor (gepaarter Block mit tabellenbekannter Meldungsart, auch `restore`). Klassengleichheit wird nicht verlangt, weil sie mit den vorhandenen Referenzen nicht unabhängig evaluierbar ist. |
| fehlende Korrespondenz (`alarm`) | A1-Ereignis vorhanden, kein A3-Zustellnachweis im Fenster. Kein Angriffsnachweis und keine nachgewiesene unterdrückte Meldung. |
| nicht entscheidbar | Kein A3-Zustellnachweis, und die passiv angezeigte Beobachtungslage lässt die Ursache offen: Pfad (`a3_pfad` ≠ aktiv oder `eth0_still`) oder Funk (`a1_funk = luecke` beim Root-Knoten; dann ist das A1-Ereignis selbst unsicher). |

### 14.2 Bewertung gegen die Referenz

| Berichtsbegriff | Definition | v1-Kategorie(n) |
|---|---|---|
| korrekte Konsistenzentscheidung | konsistent und Klartext-Zustellung im Fenster oder bis +60 s | `richtig` |
| davon: A1-Ereignis korrekt | zusätzlich Sensormeldung ja/unsicher und A1-Klasse = Referenzklasse | – (aus Spalten) |
| davon: A1-Klasse falsch | Sensormeldung ja/unsicher, A1-Klasse ≠ Referenzklasse (Kette korrekt, Rekonstruktion falsch) | – |
| davon: A1-Fehlalarm mit zugestellter Folgemeldung | Sensormeldung `restore`/`induziert`/`nein`, aber eine Folgemeldung (z. B. Rückstellung) wurde zugestellt und gepaart | – |
| korrekt festgestellte fehlende Korrespondenz | Alarm, Sensormeldung ja, Klartext-Zustellung nein; Belegstufe siehe 14.4 | `begruendet`, `alarm_bei_nicht_verfuegbarem_pfad` (Client gestoppt, getrennt ausweisen) |
| **Fehlalarm Typ 1 (A1-bedingt)** | Alarm, obwohl die Referenz kein physisches Zielereignis enthält (2-h-Bericht, Statusreport ohne Wechsel, Rückstellung, induzierte Erschütterung) | `unbegruendet_a1_fehlalarm`, `unbegruendet_a1_fehlalarm_rueckstellung` |
| **Fehlalarm Typ 2 (nachweisbedingt)** | Alarm, obwohl ein Zielereignis vorliegt und die Klartext-Referenz die Zustellung belegt (A3-Detektor-, Nutzlast- oder Paarungsfehler) | `unbegruendet_zustellung_vorhanden` |
| übersehene fehlende Korrespondenz | konsistent, Sensormeldung ja, Klartext-Zustellung nein | `uebersehen` |
| nicht entscheidbar bei belegter Nichtzustellung | Enthaltung, Sensormeldung ja, Zustellung nein, Pfad laut Client-Log gestört; **Kosten** der Enthaltung (= Zähler von K-1) | `enthaltung_korrekt` (Berichtsbegriff: „Enthaltung bei angezeigter Pfadstörung“) |
| nicht entscheidbar bei vorhandener Zustellung | Enthaltung, obwohl zugestellt wurde | `enthaltung_unbegruendet` |
| nicht entscheidbar bei A1-Fehlalarm | Enthaltung ohne physisches Zielereignis; ausgewiesen nach `ref_sensormeldung`, auch wo v1 wegen gestörtem Pfad `enthaltung_korrekt` vergibt | `enthaltung_bei_a1_fehlalarm` (+ Teil von `enthaltung_korrekt`) |
| nicht entscheidbar bei verfügbarem Pfad | Enthaltung, Sensormeldung ja, Zustellung nein, Pfad laut Client-Log verfügbar | `uebersehen_durch_enthaltung` |
| Entscheidungsabdeckung | (konsistent + Alarm) / Entscheidungen der Variante | – |
| Fehlerrate auf entschiedenen Fällen | (Fehlalarm Typ 1 + Typ 2 + übersehen) / (konsistent + Alarm) | – |

Ein A1-Klassenfehler bei korrekter Konsistenzentscheidung ist **kein** Fehler der Konsistenzprüfung, wird aber für FF2.3 getrennt berichtet. Die v1-Spalte `klassenkonflikt` zählt auch gepaarte `unknown`-Blöcke; berichtet wird getrennt „Konflikt mit bekannter A3-Meldungsart“ und „A3 `unknown`“.

**Maßstab „A3 korrekt“ (FF2.3; festgelegt in Phase 3 am 25.10.2026, vor dem Berichten; Begründung `DOKU_FF2.md` E.11).** Die vom Detektor gepaarte Meldungsart wird mit der Meldungsart verglichen, die der Client für diesen Root tatsächlich im Klartext empfangen hat (`api_events`, Paarungsfenster [−0,5; +1,5] s; bei `ref_zustellung = verspaetet` die erste spätere Zustellung). `unknown` ohne Zustellung gilt als korrekt (kein Nachweis, wo nichts zugestellt wurde). Maßstab ist **nicht** die physische Referenzklasse, weil die zeitunsichere Referenz Ereignisse dem falschen Root zuordnen kann (E-W-B run04 k00004: Schließen ohne eigenen Root wegen eines im Mitschnitt verlorenen Funkpakets, Root = Nachschwingen, Klartext und Detektor `shock`). Maßstab ist auch **nicht** die zeitliche Block-Referenz der FF1-A3-Auswertung (±0,5 s um den Anker), weil sie späte Zustellungen nicht kennt und Fehlerantwortblöcke einem Ereignis zuordnet. Absicherung: Jeder als korrekt gewertete Detektorblock muss in der Nähe seiner Klartextzustellung liegen (`tests/test_ff23.py`, Schranke 0,5 s; E0 beobachtet 0,11–0,41 s). Diese Festlegung ändert keine Entscheidung und keine FF2.2-Kennzahl.

### 14.3 Begriffe im Thesis-Material

`enthaltung_korrekt` wird nicht als „korrekt“ berichtet, sondern als „Enthaltung bei angezeigter Pfadstörung“. Die v1-Referenz `ref_pfad = unzuverlaessig` (Fehlerantworten im Client-Log) und der Indikator `fehlerschleife` (Aufbau-Schleife auf eth0) entstehen aus derselben Ursache; ihre Übereinstimmung belegt die Validität des Indikators, nicht die Richtigkeit der Enthaltung. Ob die Nichtzustellung selbst belegt ist, steht getrennt (14.4). K-1 (`enthaltung_bei_nichtzustellung`) ist eine Kostenkennzahl: reale fehlende Korrespondenz ohne Alarm. Abschnitt 7, Zeile „korrekte Enthaltung“, ist damit ersetzt.

### 14.4 Belegstufen der Nichtzustellung (E7)

| Stufe | Kriterium (vor Aufnahme festgelegt, `ids/e7.py`) |
|---|---|
| streng | `nichtzustellung_bestaetigt` (Klartext-Zustellung nein und `log_verlaesslich`) und nicht `phasenrand` (≥ 60 s Abstand zu inneren Phasengrenzen) |
| Rand | `nichtzustellung_bestaetigt` und `phasenrand` |
| unbelegt | nicht `log_verlaesslich` (sachliche Hinweise werden genannt, zählen aber nicht) |

E7 wird als Fallstudie mit Tabelle je Ereignis berichtet (`DOKU_FF2.md` E.8), ohne Raten und ohne Konfidenzintervalle. Geprüft am 25.10.2026 direkt gegen `labels.csv`, `e7_timeline.csv`, beide Client-Logs und die Zigbee-Referenz: streng k00010 (Schließen), k00013 (Erschütterung); Rand k00007 (Öffnen); unbelegt k00015 (Bewegung, ebenfalls Rand).

### 14.5 Primäre E0-Auswertung

E0 bleibt Entwicklungs- und Normalbetriebsanalyse (Schwellen, Fenster, Indikatoren dort entwickelt). Maßgeblich für FF2.2/FF2.3 ist die Detektorzelle mit Out-of-fold-Meldungsart (`problem_b/a3/alerts.csv`, Auswertung „B+D combined“, Tabelle der Testfalte je Run). Die bisherige Detektorzelle mit der finalen Tabelle (`holdout/artefakte/a3_tabelle_primary.csv`, gelernt aus denselben Runs) bleibt reproduzierbar erhalten, gekennzeichnet als `in_sample / diagnostic only`, und ist keine Evidenz für FF2.2/FF2.3. E7 verwendet weiterhin die finale Tabelle (dort korrekt: auf allen Entwicklungsruns gelernt, auf einem späteren Lauf angewandt). Nach Sicht auf die Out-of-fold-Ergebnisse werden Fenster, Schwellen, Indikatoren, Modelle und Regeln nicht verändert.

### 14.6 Berichtsgrenzen FF2.2 (25.10.2026, nach Phase 4; ändert keine Zahl)

Festgelegt nach Sicht auf die FF2.2-Kennzahlen (`DOKU_FF2.md` E.12), deshalb ausdrücklich nur Einschränkungen und Darstellungsregeln, keine neue Kennzahl und keine Auswahl:

1. **Geltungsbereich (ersetzt für FF2.2 das Kriterium in Abschnitt 13).** FF2.2 wird beantwortet für Normalbetrieb (E0, nur Fehlalarme messbar, keine reale Nichtzustellung) und Abonnementverfall (E7, ein Lauf, Fallstudie; belastbar nur die zwei streng belegten Fälle). Client-Stopp (E1) und synthetisches Weglassen (E2) sind nicht geprüft; „fehlende Korrespondenz bei gestopptem Pfad“ bleibt unbelegt. Das Kriterium aus Abschnitt 13 („E0, E1, E7, E2 in allen Dimensionen“) ist damit **nicht erfüllt** und wird als Grenze berichtet, nicht stillschweigend gesenkt. Der E1-Pilot an der Aufnahme A3-PILOT (`DOKU_FF2.md` E.13) wird nur als explorativer Fall berichtet und ändert daran nichts.
2. **Keine zusätzliche Fehlerrate „ohne A1“.** Der Anteil der Konsistenzprüfung an den Fehlern wird über die Zellen gezeigt (Oracle-A1 gegen Classifier-A1, Klartext-A3 gegen Detektor) und über die Trennung Typ 1 / Typ 2, nicht über eine nachträglich definierte Kennzahl.
3. **Unsicherheit.** Wilson-Intervalle bleiben in den CSV-Dateien (deskriptiv). Im Text wird die Verteilung über die Runs berichtet (Runs mit Fehlalarm, Maximum je Run), weil die Fehlalarme stark gebündelt sind (E0: 12 der 14 Statusbericht-Alarme in einem Run). „Fehlalarme je Stunde“ wird mechanistisch erklärt (2-h-Statusbericht je Gerät), nicht als Zufallsrate.
4. **Enthaltung von IDS1 auf zwei Ebenen.** Je Ereignis sind Enthaltungen bei realer Nichtzustellung Kosten (14.3, K-1). Auf Systemebene wird daneben berichtet, dass der Pfadindikator dieselbe Störung anzeigt (G1, Latenz Verfall → Fehlerschleife); beide Aussagen stehen nebeneinander.
5. **IDS0_naiv** wird nur in den Detektorzellen gedeutet; mit Klartext-A3 ist es per Konstruktion gleich IDS0.
6. **Darstellung.** Haupttabelle E0: Oracle × Oracle, Classifier (LR) × Oracle, Oracle × Detektor, Classifier (LR) × Detektor, je IDS0, IDS0_naiv, IDS1 (`tab_ff22_e0_haupt.tex`). RF und D7 im Anhang (`tab_ff22_e0.tex`).

## 15. E2 synthetische Einzelunterdrückung: nicht durchgeführt (Entscheidung 25.10.2026), ersetzt durch eine hergeleitete Schranke

**Anlass.** Alle realen fehlenden Korrespondenzen (E7, E1-Pilot) liegen in Phasen, in denen der ganze lokale Pfad gestört ist. Der Fall „eine einzelne Meldung fehlt, der Pfad wirkt normal“ ist nicht aufgenommen (14.6, `DOKU_FF2.md` E.14). Ein Entwurf vom 25.10. sah dafür E2 vor (Entfernen des gepaarten A3-Eintrags, E2a, bzw. der Antwortpakete, E2b).

**Entscheidung (Selina, 25.10.2026): E2 wird nicht durchgeführt.** Begründung:
1. **E2a ist aus E0 ablesbar, also kein Experiment.** Nach Wegfall eines Nachweises entscheidet IDS0 per Definition `alarm`, außer ein weiterer tabellenbekannter Block liegt im Fenster; IDS1 enthält sich nur bei `a1_funk = luecke` oder gestörtem Pfad. Beides steht für jede E0-Entscheidung bereits fest. Die Gesamtprüfung vom 21.10.2026 hatte E2 aus diesem Grund als tautologisch verworfen; die Prüfung vom 25.10. bestätigt das.
2. **E2b würde ein Verkehrsbild testen, das real nicht vorkommt.** Ohne die Antwortpakete bleibt ein früher Neuaufbau der Verbindung ohne Antwort. Eine echte Unterdrückung beim Controller ließe den Long-Poll bis zum Zeitablauf laufen, ohne frühen Neuaufbau. Realistisch nachbilden ließe sich das nur durch Verschieben oder Erfinden von Paketen; das ist ausgeschlossen.
3. **Offenlegung:** Die Zählung in diesem Abschnitt wurde vor einer Freigabe von E2 angesehen; E2a wäre damit auch nicht mehr als vorab festgelegtes Experiment möglich.

**Ersatz: hergeleitete Schranke (Belegtyp C, aus E0 gezählt, nicht simuliert; `scripts/ff21_beobachtbarkeit.py`, `output/ff21/ff21_einzelunterdrueckung.csv`).** Für jede konsistente Zielentscheidung der Detektorzellen (OOF) wird gezählt, was nach Wegfall ihres A3-Nachweises im Fenster [−0,5; +1,5] s läge und ob IDS1 sich enthielte. Ergebnis LR × Detektor, 113 Entscheidungen:
- IDS0 und IDS0_naiv würden 110 melden. 3 Öffnen würden durch die Zustellung der induzierten Erschütterung 1,19–1,26 s danach gedeckt (Maskierung durch den klassenagnostischen Abgleich).
- IDS1 würde 108 melden und sich zusätzlich 2-mal enthalten (`funk:luecke`).
- Oracle × Detektor, 115 Entscheidungen: dieselben 3 Maskierungen und 2 Enthaltungen.

**Analytische Ergänzung (Lage der Unterdrückung).**
- Unterbleibt die Zustellung **vor** dem Messpunkt (der Controller sendet nicht), fehlt der Block auf eth0: meldbar wie oben.
- Geht die Meldung **hinter** dem Messpunkt verloren (auf dem Pi, beim Client), sieht eth0 den Block, und der Abgleich entscheidet `konsistent`. Das ist passiv nicht unterscheidbar (E1-Pilot: Sendung in eine bereits geschlossene Verbindung; `FF2_MACHBARKEIT_EVENT_INTERCEPTION_2026-10-17.md`).

**Sprachregel.** Berichtet wird „bei normalem Pfad wäre eine vor dem Messpunkt fehlende Einzelzustellung in E0 in 110 von 113 Fällen gemeldet worden; 3 Fälle werden durch eine Folgemeldung im Fenster gedeckt“, als hergeleitete Schranke. **Nicht** berichtet werden eine Erkennungsrate realer Unterdrückung, eine Angriffserkennung oder ein experimenteller Nachweis. Die Lücke „Einzelunterdrückung empirisch“ bleibt offen und wird als Grenze von FF2 genannt.
