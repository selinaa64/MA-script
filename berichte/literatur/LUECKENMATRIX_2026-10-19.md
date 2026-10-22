# Lückenmatrix: Forschungslücken aus der geprüften Literatur (Stand 19.10.2026)

Grundlage: `berichte/literatur/LITERATUR_PRUEFPROTOKOLL_2026-10-19.md` (34 Paper der Excel v3, am Original geprüft). Jede Fundstelle unten ist dort mit Originalsatz belegt. Seitenangaben = PDF-Seiten. Kennzeichnung: [E] im Paper empirisch gezeigt, [A] Autorenaussage, [eA] eigene Ableitung, [Testbed] nur für das untersuchte Testbed.

## 0. Kriterien und Geltungsbereich

**Lückentypologie.** Nach Miles (2017, Aufbau auf Robinson et al. 2011 und Müller-Bloch/Kranz 2014) werden sieben Lückentypen unterschieden: Evidenzlücke (widersprüchliche Befunde), Wissenslücke (Frage nicht untersucht), Praxis-Wissenslücke, methodische Lücke (Methodenwahl prägt die Befunde), empirische Lücke (Aussage nicht empirisch geprüft), theoretische Lücke, Populations-/Setting-Lücke. Der Auftrag verlangt vier Typen; die Zuordnung ist: **empirisch** (Miles: empirical), **methodisch** (methodological), **Setting/Population** (population), **Wissenslücke** (knowledge). Evidenzlücken werden, wo sie vorkommen, als Unterfall der empirischen Lücke genannt.

**Belegstandard für eine Lücke** (Regel 3 des Auftrags): (a) die nächstliegenden Paper sind benannt, (b) für jedes ist mit Fundstelle gesagt, warum es die Lücke nicht schließt, (c) der Lückentyp ist zugeordnet. Zusätzlich wird je Lücke angegeben, welcher Teil **Kat. 1** (ausreichend erforscht, wird zitiert, nicht beansprucht) und welcher Teil offen ist.

**Aufbau der Kapitel** (für Schritte 3 und 4): Einleitung nach dem CARS-Modell (Swales: Territorium abstecken, Nische benennen, Nische besetzen); Stand der Forschung konzeptzentriert nach Webster und Watson (2002), also nach Konzepten geordnet, nicht Paper für Paper. Forschungsfragen werden in Schritt 2 gegen FINER (feasible, interesting, novel, ethical, relevant) geprüft.

**Abdeckungsvorbehalt.** Die Sammlung umfasst 34 Paper, die in Kategorien 1–5 der Excel eingeteilt wurden; eine dokumentierte Suchstrategie (Datenbanken, Suchbegriffe, Zeitraum, Ein-/Ausschlusskriterien) liegt nicht vor. Kapitel 3 ist deshalb eine **konzeptzentrierte, nicht systematische Übersicht**. Jede Lücke gilt „in der gesichteten Literatur“; eine weltweite Nichtexistenz wird nicht behauptet. Für zwei Lücken (G8c, G7 außerhalb der Sammlung) ist vor der Beanspruchung eine gezielte Restsuche nötig (siehe Abschnitt 4).

## 1. Was die gesichtete Literatur bereits zeigt (Kat. 1, wird zitiert, nicht beansprucht)

| Konzept | Belege (Paper, Fundstelle, Kennzeichnung) | Konsequenz für die Thesis |
|---|---|---|
| Ereignisinferenz aus verschlüsseltem **IP-Verkehr** (Längen, Richtung, Timing) | PINGPONG S. 10–11 Recall 97 % [E]; IoTAthena S. 10–11 [E]; Ahsan S. 9–10 [E]; IoTEvent Tab. 2 S. 6 [E]; ChatterHub Tab. 4/5 S. 10 [E]; Apthorpe S. 3–4 (nur Raten) [E] | keine Neuheit „Metadaten verraten Ereignisse“ |
| Ereignis-/Zustandsinferenz aus verschlüsseltem **Zigbee-Funk ohne Schlüssel** | ZLeaks S. 9, 12–14 [E]; ZPA S. 7, 13–14 [E]; HoMonit Tab. 2 S. 8, S. 11 [E]; IoTGaze S. 7 (98,46 %) [E]; Peek-a-Boo S. 5–6 [E]; Chen S. 16 [E]; Boiano S. 7–8 (Gerätetyp) [E] | A1 ist eine etablierte Beobachtungsposition |
| **Kontinuierliche Erkennung** im Strom (Burst-Segmentierung, gleitendes Fenster, Zustandsautomaten) | HoMonit S. 9–10 (Burst 1 s) [E]; IoTGaze S. 3 (Sliding Window) [A/E]; PINGPONG S. 8 (State Machines) [E]; Ahsan S. 5 [E]; ChatterHub S. 5 (PELT) [E] | Stream-Prinzip bekannt; offen ist die Bewertung je Zeit (G2) |
| **Zustandsbit** gegen identische Signaturen | HoMonit S. 9 „we use one bit to trace the current state“ [A, umgesetzt]; IoTGaze S. 6 „we can use one variable“ [A, Vorschlag] | Zustandsverfolgung nicht als neu beanspruchen (vgl. G1) |
| **Periodische Meldungen** als Geräte-/Hintergrundsignal | ZLeaks S. 8–9, Tab. 7 S. 15 [E]; Z-IoT S. 3–6 [E]; GHOST S. 22 (Zigbee-Grundlast) [E]; Mainuddin S. 9 [E] | Hintergrundverkehr ist Stand; offen ist seine Rolle als Fehlalarmquelle je Zeit (G2/G3) |
| **Geräteklassen-Identifikation** aus Zigbee-Metadaten | Z-IoT S. 6 [E]; ZPA S. 11–12 [E]; Boiano S. 7–8 [E] | nicht Gegenstand der Thesis |
| **Beobachtungsposition als Dimension** (WAN vs. WLAN, mehrere IP-Pfade) | PINGPONG S. 1, 3, 10 (WAN/Wi-Fi gleichwertig; Hue nur Device-Cloud) [E]; IoTEvent S. 2, 7 (WAN/Wi-Fi getrennt berichtet) [E]; Apthorpe S. 2 (nur WAN) [A]; ChatterHub S. 2 (drei Positionen am Hub-Uplink) [A] | Positionsvergleich am IP-Pfad ist Stand; Funk ↔ IP derselben Kette fehlt (G4) |
| **Mehrkanal-Erfassung** und Fusion | Peek-a-Boo S. 2–3 (WiFi/ZigBee/BLE getrennt) [E]; IoTBystander S. 15 (Audio + WLAN, Fusion) [E]; SeIoT S. 9 (Port-Mirror + BLE-Sniffer) [E]; GHOST S. 19–20 (sechs Schnittstellen) [E]; Majib S. 1 (Netz + Zustände) [E] | Mehrkanal ist Stand; offen ist der Abgleich derselben Meldung (G4, G7) |
| **Konsistenzprüfung** gegen Spezifikation, App-Logik oder Logs | HoMonit S. 1, 9 (DFA) [E]; IoTGaze S. 5 (NLP-Graph) [E]; CP-IoT S. 8 (Regelgraph) [E]; HAWatcher S. 8–9 (Korrelationen, Klartext-Events) [E]; HomeGuardian S. 1 (Systemlogs) [E]; Jiang S. 3 (App-Log) [E]; Sunar S. 3 (physikalische Korrelation, Hub-Daten) [E] | Konsistenz als Prinzip ist Stand |
| **Nicht-binärer Prüfausgang** unter unsicheren Daten | van der Aa S. 6 („potentially conforming“), S. 11 [E]; Pegoraro S. 25 (Schranken), S. 40–41 (Realdaten) [E] | Konzept „nicht entscheidbar“ wird übernommen und zitiert |
| **Fehlerfortpflanzung Vorstufe → Detektor**, empirisch | Khan S. 18 („no strong correlation“), S. 20 [E]; van der Aa S. 2 („incorrect as well“) [A] | Prinzip ist Stand (Software-Logs); offen ist die Übertragung (G9) |
| **Frame-Counter-Monotonie** gegen Replay; Wirkung von Jamming an der Meldeebene; Wi-Fi-Koexistenz | Sadikin S. 10 [E, qualitativ]; Boranbay S. 5 (Lücke 15:32–16:01) [E]; Dash S. 9 (PDR ≥ 90 % bei Überlappung, Disassoziation) [E] | Störursachen sind benannt; offen ist ihre Trennung am Beobachter (G10) |
| **Event Interception** als Angriffsklasse, demonstriert | ChatterHub S. 12 (selektives Dropping, Hub-Status unauffällig) [E]; CP-IoT S. 3 (SRA2) [A]; HAWatcher S. 4 [A] | Motivation für FF2; keine eigene Angriffsneuheit |

## 2. Lückenmatrix

### Teil FF1 (Ereignisrekonstruktion)

| ID | Lücke (eine Aussage) | Typ | Nächstliegende Paper und warum sie die Lücke nicht schließen | FF | Evidenzstärke |
|---|---|---|---|---|---|
| **G1** | Unter welchen Sensorzuständen ist die **Richtung** eines binären Zustandswechsels (open/close) aus schlüssellosen Zigbee-Metadaten überhaupt ableitbar, und wie wird ein Zustandstracker initialisiert und nach einer verpassten Meldung resynchronisiert? | Wissenslücke (Informationsgrenze) + empirisch | ZLeaks: Open/Close und Lock/Unlock ET = 1,5, „command is identified, but not the state“ (S. 12, Tab. 6 S. 14) [E]; ZPA: Klasse II nur „Status change“, Begründung per Klartext („differ by only one byte“, S. 10), nicht getestet [A]; IoTAthena: Lock/Unlock „same packet sequences and inter-packet time intervals“ (S. 4 Fn. 2) [E]; PINGPONG: ON/OFF bei WeMo/TP-Link nicht trennbar (S. 10) [E]; Apthorpe: Raten zeigen nicht „whether the switch is on or off“ (S. 4) [A]; Chen: Label ist das Paar „Open&Close“ (S. 14) [E]; HoMonit: 1-Bit-Zustand umgesetzt (S. 9), Startzustand nur im Experiment gesetzt (S. 13), Resynchronisation nicht beschrieben, Fehlerursachen qualitativ (S. 11) [A]; IoTGaze: Zustandsvariable nur vorgeschlagen (S. 6) [A]. Kein Paper quantifiziert, wann die Richtung aus dem Verkehr (zweite Meldung ja/nein) folgt und wann nur aus dem Zustand; kein Paper behandelt IAS-Zone-Kontaktsensoren mit Erschütterungszustand. | FF1.1 | mittel (Richtungsproblem Kat. 1; Zustandsabhängigkeit und Initialisierung offen; Testbed-Konfundierung Haltezeit ↔ Zustand beachten) |
| **G2** | Für Zigbee-Funk fehlt eine Bewertung der kontinuierlichen Erkennung mit **Fehlalarmen je Beobachtungszeit und Latenz** im Normalbetrieb; vorhandene Zahlen sind je Ereignis, je Paket oder je Fenster. | methodisch + empirisch | ZLeaks: „no False Positives (FP) or True Negative (TN) outcomes“ (S. 11) [E]; ZPA: 5-fach-CV je Fenster, kein Strom (S. 11) [E]; HoMonit: TNR 0,92–0,95 je Testfall, Fehlalarmrate über Inferenz-F1 begründet (S. 2, 11–12) [E]; IoTGaze: 98,46 % Ereignisidentifikation, keine Rate je Zeit (S. 7) [E]; Peek-a-Boo: „performed the analysis offline“ (S. 4) [E]; Boiano: Fenster brauchen ≥ 2 Pakete, Einzelframe-Ereignisse fallen durch (S. 7) [E]; IP-Seite: PINGPONG FPR „per 100 events“ (S. 11), Ahsan „1 false positive per 0.117 million packets“, „a true negative is not possible“ (S. 9–10), IoTAthena offline (S. 4), BehavIoT FPR am IP-Gateway (S. 7) [E]. Zeitbezogene Fehlalarme gibt es nur am IP-Pfad; für Zigbee fehlen Leerlauf-Baselines mit Dauer. | FF1.1 | mittel-hoch |
| **G3** | Es fehlt die **Trennung der Fehlerquellen**: Fehler aus begrenzter Ereignisinformation in den Metadaten (mehrdeutige, zustandsbedingt ausbleibende, periodikähnliche Meldungen) gegenüber Fehlern aus Segmentierung, Klassifikation und Nachverarbeitung. | methodisch (Evaluationsdesign) | HoMonit nennt „packet loss, unrelated wireless traffic, or traffic jam splitting a burst“ (S. 11) [A] und filtert Hintergrund vor der Inferenz (S. 7); IoTGaze: „detection failure is mainly due to packet loss“ (S. 7) [A]; ZLeaks: Motion-Bursts wiederholen sich (S. 8), zwei Fehler durch out-of-order Pakete (S. 15) [E]; GHOST: Zigbee-Grundlast „irrespective of the activity“ (S. 22) [E]; Z-IoT: Idle-Verkehr trägt Klasseninformation (S. 3) [E]. Alle beschreiben Ursachen qualitativ; keines vergleicht dieselbe Entscheidung mit Referenzfenstern (Oracle-Segmentierung) gegen den Strom, um den Anteil der Verarbeitung zu messen. | FF1.1 | mittel |
| **G4** | Dieselben **vom Sensor ausgehenden Meldungen** wurden nicht gleichzeitig am Funk und an den IP-Pfaden desselben Controllers mit gemeinsamer Referenz beobachtet; offen ist, welche Information ein Pfad trägt, welche der Hub aggregiert und welche nur unter Beobachtervoraussetzungen (Schlüssel, App-Zustand, authentifizierter Client) verfügbar ist. | Setting/Population + empirisch | PINGPONG: Zigbee-Geräte nur über Hubs per Ethernet (S. 4), Positionen WAN/Wi-Fi am IP-Pfad (S. 3, 10) [E]; ChatterHub: „We only monitor network traffic between the smart-home hub and the cloud servers“ (S. 13), contact F1 ≤ 0,47 (Tab. 5 S. 10) [E]; BehavIoT: SmartThings-Hub FNR 71,88 % (S. 7), Funk-Sniffer als Future Work (S. 13) [E/A]; Peek-a-Boo: Funk, Hub ausgeschlossen (S. 5), kein IP-Vergleich [E]; IoTBystander: Netzkanal = Access Point, Zigbee nur über Hub (S. 10, 13); nur zwei Ereignistypen in beiden Kanälen (Tab. 8 S. 17) [E]; SeIoT: zwei Positionen nur zur Geräteabdeckung (S. 9) [E]; GHOST: nur Gateway, „no other external … device“ (S. 18), ZNP-Rekonstruktion statt Funk (S. 8) [E]; Majib: nur NAT-Verkehr, kein Zigbee-Funk (S. 14) [A]; Z-IoT: nur Funk, nur Idle (S. 3–4) [E]. | FF1.2 | mittel (Mehrkanal Kat. 1; derselbe Sensorpfad Funk ↔ Hub-IP mit Referenz offen) |
| G5 (Aspekt) | Regelbasierte gegen ML-Verfahren auf **demselben Zigbee-Strom** | empirisch (schwach) | ZLeaks regelbasiert (S. 7–8), ZPA/Peek-a-Boo/Chen ML (S. 11; S. 6; S. 15), HAWatcher Regel vs. ML nur auf Klartext-Logs (S. 13); kein fairer Vergleich auf einem Zigbee-Strom. | Untersuchungsaspekt in FF1.1, keine eigene Teilfrage | niedrig als Lücke |
| G6 (Grenze) | **Übertragbarkeit** über Topologie, Firmware, Installation | empirisch, bekannt | Boiano: Cross-Topologie „moderate“ (Typ) bis „significantly“ (Einzelgerät), RFD F1 < 0,2 (S. 8) [E]; PINGPONG: „a signature may evolve over time“ (S. 17) [A]; Ahsan: Signaturen ändern sich (S. 10) [E]; Peek-a-Boo: „exact brand and device type“ nötig (S. 3, 10) [A]; IoTAthena: Firmware „slight changes“ (S. 6 Fn. 4) [A]. Übertragbarkeit ist als Grenze bekannt und im eigenen Testbed (ein Gerät je Typ) nicht beantwortbar. | Grenzen-Kapitel, keine FF | hoch für „bekannt“ |

### Teil FF2 (Intrusion Detection / Konsistenzprüfung)

| ID | Lücke (eine Aussage) | Typ | Nächstliegende Paper und warum sie die Lücke nicht schließen | FF | Evidenzstärke |
|---|---|---|---|---|---|
| **G7** | Eine **passive, schlüssellose, ereignisweise Konsistenzprüfung derselben Meldekette an zwei Netzpositionen** (Funkframe ↔ nachgelagerte Zustellung), mit Inkonsistenz als eigenem Ausgang, ist in der Sammlung nicht evaluiert. | empirisch + Setting | HoMonit: Referenz ist die Spezifikation (DFA), „An alarm will be raised once the verification fails“ (S. 1, 9) [A]; IoTGaze: Referenz NLP-Graph (S. 5) [A]; CP-IoT: Verkehr gegen Regelgraph, Ereignisverlust (SRA2) nur mit Plattform-Logs, sonst „normal“ (S. 8, 12) [E]; IoTBystander: zwei Kanäle (Audio/WLAN), aber „absence of a certain event e in one channel cannot deny the presence of it in another“, Fehlen wird per Präzision aufgelöst, nicht als Inkonsistenz (S. 15) [A]; SeIoT: zwei Positionen nur zur Abdeckung (S. 9) [E]; Sadikin: Monitor prüft Diagnosen, aktiv, privilegiert, ohne Evaluation (S. 17) [A]; Lourme: Frames „captured by one to four demodulating probes“, aber „no tool to regroup the 4 frames“ (S. 2, 4) [E/A]; BehavIoT: Funk-Integration Future Work (S. 13) [A]; Pegoraro/van der Aa: Referenz ist stets ein Prozessmodell, keine zweite Beobachtung (Pegoraro S. 25; van der Aa S. 5) [A]. | FF2 (Kern) | mittel-hoch (Neuheit eng: passiv, schlüssellos, ebenenübergreifend, ereignisweise, evaluiert; gilt in der Sammlung) |
| **G8** | **Beobachtungsqualität als Entscheidungszustand** („nicht entscheidbar“) im Strom, hergeleitet aus der Beobachtung selbst, mit Wirkung auf Fehlalarme je Zeit gegen die Baseline „fehlend = Alarm“. Teilaspekte: (a) Baseline „fehlend = Alarm“ ist IDS-Standard; (b) Konzept dritter Ausgang Kat. 1; (c) Beobachtungslücke „geschehen, nicht aufgezeichnet“ als Unsicherheitstyp; (d) Herleitung der Unsicherheit aus Counter-/Link-Indizien; (e) Strombetrieb; (f) FP je Zeit. | empirisch (a, d, e, f); Wissenslücke mit Restsuche (c) | (a) Jiang: „When the device is offline, there would be no record“ = Anomalie (S. 4) [A]; Sadikin: „detected through the absence of diagnostics messages“ (S. 16) [A]; Lara: fehlende Daten „rational sign of anomaly“, „a device failure may be interpreted as an attack“ (S. 12, 17) [E/A]; HAWatcher: fehlendes Ereignis nach 60 s = Alarm (S. 9), Verzögerungen als True Positives gezählt (S. 13) [E]; CP-IoT: fehlende Beobachtung → „normal“ (S. 12) [E]; BehavIoT: Ausbleiben markiert, Ursache nicht bestimmt (S. 11) [E]; IoTGaze: „device failure or app misbehavior“ nicht getrennt (S. 6) [A]; Lourme: Bad-FCS/ACK/Ausreißer werden verworfen (S. 5) [E]. (b) van der Aa S. 6, 11; Pegoraro S. 25 [E]. (c) Pegoraro Tab. 4 kennt nur „recorded, may not have taken place“ (S. 9); Verzögerung als Ursache (S. 4) [A]; van der Aa: „each event … is always mapped“ (S. 5) [A]. (d) Pegoraro: Unsicherheit aus „domain knowledge provided by a process expert“ (S. 5) [A]. (e) Pegoraro: „do not support event data in streams“ (S. 46–47) [A]. (f) kein Paper misst FP je Zeit für einen dritten Ausgang. | FF2 (Entscheidungsmodell) | hoch für „Konzept bekannt“ (b); mittel für den empirischen Rest (a, d, e, f); (c) offen, Restsuche nötig |
| **G9** | **Quantifizierte Fehlerfortpflanzung** von der Ereignisrekonstruktion (Classifier) in die Konsistenzentscheidung, mit Oracle-Ereignissen als Baseline auf identischen Fällen und Zerlegung der Fehler nach Ursache. | empirisch (Evaluationsbedingung) | Khan: Fortpflanzung Parser → Detektor empirisch, „no strong correlation“ (S. 18), aber Oracle nur zur Parser-Genauigkeit, kein Detektorlauf auf Oracle-Templates, nur Gruppierungsfehler (S. 7, 9–10) [E]; van der Aa: „if the selected mapping is incorrect, conformance-checking results … will be incorrect as well“ (S. 2), Korrektheit nie gegen Ground Truth geprüft (S. 10–11) [A]; HoMonit: „may result in a false alarm“ qualitativ (S. 11) [A]; IoTGaze: „limited by the success rate of event detection“ (S. 8) [A]; ChatterHub: lock-locked F1 0,09–0,22 (Tab. 5 S. 10), nicht in eine Detektion durchgerechnet [E]; IoTBystander: Gosund on/off nicht trennbar (S. 18), Wirkung auf Anomalieerkennung nicht gemessen [E]; SeIoT: seltene Aktionen → Fehlalarme, nicht je Zeit (S. 13) [A]. | FF2 (Aspekt b) | mittel (Prinzip Kat. 1; Oracle-Baseline und reale Fehlerverteilung offen) |
| **G10** | **Beobachtbarkeit definierter Störungen je Position** und Abgrenzung legitimer Verlust gegen Eingriff am selben Beobachter (Counter-/Sequenzlücke vs. Sniffer-Verlust vs. Funkstörung). | empirisch (beschreibend) | Boranbay: Jamming nur als Lücke in der Sensor-Ereignishistorie gemessen (15:32–16:01, S. 5), kein Sniffer während der Störung [E]; Dash: Wi-Fi-Überlappung PDR ≥ 90 %, Disassoziation, Messung auf Anwendungsebene ohne Sniffer (S. 9) [E]; HAWatcher: Jamming „easily detected due to session timeout or missing sequence numbers“ ohne Nachweis (S. 5) [A]; Sadikin: FC-Monotonie gegen Replay, FC-Lücken durch Verlust nicht betrachtet (S. 10) [E, qualitativ]; Lourme: RSSI-Volatilität 11 FP bei 127 TN (S. 7–8), Erfassung je Sonde 1–4 (S. 2) [E]; ChatterHub: selektives Dropping ohne Wirkung auf Hub-Status (S. 12) [E]; CP-IoT: „device failures, network delays“ als SRA-Ursachen (S. 3) [A]; Majib: Lücken per Forward-Fill geglättet (S. 13) [E]. | FF2 (Störklassen) | hoch (gut belegt, dass die Trennung fehlt) |
| G11 (schwach) | Vergleich einfacher gegen **zeitbewusster Konsistenzregeln** auf denselben Daten | empirisch, schwach | Jiang: Intervalle genutzt, Anomalien synthetisch (×50), keine Baseline (S. 6) [E]; HAWatcher: festes 60-s-Fenster (S. 9) [A]; IoTBystander: ereignisspezifische Toleranz MATD, Werte nicht berichtet (S. 14) [A]; CP-IoT: T1 1–2 s, Latenz 4–13 s plattformabhängig (S. 11–12) [E]; Pegoraro: Teilordnung über Zeitintervalle (S. 23) [A]. Kein Variantenvergleich auf einem Datensatz. | FF2 (optional) | niedrig-mittel |

## 3. Belegkommentare im LaTeX-Format (für Schritte 3 und 4)

Bibkeys mit „(neu)“ existieren noch nicht in `thesis.bib` und werden in Schritt 6 angelegt. Zitate ≤ 15 Wörter, englisch, wörtlich.

```latex
% --- G1 Richtung / Zustand ---
% Beleg: ZLeaks, Abschn. 4.4 / PDF S. 12: "distinct events like color change ... are easy to infer than binary events" – Richtung binärer Ereignisse bleibt offen (ET = 1,5).
% Beleg: ZLeaks, Tab. 6 / PDF S. 14: "* implies that the command is identified, but not the state" – auch 91,2 % messen Kommandotyp, nicht Zustand.
% Beleg: ZPA, Abschn. 7.2 / PDF S. 10: "The specific statuses of class II devices cannot be recognized" – Türkontakt-Richtung als nicht bestimmbar eingestuft, Klartextbegründung, nicht getestet.
% Beleg: IoTAthenaUnveilingIoTDeviceActivities, Fn. 2 / PDF S. 4: "The locking activity and the unlocking activity exhibit the same packet sequences" – Richtung auch mit vollem Timing nicht trennbar.
% Beleg: PacketLevelSignatures, Abschn. V-A / PDF S. 10: "differentiate ON from OFF except for the WeMo, WeMo Insight, TP-Link plugs" – Richtung nicht generell trennbar.
% Beleg: HoMonit, Abschn. 6.2.3 / PDF S. 9: "we use one bit to trace the current state of each device" – Zustandsbit umgesetzt; Initialisierung/Resynchronisation nicht beschrieben.
% Beleg: IoTGaze, Abschn. VI / PDF S. 6: "implies that we can use one variable to record the device's status" – Zustandsvariable nur als Vorschlag.
% Beleg: Chen2024NonIP, Tab. 1 / PDF S. 14: Label "Open&Close" – Richtungsunterscheidung nicht Gegenstand.

% --- G2 Fehlalarme je Zeit, Latenz ---
% Beleg: ZLeaks, Abschn. 4.3 / PDF S. 11: "there are no False Positives (FP) or True Negative (TN) outcomes" – keine Negativkontrolle.
% Beleg: PacketLevelSignatures, Abschn. V-B / PDF S. 11: "False Positive Rate (FPR) of 0.25 ... per 100 events" – Fehlalarmmaß je Ereignis, nicht je Zeit.
% Beleg: DetectingSmartHomeDeviceActivities, Abschn. IV-C-1 / PDF S. 9: "a true negative is not possible here because there will be nothing to detect" – FP nur je Paketzahl.
% Beleg: PeekaBoo, Abschn. 4.1 / PDF S. 4: "We captured all the network traffic from a device and performed the analysis offline." – keine kontinuierliche Erkennung.
% Beleg: HoMonit, Abschn. 1 / PDF S. 2: "the false positive rate is low ... an average F1 score of 0.98" – FP-Rate über Inferenz-F1 begründet; TNR je Testfall (Tab. 4).
% Beleg: AnalyzeZigbeeTraffic, Abschn. VI-A / PDF S. 7: "RFD devices ... can produce windows containing insufficient packets" – Einzelframe-Ereignisse fallen aus Fensterstatistiken.

% --- G3 Fehlerquellen trennen ---
% Beleg: HoMonit, Abschn. 7.1.2 / PDF S. 11: "the packet loss, unrelated wireless traffic, or traffic jam splitting a burst" – Fehlerursachen nur qualitativ.
% Beleg: IoTGaze, Abschn. VII-A / PDF S. 7: "The detection failure is mainly due to packet loss" – Beobachtungsqualität benannt, nicht gemessen.
% Beleg: TracingSmartHomeDevicesConversations, Abschn. 6.4 / PDF S. 22: "a baseline corresponding to the packets exchanges with the gateway, irrespective of the activity" – Zigbee-Grundlast belegt.
% Beleg: ZLeaks, Abschn. 3.3 / PDF S. 8: "for motion sensors, the same burst pattern repeats after few seconds" – Mehrfachmeldungen als Fehlerquelle.

% --- G4 Pfade derselben Meldekette ---
% Beleg: ChatterHub, Abschn. 7 / PDF S. 13: "We only monitor network traffic between the smart-home hub and the cloud servers." – nur Hub-Uplink.
% Beleg: BehavIoTMeasuringSmartHomeIoT, Abschn. 5.1 / PDF S. 7: "often indistinguishable from background events that share the same TCP connection" – Hub-Ereignisse im IP-Verkehr schwer sichtbar (FNR 71,88 %).
% Beleg: BehavIoTMeasuringSmartHomeIoT, Abschn. 7.3 / PDF S. 13: "These limitations can be mitigated by integrating with event logs" – zweite Quelle nur Future Work.
% Beleg: PacketLevelSignatures, Abschn. III-B / PDF S. 4: "hubs that relay communication to/from Zigbee/Z-Wave devices" – Zigbee nur über Hub-Ethernet beobachtet.
% Beleg: IoTBystander, Abschn. 4 / PDF S. 10: "We hook the access point in the home to obtain all the encrypted packets" – Netzkanal am AP, Funk-PAN nicht beobachtet.
% Beleg: SeIoT, Abschn. VII-A-2 / PDF S. 9: "TCP/IP traffic via port mirroring by the router and BLE traffic via a Bluetooth sniffer" – zwei Positionen nur zur Geräteabdeckung.
% Beleg: TracingSmartHomeDevicesConversations, Abschn. 6 / PDF S. 18: "takes place in the gateway, while no other external ... device is deployed" – keine externe Sniffer-Position.
% Beleg: Majib2023CyberPhysical, Abschn. 6 / PDF S. 14: "only able to capture traffic from internal devices to other networks via Gateway's NAT service" – kein lokaler Pfad.

% --- G7 Konsistenz zweier Netzpositionen ---
% Beleg: HoMonit, Abstract / PDF S. 1: "compares the SmartApps activities inferred from the encrypted traffic with their expected behaviors" – Referenz Spezifikation, nicht zweite Beobachtung.
% Beleg: HoMonit, Abschn. 6.3 / PDF S. 9: "An alarm will be raised once the verification fails." – binärer Ausgang.
% Beleg: IoTGaze, Abschn. VI / PDF S. 5: "If there is no such match, we think there is a potential anomaly in the system." – Referenz NLP-Graph.
% Beleg: CPIoT, Abschn. VI-A4 / PDF S. 8: "SRA2 need to be detected separately since the device state information from the platform logs is required." – Ereignisverlust nur privilegiert erkennbar.
% Beleg: CPIoT, Abschn. VII-C / PDF S. 12: "CP-IoT fails to automatically acquire whether the device state is changed and classify them as normal." – fehlend = normal.
% Beleg: IoTBystander, Abschn. 6.2 / PDF S. 15: "The absence of a certain event e in one channel cannot deny the presence of it in another one" – Fehlen wird nicht als Inkonsistenz gewertet.
% Beleg: Sadikin2020ZigbeeIDS (neu), Abschn. 5.2.1 / PDF S. 17: "The monitor verifies the diagnostics values reported by the suspicious node" – Konsistenz als Konzept, aktiv, unevaluiert.
% Beleg: Lourme2023ZBDS (neu), Abschn. IV.C / PDF S. 4: "To date, there is no tool to regroup the 4 frames of each emission" – Mehrfacherfassung ohne Konsistenzprüfung.

% --- G8 Beobachtungsqualität / fehlend = Alarm ---
% Beleg: Jiang2022TimeIntervals, Abschn. 4 / PDF S. 4: "When the device is offline, there would be no record about this device in the log." – fehlend = Anomalie.
% Beleg: Sadikin2020ZigbeeIDS (neu), Abschn. 5.2 / PDF S. 16: "can be easily detected through the absence of diagnostics messages from that node" – fehlend = kompromittiert.
% Beleg: Lara2023SmartHomeIDS (neu), Abschn. 5.2 / PDF S. 12: "these disturbances are legitimately considered a rational sign of anomaly" – fehlend = Anomalie.
% Beleg: Lara2023SmartHomeIDS (neu), Abschn. 6 / PDF S. 17: "a device failure may be interpreted as an attack" – Trennung Ausfall/Angriff fehlt.
% Beleg: HAWatcher, Abschn. 5.5 / PDF S. 9: "If any event in the list is not received within 60 seconds ... reports an anomaly of a missing event." – festes Fenster, fehlend = Alarm.
% Beleg: HAWatcher, Abschn. 6.4 / PDF S. 13: "categorized as true positives due to Event Losses or Large Delays" – Verzögerung als Anomalie gezählt.
% Beleg: BehavIoTMeasuringSmartHomeIoT, Abschn. 6.2.3 / PDF S. 11: "not designed to determine the actual root causes of such deviations" – Ursache offen.
% Beleg: IoTGaze, Abschn. VI / PDF S. 6: "This anomaly could be caused by device failure or app misbehavior." – nicht getrennt.
% Beleg: VanDerAa2020UncertainMappings (neu), Abschn. 4.2 / PDF S. 6: "traces are either conforming, non-conforming, or potentially conforming" – dritter Ausgang formal definiert.
% Beleg: Pegoraro2021UncertainConformance (neu), Abstract / PDF S. 1: "upper and lower bounds for conformance can be obtained by aligning an uncertain trace" – Schranken statt Binärentscheid.
% Beleg: Pegoraro2021UncertainConformance (neu), Abschn. 2 / PDF S. 9: "Indeterminate event: the event may have not taken place even though it was recorded" – Taxonomie ohne Beobachtungslücke.
% Beleg: Pegoraro2021UncertainConformance (neu), Abschn. 8 / PDF S. 46–47: "they do not support event data in streams" – Strombetrieb offen.
% Beleg: Pegoraro2021UncertainConformance (neu), Abschn. 1 / PDF S. 4: "these indications of imprecision or incorrectness have to be translated into explicit uncertainty" – Unsicherheit aus Domänenwissen, nicht aus Messung.

% --- G9 Fehlerfortpflanzung ---
% Beleg: Khan2024LogParsing (neu), Abschn. 5.1 / PDF S. 18: "there is no strong correlation between log parsing accuracy and anomaly detection accuracy" – Vorstufen-Genauigkeit kein Prädiktor.
% Beleg: Khan2024LogParsing (neu), Abschn. 5.2.1 / PDF S. 18: "the anomaly detection accuracy decreases up to 90 percentage points" – Verlust der Unterscheidbarkeit kippt die Detektion.
% Beleg: VanDerAa2020UncertainMappings (neu), Abschn. 1 / PDF S. 2: "if the selected mapping is incorrect, conformance-checking results based on this mapping will be incorrect as well" – Fortpflanzung benannt.
% Beleg: IoTGaze, Abschn. VII-A / PDF S. 8: "precision and recall are just limited by the success rate of event detection." – nur behauptet.
% Beleg: HoMonit, Abschn. 7.2 / PDF S. 11: "accidental signal reception delay ... may result in a false alarm" – qualitativ.

% --- G10 Störungen je Position ---
% Beleg: BoranbayZigbeeJamming (neu), Abschn. 3 / PDF S. 5: "even short-term jamming can cause sensor inactivity despite full device operability" – Lücke an der Meldeebene, kein Sniffer.
% Beleg: Dash2022ZigbeeWiFi (neu), Abschn. 4.2.2 / PDF S. 9: "at 3 meters, the PDR was close to or more than 90%" – legitimer Verlust in Angriffsgrößenordnung.
% Beleg: Dash2022ZigbeeWiFi (neu), Abschn. 4.2.2 / PDF S. 9: "sometimes became even disassociated due to heavy Wi-Fi interference traffic" – Verbindungsverlust ohne Angriff.
% Beleg: HAWatcher, Abschn. 3.3 / PDF S. 5: "Jamming ... can be easily detected due to session timeout or missing sequence numbers" – unbelegte Annahme.
% Beleg: Sadikin2020ZigbeeIDS (neu), Abschn. 4.2.1 / PDF S. 10: "If the frame counter value is the same or lower then an adversary may be replaying the packet." – FC-Monotonie; Lücken durch Verlust nicht betrachtet.
% Beleg: Lourme2023ZBDS (neu), Abschn. VIII / PDF S. 8: "differentiating RSSI variations due to attacks and those due to the 'natural' RSSI volatility" – Umweltvariation als Fehlalarmquelle.
% Beleg: ChatterHub, Abschn. 5 / PDF S. 12: "dropping selective packets did not affect the status of other devices connected to the hub or the hub's status" – Liveness allein erkennt Unterdrückung nicht.
```

## 4. Abgleich mit der Synthese v3 (17.10.2026)

| Synthese v3 | Ergebnis der Gegenprüfung | Status |
|---|---|---|
| L1.1 Zustandsrichtung | bestätigt; präzisiert: HoMonit hat das Zustandsbit **umgesetzt** (S. 9), IoTGaze nur **vorgeschlagen** (S. 6); ZPA begründet Klasse II per Klartext, testet nicht; Initialisierung/Resynchronisation des Trackers beschreibt kein Paper | **bestätigt (G1)**, Formulierung geschärft |
| L1.2 Stream-Erkennung FP/h | bestätigt mit wörtlichen Belegen (ZLeaks „no FP/TN“, Ahsan „true negative is not possible“, Peek-a-Boo offline) | **bestätigt (G2)** |
| L1.1/L1.2-Anteil „Fehlerursachen trennen“ | in v3 implizit; hier als eigene methodische Lücke geführt, weil sie das Evaluationsdesign (Oracle-Fenster vs. Strom) begründet | **neu abgegrenzt (G3)** |
| L1.3 Positionsabhängigkeit, Fusion | bestätigt; verstärkt durch IoTBystander (nur zwei Ereignistypen in beiden Kanälen, Tab. 8) und SeIoT (Positionen nur zur Abdeckung); GHOST und Majib ohne Funkposition | **bestätigt (G4)** |
| L1.4 Regel vs. ML | als eigene Lücke **verworfen**, als Untersuchungsaspekt beibehalten (entspricht der FF1-Festlegung vom 17.10.) | verworfen (G5 Aspekt) |
| L1.5 Robustheit | bestätigt als bekannte Grenze (Boiano cross-topology; PINGPONG/Ahsan Signaturdrift); keine FF | bestätigt (G6 Grenze) |
| L2.1 Konsistenz zweier Positionen | bestätigt, eng; **neuer nächster Nachbar:** Lourme (Mehrfacherfassung 1–4 Sonden, „no tool to regroup“) und IoTBystander (Fehlen wird per Präzision aufgelöst) | **bestätigt (G7)**, Nachbarn ergänzt |
| L2.2 Beobachtungsqualität (Rest) | bestätigt; ergänzt um CP-IoT „fehlend = normal“ und HAWatcher „Verzögerung = True Positive“; Konzeptteil Kat. 1 unverändert | **bestätigt (G8)** |
| L2.3 Fehlerfortpflanzung (Rest) | bestätigt; verstärkt: Khan nutzt Oracle nur für Parser-Genauigkeit, kein Detektorlauf auf Oracle-Templates (S. 7, 9–10) | **bestätigt (G9)** |
| L2.4 einfache vs. zeitbewusste Regeln | unverändert schwach; IoTBystander MATD und CP-IoT T1 als Varianten ergänzt | bestätigt, schwach (G11) |
| L2.5/L2.6 Störungen, Counter-Lücke | zusammengeführt; Boranbay misst Jamming **nicht** am Sniffer, Dash **nicht** mit Sniffer; HAWatcher-Behauptung unbelegt | **bestätigt (G10)** |
| Kat.-1-Liste | vollständig bestätigt; ergänzt: Event Interception demonstriert (ChatterHub S. 12) | bestätigt |

Keine Lücke der Synthese v3 musste wegen eines Gegenbelegs gestrichen werden. Keine grundsätzlich neue Lücke; neu sind Abgrenzung (G3) und zwei Nachbarn (Lourme, IoTBystander) für G7/G8.

## 5. Offene Punkte vor Schritt 2

1. **Restsuche G8c** („Ereignis geschehen, aber nicht aufgezeichnet“ als Unsicherheitstyp): Suchbegriffe „missing events uncertain event data“, „online conformance checking uncertain“. Ohne Treffer bleibt G8c als Wissenslücke mit Vorbehalt; mit Treffer wird sie zu Kat. 1 und die Thesis zitiert.
2. **Restsuche G7 außerhalb der Sammlung**: „multi-vantage consistency IoT encrypted“, „cross-layer event correlation Zigbee hub traffic“. Zweck: Abdeckungsvorbehalt verkleinern, nicht die Lücke beweisen.
3. **Konfundierung in G1**: Erschütterungszustand und Haltezeit sind im eigenen Entwicklungssatz gekoppelt; die Lücke ist literaturseitig sauber, die Beantwortbarkeit ist eine Frage des Versuchsdesigns (Schritt 2, FINER „feasible“).
4. **Suchstrategie**: Falls Selina Suchprotokolle hat, kommen sie als Methodenabsatz in Kapitel 3; sonst bleibt die Kennzeichnung „konzeptzentriert, nicht systematisch“.
