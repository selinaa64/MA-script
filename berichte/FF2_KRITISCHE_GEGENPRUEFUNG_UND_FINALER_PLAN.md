# FF2 – Kritische Gegenprüfung (ChatGPT-Kritik K1–K8), zusätzliche Befunde und finaler Versuchsplan (19.10.2026)

Auftrag: „Unabhängige wissenschaftliche Gegenprüfung des FF2-Forschungsdesigns“. Grundlage: `berichte/FF2_FORSCHUNGSDESIGN_ENTSCHEIDUNG.md`, `berichte/METHODIK_AUDIT_FF1_FF2_2026-10-19.md`, `berichte/historie/IDS_PLANUNG_UND_UMSETZUNG.md` (18.10.), Forschungsfragen aus `BA-latex/content/01_einleitung.tex` (verbindlich, unverändert), Code und Daten in `02_BL_events/`. Nichts implementiert, nichts verändert. Alle Zahlen heute rein lesend aus `pipeline_output/` und `dataset/` berechnet (Scratchpad-Skripte; bei Freigabe nach `03_IDS/tests/` übertragbar). Kennzeichnung: [V] verifiziert (heute berechnet oder Datei gelesen), [P] aus Code/Doku abgeleitet, [U] unklar.

**Ergebnis in einem Satz:** Von acht Kritikpunkten sind drei bestätigt (K2, K3, K5), drei teilweise bestätigt (K1, K4, K7), zwei widerlegt (K6, K8); zusätzlich wurde ein reproduzierbarer, realer Nichtzustellungsfall gefunden (Verfall des Long-Poll-Abonnements nach 24 h), der FF2.2 in der aktuellen Breite beantwortbar machen kann und zugleich das einzige Experiment ist, das den Kernanspruch von IDS-1 widerlegen könnte.

---

## A. Unabhängiges Gesamturteil

1. **Der letzte Plan (`berichte/FF2_FORSCHUNGSDESIGN_ENTSCHEIDUNG.md`) enthielt drei Fehler, die ChatGPT richtig erkannt hat:** (a) „A1-Fehlen 29/197“ war falsch; beim Auftretensabgleich fehlen nur 2 Ziele, 27 sind Klassenverwechslungen [V]; (b) „E2 während des Client-Stopps“ ist undefiniert, weil während des Stopps keine A3-Kandidaten existieren (8444 still) [V]; (c) E3 wurde teils als Fall beschrieben, in dem IDS-1 Alarme unterdrückt; das widerspricht der verbindlichen Regel des IDS-Plans, dass A2 nie Veto ist, und ist technisch falsch, weil der lokale Pfad bei Uplink-Störungen weiterläuft (B-LONG: 2 833 8444-Aufbauten ohne Lücke > 40 s, auch während der vier natürlichen Verbindungsversuche) [V].
2. **Zwei Kritikpunkte treffen nicht zu:** Die 232 Paarungen Zigbee ↔ API bleiben mit dem IDS-Fenster [−0,5; +1,5] s bei 231 bestehen; der eine Ausreißer (−2,38 s) ist ein zeitunsicherer Anker (`zeit_unsicher = True`, zwei Reports mit identischem Zeitstempel), der ohnehin aus allen Hauptkennzahlen ausgeschlossen ist; Oracle × Oracle ist auf den sicheren Ankern eine Nullbaseline [V]. Die zwei „ohne Referenz“-Alerts sind 52-B-Statusreports des **Kontaktsensors** in Bewegungsmelder-Runs ohne Zustandswechsel, ohne Label (nächstes Label 38 bis 154 s entfernt) und ohne API-Meldung; sie sind eindeutig keine physischen Ereignisse [V]. Die Ursache des Reports (Attributbericht, Check-in) ist ohne Schlüssel nicht bestimmbar; für die Bewertung als A1-Fehlalarm ist das unerheblich.
3. **Beide Seiten haben übersehen:** Die Client-Fehlerschleife in B-LONG beginnt 23,99 h nach dem Abonnement mit der Fehlermeldung `No subscription with id` [V]. Das ist kein Zufallsfehler, sondern der Verfall des Long-Poll-Abonnements nach 24 h. Er ist reproduzierbar (Client ≥ 24 h laufen lassen, dann Ereignisse auslösen), erzeugt einen Pfad mit **vorhandenem Verkehr und ausbleibender Zustellung**, hat eine unabhängige Referenz (Client-Log: Fehlerantworten statt Ergebnisse) und eine passive Signatur (8444-Aufbauten im 1,33-s-Takt, Nutzlast 1630). Er ist der einzige im Testbed erzeugbare Fall einer realen Nichtzustellung an einem scheinbar aktiven Pfad.
4. **Folge für FF2.2:** Mit E7 (Abonnementverfall) kann die Frage in ihrer jetzigen Breite operationalisiert werden: Fehlalarmhäufigkeit (E0, E1, E7), Erkennung ausbleibender Zustellungen (E7 real, E2 synthetisch), Anteil nicht entscheidbar (E1, E7). E7 ist zugleich das Widerlegungsexperiment: Wenn IDS-1 die Fehlerschleife als „nicht entscheidbar“ einstuft, **übersieht** es dort reale Nichtzustellungen, die ein tabellenbewusster IDS-0 als Alarm meldet. Ob der Qualitätsarm Entscheidungen verbessert, entscheidet sich an diesem Fall, nicht am Client-Stopp (dort ist die Überlegenheit von IDS-1 konstruktionsbedingt). Eine Änderung der Forschungsfrage ist damit **nicht** aus empirischen Gründen erforderlich; erforderlich ist eine Präzisierung der Operationalisierung (D) und eine Literaturrückfrage, ob der Abonnementverfall als Instanz der Klasse „Event Loss durch legitime Ursache“ gilt (H-1).
5. **Bleibende Grenze (prinzipiell):** Eine Unterdrückung zwischen Controller und Client am lokalen Pfad ist passiv nicht erzeugbar und nicht sichtbar (Beobachter = Empfänger). FF2 ist eine Störungs- und Fehlerfortpflanzungsstudie; „Inkonsistenz“ meint hier ausbleibende lokale Zustellung bei beobachteter Funkmeldung, mit legitimen Ursachen, nicht Angriff.

---

## B. Gegenprüfung K1–K8

| ID | Aussage von ChatGPT | Eigene Prüfung | Nachweis aus dem Repository | Urteil | Konsequenz |
|---|---|---|---|---|---|
| **K1** Synthetische Entfernung von A3-Kandidaten **und** A3-Oracle-Meldungen erklärt zugestellte Meldungen fälschlich zu „nicht zugestellt“ | Richtig ist: Die echte Referenz (`api_events.csv`, `longpoll_events.jsonl`) darf nie verändert werden; der letzte Plan sah vor, die Oracle-**Eingabe** der Zelle Oracle×Oracle parallel zu kürzen, mit eigener Referenzliste. Das ist zulässig, wenn es ausdrücklich als kontrafaktische Eingabe und nicht als Nichtzustellung bezeichnet wird; der Begriff „synthetische Nichtzustellung“ in meinem Plan war falsch. Wissenschaftlich prüft E2 nur, ob Matcher und Fenster eine fehlende Beobachtung melden (Funktionstest); Kontrafaktisch wird es erst, wenn man fragt, was IDS-1 bei fehlender Beobachtung **unter gegebenem Pfadzustand** tut. Erkenntnis über reale Inkonsistenzerkennung: keine. | Referenz: `prepared/ground_truth/api_events.csv` (241 Zeilen B/D), Client-Logs `dataset/**/longpoll_events*.jsonl`; IDS-Eingaben: `problem_b/a3/kandidaten_roh.csv` (314 B/D-Kandidaten), `dedup/meldungen.csv`; 232 von 232 Zigbee-Reports mit Zustellung [V] | **Teilweise bestätigt** (Terminologie falsch, Verfahren zulässig) | E2 heißt künftig „synthetische Nichtbeobachtung am lokalen Pfad“; nur Detektor-Kandidaten werden entfernt; Oracle-Kürzung nur als Matcher-Selbsttest, nicht berichtet; Bewertung gegen E2-Liste, Referenz 2 bleibt unverändert und wird als „zugestellt“ mitgeführt (D.3) |
| **K2** 29/197 „A1-Fehlen“ ist falsch; beim Auftretensabgleich fehlen nur unterdrückte Alerts | Nachgerechnet (pooled LR B1_trigger): 197 Ziele = 168 richtig gemeldet + 27 falsche Klasse gemeldet (21 shock, 5 close, 1 open) + 2 unterdrückt (E-S-D run02 k00003 shock als Rückstellung; E-W-B run02 k00007 close) + 0 idle. Nicht-Ziel-Roots gemeldet: 18 2-h-Berichte, 17 Rückstellungen, 3 zeitunsichere Ziele, 2 ohne Referenz; unterdrückt: 101 Rückstellungen, 1 ohne Referenz. B/D: 117 = 99 + 16 + 2. **A1-Fehlen (Auftreten) = 2**, nicht 29. | `dedup/meldungen.csv` [V]; `ff1_stufen_uebersicht.csv` [V] | **Bestätigt** | Fehlerbilanz in D.4 vollständig und disjunkt; Klassenverwechslung wirkt nur klassenbewusst; „nicht richtig gemeldet“ (29) bleibt FF1-Kennzahl, ist keine FF2-Größe |
| **K3** Während eines gestoppten Clients gibt es keine A3-Kandidaten, die entfernt werden könnten | Richtig: A3-Kandidaten sind Blöcke auf tcp_8444; ohne Client kein Verkehr. Während des Stopps hat jeder A1-Alert „kein A3“; IDS-0 alarmiert, IDS-1 alarmiert bis zur Indikatorlatenz (≤ 40 s) und enthält sich danach. Der „Verlust“ von IDS-1 ist dort kein Messwert, sondern die Zahl der Enthaltungen (strukturell). Ob darunter eine reale Nichtzustellung wäre, ist unentscheidbar, weil der Client sie ohnehin nicht erhalten kann. | `build_candidates_a3.py` (Kandidat = Verbindung auf tcp_8444); 8444-Takt 31,3 s (eigene Berechnung) [V] | **Bestätigt** | E2 nicht auf E1 anwenden; Kosten der Enthaltung als Zahl der Ereignisse im Stopp berichten; der aussagekräftige Test für „Verlust durch Enthaltung“ ist E7 (Verkehr vorhanden, Zustellung fehlt), siehe C.1 |
| **K4** Bei Sniffer-Stopp fehlen die A1-Roots; der Counter-Sprung wird erst bei einer späteren Nachricht sichtbar | Richtig und quantifiziert: Der Security-Counter steht nur in NWK-Datenframes (0x0001), nicht in Polls oder ACKs (E-W-B run01: 176 von 176 Datenframes mit Counter, 0 von 377 Polls, 0 von 435 ACKs). Datenframes des Kontaktsensors kommen im Leerlauf im Median alle 274 s, p90 1 619 s (Check-in) → Lückenerkennung bis 27 min nach dem Verlust. Im natürlichen Fall E-W-D run01 wurde der Frame der Erschütterungsmeldung (Counter 46622) verloren; der Sprung war 32,2 s später am Rückstellreport sichtbar. **Zusätzlich** gibt es eine sofortige passive Spur: die 43-B-Antwort des Koordinators an den Knoten 2,47 s nach dem Schließen **ohne vorausgehenden Knotenframe** (Koordinator-Counter 1848709). Der Zustand ist nur rückblickend nutzbar; die Ereignisse im Verlust fehlen in der Entscheidungspopulation vollständig (A1 sieht nichts); sichtbar bleiben sie nur als „A3-Ereignis ohne A1-Root“, das die Follow-up-Regel von A3 (Erschütterung ≤ 4,5 s nach Fensterbewegung) hier aber als Folge des Schließens unterdrücken würde. | `prepared/zigbee/E-W-B/run01/*.csv` (Counter-Träger), `B-LONG/run01` (Abstände), `zigbee_counter_gaps.csv` Zeile E-W-D run01 (46621 → 46623), `api_events.csv` (VIBRATION_DETECTED 07:06:42, NO_VIBRATION 07:07:13 ohne Funkframe), Rohframes E-W-D run01 [V] | **Teilweise bestätigt** (Latenz richtig; eine schnellere Spur und die A3-Seite wurden übersehen) | Funkteil von FF2.1: zuerst Auswertung der 12 natürlichen Lücken und des belegten Verlustfalls (Latenz bis zum nächsten Counter-Frame, Koordinator-Antwort ohne Knotenframe, A3 ohne A1 **vor** Follow-up-Unterdrückung); kontrollierter Sniffer-Stopp (E4) nur noch stark empfohlen statt zwingend, Erkenntnisgewinn: Reproduktion der Latenz unter bekannter Zeitlinie |
| **K5** E3 (Uplink) soll laut Konzept nur A2 betreffen; Beschreibung als IDS-1-Unterdrückungsfall widerspricht dem | Richtig. Topologie: Pi ist Router/NAT, Controller und Client im selben L2-Segment, Uplink wlan0; eine FORWARD-/wlan0-Blockade trifft nur tcp_443. Empirisch: in allen vier natürlichen `verbindungsversuch`- und vier `cloud_neuaufbau`-Intervallen lief der 8444-Zyklus ungestört weiter (keine Lücke > 40 s in 24 h, Client-Log ohne Lücke) [V]. Unter E3 sind von IDS-0 und IDS-1 **0 Alarme und 0 Enthaltungen** zu erwarten; `a2_pfad = gestört` ist Kontext. Meine Formulierung in `berichte/FF2_FORSCHUNGSDESIGN_ENTSCHEIDUNG.md` (E.2: „einziger Fall, in dem IDS-1 einen Alarm bei angriffsförmiger Störung unterdrückt“) war falsch; sie stammt aus `FF2_FINALER_SCOPE` B, das einen A2-Veto-Arm annahm, den der IDS-Plan ausschließt. | `berichte/historie/IDS_PLANUNG_UND_UMSETZUNG.md` Abschn. 4 („A2 nur als Kontext, nie als Veto“); `FF2_MACHBARKEIT` A; eigene 8444-Auswertung B-LONG; `baseline_sonderintervalle.csv` [V] | **Bestätigt** | E3 ist eine **Negativkontrolle** (A1/A3 immun) plus Beobachtbarkeitsexperiment (Blockade ≡ Upstream-Ausfall an eth0); Priorität sinkt auf „optional“; die Unterscheidbarkeitsaussage ist aus den natürlichen Fällen bereits belegbar |
| **K6** 10-s-Paarung vs. IDS-Fenster [−0,5; +1,5] s; Eindeutigkeit; Oracle×Oracle als Nullbaseline fraglich | Neu berechnet: Paarung gleicher Run, Dienst, Zustand, eins zu eins (jede API-Meldung höchstens einmal): 232/232 ≤ 10 s; **231/232** innerhalb [−0,5; +1,5] s (Δt API − Funk: Median +0,107 s, 25–75 % 0,065–0,145 s, Maximum +1,30 s). Ausreißer −2,38 s: E-W-B run04 CLOSED, dessen Funkframe denselben Zeitstempel trägt wie der folgende Erschütterungsreport (`zeit_unsicher = True`, Anker `E-W-B_run04_k00004`, bereits `ziel_unsicher`, in keiner Hauptkennzahl). Zeitstempel: Funk = Sniffer-Uhr (Frame-Zeit), API-Empfang = Pi-Systemzeit, A3-Block = Pi-Systemzeit (eth0); Drift −165 ppm, ≤ 0,25 s je 25-min-Run. A3-Detektor gegen API: Blockbeginn 0,15 s **vor** dem Client-Empfang (Median −0,150 s, min −0,43), `entscheidbar_ns` 0,147 s danach (max 0,175 s); 234 von 234 API-Sensormeldungen haben einen Kandidaten innerhalb 2 s. Keine konkurrierenden Paare in E0 (`konkurrenz` = 0 in allen Fusionsläufen). | eigene Paarung aus `zigbee_events.csv` × `api_events.csv`; `eval_events.csv` Zeile 293/294; `a3/kandidaten_roh.csv`; `fusion_a1a3/zuordnung_qc.csv` [V] | **Widerlegt** (für sichere Anker; der Einwand deckt einen bereits ausgeschlossenen Fall auf) | Oracle×Oracle ist auf 196 sicheren B/D-Ankern (117 Ziele + Folgeereignisse) Nullbaseline; der zeitunsichere Fall wird als Grenze genannt; Fenster [−0,5; +1,5] s bleibt, Sensitivität ±0,5 s / +3,0 s berichten |
| **K7** `unknown`-Kandidaten dürfen nicht automatisch als Zustellung gelten | Richtig im Kern: 82 `unknown` in B/D, davon **73 = Nutzlast 1630 in der Fehlerschleife** (Fehlerantwort `No subscription`), 6 Systemmeldungen/Update/App-Sitzung in Baselines, 3 in Ereignisruns (1818 = eine echte Bewegung, in ihrer Falte nicht in der Tabelle; 1785 und 945 ohne Referenz). Ein Kandidat ist nur „irgendein abweichender 8444-Block“. Beim Auftretensabgleich würde ein Alert in einer Fehlerschleife (Kandidat alle 1,33 s) **immer** „konsistent“ heißen – genau das falsche Ergebnis. Die eingefrorene Tabelle aller Entwicklungsruns (`holdout/artefakte/a3_tabelle_primary.csv`: 1004 open, 1006 close, 1037/1818 motion, 1054/1835 restore, 1060/1841 shock) erlaubt eine Dreiteilung. | `a3/unknown.csv`, `a3_tabelle_primary.csv`, `baseline_sonderintervalle.csv` [V] | **Teilweise bestätigt** (Kritik richtig; die Tabelle löst sie) | Regel D.2: Zustellung = Kandidat mit tabellenbekannter Nutzlast im Fenster; `unknown` = „A3-Verkehr unbestimmt“ (kein Zustellnachweis, kein Alarmgrund für sich); Serie von 1630-Blöcken = Fehlerschleife (Indikator). Im Entwicklungssatz ändert das genau eine Zielentscheidung (E-M-B run01 Bewegung 1818 → bei Tabelle **aller** Entwicklungsruns bekannt, bei Faltentabelle `unknown`). Für das IDS wird die Gesamttabelle verwendet (kein Lernen auf E1/E7) |
| **K8** Die 2 Alerts „ohne Referenz“ sind nicht sicher False Positives | Paketebene: beide sind 52-B-Datenframes des **Kontaktsensors 0x748c** (nicht des Bewegungsmelders) in E-M-B run03 (676,8 s) und run04 (352,3 s), je mit 43-B-Antwort und 11-Poll-Kette, identische Signatur wie Ereignismeldungen; einziger 52-B-Frame des Knotens im Run; kein Statuswechsel in `zigbee_events.csv`; nächstes Label 133 bzw. 38 s entfernt (Bewegung, anderes Gerät); nächste API-Meldung 132,6 bzw. 35,7 s (Bewegung). Die GT-Statistik zählt in E-M-B 9–11 „Statusreports ohne Wechsel“ je Run; die 2-h-Berichte in B-LONG (12 × 52 B) sind derselbe Typ. Physisches Ereignis: ausgeschlossen (Fenster unberührt, Labels fehlen, kein Zustandswechsel). Ursache des Reports: nur mit Schlüssel bestimmbar [U]. | Rohframes `prepared/zigbee/E-M-B/run03|run04`, `labels.csv`, `zigbee_run_gt.csv` (`n_status_ohne_wechsel`), `api_events.csv` [V] | **Widerlegt** (als Fehlalarm eindeutig; nur die Auslösermechanik ist unklar) | Kategorie „A1-Fehlalarm: Statusreport ohne Zustandswechsel“ (14 in B/D: 12 2-h-Berichte + 2); keine Metrik muss sie ausschließen; Ursache als Grenze nennen |

---

## C. Zusätzlich entdeckte Probleme und Befunde

**C.1 Abonnementverfall nach 24 h = realer, reproduzierbarer Nichtzustellungsfall [V].** Client-Log B-LONG: erster Zyklus 62,7 s vor Beginn der eth0-Aufnahme; erste Fehlerantwort `{"code": -32001, "message": "No subscription with id: g5891k2l2-77"}` 86 370 s = 23,992 h nach dem ersten Zyklus; danach 2 939 Fehlerantworten im 1,33-s-Takt bis zum Ende (25,0 h). Passiv: 8444-Aufbauten alle 1,33 s (Indikator „≥ 4 in 10 s“ feuert in 10 Fenstern), Nutzlast 1630. Niemand hat bisher gefragt, was mit Ereignissen während dieser Phase geschieht; in B-LONG gab es keine. Hypothese (prüfbar): Sensormeldungen werden während des Verfalls **nicht** zugestellt, obwohl der Client aktiv pollt. Das wäre eine reale Inkonsistenz mit Verkehr am Pfad, unabhängig belegbar (Client-Log ohne Ergebnis, Funk-GT mit Report). Experiment E7: Client ≥ 24 h vor der Aufnahme starten, dann 15-min-Lauf mit Ereignissen (Konfiguration B); Zeitlinie: Abonnementzeitpunkt aus dem Prozess-Log. Aufwand: Warten plus 1 h Aufnahme.

**C.2 Fehlende Follow-up-Logik für „A3 ohne A1“ [V].** Im Verlustfall E-W-D run01 existiert der A3-Kandidat der verlorenen Erschütterungsmeldung (Nutzlast 1060 bei 624,97 s), aber die A3-Folgeregel (`regeln_a3.A3Folge`: Erschütterung ≤ 4,5 s nach Fensterbewegung = Follow-up, kein Alert) würde ihn als Folge des Schließens (622,83 s) unterdrücken. Ein IDS, das „unerwartete A3-Ereignisse“ zählen will, muss sie **vor** dieser Regel zählen.

**C.3 Der „kein A3“-Fall bei 2-h-Berichten ist kein Zustellproblem [V].** Alle 12 2-h-Berichte in B-LONG haben keinen A3-Kandidaten in 5 s und keine API-Meldung: Der Controller stellt Statusreports ohne Wechsel nicht an den Long-Poll zu. Für das IDS ist das ein A1-Fehlalarm (Klasse shock), nicht eine Inkonsistenz; die FP/h-Zahl des IDS auf E0 ist damit identisch mit der FP/h-Zahl von A1 (0,465/h) und sagt nichts über den Abgleich.

**C.4 Exposition und Nenner.** „Fehlalarme je Stunde“ wurde bisher auf 13 Baselines bezogen (A1) bzw. 9 B/D-Baselines (26 h); IDS-Entscheidungen gibt es aber auch in Ereignisruns (2 A1-Fehlalarme in E-M-B). Exposition für das IDS = alle Stunden mit laufendem Client (B/D: 25,98 h Baseline + 5,1 h Ereignisruns = 31,1 h). Nenner je Kennzahl in D.4 festgelegt.

**C.5 Trivialität des Client-Stopp-Vergleichs.** In E1 ist die Überlegenheit von IDS-1 Konstruktion: Der Indikator misst dieselbe Stille, die den Alarm von IDS-0 auslöst. Nicht trivial sind nur: Indikatorlatenz (Alarme beider in den ersten 31–40 s), Fehlauslösung im Normalbetrieb (E0: 0), und das Verhalten bei Verkehr ohne Zustellung (E7). Das Design muss diese drei Größen als Hauptergebnisse führen, nicht die Alarmzahl im Stopp.

**C.6 Oracle-Eingabe A1 enthält Zeitunsicherheit.** 4 Anker `zeit_unsicher`, 2 `kein_zigbee` (Repo-Analyse), in B/D 3 Ziele unsicher; ein Fall (E-W-B run04) mit zwei Reports auf einem Zeitstempel. Oracle-Roots nur aus Ankern mit `anchor_status = ok`.

**C.7 Drift in Langzeitaufnahmen.** −165 ppm × 24 h ≈ 14 s zwischen Sniffer-Uhr (A1) und Pi-Uhr (A3/eth0). In B-LONG betrifft das nur die Paarung von A1-Fehlalarmen, die kein A3 haben; sobald in Langzeitläufen Ereignisse oder E7-Phasen liegen, braucht die Paarung die Driftkorrektur aus `analyse_drift_sensitivitaet.py` (Varianten V1–V3 existieren) oder kurze Läufe. E7 wird deshalb als 15-min-Lauf nach 24 h Client-Vorlauf geplant, nicht als 24-h-Aufnahme.

**C.8 Gehärteter Client.** Eine Neustart-Schleife verändert die 8444-Signatur bei Fehlern (schneller Neuaufbau) und würde den Abonnementverfall maskieren oder verändern (neues Subscribe). Für E0-Vergleichbarkeit und E7 muss der **alte** Client verwendet werden; der Stopp in E1 wird extern erzeugt (SIGTERM, Neustart durch Skript, `capture_pilot.sh P-CLIENT-B`).

**C.9 Welches Experiment kann den wichtigsten Anspruch widerlegen?** Der Anspruch von FF2.2 ist, dass die Berücksichtigung der Beobachtungsqualität die Entscheidungen angemessener macht. Widerlegbar in E7: Zeigt die Fehlerschleife reale Nichtzustellungen, dann ist das Urteil „nicht entscheidbar“ von IDS-1 eine übersehene Inkonsistenz, während ein tabellenbewusster IDS-0 sie meldet. Zeigt sie Zustellungen trotz Fehlerantworten, dann meldet IDS-0 fälschlich Konsistenz nur mit Tabelle richtig, und IDS-1 enthält sich zu Recht. Beide Ausgänge sind informativ; keiner ist durch das Design vorgegeben. E1 kann den Anspruch nicht widerlegen; E2 nicht; E3 nicht.

---

## D. Korrigierte Begriffs-, Referenz- und Entscheidungsmatrix

### D.1 Drei Schichten (streng getrennt)

| Schicht | Inhalt | Quelle | Darf verändert werden? |
|---|---|---|---|
| **R – echte Referenz** | physische Handlung (Label), Sensormeldung (entschlüsselter Report, Anker ok), Zustellung an den Client (Klartext mit Empfangszeit), Pfadverfügbarkeit je Zyklus (Client-Log: Ergebnis/leer/Fehlerantwort), Zeitlinien kontrollierter Eingriffe | `events.csv`, `zigbee_events.csv`, `eval_events.csv`, `api_events.csv`, `longpoll_events*.jsonl`, Skript-Zeitlinien | nie |
| **S – passiv geschätzt (IDS-Eingaben)** | A1-Alerts (Classifier) oder A1-Oracle-Roots, A3-Kandidaten (Detektor) oder A3-Oracle-Meldungen als Eingabevariante, Zustandsindikatoren aus eth0/Zigbee-Kopffeldern | `dedup/meldungen.csv`, `kandidaten_roh.csv`, eth0-Frames, Security-Counter | nur durch definierte Interventionen (I) |
| **I – Intervention** | synthetische Entfernung von A3-Detektor-Kandidaten (E2), kontrollierte Störungen (E1, E7, E3, E4) | E2-Liste mit Seed, Zeitlinien | ja; jede Intervention hat eine eigene Referenzliste |

### D.2 Begriffe (korrigiert)

| Begriff | Definition | Schicht |
|---|---|---|
| Physisches Sensorereignis | Label des Bedieners, ≤ 15 s zum Report | R |
| Sensormeldung | IAS-Statuswechsel-Report, `anchor_status = ok` | R |
| A1-Oracle-Root | Sensormeldung einer der vier Zielklassen mit sicherem Anker; Rückstellungen und induzierte Erschütterungen als Oracle-Roots mit denselben Regeln wie A1 (B1-Fenster, Follow-up), damit die Entscheidungspopulation gleich gebaut ist (I-2) | S (Eingabe aus R) |
| A1-Alert | Root mit Vorhersage ≠ idle, nicht unterdrückt | S |
| **A3-Ereignis (Detektor)** | Kandidat mit **tabellenbekannter** Nutzlast (`a3_tabelle_primary.csv`, 8 Nutzlasten) mit Beginn in [root − 0,5; root + 1,5] s und `entscheidbar_ns ≤ t_dec`; eins zu eins, engstes Paar | S |
| **A3-Verkehr unbestimmt** | Kandidat im Fenster mit unbekannter Nutzlast; kein Zustellnachweis, kein eigener Alarmgrund; wird gezählt | S |
| **Fehlerschleife** | ≥ 4 Aufbauten auf 8444 in 10 s (im Verfall 7,5) | S (Indikator) |
| A3-Oracle-Ereignis | API-Sensormeldung mit Empfangszeit in [root − 0,5; root + 1,5] s | R als Eingabe |
| Tatsächliche Zustellung | A3-Oracle-Ereignis vorhanden | R |
| Fehlender A3-Kandidat trotz Zustellung | Zustellung (R) ja, kein A3-Ereignis (S) im Fenster; Unterfälle: Kandidat außerhalb Fenster (Zuordnung), Nutzlast unbekannt, kein Kandidat (Detektor) | R vs. S |
| Tatsächlich fehlende Zustellung | Sensormeldung (R) ja, keine API-Meldung (R) in [−0,5; +60] s, Client laut Log aktiv (Zyklen vorhanden, ob mit oder ohne Fehlerantwort) | R; in E0 0 Fälle; erwartbar in E7 |
| Pfad nicht verfügbar (R) | Client-Log: kein Zyklus in den 40 s vor t_dec (Stopp) | R |
| Pfad unzuverlässig (R) | Client-Log: Zyklen mit Fehlerantwort (Verfall) | R |
| Pfad inaktiv/gestört (S) | `a3_pfad` ∈ {inaktiv, fehlerschleife}, `eth0_still`; `a1_funk` = Counter-Sprung oder Koordinator-Antwort ohne Knotenframe | S |
| Beobachtete Inkonsistenz | A1-Alert ohne A3-Ereignis bei geschätzt tragfähigem Pfad | S |
| Begründeter Alarm | Alarm **und** Sensormeldung (R) ja **und** Zustellung (R) nein **und** Pfad (R) verfügbar oder unzuverlässig (nicht gestoppt) | R-bewertet |
| Unbegründeter Alarm | Alarm und (a) keine Sensormeldung (A1-Fehlalarm) oder (b) Zustellung ja (Zuordnung/Detektor/Nutzlast) | R-bewertet |
| Alarm bei nicht verfügbarem Pfad | Alarm, Pfad (R) gestoppt; weder begründet noch unbegründet; eigene Kategorie (I-1) | R-bewertet |
| Nicht entscheidbar | IDS-1-Ausgang | S |
| Korrekte Enthaltung | nicht entscheidbar und Pfad (R) gestoppt oder unzuverlässig **und** keine Zustellung | R-bewertet |
| Unbegründete Enthaltung | nicht entscheidbar und Pfad (R) verfügbar | R-bewertet |
| **Übersehene Inkonsistenz** | Sensormeldung ja, Zustellung nein (R), Pfad nicht gestoppt, Ausgang „konsistent“ oder „nicht entscheidbar“ (getrennt) | R-bewertet; real nur in E7 möglich, synthetisch in E2 |
| Synthetische Nichtbeobachtung (E2) | entfernter Detektor-Kandidat; Zustellung (R) bleibt „ja“; Bewertung nur gegen die E2-Liste | I |
| A1-Fehlen | Sensormeldung ohne A1-Alert (unterdrückt) → keine Entscheidung | S vs. R; 2 Fälle |

### D.3 Entscheidungsmatrix

| R: Sensormeldung | R: Zustellung | R: Pfad | S: IDS-0 (tabellenbewusst) | S: IDS-1 | Bewertung IDS-0 / IDS-1 |
|---|---|---|---|---|---|
| ja | ja | verfügbar | konsistent | konsistent | richtig / richtig |
| ja | ja, aber Kandidat außerhalb Fenster oder unbekannt | verfügbar | Alarm | Alarm | unbegründet (Zuordnung/Nutzlast) / dito |
| ja | nein | verfügbar (E7-Variante „zugestellt trotz Fehler“ entfällt hier) | – | – | nur theoretisch |
| ja | **nein** | **unzuverlässig (Verfall)** | Alarm (kein tabellenbekanntes A3) | nicht entscheidbar (Fehlerschleife) | **begründet / übersehen** |
| ja | ja | unzuverlässig (falls Zustellung trotz Fehlerantworten) | konsistent | nicht entscheidbar | richtig / unbegründete Enthaltung |
| ja | nein | gestoppt (E1) | Alarm | Alarm (≤ 40 s) bzw. nicht entscheidbar | Alarm bei nicht verfügbarem Pfad / korrekte Enthaltung |
| ja (E2: Kandidat entfernt) | ja | verfügbar | Alarm | Alarm | Funktionstest bestanden (nicht „begründet“) |
| nein (Statusreport ohne Wechsel) | nein | verfügbar | Alarm | Alarm | A1-Fehlalarm / dito |
| ja, Frame verloren | ja | verfügbar | keine Entscheidung; A3 ohne A1 | dito, mit `a1_funk` rückblickend | Beobachtungsverlust (nur zählbar) |

### D.4 Disjunkte Bilanz der Entscheidungspopulation E0, B/D, Classifier LR (Nenner) [V]

| Kategorie | Zahl | Quelle |
|---|---|---|
| Sensormeldungen Zielklassen, Anker ok | 117 | `kandidaten_gt.csv` |
| davon A1-Alert, Klasse richtig | 99 | `meldungen.csv` |
| davon A1-Alert, Klasse falsch | 16 (13 shock, 3 close) | ebd. |
| davon kein Alert (A1-Fehlen, unterdrückt) | 2 | ebd. |
| Zeitunsichere Ziele mit Alert | 3 (nur Detailtabelle) | ebd. |
| Rückstellungen mit Alert | 11 (59 unterdrückt) | ebd. |
| A1-Fehlalarme (Statusreport ohne Wechsel) | 14 (12 2-h, 2 Kontaktsensor in E-M-B) | ebd., Rohframes |
| **Entscheidungen gesamt** | 143 (= 115 + 3 + 11 + 14) | |
| Entscheidungen mit tabellenbekanntem A3 im Fenster | 128 (115 Ziele − 1 Bewegung 1818 bei Faltentabelle, mit Gesamttabelle 115; 11 Rückstellungen; 3 unsicher) | `kandidaten_roh.csv`, Tabelle |
| Entscheidungen ohne A3 | 14 (alle A1-Fehlalarme) | |
| Zustellungen (R) | 232 Sensorreports, alle zugestellt | `api_events.csv` |
| Reale Nichtzustellung | 0 | |
| Beobachtungsverlust mit Zustellung | 1 Episode (2 Meldungen, E-W-D run01) | |
| Exposition | 31,1 h (26,0 h Baseline + 5,1 h Ereignisruns) | `kandidaten_runs.csv` |
| Indikator-Fehlauslösungen (8444, 443, eth0) | 0 / 0 / 0 | eth0-Frames |

---

## E. Wissenschaftlich überprüfbares Experimentdesign

| Exp. | FF | Hypothese (widerlegbar) | Unabhängige Referenz | Veränderte Bedingung | Vergleich | Erkenntnisgewinn | Metriken | Mögliches negatives Ergebnis | Grenzen | Aufwand |
|---|---|---|---|---|---|---|---|---|---|---|
| **E0** Normalbetrieb (vorhanden) | 2.1–2.3 | H0-a: Indikatoren lösen in 31,1 h nie aus. H0-b: IDS-0 = IDS-1 in allen 143 Entscheidungen. H0-c: alle Alarme sind A1-Fehlalarme (Statusreport ohne Wechsel) | Client-Log, Zigbee-GT, Labels | keine | Oracle×Oracle als Nullbaseline | Fehlauslöserate, FP/h der Kette, Nullbaseline | FP/h je Zelle, Fehlauslösung/h | Indikator löst aus (dann Schwellen vorab zu eng; nicht nachjustieren, berichten) | ein Client, Konfiguration B/D | 0 h Aufnahme |
| **E1** Client-Stopp (3 Läufe B, 15 min, Stopp 5 min, Ereignisse vor/während/nach; 2× SIGTERM, 1× SIGKILL; alter Client) | 2.1, 2.2 | H1-a: `a3_pfad` inaktiv 31–40 s nach letztem Aufbau, aktiv beim ersten Aufbau danach. H1-b: Entscheidungen im Stopp: IDS-0 Alarm, IDS-1 Alarm nur innerhalb der Latenz, sonst Enthaltung. H1-c: keine Enthaltung außerhalb des Stopps | Zeitlinie, Client-Log (Zyklen enden), Zigbee-GT | Prozessende des Clients | Phasen vor/nach dem Stopp im selben Lauf | Indikatorlatenz; Anteil Alarme in der Latenz; korrekte Enthaltungen | Alarme je Phase, Enthaltungen korrekt/unbegründet, Latenz | Latenz > 40 s oder Enthaltungen außerhalb des Stopps | konstruktionsbedingte Überlegenheit von IDS-1; 7–12 Entscheidungen im Stopp | 3 h + 2 h GT |
| **E7** Abonnementverfall (2 Läufe B, 15 min; Client ≥ 24 h vor Aufnahme gestartet, Verfall per Prozess-Log belegt) | **2.2**, 2.1 | H7-a: Fehlerschleife beginnt 24,0 h ± 5 min nach Subscribe (B-LONG: 23,99 h). H7-b: Sensormeldungen werden während des Verfalls **nicht** zugestellt (Client-Log ohne `result`). H7-c: IDS-0 (tabellenbewusst) alarmiert begründet; IDS-1 enthält sich → übersehene reale Inkonsistenz. H7-d: IDS-0 (naiv, jeder Block zählt) meldet „konsistent“ | Client-Log (Fehlerantworten, fehlende Ergebnisse), Zigbee-GT, Prozess-Log (Subscribe-Zeit) | Alter des Abonnements | derselbe Lauf vor Verfall (falls Verfall in den Lauf fällt) oder E0 | **einziger realer Nichtzustellungsfall**; prüft, ob Beobachtungsqualität Entscheidungen verbessert oder reale Inkonsistenzen verdeckt | begründete Alarme, übersehene Inkonsistenzen je Variante, Anteil nicht entscheidbar | Zustellung trotz Fehlerantworten (dann ist der Pfad trotz Fehlerschleife tragfähig; IDS-1-Enthaltung unbegründet) | legitime Ursache, kein Angriff; ein Fehlermechanismus; Verfallszeit geräte-/firmwarespezifisch | Wartezeit 24 h, 2 h Aufnahme + 2 h GT |
| **E2** synthetische Nichtbeobachtung (n = 20 Detektor-Kandidaten in E0-Ereignisruns, Seed fest) | 2.2, 2.3 | H2-a: beide IDS melden 20/20 (Pfad verfügbar). H2-b: Fenster-Sensitivität: bei ±0,5 s entstehen 2 Zuordnungs-Alarme (natürliche Spätfälle 0,98/1,11 s) | E2-Liste; Referenz 2 bleibt „zugestellt“ | Entfernen aus S | Lauf ohne Entfernung | Funktionstest Matcher/Fenster; Kosten enger Fenster | Erkennung je Variante; Alarme bei ±0,5 s / +1,5 s / +3,0 s | Erkennung < 100 % (Fehler im Matcher) | kein Erkennungsnachweis realer Inkonsistenz | 1 h |
| **E4** Sniffer-Stopp (1 Lauf B, 60 s während zweier Ereignisse) | 2.1 | H4-a: Counter-Sprung erst beim nächsten Datenframe des Knotens (Latenz = Abstand zum nächsten Report/Check-in, bis 27 min). H4-b: Koordinator-Antwort ohne Knotenframe und A3 ohne A1 (vor Follow-up-Regel) zeigen den Verlust innerhalb von 2–3 s | Zeitlinie, Client-Log (Zustellung ja), Zigbee-GT fehlt im Intervall | Sniffer aus | natürlicher Fall E-W-D run01, 12 natürliche Lücken | kontrollierte Latenzmessung des Funkteils | Latenz je Spur; unerwartete A3-Ereignisse | keine Spur sichtbar (Sniffer-Ausfall löscht auch Koordinator-Frames) | Beobachtungsverlust ≠ Sensorverlust | 1 h + 1 h |
| **E3** Uplink-Blockade (1 Lauf B, 90 s) | 2.1 | H3-a: 0 Alarme, 0 Enthaltungen beider IDS; A3 läuft weiter. H3-b: eth0-Signatur identisch mit natürlichem `verbindungsversuch` | Zeitlinie, Client-Log, Zigbee-GT | FORWARD-DROP wlan0 | natürliche Fälle (4 + 4) | Negativkontrolle A1/A3-Immunität; Ununterscheidbarkeit Blockade/Upstream | Alarme, `a2_pfad`-Reihe | A3 bricht ab (Controller-Verhalten bei Cloud-Verlust; dann neuer Befund) | A2 nur Kontext | 1 h + 1 h |
| **E6** Verzögerung (optional; `tc netem` nach Sichtbarkeitstest T0) | 2.2 | H6-a: zugestellte, aber um > 1,5 s verzögerte Meldungen erzeugen in beiden IDS unbegründete Alarme (kein Verzögerungsindikator) | Client-Log (Empfangszeit), Zigbee-GT | Delay | ohne Delay | Grenze des festen Fensters | Alarme je Delay-Stufe | kein Effekt (Delay greift nicht an der Antwort) | technisch unsicher (Capture-Position) | 3 h |
| **FF2.3-Zellen** (offline) | 2.3 | Z-a: Oracle×Oracle 0 Alarme (196 sichere Anker). Z-b: Classifier×Oracle = 14 A1-Fehlalarme + 2 A1-Fehlen + 16 Klassenverwechslungen (nur klassenbewusst wirksam). Z-c: Oracle×Detektor = 0 Alarme bei +1,5 s, 2 bei ±0,5 s. Z-d: Classifier×Detektor = Z-b (Detektor ergänzt keinen Fehler). Z-e: RF/D7 verschieben nur A1-Fehlalarme/Fehlen | Zigbee-GT, Client-Log | Eingabequelle | Zellen untereinander | vollständige Zerlegung | Differenzen je Zelle | Detektor ergänzt Fehler (dann Zuordnungs-/Nutzlastproblem) | keine realen Inkonsistenzen außer E7 | 5 h |

Reihenfolge: E0 und FF2.3-Zellen zuerst (ohne Aufnahme), dann E7 (Wartezeit nutzen), E1, E4, E3, E6.

---

## F. Forschungsfragen-Nachweismatrix

| FF | Anspruch laut Thesis | Benötigter Nachweis | Experiment | Erreichbare Aussage | Offene Einschränkung |
|---|---|---|---|---|---|
| **FF2.1** Einschränkungen der Funk- und lokalen IP-Beobachtung aus passiven Metadaten erkennen; Auswirkung auf Beurteilbarkeit | Indikatoren mit Fehlauslösung, Latenz und Trefferquote je Störart; Störarten mit identischer Signatur benannt | E0, E1, E7, E4, (E3), natürliche Fälle | Lokal: Stopp und Verfall erkennbar (Latenz ≤ 40 s bzw. ≈ 5 s), Fehlauslösung 0 in 31 h; Funk: Verlust nur rückblickend (Counter) oder über Koordinator-Antwort/A3 ohne A1; Blockade ≡ Upstream, Stopp ≡ OUTPUT-DROP | ein Client, ein Gerät je Typ; Funkteil n = 1 kontrolliert + 12 natürlich |
| **FF2.2** Wirkung der Beobachtungsqualität auf Fehlalarmhäufigkeit, Erkennung von Inkonsistenzen, Anteil nicht entscheidbar gegenüber einfachem Abgleich | drei Vergleichsbedingungen: Normal (E0), Pfad fehlt (E1), Pfad unzuverlässig mit realer Nichtzustellung (E7); Enthaltung bewertet gegen Client-Log; Erkennung real (E7) und synthetisch (E2) | E0, E1, E7, E2 | „Im Normalbetrieb ändert der Qualitätsarm nichts (143 identische Entscheidungen); bei Client-Stopp verschiebt er Alarme nach der Indikatorlatenz in korrekte Enthaltungen; beim Abonnementverfall [Ergebnis von E7: verdeckt er reale Nichtzustellungen / enthält sich zu Recht]“ | hängt an E7 (2 Läufe); reale Inkonsistenz nur durch einen legitimen Fehlermechanismus; Unterdrückung am lokalen Pfad prinzipiell unsichtbar |
| **FF2.3** Wirkung der Vorstufenfehler gegenüber Referenzereignissen | vier Eingabezellen × IDS-0/1 auf identischen Runs und Zeitregeln; disjunkte Fehlerbilanz | FF2.3-Zellen, E7 (Fehlerfortpflanzung unter realer Inkonsistenz) | A1-Fehlalarme (14) und A1-Fehlen (2) verändern die Entscheidungen; Klassenverwechslungen (16) nur klassenbewusst; Detektorfehler 0, Zuordnungsfehler 2 bei engem Fenster; Oracle-Pipeline als Nullbaseline | Nullbaseline hat 0 reale Inkonsistenzen außer E7; RF/D7 als weitere Eingaben erhöhen die Aussagekraft |

**Einordnung nach den fünf Fällen des Auftrags:**
- Forschungslücke unbegründet: kein Befund (Literaturprüfung bei ChatGPT).
- Forschungsfrage zu unpräzise: FF2.2 „Erkennung von Inkonsistenzen“ und FF2 „Inkonsistenzen … feststellen“ lassen offen, ob reale oder synthetische gemeint sind; mit E7 gibt es reale. Präzisierung im Methodenteil genügt, falls H-1 positiv beantwortet wird.
- Frage korrekt, Operationalisierung ungeeignet: traf auf den Plan vom 18.10. zu (kein E7, E2 auf E1, A2-Veto-Lesart, `unknown` als Zustellung, fehlende Alarmdefinition); korrigiert in D/E.
- Implementierung/Evaluation unvollständig: ja, für alle drei Teilfragen (03_IDS leer, keine Störläufe).
- Im Testbed grundsätzlich nicht beantwortbar: nur der Aspekt „Unterdrückung einzelner Meldungen am lokalen Pfad“; er steht nicht in den Forschungsfragen.

---

## G. Verbindliche Entscheidungen vor der Implementierung

**Wissenschaftlich erforderlich:**

| Nr | Entscheidung | Empfehlung |
|---|---|---|
| G-1 | Alarmdefinition (D.2): Alarm bei gestopptem Pfad als eigene Kategorie | ja; FF2.2-Kennzahl = Verschiebung in korrekte Enthaltungen, nicht „weniger Fehlalarme“ |
| G-2 | Zustellnachweis A3 = tabellenbekannte Nutzlast (Gesamttabelle der Entwicklungsruns); `unknown` getrennt | ja; IDS-0 **und** IDS-1 nutzen dieselbe Regel, damit nur der Qualitätsarm differiert; zusätzlich IDS-0-naiv (jeder Block) als Negativbeispiel nur in E7 berichten |
| G-3 | E7 aufnehmen (2 Läufe) und als Hauptexperiment für FF2.2 führen | ja; ohne E7 ist FF2.2 nicht in der Thesis-Breite beantwortbar |
| G-4 | Oracle-Roots: Zielklassen mit sicherem Anker plus Rückstellungen/induzierte Erschütterungen mit denselben Regeln wie A1 | ja (I-2) |
| G-5 | E2 nur in E0-Ereignisruns, nur Detektor-Kandidaten, Bezeichnung „Nichtbeobachtung“ | ja |
| G-6 | Entwicklungs-/Bestätigungsdaten: Schwellen (40 s, ≥ 4/10 s, 60 s, Fenster) aus E0 vorab; E1/E7/E4/E3 erst nach Einfrieren (Manifest, Tag) auswerten; keine Anpassung an Störläufe | ja |
| G-7 | Alter Client ohne Härtung für E0-Vergleichbarkeit und E7 | ja (C.8) |
| G-8 | FF2.2 unverändert lassen, Operationalisierung präzisieren; Rückfrage H-1 vor Beginn | ja |

**Technische Detailfragen (nach Beginn klärbar):** Fenster-Sensitivitätsstufen; Drift-Variante für Langzeitläufe (nur Fehlauslösung, keine Paarung); Zählung „A3 ohne A1“ vor der Follow-up-Regel; Ausgabeformat; RF/D7 als Zusatzzellen; E6-Sichtbarkeitstest T0.

---

## H. Rückfragen an ChatGPT (nur Literatur/Lücken)

| ID | Befund | FF | Frage |
|---|---|---|---|
| H-1 | Realer Nichtzustellungsfall im Testbed: Verfall des Long-Poll-Abonnements nach 24 h (Fehler −32001), Client pollt weiter, Verkehr vorhanden, Zustellung vermutlich aus [zu prüfen in E7] | FF2, FF2.2 | Gilt ein Abonnementverfall in der Literatur zu Event Loss / Konsistenzprüfung (CP-IoT „legitime Ursachen“, HAWatcher Event-Loss-Klasse, Dash) als Instanz der Klasse „Nichtzustellung durch legitime Störung“, sodass FF2.2 „Erkennung von Inkonsistenzen“ damit real und nicht nur synthetisch geprüft ist? Gibt es Arbeiten, die Protokoll-/Sitzungsverfall als Fehlerquelle für IoT-Monitoring behandeln? |
| H-2 | Ein Null-Ergebnis im Normalbetrieb (143 identische Entscheidungen) und der Befund, dass der Qualitätsarm reale Nichtzustellungen verdecken kann (falls E7-c), sind die Hauptbefunde zu FF2.2 | FF2.2 | Wie bewerten van der Aa (potentially conforming) und Pegoraro (Schranken) den Fall, dass eine Unsicherheitsklassifikation echte Abweichungen absorbiert? Ist ein solches negatives Ergebnis als Beitrag zur Lücke L2.2 anerkannt? |
| H-3 | Funkseitiger Beobachtungsverlust ist passiv nur rückblickend (Counter) oder indirekt (Koordinator-Antwort ohne Knotenframe, A3 ohne A1) erkennbar; Latenz bis 27 min | FF2.1 | Behandeln Sadikin/Lourme/Boranbay oder HoMonit eine Lückenerkennung über Sequenzzähler ohne Schlüssel? Ist „rückblickende Beobachtungsqualität“ in der Literatur als eigener Zustand beschrieben? |
| H-4 | Statusreports ohne Zustandswechsel (2-h-Bericht, 2 weitere) sind die einzige A1-Fehlalarmquelle der Kette | FF2.3 | Berichten HoMonit/ZLeaks/IoTGaze periodische oder spontane Statusreports ohne Zustandswechsel als Fehlalarmquelle für Ereignisinferenz? |

Keine weitere Lücken- oder Fragensuche vorgeschlagen: Mit E7 lässt sich keine der drei Teilfragen nur „künstlich“ erfüllen; der prinzipiell unbeantwortbare Aspekt (lokale Unterdrückung) steht nicht in den Fragen.

---

## I. Abschließende Empfehlung

1. **Können die Forschungsfragen unverändert bleiben?** Ja, vorbehaltlich H-1. FF2.1 und FF2.3 ohne Einschränkung; FF2.2 mit präzisierter Operationalisierung (reale Inkonsistenz = ausbleibende lokale Zustellung bei Funkmeldung, erzeugt durch den legitimen Mechanismus Abonnementverfall; synthetische Nichtbeobachtung als Funktionskontrolle). Scheitert E7 (Zustellung trotz Fehlerschleife), ist „Erkennung von Inkonsistenzen“ nur synthetisch belegt, und FF2.2 müsste auf „Verschiebung der Entscheidungen unter Störungen“ eingegrenzt werden; dann ist eine erneute Rückfrage nötig.
2. **Methodisch am schwächsten abgesichert:** FF2.2, weil ihr Kern (Erkennung realer Inkonsistenzen) an einem einzigen, noch nicht beobachteten Mechanismus (E7) hängt und der Client-Stopp-Vergleich konstruktionsbedingt zugunsten von IDS-1 ausgeht.
3. **Zwingend:** G-1 bis G-8; FF2.3-Zellen auf vorhandenen Daten; E0-Auswertung mit Nullbaseline und Indikator-Fehlauslösung; E7 (2 Läufe); E1 (≥ 2 Läufe); E2 in E0; Auswertung der 12 natürlichen Counter-Lücken und des Verlustfalls E-W-D run01; Reproduzierbarkeitstests; Grenzen aus A.5/C in den Text.
4. **Stark empfohlen:** dritter E1-Lauf (SIGKILL); E4 Sniffer-Stopp; RF und D7 als weitere Classifier-Zellen; Fenster-Sensitivität.
5. **Ohne ausreichenden Zusatzgewinn:** E3 (Negativkontrolle, aus natürlichen Fällen belegbar; nur wenn Zeit bleibt); E6 (technisch unsicher); E5 Sensor offline (zeigt nur Unsichtbarkeit); HAWatcher-60-s-Baseline; Live-Betrieb; klassenbewusster Hauptabgleich (als Zusatz genügt).
6. **Bleibendes Risiko bei vollständiger Umsetzung:** E7 hat n = 2 Läufe und einen Mechanismus; Ereignisse eines Runs sind abhängig; Beobachter = Empfänger am lokalen Pfad; Angriff und Störung ununterscheidbar; Indikatorschwellen aus den Takten dieses Clients; A1-Eingaben tragen die FF1-Grenzen (Design-Leakage, Rastereffekte); Drift begrenzt Langzeitpaarungen; Verfallszeit und Fehlercode sind firmware-/gerätespezifisch (Bosch SHC II, Stand 26.08.).
7. **Kann die Implementierung beginnen?** Für E0-Auswertung, FF2.3-Zellen, Entscheider, Zustandsmodul und Referenzmodul: **ja**, sobald G-1 bis G-7 schriftlich festgehalten sind; sie hängen nicht von H-1 ab. Für die Deutung von FF2.2 und den Kapiteltext: erst nach H-1 und E7. Ein grundlegender Blocker besteht nicht mehr; der frühere Blocker (keine reale Inkonsistenz erzeugbar) ist durch E7 adressiert, aber empirisch noch unbestätigt. Vor E7 sollte der Client-Vorlauf (24 h) sofort gestartet werden, weil er Wartezeit ohne Arbeitsaufwand ist.

**Aufwand (korrigiert):** Entscheidungen 2 h; Pi-Ist-Stand 2 h; Implementierung Loader/Entscheider/Zustand/Referenz/Metriken/Tests 16 h; E0 + FF2.3-Zellen 5 h; Aufnahmen E7 ×2, E1 ×3, E4 ×1 inkl. GT 9 h (plus 24 h unbeaufsichtigter Client-Vorlauf); Auswertung 7 h; Text 10 h; Reserve 4 h → **55 h**. Minimalvariante (E7 ×2, E1 ×2, ohne E4, ohne RF/D7, Text knapp): **42 h**.
