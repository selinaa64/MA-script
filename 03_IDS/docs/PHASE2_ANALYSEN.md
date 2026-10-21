# Phase 2 – Explorative Datenanalysen (Stand 20.10.2026)

Explorativ: Befunde dieser Datei dürfen Regeln, Merkmale oder Schwellen nur mit neuer Spezifikationsversion beeinflussen; die berührten Daten (alle 43 Entwicklungsruns bzw. die 27 B/D-Runs) wären dann Entwicklungsdaten und kein unabhängiger Nachweis derselben Entscheidung. Keine eingefrorene Regel wurde geändert. Skripte: `03_IDS/scripts/phase2_statusreports.py`, `phase2_a3_nutzlast.py`; Ausgaben: `03_IDS/output/phase2/`. [V] = heute berechnet.

## 0. Korrekturprotokoll zu Phase 1 (Prüfung der fünf Hinweise)

| Nr | Hinweis | Prüfung | Urteil | Änderung |
|---|---|---|---|---|
| 1 | `MA_STATUS.md` nannte den Abonnementverfall einen „realen Nichtzustellungsfall“ | Belegt ist nur: Fehlerantworten `-32001` ab 23,99 h und 8444-Verkehr im 1,33-s-Takt (Client-Log, eth0). Keine Sensormeldung fiel in diese Phase; Nichtzustellung ist Hypothese H7-b. | **bestätigt** | `MA_STATUS.md`: „Fehlerzustand mit vermuteter Nichtzustellung (bis E7 Hypothese)“; `DOKU_FF2.md` A/E entsprechend |
| 2 | „92,5 s Fehlerschleife bei 2 939 Fehlerantworten im 1,33-s-Takt“ | Zwei Bezugsfenster: Im Gültigkeitsfenster der eth0-Aufnahme (endet 86 398 s) liegen 92,5 s der Schleife mit **74** Fehlerantworten (73 A3-Kandidaten 1630 im Sonderintervall); das Client-Log lief 62 min weiter bis zum Prozessende (25,02 h) und enthält insgesamt 2 939 Fehlerantworten [V]. | **bestätigt** | `THESIS_ABGLEICH_KAP45.md` Zeile 2 korrigiert; `FALLBEISPIELE.md` Fall 4 präzisiert |
| 3 | `abb_counter_latenz` zeigt Erkennungslatenz? | Die Abbildung zeigt den Abstand zwischen dem letzten beobachteten und dem nächsten Datenframe des Knotens; der Verlust liegt irgendwo dazwischen. Das ist eine **obere Schranke** der Erkennungslatenz, keine Latenz. Nur im Fall E-W-D run01 ist der Verlustzeitpunkt aus der API-Referenz bekannt (+2,2 s nach dem Schließen) → tatsächliche Latenz 30,0 s bei Schranke 32,2 s. | **bestätigt** | Achsenbeschriftung und Titel geändert (`make_thesis_material.py`), Text in `DOKU_FF2.md` C/G |
| 4 | `abb_e0_bewertung` vermischt Entscheidungsausgänge mit Fällen ohne Entscheidung | Die Balken stapelten `a1_fehlen` (keine Entscheidung, Population Sensormeldungen) auf die Bewertung der Entscheidungen (Population Roots mit Alert). | **bestätigt** | Abbildung in zwei Tafeln getrennt: links Entscheidungen nach Bewertung, rechts die 117 Sensormeldungen nach Stufe der Kette (Fehlerbilanz) |
| 5 | „0 Fehlauslösungen“ gilt für die ganze Zeit oder nur für Lückenmetriken? | Bisher nur Lückenmetriken (Abstände aufeinanderfolgender Pakete) und 10-s-Bins ab Run-Beginn. Neue Zeitanteilsauswertung des Indikatorzustands über die gesamte Laufzeit (`zustand.fehlausloesung`, Spalten `zeit_*`): `a3_pfad = inaktiv` nur in der Startphase vor dem ersten 8444-Aufbau (2,1–30,4 s je Run, Summe 0 s danach); `eth0_still`/`a2_luecke` ebenso nur vor dem ersten Paket (≤ 9,6 s); **Fehlerschleife 89,9 s in B-LONG (Verfall) und 21,3 s in E-W-B run01**: dort liegen vier 8444-Aufbauten in 7 s (45,1 / 46,3 / 47,6 / 52,0 s), weil jede zugestellte Meldung die Long-Poll-Verbindung beendet und der Client sofort neu aufbaut (Öffnen 45,0 s, Erschütterung +2,5 s, Schließen +6,9 s). Ein Zustellburst erzeugt dieselbe SYN-Rate wie die Fehlerschleife. Keine Entscheidung war betroffen (alle 205 `t_dec` mit `aktiv`). | **teilweise bestätigt** (Aussage war nur für Lückenmetriken und Entscheidungszeitpunkte richtig) | `e0_indikatoren.csv` um Zeitanteile ergänzt; Tests ergänzt; `tab_indikatoren.tex` auf Zeitanteile umgestellt; Spezifikation v1 Abschn. 6 um die bekannte Fehlauslösung ergänzt (Regel unverändert) |

---

## 1. Analyse 1 – Statusreports ohne Zustandswechsel

**Fragestellung.** Welche 52-B-Datenframes der Sensoren entsprechen keinem Statuswechsel, woher kommen sie, und kann ein passiver Beobachter sie von Ereignismeldungen trennen? Bezug: FF1.1 (Hintergrundverkehr als Fehlerquelle), FF2.3 (einzige A1-Fehlalarmquelle der Kette, 14 von 15 Alarmen auf E0).

**Vorhandenes Wissen.** 18 2-h-Berichte in den Langzeit-Baselines (FF1, Signatur `K>C:52 C>K:43`, alle als `shock` gemeldet); 2 Alerts „ohne Referenz“ in E-M-B; Taktkatalog (46-B-Check-in 1 620,3 s). Neu: Herkunft über Aufnahmen hinweg, Kopplung an den letzten Statuswechsel, Rückstellspur als passive Unterscheidung.

**Daten und Methode.** Alle Datenframes Knoten → Koordinator beider Sensoren in den 43 Entwicklungsruns (Profil ohne Schlüssel), Statuswechsel aus `zigbee_events.csv`, Rollen aus `kandidaten_gt.csv`, LR-Vorhersagen; Abstände über Aufnahmen hinweg mit absoluten Zeiten; Rückstellspur = 52-B-Frame desselben Knotens 29–35 s nach einem Root.

**Ergebnisse [V]** (`sr_frames_je_laenge.csv`, `sr_52b_ohne_wechsel.csv`, `sr_rueckstellspur.csv`, `abb_statusreports.pdf`):

| Befund | Zahl |
|---|---|
| 52-B-Frames Kontaktsensor | 358: 337 mit Statuswechsel, **21 ohne** |
| davon in Langzeit-Baselines mit Abstand exakt 7 201,3 s zum vorherigen 52-B-Frame | 16 (B-LONG 11 Intervalle, B-LONG-A 5); Periode über 24 h stabil auf ±0,1 s |
| davon in Ereignisruns | 3: E-M-B run03 (676,8 s), E-M-B run04 (352,3 s), E-W-D run01 (655,1 s) |
| E-W-D run01 655,1 s | Rückstellreport `NO_VIBRATION` nach dem **verlorenen** Erschütterungsframe (Counter 46622 fehlt); die Referenz sah keinen Wechsel, physisch ist es einer. Kein Statusreport ohne Wechsel. |
| Erster 2-h-Bericht in B-LONG-A | 21 601,4 s = **2,9997 Perioden** nach dem letzten Statuswechsel des Sensors (Schließen E-W-C run02, gleicher Tag) |
| Erste Berichte in B-LONG, E-M-B run03/run04 | 22,64 / 20,90 / 18,26 Perioden nach dem letzten aufgezeichneten Report; dazwischen liegen Tage ohne Aufzeichnung (nicht prüfbar) |
| 46-B-Frames Kontaktsensor | 103, Abstand 1 620,3 s, nie Kandidat (Längenregel 52 B); Phase unabhängig vom 2-h-Bericht (Verhältnis 4,444) |
| Bewegungsmelder 52 B | 50 mit Wechsel (MOTION) + 49 ohne: zweiter Frame jeder Bewegungsmeldung ≈ 3,6 s später (`folge_motion_2`, R1-Follow-up, kein Root) |
| Rückstellspur bei LR-Alert `shock` | eigenständige Erschütterungen 66/67 mit 52-B-Frame 29–35 s später; 2-h-Berichte **0/17**; Statusreports ohne Wechsel **0/3**; Rückstellungen (als shock gemeldet) 11/110 |

**Interpretation.** Die 52-B-Reports ohne Wechsel des Kontaktsensors sind ein **periodischer Bericht, dessen Zähler bei jedem Statusreport neu startet**: In Aufnahmen ohne Ereignisse exakt alle 7 201,3 s; nach dem letzten Ereignis eines Tages erscheint der erste Bericht nach einer ganzen Zahl von Perioden (B-LONG-A: 3,000). Die 2-h-Berichte in B-LONG und die beiden E-M-B-Fälle sind derselbe Mechanismus (ein Bericht nach 2 h ohne Statuswechsel), nicht zwei Fehlerquellen. Der Bericht trägt die Primärsignatur einer Ereignismeldung und ist im Merkmalsraum (13 Merkmale) von einer eigenständigen Erschütterung ohne Folgeframe nicht trennbar (LR `shock`, p 0,58–0,59). Passiv unterscheidbar ist er nur rückblickend: eine echte Erschütterung wird nach ≈ 30 s zurückgesetzt (66/67 mit 52-B-Frame nach 29–35 s), der Bericht nie (0/20). Das Bosch-Verhalten (Rückstellzeit) liefert damit eine Spur mit ≈ 35 s Latenz, die B1 bereits implizit nutzt (Rückstellung unterdrücken), aber nicht umgekehrt (Alert ohne Rückstellung nachträglich entwerten).

**Limitationen, alternative Erklärungen.** Cluster/Attribut des Reports (Supervision, Attributbericht) ist ohne Schlüssel nicht bestimmbar; die ZCL erlaubt periodische Zone-Status-Meldungen (FF1-Abschluss, 8.2.2.1.1.3.1). Der Neustart des Zählers ist mit einem sauberen Fall belegt (B-LONG-A); die übrigen Fälle sind wegen Aufzeichnungslücken nicht prüfbar. Ob der Zähler auch durch 46-B-Check-ins beeinflusst wird, ist nicht untersucht (Phase unabhängig). Die Rückstellspur gilt für Erschütterungen; eine Erschütterung während aktiven Zustands erzeugt keinen Frame und keine eigene Rückstellung (FF1.1), daher ist die Spur nicht umkehrbar.

**Folgen.** FF1.1: Hintergrundverkehr als Fehlerquelle ist auf einen Mechanismus zurückführbar (periodischer Bericht nach 2 h Ruhe); Fehlalarmrate der Kette = Rate dieser Berichte = 1 je 2 h Sensorruhe, nur in Leerlaufphasen, nie bei dichten Ereignissen. FF2.3: alle A1-Fehlalarme auf E0 sind dieser Mechanismus; für die Bewertung bleibt die Kategorie `unbegruendet_a1_fehlalarm`. Mögliche Konsequenz (nur als Vorschlag, Regel eingefroren): eine rückblickende Entwertung von `shock`-Alerts ohne Rückstellung binnen 35 s würde auf E0 alle 20 Berichte, aber auch 1 von 67 echten Erschütterungen treffen; als Spezifikation v2 zu diskutieren, mit E0 als Entwicklungsdaten.

**Konsequenzen für E1/E7.** In 15-min-Läufen ist ein 2-h-Bericht nur zu erwarten, wenn der Sensor ≥ 2 h still war (vor dem ersten Ereignis); im Protokoll ist zu notieren, wann der Sensor zuletzt einen Statuswechsel hatte. E7-Vorlauf 24 h ohne Ereignisse erzeugt 11–12 Berichte (keine Zustellung → IDS0 Alarm, A1-Fehlalarm) – als Nullkontrolle brauchbar, aber getrennt von den Verfallsentscheidungen zu zählen.

**Beispiel.** B-LONG 7 053,1 s: 52-B-Frame des Kontaktsensors, 43-B-Antwort nach 0,5 s, 9 Polls; kein API-Eintrag; nächster 52-B-Frame genau 7 201,4 s später, kein Frame nach 29–35 s. E-S-B run01 Erschütterung: 52-B-Frame, 43-B-Antwort, nach 30,0 s 52-B-Rückstellframe (`NO_VIBRATION`), API-Einträge für beide.

---

## 2. Analyse 2 – A3-Nutzlastlängen und +781-B-Verschmelzung

**Fragestellung.** Unter welchen Bedingungen ist die Nutzlast eines A3-Zustellblocks um 781 B größer als die Basisnutzlast der Meldung (1785 = 1004 + 781 usw.)? Hängt das am Abonnementbeginn oder am Long-Poll-Zyklus? Bezug: FF2.3 (A3-Nutzlasttabelle, Fall 3 der Fallbeispiele), FF1.2 (A3-Latenz), E7 (jeder Lauf beginnt mit neuem Abonnement).

**Vorhandenes Wissen.** Leerlaufzyklus `4226|1551 > 781|1457 > 787|31` alle 31,31 s; Ereignisantwort als dritter Block (1004/1006/1037/1054/1060); „+781-B-Blöcke 0,4–1,1 s später“ (`problem_b_a3.md`); Tabelle enthält 1818/1835/1841, nicht 1785/1787. Neu: Zyklusphase jedes Kandidaten.

**Daten und Methode.** 314 A3-Kandidaten der 27 B/D-Runs (235 in Ereignisruns), Blockfolge aus `kandidaten_roh.csv`, Zyklusphase = Blockbeginn minus letzter 8444-SYN des Clients (eth0), Zyklusnummer seit Client-Start.

**Ergebnisse [V]** (`a3_nutzlast.csv`, `a3_nutzlast_zusammenfassung.csv`, `abb_a3_phase.pdf`):

| Befund | Zahl |
|---|---|
| Kandidaten in Ereignisruns mit 2 Blöcken (`4226\|1551 > neu X\|1488`) | 28, alle mit Nutzlast = Basis + 781 (18 restore 1835, 8 shock 1841, 1 motion 1818, 1 open 1785) |
| mit 3 Blöcken (`… > 781\|1457 > neu X\|31`) | 207, alle Basisnutzlast (außer 1 unbekannt) |
| Zyklusphase der 2-Block-Fälle | **1,035–1,048 s** nach dem SYN (alle 28) |
| Zyklusphase der 3-Block-Fälle | 1,386–31,1 s, Median 14,6 s; **keiner unter 1,2 s** |
| +781-Fälle im ersten Zyklus nach Client-Start | 0 von 9 Kandidaten des ersten Zyklus |
| Anteil verschmolzen je Meldungsart | restore 18/72 (25 %), shock 8/72 (11 %), motion 1/30, open 1/30, close 0/30 |

**Interpretation.** Der Zyklus beginnt mit dem Verbindungsaufbau (SYN, TLS `4226|1551`); etwa 1,04 s danach tauscht der Client die Anfrage und erhält den 781-B-Block. Trifft eine Meldung beim Controller ein, bevor dieser Austausch abgeschlossen ist, wird ihre Antwort mit dem 781-B-Block verschmolzen (Nutzlast + 781, Blockfolge mit zwei Blöcken, Kandidatenbeginn fest bei ≈ 1,04 s). Das hängt allein an der Zyklusphase, nicht am Abonnementbeginn (erste Zyklen nie betroffen). Rückstellungen sind überproportional betroffen, weil die Rückstellung ≈ 30,0 s nach der Erschütterungsmeldung kommt, die Zustellung der Erschütterung den Zyklus neu gestartet hat und der 30-s-Long-Poll-Timeout fast gleichzeitig abläuft: die Rückstellung fällt systematisch in das Aufbaufenster des Folgezyklus. Die Verschmelzung verschiebt den Kandidatenbeginn gegenüber dem Funkframe auf bis zu 1,1 s (Fall 3) und erklärt die obere Grenze des Fensters +1,5 s.

**Limitationen.** Die Bedeutung der Blöcke (Anfrage/Antwort, TLS-Records) ist aus Metadaten abgeleitet, nicht aus Klartext; die exakte Grenze des Aufbaufensters (≈ 1,0–1,4 s) ist aus 28 Fällen geschätzt; ein Client mit anderer Taktung verschiebt alles. Die Tabellenregel (keine abgeleiteten Nutzlasten) stammt aus FF1 und bleibt; ihre Kosten auf E0: 1 von 117 Zielen (1785).

**Folgen.** FF2.3: `a3_nur_unknown` ist ein Zuordnungs-/Nutzlastfehler mit bekanntem Mechanismus, kein Detektorausfall. FF2.2: ein Alarm durch tabellenfremde Nutzlast ist unbegründet, aber systematisch vorhersagbar (Phase ≈ 1,04 s). E7: Das neue Abonnement selbst erzeugt keine +781-Fälle; die Fehlerschleife (1630 B, alle 1,33 s) ist eine andere Blockfolge. Spezifikation v2 (nicht jetzt): Tabelle um Basis + 781 für open/close erweitern wäre mechanistisch begründet, hätte aber E0 als Entwicklungsdaten; als Sensitivität zu berichten.

**Beispiel.** E-W-B run01: Zyklus-SYN bei 45,1 s; Öffnen (Funkframe) 45,0 s; Zustellblock beginnt 46,1 s (Phase 1,035 s) mit 1785 B = 1004 + 781 und zwei Blöcken; API-Klartext um 46,3 s. Zum Vergleich E-W-B run02 Öffnen 160,9 s in Zyklusphase 14 s: drei Blöcke, 1004 B, Kandidatenbeginn 0,01 s vor dem Funkframe (Pi-Uhr).

---

## 3. Weitere sinnvolle Analysen (Plan vom 20.10. ist in `MASTERARBEIT_RESTPLAN.md` Abschnitt F übernommen)

1. Prio 5 Funklücken: alle 12 Lücken mit Koordinator-Waisen und Zensierung; Latenzschranken je Fall (ersetzt E4-Entscheidung).
2. Prio 4 Rückstelltiming: Verteilung 29,9999–33,52 s, Verlängerung durch Folge-Erschütterung; Kopplung an den 30-s-Long-Poll-Timeout (neuer Befund aus Analyse 2).
3. Prio 3 Ereignisabstände/Poll-Ketten (Rastereffekte außerhalb der 5-s-Stufe).
4. Prio 8 Datenqualität/Firmware-Tabelle für Kapitel 4.
