# FF2 – Methodische Schlussprüfung und Freigabeentscheidung (19./20.10.2026)

Auftrag: „Unabhängige methodische Schlussprüfung und wissenschaftlich abgesicherte Umsetzung von FF2“, Phase A. Grundlage: `berichte/FF2_KRITISCHE_GEGENPRUEFUNG_UND_FINALER_PLAN.md`, Repository `02_BL_events/`, Herstellerdokumentation (Bosch Smart Home Local API, Best Practice). Kennzeichnung: [V] nachgewiesener Sachverhalt (Datei gelesen, Zahl heute berechnet), [C] aus Code abgeleitete Erwartung, [H] experimentell prüfbare Hypothese, [I] wissenschaftliche Interpretation, [L] erforderlicher Literaturnachweis (ChatGPT), [Hersteller] Herstellerdokumentation, keine wissenschaftliche Literatur.

---

## 1. Gegenprüfung der neuen Kritikpunkte

### A1 – E7, Verfall des Long-Poll-Abonnements

| Teilfrage | Befund | Einstufung |
|---|---|---|
| Was zeigt das Client-Log? | B-LONG `longpoll_events_baseline.jsonl`: 5 701 Antworten in 25,02 h; ab 86 370 s nach der ersten Antwort ausschließlich `{"code": -32001, "message": "No subscription with id: g5891k2l2-77"}` im 1,33-s-Takt, 2 939 Stück bis zum Ende; davor 4 Antworten mit Ergebnis (Systemmeldungen), sonst leere Ergebnisse im 31,3-s-Takt. | [V] |
| Wann wurde das Abonnement angelegt? | `start_longpoll.sh`: genau ein `RE/subscribe` vor der Schleife, dann `RE/longPoll` mit 30 s Server-Timeout; der erste Zyklus endet ≤ 31,3 s nach dem Subscribe. B-LONG: erste Antwort 62,7 s vor dem ersten eth0-Paket; das Subscribe liegt damit 62,7 bis 94 s vor Aufnahmebeginn. Für B-LONG existiert kein Prozess-Log; für die Ereignisruns steht die Subscription-ID im Prozess-Log, ohne Zeitstempel. **Der exakte Subscribe-Zeitpunkt ist aus den vorhandenen Daten nur auf ±31 s bestimmbar.** In E7 wird er aus dem Prozess-Log mit Zeitstempel protokolliert (Aufnahmeplan). | [V] |
| Beginn nach der dokumentierten Gültigkeitsdauer? | Erste Fehlerantwort 86 370 s = 23,99 h nach dem ersten Zyklus, also 24,00 h ± 0,01 h nach dem Subscribe. Herstellerdokumentation: „every subscription has a maximum age of 24 hours and an inactivity timeout of 5 minutes“; „A long-poll request will fail after the corresponding subscription ID has expired. Re-subscribing and then using the new subscription ID solves this.“ | [V] + [Hersteller] |
| Alternative Ursachen? | Inaktivitätstimeout (5 min) ausgeschlossen: Zyklen liefen lückenlos (Maximum 31,4 s). Controller-Neustart/Update: das Update-Download-Intervall lag bei 27 954 s, Aktivierung am 26.08.; kein Hinweis um 86 305 s. Netzproblem: 443-Lebenszeichen ohne Lücke, 8444-Aufbauten ohne Lücke. Verbleibende Alternative: unbekannter serverseitiger Fehler mit derselben Meldung; nicht ausschließbar, aber unwahrscheinlich bei exakt 24,0 h. | [V]/[I] |
| Folgen laut Dokumentation? | Anfragen mit verfallener ID scheitern. Die Aussage „der Controller hält alle Informationen für den Client bis zur nächsten Long-Poll-Anfrage“ gilt für gültige Abonnements; zur Zustellung an eine verfallene ID sagt die Dokumentation nichts. Eine Drittbibliothek (gladys-bosch-shc) macht nach Erneuerung einen vollständigen Lesevorgang, „so the events of the gap are not lost“ – ein Indiz, dass Ereignisse im Verfall nicht nachgeliefert werden, aber kein Hersteller- oder Literaturnachweis. | [Hersteller]/[I] |
| Welche Größen sind unabhängig nachweisbar? | (1) TCP/TLS-Verkehr: eth0 [V]. (2) API-Antwort erfolgreich/fehlerhaft: Client-Log [V]. (3) Abonnementzustand: nur indirekt über (2) und das Alter seit Subscribe (Prozess-Log) [V]. (4) Ereigniszustellung an den Client: Client-Log `result` [V]. (5) Ereignisverarbeitung im Controller: **nicht beobachtbar**; der Funkframe belegt nur die Meldung des Sensors an den Controller, der 43-B-Antwortframe des Koordinators den Empfang auf Funkebene [V]. | |
| Kann E7 eine reale fehlende Zustellung belegen? | Ja für die Zustellung an diesen Client (Größe 4), nicht für die Verarbeitung im Controller (Größe 5). Die Nichtzustellung hat eine legitime, clientseitig verursachte Ursache (verfallene Session). Sie ist eine reale ausbleibende lokale Zustellung bei beobachteter Funkmeldung, also eine Inkonsistenz im Sinne der Thesis-Definition („Inkonsistenzen zwischen aus … Metadaten rekonstruierten Sensorereignissen“), aber kein Verlust im Controller. Vor E7 ist H7-b eine Hypothese; ChatGPTs Warnung ist berechtigt und wird übernommen: bis E7 heißt es „erwartete Nichtzustellung“. | **Bestätigt** (Warnung), [H] |
| Zulässige Schlüsse | H7-b bestätigt: „Während eines verfallenen Abonnements erreichen Sensormeldungen den Client nicht, obwohl Funkmeldung und 8444-Verkehr vorliegen; ein Abgleich, der jeden Block als Zustellung zählt (IDS0_naiv), übersieht das; der Qualitätsarm (IDS1) enthält sich; nur die Nutzlasttabelle (IDS0) meldet.“ H7-b widerlegt: „Fehlerantworten und Ergebnisse treten gemischt auf; der Pfad ist trotz Fehlerschleife tragfähig; die Enthaltung von IDS1 ist dort unbegründet.“ Beides beantwortet FF2.2. Unzulässig: „Angriff“, „Controller unterdrückt“. | [I] |

**Kontrollbedingungen (ChatGPT-Vorschlag gültig / verfallen / erneuert):** Bestätigt und übernommen. Technisch realisierbar mit dem vorhandenen Client (Neustart = neues Subscribe). Die Erneuerung erhöht die interne Validität, weil sie Reversibilität zeigt und die Nachlieferungsfrage (H7-d) beantwortet; alle drei Zustände liegen im selben Lauf (gleiche Hardware, Firmware, Uhren, Bediener). Zu kontrollieren: Haltezeiten ≥ 60 s (kein Erschütterungszustand, keine Poll-Überlappung; FF1-Befunde), Ereignisabstand ≥ 90 s, Bewegungsmelder-Sperrzeit (~180 s), keine Sniffer-Lücke im Verfallsfenster (Ausschlusskriterium), Vorlauf ohne Capture (Drift). Verspätete oder nachgelieferte Meldungen: Zustellung bis +60 s zählt als `verspaetet` (Zustellung ja); Meldungen nach Re-Subscribe werden getrennt als `nachgeliefert` gezählt, nie als Zustellung im Fenster. Versuchsplan: `03_IDS/docs/AUFNAHMEPLAN_E1_E7.md`. Zwei Läufe sind notwendig, weil ein Lauf durch ein Ausschlusskriterium (Transportfehler → Skriptende, Sniffer-Lücke) entfallen kann; mehr Läufe erhöhen die Aussagekraft nicht wesentlich, weil die Zustände deterministisch sind (Fallstudie).

### A2 – Bewertungsmodell IDS0/IDS1

| Frage | Befund |
|---|---|
| Logischer Widerspruch? | Nein. „Korrekte Enthaltung“ und „übersehene Inkonsistenz“ bewerten dieselbe Entscheidung auf zwei Ebenen: Ebene Beobachtungsqualität (hat IDS1 den Pfadzustand richtig beurteilt? Referenz: Client-Log) und Ebene Inkonsistenzerkennung (wurde eine unabhängig bestätigte Nichtzustellung alarmiert? Referenz: Zustellung). Ein Widerspruch entstünde nur, wenn eine Kategorie beide Ebenen in einem Wort zusammenfasst. In Spezifikation v1 ist jede Dimension eigene Kennzahl; die Kategorie `enthaltung_korrekt` setzt `ref_pfad ∈ {gestoppt, unzuverlaessig}` **und** `ref_zustellung = nein` voraus und wird in E7 zusätzlich als „übersehene reale Inkonsistenz durch Enthaltung“ in der Dimension Informationsverlust gezählt (`uebersehen_durch_enthaltung` gilt nur bei verfügbarem Pfad; der E7-Fall erscheint in Dimension 4 über die Zustellungsreferenz). | **Teilweise bestätigt** (Definitionen mussten getrennt werden; kein Widerspruch) |
| Fünf Dimensionen (Spezifikation v1, Abschn. 8) | (1) Beobachtungsqualität: Übereinstimmung Indikator ↔ Client-Log je Entscheidung (Fehlauslösung, Latenz). (2) Inkonsistenzerkennung: begründete Alarme / (begründete + übersehene + übersehene durch Enthaltung) bei `ref_zustellung = nein`. (3) Entscheidbarkeit: Anteil `nicht_entscheidbar` an Entscheidungen. (4) Informationsverlust: Zahl der Entscheidungen mit `ref_zustellung = nein` und Ausgang ≠ Alarm, getrennt nach `ref_pfad`. (5) Fehlalarme: unbegründete Alarme je Exposition, nach Ursache (A1-Fehlalarm, Zustellung vorhanden, Rückstellung). Keine Dimension nutzt einen Indikator als Referenz. | |
| Was gilt nicht automatisch | Weniger Alarme ≠ besser: (5) wird nur zusammen mit (2) und (4) berichtet. Mehr Enthaltung ≠ besser: (3) nur mit `enthaltung_unbegruendet`. Fehlende Zustellung ≠ Angriff: Kategorien tragen die Ursache (Pfad gestoppt, unzuverlässig, synthetisch). Enthaltung bei realer Nichtzustellung ist nicht grundsätzlich falsch: sie ist korrekt in Dimension 1, Verlust in Dimension 4; welche Dimension zählt, legt das Detektionsziel fest (G-1: Ziel ist Alarmierung bei ausbleibender Zustellung an tragfähigem Pfad; bei nicht tragfähigem Pfad ist Enthaltung das Ziel, der Verlust wird ausgewiesen). | |
| Trade-off als Kern von FF2.2 | Ja [I]: Der Beitrag ist die Lage von IDS0 und IDS1 im Dreieck Alarmierung – korrekte Enthaltung – Übersehen, unter E0 (identisch), E1 (Verschiebung Alarm → Enthaltung nach der Latenz) und E7 (Enthaltung gegen begründeten Alarm). Gültig auch bei schlechterem IDS1: „Der Qualitätsarm verdeckt x reale Nichtzustellungen“ ist ein Ergebnis zu FF2.2. Festgelegt vor jeder Ergebnisauswahl: Spezifikation v1 (eingefroren). | |

### A3 – Funkbeobachtungsverlust und E4

| Frage | Befund | Einstufung |
|---|---|---|
| Zwei Fehlerarten? | Ja, und sie waren im letzten Bericht vermischt. Fall 1 (vollständiger Sniffer-Ausfall): im Ausfall wird **nichts** aufgezeichnet, weder Sensor- noch Koordinatorframes; passiv bleibt nur die spätere Counter-Lücke. Fall 2 (selektiver Verlust einzelner Frames): Koordinatorframes bleiben sichtbar. Die natürlichen Lücken sind Fall 2 (je 1 Frame fehlt, Koordinatorantwort sichtbar; E-W-D run01, B-B run01, B-LONG 62 550 s). | **Bestätigt** |
| Koordinatorantwort ohne Sensorframe als Spur | Mit 1-s-Regel 104 „Waisen“ in 27 Runs, überwiegend 49-B-Antworten auf Check-ins des Kontaktsensors (alle ≈ 1 620 s); mit 10-s-Regel und ohne Aufnahmebeginn 4 Waisen, **alle** in GT-Counter-Lücken (B-B run01 43 B; B-LONG 62 550 s 43 + 48 B; 49 B). Die 10-s-Regel übersieht aber E-W-D run01 (Verlust 2,5 s nach dem Schließen). 43-B-Waisen mit 1-s-Regel: 5, davon 3 in Lücken, 1 am Aufnahmebeginn, 1 unerklärt (B-B run01, 791 s). Die „Erkennbarkeit nach 2–3 s“ gilt nur für Fall 2 und nur mit einer Heuristik, deren Fehlalarmrate im Normalbetrieb je nach Regel 0 bis 100 Fälle beträgt; sie bleibt experimentelle Zusatzspur, nicht Indikator der Spezifikation v1. | **Teilweise bestätigt** (Spur existiert, ist aber szenario- und regelabhängig) |
| Counter-Sprung: Latenz | Sichtbar erst beim nächsten Datenframe des Knotens: in den 11 natürlichen Fällen 0,5 s bis 479 s (Median 10 s); im Leerlauf des Kontaktsensors bis 1 620 s (Check-in). Bei Aufzeichnungsende ohne Folgeframe bleibt die Lücke unsichtbar (zensiert); zu berichten als „nicht erkennbar bis Aufnahmeende“. | [V] |
| Verwendung für vergangene Entscheidungen? | Nein. `a1_funk` kann nur Entscheidungen nach dem Sichtbarwerden beeinflussen (60 s); die Ereignisse im Verlust sind aus der Entscheidungspopulation verschwunden (kein A1-Root). Sichtbar bleiben sie nur als A3-Ereignis ohne A1-Root (vor der Follow-up-Regel) – im Fall E-W-D run01 vorhanden (Nutzlast 1060 bei 624,97 s) [V]. | |
| Was ist zeitnah erkennbar, was rückblickend, was unsichtbar? | Zeitnah: nichts sicher (Waisen-Heuristik unsicher). Rückblickend: Counter-Sprung (Fall 1 und 2), A3 ohne A1 (nur mit Client). Unsichtbar: Verlust ohne Folgeframe bis Aufnahmeende; Verlust des Koordinatorframes allein; fehlende Sensormeldung (aktiver Erschütterungszustand) und Sensor offline. | [V]/[C] |
| E4 nötig? | **Nicht zwingend.** Ein kontrollierter Sniffer-Stopp (Fall 1) liefert nur, was die 11 natürlichen Fälle schon zeigen (Counter-Sprung beim nächsten Frame, A3 ohne A1), unter bekannter Zeitlinie. Zusätzlicher Gewinn: Latenzmessung bei bekanntem Beginn und Prüfung, ob der Sniffer nach Neustart die Uhr neu setzt (Zeitbasis). Für FF2.1 reichen die natürlichen Fälle plus der vollständig belegte Verlust E-W-D run01 als Fallstudie; E4 wird als optional eingestuft, mit Priorität hinter E7 und E1. | [I] |

### A4 – Weitere Probleme (eigene Suche)

| Nr | Problem | Befund | Einstufung |
|---|---|---|---|
| P1 | **Nutzlasttabelle aus allen Entwicklungsruns in IDS0/IDS1** | Die Tabelle (`holdout/artefakte/a3_tabelle_primary.csv`) wurde für den Holdout aus allen 43 Entwicklungsruns gelernt. Ihre Verwendung auf E0 ist In-sample (die A3-Klassifikation auf E0 ist nicht mehr OOF); auf E1/E7 ist sie unabhängig. Für den Auftretensabgleich zählt nur „bekannt/unbekannt“; In-sample bedeutet hier: ein in E0 beobachteter Zustellblock ist per Konstruktion bekannt, außer bei +781-B-Verschiebung (1785). Folge: Die E0-Zahl „1 unbegründeter Alarm durch tabellenfremde Nutzlast“ ist eher zu klein geschätzt; E1/E7 zeigen den echten Wert. **Beide Varianten nutzen dieselbe Tabelle; der Oracle-Vergleich bleibt fair, weil die Tabelle nur die A3-Detektor-Zellen betrifft und dort für IDS0 und IDS1 identisch ist.** Als Grenze dokumentiert (Spezifikation v1, Abschn. 3). | nachgewiesen, dokumentiert |
| P2 | **+781-B-Verschiebung erzeugt tabellenfremde Zustellblöcke** | E-W-B run01, Öffnen: Zustellblock 1785 B = 1004 + 781 B, 1,11 s nach dem Root; IDS0 (tabellenbekannt) → unbegründeter Alarm, IDS0_naiv → richtig [V]. Die eingefrorene A3-Regel lehnt „bekannte Nutzlast + 781 B“ ausdrücklich ab (`regeln_a3.py`). Kosten der Tabellenregel in E0: 1 von 117. Alternative (nicht gewählt, da Regel eingefroren): Tabelle um +781-Varianten erweitern; würde eine Regel an E0 nachstellen. Wird berichtet, nicht korrigiert. | nachgewiesen |
| P3 | **Klassenkonflikt-Zählung** enthält Rückstellungen | 11 Rückstellungen mit A1-Alert (als shock) treffen auf A3 `restore` → Konflikt; die Zahl 29 für Classifier×Detektor besteht aus 16 Zielverwechslungen, 11 Rückstellungs-Konflikten, 2 weiteren. Für FF2.3 getrennt auszuweisen (Fehlerbilanz tut das: 16 `a1_klasse_falsch`). | korrigiert in der Interpretation |
| P4 | **Oracle-Roots: Folgeereignisse** | 68 Folgeereignisse (induzierte Erschütterungen, Rückstellungen) sind Roots ohne Alert; A1-Classifier meldet 11 Rückstellungen als Alert (shock) → unterschiedliche Entscheidungspopulationen (117 vs. 143). Das ist beabsichtigt (Fehlerfortpflanzung), aber die FP/h-Zahlen der Zellen sind deshalb nur mit gleichem Nenner (Exposition) vergleichbar, nicht je Entscheidung. | dokumentiert |
| P5 | **Zeitbasis der Oracle-Roots** | Oracle-Root-Zeit = Funkframe (Sniffer-Uhr), A3-Oracle-Zeit = Client-Empfang (Pi-Uhr); Δt Median +0,107 s, alle sicheren Anker in [−0,5; +1,3] s. Für Ereignisruns ≤ 25 min unkritisch; in B-LONG betrifft es nur Roots ohne Zustellung (2-h-Berichte). | [V], unkritisch |
| P6 | **Exposition** | FP/h bisher auf Baselines bezogen (0,462/h); mit Ereignisruns 0,483/h (15/31,06 h). Beide Nenner werden berichtet. | korrigiert |
| P7 | **Scheinverbesserung durch Enthaltung** | Auf E0 enthält sich IDS1 nie (0 von 143); auf E1 enthält es sich strukturell bei jeder Entscheidung nach der Latenz; die Dimensionen (3) und (4) werden immer mit (2) berichtet; E7 ist der Test, bei dem Enthaltung Kosten hat. | adressiert |
| P8 | **Fehlerschleifen-Kandidaten als Zustellung** | 73 Kandidaten (1630 B) in der Fehlerschleife; bei einem A1-Alert in dieser Phase würde IDS0_naiv „konsistent“ sagen. In E0 trat kein Alert in der Schleife auf (2-h-Bericht 37 s davor). IDS0 (tabellenbekannt) ist dagegen immun. | [V], Design berücksichtigt |

---

## 2. Technisch verifizierte Befunde der Umsetzung (E0, FF2.3)

Ausgeführt: `python 03_IDS/scripts/run_e0_ff23.py` (Exit 0), `python 03_IDS/tests/test_ids.py` (6 von 6 bestanden, einschließlich byteidentischer Reproduktion und unveränderter Eingaben) [V].

| Zelle | Entscheidungen | konsistent | Alarme IDS0 / IDS0_naiv | nicht entscheidbar IDS1 | unbegründete Alarme je h (31,06 h) | A1-Fehlen | Klassenkonflikt an Zielen |
|---|---|---|---|---|---|---|---|
| Oracle × Oracle | 117 | 117 | 0 / 0 | 0 | 0,000 | 0 | 0 |
| Classifier LR × Oracle | 143 | 129 | 14 / 14 | 0 | 0,451 | 2 | 16 |
| Oracle × Detektor | 117 | 116 | 1 / 0 | 0 | 0,032 | 0 | 0 |
| Classifier LR × Detektor | 143 | 128 | 15 / 14 | 0 | 0,483 | 2 | 16 |
| Classifier RF × Detektor | 150 | 135 | 15 / 14 | 0 | 0,483 | 3 | 16 + weitere |
| Classifier D7 × Detektor | 134 | 119 | 15 / 14 | 0 | 0,483 | 1 | – |

- IDS0 = IDS1 in allen 804 Entscheidungen der sechs Zellen; kein Indikator meldet in E0 einen nicht tragfähigen Pfad; Client-Log: alle 205 Entscheidungszeitpunkte mit `ref_pfad = verfuegbar` [V].
- Alle 14 Alarme der Zellen mit Classifier sind A1-Fehlalarme durch Statusreports ohne Zustandswechsel (12 2-h-Berichte, 2 Kontaktsensor-Reports in E-M-B); der 15. Alarm ist der 1785-B-Fall (P2) [V].
- Reale Nichtzustellung in E0: 0 von 117 Zielereignissen; `ref_zustellung = ja` für alle Ziel-Entscheidungen [V].
- Indikatoren: 0 Episoden `inaktiv`, `eth0_still`, `a2_luecke` in 27 Runs (Lückenmetriken); Fehlerschleife nur B-LONG (10 Fenster); 11 Counter-Sprünge passiv erkannt, identisch mit den GT-Lücken der 27 Runs [V]. **Korrektur 20.10.:** Die Zeitanteilsauswertung über die gesamte Laufzeit zeigt zusätzlich `inaktiv` in der Startphase vor dem ersten Aufbau und eine Fehlauslösung der Fehlerschleifen-Regel bei einem Zustellburst (E-W-B run01, 3,1 s); keine Entscheidung betroffen; siehe `03_IDS/docs/DOKU_FF2.md` Abschnitt E.7 (ehemals `PHASE2_ANALYSEN.md`) Abschn. 0.
- Fehlerbilanz Classifier LR × Detektor je Sensormeldung (117): 98 ok, 16 Klasse falsch, 2 A1-Fehlen, 1 `a3_nur_unknown` (die 1785-Zustellung liegt bei 1,11 s im Fenster); 0 `a3_fehlt`, 0 `a3_ausserhalb_fenster` [V]. Klassenkonflikte der Zelle gesamt 29 = 16 Zielverwechslungen + 1 unknown-Zustellblock + 11 Rückstellungen (A1: shock, A3: restore) + 1 zeitunsicheres Ziel [V].

---

## 3. Korrigierte Begriffsdefinitionen und finale Matrix

Siehe `03_IDS/docs/SPEZIFIKATION_v1.md` Abschnitte 7–9 und `03_IDS/docs/FF2_EVALUATIONSPROTOKOLL.md` Abschnitt 6; Änderungen gegenüber `FF2_KRITISCHE_GEGENPRUEFUNG…` D: (a) `enthaltung_korrekt` verlangt zusätzlich `ref_zustellung = nein`; (b) neue Kategorien `enthaltung_bei_a1_fehlalarm`, `folgeereignis_ohne_alert`, `konsistent_ohne_referenz`; (c) `verspaetet` als eigener Zustellungswert; (d) Dimension 4 (Informationsverlust) zählt alle Nichtzustellungen ohne Alarm unabhängig vom Pfadzustand.

---

## 4. Bewertung der Forschungsfragen

| FF | Lücke (laut Thesis/Synthese v3, nicht neu geprüft) | Empirisches Ziel | Operationalisierung | Experiment | Referenz | Metriken | Grenzen |
|---|---|---|---|---|---|---|---|
| FF2.1 | L2.5 Beobachtbarkeit definierter Störungen je Position (CP-IoT S. 15, HAWatcher S. 4, Dash) | passive Erkennbarkeit von Pfad- und Funkeinschränkungen, Latenz, Fehlauslösung | Indikatoren Abschn. 6 der Spezifikation; Waisen-Heuristik nur explorativ | E0 (Fehlauslösung), E1 (Stopp), E7 (Verfall), natürliche Lücken, E4 optional | Client-Log, Zeitlinien, GT-Lücken | Fehlauslösung/h, Latenz, Treffer je Störart, Ununterscheidbarkeiten | Fallstudie; Funkseite überwiegend rückblickend; Stopp ≡ OUTPUT-DROP |
| FF2.2 | L2.2 dritter Ausgang im Strom gegen „fehlend = Alarm“ (van der Aa, Pegoraro; Jiang, Sadikin, Lara) | Trade-off Alarm – Enthaltung – Übersehen | IDS0 vs. IDS1 (und IDS0_naiv) auf E0/E1/E7, Kategorien der Matrix | E0, E1, E7, E2 | Zustellung + Pfad aus Client-Log | Dimensionen (2)–(5) | E0 ohne Unterschied (Ergebnis); reale Nichtzustellung nur durch Verfall; n = 2 Läufe |
| FF2.3 | L2.3 Fehlerfortpflanzung mit Oracle-Baseline (Khan) | Differenzen zwischen Eingabezellen | vier Zellen × Varianten, disjunkte Fehlerbilanz | E0 (vorhanden), E7 | Zigbee-GT, Client-Log | Zelldifferenzen, Fehlerbilanz | Oracle×Oracle ist Nullbaseline ohne reale Inkonsistenz außer E7 |

**Einordnung:** Keine der drei Teilfragen ist im Testbed grundsätzlich unbeantwortbar. FF2.2 war bisher unzureichend operationalisiert (fehlende Alarmdefinition, E2 im Stopp, keine reale Nichtzustellung); mit E7 und der Matrix ist sie operationalisiert, der Nachweis steht aus (Hypothesen). Die Lückenzuordnung wurde nicht neu geprüft (ChatGPT).

---

## 5. Offene Rückfragen an ChatGPT

| ID | Frage |
|---|---|
| L-1 | Ist der Verfall einer Long-Poll-Subscription (clientseitiger Sitzungszustand) in der Literatur zu Event Loss / Konsistenzprüfung als legitime Nichtzustellungsursache zu werten (CP-IoT „legitime Ursachen“, HAWatcher Event-Loss-Klasse), sodass E7 „Erkennung von Inkonsistenzen“ in FF2.2 real belegt? |
| L-2 | Ist ein Null-Ergebnis im Normalbetrieb (IDS0 = IDS1 in 143 Entscheidungen) plus der mögliche Befund „Qualitätsarm verdeckt reale Nichtzustellungen“ ein anerkannter Beitrag zur Lücke L2.2 (van der Aa, Pegoraro: Umgang mit absorbierten Abweichungen)? |
| L-3 | Gilt eine rückblickende Beobachtungsqualität (Counter-Sprung beim nächsten Frame, Latenz bis 27 min) in der Literatur als Qualitätsindikator oder nur als Post-hoc-Diagnose (Sadikin, Lourme, Boranbay, HoMonit)? |
| L-4 | Sind periodische Statusreports ohne Zustandswechsel (2-h-Bericht u. a.) als Fehlalarmquelle für Ereignisinferenz dokumentiert (HoMonit, ZLeaks, IoTGaze)? |

---

## 6. Freigabeentscheidung

**Fall A: kein grundlegender Blocker.** Unabhängige Referenzen existieren für alle bewerteten Größen (Sensormeldung, Zustellung, Pfad), die Bewertung ist nichtzirkulär (Client-Log statt Indikatoren), die zentrale Behauptung ist mit E7 prüfbar und widerlegbar, und jedes Experiment hat eine Hypothese, die scheitern kann. Die Offline-Arbeiten (E0, FF2.3, Entscheider, Zustandsmodul, Referenzmodul, Tests, Spezifikation v1) wurden durchgeführt. E1 und E7 sind geplant und warten auf Freigabe; kein Vorlauf gestartet, kein Eingriff am Pi.
