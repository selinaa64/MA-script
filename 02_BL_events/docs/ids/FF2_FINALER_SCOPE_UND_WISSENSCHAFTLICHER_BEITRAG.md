# FF2: finaler Scope und wissenschaftlicher Beitrag (18.10.2026)

Grundlage: Synthese v3, Excel v3, `FF2_LITERATUR_LUECKEN_FORSCHUNGSFRAGE`,
`FF2_MACHBARKEIT_EVENT_INTERCEPTION`, FF1-Berichte, Repository `02_BL_events`
(nur gelesen), Originalpaper. Kennzeichnung: [E] empirisch belegt, [A]
Autorenkonzept, [eA] eigene Ableitung, [Testbed] im eigenen Testbed nachgewiesen,
[Vermutung] technisch noch zu prüfen. Seiten sind PDF-Seiten. Nichts ausgeführt,
nichts geändert; Forschungsfragen und Thesis unverändert.

**Kurzfassung.** Der reduzierte IDS-Ansatz (IDS-0 vs. IDS-1, Oracle vs.
Classifier, Normalbetrieb plus legitime Störungen plus synthetische Inkonsistenz)
bearbeitet bereits den belastbaren empirischen Rest der Lücken L2.2, L2.3 und
L2.5. Ein realer router-seitiger Cloud-Eingriff ist technisch machbar, wird aber
vom vorgesehenen A1↔A3-IDS **nicht** beobachtet, erzeugt am Cloud-Pfad einen
Transportstau statt nachweisbarer Unterdrückung und ist von einem Uplink-Ausfall
mit passiven Metadaten nicht trennbar. Er stärkt keine der Lücken wesentlich.
**Empfehlung: Variante C = Variante A plus ein Uplink-Blockadelauf, der nicht als
Angriffserkennung, sondern als angriffsförmige Störklasse für die
Unterscheidbarkeitsfrage dient.** Das passt in 36 Stunden.

---

## A. Verifizierter technischer Ausgangspunkt

| Komponente | Stand | Beleg |
|---|---|---|
| A1-Ereignisse mit Zeitstempel, Oracle und Classifier | vorhanden: `pipeline_output/problem_b/klassifikation/vorhersagen.csv` mit `kandidat_ns`, `vorhersage`, `p_*`, `gt_typ`, `gt_primaer_id` je Kandidat; eingefrorener Live-Tracker (LR pooled, B1_trigger), Replay 43 Runs mit 0 Abweichungen | `problem_b/classify_candidates.py`; `docs/problem_b_freeze.md` Z. 166–169 [Testbed] |
| A3-Kandidaten und Klassen | vorhanden offline: `build_candidates_a3.py` (`lp_zyklus`), `regeln_a3.py` (A3Tabelle, A3Folge), `eval_a3.py`; Ausgaben `pipeline_output/problem_b/a3/*.csv`; Macro-F1 0,975 (B+D, 117 Ziele), 0 Alerts auf 26 h Baseline, Latenz Median 0,25 s | `docs/problem_b_a3.md` Z. 17–20, 176; `problem_b_freeze.md` Z. 232–247 [Testbed] |
| A1↔A3-Abgleich | vorhanden als Fusion: `fusion_a1a3.py`, `regeln_fusion.py` (strikt 0,987/0 FP; Rückfall 0,953/14 FP; D6 ±0,5 s, Folge 4,5 s) | `problem_b_freeze.md` Z. 289–328 [Testbed] |
| A2 | vorhanden offline: `build_candidates_a2.py` (G1–G3), `regeln_a2.py`, `eval_a2.py`; Ereignisse nur mit App (C/D), Macro-F1 0,33–0,45; ohne App 0 von 118 | `docs/problem_b_a2.md` Z. 33–34, 284–297 [Testbed] |
| Kanalzustand 443/8444 | vorhanden offline in `NEW_analysis_captures/analyse_kern.py`: Sonderintervalle `cloud_neuaufbau`, `verbindung_ausser_takt`, `verbindungsversuch` (Z. 1485–1515), Verbindungstabelle mit FIN/RST/`syn_wiederholt`/`ohne_antwort`, Taktkatalog (8444-Zyklus 31,31 s, 443-Lebenszeichen 10,00 s) | `docs/baseline_analyse_uebersicht.md` Z. 100–110, 152–176 [Testbed] |
| Sniffer-Lücken | Security-Counter ohne Schlüssel lesbar (`analyse_kern.py` Z. 2241–2246); Lücken bisher nur GT-seitig (`build_zigbee_ground_truth.py` Z. 45, 72) → als passives Merkmal neu zu bauen (klein) | [Testbed]/[eA] |
| Nur geplant | Störläufe (P-CLIENT-B, P-ETHBLOCK-B, P-DELAY-B in `capture_pilot.sh`, `dataset_pilots/` fehlt); Merkmal „Zeit seit letztem Poll“; Link-Status; A2/A3 live | `docs/bestandsaufnahme_2026-10-15.md` Z. 109, 257; `problem_b/live_tracker.py` Z. 20 |
| Topologie | Pi = Router/NAT (eth0 192.168.4.1 ↔ Controller 192.168.4.25; wlan0 Heimnetz), Messpunkt eth0 vor NAT, A3-Client auf dem Pi (`start_longpoll.sh`: ein `curl` je Zyklus, kein Retry, `set -e`) | `FF2_MACHBARKEIT…` A [Testbed] |
| Wiederverwendbare Daten | 18 Ereignisruns B/D mit A1/A3 (117 Ziele), 26 h Baselines mit Client, OOF-Vorhersagen, Sonderintervalle mit natürlichen Störungen (Neuaufbau 4×, SYN ohne Antwort 4×, Client-Fehlerschleife 1×, Sniffer-Verlust 5×) | `baseline_sonderintervalle.csv` [Testbed] |

Antworten zu Abschnitt 4 der Vorlage: (4) Einen router-seitigen Cloud-Eingriff
beobachten A2 (Stau/Neuaufbau/SYN ohne Antwort) und, als Folge, die App; A1 und A3
sind unberührt. (5) Ja, A3 läuft weiter: Client und Controller liegen im selben
L2-Segment, der Eingriff liegt auf dem Uplink [Testbed, Topologie]. (6) **Nein**, ein
A1/A3-Abgleich sieht den Cloud-Eingriff nicht. (7) Minimal nötig wäre ein
A2-Kanalzustandsarm (vorhandene Sonderintervall-Logik als Merkmal) und ein
A1↔A2-Ereignisarm nur in Konfiguration D; letzterer ist wegen 0,33–0,45 Macro-F1
nicht belastbar. (8) Der Kanalzustandsarm passt in das Budget (≈ 4 h), der
Ereignisarm nicht sinnvoll.

---

## B. Forschungslücken und zusätzlicher Erkenntnisgewinn

| Forschungslücke | Stand der Literatur | Beitrag ohne Angriff (Variante A) | Zusätzlicher Beitrag mit Angriff (Variante B) | Wissenschaftliche Bewertung |
|---|---|---|---|---|
| **L2.1 passive Funk-IP-Konsistenz derselben Meldekette** | Konsistenz gegen Spezifikation/Logs: HoMonit S. 9, 11 [E]; IoTGaze S. 5–8 [E]; CP-IoT S. 4–12 [E]; Zwei-Kanal-Integritätsprüfung: IoTBystander S. 3, 13–15 [E]; Sadikin S. 15–17 [A]; BehavIoT S. 13 Future Work [A] | erster ereignisweiser Abgleich A1↔A3 derselben Meldung ohne Schlüssel und Logs, mit FP/h auf 26 h Baseline und unter realen Störungen; synthetische Inkonsistenz als Funktionskontrolle | **unverändert**: Der Eingriff ändert die A1↔A3-Konsistenz nicht (A3 unberührt); er verändert nur den A2-Kanalzustand. Eine „Ereignisinkonsistenz“ entsteht am Cloud-Pfad nur in D und ist dort mit A2 nicht belastbar nachweisbar | Lücke eng, empirisch; durch Angriff nicht stärker bearbeitet |
| **L2.2 Beobachtungsqualität als Entscheidungszustand** | Konzept und Evaluation: van der Aa S. 6, 11 (potentially conforming, Anteil deterministisch) [E]; Pegoraro S. 25, 33, 40–41 (Schranken) [E]; Standardregel „fehlend = Alarm“: Jiang S. 4, Sadikin S. 16, Lara S. 12 [A/E]; „fehlend = normal“: CP-IoT S. 12 | IDS-1 vs. IDS-0 auf E0/E1/E2: Reduktion unbegründeter Alarme bei Client-Stopp/Link-Ausfall, Anteil „nicht entscheidbar“, FP/h, Latenz, im Strom (Pegoraro S. 46–47: offen) | **etwas stärker**: Der Uplink-Eingriff liefert einen Fall, in dem IDS-1 einen Alarm **unterdrücken** würde (Kanal gestört → nicht entscheidbar), obwohl die Ursache ein Eingriff ist. Das ist genau die von der Vorlage benannte Gefahr und ein wertvoller Befund, aber er entsteht ebenso durch einen legitimen Uplink-Ausfall, weil beide am Messpunkt identisch sind | Beitrag bleibt empirisch; der Eingriff macht die Grenze von IDS-1 sichtbar, braucht dafür aber keinen „echten“ Angreifer |
| **L2.3 Fehlerfortpflanzung Classifier → IDS** | Khan S. 17–25 (Parser → Detektor, keine Korrelation zur Genauigkeit, Distinguishability) [E]; HoMonit S. 11, IoTGaze S. 8 qualitativ; Lara S. 12–13 indirekt | vier Auswertungen (IDS-0/1 × Oracle/Classifier) auf identischen Testfällen und Zeitbasis (`kandidat_ns` = Ankerframe, D6 ±0,5 s); Zerlegung der IDS-Fehler nach Ursache; Prüfung von Khans Hypothese (CLOSE→shock-Verwechslung ändert die Konsistenzentscheidung nicht, wenn nur Auftreten abgeglichen wird; ändert sie bei klassenbewusstem Abgleich) | **unverändert**: Der Eingriff liegt an A2; Classifier-Fehler betreffen A1 | Über Khan hinaus begründbar: Fortpflanzung in eine ereignisweise Konsistenzprüfung mit Oracle-Pipeline als Baseline (Khan hat keine, S. 9–10) |
| **L2.5 Beobachtbarkeit definierter Störungen und Unterscheidbarkeit** | Legitime Ursachen benannt: CP-IoT S. 15, HAWatcher S. 4, Dash S. 9–10 [E], Boranbay S. 5 [E]; Angriffsklasse Event Interception: HAWatcher S. 4, CP-IoT S. 3/15 [A]; demonstriert: ChatterHub S. 11–12 [E]; Erkennung ohne Logs offen: CP-IoT S. 13 | Beobachtbarkeitsmatrix für Client-Stopp, Link-Ausfall, Verzögerung, Sniffer-Verlust an A1/A2/A3 mit Kanalzustandsindizien | **etwas stärker, nur als Störklasse**: Der router-seitige Eingriff (ChatterHub-Modell) ist am Messpunkt mit einem Uplink-Ausfall identisch [Protokoll/Topologie]. Genau das ist der Befund: Die Angriffsklasse ist aus passiven Metadaten nicht von Ausfall zu trennen. Dafür genügt ein Lauf; ein Angriffsnachweis auf Anwendungsebene ist nicht nötig und wäre (siehe C) ohnehin nur Verzögerung | Der Lauf gehört hinein, aber als „angriffsförmige Störung“, nicht als Angriffserkennung |

---

## C. Kritische Angriffsbewertung

- **Machbar?** Ja: FORWARD-DROP oder wlan0-Blockade auf dem Pi für den
  Controller-Verkehr, total oder längenselektiv; der Pi liegt im Routingpfad
  [Testbed]. Längenselektives Verwerfen innerhalb der Dauer-TLS-Verbindungen trifft
  Segmente, nicht Anwendungsnachrichten; TCP wiederholt, die Verbindung stockt oder
  wird neu aufgebaut [Protokoll].
- **Zustellwirkung unabhängig nachweisbar?** Nur über die App auf dem Handy
  (Benachrichtigung ja/nein/verspätet) als Evaluationsreferenz; die lokale API bleibt
  unberührt. Ob der Controller nach Freigabe nachliefert, ist **[Vermutung]** offen;
  für kurze Blockaden ist Nachlieferung (Wirkung B, Verzögerung) wahrscheinlicher als
  Verlust (Wirkung A). Für Konfiguration A/B gibt es am Cloud-Pfad keine
  ereignisgekoppelten Blöcke (0/118), also nichts, was ereignisweise unterdrückt
  werden könnte [Testbed].
- **Im geplanten IDS beobachtbar?** Im A1↔A3-IDS **nein**. Mit A2-Kanalzustandsarm
  nur als „Cloud-Pfad gestört“ (Retransmissions, SYN ohne Antwort, Neuaufbau), was
  die Baselines bereits viermal natürlich enthalten [Testbed].
- **Event Interception oder Kommunikationsstörung?** Wirkung C (allgemeine
  Unterbrechung) oder B (Verzögerung); Wirkung A ist ohne Anwendungsnachweis nicht
  behauptbar; Wirkung D (Beobachtungsverlust) entsteht nicht.
- **Zulässige Aussagen:** positiv: „IDS-1 stuft die Ereignisse während der Blockade
  als nicht entscheidbar ein; IDS-0 alarmiert; die App erhielt die Benachrichtigung
  verspätet/nicht (Referenz)“. Negativ bzw. generell: „router-seitige Blockade und
  Uplink-Ausfall sind am passiven Messpunkt nicht unterscheidbar“. **Nicht
  zulässig:** „Event Interception erkannt“, „Angriff erkannt“.
- **Privilegierte Informationen:** App-Benachrichtigungen und `longpoll_events.jsonl`
  nur als Referenz; IDS-Eingaben sind ausschließlich eth0-Metadaten und
  Zigbee-Kopffelder (vgl. `utils/fields.py`).

---

## D. Vergleich der Untersuchungsvarianten

| Kriterium | A: reduziert, ohne Angriff | B: mit realem Cloud-Eingriff als Angriff | C: A plus Uplink-Blockadelauf als angriffsförmige Störklasse |
|---|---|---|---|
| Literaturbegründung | stark für L2.2/L2.3/L2.5 (van der Aa, Pegoraro, Khan, CP-IoT S. 15, Dash) | zusätzlich ChatterHub S. 11–12, HAWatcher S. 4; aber Erkennungsanspruch nicht gedeckt | wie A, plus ChatterHub-Modell als Störklasse (ehrlich) |
| Bearbeitete Lücke | L2.2, L2.3, L2.5 (Beobachtbarkeit) | dieselben; L2.1 am Cloud-Pfad nicht belastbar | wie A, L2.5 um Angriff/Ausfall-Ununterscheidbarkeit erweitert |
| Sicherheitstechnischer Gewinn | mittel: Grenzen der Regel „fehlend = Alarm“ | scheinbar höher, real gleich: der Angriff ist am Messpunkt ein Ausfall | mittel-plus: belegt, dass die Angriffsklasse passiv nicht trennbar ist |
| Wiederverwendung | hoch (A1/A3-Daten, Fusion, Sonderintervalle) | zusätzlich A2-Arm und App-Protokoll nötig | wie A plus App-Protokoll im Blockadelauf |
| Machbarkeit | hoch | hoch technisch, niedrig für den Nachweis der Zustellwirkung | hoch |
| Reproduzierbarkeit | hoch | mittel (Selektivität, Nachlieferung unklar) | hoch (Blockade total, 90 s) |
| Aussagekraft bei negativem Ergebnis | hoch | gering (unklar, ob Angriff „gescheitert“ oder nur verzögert) | hoch (Ununterscheidbarkeit ist das Ergebnis) |
| Aufwand | 30–34 h | 38–46 h (A2-Arm, Selektivität, App-GT, Wiederholungen) | 32–36 h |
| Risiko des Scheiterns | niedrig | mittel-hoch | niedrig |
| Eignung sehr hochwertige MA | gut, wenn Grenzen klar benannt | Gefahr der Überinterpretation | gut, methodisch sauberer als B |

---

## E. Empfohlener endgültiger IDS-Umfang (Variante C)

**Experimente.** E0 Normalbetrieb (vorhanden: 18 Ereignisruns B/D, 26 h Baselines
mit Client); E1 Client-Stopp (2 Läufe, Konfiguration B); E2 Uplink-Blockade am Pi,
total, 90 s während Ereignissen (2 Läufe, Konfiguration B; in einem Lauf zusätzlich
App-Benachrichtigung auf dem Handy protokolliert, nur Referenz); E3 synthetische
Inkonsistenz (Offline-Entfernung einzelner A1-Vorhersagen bei unverändertem
Kanalzustand; Funktionskontrolle, nie Angriffsnachweis). Gestrichen: Ethernet-
Kabel ziehen (am lokalen Pfad identisch mit Client-Tod, weil der Client keinen
Reconnect hat), Verzögerung, Sniffer-Ausfall (nur aus vorhandenen natürlichen
Lücken berichten), selektive Längenfilter, A1↔A2-Ereignisarm.

**IDS-Varianten.** IDS-0: ereignisweiser Abgleich A1 → erwartete A3-Reaktion
innerhalb W (Start 10 s = 4,6 s A1-Latenz + 0,8 s A3 + Reserve), fehlend = Alarm.
IDS-1: wie IDS-0, zusätzlich Kanalzustand aus passiven Metadaten: 8444-Zyklus
aktiv (letzte Verbindung < 2 × 31,3 s), 443-Lebenszeichen (10 s) und
SYN-ohne-Antwort/Neuaufbau als „Cloud-Pfad gestört“, Zigbee-Counter-Lücke als
„Funk nicht beurteilbar“; Ausgänge konsistent / Alarm / nicht entscheidbar.
Unerwartetes IP-Ereignis nur zählen, nicht als Alarm.

**Eingaben.** A1 Oracle (Zigbee-GT-Anker) und A1 Classifier (eingefrorene
Problem-B-Ausgabe, LR pooled B1_trigger); A3-Kandidaten `lp_zyklus`; eth0-Metadaten.
Klassen zunächst ignoriert (Auftreten), danach klassenbewusst als Zusatzauswertung.

**Metriken.** Je Szenario und Variante: Erkennung (E3), Fehlalarme je Stunde (E0),
Alarme bei E1/E2, Anteil nicht entscheidbar, Latenz; Wilson nur deskriptiv,
zusätzlich Streuung je Run; vier Zellen IDS-0/1 × Oracle/Classifier; Fehlerzerlegung
je Ursache (A1-Fehler, A3-Fehler, Kanal, Regel).

**Zwingende Ground-Truth-Nachweise.** Zeitstempel der Eingriffe (Skript-Timeline
wie in `capture_pilot.sh`), `longpoll_events.jsonl` als Zustellreferenz A3,
Zigbee-GT (Profil außerhalb des Repos), App-Protokoll im E2-Lauf.

**Zulässige Aussagen.** „IDS-1 vermeidet x von y unbegründeten Alarmen bei
Client-Stopp/Uplink-Blockade und weist z % als nicht entscheidbar aus“; „Eingriff
und Ausfall sind am Messpunkt ununterscheidbar“; „Classifier-Fehler verändern die
Konsistenzentscheidungen um …“. **Nicht zulässig:** „Angriff erkannt“, „Event
Interception erkannt“, „die Meldung wurde unterdrückt“.

---

## F. Forschungsfragen: Empfehlung **2 (minimal anpassen)**

Die drei Teilaspekte bleiben; der Angriff wird nicht in die Frage aufgenommen,
sondern als Störklasse in FF2.1. Formulierung (vorläufig, nicht in der Thesis):

> **FF2.** *Unter welchen Beobachtungsbedingungen lassen sich Unterbrechungen der
> Funk-IP-Meldekette eines Smart-Home-Controllers durch einen passiven,
> schlüssellosen Konsistenzabgleich derselben Sensormeldungen feststellen, und wie
> bestimmen die passiv erkennbare Beobachtungsqualität und die Fehler der
> vorgeschalteten Ereignisrekonstruktion die Aussagekraft dieses Abgleichs?*
> – FF2.1 Beobachtbarkeit: Welche passiven Metadaten zeigen Client-Ausfall,
> Uplink-Blockade (auch router-seitig) und Beobachtungsverlust an, und welche
> Ursachen bleiben ununterscheidbar? (CP-IoT S. 15; HAWatcher S. 4; ChatterHub
> S. 11–12; Dash S. 9–10)
> – FF2.2 Qualitätsbewusster Abgleich: Reduziert ein dritter Ausgang „nicht
> entscheidbar“ unbegründete Alarme gegenüber „fehlend = Alarm“, und welche Alarme
> gehen dabei verloren? (van der Aa S. 6, 11; Pegoraro S. 25; Jiang S. 4; Sadikin
> S. 16; Lara S. 12)
> – FF2.3 Fehlerfortpflanzung: Wie verändern reale Classifier-Vorhersagen gegenüber
> Referenzereignissen die Entscheidungen? (Khan S. 17–25; HoMonit S. 11; IoTGaze S. 8)

Begründung: Die Lücken bleiben dieselben; der Eingriff ändert den
Untersuchungsgegenstand nicht, er belegt eine Grenze von FF2.1/FF2.2.

---

## G. 36-Stunden-Plan (Variante C)

| Block | Stunden | Inhalt | Zeitrisiko |
|---|---|---|---|
| 1 Vorbereitung | 3 | Client: `--max-time 40` und Neustart-Schleife ergänzen (sonst E1 = Link-Ausfall am lokalen Pfad); Pi-Konfiguration dokumentieren; Blockade-Kommando und Timeline-Logging testen (ohne Ereignisse, 5 min) | gering |
| 2 IDS-0/IDS-1 | 9 | Matcher auf Basis `fusion_a1a3.py`/`regeln_fusion.py` (Fenster, Auftreten), Kanalzustandsmerkmale aus `analyse_kern.py`-Logik (8444-Zyklus, 443-Lebenszeichen, SYN ohne Antwort), passive Counter-Lücke; Oracle- und Classifier-Eingabe; E3-Schalter | mittel (Kanalmerkmale offline → ereignisweise) |
| 3 Aufnahmen | 5 | E1 2×, E2 2× (je 10–15 min, 4–6 Ereignisse; ein E2-Lauf mit App-Protokoll); GT-Pipeline laufen lassen (vorhanden) | mittel (Zigbee-GT auf neuen Runs) |
| 4 Auswertung | 9 | vier Zellen × E0/E1/E2/E3, FP/h auf 26 h Baseline, nicht-entscheidbar-Anteil, Fehlerzerlegung, Wilson + Run-Streuung | gering |
| 5 Dokumentation | 6 | Tabellen, Beobachtbarkeitsmatrix, Grenzen, Verfahrensbeschreibung | gering |
| 6 Reserve | 4 | GT-Probleme, Client-Reconnect, Wiederholung eines Laufs | – |

Summe 36 h. Variante B würde mit A2-Arm, Selektivitätstest, App-Nachweis und
Wiederholungen 40–46 h brauchen und das Budget überschreiten.

---

## H. Abschließende Entscheidung

1. **Bearbeitet der reduzierte Ansatz ohne realen Angriff eine relevante Lücke?** Ja:
   den empirischen Rest von L2.2 (dritter Ausgang im Strom gegen „fehlend = Alarm“),
   L2.3 (Oracle-Pipeline, Khans Hypothese) und L2.5 (Beobachtbarkeitsmatrix), mit
   realen Störungen und FP/h auf 26 h Normalbetrieb. Konzeptionelle Neuheit wird
   nicht beansprucht.
2. **Würde ein realer Angriff die Lücke wesentlich stärker bearbeiten?** Nein. Der
   Cloud-Eingriff liegt außerhalb des A1↔A3-Pfads, ist am Messpunkt ein Uplink-
   Ausfall und liefert am Cloud-Pfad allenfalls Verzögerung ohne ereignisweisen
   Nachweis.
3. **Technisch real, wissenschaftlich kaum aussagekräftig?** Als Angriffserkennung
   ja. Als Störklasse im Unterscheidbarkeitsvergleich ist er wertvoll, weil er die
   Grenze von IDS-1 (Alarmunterdrückung bei Eingriff) sichtbar macht.
4. **Stärkster Beitrag in 4,5 Tagen:** Variante C.
5. **Ausreichend für eine hochwertige MA?** Ja, wenn die Grenzen explizit sind: kleine
   n je Störlauf (Fallstudie), nur Konfiguration B, keine Angriffserkennung, kein
   Nachweis selektiver Unterdrückung, Cloud-Pfad nur als Kanalzustand, Ereignisse
   eines Runs nicht unabhängig.
6. **Endgültige Empfehlung:** Variante C mit FF2 in der Fassung von Abschnitt F.
