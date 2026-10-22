# FF2 – Forschungsdesign: Verifikation, Begriffsmatrix, Versuchsplan, Entscheidungsvorlage (19.10.2026)

Auftrag: „Wissenschaftliche Absicherung des FF2-Forschungsdesigns“. Grundlage: `berichte/METHODIK_AUDIT_FF1_FF2_2026-10-19.md`, `berichte/historie/IDS_PLANUNG_UND_UMSETZUNG.md` (Stand 18.10.), `FF2_FINALER_SCOPE…`, `FF2_MACHBARKEIT…`, die aktuellen Forschungsfragen in `BA-latex/content/01_einleitung.tex` (verbindlich, unverändert), Code und Daten in `02_BL_events/`. Nichts implementiert, nichts verändert; alle Zahlen heute aus den eingefrorenen Ausgaben, den Referenzdateien und den aufbereiteten Frames rein lesend berechnet (Scratchpad-Skripte, bei Freigabe nach `03_IDS/tests/` übertragbar). Kennzeichnung: [V] heute verifiziert (Datei gelesen, Zahl berechnet), [P] aus Code/Doku abgeleitet, [U] unklar, [W] widerlegt.

**Verbindliche Forschungsfragen (wörtlich, `01_einleitung.tex`):**
- **FF2:** Unter welchen Beobachtungsbedingungen lassen sich Inkonsistenzen zwischen aus verschlüsselten Zigbee- und IP-Metadaten rekonstruierten Sensorereignissen feststellen, und wie beeinflussen die Beobachtungsqualität und die Fehler der vorgeschalteten Ereignisrekonstruktion die Aussagekraft des Abgleichs?
- **FF2.1:** Welche Einschränkungen der Funk- und lokalen IP-Beobachtung lassen sich aus passiven Netzwerkmetadaten erkennen, und welche Auswirkungen haben sie auf die Beurteilbarkeit von Sensorereignissen?
- **FF2.2:** Wie verändert die Berücksichtigung der Beobachtungsqualität die Fehlalarmhäufigkeit, die Erkennung von Inkonsistenzen und den Anteil nicht entscheidbarer Fälle gegenüber einem einfachen ereignisbasierten Abgleich?
- **FF2.3:** Wie verändern Fehler der vorgeschalteten metadatenbasierten Ereignisrekonstruktion die Entscheidungen der Konsistenzprüfung gegenüber einer Auswertung mit Referenzereignissen?

---

## A. Kritisches Gesamturteil

**FF2.1** ist mit dem Testbed **belastbar beantwortbar, aber nur als Fallstudie** und nur für die lokale IP-Seite mit kontrollierten Störungen. Für die Funkseite gibt es genau einen unabhängig belegten natürlichen Beobachtungsverlust (E-W-D run01: zwei Vibrationsmeldungen im Client-Log ohne Funkframe, Counter-Lücke am Kontaktsensor) [V]; ein kontrollierter Sniffer-Stopp ist nötig, wenn der Funkteil mehr als diesen Einzelfall tragen soll.

**FF2.2** ist in der **jetzigen Breite nicht beantwortbar**. Zwei Teile der Frage sind mit den vorhandenen und den planbaren Daten leer oder nur synthetisch:
- „Fehlalarmhäufigkeit … gegenüber einem einfachen Abgleich“: Auf E0 (26 h Baseline mit Client, 18 Ereignisruns) sind IDS-0 und IDS-1 **identisch** [V]. Kein passiver Indikator meldet in E0 je einen inaktiven Pfad (8444-Aufbau alle 31,3 s ohne Lücke > 40 s, 443-Lebenszeichen ohne Lücke > 30 s, keine eth0-Stille > 30 s), und keine A1-Entscheidung liegt in der einzigen Fehlerschleife. Der Unterschied kann nur in neuen Störläufen entstehen (geschätzt 7–12 Entscheidungen bei 2–3 E1-Läufen).
- „Erkennung von Inkonsistenzen“: In 232 von 232 Zigbee-Statusreports der B/D-Runs liegt eine Zustellung im Client-Log vor [V]. Eine reale Nichtzustellung bei tragfähigem Pfad kommt nicht vor und ist im Testbed nicht erzeugbar (Beobachter = Empfänger, `FF2_MACHBARKEIT` B). Erkennung ist nur über synthetisch entfernte Beobachtungen prüfbar; das ist eine Funktionskontrolle, kein Erkennungsnachweis.
- „Anteil nicht entscheidbarer Fälle“: messbar, aber auf E0 null; aussagekräftig nur in E1/E3.
Beantwortbar ist der **Kern**: Wie verschiebt die Beobachtungsqualität die Entscheidungen bei kontrollierten Störungen des lokalen Zustellpfads, und was kostet das an Erkennung synthetischer Nichtzustellungen? Eine Einschränkung der Frage ist erforderlich (Vorschlag in F/G, nicht umgesetzt).

**FF2.3** ist **mit vorhandenen Daten vollständig operationalisierbar** (ohne neue Aufnahmen): A1-Oracle (Zigbee-Anker), A1-Classifier (`dedup/meldungen.csv`), A3-Oracle (`api_events.csv`, Client-Log), A3-Detektor (`a3/kandidaten_roh.csv`) existieren mit gemeinsamer Zeitbasis. Die Zelle Oracle × Oracle ist auf E0 eine Nullbaseline (0 Inkonsistenzen), die Zellen isolieren A1-Fehlalarme (14 auf E0), Zuordnungsfehler (2 Ziele mit A3-Kandidat 0,98 bzw. 1,11 s später) und A3-Detektorfehler (0 Ziele ohne Kandidaten in 5 s) [V]. Kausalaussagen „Classifier-Fehler → IDS-Fehler“ sind zulässig, weil die Zellen nur in einer Eingabe differieren; Aussagen über Erkennungsleistung realer Inkonsistenzen bleiben ausgeschlossen (siehe FF2.2).

**Gesamt:** FF2 ist als **Störungs- und Fehlerfortpflanzungsstudie** belastbar, als **Inkonsistenzerkennungs-Studie** nicht. Das Design ist zu ändern (Alarmdefinition, E2 auch unter Störung, Oracle-Zellen, Sniffer-Stopp), und FF2.2 ist in Abstimmung mit der Literaturprüfung einzugrenzen.

---

## B. Verifizierte Ausgangslage

### B.1 Entscheidungsfälle und A3-Abdeckung auf E0 [V]

Grundlage: `dedup/meldungen.csv` (pooled, LR, B1_trigger, `gemeldet = True`), 27 B/D-Runs (18 Ereignisruns, 9 Baselines), A3-Rohkandidaten `a3/kandidaten_roh.csv` (Auswertung „B+D combined“, Rolle test, je Run einmal: 314 Kandidaten, 235 Ereignisruns, 79 Baselines).

| Größe | Zahl |
|---|---|
| A1-Roots (B/D) | 205 |
| A1-Alerts nach B1_trigger (Entscheidungsfälle, Classifier) | 143 |
| davon Ziele / ziel_unsicher / Rückstellungen / 2-h-Berichte / ohne Referenz | 115 / 3 / 11 / 12 / 2 |
| Alerts mit A3-Kandidat im Planfenster [−0,5; +1,5] s | 129 (alle 115 Ziele, 3 unsicher, 11 Rückstellungen) |
| Alerts ohne A3-Kandidat im Planfenster | 14 (12 2-h-Berichte in B-LONG, 2 A1-Fehlalarme am Bewegungsmelder in E-M-B) |
| Ziele mit A3-Kandidat nur außerhalb D6 (±0,5 s) | 2 (E-S-D run01 k00007: 0,98 s; E-W-B run01 k00001: 1,11 s) |
| Ziele ohne A3-Kandidat innerhalb 5 s | 0 |
| A3-Kandidaten in Baselines | 79; 73 in der Client-Fehlerschleife (B-LONG), 6 außerhalb (Update, Sonderverkehr) |

Folge: IDS-0 (Classifier) erzeugt auf E0 **14 Alarme**, alle A1-Fehlalarme (Referenz: kein Zigbee-Ereignis), **0 reale Inkonsistenzen**, **0 übersehene**. IDS-0 (Oracle, 117 Ziele) erzeugt 0 Alarme bei Fenster +1,5 s, 2 bei D6 ±0,5 s (Zuordnungsfehler). Weder die 2 „ohne Referenz“-Alerts noch die 2-h-Berichte haben eine Gegenstelle im Client-Log (nächste API-Meldung 35,7 bzw. 132,6 s entfernt) [V].

### B.2 Passive Indikatoren auf E0 (nicht zirkulär: aus eth0-Frames, geprüft gegen Client-Log) [V]

Berechnet aus `prepared/eth/<cond>/<run>/*_ETH0.csv` (TCP-SYN 192.168.4.1 → 192.168.4.25:8444; Pakete mit Port 443; alle Pakete), im Gültigkeitsfenster aus `run_index.csv`; Client-Log aus `dataset/**/longpoll_events*.jsonl` (`received_epoch` je Zyklus).

| Indikator (Plan) | Normalbetrieb E0 (27 Runs, 26,4 h) | Natürliche Störung |
|---|---|---|
| `a3_pfad` inaktiv: kein 8444-SYN in 40 s | **0 Lücken > 40 s** in allen Runs (Median 30,1–31,3 s, Maximum 31,6 s); B-LONG 2 833 Aufbauten in 24 h ohne Lücke | – |
| `a3_pfad` fehlerschleife: ≥ 4 Aufbauten in 10 s | 0 Fenster in 26 Runs; **10 Fenster in B-LONG** (= Fehlerschleife 86 305–86 398 s) | Client-Log B-LONG: 2 939 Fehlerantworten, Zyklen im 1,33-s-Takt; eth0 und Log stimmen überein |
| `a2_pfad` gestört: 443-Lücke > 30 s | **0** (Maximum 10,0 s) | `verbindungsversuch` (SYN ohne Antwort) 4× und `cloud_neuaufbau` 4× in B-B run02/B-LONG laufen **parallel** zu den Lebenszeichen; die Lücken-Regel allein sieht sie nicht, die SYN-ohne-Antwort-Regel schon [P, `baseline_sonderintervalle.csv`] |
| `eth0_still` > 30 s | **0** (Maximum 10,0 s) | – |
| Client-Log: Zyklus-Lücke > 40 s (unabhängige Pfadreferenz) | **0** in allen 27 Runs (Maximum 31,5 s) | – |

Folge: Die Indikatoren haben auf 26,4 h E0 eine Fehlauslöserate von 0 (für 8444, 443-Lücke, eth0) und erkennen die einzige natürliche Client-Störung. Mangels Lücken im Client-Log gibt es in E0 **keinen Zeitpunkt**, an dem IDS-1 anders entscheiden könnte als IDS-0.

### B.3 Unabhängige Referenzen [V]

| Größe | Referenz | Datei | Unabhängig von IDS-Eingaben? |
|---|---|---|---|
| Physisches Ereignis | Tastendruck-Label des Bedieners (≤ 15 s zur Meldung) | `prepared/ground_truth/events.csv` | ja |
| Sensormeldung am Funk | entschlüsselter Statusreport (Profil mit Schlüssel), absoluter `zone_status`, Frame-Zeit der Sniffer-Uhr | `zigbee_events.csv` (430 Reports, 232 in B/D) | ja (Schlüssel nur in GT-Stufe) |
| Funkbeobachtung lückenhaft | Security-Counter-Sprünge (GT-seitig; passiv ohne Schlüssel ebenso lesbar) | `zigbee_counter_gaps.csv` (12: 9 Bewegungsmelder, 3 Kontaktsensor) | ja |
| Zustellung an den lokalen Client | Klartext der Long-Poll-Antwort mit Empfangszeit (Pi-Systemuhr) | `api_events.csv` (241 in B/D), `longpoll_events.jsonl` | ja |
| Verfügbarkeit des lokalen Pfads je Zyklus | Client-Log: `received_epoch` je Long-Poll-Antwort (31,3-s-Takt), Fehlerantworten | `longpoll_events*.jsonl`; Prozess-Log nur Start/Ende | ja; **einzige** nicht-passive Pfadreferenz |
| Kontrollierte Störung | Zeitlinie des Aufnahmeskripts (SIGTERM/KILL, Neustart) | `capture_pilot.sh` P-CLIENT-B (geplant, keine Aufnahme) | ja, sobald aufgenommen |
| Cloud-Zustellung | nur App-Benachrichtigung am Handy (manuell) | – | ja, nicht aufgezeichnet |

### B.4 Inkonsistenzen und Beobachtungsverluste in den vorhandenen Daten [V]

Paarung Zigbee-Report ↔ API-Meldung (gleicher Run, Dienst, Zustand, |Δt| ≤ 10 s):

| Fall | Anzahl | Bedeutung |
|---|---|---|
| Zigbee-Report **mit** Zustellung | 232 von 232 (Δt Median +0,107 s, 25–75 % 0,065–0,145 s; Ausreißer −2,38 s und +1,30 s) | kein einziger realer Zustellverlust bei laufendem Client |
| Zigbee-Report **ohne** Zustellung | **0** | reale Nichtzustellung bei tragfähigem Pfad kommt nicht vor |
| Zustellung **ohne** Zigbee-Report, Sensordienst | **2** (E-W-D run01, VIBRATION_DETECTED 07:06:42 und NO_VIBRATION 07:07:13) | Beobachtungsverlust am Funk; deckt sich mit Counter-Lücke `contact_vibration` E-W-D run01 (`zigbee_counter_gaps.csv`) |
| Zustellung ohne Zigbee-Report, Systemdienst | 7 (SoftwareUpdate 3, Batterie 1, unbekannte IDs 3) | keine Sensormeldungen, kein Funk-Gegenstück erwartet |

### B.5 Beobachtete und geplante Störungen [V]

| Störung | Beobachtet | Geplant (ohne Aufnahme) | Passive Signatur |
|---|---|---|---|
| Client-Fehlerschleife | 1× B-LONG, 92,5 s, 2 939 Fehlerantworten | – | 8444-Aufbauten im 1,33-s-Takt |
| Client gestoppt | nie | `capture_pilot.sh P-CLIENT-B` (term/kill) | 8444 still, 443 läuft [P] |
| Uplink/Cloud gestört | `verbindungsversuch` 4× (SYN ohne Antwort), `cloud_neuaufbau` 4× | `P-ETHBLOCK-B` (kurz 30 s / lang) | 443-SYN ohne Antwort, Neuaufbau |
| Verzögerung | nie (TCP-Wiederholungen 20–400 ms natürlich) | `P-DELAY-B` | RTT, Blockverschiebung [P] |
| Sensor offline (Batterie) | nie | `P-ZBOFF-B` (180 s, motion/contact) | nichts (keine Meldung) |
| Sniffer-Verlust | 12 Counter-Lücken (je 1 Frame), 1 davon mit nachweislich verlorener Statusmeldung (E-W-D run01) | nicht geplant | Security-Counter-Sprung |
| App-Sitzung | 2× B-SESSION | – | 443-Blöcke |

### B.6 Prinzipielle Beobachtungsgrenzen (aus Topologie, `FF2_MACHBARKEIT` A/B) [P]

- Beobachter (eth0 vor NAT) und Empfänger (Client auf dem Pi) fallen am lokalen Pfad zusammen: eine Unterdrückung zwischen Controller und Client ist passiv nicht erzeugbar und nicht sichtbar.
- Client-Stopp und DROP in OUTPUT des Pi sind an eth0 identisch (8444 still).
- Router-seitige Uplink-Blockade und Upstream-Ausfall sind an eth0 identisch (443-SYN ohne Antwort).
- Fehlende physische Aktion, ausgebliebene Sensormeldung (aktiver Erschütterungszustand, Sensor offline) und verlorener Funkframe sind an A1 **alle** „kein Frame“; nur der dritte Fall hat eine passive Signatur (Counter-Sprung), und auch sie nur, wenn der Knoten danach wieder sendet.
- Die A1-Entscheidung kommt frühestens 4,6 s nach dem Frame (`live_tracker.ENTSCHEIDUNG_NACH_NS`), die A3-Zustellung liegt im Median 0,25 s danach; der Zustandsindikator `a3_pfad` reagiert frühestens 40 s nach dem letzten Aufbau. Entscheidungen in den ersten 40 s eines Client-Stopps sind bei beiden IDS Alarme; das ist eine Konstruktionsgrenze, kein Messfehler.

---

## C. Verbindliche Begriffs- und Referenzmatrix

### C.1 Begriffe

| Begriff | Definition | Referenzquelle | Status |
|---|---|---|---|
| **Physisches Sensorereignis** | Protokollierte Handlung des Bedieners (Öffnen, Schließen, Bewegung, Erschütterung) mit Label-Zeit | `events.csv` | bestätigt |
| **Sensormeldung** | Statusreport des Sensors am Funk (Change Notification), Referenz: entschlüsselter Report mit Anker-Zeit | `zigbee_events.csv`, `eval_events.csv` (`anchor_status`) | bestätigt; 3 Anker zeitunsicher |
| **Rekonstruiertes A1-Ereignis (Alert)** | Root-Kandidat (52-B-Frame, R1) mit Vorhersage ≠ idle, nicht durch B1_trigger unterdrückt; Zeit = Frame-Zeit; Klasse = Vorhersage | `dedup/meldungen.csv` | geschätzt (passiv); OOF |
| **A1-Oracle-Ereignis** | Sensormeldung der Referenz als Root (Festlegung I-2: welche Reports) | `zigbee_events.csv` | bestätigt |
| **Korrespondierendes A3-Ereignis (Detektor)** | A3-Kandidat (`lp_zyklus`: abweichende Blockfolge auf tcp_8444), Beginn in [root − 0,5; root + 1,5] s, eins zu eins, engstes Paar, `entscheidbar_ns ≤ t_dec` | `a3/kandidaten_roh.csv`, `regeln_fusion.paare` | geschätzt (passiv) |
| **Korrespondierendes A3-Oracle-Ereignis** | Long-Poll-Klartextmeldung desselben Dienstes/Zustands mit Empfangszeit in [root − 0,5; root + 1,5] s (beobachtet: Δt 0,065–0,145 s) | `api_events.csv` | bestätigt |
| **Tatsächliche Zustellung** | A3-Oracle-Ereignis vorhanden | `api_events.csv` | bestätigt |
| **Fehlender A3-Kandidat trotz Zustellung** | A3-Oracle vorhanden, kein A3-Detektor-Kandidat im Fenster | Differenz der beiden | A3-Detektorfehler oder Zuordnungsfehler (Kandidat außerhalb Fenster) |
| **Tatsächlich fehlende lokale Zustellung** | Sensormeldung vorhanden (A1-Oracle), kein A3-Oracle-Ereignis in [−0,5; +1,5] s **und** kein späteres innerhalb 60 s | `zigbee_events.csv` ∖ `api_events.csv` | bestätigt; in E0 0 Fälle |
| **Verfügbarer lokaler Pfad (Referenz)** | Client-Log zeigt in den letzten 40 s vor t_dec einen Zyklus ohne Fehlerantwort | `longpoll_events.jsonl` | bestätigt, nicht passiv |
| **Inaktiver / gestörter Pfad (geschätzt)** | passive Indikatoren `a3_pfad` ∈ {inaktiv, fehlerschleife}, `eth0_still`; `a2_pfad` nur Kontext | eth0-Frames | geschätzt; validiert gegen Client-Log und Zeitlinie |
| **Beobachtungsunsicherheit** | Zustand, in dem ein ausbleibendes A3-Ereignis mindestens zwei Ursachen mit identischer passiver Signatur haben kann (Pfad inaktiv/gestört, Funklücke, Zeit unsicher) | Indikatoren | geschätzt |
| **Beobachtete Inkonsistenz** | A1-Ereignis ohne korrespondierendes A3-Ereignis bei geschätzt tragfähigem Pfad | IDS-Ausgabe | geschätzt |
| **Begründeter Alarm** | Beobachtete Inkonsistenz, und Referenz: Sensormeldung vorhanden **und** Zustellung fehlt **und** Pfad laut Client-Log verfügbar (oder synthetisch entfernt bei verfügbarem Pfad) | Referenzen B.3 | **Festlegung I-1** |
| **Unbegründeter Alarm** | Alarm, bei dem (a) keine Sensormeldung vorlag (A1-Fehlalarm), (b) Zustellung vorlag (A3-Detektor- oder Zuordnungsfehler), oder (c) Pfad laut Client-Log/Zeitlinie nicht verfügbar war (Alarm bei bekanntem Ausfall) | Referenzen B.3 | Festlegung I-1; (c) ist der strittige Fall |
| **Nicht entscheidbarer Fall (IDS-1-Ausgang)** | A1-Ereignis ohne A3-Ereignis und Indikator inaktiv/gestört/lücke | IDS-Ausgabe | – |
| **Korrekte Enthaltung** | nicht entscheidbar **und** Pfad laut Client-Log/Zeitlinie nicht verfügbar | Referenz | bewertbar nur in E1/E3 |
| **Unbegründete Enthaltung** | nicht entscheidbar, Pfad laut Referenz verfügbar | Referenz | Fehlauslösung des Indikators |
| **Übersehene Inkonsistenz** | Sensormeldung vorhanden, Zustellung fehlt (real oder synthetisch), Pfad verfügbar, kein Alarm (IDS-1: „konsistent“ oder „nicht entscheidbar“ getrennt) | Referenz | – |
| **A1-Fehlen** | Sensormeldung ohne A1-Alert → keine Entscheidung | `kandidaten_gt.csv` | 29 von 197 bei LR |

### C.2 Referenz- und Entscheidungsmatrix

Zeilen: Referenzlage (bestätigt). Spalten: IDS-Ausgang. Zellen: Bewertung. Referenz „Pfad“ aus Client-Log/Zeitlinie, nie aus den Indikatoren (Nichtzirkularität).

| Referenz: Sensormeldung | Referenz: Zustellung | Referenz: Pfad verfügbar | IDS „konsistent“ | IDS „Alarm“ | IDS „nicht entscheidbar“ |
|---|---|---|---|---|---|
| ja | ja | ja | **richtig** | unbegründet (Detektor-/Zuordnungsfehler) | unbegründete Enthaltung |
| ja | nein (real) | ja | **übersehen** | **begründet** | übersehen (als Enthaltung ausgewiesen) |
| ja | nein (synthetisch entfernt) | ja | übersehen (Funktionskontrolle) | begründet (Funktionskontrolle) | übersehen (Funktionskontrolle) |
| ja | nein | nein (Client gestoppt/Uplink) | – (kommt nicht vor: ohne Zustellung kein „konsistent“) | **Festlegung I-1**: Alarm bei bekanntem Ausfall | **korrekte Enthaltung** |
| ja | ja | nein | unmöglich (Zustellung belegt Verfügbarkeit) | – | – |
| nein (A1-Fehlalarm) | nein | ja | – | unbegründet (A1-Fehlalarm) | unbegründete Enthaltung |
| nein | nein | nein | – | unbegründet (A1-Fehlalarm, verdeckt) | Enthaltung bei Fehlalarm (neutral) |
| ja, Frame verloren (Counter-Lücke) | ja | ja | A1 sieht nichts → keine Entscheidung; „unerwartetes A3-Ereignis“ | – | – |

Welche Zeilen sind als Referenzfälle geeignet?

| Fallart | Positiv-/Negativreferenz | Verfügbar | Eignung |
|---|---|---|---|
| 1 Bestätigte Beobachtung und Zustellung (Zeile 1) | Negativreferenz für Alarme | 232 Fälle E0 | sehr gut (Nullbaseline) |
| 2 Nur passiv geschätzte Zustände (Indikatoren) | keine Referenz, Prüfobjekt | – | nur gegen Client-Log/Zeitlinie bewertbar |
| 3 Synthetisch entfernte Beobachtung (Zeile 3) | Positivreferenz für Erkennung | beliebig | als Funktionskontrolle geeignet; **nicht** als Erkennungsnachweis realer Inkonsistenz |
| 4 Kontrollierter Ausfall (Zeile 4) | Positivreferenz für Enthaltung | nur mit E1/E3 | geeignet, Fallstudie |
| 5 Technisch nicht unterscheidbar (Stopp vs. OUTPUT-DROP; Blockade vs. Upstream) | keine Referenz möglich | – | Grenze, keine Messung |
| Reale Inkonsistenz bei verfügbarem Pfad (Zeile 2) | Positivreferenz für Erkennung | **0 Fälle, nicht erzeugbar** | fehlt grundsätzlich |

---

## D. Experimentmatrix

Alle Erwartungen sind Hypothesen, die scheitern können. Metriken je Experiment: Alarme (begründet/unbegründet nach C.2), Enthaltungen (korrekt/unbegründet), übersehene Fälle, Latenz, je Zelle Oracle/Classifier × IDS-0/1; Spannen je Run; Wilson deskriptiv.

| Experiment | FF | Kontrollierte Bedingung | Unabhängige Referenz | Erwarteter Erkenntnisgewinn (prüfbare Erwartung) | Metriken | Grenzen | Aufwand |
|---|---|---|---|---|---|---|---|
| **E0 Normalbetrieb** (vorhanden: 18 Ereignisruns B/D, 9 Baselines 26 h) | 2.1, 2.2, 2.3 | keine | Zigbee-GT, Client-Log, Labels | Erwartung E0-a: IDS-0 = IDS-1 in allen 143 Entscheidungen (widerlegt, wenn ein Indikator in E0 auslöst). E0-b: alle 14 Alarme sind A1-Fehlalarme; Oracle-Zelle 0 Alarme bei +1,5 s. E0-c: Indikator-Fehlauslösung 0 je 26 h | FP/h je Zelle, Nullbaseline Oracle×Oracle, Indikator-Fehlauslösung | nur Konfiguration B/D, ein Client; keine reale Inkonsistenz | 0 h Aufnahme; Auswertung in G2/G7 |
| **E1 Client-Stopp** (neu, 2–3 Läufe B, 15 min, Stopp nach ≈ 6 min für ≈ 5 min, Ereignisse vor/während/nach; Variante term und kill) | 2.1, 2.2 | Client-Prozess beendet/neu gestartet, Zeitlinie | Zeitlinie, Client-Log (Zyklen enden), Zigbee-GT | E1-a: `a3_pfad` wird 31–40 s nach dem letzten Aufbau inaktiv und beim ersten Aufbau nach Neustart aktiv (Latenz messbar). E1-b: Entscheidungen im Stopp: IDS-0 Alarm, IDS-1 nicht entscheidbar, außer innerhalb der 40-s-Latenz (beide Alarm). E1-c: keine Enthaltung außerhalb des Stopps | Alarme je Phase, Enthaltungen korrekt/unbegründet, Indikatorlatenz, Entscheidungen innerhalb Latenz | n = 2–3 Läufe, 7–12 Entscheidungen im Stopp; Stopp ≠ Nichtzustellung bei tragfähigem Pfad; gehärteter vs. alter Client (I-5) | 3 h Aufnahme + 2 h GT |
| **E2 synthetische Nichtzustellung** (offline: A3-Kandidaten und A3-Oracle-Meldungen gezielt entfernen; n = 20 in E0-Runs **und** n = alle im Stopp-nahen Bereich der E1-Läufe; Seed fest) | 2.2, 2.3 | Entfernung | Liste der entfernten Fälle (eigene Referenz, ersetzt Referenz 2 für diese Fälle) | E2-a: bei verfügbarem Pfad melden IDS-0 und IDS-1 100 % (widerlegt, wenn Indikator spontan enthält). E2-b: Entfernung während Stopp-Latenz: Alarm; während erkannten Stopps: IDS-1 Enthaltung = übersehen | Erkennungsquote je Zelle, übersehene je Pfadzustand | Funktionskontrolle; sagt nichts über reale Inkonsistenz | 1 h |
| **E3 Uplink-Blockade** (neu, 1–2 Läufe B, FORWARD-DROP 90 s während Ereignissen) | 2.1 | Regel-Zeitlinie | Zeitlinie, Client-Log (läuft weiter), Zigbee-GT | E3-a: A1↔A3 bleibt konsistent, 0 Alarme beider IDS; `a2_pfad` gestört (SYN ohne Antwort), nicht an 443-Lücke erkennbar. E3-b: Signatur identisch mit natürlichem `verbindungsversuch` (Ununterscheidbarkeit) | Alarme, a2-Zustandsreihe, Vergleich mit 4 natürlichen Fällen | A2 nur Kontext; kein Zustellnachweis Cloud (nur App manuell) | 2 h + 1 h |
| **E4 Sniffer-Stopp** (neu, 1 Lauf B, Sniffer 60 s während 2 Ereignissen stoppen) | 2.1 | Sniffer-Zeitlinie | Zeitlinie, Client-Log (Zustellung ja), Zigbee-GT fehlt im Intervall | E4-a: Counter-Sprung am Kontaktsensor nach Wiederkehr; A3-Kandidaten ohne A1-Root („unerwartet“); E4-b: Counter-Lücke erst beim nächsten Frame des Knotens erkennbar (Latenz = Pollabstand/Meldungsabstand) | unerwartete A3-Ereignisse, Lücken-Latenz | Beobachtungsverlust ≠ Sensorverlust; nur 1 Lauf + 1 natürlicher Fall (E-W-D run01) | 1 h + 1 h |
| **E5 Sensor offline** (`P-ZBOFF-B`, 180 s) | 2.1 (Grenze) | Batterie entfernt | Zeitlinie | E5-a: weder A1 noch A3 noch Indikatoren zeigen etwas (prinzipielle Grenze „fehlende Sensormeldung“) | – | zeigt nur Nichtbeobachtbarkeit | optional, 1 h |
| **FF2.3-Zellen** (vorhanden, offline) | 2.3 | Eingabequelle A1 (Oracle/Classifier) × A3 (Oracle/Detektor) | Zigbee-GT, Client-Log | Z-a: Oracle×Oracle: 0 Alarme auf E0. Z-b: Classifier×Oracle: genau die 14 A1-Fehlalarme + 29 A1-Fehlen. Z-c: Oracle×Detektor: 0 Alarme bei +1,5 s, 2 bei ±0,5 s (Zuordnung). Z-d: Classifier×Detektor = Z-b (Detektor ergänzt nichts). Z-e klassenbewusst: 18 close→shock ändern Auftretenskonsistenz nicht, Klassenkonsistenz schon (Khan) | Alarme/Fehlen/Zuordnung je Zelle; Differenzen zwischen Zellen; RF/D7 als weitere Classifier | keine realen Inkonsistenzen; A3-Oracle nur B/D | 4–6 h |

---

## E. Zwei Varianten

### E.1 Wissenschaftlich bevorzugte Variante (A)

**Umfang:** E0, E1 (3 Läufe: 2 term, 1 kill), E2 (auf E0 und E1), E3 (1 Lauf), E4 (1 Lauf), FF2.3 alle vier Zellen × IDS-0/1 mit LR; RF/D7 als Zusatz. Haupt-Abgleich Auftreten, klassenbewusst als Zusatz.

**Implementierung (`03_IDS/`):** Loader (A1-Oracle, A1-Classifier, A3-Oracle, A3-Detektor, Client-Log, Zeitlinien), Entscheider mit `paare_kausal_fenster(−0,5; +1,5; t_dec)`, Zustandsmodul (8444-SYN-Alter, Fehlerschleife, 443-SYN-ohne-Antwort, eth0-Stille, Security-Counter-Sprung; nur Daten ≤ t), Referenzmodul mit C.2-Matrix (Pfadverfügbarkeit aus Client-Log, E2-Liste, Zeitlinien), Metriken (Alarme/Enthaltungen/übersehen je Zelle, Latenz, Spannen je Run), Replay-Treiber, Tests (Selbsttest gegen `regeln_fusion.paare_kausal`, Reproduktion der 143/14/0, Fehlerschleife B-LONG, byteidentische Ausgaben).

**Aufnahmen:** 5 Läufe (3 E1, 1 E3, 1 E4) à 15 min, Konfiguration B, GT-Pipeline mit Profil `zigbee_gt`.

**Zeit:** Entscheidungen 2 h; Pi-Vorlauf und Client-Variante 4 h; Implementierung 16 h; Aufnahmen + GT 8 h; Auswertung 8 h; Text 10 h; Reserve 4 h → **52 h**.

**Aussagekraft:** FF2.1 für lokale IP-Seite mit kontrollierten Fällen (Stopp, Blockade) und Funkseite mit einem kontrollierten plus einem natürlichen Fall; FF2.2 als Entscheidungsverschiebung unter Störung mit korrekten/unbegründeten Enthaltungen und synthetischer Erkennungskontrolle; FF2.3 vollständig.

**Risiken:** Pi-/Client-Zustand unbekannt [U]; gehärteter Client verändert die 8444-Signatur (I-5); E1 liefert nur 7–12 Stopp-Entscheidungen; Oracle-Root-Definition (I-2) beeinflusst Zellen; Drift in B-LONG (≈ 14 s/24 h) für „unerwartete A3-Ereignisse“ (I-6).

**Verbleibende Grenzen:** reale Inkonsistenz bei tragfähigem Pfad nicht prüfbar; Fallstudie (eine Installation, ein Client, Konfiguration B); Angriff/Ausfall ununterscheidbar; FP/h-Unterschied IDS-0/IDS-1 auf E0 per Konstruktion null.

### E.2 Minimal belastbare Variante (B)

**Umfang:** E0, E1 (2 Läufe term), E2 (auf E0 und E1), FF2.3 Zellen Oracle×Oracle, Classifier×Oracle, Classifier×Detektor (Oracle×Detektor optional) nur IDS-0/1 mit LR; kein E3, kein E4 (Funkseite nur natürlicher Fall E-W-D run01 und 12 Counter-Lücken).

**Implementierung:** wie A ohne 443-/Counter-Zustandsarm (nur `a3_pfad`, `eth0_still`), ohne RF/D7.

**Zeit:** 2 + 3 + 11 + 5 + 6 + 8 + 3 → **38 h**.

**Aussagekraft:** FF2.1 nur lokale IP-Seite und nur Client-Stopp; FF2.2 als Verschiebung bei Client-Stopp (7–8 Entscheidungen) plus synthetische Kontrolle; FF2.3 ohne A3-Detektorfehler-Isolation, falls Oracle×Detektor entfällt.

**Risiken:** mit n = 2 Läufen hängt FF2.2 an < 10 Entscheidungen; Ausfall eines Laufs halbiert die Basis. Ohne E3 fehlt der einzige Fall, in dem IDS-1 einen Alarm bei angriffsförmiger Störung unterdrückt; ohne E4 ist der Funkteil von FF2.1 ein Einzelfall.

**Verbleibende Grenzen:** wie A, zusätzlich: FF2.1 Funkseite nicht kontrolliert; Unterscheidbarkeit Stopp/Blockade nicht gezeigt.

---

## F. Wissenschaftliche Rückfragen an ChatGPT

| ID | Befund | FF | Frage an die Literaturprüfung | Beleg |
|---|---|---|---|---|
| F-1 | Reale Nichtzustellung bei tragfähigem Pfad kommt in 232 Fällen nicht vor und ist im Testbed nicht erzeugbar; „Erkennung von Inkonsistenzen“ ist nur synthetisch prüfbar. | FF2.2, FF2 | Ist FF2.2 auf „Entscheidungsverschiebung unter kontrollierten Störungen des lokalen Zustellpfads und Erkennung synthetisch entfernter Beobachtungen“ einzugrenzen? Welche Arbeiten (van der Aa, Pegoraro, HAWatcher, CP-IoT) evaluieren Konsistenzprüfung ausschließlich mit injizierten Abweichungen, und wie benennen sie den Geltungsbereich? Vorschlag (nicht umgesetzt): „… die Fehlalarmhäufigkeit, die Erkennung **synthetisch erzeugter Nichtzustellungen** und den Anteil nicht entscheidbarer Fälle **unter kontrollierten Störungen des lokalen Zustellpfads** gegenüber einem einfachen ereignisbasierten Abgleich?“ | B.4, A |
| F-2 | Auf E0 ist der Unterschied IDS-0/IDS-1 null; der Beitrag entsteht nur unter Störung mit 7–12 Entscheidungen. | FF2.2 | Welche Mindestevidenz verlangt die Literatur für die Behauptung „ein dritter Ausgang reduziert unbegründete Alarme“ (Pegoraro: Anteil deterministischer Fälle; van der Aa: potentially conforming)? Ist ein Null-Ergebnis auf E0 („Qualitätsarm ändert im Normalbetrieb nichts“) als Beitrag berichtbar? | B.1, B.2 |
| F-3 | Alarm bei bekanntem Client-Ausfall: nach Plan-Metrik „richtig“ (Zustellung fehlt wirklich), nach FF2.2-Intention „unbegründet“. | FF2.2 | Wie behandeln Jiang, Sadikin, Lara („fehlend = Alarm“) und CP-IoT („fehlend = normal“) Alarme während Kanal-/Clientausfall? Gibt es einen Begriff für „Alarm mit wahrer Prämisse, aber ohne Handlungswert“ (z. B. „uninformative alarm“, „expected miss“)? | C.1 |
| F-4 | Funkseitiger Beobachtungsverlust: ein natürlicher Fall mit vollständiger Referenz (E-W-D run01), 12 Counter-Lücken, kein kontrollierter Fall. | FF2.1 | Verlangt L2.5 (Beobachtbarkeit definierter Störungen) einen kontrollierten Funkverlust, oder genügt der natürliche Fall mit Referenz? Welche Rolle spielt Dash (Wi-Fi-Interferenz) als Anker? | B.4, B.5 |
| F-5 | Client-Stopp, Uplink-Blockade und Upstream-Ausfall sind an eth0 teils identisch; Stopp und OUTPUT-DROP identisch. | FF2.1 | Ist die Beobachtbarkeitsmatrix mit „ununterscheidbar“-Zellen in der Literatur (CP-IoT S. 13, HAWatcher S. 4) als Ergebnis anerkannt, oder gilt sie als Vorarbeit? | B.6 |
| F-6 | Oracle×Oracle ist auf E0 Nullbaseline; Fehlerfortpflanzung lässt sich vollständig in A1-Fehlalarm, A1-Fehlen, Klassenverwechslung, Zuordnung und A3-Detektorfehler zerlegen. | FF2.3 | Bestätigt die Literatur (Khan S. 17–25), dass eine Oracle-Pipeline als Baseline fehlt, und reicht die Zerlegung als eigener Beitrag, wenn die Zahl realer Inkonsistenzen null ist? | B.1, D |
| F-7 | Die Thesis-Fassung FF2.1–2.3 ist breiter als die Planfassung („Funk- und lokale IP-Beobachtung“, „Erkennung von Inkonsistenzen“). | FF2 | Welche Fassung ist aus den Lücken abgeleitet und geprüft? Falls die Thesis-Fassung: welche Lücke deckt „Erkennung von Inkonsistenzen“ ohne reale Inkonsistenzfälle? | `01_einleitung.tex` Z. 228–248 |

---

## G. Klare Empfehlung

**1. Entscheidungen vor dem Programmieren**

| Nr | Entscheidung | Empfehlung mit Begründung |
|---|---|---|
| I-1 | Alarm bei bekanntem Ausfall (Zeile 4 der Matrix) | Als eigene Kategorie „Alarm bei nicht verfügbarem Pfad“ zählen, weder begründet noch unbegründet; FF2.2-Kennzahl ist die **Verschiebung** dieser Alarme nach „korrekte Enthaltung“. So bleibt die Bewertung nichtzirkulär (Referenz = Client-Log/Zeitlinie) und die Zählung ehrlich. |
| I-2 | Oracle-Roots | Alle Zigbee-Statusreports der vier Zielklassen plus induzierte Erschütterungen und Rückstellungen, dieselbe A3Folge-/Rückstellregel wie A1; sonst ist A1-Fehlalarm (Rückstellung als shock) nicht von A1-Fehlen trennbar. |
| I-3 | A3 `unknown` | Im Auftretensabgleich zählt jeder Kandidat als Zustellung; `unknown` nur als Spalte mitführen. |
| I-4 | Fenster | [−0,5; +1,5] s als Haupt, ±0,5 s und [−0,5; +3,0] s als Sensitivität (bei +3,0 s haben 39 Ziele zwei Kandidaten → Paarungsfehler steigen). |
| I-5 | Client | E1 **mit dem alten Client** (kein Retry): Stopp = Prozessende, Neustart per Skript; so bleiben die 8444-Signatur und die E0-Baseline vergleichbar. Härtung nur, wenn der Stopp sonst nicht sauber endet. |
| I-6 | Drift in B-LONG/B-LONG-A | Für Zuordnungen nur Runs ≤ 25 min und Baselines ≤ 15 min; Langzeit nur für Alarme ohne Zuordnung (2-h-Berichte, kein A3) und Indikator-Fehlauslösung. |
| I-7 | E2 auch auf E1-Läufen | Ja, sonst ist „übersehene Inkonsistenz durch Enthaltung“ nicht messbar. |
| I-8 | E3/E4 | E4 (Sniffer-Stopp) vor E3: E4 schließt die Funkseite von FF2.1, E3 ist Zusatz zur Unterscheidbarkeit. |
| I-9 | FF2.2-Fassung | Nach F-1 eingrenzen; bis dahin Auswertung so bauen, dass beide Lesarten berichtbar sind. |
| I-10 | Entwicklungs- vs. Bestätigungsdaten (Aufgabe 6) | Schwellen und Regeln **nur** aus E0-Baselines (Taktkatalog, Fehlerschleife B-LONG) und vorab festgelegt; E1/E3/E4 sind Bestätigungsdaten und werden erst nach Einfrieren (Manifest, Tag) ausgewertet; E0-Ereignisruns dienen der Nullbaseline, nicht der Schwellenwahl. Indikator-Fehlauslösung wird auf allen E0-Daten berichtet, da keine Schwelle daran angepasst wurde. |

**2. Unzureichende geplante Experimente**
- E0 als Träger von FF2.2: liefert per Konstruktion keinen Unterschied; nur als Nullbaseline und Fehlauslöserate verwenden.
- E2 nur auf E0: misst nicht, was IDS-1 verliert.
- E1 mit 2 Läufen: tragfähig nur als Fallstudie; 3 Läufe empfohlen.
- E3 „optional“: ist der einzige Fall, in dem IDS-1 einen Alarm bei angriffsförmiger Störung unterdrückt; stark empfohlen, nicht zwingend.
- Fehlender Sniffer-Stopp: ohne ihn beruht der Funkteil von FF2.1 auf einem natürlichen Fall.
- Metrikdefinitionen des Plans (Abschn. 6): kein E2-Schalter, keine Pfadverfügbarkeits-Referenz, keine Enthaltungsbewertung.

**3. Experimente mit größtem Erkenntnisgewinn**
1. FF2.3-Zellen auf vorhandenen Daten (0 h Aufnahme; vollständige Zerlegung; Oracle×Oracle als Nullbaseline).
2. E1 mit 3 Läufen inklusive Indikatorlatenz-Messung gegen Client-Log.
3. E2 auf E1-Läufen (Kosten der Enthaltung).
4. E4 Sniffer-Stopp (Funkseite, unabhängig belegbar über Client-Log).
5. E3 Uplink (Unterscheidbarkeit, IDS-1-Grenze).

**4. Zwingend / optional**
- Zwingend: I-1 bis I-3, I-7, I-10; FF2.3-Zellen; E1 (≥ 2); E2 auf E0 und E1; Referenzmodul nach C.2; Indikator-Fehlauslösung auf E0; Reproduzierbarkeitstests; Grenzen aus B.6 im Text.
- Stark empfohlen: E1 dritter Lauf; E4; E3; RF/D7.
- Optional: E5; klassenbewusster Hauptabgleich; HAWatcher-60-s-Baseline; Live-Betrieb.

**5. Überzeugender empirischer Beitrag?**
Als **Störungs- und Fehlerfortpflanzungsstudie mit Nullbaseline** ja: erste FP/h-Zahlen eines schlüssellosen Funk-IP-Abgleichs, nachgewiesene Nichtzirkularität der Qualitätsbewertung (Client-Log), vollständige Fehlerzerlegung, Beobachtbarkeitsmatrix mit belegten Ununterscheidbarkeiten. Als **Inkonsistenzerkennungs-Studie** nein: keine reale Inkonsistenz, kein Angriff, Erkennung nur synthetisch. Der Beitrag ist überzeugend, wenn die Frage so eingegrenzt wird, wie die Daten es tragen (F-1), und das Null-Ergebnis auf E0 als Befund und nicht als Scheitern berichtet wird (F-2).

**6. Schwächen, die bei fehlerfreier Implementierung bleiben**
- Keine reale Inkonsistenz bei tragfähigem Pfad; Erkennung nur als Funktionskontrolle.
- Beobachter = Empfänger am lokalen Pfad; Stopp/OUTPUT-DROP und Blockade/Upstream ununterscheidbar.
- Fallzahlen: 7–12 Störungs-Entscheidungen, 1–3 Läufe je Störart; Ereignisse eines Runs abhängig.
- Eine Installation, ein Client, Konfiguration B; Indikatorschwellen aus Takten dieses Clients.
- Indikatorlatenz 31–40 s ist Konstruktionsgrenze; Alarme innerhalb der Latenz sind bei beiden IDS gleich.
- Classifier-Eingaben sind OOF-Vorhersagen mit den FF1-Grenzen (Design-Leakage, Rastereffekte).
- Drift zweier Uhren, unkorrigiert; für Langzeitaufnahmen nur eingeschränkt nutzbar.
- Fehlende physische Aktion, ausgebliebene Sensormeldung und Sensor offline sind für dieses IDS unsichtbar.
