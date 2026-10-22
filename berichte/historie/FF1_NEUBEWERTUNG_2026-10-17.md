# Kritische Neubewertung der Forschungsfragen – Teil 1 (17.10.2026)

**Grundlage.** Originalpaper im Volltext (ZLeaks, ZPA, IoTAthena, ChatterHub,
HoMonit, IoTGaze, PINGPONG, Ahsan, Yang, BehavIoT; IoTBystander, SeIoT, Chen,
Peek-a-Boo über die geprüfte Excel), Excel v3 (VGL C2–C8, classifier-detail,
paper-FF), Synthese v3 Abschnitte 1–4, `berichte/historie/FF11_VALIDIERUNG_2026-10-17.md`,
Repository `02_BL_events` und `berichte/historie/repo-analyse.md` nur lesend; tragende Zahlen an den
Ausgabedateien nachgeprüft. Nichts ausgeführt, nichts verändert. Seitenangaben
sind PDF-Seiten. [E] experimentell gezeigt, [A] Autorenaussage, [eA] eigene
Ableitung. Kategorien: 1 erforscht, 2 offen in der Sammlung, 3 möglicherweise
offen (Gegenliteratur fehlt), 4 testbedspezifisch, 5 methodische Verbesserung
der Evaluation ohne eigene Lücke.

**Vorab: Korrekturen zu den Seitenangaben der Vorlage.** PINGPONG: Stream-Erkennung
per Zustandsautomaten S. 8, Ergebnisse Tab. IV S. 9–10, Negativkontrollen S. 11
(nicht nur 8–11; Drift S. 14–15). HoMonit: Fingerprints S. 8, Burst 1 s und
Zustandsbit S. 9, Burst-Schwelle Fig. 9 und Inferenzgüte S. 10–11. IoTGaze:
Sliding Window S. 3 (Abschn. IV-B), Realzeitlauf eine Woche und 98,46 % S. 7,
Anomalien S. 8. ZLeaks: Regeln S. 7–9, Evaluation S. 12–14. Yang: WiFi/WAN Tab. 2
S. 6. BehavIoT: Hub-FNR S. 7, Future Work S. 13. Alle übrigen Angaben bestätigt.

---

## A. Unabhängiges Urteil zur Literatur

Zuerst ohne Rücksicht auf die Implementierung.

| Möglicher Untersuchungsbedarf | Wichtigste Paper und Seitenbelege | Bereits erforscht | Tatsächlich offener Aspekt | Wissenschaftliche Stärke |
|---|---|---|---|---|
| **U1 Ereignisart aus verschlüsselten Zigbee-Metadaten** | ZLeaks Tab. 1 S. 8, Tab. 3/4 S. 13 [E]; ZPA Tab. 9 S. 14 [E]; HoMonit Tab. 2 S. 8, Fig. 7 S. 9 [E]; IoTGaze S. 6–7 [E]; Chen Tab. S. 14 | Kat. 1: vollständig | – | keine Lücke |
| **U2 Zustandsrichtung und Zustandsabhängigkeit** | HoMonit S. 8 (open = closed „54↑“), S. 9 (Zustandsbit), S. 13 Tab. 5 (Double-Sending ändert Signatur) [E]; IoTGaze S. 6 (Zustandsvariable) [A]; ZLeaks ET = 1,5 S. 12–13 [E]; ZPA S. 10 [A]; IoTAthena Fn. 2 S. 4 [E] | Kat. 1: Ambiguität, Zustandsbit als Gegenmittel, zustandsbedingte Signaturänderung (einmal) | Kat. 2 klein / Kat. 4: Quantifizierung eines zustandsbedingten Meldeausfalls und seiner Wirkung auf einen Metadaten-Classifier; vermutlich Spezifikationsfolge (ZCL IAS Zone, nicht in der Sammlung → Kat. 3 klein) | niedrig als eigene Frage; gut als erklärende Fehleranalyse (siehe FF11-Validierung) |
| **U3 Kontinuierliche Erkennung im Zigbee-Funk mit Fehlalarmen je Zeit, Latenz, Fehlerursachen** | IP: PINGPONG S. 8 (Zustandsautomaten je Flow), S. 11 (FPR 0,25 je 100 Ereignisse; 442,6 Mio. Pakete, ~1 FP je 40 Mio.) [E]; Ahsan S. 10 (90 FP/10,5 Mio., 258/282 Mio.) [E]; IoTAthena S. 7–9 (actExtract). Zigbee: HoMonit S. 9–11 (Burst 1 s, Fig. 9a, Ereignisse im Abstand 3–10 s, Precision 1,00, Recall ≥ 0,88; Ursachen „packet loss, unrelated wireless traffic, traffic jam splitting a burst“ S. 11) [E/A]; IoTGaze S. 3, 7 (Sliding Window T = 2,1 s, θ = 0,7, eine Woche Realzeit, 98,46 % auf den zehn häufigsten Ereignissen, Fehler „mainly due to packet loss“) [E/A] | Kat. 1: Stream-Erkennung als Technik auf IP und Zigbee; Negativkontrollen auf IP; Segmentierung | Kat. 2 (moderat): auf Zigbee berichtet niemand Fehlalarme je Stunde auf Normalbetrieb, Latenz oder eine Zerlegung nach Stufen; periodische Statusberichte als Fehlalarmquelle werden nur als Gerätesignatur genutzt (ZLeaks S. 9), nicht als Störquelle bewertet; BehavIoT quantifiziert Periodik nur IP-seitig (S. 6: 99,8 %) | mittel; Teil davon ist Kat. 5 (Metriken), der Kern (Fehlerursachen je Stufe auf Zigbee, Periodik als Störquelle) ist empirisch offen |
| **U4 Oracle-Fenster vs. Strom** | ZPA S. 9–11 (Zustandsabschnitte an GT-Grenzen); Chen (Datei-Samples); PINGPONG/IoTAthena ohne solchen Vergleich | Kat. 1: beide Evaluationsformen üblich | Kat. 5: der Vergleich ist ein Evaluationsinstrument (Obergrenze), keine eigene wissenschaftliche Frage; keine Arbeit stellt sie als solche | niedrig als Frage; sinnvoll als Design innerhalb von U3 |
| **U5 Regelbasiert vs. ML auf demselben Zigbee-Strom** | Regeln: ZLeaks S. 7–8 (Kommandoregeln, geräteübergreifend, 91,2 % S. 14), HoMonit S. 9 (Levenshtein). ML: IoTGaze S. 7 (RF), ZPA S. 13–14, Chen, ChatterHub S. 6 (feste Regeln verworfen) | Kat. 1: beide Familien; ZLeaks zeigt Regeln ohne Training | Kat. 2 (moderat): fairer Vergleich auf identischen Zigbee-Daten mit gleichen Falten fehlt (Chen übernimmt Baseline-Werte; ZPA nur grafisch) | mittel als Evaluationsbestandteil; als eigene Frage nur mit Literatur-Baselines (ZLeaks-Regeln, HoMonit-Fingerprints), sonst Ablation |
| **U6 Dieselben Sensormeldungen an mehreren Positionen derselben Meldekette (Funk, Cloud-Pfad, lokaler Pfad)** | PINGPONG Tab. IV S. 9–10 (WAN 97,05 % vs. Wi-Fi 97,48 %; Phone-Device-Signaturen „typically from unencrypted local TCP/HTTP“ S. 10) [E]; Yang Tab. 2 S. 6 (WiFi ≈ WAN) [E]; BehavIoT S. 7 (SmartThings-Hub FNR 71,88 %: Zigbee-Ereignisse „often indistinguishable from background events that share the same TCP connection“) [E], S. 13 („could incorporate local and non-IP traffic using wireless sniffers … integrate these events“ als Future Work) [A]; ChatterHub Tab. 5 S. 10 (contact F1 ≤ 0,47 am Router-Uplink) [E]; IoTBystander (Audio + Netz, S. 13–19) [E]; SeIoT (BLE + Spiegelport in einem Graphen, S. 6, 9) [E]; Peek-a-Boo (Protokolle getrennt, keine Fusion) | Kat. 1: IP-Positionen gleichwertig; Sensorereignisse hinter Hubs im Cloud-Verkehr schwach sichtbar; heterogene Fusion erhöht Abdeckung | **Kat. 2 (am besten belegt):** keine Arbeit beobachtet dieselbe Sensormeldung gleichzeitig am Funk und an den IP-Pfaden des Controllers und vergleicht Erkennbarkeit je Position mit gemeinsamer Referenz; BehavIoT benennt genau das als offen. Lokaler verschlüsselter Client-Pfad mit Authentifizierung: Kat. 4 als Pfad, Kat. 2 als Beobachtervoraussetzung | mittel-hoch; der Beitrag ist empirisch (Positionsvergleich mit Ground Truth), nicht methodisch |
| **U7 Fusion der Positionen** | IoTBystander S. 13–15, 19 (Dual-Channel-Aggregation, Gewinn gegenüber Einzelkanal) [E]; CP-IoT; SeIoT | Kat. 1: Fusion heterogener Kanäle als Prinzip | Kat. 5 innerhalb U6: Nutzen und Grenzen einer Fusion derselben Meldekette (strikt vs. Rückfall) | niedrig als eigene Frage; Unteraspekt von U6 |
| **U8 Robustheit, Generalisierung** | PINGPONG S. 14–15 (Signaturdrift, Credentials, Firmware) [E]; Ahsan S. 10 [E]; Boiano (Excel C7) | Kat. 1: Drift existiert | Kat. 2, aber mit einer Installation nicht beantwortbar (VGL C7) | keine Forschungsfrage; Grenzen-Kapitel |

**Befund der Literaturseite.** Die Sammlung trägt **zwei** Fragen mit eigenständiger
Begründung: U6 (Positionen, mittel-hoch) und U3 (kontinuierliche Zigbee-Erkennung
mit Fehlerursachen, moderat). U2 ist eine erklärende Fehleranalyse innerhalb von U3,
keine eigene Frage. U4 und U7 sind Evaluationsdesigns, U5 ist ein
Evaluationsbestandteil, U8 ist nicht beantwortbar. Eine dritte eigenständige Frage
trägt die Literatur nicht.

---

## B. Vergleich der möglichen Strukturen

| Kriterium | 1. Drei Teilfragen (alt: Zustand / Strom + Regel-ML / Positionen) | 2. Zwei Teilfragen (Strom-Zuverlässigkeit / Positionen) | 3. Eine fokussierte Hauptfrage mit Untersuchungsaspekten |
|---|---|---|---|
| Literaturbegründung | FF1.1 schwach (Kat. 1 Zustandsbit; Kat. 2 klein/Kat. 4); FF1.2 moderat; FF1.3 mittel-hoch | beide moderat bis mittel-hoch, wenn der Strom-Teil als Fehlerursachenfrage und nicht als „Oracle vs. Strom“ gefasst wird | gleich wie 2, aber die Aspekte sind nicht einzeln begründet |
| Eigenständiger Erkenntnisgewinn | FF1.1 überwiegend testbedspezifisch; Überschneidung FF1.1 ↔ FF1.2 (CLOSE-Fehler ist der Hauptfehler des Stroms) | Zustandseffekt wird zur Erklärung des systematischen Fehlers; kein doppelter Beitrag | identisch mit 2 |
| Passung zum Experiment | FF1.1 nur mit konfundiertem Design beantwortbar (FF11-Validierung C.3) | gut: Problem B (Strom), Problem A (Obergrenze), A1/A2/A3 und Fusionen vorhanden | gut |
| Beantwortbarkeit mit vorhandenen Daten | FF1.1 nur eingegrenzt; FF1.2 ja (mit Vorbehalten D.1); FF1.3 nur innerhalb Konfigurationsgruppen | ja, mit den in D genannten Neuauswertungen | ja |
| Zusatzaufwand | OOF-Stratifikation + ggf. Aufnahme (COMBI run02) | nur Neuauswertungen (ca. 1,5–3 Arbeitstage) | wie 2 |
| Zusammenhang mit FF2 | Zustand (FF2.3 Fehlerquelle), Strom (FP/h-Basis), Positionen (A1 ↔ A3, L2.2 Beobachtervoraussetzungen) | beide liefern direkt: Fehlerstruktur und FP/h (FF2.3, FF2.2), Beobachtbarkeit je Position und Client-Voraussetzung (FF2.1, FF2.2) | wie 2, aber die Zuordnung Aspekt → FF2-Teilfrage ist weniger explizit |
| Risiko | konstruierte Lücke bei FF1.1 (Zwei-Faktoren-Anspruch) | „Oracle-Fenster vs. Strom“ ist in der Implementierung fast tautologisch (D.1); muss umformuliert werden | Prüfer erwarten benannte Teilfragen; Aspekte ohne Nummer sind schwerer zu beurteilen |

**Urteil:** Struktur 2, mit zwei Änderungen am Vorschlag: der Strom-Teil fragt nach
Fehlerursachen je Stufe und systematischen Verwechslungen statt nach „Oracle vs.
Strom“; der Positions-Teil nimmt die Beobachtervoraussetzungen ausdrücklich in die
Frage auf, weil sie der eigentlich generalisierbare Gehalt des testbedspezifischen
lokalen Pfads sind.

---

## C. Empfehlung für die Forschungsfragen

**FF1 (Hauptfrage).** *Unter welchen Beobachtervoraussetzungen und mit welcher
Zuverlässigkeit lassen sich Sensormeldungen eines geschlossenen Zigbee-Smart-Home-
Controllers aus Metadaten des verschlüsselten Funk- und IP-Verkehrs kontinuierlich
rekonstruieren, und welche systematischen Fehler begrenzen diese Rekonstruktion?*

Lücke: keine Arbeit bewertet dieselbe Meldekette an Funk, Cloud-Pfad und lokalem
Pfad mit gemeinsamer Referenz, im Strom, mit Fehlalarmen je Zeit und
Fehlerursachen (U3 + U6). Belege: BehavIoT S. 7, 13; HoMonit S. 11; IoTGaze S. 7;
PINGPONG S. 10–11; ChatterHub S. 10. Gegenbelege: Technik und Einzelbefunde sind
Kat. 1 (A). Beitrag: empirisch, nicht methodisch.

**FF1.1 (Zuverlässigkeit und Fehlerstruktur im Zigbee-Strom).** *Wie zuverlässig
lassen sich die Sensormeldungen im fortlaufenden verschlüsselten Zigbee-Verkehr
erkennen (Erkennung je Klasse, Fehlalarme je Stunde, Latenz), welche Stufe der
Erkennungskette (Kandidatenerzeugung, Klassifikation, Nachverarbeitung) verursacht
die Fehler, und welche Verwechslungen bleiben über regelbasierte und gelernte
Verfahren hinweg bestehen?*

- Forschungslücke/Untersuchungsbedarf: Zigbee-Stream-Erkennung ohne Fehlalarmrate
  je Zeit, ohne Latenz, ohne Ursachenzerlegung (U3, Kat. 2 moderat); periodische
  Statusberichte als Störquelle unbewertet; Regel vs. ML nur als Bestandteil.
- Belege: HoMonit S. 9–11 (Burst, Fig. 9a, Fehlerursachen qualitativ); IoTGaze
  S. 3, 7 (Realzeit eine Woche, nur Accuracy auf Ereignissen); PINGPONG S. 11 und
  Ahsan S. 10 (IP-Negativkontrollen als Maßstab); ZLeaks S. 9 (Periodik); ChatterHub
  S. 6 (Regeln verworfen). Gegenbelege: Stream-Erkennung und Segmentierung sind
  Kat. 1; „Oracle vs. Strom“ ist Kat. 5.
- Beitrag: Zerlegung der Fehler einer Zigbee-Erkennungskette im Normalbetrieb
  (Rückstellungen, periodische Berichte, zustandsbedingter Meldeausfall beim
  Schließen) und Prüfung, ob der Hauptfehler über die geprüften Verfahren hinweg bestehen
  bleibt (kein Nachweis grundsätzlicher Ununterscheidbarkeit). Der
  Zustandseffekt (alte FF1.1) wird hier als erklärende Analyse eingeordnet
  (FF11-Validierung, Alternative 1).

**FF1.2 (Beobachtungspositionen und Beobachtervoraussetzungen).** *Wie
unterscheiden sich Erkennbarkeit und Zuverlässigkeit derselben Sensormeldungen
zwischen Zigbee-Funk, Cloud-TLS des Controllers und lokalem TLS-Pfad, welche
Beobachtervoraussetzungen (Schlüsselbesitz, App-Zustand, authentifizierter lokaler
Client) bestimmen diese Unterschiede, und was gewinnt oder verliert eine Kombination
der Positionen?*

- Forschungslücke: U6, Kat. 2, von BehavIoT S. 13 als offen benannt; Cloud-Sicht
  auf Hub-Ereignisse schwach (BehavIoT S. 7, ChatterHub S. 10); IP-Positionen
  gleichwertig (PINGPONG S. 10, Yang S. 6), Funk ↔ IP derselben Kette nie
  verglichen; lokaler Pfad bei PINGPONG nur unverschlüsselt (S. 10).
- Gegenbelege: Mehrkanal-Fusion ist Kat. 1 (IoTBystander); der lokale Bosch-Pfad als
  solcher ist Kat. 4. Deshalb wird die Voraussetzung (aktiver Client) zum
  Gegenstand, nicht der Pfad.
- Beitrag: erster Positionsvergleich derselben Sensormeldungen mit Ground Truth je
  Position; Quantifizierung, dass die Cloud-Sicht ohne App-Zustand nichts liefert
  (0/118) und mit App nur schwach (Macro-F1 0,33–0,45), während der lokale Pfad bei
  aktivem Client nahezu vollständig ist (0,975) und die Fusion strikt 0,987 ohne
  Fehlalarme erreicht; Nutzen und Grenzen der Fusion (strikt vs. Rückfall).

Nicht als Teilfrage: Zustandsabhängigkeit (→ Analyse in FF1.1), Regel vs. ML
(→ Verfahrensvergleich in FF1.1), Fusion (→ Unteraspekt FF1.2), Generalisierung
(→ Grenzen).

---

## D. Implementierungsabgleich

**D.1 Vorbehalte, die beide Fragen betreffen**

1. **Problem A und B sind verschiedene Aufgaben.** A: 5 Klassen inkl. idle auf
   28 158 Oracle-Fenstern, Macro-F1 0,866 (`problem_a_freeze.md` Z. 109–115). B:
   4 Zielklassen auf Ereignisebene nach Deduplikation, 197 Ziele, Macro-F1 0,807
   (`problem_b_freeze.md` Z. 98). Ohne idle ist A 0,833, nur nachgerechnet
   (`berichte/historie/repo-analyse.md` Z. 820). Die Werte sind nicht direkt vergleichbar.
2. **„Oracle vs. Strom“ ist in der Pipeline fast tautologisch.** Der Kandidat ist
   der 52-B-Ankerframe; Candidate Recall 200/200 ist „keine Erkennungsrate“
   (`problem_b/eval_candidates.py` Z. 38–42; `berichte/historie/repo-analyse.md` Z. 843). Die
   Klassifikationsstufe von B reproduziert A (Recall open 0,898/0,90, close
   0,612/0,63, motion 1,0/1,00, shock 0,92/0,92;
   `pipeline_output/problem_b/klassifikation/ziele_klasse.csv` Z. 54–57). Der
   Unterschied zwischen A und B liegt vollständig in den Nicht-Ziel-Kandidaten
   (118 Rückstellungen, 18 Zwei-Stunden-Berichte) und der Nachverarbeitung.
   Genau das ist der belastbare Inhalt von FF1.1, nicht der Fenster-Strom-Vergleich.
3. **Leakage:** Merkmale, Fokusregel, D7-Blätter am ganzen Entwicklungssatz
   entworfen (`problem_a_freeze.md` Z. 47–50); B1-Grenzen 29,9–33,6 s aus dem
   Entwicklungssatz (`problem_b/regeln.py` Z. 22–25); Variante K+A und LR nach OOF
   gewählt (`berichte/historie/repo-analyse.md` Z. 1009–1010); 16/30 Testruns mit Trainingsrun vom
   selben Tag (Z. 975).
4. **Konfundierung Konfiguration ↔ Monat ↔ Firmware:** A/C nur September, B/D nur
   August; Firmware-Update 26.08., 20 von 43 Runs danach (`berichte/historie/repo-analyse.md` Z. 508,
   976, 1093–1097); kein LOCO, S4 zurückgestellt.
5. **Zustand ↔ Haltezeit konfundiert** (FF11-Validierung C.3).

**D.2 Tabelle**

| Forschungsfrage | Bereits vorhandene Experimente/Ergebnisse | Wissenschaftlich noch nicht beantwortet | Notwendige Ergänzung | Aufwand |
|---|---|---|---|---|
| **FF1.1 Strom: Zuverlässigkeit** | Problem B A1 pooled: LR B1_trigger 0,807, RF 0,760, D7 0,610; Erkennung 168/197; Fehlalarme 64 (37 ohne Klassenfehler am Ziel); 0,465/h = 11,2/Tag auf 13 Baselines (38,7 h), davon 18 Zwei-Stunden-Berichte; Latenz 4,6 s; Replay 43 Runs, 0 Abweichungen (`problem_b_freeze.md` Z. 89–127, 166–169, 574–582) | Fehlalarmrate mit verbundener App (C/D nur 0,74 h); Live-Fehlalarmrate; Verhalten über 12 h Leerlauf | **zwingend:** Vorbehalt D.1(1–2) im Text; Berichtspflicht FP/h, Wilson. **optional:** 12-h-Leerlauf Live (`vorgehensplan` Z. 111–130) | zwingend 1–2 h (Text); optional 12 h Aufnahme + 2 h Auswertung |
| **FF1.1 Strom: Fehler je Stufe** | Bausteine getrennt: Kandidaten 200/200 + 18 Baseline-Kandidaten; R1 markiert 118 Folgen; Klassifikation: Rückstellungen 0/118 idle, Berichte 0/18 idle (`klassifikation/nichtziele.csv` Z. 29–31); Nachverarbeitung: B1 unterdrückt 101/118, 2 Ziele fälschlich; 37 FP = 17 Rückstellungen + 18 Berichte + 2 (`dedup/fehlalarme.csv` Z. 42) | keine einheitliche Zerlegungstabelle; „Nicht-Ziele unterdrücken fast ausschließlich die Regeln R1 und B1“ (`berichte/historie/repo-analyse.md` Z. 874–877) ist nicht als Ergebnis formuliert | **zwingend:** eine Tabelle Fehler je Stufe × Verfahren aus vorhandenen CSV (Neuauswertung) | 4–6 h |
| **FF1.1 Strom: systematische Verwechslung (Zustand)** | OOF: Schließen ohne zweiten Frame 26 → 9/16/1, mit 22 → 21/0/1; 26/27 vs. 21/21; COMBI 0/4 vs. 7/7; Live 0/12; GEN 4/4 Fehler ohne zweiten Frame; D7 close-Recall 0,0 | OOF-Stratifikation nach Vibrationszustand fehlt; Mechanismus nicht als Spezifikationsfolge eingeordnet | **zwingend:** OOF-Stratifikation mit Wilson; ZCL-IAS-Zone prüfen; Dokukorrektur Live 8 + 4 (FF11-Validierung D) | 7–12 h |
| **FF1.1 Strom: Regel vs. ML** | gleiche Falten, Fenster, Roots für D7/LR/RF (`classify_candidates.py` Z. 5–24); D7 0,610 vs. LR 0,807; GEN D7 3/10, LR 6/10, RF 7/10; COMBI alle 7/11 | D7 ist eine selbst entworfene Längenzählregel mit Leakage, nie `close` (Z. 51 `ziele_klasse.csv`); Literatur-Baselines (ZLeaks-Regeln, HoMonit-Fingerprints) nicht implementiert | **zwingend:** D7 als Ablation benennen, nicht als Regel-Literaturbaseline. **optional:** ZLeaks-Regeln (Tab. 1 S. 8) als Baseline nachbauen | zwingend 1 h; optional 1–2 Tage |
| **FF1.2 Positionen: Erkennbarkeit je Position** | A1 je Konfiguration 0,728/0,790/0,859/0,815; A3 (nur B/D, 117 Ziele) 0,975, 0 Alerts auf 26 h Baseline; A2 ohne App 0/118, mit App G1/G2/G3 0,329/0,449/0,410 (C+D, 79 Ziele); A2 Kandidatenerzeugung über App-Abfragen ~176/h (`problem_b_freeze.md` Z. 119–127, 232–247, 471–504; `problem_b_a2.md` Z. 284–297) | Vergleich auf identischen Ereignissen nur in Konfiguration D (39 Ziele: A1 0,815, A2 G2 0,469, A3 0,987), bisher nirgends nebeneinander; Konfiguration ↔ Monat ↔ Firmware nicht trennbar; A2-FP/h nur 0,74 h; ob A2-Unterschiede an der App oder am Tag hängen, nur indirekt (A/B und C/D je in beiden Monaten) | **zwingend:** Vergleichstabelle je Zeilengruppe (D dreifach, B A1/A3, C+D A1/A2) mit Wilson-Intervallen; Konfundierung und Firmware-Datum als Grenze ausweisen; Beobachtervoraussetzungen (Schlüssel, App, Client) als Ergebnisdimension | 4–8 h |
| **FF1.2 Positionen: Fusion** | A1+A3 strikt 0,987 (0 FP), Rückfall 0,953 (14 FP), A3 korrigiert 16 A1-Klassen; A1+A2 Negativbefund 0,807 → 0,794, Merkmal ist App-Indikator (`problem_b_freeze.md` Z. 289–328, 392–415); GEN strikt 9/10, Rückfall 10/10; COMBI 11/11 | Fusion ±0,5 s (D6) beruht auf 225/228 Ankern, teils Drift-Artefakt (`berichte/historie/repo-analyse.md` Z. 1006–1007); Fusion nur offline | **zwingend:** D6-Herkunft und Negativbefund A1+A2 berichten. **optional:** Live-Anbindung A3/Fusion | zwingend 1 h; optional 1–2 Tage |
| **FF1.2 Positionen: Cloud-Pfad-Baseline** | RegelA2 = 1-NN auf Nutzlastgröße aus Trainingsfalte; G2/G3 vorab festgelegt | keine PINGPONG-artige Signatur auf 443 (Literatur-Baseline) | **optional:** PINGPONG-Signaturen auf dem Cloud-Pfad | 1–2 Tage |
| Generalisierung (keine FF) | LOCO und S4 geplant, nicht umgesetzt | nicht beantwortbar mit einer Installation | Grenzen-Kapitel; **kein** Retraining (Freeze) | – |

Zwingend sind nur Neuauswertungen, Text und Dokukorrekturen (zusammen etwa 2–3
Arbeitstage). Alle Aufnahmen und Nachbauten sind optional und berühren teils den
Freeze „keine weitere Classifier-Entwicklung“.

---

## E. Abschließende kritische Entscheidung

1. **Ist die Reduktion auf zwei Teilfragen sinnvoll?** Ja. Die Literatur trägt
   zwei eigenständige Fragen (U3, U6); der Zustandseffekt ist Kat. 1 als Idee und
   testbedspezifisch als Befund und gehört als erklärende Analyse in FF1.1. Eine
   dritte Frage wäre konstruiert.

2. **Welche Richtung ist am stärksten begründet?** Der Positionsvergleich
   (FF1.2): BehavIoT S. 13 benennt die Integration von Funk-Sniffer-Ereignissen
   als Future Work, BehavIoT S. 7 und ChatterHub S. 10 zeigen die schwache
   Cloud-Sicht auf Hub-Ereignisse, PINGPONG S. 10 und Yang S. 6 zeigen gleichwertige
   IP-Positionen, aber niemand vergleicht Funk und IP derselben Kette mit gemeinsamer
   Referenz. Der Strom-Teil ist moderat begründet (HoMonit S. 11, IoTGaze S. 7
   nennen Fehlerursachen nur qualitativ, keine FP/h).

3. **Ist eine Frage hauptsächlich durch die Implementierung motiviert?** Ja,
   drei Elemente: (a) „Oracle-Fenster vs. Strom“ spiegelt die zwei Pipelinestufen
   Problem A/B wider und ist, weil der Kandidat der Ankerframe ist, fast
   tautologisch; (b) „Regel vs. ML“ mit D7 ist eine Ablation einer
   selbst entworfenen Regel, keine Literaturfrage; (c) der lokale TLS-Pfad A3 ist
   testbedspezifisch. Alle drei bleiben als Evaluationselemente, keines als Frage.
   Generalisierbar an (c) ist nur die Beobachtervoraussetzung.

4. **Fragen allein aus dem Literaturstand:** (i) Sichtbarkeit derselben Hub-
   Sensormeldungen am Funk gegenüber dem Cloud-Pfad des Controllers und Gewinn
   einer Kombination (aus BehavIoT, ChatterHub, PINGPONG); (ii) Fehlerursachen und
   Fehlalarme je Zeit einer kontinuierlichen Zigbee-Ereigniserkennung im
   Normalbetrieb, einschließlich periodischer Berichte (aus HoMonit, IoTGaze,
   ZLeaks, mit PINGPONG/Ahsan als IP-Maßstab); (iii) als Unterpunkt: Kosten der
   Richtungsambiguität und ihrer Auflösung über den Zustand (HoMonit, IoTGaze);
   (iv) nur mit Literatur-Baselines: fairer Regel-ML-Vergleich. Die empfohlenen
   FF1.1/FF1.2 decken (i)–(iii); (iv) ist optional.

5. **Reichen die Paper?** Für FF1.1 ja. Für FF1.2 fehlt ein gezielter
   Gegenbeleg für die Behauptung „niemand vergleicht Funk und Cloud-Pfad derselben
   Hub-Ereignisse“: IoTSpy (ZLeaks S. 17 Ref. [39], Paketsequenzen auf 5
   Zigbee-Geräten) und Z-IoT (Ref. [37]) sind nicht in der Sammlung; zudem eine
   kurze Suche „SmartThings hub uplink traffic Zigbee sniffer simultaneous“.
   Für den Zustandsmechanismus fehlt die ZCL-IAS-Zone-Spezifikation. Beides sind
   kleine Prüfungen vor der Festlegung, keine neue Recherche.

6. **Empfohlene Struktur:** Hauptfrage FF1 mit FF1.1 (Zuverlässigkeit und
   Fehlerstruktur im Zigbee-Strom, Zustandseffekt als erklärende Analyse,
   Regel/ML als Verfahrensvergleich) und FF1.2 (Positionen und
   Beobachtervoraussetzungen, Fusion als Unteraspekt), Formulierungen in C.
   Begründung: beide Fragen entstehen aus benannten Lücken der Sammlung, sind mit
   den vorhandenen OOF-, Baseline-, Holdout- und Positionsdaten ohne neue Modelle
   beantwortbar und liefern FF2 genau das, was dort gebraucht wird: FF1.1 die
   Fehlerstruktur und FP/h der A1-Rekonstruktion (FF2.3, FF2.2), FF1.2 die
   Beobachtbarkeit je Position und die Client-Voraussetzung (FF2.1, FF2.2,
   Beobachtungsqualität nach L2.2). Technische Voraussetzung für FF2 ohne eigenen
   Beitrag sind nur die A1/A3-Erkenner selbst; ihre Fehlerzerlegung und der
   Positionsvergleich sind eigenständig.
