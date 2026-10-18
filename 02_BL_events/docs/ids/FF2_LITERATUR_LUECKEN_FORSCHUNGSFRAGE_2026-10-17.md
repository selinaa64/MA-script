# FF2 (IDS): Literatur, Lücken, Forschungsfrage, minimales Konzept (17.10.2026)

Grundlage: Excel v3 (`Literaturübersicht` 34 Paper, `ids-detail` 15 Paper, `IDS
paper-FF`, `VGL` I1–I9/V1), Synthese v3, Originalpaper (tragende Stellen erneut
gelesen: HoMonit, IoTGaze, HAWatcher, CP-IoT, ChatterHub, BehavIoT, Jiang, Sunar,
Ozmen, Sadikin, Lourme, Lara, Dash, Boranbay, van der Aa, Pegoraro, Khan).
**Nicht in der Sammlung:** IoTGuard und IoTMon (nur als Vergleichszeilen in CP-IoT
Tab. I S. 3 erwähnt); IoTSpy nur Abstract. Aussagen dazu werden nicht getroffen.
Seiten sind PDF-Seiten. [E] experimentell, [A] Autorenaussage, [eA] eigene Ableitung.

---

## A. FF1-Dateikorrekturen (Teil A)

| Datei | Korrektur | Begründung |
|---|---|---|
| `FF11_VALIDIERUNG_2026-10-17.md` | A.2: „definitionsgemäß … Spezifikationsfolge“ → mit ZCL 8.2.2.3.1.6 vereinbar, nicht erzwungen, Bosch-Verhalten; B: „vermutlich Spezifikationsfolge, verallgemeinerbar“ → nur die Regel ist verallgemeinerbar; C.4: „Kausal nachgewiesen“ → Korrelation, Haltezeit konfundiert; Tabelle D: ZCL-Zeile als erledigt, Wilson nur deskriptiv plus Run-basierte Streuung | A.1 (1–6), A.2, A.3 der Vorlage |
| `FF1_FESTLEGUNG_VALIDIERUNG_2026-10-17.md` | B-Tabelle: „Spezifikationsfolge“ → „vereinbar, nicht erzwungen“; C/FF1: „unaufhebbar im Signal“ → „im untersuchten Merkmalsraum nicht trennbar; grundsätzliche Grenze braucht eigenen Nachweis“; FF1.1 Punkt 6 entsprechend; D.1 als erledigt mit Befund | A.1, A.2 |
| `FF1_NEUBEWERTUNG_2026-10-17.md` | C/FF1.1: „Nachweis, dass der Hauptfehler verfahrensunabhängig ist“ → „Prüfung, ob er über die geprüften Verfahren hinweg bestehen bleibt“ | A.2 |
| `FF1_ABSCHLUSS_2026-10-17.md` | A.2 Punkt 5: „vollständig“ → „vereinbar und durch Zone-Status-Werte gestützt“; Tabelle: „nur bei Bitänderung“ → „hinreichend, nicht notwendig“; Interpretationszeile; 11,2 FP/Tag als Extrapolation aus 38,7 h gekennzeichnet; „Informationsgrenze“ → „Mehrdeutigkeit im Merkmalsraum“; Wilson deskriptiv + Run-Streuung; E: „nur bei“ gestrichen | A.1, A.2, A.3 |
| `BA-latex/content/01_einleitung.tex` (Kommentarblock) | Präzisierung ergänzt: Bitänderung hinreichend, nicht notwendig; Ausbleiben = standardkonformes Bosch-Verhalten, nicht übertragen; „signalbedingt“ = Merkmalsraum; Wilson deskriptiv; 11,2/Tag Extrapolation; Zustand/Haltezeit konfundiert | A.1–A.3; nur Kommentar, kein sichtbarer Text |

Bereits korrekt und unverändert: FF1_ABSCHLUSS A.2 Punkt 2 („hinreichend, nicht
notwendig“) und Punkt 6 (Tabelle Standard/Bosch), die Hinweise „unaufhebbar nur mit
Nachweis der Nichtunterscheidbarkeit“ im LaTeX-Kommentar und in FF1_ABSCHLUSS B.5,
alle Konfundierungs-Hinweise in FF11-Validierung C.3. **Forschungsfragen FF1, FF1.1,
FF1.2 unverändert.** `pdflatex -draftmode thesis.tex`: Exit 0, keine Fehler. Keine
Rohdaten, Ergebnisse oder Skripte geändert.

---

## B. IDS-Forschungsstand

| Forschungsrichtung | Wichtigste Paper mit Fundstellen | Bereits erforscht | Tatsächlich offener Aspekt |
|---|---|---|---|
| 1 Ungewöhnliche Ereignisfolgen | HAWatcher S. 8–9, 12–14 (Korrelationen, 0,6–1,9 FP/Tag, FAR 0,04–0,42 %) [E]; Jiang S. 2–4 (Intervalle) [E]; SeIoT; HomeGuardian | Kat. 1 | – |
| 2 Regelbasierte IDS | Sadikin S. 9–14 (FC-Monotonie, Rate, RSSI; ohne Metriken) [E/A]; HAWatcher (Regeln vs. ARM/OCSVM S. 14); CP-IoT (Regelspezifikation) | Kat. 1 | fairer Vergleich auf Zigbee (Kat. 2 moderat, kein eigener Beitrag) |
| 3 ML-Anomalieerkennung | Lara S. 11–13 (PCA/EWMA, η 89–99 %); SeIoT; Sadikin OCSVM S. 14 | Kat. 1 | – |
| 4 Konsistenz Ereignis ↔ Systemverhalten | HoMonit S. 9 (DFA, Funk gegen App-Logik; TPR 0,98/TNR 0,95 S. 11) [E]; IoTGaze S. 5–8 (Graph gegen NLP-Kontext) [E]; CP-IoT S. 4–12 [E]; Sunar S. 3 (korrelierte Sensoren, „in transit“ ausgeschlossen) [A]; Sadikin S. 15–17 (Diagnosen, Konzept) [A] | Kat. 1: Konsistenz gegen Spezifikation/Logs/Korrelation | Konsistenz zweier **passiver, schlüsselloser Netzbeobachtungen derselben Meldekette** (L2.1 eng) |
| 5 Zustandsautomaten, Conformance Checking | HoMonit S. 9 (DFA); van der Aa S. 6, 11 (potentially conforming, 1248 Modelle) [E]; Pegoraro S. 25, 33, 40–41 (Schranken) [E] | Kat. 1: dritter Ausgang, Schranken, batch | Online/Strom (Pegoraro S. 46–47 Future Work) |
| 6 Mehrkanal / Cross-Layer | IoTBystander S. 3, 13–19 (Audio+Netz, Cross-Verification) [E]; Lourme S. 2, 4 (4 Sonden, Funk) [E]; CP-IoT (Hops); SeIoT S. 6 (BLE+IP, ein Graph) | Kat. 1: heterogene Kanäle | Funk ↔ IP derselben Meldekette (siehe 4) |
| 7 Fehlende/unsichere Ereignisse | Jiang S. 4 (fehlend = Anomalie); Sadikin S. 16 („absence = compromised“); Lara S. 12 („rational sign of anomaly“); CP-IoT S. 12 (fehlendes Log = normal); HAWatcher S. 13 (Verzögerungen als TP); IoTGaze S. 6 („device failure or app misbehavior“ nicht getrennt) [A/E]; van der Aa/Pegoraro (Konzept) | Kat. 1: Konzept nicht-binärer Ausgang; „fehlend = Alarm“ ist IDS-Standard | empirisch: Ausbleiben durch Beobachtungsverlust vs. durch Eingriff trennen (L2.2 Rest) |
| 8 Fehlerfortpflanzung Vorstufe → Entscheidung | Khan S. 17–25 (Parser → AD, Oracle) [E]; BehavIoT S. 7 (FNR gemessen); HoMonit S. 11, IoTGaze S. 8 (qualitativ) | Kat. 1 (Software-Logs) | Oracle-Pipeline als Baseline (L2.3 Rest, Evaluationsbedingung) |
| 9 Paketverlust, Verzögerung, unvollständige Beobachtung | HoMonit S. 11; IoTGaze S. 7; Dash S. 9–10 (Wi-Fi: Verlust ≤ 2 % → 90–98 %, Disassoziation) [E]; Boranbay S. 5 (Jamming = App-Lücke) [E]; Lourme S. 5 (FCS-Fehler verworfen); CP-IoT S. 15 (Netzverzögerung, Cloud-Ausfall als legitime Ursache) | Kat. 1: Ursachen bekannt | Unterscheidung legitimer Verlust vs. Eingriff am selben Beobachter (L2.5/L2.6) |
| 10 Sicherheitsrelevanz: Angriffe vs. Störungen | **Event Interception/Loss als Angriffsklasse:** HAWatcher S. 4 („Events can be intercepted and discarded by attackers … home security system can be muted“) [A]; CP-IoT S. 3 (SRA2), S. 15 („caused by network delays or IoT Cloud side failures … or an attacker intercepting the event packets“) [A]; **ChatterHub S. 11–12** (selektives Verwerfen der Hub-Pakete: Lock/Motion-Meldungen unterdrückt, Nutzer nicht benachrichtigt, Hub-Status unverändert) [E]. Reale Funkangriffe: Sadikin S. 6–14, Lourme S. 5–6, Boranbay S. 3–5 [E]. HoMonit S. 11–12, IoTGaze S. 8: Spoofing/Over-Privilege auf App-Ebene [E] | Kat. 1: Angriffsklasse definiert, Angriff demonstriert (ChatterHub) | **Erkennung** von Event Interception ohne Plattformlogs: CP-IoT S. 13 („detecting event losses … requires developer permissions“), CP-IoT Tab. I S. 3 (HoMonit und IoTGaze erkennen SRA2 nicht), HAWatcher braucht Klartext-Logs |

Was **nicht** mehr als neu dargestellt wird: Konsistenzprüfung, DFA, Mehrkanal,
dritter Prüfausgang, Fehlerfortpflanzung, Regel vs. ML, Zeitfenster.

---

## C. Kritisch bewertete Forschungslücken

| Forschungslücke | Literaturbegründung | Gegenbelege | Sicherheitsrelevanz | Wissenschaftliche Stärke |
|---|---|---|---|---|
| **L-A: Passive, logfreie Erkennung von Event Interception/Loss am IP-Pfad durch Abgleich mit der Funkbeobachtung derselben Meldekette, mit Trennung von legitimem Verlust und Eingriff (nicht entscheidbar als eigener Ausgang)** | Angriffsklasse: HAWatcher S. 4, CP-IoT S. 15; demonstriert: ChatterHub S. 11–12 [E]. Erkennung bisher nur privilegiert: CP-IoT S. 13 (Logs), HAWatcher (Klartext); HoMonit/IoTGaze erkennen SRA2 nicht (CP-IoT Tab. I). Legitime Ursachen benannt: CP-IoT S. 15, HAWatcher S. 4, Dash S. 9–10, Boranbay S. 5. Entscheidungsmodell bekannt: van der Aa S. 6, Pegoraro S. 25. Baseline bekannt: „fehlend = Alarm“ (Jiang S. 4, Sadikin S. 16, Lara S. 12) | IoTBystander verifiziert Ereignisintegrität über zwei Kanäle (S. 3, 13–15), aber heterogen (Audio) und nicht gegen Unterdrückung getestet; Sadikin S. 15–17 Konsistenz als Konzept, privilegiert; HAWatcher S. 5 behauptet, Jamming sei über Sequenzlücken leicht erkennbar (ohne Nachweis); FF1.2 zeigt: Cloud-Pfad ohne App praktisch unbeobachtbar, lokaler Pfad nur mit Client | hoch: Unterdrückung von Sicherheitsmeldungen ist in der Literatur als Angriff definiert und demonstriert; ein passiver Abgleich wäre der erste logfreie Detektor dieser Klasse in der Sammlung [eA] | **mittel-hoch**: empirisch, klar prüfbar, negatives Ergebnis aussagekräftig (nicht entscheidbar); konzeptionell keine Neuheit |
| L-B: Wirkung fehlerhafter Ereignisrekonstruktion auf Sicherheitsentscheidungen (Oracle vs. Classifier) | Khan S. 17–25 (Fortpflanzung empirisch, Software-Logs); HoMonit S. 11, IoTGaze S. 8 (qualitativ); Lara S. 12–13 (indirekt) | Khan: Prinzip und Empirie bekannt; van der Aa/Pegoraro: Unsicherheit propagieren bekannt | mittel: bestimmt FP/h des Detektors | mittel: als eigene FF schwach (Evaluationsbedingung), als Bedingung von L-A sinnvoll |
| L-C: Beobachtungsqualität als Prüfzustand senkt Fehlalarme | van der Aa S. 6, 11; Pegoraro S. 25, 33; Sadikin S. 17 (Eskalation) | Konzept vollständig bekannt; offen nur Strom und FP/h | mittel | niedrig als eigene FF; ist das Entscheidungsmodell von L-A |

Richtung D (beobachtbare Manipulationen im realen System) ist in L-A enthalten;
Richtung E: keine stärker begründete Alternative gefunden. Reine
Störungserkennung ohne Eingriffsszenario (nur Verlust/Verzögerung) wäre keine
Angriffserkennung und wird nicht empfohlen.

---

## D. Empfehlung für FF2

**Argumentationskette.**
1. Event Interception (Abfangen/Verwerfen von Sensormeldungen) ist eine definierte
   Angriffsklasse (HAWatcher S. 4; CP-IoT S. 15 SRA2) und am Hub-IP-Pfad demonstriert:
   ChatterHub verwirft selektiv Hub-Pakete, Lock- und Motion-Meldungen erreichen den
   Nutzer nicht, der Hub-Status bleibt unauffällig (S. 11–12) [E].
2. Bekannte Detektoren brauchen Plattformlogs oder Klartext (CP-IoT S. 13;
   HAWatcher) oder erkennen diese Klasse nicht (HoMonit, IoTGaze; CP-IoT Tab. I S. 3).
3. Dieselbe Beobachtung (Meldung bleibt am IP-Pfad aus) hat legitime Ursachen:
   Netzverzögerung, Cloud-Ausfall (CP-IoT S. 15), Verbindungsinstabilität (HAWatcher
   S. 4), Funkstörung und Disassoziation (Dash S. 9–10), Jamming als Lücke (Boranbay
   S. 5), Client nicht vorhanden (FF1.2). Die IDS-Literatur setzt trotzdem „fehlend =
   Alarm“ (Jiang S. 4, Sadikin S. 16, Lara S. 12) oder „fehlend = normal“ (CP-IoT
   S. 12); ein dritter Ausgang ist konzeptionell bekannt (van der Aa S. 6; Pegoraro
   S. 25), aber nicht im Strom und nicht für diese Angriffsklasse evaluiert.
4. Offen ist also die **empirische** Frage, ob ein passiver, schlüsselloser
   Beobachter mit Sicht auf Funk und IP-Pfad derselben Meldekette eine Unterdrückung
   erkennt und von legitimen Störungen trennt, oder ob er sie als nicht entscheidbar
   ausweisen muss. Das nutzt die Positionsbefunde aus FF1.2 (lokaler Pfad bei aktivem
   Client fast vollständig, Cloud-Pfad schwach) und die Fehlerstruktur aus FF1.1.

**FF2 (eine Hauptfrage, keine Teilfragen):**

> *Inwieweit lässt sich eine Unterdrückung von Sensormeldungen auf dem IP-Pfad eines
> Smart-Home-Controllers durch einen passiven, schlüssellosen Konsistenzabgleich mit
> der Funkbeobachtung derselben Meldekette erkennen und von legitimen Betriebs- und
> Beobachtungsstörungen unterscheiden, und welcher Anteil der Fälle bleibt dabei
> nicht entscheidbar, wenn die Ereignisse nur aus Metadaten rekonstruiert werden?*

Zwei Evaluationsaspekte, keine Teilfragen: (a) Unterscheidbarkeit Eingriff vs.
legitime Störung vs. nicht entscheidbar; (b) Wirkung der Rekonstruktionsfehler
(Oracle-Ereignisse vs. Classifier-Ereignisse) auf Fehlalarme und Erkennung.

**Erkenntnisbeitrag:** Eine Aussage der Form „Unterdrückung am lokalen Pfad ist aus
Funk + IP-Metadaten ohne Logs erkennbar, wenn Kanalzustandsindizien (Session,
Wiederholungen, Link) vorliegen; ohne sie ist sie von Client-Ausfall/Link-Ausfall
nicht trennbar, Anteil x % nicht entscheidbar; Classifier-Fehler erhöhen die
Fehlalarme um y“. Auch das negative Ergebnis (nicht trennbar) ist ein belastbarer
Befund gegen die Standardregel „fehlend = Alarm“.

**Bezug zu FF1:** fachlich, nicht nur technisch. Der Abgleich braucht die
A1-Rekonstruktion (FF1.1) und die Beobachtbarkeit je Pfad (FF1.2). Die Verbindung
ist aber nicht die Neuheit; sie ist Eingabe und Evaluationsbedingung.

**Gegenbelege / Grenzen:** IoTBystander (Zwei-Kanal-Integritätsprüfung, Kat. 1 als
Design); Sadikin (Konsistenz als Konzept); Konzept „dritter Ausgang“ Kat. 1. Der
lokale TLS-Pfad ist testbedspezifisch; übertragbar ist das Prinzip „Meldung am Funk
gesehen, am nachgelagerten Pfad ausgeblieben, Kanalzustand entscheidet“. Keine
Aussage zu Angriffen am Funk (Jamming, Spoofing) und keine Erkennung am Cloud-Pfad
ohne App (FF1.2: A2 ohne App 0/118). Keine weltweite Neuheit behauptet; Lücke gilt
innerhalb der Sammlung.

---

## E. Minimales IDS-Konzept

**Funktionsprinzip (MVP).** Ereignisweiser Abgleich A1 ↔ A3 (optional A2):
- Eingaben: A1-Ereignisse (Oracle-Referenz oder eingefrorener A1-Classifier,
  Problem-B-Ausgabe mit Zeitstempel und Klasse), A3-Kandidaten (8444-Long-Poll,
  vorhanden), A2-Kandidaten (443, vorhanden), **Kanalzustandsindizien** je Zeitpunkt:
  Long-Poll-Session aktiv (SYN/Antworten auf 8444), TCP-Wiederholungen/RST, eth0-
  Verkehr überhaupt vorhanden, 2-h-Berichte, Sniffer-Counter-Lücken (vorhanden aus
  GT-Builder, aber nur Metadaten verwenden).
- Zustände je A1-Ereignis innerhalb Fenster W (≈ 4,6 s A1-Latenz + 0,3 s A3 + Toleranz,
  Startwert 10 s): **konsistent** (A3 innerhalb W), **unterdrückt-verdächtig** (A3
  fehlt, Session aktiv, keine Link-Indizien), **nicht entscheidbar** (A3 fehlt und
  Session/Link fehlen oder Sniffer-Lücke), **unerwartet** (A3 ohne A1).
- Regeln: deterministischer Zustandsautomat; keine ML.
- Ausgaben: Zustand je Ereignis, Alarmliste, Fehlalarme je Stunde.

**Baseline.** „Fehlend = Alarm“ mit demselben Fenster W (Jiang S. 4; Sadikin S. 16;
Lara S. 12). Fair, weil gleiche Eingaben, gleiches Fenster, nur ohne
Kanalzustands-Indizien und ohne dritten Ausgang. Zweite Baseline optional: festes
60-s-Fenster (HAWatcher).

**Benötigte Daten.** Vorhanden: 18 Ereignisruns B/D mit A1/A3 (117 Ziele), 26 h
Baselines mit Client, OOF-Classifier-Ausgaben, Replay-Pfad. Neu (ca. 10–14 Läufe à
10–20 min in Konfiguration B mit aktivem Client, je 4–6 Ereignisse):
- legitime Störungen: Client gestoppt; Ethernet am Controller getrennt; Verzögerung
  per `tc netem` am Router (z. B. 2 s, 10 s); Sniffer kurz aus bzw. entfernt;
  optional Wi-Fi-Last (Dash);
- Eingriff (kontrolliert, eigenes Testbed): selektives Verwerfen der 8444-Antworten
  bzw. der 443-Ereignispakete am Router/Pi per Firewall nach dem Muster von
  ChatterHub Case 2 (Keepalives passieren lassen), Trigger während Ereignissen;
- Normalbetrieb E0 aus Bestand.
Pläne existieren in `capture_pilot.sh` (P-ETHBLOCK, P-DELAY); Eingriffsort ist
festzulegen (Router-Pi vs. Controller-Seite).

**Metriken.** Erkennung je Szenario (Eingriff erkannt ja/nein, Latenz), Fehlalarme je
Stunde auf E0 und auf legitimen Störläufen, Anteil nicht entscheidbar je Szenario,
Verwechslungsmatrix Eingriff/Störung/Normal, jeweils für Oracle- und
Classifier-Eingaben; Wilson deskriptiv, Run-basierte Streuung; n klein, Fallstudie.

**Aufwand (zwingend):** Matcher + Kanalzustandsindizien 2–3 Tage; Störungs- und
Eingriffsaufnahmen 1 Tag (plus 0,5 Tag Eingriffsort/Firewall-Test); Auswertung
1–2 Tage; Dokumentation 1–2 Tage. **Summe 5–8 Arbeitstage (±2).** Optional:
A2-Indizien (TCP-Wiederholungen) +1 Tag; ZBDS2023 als externe Negativkontrolle
+1 Tag; Live-Betrieb +1–2 Tage.

**Risiken.** (1) Eingriff am Pi-Firewall könnte sich artefaktisch von Client-Stopp
unterscheiden (zu leicht) oder identisch aussehen (zu schwer); deshalb beide
Eingriffsorte testen und Kanalzustandsindizien vorab prüfen. (2) Verzögerungen
größer als W erzeugen „unterdrückt“ fälschlich; W-Sensitivität berichten. (3)
Classifier-Fehler (CLOSE → shock) betreffen nur die Klasse, nicht das Auftreten;
Abgleich zuerst auf Auftreten, Klasse als Zusatz. (4) Kleine n (4–6 Ereignisse je
Lauf): Fallstudie, keine Raten mit enger Unsicherheit. (5) Negatives Ergebnis
(Eingriff und Ausfall nicht trennbar) ist wissenschaftlich verwertbar: Es widerlegt
„fehlend = Alarm“ für diesen Pfad und quantifiziert den nicht entscheidbaren Anteil.

---

## F. Klare Entscheidung

1. **Stärkste Lücke:** L-A, die passive, logfreie Erkennung von Event Interception
   am IP-Pfad durch Abgleich mit der Funkbeobachtung, mit Trennung von legitimen
   Störungen und einem nicht-entscheidbaren Ausgang. Belege: Angriffsklasse
   (HAWatcher S. 4; CP-IoT S. 15), Demonstration (ChatterHub S. 11–12), fehlende
   logfreie Erkennung (CP-IoT S. 13, Tab. I), legitime Alternativursachen (CP-IoT
   S. 15; Dash S. 9–10), Standardregel „fehlend = Alarm“ (Jiang, Sadikin, Lara).
2. **Forschungsfrage:** die FF2 in D.
3. **Verbindung zum Classifier:** fachlich sinnvoll als Eingabe und
   Evaluationsbedingung (Oracle vs. Classifier), nicht als Neuheit; ein IDS ohne
   A1-Rekonstruktion könnte Unterdrückung nicht von „kein Ereignis“ trennen.
4. **Minimal zu implementieren:** ereignisweiser Zustandsautomat A1 ↔ A3 mit
   Kanalzustandsindizien und vier Ausgängen; Baseline „fehlend = Alarm“;
   Auswertungsskript; 10–14 Störungs-/Eingriffsläufe.
5. **Dauer:** 5–8 Arbeitstage (±2), zwingender Teil.
6. **Sofort beginnen?** Fast. Vorher eine **Machbarkeitsprüfung von einem halben
   Tag**: Wo kann der Eingriff (selektives Verwerfen) so gesetzt werden, dass A2/A3
   ihn sehen, und welche Kanalzustandsindizien unterscheiden ihn von Client-Stopp
   und Link-Ausfall? Fällt sie negativ aus, bleibt die Frage gültig und das
   erwartbare Ergebnis ist das negative („nicht entscheidbar“). Keine weitere
   Literaturprüfung nötig; IoTGuard/IoTMon fehlen in der Sammlung, betreffen aber
   App-Interaktionen, nicht diese Lücke.
