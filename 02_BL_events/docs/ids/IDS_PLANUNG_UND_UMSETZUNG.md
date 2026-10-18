# IDS (FF2): Planung und schrittweise Umsetzung

Stand 18.10.2026 (Prüfrunde 1 eingearbeitet). Arbeitsdokument; Entscheidungen werden hier festgehalten.
Budget 36 h. Kennzeichnung: [E] empirisch in der Literatur belegt, [A]
Autorenkonzept, [eA] eigene Ableitung, [Testbed] im eigenen Repo nachgewiesen,
`OFFEN` ungeklärt (mit Klärungsweg). Seiten sind PDF-Seiten der Originale.
Quellen: Synthese v3, Excel v3, FF2-Berichte in `docs/ids/`, Repository.

---

## 1. Forschungslücke und wissenschaftlicher Beitrag

| Schritt | Inhalt | Beleg |
|---|---|---|
| Literatur | Konsistenzprüfung beobachteter Ereignisse gegen Erwartung ist etabliert: HoMonit (Funk gegen App-DFA, TPR 0,98/TNR 0,95) S. 9, 11 [E]; IoTGaze S. 5–8 [E]; CP-IoT S. 4–12 [E]; HAWatcher S. 8–14 [E]. Mehrkanal-Verifikation derselben Ereignisse: IoTBystander S. 3, 13–19 [E]. Nicht-binärer Prüfausgang unter unsicheren Daten: van der Aa S. 6, 11 [E]; Pegoraro S. 25, 33, 40–41 [E]. Fehlerfortpflanzung Vorstufe → Detektor: Khan S. 17–25 [E]. | Excel VGL I1, I2, I6, I7, V1 |
| Standard bei fehlender Meldung | „fehlend = Alarm“: Jiang S. 4, Sadikin S. 16, Lara S. 12 [A/E]; „fehlend = normal“: CP-IoT S. 12; Verzögerungen als True Positive gezählt: HAWatcher S. 13. Paketverlust nur als Fehlerursache genannt: IoTGaze S. 7, HoMonit S. 11. Legitime Ursachen quantifiziert: Dash S. 9–10 (Wi-Fi-Interferenz, Verlust bis 90 %+), CP-IoT S. 15 (Netzverzögerung, Cloud-Ausfall). | VGL I6 |
| Offen innerhalb der Sammlung (34 Paper) | (a) Konsistenz zweier **passiver, schlüsselloser Netzbeobachtungen derselben Meldekette** (Funk ↔ lokale Zustellung), ereignisweise, evaluiert (L2.1 eng; Sadikin S. 15–17 nur Konzept, privilegiert). (b) Beobachtungsqualität als Entscheidungszustand **im Strom** mit Fehlalarmen je Zeit gegen „fehlend = Alarm“ (L2.2 Rest; Pegoraro S. 46–47: Ströme Future Work). (c) Oracle-Pipeline als Baseline der Fehlerfortpflanzung (L2.3 Rest; Khan S. 9–10 hat keine). (d) Beobachtbarkeit definierter Störungen je Position (L2.5). | Synthese v3 Abschn. 6, 6.1 |
| Unser Experiment | A1→A3-Abgleich derselben Sensormeldung (Zigbee-Funk → Long-Poll-Zustellung) als IDS-0 („fehlend = Alarm“) und IDS-1 (mit passiver Beobachtungsqualität und „nicht entscheidbar“), unter Normalbetrieb und realem Client-Ausfall, mit Oracle- und Classifier-Ereignissen. | – |
| Eigenständiger Beitrag [eA] | Empirisch, nicht konzeptionell: (1) erste FP/h- und Entscheidbarkeitszahlen eines schlüssellosen Funk-IP-Abgleichs im Strom; (2) Nachweis, welche Alarme IDS-1 gegenüber IDS-0 vermeidet und welche es verliert; (3) Zerlegung der IDS-Fehler nach Ursache (A1-Rekonstruktion, A3-Beobachtung, Kanal, Regel) mit Oracle-Baseline; (4) Beobachtbarkeitsmatrix Client-Ausfall/Uplink-Blockade/Beobachtungsverlust. Keine Angriffserkennung. | FF2_FINALER_SCOPE B |
| Reichen die Experimente? | Für (1)–(3) ja (E0, E1, E2). Für (4) nur eingeschränkt: Uplink-Blockade E3 ist optional, Beobachtungsverlust am Funk kommt nur als natürliche Lücke (5 Fälle in Baselines) vor. Fallstudiencharakter wegen n = 2 Läufen je Störung. | – |

Nicht beansprucht: Konsistenzprüfung, Zustandsautomat, dritter Ausgang, Mehrkanal,
Fehlerfortpflanzung als Idee.

---

## 2. Vorläufige Forschungsfragen (nicht in der Thesis geändert)

**FF2 (Haupt).** *Unter welchen Beobachtungsbedingungen lassen sich Unterbrechungen
der Funk-IP-Meldekette eines Smart-Home-Controllers durch einen passiven,
schlüssellosen Konsistenzabgleich derselben Sensormeldungen feststellen, und wie
bestimmen die passiv erkennbare Beobachtungsqualität und die Fehler der
vorgeschalteten Ereignisrekonstruktion die Aussagekraft dieses Abgleichs?*

| Teilfrage | Nachweis (konkret) |
|---|---|
| **FF2.1 Beobachtungsqualität.** Welche passiven eth0-/Zigbee-Metadaten zeigen an, ob der lokale Zustellpfad (8444) und die Funkbeobachtung aktuell tragfähig sind, und welche Störungen (Client-Ausfall, Uplink-Blockade, Sniffer-Lücke) sind daran erkennbar oder ununterscheidbar? | Beobachtbarkeitsmatrix je Szenario × Position mit Indizien (8444-Zyklus, 443-Lebenszeichen, SYN ohne Antwort, Neuaufbau, Security-Counter-Lücke); Erkennungslatenz der Zustandswechsel; Belege aus E0 (natürliche Sonderintervalle), E1, E3. |
| **FF2.2 Qualitätsbewusster Abgleich.** Reduziert ein dritter Ausgang „nicht entscheidbar“ auf Basis der Beobachtungsqualität unbegründete Alarme gegenüber „fehlend = Alarm“, und welche Inkonsistenzen gehen dabei verloren? | IDS-0 vs. IDS-1 auf E0/E1/E2: Fehlalarme je Stunde (E0, 26 h), Alarme bei E1, Erkennung der synthetischen Inkonsistenzen E2, Anteil „nicht entscheidbar“ je Szenario, Entscheidungslatenz. Wilson deskriptiv plus Streuung je Run. |
| **FF2.3 Fehlerfortpflanzung.** Wie verändern die realen Vorhersagen des eingefrorenen A1-Classifiers gegenüber Referenzereignissen die Konsistenzentscheidungen? | Vier Zellen (IDS-0/1 × Oracle/Classifier) auf denselben Runs, Beobachtungszeiträumen und Entscheidungszeitregeln; die Ereignislisten unterscheiden sich absichtlich (Classifier übersieht Ereignisse und erzeugt zusätzliche Alerts), diese Unterschiede sind Teil der Messung (Kategorien `A1-Fehlalarm`, `A1-Fehlen`); Fehlerzerlegung je Entscheidung (A1 falsche Klasse / A1 Fehlalarm z. B. 2-h-Bericht / A3 unknown / Kanal / Regel); Prüfung der Khan-Hypothese: Klassenverwechslung CLOSE→shock ändert die Auftretens-Konsistenz nicht, wohl aber die klassenbewusste. |

---

## 3. Testbed und vorhandene Implementierung

**Architektur [Testbed]** (FF2_MACHBARKEIT A): Pi = Router/NAT (eth0 192.168.4.1 ↔
Controller 192.168.4.25, wlan0 Heimnetz), Messpunkt eth0 vor NAT, Sniffer nRF52840
an `/dev/ttyACM0`, A3-Client `start_longpoll.sh` auf dem Pi (ein `curl` je Zyklus,
Server-Timeout 30 s, kein Retry, `set -e`). A3 nur in Konfiguration B/D.

**Wiederverwendbar (unverändert nutzen, nur importieren):**

| Baustein | Pfad | Nutzung im IDS |
|---|---|---|
| A1-Roots mit Zeit, Klasse, Wahrscheinlichkeiten, B1_trigger-Ausgang, OOF | `pipeline_output/problem_b/dedup/meldungen.csv`, `klassifikation/vorhersagen.csv` (`kandidat_ns`, `vorhersage`, `p_*`, `gt_typ`) | Classifier-Eingabe (Zelle „Classifier“) |
| Oracle-Ereignisse | `pipeline_output/prepared/ground_truth/zigbee_events.csv`, `eval_events.csv` (Anker = Funkframe) | Oracle-Eingabe; Referenz |
| A3-Kandidaten ohne Referenz | `problem_b/build_candidates_a3.py` → `pipeline_output/problem_b/a3/kandidaten_roh.csv` (`kandidat_ns`, `entscheidbar_ns`, `nutzlast_vom`, `folge`, `sonderintervall`) | Zustellnachweis A3 (Auftreten); Klasse über `regeln_a3.A3Tabelle` optional |
| Paarung A1↔A3 | `problem_b/regeln_fusion.py`: `paare` (±0,5 s, eins zu eins), `paare_kausal` (zeitlich kausal, ohne spätere Roots) | Kern von IDS-0/IDS-1; `paare_kausal` als Replay-Variante |
| Latenzlogik | `problem_b/fusion_a1a3.py` Z. 25–40: Entscheidung bei `max(entscheidbar_ns, Root)`, „kein A3“ erst nach Root + Toleranz, A1 nach Root + 4,5 s + ACK-Frist (`live_tracker.ENTSCHEIDUNG_NACH_NS`) | Zeitregeln; Latenzmessung |
| Kanalzustand 443/8444 | `NEW_analysis_captures/analyse_kern.py` Z. 1485–1515 (`verbindungen_ausser_takt`, Sonderintervalle `cloud_neuaufbau`, `verbindungsversuch`), Verbindungstabelle (FIN/RST/`syn_wiederholt`/`ohne_antwort`), Taktkatalog | Vorlage für Beobachtungsqualitäts-Merkmale (offline-Logik → ereignisweise umschreiben) |
| Sniffer-Lücke | Security-Counter ohne Schlüssel (`analyse_kern.py` Z. 2241–2246; `live_start.sh` nutzt `zbee.sec.counter`); GT-seitig `zigbee_counter_gaps.csv` | passive Counter-Lücke als Merkmal **neu** ableiten; GT-Datei nur zur Validierung |
| Baselines/Ereignisruns | 18 Ereignisruns B/D (117 Ziele), 9 Baselines mit Client (26 h), Sonderintervalle | E0 |
| Fehlalarmdefinition, Kennwerte | `fusion_a1a3.py` `kennwerte`, `fehlalarme.csv`-Schema | Metriken übernehmen |
| Capture mit Zeitlinie | `capture_pilot.sh` (P-CLIENT-B: SIGTERM/Neustart mit Zeitstempeln; P-ETHBLOCK-B extern) | E1, E3 |

**Neu zu implementieren (in `03_IDS/`):** (1) Beobachtungsqualität je Zeitpunkt
aus eth0-Metadaten und Zigbee-Countern; (2) IDS-0/IDS-1-Entscheider auf Roots;
(3) kausaler Replay-Treiber (Ereignisse und Kanalzustand in Zeitordnung); (4)
synthetische Entfernung von A3-Kandidaten (E2); (5) Auswertung der vier Zellen und
Szenarien; (6) Client-Härtung (`--max-time`, Neustart-Schleife) für E1.
`O1` geklärt: `fusion_a1a3.py` paart **alle** Roots (B0- und B1_trigger-Listen
sind identisch, Z. 150–156) und markiert den Alert über `gemeldet` (Z. 169). Das
IDS entscheidet nur für Roots mit `gemeldet = True` (A1 sagt „Ereignis“);
unterdrückte Rückstellungen sind keine Testfälle, ihre A3-Gegenstücke (`restore`,
nie Alert) zählen nicht als „unerwartet“.

---

## 4. Threat Model und Fault Model

**Sicherheitsziel:** Ein lokaler Betreiber soll erkennen, wenn eine am Funk
beobachtete Sensormeldung den lokalen Zustellpfad nicht erreicht (Verfügbarkeit
und Integrität der Meldekette; Klasse „Event Loss/Interception“ nach HAWatcher
S. 4, CP-IoT S. 15). **Beobachter:** passiv, ohne Zigbee-Schlüssel, ohne
TLS-Schlüssel, ohne Plattformlogs; Zugriff auf Funk-Metadaten und eth0-Metadaten
am Controller-Anschluss; der lokale Client ist Voraussetzung (A3), seine Logs sind
nur Evaluationsreferenz. **Untersucht wird nicht:** Angriffe am Funk (Jamming,
Spoofing; Sadikin, Lourme, Boranbay), selektive Unterdrückung am lokalen Pfad
(passiv nicht beobachtbar, Beobachter = Empfänger; FF2_MACHBARKEIT B), Erkennung am
Cloud-Pfad als Ereignisabgleich (A2 schwach, FF1.2), Angriffsnachweise aus
synthetischen Daten. Ein Angreifermodell wird nur als Motivation geführt;
Ergebnisse werden als Störungs-/Inkonsistenzerkennung berichtet.

**Fault Model (legitime Ursachen derselben Beobachtung):** Client gestoppt oder in
Fehlerschleife (B-LONG: 2939 Fehlerantworten in 92,5 s [Testbed]), Link/Uplink
unterbrochen (Neuaufbau 4×, SYN ohne Antwort 4× in Baselines [Testbed]),
Verzögerung (A3 +781-B-Blöcke 0,4–1,1 s später [Testbed]), Sniffer-Verlust
(5 Counter-Lücken [Testbed]; Wi-Fi-Interferenz Dash S. 9–10 [E]), A1-Rekonstruktions-
fehler (CLOSE→shock, 2-h-Bericht als shock [Testbed]), A3 `unknown` (Nutzlast
nicht in Tabelle).

Randbedingungen (verbindlich): Ein A2-Ausfall macht den A1/A3-Abgleich **nicht**
ungültig (A2 nur als Kontext, nie als Veto). Weniger Alarme sind kein Gütemaß;
berichtet werden immer zusätzlich übersehene Inkonsistenzen (E2) und der
Nicht-entscheidbar-Anteil.

---

## 5. IDS-Design

**Eingaben je Root (A1-Alert nach B1_trigger):** `root_ns`, Klasse (Oracle oder
Classifier), A3-Kandidaten mit `kandidat_ns`/`entscheidbar_ns`, Kanalzustand zum
Zeitpunkt der Entscheidung.

**Beobachtungsqualität (passiv, je Zeitpunkt t):**

| Merkmal | Quelle | Regel (Startwerte, vorab fest) |
|---|---|---|
| `a3_pfad` | tcp_8444 auf eth0 | `aktiv`, wenn in den letzten 40 s ein 8444-Verbindungsaufbau (SYN des Clients) beobachtet wurde (Taktkatalog: 100 % aller 40-s-Fenster enthalten einen 31,31-s-Zyklus, `baseline_analyse_uebersicht.md` Z. 170–175); `fehlerschleife`, wenn ≥ 4 Verbindungsaufbauten innerhalb von 10 s (Fehlerschleife ist taktfest mit 1,25 s, 2939 Antworten in 92,5 s, `analyse_kern.py` Z. 3379, `baseline_sonderintervalle.csv`; normal 1 je 31,3 s); sonst `inaktiv`. Eine vom Leerlauf abweichende Blockfolge ist **keine** Störung: genau so sehen Ereignisantworten aus (Generator `lp_zyklus`) |
| `a2_pfad` (Kontext) | tcp_443 | `gestört`, wenn SYN ohne Antwort oder kein 10-s-Lebenszeichen > 30 s; sonst `ok` |
| `a1_funk` | Zigbee-Security-Counter je Knoten | `lücke`, wenn Counter-Sprung > 1 seit letztem Frame des Knotens innerhalb der letzten 60 s; sonst `ok` |
| `eth0_still` | alle eth0-Pakete | `ja`, wenn > 30 s kein Paket (Link/Capture tot) |

`O2` festgelegt: 40 s (8444-Aufbau), 30 s (443-Lebenszeichen = 3 × 10 s),
60 s (Counter-Lücke); Sensitivität ±1 Takt berichten, nicht nach Ergebnis wählen.
**Erkennungslatenz:** Ein Client-Ausfall wird frühestens 40 s nach dem letzten
Aufbau sichtbar. Entscheidungen innerhalb dieser Latenz (A1-Alert, kein A3,
`a3_pfad = aktiv`) sind bei IDS-0 **und** IDS-1 Alarme; sie bleiben, wie zum
Entscheidungszeitpunkt getroffen, und werden in der Auswertung als „Alarm
innerhalb der Erkennungslatenz“ gesondert ausgewiesen. Keine rückwirkende
Umdeutung anhand später erkannter Störungen; der Replay reicht dem Entscheider
nur Daten bis zum Entscheidungszeitpunkt.

**Zeitregeln:** Erwartungsfenster A3: `[root − 0,5 s, root + 1,5 s]`. Begründung
[Testbed]: D6 ±0,5 s (225/228 Anker); A3-Latenz Median 0,25 s, 90 % 0,30 s,
Maximum 0,80 s (`problem_b_a3.md` Z. 176); +781-B-Blöcke 0,40–1,11 s später
(Z. 216–218); Uhrdrift −165 ppm ergibt ≤ 0,15 s je 15-min-Run
(`clock_drift_qc.md`). Entscheidungszeit je Root:
`t_dec = max(root + ENTSCHEIDUNG_NACH_NS, entscheidbar_ns des gepaarten
Kandidaten)`; ein Kandidat zählt nur, wenn `kandidat_ns ≤ root + 1,5 s` **und**
`entscheidbar_ns ≤ t_dec` (sonst wartet der Entscheider bis `entscheidbar_ns`).
Beobachtungsqualität wird bei `t_dec` nur aus Daten ≤ `t_dec` bestimmt.
Oracle-Roots nutzen dieselben Regeln.
**Prüfung der vorhandenen Funktionen:** `regeln_fusion.paare_kausal` arbeitet
zeitlich kausal, aber mit **symmetrischem** Fenster ±Toleranz und ohne
`entscheidbar_ns`; `fusion_a1a3.py` nutzt `entscheidbar_ns` nur für die
Latenzausgabe (Z. 200–211), nicht für die Zuordnung. Für das IDS wird deshalb in
`03_IDS/ids/entscheider.py` eine kleine Variante `paare_kausal_fenster(von, bis,
t_dec)` mit derselben gierigen Logik geschrieben; `regeln_fusion.py` bleibt
unverändert und dient als Referenz im Selbsttest (bei symmetrischem Fenster
muss das Ergebnis identisch sein).

**Entscheidungstabelle:**

| A1-Alert | A3 im Fenster | `a3_pfad` | `a1_funk` | IDS-0 | IDS-1 |
|---|---|---|---|---|---|
| ja | ja | – | – | konsistent | konsistent |
| ja | nein | aktiv | ok | **Alarm** | **Alarm** (Inkonsistenz) |
| ja | nein | inaktiv / fehlerschleife / `eth0_still` | – | Alarm | **nicht entscheidbar** (Pfad trägt nicht) |
| ja | nein | aktiv | lücke | Alarm | nicht entscheidbar (A1-Zeit unsicher) |
| ja | ja, Klasse ≠ A1-Klasse | – | – | konsistent (Auftreten) / Klassenkonflikt (klassenbewusst) | ebenso |
| nein | ja (A3 ohne A1) | – | ok | – | zählen als „unerwartet“ (kein Alarm); mit `lücke`: Beobachtungsverlust am Funk |

**Ausgaben je Root:** Zustand, Entscheidungszeit, Latenz, Quelle (Oracle/Classifier),
Indizien. Keine ML, keine neue Schwelle auf Wahrscheinlichkeiten.

---

## 6. Experimente und Evaluation

| Exp. | Inhalt | Daten | Ground Truth / Referenz | Zweck |
|---|---|---|---|---|
| E0 | Normalbetrieb | 18 Ereignisruns B/D, 9 Baselines mit Client (26 h), inkl. natürlicher Sonderintervalle | Zigbee-GT (Anker), `longpoll_events.jsonl` nur Referenz | FP/h, Entscheidbarkeit, Latenz |
| E1 | Client-Stopp real | 2 neue Läufe (B, 10–15 min, 4–6 Ereignisse, P-CLIENT-B-Zeitlinie) | Zeitstempel SIGTERM/Neustart; Zigbee-GT | IDS-0 alarmiert, IDS-1 „nicht entscheidbar“? |
| E2 | synthetische Inkonsistenz | Offline: in E0-Runs einzelne A3-Kandidaten entfernen (n = 20, zufällig, Seed fest), Kanalzustand unverändert | Liste der entfernten Kandidaten | positive Funktionskontrolle: erkennen beide? verliert IDS-1 etwas? **Kein Angriffsnachweis** |
| E3 (optional) | Uplink-Blockade am Pi (90 s) | 1–2 Läufe (B) | Zeitstempel; App-Benachrichtigung nur Referenz | Negativkontrolle: A1/A3 bleiben konsistent, `a2_pfad` gestört; Ununterscheidbarkeit Eingriff/Ausfall |

**Testfall- und Fehlalarmdefinitionen (je IDS-Entscheidung, aus Dateien
reproduzierbar):** Entscheidungseinheit = A1-Root mit Alert nach B1_trigger
(`dedup/meldungen.csv`, `gemeldet = True`), GEN/COMBI ausgeschlossen.
Referenz 1 (Auftreten): Zigbee-GT `zigbee_events.csv` über `gt_primaer_id` bzw.
Anker ±0,5 s; `anchor_status = ok`. Referenz 2 (Zustellung A3):
`api_events.csv`/`longpoll_events.jsonl`, Meldung innerhalb
`[root − 0,5; root + 1,5] s`. Beide Referenzen nur zur Bewertung, nie als
IDS-Eingabe.
- **Alarm richtig:** Referenz 1 = Ereignis **und** Referenz 2 = keine Zustellung
  (reale oder synthetische Inkonsistenz).
- **Fehlalarm** = jeder andere Alarm, mit Ursache: (a) `A1-Fehlalarm`: Referenz 1 =
  kein Ereignis (z. B. 2-h-Bericht als `shock`, Rückstellung als Ereignis; nur bei
  Classifier-Eingabe möglich); (b) `A3-Beobachtungsfehler`: Referenz 2 =
  zugestellt, aber kein A3-Kandidat oder `unknown`; (c) `Fenster/Paarung`:
  Kandidat vorhanden, aber außerhalb des Fensters oder anderem Root zugeordnet.
- **Übersehene Inkonsistenz:** Referenz 1 = Ereignis, Referenz 2 = keine
  Zustellung, kein Alarm; bei IDS-1 getrennt nach „konsistent“ (Fehler) und „nicht
  entscheidbar“ (ausgewiesen).
- **A1-Fehlen:** GT-Ereignis ohne A1-Alert → keine IDS-Entscheidung möglich; je
  Eingabequelle gezählt (Oracle: 0; Classifier: Fehlerfortpflanzung).
- **Nicht entscheidbar:** IDS-1-Ausgang, Anteil je Szenario, aufgeteilt danach, ob
  ein Alarm nach Referenz richtig gewesen wäre.
Weniger Alarme sind kein Gütemaß: Fehlalarme, übersehene Inkonsistenzen und
Nicht-entscheidbar-Anteil werden immer gemeinsam berichtet.

**Metriken:** Fehlalarme je Stunde (E0), Alarme je Szenario (E1, E3), Erkennung
(E2), Anteil nicht entscheidbar, Entscheidungslatenz (Median/90 %), Fehlerzerlegung
je Ursache, Wilson-Intervalle deskriptiv plus Spanne über Runs. Vergleich: IDS-0
vs. IDS-1 × Oracle vs. Classifier auf denselben Runs und Zeiträumen, **nicht** auf
gemeinsamen Ereignissen: Zähleinheit ist die Entscheidung je Quelle, ergänzt um
`A1-Fehlen` (GT-Ereignisse ohne Classifier-Alert) und `A1-Fehlalarm`; nur so ist die
Fortpflanzung messbar. Zusätzlich eine Gegenüberstellung je GT-Ereignis (Oracle-
Entscheidung vs. Classifier-Entscheidung oder „keine“); zusätzlich HAWatcher-artiges festes 60-s-Fenster
als zweite Baseline nur, wenn Zeit bleibt (optional).

**Fehlende Kontrollbedingung?** Beobachtungsverlust am Funk wird nicht erzeugt
(nur natürliche Lücken); Verzögerung nicht erzeugt. Beides als Grenze benennen,
nicht aufnehmen.

---

## 7. Schrittweiser Implementierungsplan (36 h)

| Nr | Aufgabe | Abhängigkeit | h | Abschlusskriterium |
|---|---|---|---|---|
| S1 | Festlegungen aus Abschnitt 9 treffen; `03_IDS/` anlegen; Client-Härtung (`--max-time 40`, Neustart-Schleife) auf dem Pi testen, 5-min-Probelauf | – | 3 | Client läuft nach Transportfehler weiter; Zeitlinie-Logging geprüft |
| S2 | Dateninterface + **IDS-0**: Loader für Roots (Oracle/Classifier), A3-Kandidaten, Referenzen; `paare_kausal_fenster`; Entscheidungszeit `t_dec`; IDS-0 ohne Qualitätsmodell; E2-Entfernung mit Seed; Bewertung nach Abschnitt 6 | S1 | 5 | Selbsttest: bei symmetrischem Fenster identische Paarung wie `regeln_fusion.paare_kausal`; auf E0 ohne Störungen entspricht IDS-0 der strict-Paarung aus `fusion_a1a3.py`; E2: alle 20 entfernten Kandidaten erzeugen einen Alarm; FP/h auf E0 liegt vor |
| S3 | Beobachtungsqualität: Modul liest eth0-Felder (`utils/fields.py`) und Zigbee-Counter, erzeugt Zustandsreihe je Zeitpunkt (nur Daten ≤ t) | S2 | 5 | Auf B-LONG reproduziert das Modul die bekannten Sonderintervalle (Fehlerschleife 1,25-s-Takt, Neuaufbau, SYN ohne Antwort); Ereignisantworten lösen keinen Zustandswechsel aus |
| S4 | **IDS-1** (Entscheidungstabelle mit Qualität) im selben Replay-Treiber | S3 | 2 | Auf E0 ohne Sonderintervalle entscheidet IDS-1 wie IDS-0; innerhalb von Sonderintervallen erscheint „nicht entscheidbar“ |
| S5 | Aufnahmen E1 (2×), optional E3 (1×); GT-Pipeline (`prepare/`) laufen lassen | S1 | 5 | Runs im `pipeline_output/prepared/`-Schema; `anchor_status` geprüft |
| S6 | Auswertung: vier Zellen × E0/E1/E2(/E3), Fehlerzerlegung, Beobachtbarkeitsmatrix, Tabellen | S3–S5 | 7 | CSV + Markdown-Tabellen in `03_IDS/output/` |
| S7 | Dokumentation Methode/Grenzen, Kapitelentwurf | S6 | 5 | Text mit allen Vorbehalten (Abschn. 4) |
| R | Reserve (GT-Fehler, Client, Wiederholung eines Laufs) | – | 4 | – |

Summe 36 h. Größtes Zeitrisiko: S2 (Offline-Logik aus `analyse_kern.py` ist
run-weise, nicht zeitpunktweise) und S5 (Zigbee-GT auf neuen Runs mit externem
Profil). Nach jedem Schritt: Ergebnis in Abschnitt 9 eintragen.

**Vorgeschlagene Struktur `03_IDS/` (noch nicht anlegen):**
```
03_IDS/
  README.md                 Zweck, Eingaben aus 02_BL_events (nur lesend)
  ids/
    beobachtung.py          Beobachtungsqualität aus eth0/Zigbee-Metadaten
    entscheider.py          IDS-0, IDS-1, Entscheidungstabelle, Zeitregeln
    replay.py               kausaler Treiber (Ereignisse + Zustand in Zeitordnung)
    synthetik.py            E2: Kandidaten entfernen (Seed)
    eingaben.py             Loader für Roots (Oracle/Classifier), A3, GT-Referenz
    metriken.py             FP/h, Entscheidbarkeit, Latenz, Fehlerzerlegung
  scripts/
    run_e0.py  run_e1.py  run_e2.py  run_e3.py  auswertung.py
  tests/                    Selbsttests: E2-Erkennung, Reproduktion Sonderintervalle
  output/                   erzeugte CSV/MD (nicht in 02_BL_events)
```
Importe aus `02_BL_events/problem_b/regeln_fusion.py`, `regeln_a3.py`,
`utils/fields.py`; keine Kopien.

---

## 8. Optionale Erweiterungen

| Erweiterung | Zusätzlicher Beitrag zur Lücke | Aufwand | Einstufung |
|---|---|---|---|
| Realer Angriff auf überwachten Pfad | am lokalen Pfad nicht beobachtbar (Beobachter = Empfänger); am Cloud-Pfad = Ausfall ohne ereignisweisen Nachweis (FF2_MACHBARKEIT, FINALER_SCOPE C) | hoch, Nachweis unsicher | kein wesentlicher Gewinn |
| Weitere Störungen (Verlust, Verzögerung, Funkstörung) | L2.5: vervollständigt die Beobachtbarkeitsmatrix; Dash S. 9–10 als Literaturanker | 1–2 Tage | relevant, optional (nach Abgabeentwurf) |
| Weitere Classifier (RF, D7) in FF2.3 | L2.3: Korrelation „Classifier-Güte ↔ IDS-Fehler“ über Varianten (Khan-Hypothese) | 0,5 Tag (Vorhersagen vorhanden) | relevant, optional, **günstigster Zusatz** |
| Conformance Checking / Schranken (van der Aa, Pegoraro) | Konzept bekannt; Zusatz wäre nur Formalisierung | 1–2 Tage | kein wesentlicher Gewinn |
| Live-Betrieb | technische Demonstration; Replay ist kausal | 1–2 Tage | kein wesentlicher Gewinn |
| Weitere Geräte / unabhängige Runs | Generalisierung (VGL C7); nicht beantwortbar in einer Installation | hoch | relevant, nicht im Rahmen |

Zwingend ist keine. Günstigster Zusatz: RF und D7 als weitere Classifier-Eingaben
in FF2.3 (Vorhersagen liegen vor).

---

## 9. Offene Entscheidungen und Checkliste

| Nr | Entscheidung | Status | Klärungsweg |
|---|---|---|---|
| O1 | Roots mit `gemeldet = True` als Testfälle | festgelegt 18.10. | geprüft an `fusion_a1a3.py` Z. 150–169 |
| O2 | Schwellen 40 s / 30 s / 60 s; Fehlerschleife = ≥ 4 Aufbauten je 10 s | festgelegt 18.10. | aus Taktkatalog und Sonderintervallen; Sensitivität ±1 Takt berichten |
| O3 | Erwartungsfenster A3 `[−0,5; +1,5] s`, `t_dec` mit `entscheidbar_ns` | festgelegt 18.10. | begründet aus `problem_b_a3.md` Z. 176, 216–218 und `clock_drift_qc.md` |
| O4 | E3 durchführen? | `OFFEN` | nur wenn S1–S6 nach 28 h abgeschlossen |
| O5 | Client-Härtung ändert `start_longpoll.sh` in `02_BL_events` | `OFFEN` | Kopie nach `03_IDS/scripts/` statt Änderung |
| O6 | Egress-Sichtbarkeit (nur bei Verzögerungs-Läufen relevant) | `OFFEN` | entfällt, wenn Verzögerung gestrichen bleibt |
| O7 | Klassenbewusster Abgleich als Zusatz oder Hauptvariante | `OFFEN` | Haupt: Auftreten; Zusatz: klassenbewusst |

Checkliste vor S2: O1, O3 (erledigt). Vor S5: O5 entschieden, Pi-Konfiguration
dokumentiert (`iptables -S`, `tc qdisc show`, tshark-Version). Vor S4: O2
(erledigt), O7.
Nach jedem Schritt: Ergebnis hier eintragen, Abschlusskriterium abhaken.
