# Literatur-Synthese und Ableitung der Forschungsfragen (Version 3, 17.10.2026)

**Änderung gegenüber Version 2.** Drei methodische Grundlagenarbeiten im Volltext
geprüft: van der Aa, Leopold, Reijers 2020 (IEEE TKDE, Konformitätsprüfung unter
unsicherer Ereignis-zu-Aktivität-Zuordnung), Pegoraro, Uysal, van der Aalst 2021
(Information Systems, Konformitätsprüfung über unsicheren Ereignisdaten), Khan, Shin,
Bianculli, Briand 2024 (Empirical Software Engineering, Einfluss des Log-Parsing auf
Anomalieerkennung). Ziel war die aktive Widerlegung der Lücken L2.2 und L2.3.
**Ergebnis: beide Lücken sind als konzeptionelle Neuheit widerlegt und auf einen
empirischen Rest eingeschränkt.** Geändert sind Abschnitte 5 bis 11, neu ist Abschnitt
6.1 (abschließende Abgrenzung); Abschnitte 1 bis 4 sind unverändert aus v1/v2
übernommen. Änderungen dieser Version sind als **[v3]** markiert, die der Version 2
weiterhin als **[v2]**.

**Grundlage.** 34 Originalarbeiten im Volltext (pdftotext, bei unklaren Tabellen
Sichtprüfung der PDF-Seiten). Excel-Übersicht als Arbeitsnotiz; Implementierung
über `FF1_TECHNISCHE_BESTANDSAUFNAHME.md` und die Prüfungen der Vortage.
Seitenangaben sind PDF-Seiten (bei van der Aa ist S. 1 das Deckblatt der TU/e,
der Artikel beginnt auf S. 2).

**Ausgaben.**
- Excel v3: `related-work/related_work_literaturuebersicht_IDS_classifier_geprueft_v3_2026-10-17.xlsx`
  (v1, v2 und das Original vom 16.10. bleiben unverändert). Neu: `Literaturübersicht`
  Zeilen 33–35 (Khan, Pegoraro, van der Aa, gekennzeichnet als methodische
  Grundlagenliteratur), VGL-Ergänzungen in I1, I3, I6, I7, I8, V1 mit vier als
  KORREKTUR markierten Reichweiten-Einschränkungen früherer Aussagen, zwei
  Querverweise in `ids-detail` (HoMonit FF2.2, IoTGaze FF2.3), 34 Protokolleinträge
  (Nr 198–231). Keine neuen Zeilen in `ids-detail` oder `IDS paper-FF`: deren Spalten
  (Angreiferposition, Traffic, Testbed, Angriffe) passen fachlich nicht.
- Dieser Bericht.

**Kennzeichnung.** [A] Autorenaussage, [E] experimentell gezeigt, [X] Excel,
[eA] eigene Ableitung. Kategorien: **Kat. 1** bereits erforscht, **Kat. 2**
belastbar offen (innerhalb der Sammlung), **Kat. 3** plausibel offen, Literatur
fehlt, **Kat. 4** nur testbedspezifisch.

**Vorab: Bewertung der drei Methodikarbeiten [v3, eA].**

| Paper | Was es ist | Unsicherheitsquelle | Evaluierte Ergebnisse | Methodische Konzepte | Evidenz |
|---|---|---|---|---|---|
| van der Aa 2020 | Konformitätsprüfung Trace gegen Prozessmodell ohne Festlegung auf eine Zuordnung | Interpretation vollständig beobachteter Ereignisse (Mapping-Vorstufe) | 598 reale + 650 synthetische Modelle, generierte Logs, Rauschen 0–100 %: Anteil deterministisch entscheidbar 100 % vs. 71 % (0 % Rauschen), 83 % vs. 55 % (30 %), ~30 % vs. 21 % (hoch); Rechenzeit −70 % (S. 10–12) | drei Ausgänge conforming / non-conforming / potentially conforming mit Wahrscheinlichkeit (S. 6); Diagnose je Prozessfragment (S. 7) | mittel-hoch: große Modellsammlung, aber Logs synthetisch (S. 12–13), nur korrekt, wenn die wahre Zuordnung im Kandidatensatz liegt (S. 12) |
| Pegoraro 2021 | Konformitätsprüfung Trace gegen Petri-Netz mit explizit unsicheren Ereignisdaten | Aufzeichnung: Zeitintervall, Aktivitätsmenge, indeterminates Ereignis (aufgezeichnet, evtl. nicht geschehen) (S. 7–9) | synthetisch (10 Transitionen, 100 Traces, 30 % Abweichung, Unsicherheit ≤ 16 %): Schranken divergieren, indeterminate Ereignisse senken die untere Schranke um bis zu 30,6 % (S. 33); Behavior Net ~3 Größenordnungen schneller (S. 35–36); ICU-Realdaten: Best Case 0, Worst Case 2 bzw. 6 (S. 40–41) | obere/untere Schranke statt Ja/Nein (Def. 31, S. 25); Taxonomie stark/schwach (S. 7–9); Ursachen Sensorempfindlichkeit, verzögerte Aufzeichnung (S. 4); Theoreme 1–3 | mittel: Formalismus bewiesen, Synthetik klein, Realdaten zwei Beispieltraces ohne Fehlalarmbewertung; Batch (S. 46–47) |
| Khan 2024 | empirische Studie Vorstufe (Log-Parser) → Anomaliedetektor | Fehler der Vorstufe (Template-Gruppierung) | 13 Parser × 7 Detektoren × HDFS/Hadoop, Oracle-Templates aus Quellcode (S. 7–10): keine starke Korrelation Parser-Genauigkeit ↔ F1, alle \|ρ\| < 0,7 (Tab. 3, S. 17); Verlust der Unterscheidbarkeit senkt F1 um 0 bis 0,9, Wilcoxon p < 0,005 (S. 18–21) | „Distinguishability“ der Vorstufe als entscheidende Eigenschaft statt Genauigkeit (S. 5, 25); Distinguishability-Score (S. 13–14) | mittel-hoch: große Kombination, aber Hadoop-Testmenge 11 Logs (S. 18), OpenStack ohne Ergebnis (S. 14), Indistinguishability künstlich erzeugt (S. 24–25), kein Oracle-Detektorlauf |

Festgestellte Inkonsistenzen: Khan „224 tuples“ (S. 10) vs. „160 pairs“ (S. 26);
Pegoraro bezeichnet das ICU-Log als „[E]S-type“, beschreibt aber
Zeitstempel-Unsicherheit (S. 38); van der Aa Skips N = 139 (Tab. 2) vs. 130 (Tab. 3).

---

## 1. Stand der Forschung – Teil 1 (Event-Classifier)

(unverändert gegenüber Version 1)

**1.1 Ereignisinferenz aus verschlüsselten IP-Metadaten** [E]: App-ausgelöste
Ereignisse einzeln betätigter Geräte sind aus Paketlänge und Richtung mit hohem
Recall erkennbar: PINGPONG Recall ≈ 97 % bei ≈ 1 FP je 40 Mio. Paketen
(S. 10–11), IoTAthena ≈ 99 % in CV (S. 10–11), Ahsan Recall 98,5 % bei mehr FP
(S. 9–10), Yang ≈ 99 % je Gerät (S. 6). WAN- und WLAN-Position liefern gleiche
Güte (PINGPONG S. 10; Yang Tab. 2). Signaturen driften mit Firmware und
Credentials (PINGPONG S. 14–15). Sensormeldungen hinter einem Zigbee-Hub sind im
Cloud-Verkehr schwach sichtbar: ChatterHub contact-open F1 ≤ 0,47, motion-active
≤ 0,15 (S. 10); BehavIoT SmartThings-Hub FNR 71,9 % (S. 7).

**1.2 Ereignisinferenz aus Zigbee-Funk ohne Schlüssel** [E]: Ereignisart und
Kommandoklasse sind erkennbar (ZLeaks Score 83,6 %, 91,2 % auf Fremdmitschnitt,
S. 13–14; IoTGaze RF 98,46 %, S. 7; HoMonit F1 0,96–0,98, S. 10; ZPA Typ 93 %,
Zustand ≈ 99 % orakel-segmentiert, S. 12–14; Chen 85–91 %, S. 16). Die
Zustandsrichtung ist in mehreren Arbeiten nicht trennbar: ZLeaks ET = 1,5
(Tab. 3/4), ZPA Klasse II (S. 10, begründet, nicht gemessen), IoTAthena
„(un)locking“ (Fn. 2, S. 4), ChatterHub lock-locked F1 ≤ 0,22. Geräteklasse und
Einzelgerät sind aus Leerlauf- und Periodikmerkmalen erkennbar (Babun ≈ 91 %;
Boiano 0,95 in-Topologie, 0,74 über Topologien; ZLeaks TPR 0,998).

**1.3 Kontinuierliche Erkennung.** Signaturbasierte Erkennung in ungeschnittenen
IP-Traces mit großen Negativkontrollen ist etabliert (PINGPONG, Ahsan, IoTAthena,
Yang), stets offline, ohne Latenzmessung, Überlappung ausgeschlossen. Auf
Zigbee-Funk gibt es Burst-/Fenster-Segmentierung (HoMonit 1 s, IoTGaze 2,1 s,
ZLeaks Burst-Filter), aber keine Fehlalarmrate je Zeit; ZPA und Chen
klassifizieren vorsegmentiert.

**1.4 Betriebsbedingungen.** Hintergrundverkehr ist charakterisiert (BehavIoT,
Mainuddin) und erhöht FP bei toleranten Signaturen (IoTAthena S. 10).
Auslöseweg ändert Device-Cloud-Signaturen wenig (PINGPONG S. 11–12).
Systemzustände werden in keiner Arbeit als Faktor variiert.

**1.5 Robustheit und Evaluation.** Nur PINGPONG (5 Transfergeräte) und Boiano
(Topologie-Holdout) testen jenseits der Trainingsinstallation. Verbreitet: zufällige
CV auf Fensterebene, Parameterwahl auf Testdaten (IoTAthena, Yang),
Feature-Selektion vor dem Split (Peek-a-Boo), übernommene Baselines, Gerät = Klasse.

**1.6 Regel vs. ML.** Beide Familien existieren; fairer Vergleich auf demselben
Zigbee-Datensatz fehlt.

**1.7 Datensätze.** Zigbee-Datensätze mit Gerätelabels existieren (ZIOTP2025,
CICIoT2022, ZLeak, ZBDS2023, ZigBeeNet); Ereignislabels je Instanz selten; kein
Datensatz enthält Funk, Cloud-TLS und lokales TLS desselben Controllers mit
Ereignisreferenz. **[v2]** ZBDS2023 (Lourme) ist im Volltext geprüft: vier
NTP-synchrone Sonden mit RSSI, 50 reale Angriffe, aber keine Ereignislabels und
Schlüssel aus dem Datensatz ableitbar (S. 4); als externe Negativkontrolle für
Sniffer-Verlust nutzbar, nicht als Ereignisreferenz.

---

## 2. Mögliche Forschungslücken – Teil 1

(unverändert gegenüber Version 1)

| Nr | Lücke | Belege dafür | Gegenprüfung / dagegen | Kategorie | Sicherheit |
|---|---|---|---|---|---|
| L1.1 | Zustandsrichtung und zustandsabhängige Trennbarkeit von Kontaktereignissen aus Zigbee-Metadaten | ZLeaks Tab. 3/4; ZPA S. 10; IoTAthena Fn. 2; ChatterHub Tab. 5 | Richtungsproblem bekannt (Kat. 1); Quantifizierung unter Bedingungen fehlt; IAS-Zone-Literatur fehlt | Kat. 2 / Kat. 3 / Kat. 4 | mittel |
| L1.2 | Stream-Erkennung auf Zigbee mit FP/h, Latenz, Regel vs. ML | IP-Arbeiten berichten FP; Zigbee nur je Testfall | Stream-Prinzip Kat. 1 (IP) | Kat. 2 (moderat) | mittel-hoch |
| L1.3 | Positionsabhängige Erkennbarkeit derselben Sensorereignisse, Fusion | PINGPONG, Yang (WAN/WLAN); BehavIoT S. 7, 13 | Mehrkanal Kat. 1; lokale API Kat. 4 | Kat. 2 | mittel |
| L1.4 | Regel vs. ML auf demselben Zigbee-Strom | kein fairer Vergleich | HAWatcher auf Logs | Kat. 2 (moderat) | mittel |
| L1.5 | Robustheit gegen Betriebsbedingungen | keine Variation als Faktor | Übertragbarkeit nicht beantwortbar | Kat. 2 (eingeschränkt) | mittel |
| – | Geräteerkennung; „erstmals Ereignisse aus Zigbee“ | – | ausreichend untersucht bzw. widerlegt | Kat. 1 | hoch |

---

## 3. Ideale Forschungsfragen und Experimente für einen Neustart (Teil 1)

(unverändert gegenüber Version 1)

**FF1.** *Unter welchen Bedingungen und mit welcher Zuverlässigkeit lassen sich
Sensorereignisse eines geschlossenen Zigbee-Smart-Home-Systems aus Metadaten des
verschlüsselten Funk- und IP-Verkehrs erkennen, und wie unterscheiden sich Funk-,
Cloud- und lokaler Pfad darin?*

- **FF1.1 (Trennbarkeit und Zustand, L1.1):** Ereignisart und Zustandsrichtung aus
  Zigbee-Metadaten, abhängig vom Sensorzustand und zeitlichen Kontext; faktorieller
  Plan Ereignis × Zustand × Haltezeit; Baselines ZLeaks-Regel, HoMonit-Fingerprint,
  Fenster-ML; Referenz entschlüsselte Zone-Bits; keine Aussagen über andere Geräte.
- **FF1.2 (Stream-Erkennung, L1.2/L1.4):** Kandidatengenerator ohne Referenz,
  Candidate Recall, Regel vs. ML je Kandidat, FP/h auf langen Normalaufnahmen,
  Latenz; Oracle-Fenster als Obergrenze.
- **FF1.3 (Position und Fusion, L1.3):** gleichzeitige Mitschnitte, Erkenner je
  Position, Fusion, Faktoren App/Client; PINGPONG-artige Signaturen auf dem
  Cloud-Pfad als Baseline.

Priorität FF1.2 > FF1.1 > FF1.3.

---

## 4. Abgleich mit der vorhandenen Implementierung (Teil 1)

(unverändert gegenüber Version 1)

| FF | Bereits untersucht | Nicht/teilweise beantwortet | Einschätzung |
|---|---|---|---|
| FF1.1 | 4 Klassen aus 13 Zigbee-Merkmalen; Macro-F1 0,866/0,833; Schließen-Recall 0,63; Mechanismus zweiter 52-B-Frame ↔ Vibrationszustand belegt; COMBI CLOSE 0/4, Live 0/8 | keine zustandsstratifizierte Auswertung; Zustand mit Haltezeiten konfundiert; Design-Leakage (Audit 5.2) | zulässige Präzisierung; Stratifikation der OOF-Vorhersagen (gering), Zusatzlauf (mittel) |
| FF1.2 | Problem A vs. B; D7 0,690 vs. LR 0,866; Problem B 0,807; 11 FP/Tag (2-h-Bericht); Latenz 4,6 s; Replay 0 Abweichungen | Problem-A-idle trivial trennbar; Candidate Recall definitorisch; FP nur aus zwei Langzeit-Baselines; Literatur-Baselines fehlen | passt; Literatur-Baseline (mittel), 12-h-Leerlauf (mittel), idle-Konstruktion offenlegen (gering) |
| FF1.3 | A1/A2/A3, Fusionen; A3 0,975; A1+A3 0,987/0,953; A2 0,21–0,45; GEN A3 9/10 | A2 ohne Literatur-Baseline; Konfiguration ↔ Monat konfundiert; kein LOCO | passt; PINGPONG-Signaturen auf 443, LOCO (mittel) |
| L1.5 | Drift-Sensitivität, Seeds, Live technisch | Generalisierung nur B, n = 10/11; GEN im Archiv vorbenutzt | Grenzen-Kapitel, keine FF |

---

## 5. Stand der Forschung – Teil 2 (IDS)

- **Konsistenz gegen Erwartung** [E]: HoMonit (Funk gegen App-DFA, TPR 0,98–0,99,
  TNR 0,92–0,95), IoTGaze (Graph gegen NLP-Kontext, P/R 94–99 %), CP-IoT
  (Regelausführung, Accuracy 0,95–1,0; Ereignisverlust nur mit Log), HAWatcher
  (Korrelationen auf Klartext, 0,6–1,9 FP/Tag). **[v2]** Sadikin schlägt Konsistenz
  zwischen zwei Datenquellen als Alarmkriterium vor (S. 15–17) [A]: privilegiert,
  aggregiert, nicht evaluiert. Lara verknüpft Netz- und Applikationssicht nur über
  Alarm-Korrelation (S. 6, 15). **[v3]** Außerhalb der Smart-Home-Literatur ist
  Konsistenzprüfung gegen ein normatives Modell unter *unsicheren* Daten
  formalisiert und evaluiert (van der Aa S. 5–7; Pegoraro S. 25–30); die Referenz
  bleibt dort das Modell, nicht eine zweite Beobachtung.
- **Mehrkanal** [E]: IoTBystander (Audio + Netz), CP-IoT (Funk-Hops), SeIoT (BLE +
  IP ohne Abgleich). **[v2]** Lourme: vier passive Sonden derselben Ebene,
  NTP-synchron, ohne Zusammenführung (S. 2, 4). Ebenenübergreifend (Funk ↔
  Meldeebene) weiterhin nirgends.
- **Zeit** [E]: feste Fenster (HAWatcher 60 s), gelernte Verteilungen
  (IoTBystander MATD, IoTGaze σ<τ), Intervallvektoren (Jiang). **[v2]** Sadikin
  Tagesprofile, Lourme Nachtreferenz, Lara EWMA. **[v3]** Pegoraro behandelt
  Zeitstempel als Intervalle und die Reihenfolge als strikte Teilordnung
  (Behavior Graph, S. 23–26); das Alignment läuft über alle zulässigen Ordnungen
  statt über ein festes Fenster. Das ist eine dritte Zeitvariante neben Fenster und
  gelerntem Abstand.
- **Normalbasis** [E]: BehavIoT, SeIoT, Mainuddin, GHOST, Babun. **[v2]** Lourme
  (9 Tage reale Zigbee-Grundlast), Dash (Co-Channel-Wi-Fi treibt Verlust auf
  90–98 % bei ≤ 3 m, S. 9–10).
- **Störungen** [E]: **[v2]** Funkseitige Angriffe werden real ausgeführt (Sadikin
  S. 6–14, Lourme S. 5–6, Boranbay S. 3–5); Störungen ohne Angreifer erzeugt
  niemand; Lara simuliert Gerätestille synthetisch (AT12, S. 8, 12).
- **Unvollständige Beobachtung** [A/eA]: Smart-Home-IDS nennen Paketverlust als
  Fehlerursache (IoTGaze S. 7, HoMonit S. 11), werten Fehlendes als normal (CP-IoT)
  oder als Anomalie (Jiang; **[v2]** Sadikin S. 16, Lara S. 12). **[v3] Das Bild
  kippt außerhalb der Sammlung:** In der Process-Mining-Literatur ist unvollständige
  oder ungenaue Aufzeichnung als *explizite Unsicherheit* formalisiert (Pegoraro
  S. 4–9: Ursachen „limited sensibility of a sensor“, „overloaded … delaying the
  recording“; Taxonomie Tab. 4), und die Prüfung liefert dann keinen Ja/Nein-Befund,
  sondern eine obere und untere Schranke (Pegoraro Def. 31, S. 25) bzw. drei
  Ausgänge conforming / non-conforming / potentially conforming (van der Aa S. 6).
  Beide Verfahren sind evaluiert (Pegoraro S. 31–41, van der Aa S. 10–12). Zwei
  Grenzen bleiben: Pegoraros Taxonomie kennt „aufgezeichnet, aber evtl. nicht
  geschehen“, nicht „geschehen, aber nicht aufgezeichnet“; fehlende Ereignisse
  werden in der dort zitierten Literatur häufigkeitsbasiert repariert (S. 44),
  nicht als Unsicherheit geführt. Und beide Verfahren arbeiten im Batch; Ströme sind
  bei Pegoraro ausdrücklich Future Work (S. 46–47).
- **Fehlerfortpflanzung** [A/E]: Smart-Home-IDS mit Inferenz-Vorstufe behandeln
  deren Fehler qualitativ (HoMonit S. 11, IoTGaze S. 8, CP-IoT S. 12); BehavIoT
  misst die Vorstufe, propagiert nicht; **[v2]** Lara quantifiziert indirekt (η
  89 % → 99,4 %). **[v3] Außerhalb der Sammlung ist die Fortpflanzung empirisch
  untersucht:** Khan testet 13 Parser als Vorstufe von 7 Detektoren mit
  Oracle-Templates aus dem Quellcode (S. 7–10) und findet keine starke Korrelation
  zwischen Vorstufen-Genauigkeit und Detektions-F1 (Tab. 3, S. 17: alle |ρ| < 0,7;
  Beispiele S. 17: gleiche Genauigkeit, F1 0,73 vs. 0,10; GA 0,12 vs. 0,77, gleiches
  F1 0,98). Entscheidend ist, ob die Vorstufe die Unterscheidung normal/anomal
  erhält („distinguishability“, Shin et al. 2021): ihr Verlust senkt F1 um bis zu
  0,9 (Tab. 4–7, S. 18–22; Wilcoxon p < 0,005, S. 20). Le & Zhang 2022 und Fu 2023
  haben dieselbe Frage mit kleinerem Umfang gestellt (zitiert S. 6, 26).
  Konzeptionell formalisieren van der Aa (Kandidatenmenge der Vorstufe mit
  Wahrscheinlichkeit, S. 5–6) und Pegoraro (Aktivitätsmenge [A]S/[A]W aus
  „ambiguity … data needs to be interpreted“, S. 4, 7–8), dass die Ausgabe einer
  Vorstufe nicht als korrekt vorausgesetzt wird. Was auch dort fehlt: ein
  Detektorlauf auf Oracle-Eingaben als Baseline (Khan nutzt das Oracle nur zur
  Messung der Parser-Genauigkeit, S. 9–10, Tab. 8) und eine Zerlegung der
  Detektorfehler je Entscheidung nach Ursache.
- **Metriken [v3]:** Übernehmbar sind der Anteil deterministisch entscheidbarer
  Fälle (van der Aa S. 10–11), der Schrankenabstand Best/Worst Case (Pegoraro
  S. 33), der Distinguishability-Score als Jaccard-Distanz der Vorstufen-Ausgaben
  normal/anomal (Khan S. 13–14) und gepaarte Wilcoxon-Tests zwischen Varianten
  (Khan S. 20).
- **Bedrohungsmodelle**: App-/Cloud-/IP-Angreifer gut definiert; **[v2]** funknahe
  Angreifer mit realer Ausführung vorhanden (Sadikin, Lourme, Boranbay). Für ein
  Metadaten-IDS ohne eigene Angriffswerkzeuge bleibt es beim Störungsmodell.
- **Datensätze** **[v2]**: ZBDS2023 als erster öffentlicher Mehrsonden-Datensatz mit
  realen Angriffen; keine Meldeebene, keine Ereignislabels, Schlüssel ableitbar.

---

## 6. Mögliche Forschungslücken – Teil 2

**[v3]** Stand nach 20 IDS-/Methodikarbeiten: L2.1 und L2.5 eingeschränkt (v2),
L2.2 und L2.3 **als konzeptionelle Lücken widerlegt und auf einen empirischen Rest
eingeschränkt** (v3), L2.4 und L2.6 unverändert.

| Nr | Lücke | Belege dafür | Gegenprüfung / dagegen | Kategorie | Sicherheit |
|---|---|---|---|---|---|
| L2.1 | Konsistenz derselben Meldekette an **zwei schlüssellosen Netzwerkpositionen** (Funkframe ↔ lokale Zustellung), ereignisweise, mit Inkonsistenz als eigenem Ausgang, evaluiert | kein Paper der 17; HoMonit/IoTGaze/CP-IoT gegen Spezifikation; BehavIoT S. 13 Future Work | **[v2] Eingeschränkt durch Sadikin** (S. 15–17: Konzept, privilegiert, unevaluiert). **[v3]** van der Aa und Pegoraro prüfen gegen ein Modell, nicht gegen eine zweite Beobachtung; kein Gegenbeleg. [eA] Die Alignment-Technik (Pegoraro Def. 19–23, S. 15–18) wäre auf Trace-gegen-Trace übertragbar, wenn eine Beobachtung als Event Net der anderen dient; nirgends gezeigt. Neuheit bleibt eng: *passiv, schlüssellos, ebenenübergreifend, ereignisweise, evaluiert*. | Kat. 2 mit Kat.-3-Vorbehalt | mittel-hoch |
| L2.2 | **Beobachtungsqualität als Entscheidungszustand** („nicht beurteilbar“) und ihre Wirkung auf Fehlalarme | IoTGaze S. 7, HoMonit S. 11, CP-IoT S. 12, HAWatcher S. 13, IoTBystander S. 15; [v2] Sadikin S. 16, Lara S. 12, Lourme S. 5, Boranbay S. 5, Dash S. 9–10 | **[v3] Als Konzept widerlegt:** nicht-binärer Prüfausgang unter unsicheren Daten ist formalisiert und evaluiert (van der Aa S. 6, 11: potentially conforming, Anteil deterministisch; Pegoraro S. 25, 33, 40–41: Schranken, auch auf Realdaten). Beobachtungsursachen sind dort benannt (Pegoraro S. 4). **Empirischer Rest** (siehe 6.1): Ströme (Pegoraro S. 46–47 Future Work); Beobachtungslücke „geschehen, nicht aufgezeichnet“ als Unsicherheitstyp (nicht in Tab. 4; S. 41, 44); Herleitung der Unsicherheit aus dem Beobachtungsstrom statt aus Expertenwissen; Wirkung auf FP/h gegen die Baseline „fehlend = Alarm“. | Kat. 1 (Konzept, Verfahren); Kat. 2 (empirischer Rest) | hoch für „Konzept bekannt“; mittel für den Rest |
| L2.3 | **Quantifizierte Fehlerfortpflanzung** Ereignisinferenz → IDS mit Oracle-Vergleich | nur qualitativ in der Sammlung (HoMonit, IoTGaze, CP-IoT); BehavIoT misst Vorstufe; [v2] Lara indirekt | **[v3] Als konzeptionelle Lücke widerlegt:** empirische Fortpflanzungsstudie mit Oracle-Referenz existiert (Khan S. 7–10, 14–21; Le & Zhang 2022, Fu 2023); Prinzip „Vorstufe nicht als korrekt voraussetzen“ ist formalisiert (van der Aa S. 2–3, 5–6; Pegoraro S. 4, 7–8). Synthetische Variation falscher/fehlender/doppelter/verschobener Ereignisse vorhanden (van der Aa S. 10–11; Pegoraro S. 31–33). **Empirischer Rest** (siehe 6.1): Oracle-Pipeline als Baseline auf identischen Testfällen mit Zerlegung je Entscheidung; reale statt gleichverteilt-synthetische Vorstufenfehler; Prüfung von Khans Hypothese an einer Konsistenzprüfung. | Kat. 1 (Konzept, Software-Log-Empirie); Kat. 2 (empirischer Rest) | hoch für „bekannt“; mittel für den Rest |
| L2.4 | Vergleich einfacher vs. zeitbewusster Konsistenzregeln | kein Variantenvergleich | **[v2]** unverändert. **[v3]** Pegoraro liefert mit der Teilordnung eine dritte Variante (S. 23–26); Vergleich der Varianten weiterhin nirgends. | Kat. 1 (Prinzip), Kat. 2 schwach | mittel |
| L2.5 | **Beobachtbarkeit definierter Störungen** je Position, Abgrenzung zu Normalabweichungen | ChatterHub S. 12, CP-IoT S. 12 | **[v2] Eingeschränkt** durch Lara (AT12, S. 12), Boranbay (S. 5), Dash (S. 9–10). **[v3]** Methodikpaper ohne Bezug. | Kat. 2 (begrenzt, beschreibend) | hoch |
| L2.6 | Counter-/Sequenzlücke als **Jamming-/Angriffsindikator vs. Sniffer-Verlust** | HAWatcher S. 5 | **[v2] bestätigt** (Sadikin S. 10; Lourme S. 4; Dash S. 9–10). **[v3]** Methodikpaper ohne Bezug; Pegoraros „indeterminates Ereignis“ ist die formale Hülle für „Frame gesehen, Zustellung unklar“, nicht für Lücken. | Kat. 2 | mittel-hoch |
| – | Replay über Frame-Counter; physikalische Integrität; Langzeit | – | Kat. 1 bzw. nicht beantwortbar | Kat. 1 / – | hoch |

### 6.1 Abschließende Abgrenzung von L2.2 und L2.3 [v3]

Unterschieden nach dem, was in den drei Arbeiten **evaluiert**, was nur als
**Konzept** vorliegt und was **eigene Schlussfolgerung** ist. Ein anderer
Anwendungsfall oder andere Hardware begründet keinen Eintrag in der letzten Spalte.

| Teilaspekt | Stand | Beleg | Verbleibender empirischer Bedarf |
|---|---|---|---|
| **L2.2a** Nicht-binärer Prüfausgang unter unsicheren Daten (dritter Zustand, Wahrscheinlichkeit, Schranken) | **Kat. 1, evaluiert** | van der Aa S. 6 (drei Ausgänge), S. 10–11 (1248 Modelle, Anteil deterministisch); Pegoraro Def. 31 S. 25, Theoreme S. 26–30, synthetisch S. 31–33, ICU S. 38–41 | keiner. Die Thesis übernimmt das Konzept und zitiert es; „nicht beurteilbar“ ist der Spezialfall ProbConf ∈ (0,1) bzw. untere Schranke ≠ obere Schranke [eA]. |
| **L2.2b** Taxonomie der Unsicherheit mit Ursachen aus der Aufzeichnung (Sensor, Verzögerung) | **Kat. 1, Konzept** | Pegoraro S. 4 (Ursachen), S. 7–9 Tab. 4 (Typen), S. 46 („inferred from the available data and from domain knowledge“) | keiner für die Taxonomie. |
| **L2.2c** Beobachtungslücke „Ereignis geschehen, aber nicht aufgezeichnet“ als Unsicherheitstyp | **nicht abgedeckt** (Kat. 2/3) | Tab. 4 kennt nur „aufgezeichnet, evtl. nicht geschehen“ (S. 9); fehlende Attribute → Intervalle (S. 41); fehlende Ereignisse in zitierter Literatur häufigkeitsbasiert repariert (S. 44) | [eA] Darstellung einer Sniffer-Lücke als indeterminates Ereignis mit vollem Labelsatz über das Lückenintervall; Kosten: Realisierungen explodieren (S. 41–42, Fig. 11). Prüfen, ob eine ereignisweise Prüfung mit kleinem Fenster das beherrschbar hält. Vor dem Design: Restsuche „missing events uncertain event data“. |
| **L2.2d** Herleitung der Unsicherheitsmetadaten aus dem Beobachtungsstrom selbst (Counter-Lücken, Link-Status) statt aus Expertenwissen | **Kat. 2** | Pegoraro S. 38–39: Intervalle aus Domänenwissen der Prozessverantwortlichen; S. 46 nennt Ableitung aus Daten, zeigt sie nicht | Das ist der Beitrag von FF2.1: Beobachtbarkeitsmatrix → automatisch erzeugte Unsicherheitsmetadaten je Ereignis. Methodisch, nicht hardwarebedingt. |
| **L2.2e** Online-/Strombetrieb | **Kat. 2, von Autoren benannt** | Pegoraro S. 46–47 („do not support event data in streams“, Future Work); van der Aa Batch (S. 10) | Prüfung je Ereignis mit begrenztem Fenster; Latenz. Restsuche „online conformance checking uncertain“ vor dem Design. |
| **L2.2f** Wirkung auf Fehlalarme je Stunde gegen Baseline „fehlend = Alarm“ | **Kat. 2** | van der Aa misst Anteil deterministisch, Pegoraro Schrankenabstand; keine FP/h, keine Baseline „fehlend = Alarm“ (diese ist Stand der IDS-Sammlung: Jiang S. 4, Sadikin S. 16, Lara S. 12) | E0 Normalbetrieb, E1 Störläufe, E2 Offline-Lücken: FP/h, Anteil nicht beurteilbar, Erkennung je Szenario für IDS-0/1/2 und Baseline. |
| **L2.3a** Vorstufenunsicherheit in die Entscheidung tragen statt eine Interpretation zu wählen | **Kat. 1, evaluiert** | van der Aa S. 2–3 (Motivation), S. 5–6 (behavioral space), S. 11 (Gewinn 100 % vs. 71 %); Pegoraro S. 4, 7–8 ([A]S/[A]W) | keiner. Die Thesis nutzt dies als Design-Option für IDS-2: Classifier-Wahrscheinlichkeiten als schwache Unsicherheit statt Argmax [eA]. |
| **L2.3b** Empirische Fortpflanzung von Vorstufenfehlern in die Erkennung mit Oracle-Referenz | **Kat. 1, evaluiert (Software-Logs)** | Khan S. 7–10 (Design), S. 14–17 (RQ1), S. 18–23 (RQ2); Le & Zhang 2022, Fu 2023 (S. 6, 26) | keiner für die Grundfrage „beeinflusst die Vorstufe den Detektor“. |
| **L2.3c** Genauigkeit der Vorstufe als Prädiktor der Detektionsgüte | **Kat. 1: widerlegt bei Khan** | Tab. 3 S. 17 (alle \|ρ\| < 0,7); S. 25 („we can no longer choose … based on accuracy“) | Als **Hypothese** für FF2.3 übernehmen: Macro-F1 des Classifiers sagt IDS-Fehler nicht voraus; entscheidend ist, ob Fehler die Unterscheidung konsistent/inkonsistent kippen. Prüfung an einer ereignisweisen Konsistenzprüfung ist offen. |
| **L2.3d** Oracle-Pipeline als Baseline und Zerlegung der Detektorfehler je Entscheidung nach Ursache (Vorstufe / Beobachtung / Regel) | **Kat. 2** | Khan nutzt Oracle nur für Parser-Genauigkeit (S. 9–10; Tab. 8 S. 27); van der Aa zerlegt nach Prozessfragmenten (S. 7), nicht nach Fehlerursache; Pegoraro: Schranken, kein Oracle | E5 Oracle-IDS vs. Classifier-IDS, E6 Komponententausch, Fehlalarme je Ursache. Methodisch naheliegend; der Beitrag ist empirisch. |
| **L2.3e** Art der Vorstufenfehler: verpasst, doppelt, verschoben, verwechselt | **Kat. 1 synthetisch**, Kat. 2 real | van der Aa S. 10 (Shuffle, Duplikat, Entfernen, 0–100 %); Pegoraro S. 31–33 (Swaps, Duplikate, Labelfehler, indeterminate); Khan: nur Gruppierungsfehler | Reale Fehlerverteilung aus den Out-of-fold-Vorhersagen statt gleichverteilter Synthetik; Interaktion mit Beobachtungsverlust (Pegoraro „All“ S. 33 nur synthetisch). |

**Zusammenfassung der Abgrenzung.** L2.2 und L2.3 bestehen nicht mehr als
konzeptionelle Lücken. Der Rest ist ein zusammenhängendes empirisches Programm:
*Unsicherheitsmetadaten aus passiver Netzbeobachtung ableiten (L2.2d), eine
schrankenbasierte Konsistenzprüfung im Strom betreiben (L2.2e), ihre Fehlalarme
gegen die Baseline „fehlend = Alarm“ messen (L2.2f) und die Fehler einer
Oracle-Pipeline gegenüberstellen (L2.3d), mit Khans Hypothese als Prüfgröße (L2.3c)
und realer Fehlerverteilung (L2.3e)*. Die Beobachtungslücke als Unsicherheitstyp
(L2.2c) ist der einzige Punkt mit möglichem konzeptionellem Anteil und braucht eine
Restsuche, bevor er beansprucht wird.

**Kategorien-Bilanz [v3]:** Bereits ausreichend erforscht: Konsistenz als Prinzip,
Mehrkanal, FC-Monotonie gegen Replay, funkseitige Angriffsausführung, **nicht-binärer
Prüfausgang unter Unsicherheit, Propagation von Vorstufenunsicherheit, empirische
Fortpflanzung Vorstufe → Detektor (Software-Logs)**. Offen innerhalb der Sammlung:
L2.1 (eng), L2.5 (eingeschränkt), L2.6, empirischer Rest von L2.2/L2.3. Plausibel
offen mit Rechercheaufwand: L2.1 außerhalb der Sammlung; L2.2c; Online-Betrieb
(L2.2e). Nur testbedspezifisch: lokaler Bosch-API-Pfad als solcher; Kanal 11.

---

## 7. Empfohlene IDS-Forschungsfragen und grobes Design

**[v3]** Die Hauptfrage bleibt. FF2.1 bleibt. **FF2.2 und FF2.3 werden
umformuliert**, weil die Literatur es begründet: beide beanspruchten implizit ein
Konzept als neu, das evaluiert vorliegt. Die neuen Fassungen fragen nach der
empirischen Wirkung bekannter Konzepte unter den Bedingungen passiver
Netzbeobachtung.

**FF2 (Hauptfrage, unverändert).** *Unter welchen definierten Störbedingungen lassen
sich Inkonsistenzen zwischen der funkseitig und der IP-seitig allein aus Metadaten
erschlossenen Meldekette eines Smart-Home-Controllers feststellen, und wie bestimmen
unvollständige Beobachtung und Fehler der vorgeschalteten Ereignisinferenz die
Aussagekraft einer solchen Konsistenzprüfung?*

| Teilfrage | Fassung | Begründung aus der Literatur | Szenarien | Verfahren | Bewertung | Grenzen |
|---|---|---|---|---|---|---|
| **FF2.1 Beobachtbarkeit** (L2.5, L2.2d) | *Welche Spuren hinterlassen Client-Ausfall, Ethernet-Unterbrechung/-Verzögerung und Knotenausfall an A1/A2/A3, wie grenzen sie sich von legitimen Störungen ab, und welche Beobachtungsqualität je Ereignis lässt sich daraus ableiten?* | **[v2]** Wi-Fi-Interferenz als legitime Alternativursache (Dash S. 9–10); Knotenausfall an einer Position gezeigt (Lara S. 12). **[v3]** Pegoraro verlangt explizite Unsicherheit aus Wissen über das Aufzeichnungssystem (S. 4–5, 38–39); FF2.1 liefert dieses Wissen automatisch aus dem Strom (L2.2d). | reale Störläufe; Negativkontrolle mit Wi-Fi-Last auf Kanal 1 | Beobachtbarkeitsmatrix; Unsicherheitsmetadaten je Ereignis (Lückenintervall, Counter-Sprung, Link-Status) | Fallstudie, Latenz, Normalraten | Eingriffsort; n klein; keine Angriffe |
| **FF2.2 Prüfverfahren unter Unsicherheit** (L2.2e/f, L2.4) | **[v3 neu]** *Wie verändert eine schrankenbasierte Konsistenzprüfung nach van der Aa/Pegoraro, auf den Ereignisstrom übertragen und mit Beobachtungsqualität aus FF2.1 gespeist, Fehlalarme je Stunde, Erkennung je Störszenario und Anteil nicht entscheidbarer Fälle gegenüber der Baseline „fehlend = Alarm“ und gegenüber festen Zeitfenstern?* (vorher: „fester Abgleich vs. zeitbewusst vs. qualitätsbewusst mit drittem Ausgang“) | **[v3]** Dritter Ausgang und Schranken sind Kat. 1 (van der Aa S. 6; Pegoraro S. 25); offen sind Strom (Pegoraro S. 46–47), FP/h und die Baseline „fehlend = Alarm“ (Jiang S. 4, Sadikin S. 16, Lara S. 12). Teilordnung statt Fenster als dritte Zeitvariante (Pegoraro S. 23–26). | E0 Normalbetrieb, E1 Störläufe, E2 Offline-Lücken; optional ZBDS2023 extern | IDS-0 fest, IDS-1 zeitbewusst, IDS-2 schrankenbasiert mit Unsicherheitsmetadaten; Baselines „fehlend = Alarm“, HAWatcher-60 s | FP/h, Erkennung je Szenario, Anteil nicht entscheidbar (= Anteil deterministisch, van der Aa S. 10–11), Schrankenabstand (Pegoraro S. 33), Latenz, Wilson, gepaarter Wilcoxon (Khan S. 20) | Ausfall bleibt eigener Befund; Beobachtungslücke als Typ nur, falls Restsuche L2.2c negativ |
| **FF2.3 Fehlerfortpflanzung** (L2.3c/d/e) | **[v3 neu]** *Welcher Anteil der Fehlentscheidungen der Konsistenzprüfung geht auf Fehler der Ereignisinferenz, auf Beobachtungslücken und auf die Prüfregel zurück, gemessen gegen dieselbe Prüfung auf Referenzereignissen, und sagt die Genauigkeit der Inferenz (Macro-F1) oder der Erhalt der Unterscheidung konsistent/inkonsistent die Fehler voraus?* (vorher: „Anteil der IDS-Fehler aus A1-/A3-Fehlern; Oracle-Vergleich“) | **[v3]** Khan: Vorstufen-Genauigkeit ist kein Prädiktor, Distinguishability ist es (S. 17–25); keine Oracle-Pipeline als Baseline (S. 9–10). van der Aa/Pegoraro: Unsicherheit propagieren statt Argmax (S. 5–6 bzw. S. 7–8). | E5 real vs. Oracle, E6 Komponententausch; Variante IDS-2 mit Classifier-Wahrscheinlichkeiten als schwache Unsicherheit | Oracle-IDS, Classifier-IDS, Argmax vs. Wahrscheinlichkeitsmenge | Fehlalarme je Ursache; Distinguishability-Score der OOF-Vorhersagen bezogen auf konsistent/inkonsistent (Khan S. 13–14); Korrelation Macro-F1 ↔ IDS-Fehler über Classifier-Varianten (D7, LR, Fusion) | Oracle nur Bewertung; wenige Classifier-Varianten für eine Korrelation |

**Technische Durchführbarkeit [v2/v3]:** Reale Funkangriffe und Jamming bleiben
außerhalb des Störungsmodells (v2). **[v3]** Die schrankenbasierte Prüfung ist bei
ereignisweiser Paarung A1 ↔ A3 mit Fenster ±0,5 s rechnerisch klein: die
exponentielle Zahl der Realisierungen (Pegoraro S. 36–37) entsteht erst bei langen
Traces mit vielen unsicheren Ereignissen. Eine Beobachtungslücke als indeterminates
Ereignis mit vollem Labelsatz ist genau der Fall, der die Realisierungen treibt
(S. 41–42); daher nur mit begrenztem Fenster und nach Restsuche.

---

## 8. Verbindung von Event-Classifier und IDS

**Forschungsstand [v3 ergänzt].** Sechs der ersten zwölf IDS-Arbeiten nutzen eine
Ereignisinferenz als Vorstufe und setzen deren Ausgabe als korrekt voraus; die drei
Zigbee-/Smart-Home-Arbeiten aus v2 haben keine Vorstufe. **[v3]** Khan ist das
nächste methodische Vorbild für die Verbindung: dieselbe Fragestellung (Vorstufe →
Detektor), großer Kombinationsraum, Oracle-Referenz, klarer Befund (S. 7–25). Der
Befund trägt: nicht die Genauigkeit der Vorstufe, sondern der Erhalt der für den
Detektor relevanten Unterscheidung bestimmt die Detektionsgüte. Übertragen heißt
das: Ein Classifier-Fehler, der ein Ereignis in eine andere Klasse schiebt, die am
zweiten Kanal gleich behandelt wird, kippt die Konsistenzentscheidung nicht; einer,
der ein Ereignis erfindet oder verschluckt, kippt sie. Macro-F1 trennt diese beiden
Fälle nicht [eA].

**Gegenprüfung.** HoMonit, IoTGaze, IoTBystander bleiben die Gegenbelege innerhalb
der Sammlung (Verbindung bekannt, Fehlerzerlegung nicht). **[v3]** Außerhalb: Khan
(Fehlerfortpflanzung empirisch), van der Aa und Pegoraro (Unsicherheit der Vorstufe
formal propagiert). Die Verbindung FF1 → FF2.3 ist damit nicht neu; neu ist nur
die Zerlegung je Entscheidung auf identischen Testfällen mit Oracle-Pipeline und
realer Fehlerverteilung.

**Eignung und roter Faden.** Out-of-fold-Vorhersagen mit Wahrscheinlichkeiten,
Referenz und die dokumentierte Fehlerstruktur liegen vor. **[v3]** Das erlaubt
zusätzlich die Variante aus van der Aa: statt Argmax die Wahrscheinlichkeitsmenge
des Classifiers als schwache Unsicherheit in IDS-2 führen und messen, wie viele
Entscheidungen deterministisch bleiben (S. 11). FF2.3 bleibt der einzige zwingende
Anknüpfungspunkt; FF2.1 und FF2.2 bleiben eigenständig.

**Alternative: unabhängiges IDS [v2].** Unverändert nicht empfohlen.

---

## 9. Kritischer Vergleich mit den bisherigen Vorschlägen

(Teil 1 unverändert; Teil 2 **[v3]** aktualisiert)

| Vorschlag | Urteil | Begründung |
|---|---|---|
| T1: Zustandsabhängige Mehrdeutigkeit | präzisieren | Richtungsproblem Kat. 1; Zustandsabhängigkeit als Teil von FF1.1 |
| T1: Fenster vs. kontinuierlich | bestätigen | IP Kat. 1; Zigbee FP/h, Latenz fehlen |
| T1: Beobachtungspositionen | bestätigen, eingrenzen | Funk vs. Cloud-Pfad offen; lokales TLS testbedspezifisch |
| T1: Robustheit, Generalisierbarkeit | teilweise | FP/Tag ja; Generalisierung nicht beantwortbar |
| T2: Kanalübergreifende Konsistenz Zigbee ↔ lokales TLS | **bestätigen, präzisieren [v2]** | Konsistenz als Alarmkriterium bekannt (Sadikin); Neuheit eng fassen. **[v3]** Alignment-Technik als mögliches Werkzeug (Pegoraro S. 15–18), nicht als Beleg. |
| T2: Beobachtbarkeit definierter Störszenarien | **bestätigen, erweitern [v2]** | Lara, Boranbay, Dash. **[v3]** Zusatzaufgabe: Unsicherheitsmetadaten je Ereignis erzeugen (L2.2d). |
| T2: einfache vs. zeit-/zustands-/qualitätsbewusste Regeln | **umformulieren [v3]** | „Qualitätsbewusst mit drittem Ausgang“ ist Kat. 1 (van der Aa, Pegoraro). Neue Fassung: schrankenbasierte Prüfung im Strom gegen Baseline „fehlend = Alarm“, FP/h. |
| T2: Einfluss von Classifier-Fehlern, fehlenden Meldungen, Beobachtung | **umformulieren [v3]** | Fehlerfortpflanzung empirisch bekannt (Khan). Neue Fassung: Zerlegung je Entscheidung mit Oracle-Pipeline; Khans Hypothese als Prüfgröße. |
| Verbindung FF1→FF2 (Oracle vs. Classifier) | bestätigen, **entkleiden [v3]** | Verbindung nicht neu; Beitrag ist die Zerlegung mit realer Fehlerverteilung. |

---

## 10. Gezielter weiterer Literaturbedarf

**[v3]** Die in v1/v2 höchstpriorisierte Recherche „unsicherheitsbewusste
Ereignisverarbeitung und Fehlerfortpflanzung“ ist mit den drei Arbeiten für die
Kernfrage erledigt: beide Konzepte existieren und sind evaluiert. Zwei kleine
Restsuchen bleiben, jeweils vor dem Design, nicht vor der Festlegung der FF.

| Prio | Teilthema | Fehlende Information | Suchrichtung | Status |
|---|---|---|---|---|
| hoch (klein) | Online-/Stream-Konformitätsprüfung unter Unsicherheit | ob Pegoraros Future Work (S. 46–47) inzwischen bearbeitet ist (L2.2e) | „online conformance checking uncertain event data“, „streaming alignments uncertainty“, Pegoraro-Folgearbeiten ab 2021 | **[v3]** neu, eng |
| hoch (klein) | Beobachtungslücke als Unsicherheitstyp | ob „Ereignis geschehen, nicht aufgezeichnet“ in Process Mining oder CEP als explizite Unsicherheit geführt wird (L2.2c) | „missing events uncertain event log“, „event log incompleteness explicit uncertainty“, Suriadi-Imperfection-Patterns-Nachfolger | **[v3]** neu, eng |
| mittel | Cross-Layer-Konsistenz Smart Home (Funk ↔ IP) außerhalb Zigbee | Gegenbelege zu L2.1 | „cross-layer consistency smart home IDS“, „radio vs. cloud event verification“ | [v2] unverändert |
| mittel | Weitere Zigbee-/802.15.4-IDS (Jamming/Rejoin/Counter) | Counter-Lücken-Behandlung (L2.6) | Lourme-Folgearbeiten, ZBDS2023-Nutzer | [v2] Priorität gesenkt |
| mittel | Legitime Funkstörungen am passiven Sniffer | Verlust-/Counter-Signaturen (FF2.1) | „802.15.4 sniffer packet loss WiFi interference“ | [v2] unverändert |
| mittel | IAS-Zone-/Zigbee-Sensorverhalten | zustandsabhängige Signaturen (L1.1) | ZCL-Spezifikation | unverändert |
| erledigt | Unsicherheitsbewusste Ereignisverarbeitung, Fehlerfortpflanzung in Pipelines | – | – | **[v3]** erledigt durch van der Aa, Pegoraro, Khan |
| niedrig | Lokale Smart-Home-API-Verkehrsanalyse; Evaluationsmethodik kleiner n | – | – | unverändert |

---

## 11. Abschließende priorisierte Empfehlung

1. **FF1 unverändert** mit drei präzisierten Teilfragen (Abschnitt 3).
2. **FF2 mit umformulierten FF2.2 und FF2.3** (Abschnitt 7). Die Thesis zitiert van
   der Aa und Pegoraro als Stand der Technik für den nicht-binären Prüfausgang und
   Khan für die Fehlerfortpflanzung und beansprucht keines dieser Konzepte als neu.
   Der eigene Beitrag ist empirisch: Unsicherheitsmetadaten aus passiver
   Netzbeobachtung, schrankenbasierte Prüfung im Strom mit FP/h gegen „fehlend =
   Alarm“, Zerlegung der Fehler mit Oracle-Pipeline und Test von Khans Hypothese.
3. **FF1 und FF2 bauen asymmetrisch aufeinander auf** (unverändert): FF2.3 braucht
   FF1, FF2.1/2.2 nicht. **[v3]** FF2.3 gewinnt durch Khan eine klare Prüfgröße und
   wird dadurch stärker, nicht schwächer.
4. **Vor dem Design, nicht vor der Festlegung:** die zwei kleinen Restsuchen aus
   Abschnitt 10 (Online-Konformität, Beobachtungslücke als Typ); Eingriffsort für
   P-ETHBLOCK/P-DELAY; Wi-Fi-Kanal dokumentieren (Dash); Protokollierung der
   GEN-Vorbenutzung; optional ZBDS2023 als externe Negativkontrolle.
5. **Metriken verbindlich übernehmen [v3]:** FP/h, Anteil deterministisch
   entscheidbar, Schrankenabstand, Distinguishability-Score, Wilson-Intervalle,
   gepaarter Wilcoxon.

### Entscheidungstabelle [v3]

| Teil | Forschungslücke / Untersuchungsbedarf | Literaturbelege | Vorgeschlagene Forschungsfrage | Experiment | Bereits implementiert? | Fehlende Arbeiten | Aufwand | Wissenschaftliche Bewertung |
|---|---|---|---|---|---|---|---|---|
| 1 | L1.1 Zustandsrichtung und zustandsabhängige Trennbarkeit | ZLeaks Tab. 3/4; ZPA S. 10; IoTAthena Fn. 2; ChatterHub Tab. 5 | FF1.1 | faktoriell Ereignis × Zustand | Mechanismus belegt, keine Stratifikation | Stratifikation; Zusatzlauf | gering / mittel | Kat. 2, Risiko Kat. 4 |
| 1 | L1.2 Stream-Erkennung auf Zigbee, Regel vs. ML | PINGPONG S. 8–11; IoTAthena S. 8–12; HoMonit S. 9–11; IoTGaze S. 7 | FF1.2 | Problem A vs. B; FP/h; Literatur-Baseline | ja | ZLeaks-Regel; 12-h-Leerlauf; idle offenlegen | mittel | Kat. 2 (moderat) |
| 1 | L1.3 Positionen und Fusion | PINGPONG S. 3, 10, 13; Yang Tab. 2; BehavIoT S. 7, 13 | FF1.3 | je Position, Fusion, Faktoren | ja | PINGPONG-Signaturen auf 443; LOCO | mittel | Kat. 2 |
| 1 | L1.5 Robustheit | PINGPONG S. 14–17; Boiano S. 9 | keine FF | – | ja | – | – | nicht beantwortbar |
| 2 | L2.5 Beobachtbarkeit definierter Störungen + **L2.2d Unsicherheitsmetadaten aus dem Strom [v3]** | ChatterHub S. 12; CP-IoT S. 12; Lara S. 12, 17; Boranbay S. 5; Dash S. 9–10; Pegoraro S. 4–5, 38–39, 46 | FF2.1 | Störläufe + Wi-Fi-Negativkontrolle; Beobachtbarkeitsmatrix; Metadaten je Ereignis | Skript ja, Daten nein | 8–12 Störläufe; Eingriffsort; Wi-Fi-Lauf; Metadaten-Erzeugung | mittel | Kat. 2 (beschreibend + methodisch) |
| 2 | **L2.2 empirischer Rest [v3]:** schrankenbasierte Prüfung im Strom, FP/h gegen „fehlend = Alarm“ | van der Aa S. 6, 10–11; Pegoraro S. 25, 33, 40–41, 46–47; Jiang S. 4; Sadikin S. 16; Lara S. 12 | FF2.2 (neu gefasst) | IDS-0/1/2 vs. Baselines; E0/E1/E2 | Bausteine ja | IDS-Skript; Normalaufnahmen; Restsuche Online | mittel | Kat. 1 (Konzept) + Kat. 2 (Empirie); Konzept nicht als neu beanspruchen |
| 2 | **L2.3 empirischer Rest [v3]:** Oracle-Pipeline, Zerlegung je Entscheidung, Khans Hypothese | Khan S. 7–10, 17–25; van der Aa S. 5–6, 11; Pegoraro S. 4, 7–8, 31–33; HoMonit S. 11; IoTGaze S. 8 | FF2.3 (neu gefasst) | E5 real vs. Oracle, E6 Komponententausch; Argmax vs. Wahrscheinlichkeitsmenge | OOF mit Wahrscheinlichkeiten und Referenz ja | Bewertungsskript; Distinguishability-Score | gering / mittel | Kat. 1 (Konzept, Software-Log-Empirie) + Kat. 2 (Empirie); stärkste Prüfgröße der Thesis |
| 2 | L2.1 Netz-gegen-Netz-Konsistenz | HoMonit S. 5, 9; CP-IoT S. 8; Sadikin S. 15–17; Lourme S. 2, 4; Lara S. 6, 15; Pegoraro S. 15–18 (Werkzeug) | Rahmen von FF2 | – | Paarung A1↔A3 ja | Recherche „cross-layer consistency“ | – | Kat. 2 mit Kat.-3-Vorbehalt; Neuheit eng |
| 2 | L2.6 Counter-Lücke vs. Sniffer-Verlust | HAWatcher S. 5; Sadikin S. 10; Lourme S. 4; Dash S. 9–10 | Teil von FF2.1/2.2 | Counter-Lücken je Störklasse | Lückenerkennung ja | Auswertung je Ursache | gering | Kat. 2 |
| 2 | **L2.2c Beobachtungslücke als Unsicherheitstyp [v3]** | Pegoraro Tab. 4 S. 9, S. 41–42, 44 | nur falls Restsuche negativ | – | nein | Restsuche; Fenstergrenze | gering (Suche) | Kat. 2/3; einziger möglicher konzeptioneller Anteil |
| – | Replay über FC, physikalische Integrität, Langzeit; **dritter Ausgang als Konzept; Fehlerfortpflanzung als Grundfrage [v3]** | Sadikin S. 10–11; Ozmen; Sunar S. 3; van der Aa S. 6; Pegoraro S. 25; Khan S. 17 | verwerfen bzw. zitieren | – | – | – | – | Kat. 1 |

**FF1 und FF2: unabhängig oder aufeinander aufbauend?** Unverändert: aufeinander
aufbauend in genau einer Richtung (FF2.3 nutzt die FF1-Erkenner); FF2.1 und FF2.2
bleiben eigenständig beantwortbar.
