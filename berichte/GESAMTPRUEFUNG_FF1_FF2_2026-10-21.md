# Kritische wissenschaftliche Gesamtprüfung von FF1 und FF2 vor dem technischen Abschluss (21.10.2026)

**Urteil vorab: GO MIT ANPASSUNGEN.** Das Forschungskonzept ist tragfähig, wenn drei Dinge geschehen: (1) E7 wird durchgeführt, sonst hat FF2.2 keinen empirischen Inhalt; (2) die Bewertungsregel für die IDS1-Enthaltung bei bestätigter Nichtzustellung wird vor E7 festgelegt, sonst ist das zentrale FF2.2-Ergebnis per Konstruktion null; (3) die Thesis sagt offen, dass IDS0 auf E0 das Residuum der FF1-Fusion `strict` ist, und positioniert FF2 als Bewertung der Aussagegrenzen dieses Abgleichs, nicht als neues IDS. Die Einzelheiten folgen.

**Prüfgrundlage.** `MASTERARBEIT_PIPELINE_VERSTEHEN.md`, `MASTERARBEIT_FF_NACHWEISE.md`, `MASTERARBEIT_RESTPLAN.md`, der Code in `02_BL_events` und `03_IDS`, die Ergebnisdateien, die Forschungsfragen aus `01_einleitung.tex`, die beiden Literaturberichte vom 21.10. (`MA_Phase2_RelatedWork_Quellenanalyse_Forschungsluecken_2026-10-21.md` in `related-work/000-MA_Literatur/`, `FF2_Kritische_Literaturpruefung_und_Minimalplan_2026-10-21.md` in `Downloads/`) und die `berichte/literatur/LUECKENMATRIX_2026-10-19.md`. Die Originalpaper habe ich nicht erneut gelesen; Aussagen über die Literatur sind dokumentierte Voranalyse (Kennzeichen [Lit]). Eigene Aussagen über Code und Daten sind am 21.10. nachgerechnet (Kennzeichen [V]). Statuskürzel wie in den Nachweisen: I implementiert, T getestet, E auf Entwicklungsdaten, U unabhängig bestätigt, G geplant.

**Was ich für diese Prüfung zusätzlich nachgerechnet habe [V]** (Skript im Scratchpad, nur lesend):
- Paarung FF2-IDS gegen FF1-Fusion auf denselben 143 Entscheidungen (LR × Detektor, B+D): 141 identische A3-Zuordnungen; 2 Abweichungen durch das asymmetrische Fenster (+1,5 s statt ±0,5 s): E-S-D run01 k00007 (A3 shock bei +0,976 s) und E-W-B run01 k00001 (unknown 1785 B bei +1,114 s).
- Kreuztabelle IDS0 × `strict`: alle 15 IDS0-Alarme sind genau die A1-Alerts, für die `strict` keinen Alert ausgibt; 14 weitere `strict`-Enthaltungen sind Rückstellungen (A3 restore), die IDS0 als konsistent zählt. IDS0 = „A1-Alert ohne klassifizierbaren A3 im Fenster“, also das Residuum der FF1-Fusion.
- Referenzpopulation B/D: 120 gelabelte Handlungen (je 30 open, close, motion, shock), 117 Zielmeldungen mit sicherem Anker, 3 zeitunsicher (ausgeschlossen); 0 Zielmeldungen ohne Zigbee-Frame; Folgen: 40 induzierte Erschütterungen (1 unsicher, 1 ohne Frame), 71 Rückstellungen (1 ohne Frame).
- A3 ohne A1-Root in B+D (`fusion_a1a3/a3_ohne_root.csv`): 125, davon 79 in Baselines (fast alle 1630-B-Fehlerantworten), 39 induzierte Erschütterungen (nach R1 kein eigener Root, gewollt), 6 ohne Referenz, 1 Rückstellung. Referenzierte Zielereignisse mit A3 und ohne A1-Root: 0.
- A1-Fehlen (2 von 117): beide durch B1_trigger unterdrückt (E-W-B run02 0007 Schließen bei +29,97 s nach dem Öffnen; E-S-D run02 0003), nicht durch Idle-Vorhersage. A3 liegt in beiden Fällen vor.
- A3-Kandidaten in E0: 314, davon 81 tabellenfremd; 79 davon in Baselines (74 × 1630 B Fehlerschleife), nur 2 in Ereignisruns.
- Klassenkonflikte (29): 10 shock↔restore (A1 nennt die Rückstellung shock, B1 greift nicht), 10 shock↔close (Schließen bei aktivem Erschütterungszustand), 3 shock↔open, 3 close↔shock, 1 open↔unknown, 1 open↔restore. Sämtlich A1-Fehler, keiner ein A3-Fehler.

---

## 1. Forschungsfragen: Forschungsstand, Untersuchungsbedarf, eigene Methode, Nachweis

| Forschungsfrage | Forschungsstand [Lit] | tatsächlicher offener Untersuchungsbedarf | eigene Methode | konkrete Auswertung | bisheriger Nachweis | fehlender Nachweis | möglicher wissenschaftlicher Beitrag |
|---|---|---|---|---|---|---|---|
| **FF1** Zuverlässigkeit der Rekonstruktion im fortlaufenden Betrieb | Ereignisinferenz aus Zigbee-Metadaten (ZLeaks, ZPA, Chen) und IP-Signaturen (PINGPONG, IoTAthena) ist etabliert; kontinuierlicher Betrieb mit Negativverkehr bei PINGPONG und BehavIoT vorhanden; für Zigbee fehlen Kennzahlen je Beobachtungszeit und Latenz (Lückenmatrix G2) | Strombetrieb auf Zigbee mit Fehlalarmen je Stunde und Latenz, Ereignisebene statt Fensterebene, dieselbe Population über Positionen | Problem B: Kandidat → R1 → LR → B1_trigger; A3-Tabelle; Fusion strict/fallback; Cross-Run-Falten, Holdout, Stresstest | `dedup/`, `a3/`, `fusion_a1a3/`, `ff1_positionen.csv`, GEN/COMBI | A1 0,807, 0,465 FA/h, Latenz 4,6 s; A3 0,975, 0,25 s; Fusion 0,987 [E]; GEN 6/10 bzw. 9/9, COMBI 7/11 bzw. 11/11 [U, klein] | keiner mehr rechenbar; Thesis-Text; Design-Leakage und Holdout-Berührungen offen benennen | Ereignisebene mit Zeitnenner auf Zigbee und auf zwei IP-Pfaden derselben Meldekette, mit vorab festgelegter Fusion. Kein neues Verfahren |
| **FF1.1** Grenzen durch Mehrdeutigkeit, ausbleibende Meldungen, Hintergrund, Verarbeitung | Zustandsmehrdeutigkeit binärer Ereignisse bekannt (ZLeaks, ZPA, HoMonit-Zustandsbit); Fehlerquellen nur qualitativ genannt (HoMonit, IoTGaze); Fehlerquellentrennung fehlt (G3) | Quantitative Trennung: Information im Metadatenstrom (Signatur, Zustand) gegen Verarbeitung (Segmentierung R1, Klassifikator, B1) | Stufenbilanz; Strata Zustand × Haltezeit × zweiter Frame; Primärsignatur; Poll-Überlappung; Sensitivität B1/D6; Statusreport-Periodik | `ff1_stufen*.csv`, `ff1_zustand_haltezeit*.csv`, `ff1_primaersignatur.csv`, `ff1_haltezeit5*.csv`, `ff1_sensitivitaet_*.csv`, `phase2/sr_*.csv` | Primärsignatur identisch 49/49/49; Schließen bei aktivem Zustand 9/27 vs. 21/22; alle Baseline-Fehlalarme ein Mechanismus (2-h-Report, 7 201,3 s); B1 untere Grenze kritisch; GEN/COMBI zeigen denselben Fehler (4/4 Schließen als shock) [E, Mechanismus U] | Kausalaussage Zustand vs. Haltezeit (konfundiert) nicht möglich; Verlustfälle an Zielen in E0 nicht vorhanden (0/117) | Belegter Mechanismus: absoluter Zonenstatus plus induzierte Erschütterung macht die Richtung des Wechsels im Funk unsichtbar; Periodik als einzige Hintergrundfehlerquelle. Das ist der stärkste FF1-Befund |
| **FF1.2** Positionen, Pfade, Voraussetzungen | Mehrkanal- und Positionsvergleiche existieren (IoTBystander, Peek-a-Boo, Anagnostopoulos), aber nicht dieselbe Sensormeldung an Funk und beiden IP-Pfaden eines Hubs mit gemeinsamer Referenz (G4) | Was trägt welcher Pfad, was aggregiert der Hub, was ist nur unter Voraussetzung (Client, App) sichtbar | Positionsvergleich auf gemeinsamen Mengen; A2-Generatoren; A3-Tabelle; Fusionen | `ff1_positionen.csv`, `a2/`, `a3/`, `fusion_*` | A2 ereignisgekoppelt nur mit App (79/79 vs. 0/118), Güte 0,37–0,48; A3 nur mit Client, 0,975; API-Empfang 0,107 s nach dem Frame [E] | Konfundierung Konfiguration ↔ Aufnahmemonat; eine Installation | Bedingte Beobachtbarkeitsmatrix (Position × Voraussetzung × Information) für eine reale Meldekette. Übertragbar als Methode, nicht als Zahl |
| **FF2** Korrespondenzen A1 ↔ A3 feststellbar; Einfluss Qualität und Vorstufenfehler | Konsistenzprüfung über Kanäle ist Stand der Technik (HoMonit, IoTGaze, CP-IoT, HAWatcher, IoTBystander); Event-Loss braucht dort Plattformlogs oder aktive Angriffe (L3) | Was ein rein metadatenbasierter, ereignisgetriggerter Abgleich am lokalen Pfad aussagen kann, wenn Nichtbeobachtung, Nichtzustellung und Pfadzustand getrennt referenziert sind | IDS0/IDS0_naiv/IDS1, kausale Paarung, dreiteilige Referenz (Sensormeldung, Zustellung, Pfad), 14 Kategorien | `e0_*.csv`; E7, E1 [G] | E0: IDS0 = IDS1 (804 Entscheidungen), 15 Alarme, alle erklärt [I, T, E] | **reale Nichtzustellung (E7)**; ohne sie ist FF2 auf E0 ein Null-Ergebnis plus FF2.3 | Begrenzt auf: Aussagegrenzen des A1↔A3-Abgleichs mit disjunkter Fehlerbilanz und legitimer Nichtzustellung als Prüffall. Kein Angriffsnachweis, kein neues Prinzip |
| **FF2.1** passiv erkennbare Einschränkungen der Beobachtung | Pfadindikatoren und Störungen bekannt (Dash, Boranbay, Lara), Counter-Lücken als Verlustindiz (Sadikin, HAWatcher ohne Nachweis) (G10) | Welche Störungen sind am eigenen Beobachter aus Metadaten erkennbar, mit welcher Latenz, mit welchen Fehlauslösungen | `zustand.py`: 8444-SYN-Alter, Fehlerschleife, eth0-Stille, Counter-Sprung | `e0_indikatoren*.csv`, `e0_counter_spruenge.csv` | Fehlauslösung nur Startphase und ein Zustellburst; 11 Counter-Sprünge = GT; Funkverlust nur rückblickend; Verfall in B-LONG erkannt [E] | Latenz bei realem Stopp und Verfall (E1/E7) [G]; G1 | Beobachtbarkeitsmatrix „Störung × Position × Latenz × Rückblick“; Funkverlust als prinzipiell nur retrospektiv erkennbar |
| **FF2.2** Wirkung der Beobachtungsqualität auf Alarme, Erkennung, Enthaltung | Enthaltung und dreiwertige Monitore seit Langem bekannt (Pietraszek, Bauer, Taleb, van der Aa, Pegoraro) (L4) | Ob die konkrete, passiv hergeleitete Enthaltungsbedingung Alarme vermeidet oder reale Nichtzustellungen verdeckt, auf denselben Referenzen | IDS1 gegen IDS0 und IDS0_naiv | `e0_zusammenfassung.csv`; E7 [G] | Null-Ergebnis auf E0: keine Entscheidung unterscheidet sich [E] | **E7**; Bewertungsregel K-1 (siehe Abschnitt 3.4) | Belegbarer Trade-off: dieselbe Regel, die alle E0-Fehlalarme unberührt lässt, enthält sich im einzigen realen Nichtzustellungsfall. Als negatives Ergebnis wertvoll, falls E7 es bestätigt |
| **FF2.3** Vorstufenfehler gegen Referenzereignisse | Fehlerfortpflanzung bekannt (Khan, HoMonit, IoTGaze), aber ohne Oracle-Lauf auf identischer Population (G9) | Zerlegung auf identischer Ereignismenge: A1 fehlt, A1 falsche Klasse, A3 fehlt/unknown/außerhalb, Endurteil | vier Zellen Oracle/Classifier × Oracle/Detektor; disjunkte Fehlerbilanz | `e0_fehlerbilanz.csv`, `e0_zusammenfassung.csv` | 98/16/2/1; 14 Alarme nur durch A1-Fehlalarme, 1 durch A3-unknown; Klassenfehler ändern keine Entscheidung [E] | E0 ist In-sample für die A3-Tabelle (81 unknown, 79 in Baselines); Verlustfälle an Zielen fehlen | Methodischer Beitrag: Vierfelder-Oracle-Anordnung mit disjunkter Ursachenbilanz, auf andere zweistufige Erkenner anwendbar |

**Hinterfragung „adressiert die Methode den Bedarf oder ein ähnliches Problem?“**
- FF1, FF1.1, FF1.2: Methode und Bedarf passen. Der Bedarf ist nicht „neues Verfahren“, sondern Kennzahlen je Zeit, Fehlerquellentrennung und Positionsvergleich auf einer Population. Genau das liegt vor.
- FF2: Die Methode adressiert den Bedarf nur zur Hälfte. Der Abgleich selbst ist, wie unten gezeigt, auf E0 identisch mit der FF1-Fusion. Neu sind allein die Referenztrennung (Zustellung, Pfad), der Qualitätsarm und die Oracle-Zellen. Ohne E7 untersucht FF2 ein technisch ähnliches Problem wie FF1 unter anderem Namen.
- FF2.2: Die Frage ist auf E0 nicht beantwortbar, weil die Enthaltungsbedingung dort nie eintritt. Das ist kein Fehler des Designs, aber es macht E7 zur Pflicht.
- „Andere Hardware oder API“ ist keine Lücke. Die Lücken G2, G3, G4, G9, G10 der Lückenmatrix sind mit den Originalstellen begründet [Lit]; L1 bis L5 des FF2-Berichts sind als Neuheit widerlegt und werden hier nicht beansprucht.

---

## 2. A1/A3-Architektur kritisch

### 2.1 A1 als Ausgangspunkt

**Rechtfertigung.** Die Frage von FF2 ist, ob eine beobachtete Funkmeldung lokal zugestellt wurde. Die Funkseite ist die einzige Seite, die ein Betreiber ohne Client sehen kann, und sie liegt kausal vor der Zustellung. Ein Abgleich, der von A1 ausgeht, ist deshalb für diese Frage die natürliche Richtung. Die umgekehrte Richtung (A3 ohne A1) beantwortet eine andere Frage (Zustellung ohne beobachtete Funkmeldung) und ist nach dem Code kein Alarmfall; das ist korrekt, weil A3-ohne-A1 in E0 ausschließlich induzierte Erschütterungen (R1), Rückstellungen, Fehlerantworten und Systemmeldungen sind [V].

**Prinzipiell nicht erkennbar:**
1. Sensorereignisse ohne Funkframe am Sniffer (Verlust, Reichweite, Kanalwechsel): unsichtbar für A1 und damit für das IDS; nur rückblickend über Counter-Sprung oder über eine A3-Zustellung ohne A1 erkennbar. In E0 gab es an den 117 Zielen keinen solchen Fall; die beiden Fälle in E-W-D run01 sind Folgemeldungen.
2. Zustellungen ohne A1-Alert, weil A1 das Ereignis als idle sieht oder B1_trigger es unterdrückt: 2 von 117 auf E0, beide B1 [V]; GEN 0 von 10 verpasst, COMBI 0 von 11.
3. Fehlzustellungen mit richtiger Nutzlastgröße (Inhalt falsch, Größe tabellenbekannt): per Konstruktion unsichtbar. Dass A3 nur Metadaten sieht, ist hier eine echte Grenze.
4. Nichtzustellung bei fehlendem A1-Alert: doppelt unsichtbar.

**Wirkung von A1-Fehlern auf FF2 [V].** Falsche A1-Klasse (16 von 117 Zielen) ändert keine IDS-Entscheidung, weil IDS0/IDS1 klassenagnostisch sind; sie erscheint nur als Spalte `klassenkonflikt`. Das ist zugleich Robustheit und Informationsverlust: das IDS kann nicht sagen, welches Ereignis zugestellt wurde. A1-Fehlalarme (Statusreports) erzeugen alle 14 unbegründeten Alarme; A1-Fehlen (2) nimmt Fälle aus der Entscheidungsmenge. Die FF2.3-Bilanz erfasst beides disjunkt.

**Durch Referenzpopulation oder Logik ausgeschlossen:** (a) 3 zeitunsichere Ziele; (b) Rückstellungen und induzierte Erschütterungen sind im Oracle Roots ohne Alert, die Zustellung von Rückstellungen wird also nie geprüft; (c) Candidate Recall von A1 ist tautologisch 1,0, weil der Referenzanker selbst ein 52-B-Frame ist: ein echter A1-Verlust an einem Ziel kann in E0 nur auftreten, wenn der Frame fehlt, und dann fehlt auch der Anker. Diese drei Punkte gehören in die Thesis als Geltungsgrenzen; G2 macht (c) sichtbar.

**Reicht die bidirektionale Abdeckungsanalyse?** Ja. Eine andere Architektur (A3-getriggert, symmetrisch) würde die Frage ändern und erzeugt in E0 nur Treffer auf Folgemeldungen und Fehlerantworten. G2 genügt, um den Blindfleck zu quantifizieren; er ist auf E0 nahezu leer.

### 2.2 A3 als zweite Beobachtungsposition

**Wissenschaftlicher Nutzen.** A3 ist die einzige passiv sichtbare Spur der Zustellung an die eigene Anwendung in diesem Hub. Ihre Güte als Stellvertreter der Zustellung ist messbar: 232/232 Zigbee-Reports mit API-Zustellung, Nutzlasttabelle 0,975, Block beginnt 0,15 s vor dem Klartextempfang, Gegenbeispiele 1785 B (Verschmelzung) und 1630 B (Fehlerantworten ohne Zustellung). Der Nutzen ist also nicht „A3 ist eine zweite Evidenz“, sondern „wie gut ist ein TLS-Metadatenmuster als Zustellnachweis, und wo bricht es“. Beide Literaturberichte sagen dasselbe [Lit]; ich stimme zu.

**Aussagen, die nur wegen des eigenen Clients gelten:** die Existenz von A3 überhaupt; die 8444-Takte (31,31 s, 30-s-Timeout); die Fehlerschleife 1,33 s; die Nutzlasttabelle; die Pfadindikatoren. Ohne Client gibt es keinen lokalen Pfad; FF2 ist dann nicht anwendbar. Das steht in der Einleitung („nicht ohne Weiteres als Position eines externen Angreifers verfügbar“) und muss auch für den Betreiber ausgesprochen werden: Ein Betreiber ohne eigenen Long-Poll-Client hat keine Sicht A3.

**Separater Monitor ohne Anwendungszugriff.** Im Testbed sind Client und Messpunkt derselbe Pi. Als Forschungsmodell ist ein Monitor, der den eigenen TLS-Verkehr nur als Metadaten sieht, plausibel in drei Fällen: der Monitor sitzt auf einem Router oder einer Appliance ohne Client-Zertifikat; der Client ist eine Fremdanwendung (App, Integrationsplattform), die man nicht instrumentieren kann oder darf; der Monitor soll vom Zustand der Anwendung unabhängig sein. Der dritte Fall ist der schwächste, weil die Anwendung genau das ist, dessen Versorgung geprüft wird. Die Thesis sollte den ersten und zweiten Fall als Modellannahme nennen und keine Unabhängigkeit behaupten, die nicht existiert.

**Warum Metadaten statt Klartext?** Ehrliche Antwort: Der Klartext des Clients ist der bessere Zustellnachweis und wird deshalb als Referenz benutzt. Metadaten sind nur dann die richtige Eingabe, wenn der Monitor den Klartext nicht hat (siehe oben). Die Arbeit misst, was man ohne Klartext verliert: das ist der 1785-B-Fall, der 1630-B-Fall und die Klassenunschärfe. Dieser Verlust ist das Ergebnis, nicht ein Nachteil, der versteckt werden muss.

**Übertragbare Eigenschaften von A3:** Push- oder Long-Poll-Kanäle über TLS mit nachrichtenspezifischen, stabilen Nutzlastgrößen gibt es in vielen Hubs und Clouds (HTTP long poll, Websocket, MQTT über TLS). Übertragbar sind: Meldungsart aus Nutzlastgröße, Zustellnachweis als Abweichung vom Leerlaufzyklus, Verschmelzung bei zyklischen Verbindungen, Fehlerantworten als Verkehr ohne Zustellung, Abonnementverfall als legitime Nichtzustellung. **Nur Bosch-spezifisch:** die konkreten Größen (1004, 1006, 1037, 1054, 1060, 781, 1630), 30-s-Timeout, 24-h-Verfall, 5-min-Inaktivität, Fehlercode −32001, der eigene curl-Client ohne Erneuerung.

### 2.3 FF1-Fusion gegen FF2-IDS: der zentrale Punkt

**Befund [V].** Auf E0 ist IDS0 das Residuum der FF1-Fusion `strict`: dieselben Roots, dieselben A3-Kandidaten, dieselbe Paarung in 141 von 143 Fällen, und `IDS0 = alarm` genau dann, wenn A1 einen Alert ausgibt und `strict` keinen. Die 14 Fälle, in denen `strict` wegen A3 restore schweigt, zählt IDS0 als konsistent. IDS0_naiv unterscheidet sich auf E0 in einem einzigen Fall (1785 B). IDS1 unterscheidet sich in keinem.

**Was FF2 damit auf E0 nicht Neues zeigt:** dass A1-Alerts ohne A3 vorkommen und welche das sind, steht bereits in `fusion_a1a3/zusammenfassung.csv` (fallback 14 Fehlalarme) und `a3_ohne_root.csv`.

**Was FF2 trotzdem Neues fragt und beantwortet:**
1. Die Bewertung ist eine andere. FF1 bewertet die Klasse eines Alerts gegen das Label; FF2 bewertet eine Konsistenzentscheidung gegen drei getrennte Referenzen (Sensormeldung, Zustellung, Pfad). Erst diese Referenztrennung erlaubt die Aussagen „Alarm ohne Sensormeldung“, „Alarm trotz Zustellung“, „Enthaltung bei gestörtem Pfad“. Das ist neu gegenüber FF1 und Kern von FF2.2/FF2.3.
2. Die Oracle-Zellen gibt es in FF1 nicht; FF2.3 ist auf E0 vollständig beantwortet und das belastbarste FF2-Ergebnis.
3. Der Qualitätsarm und die Zeitlogik (kausale Entscheidungszeit, Indikatoren) sind neu, aber auf E0 inhaltsleer.
4. Die eigentliche FF2-Frage (ausbleibende Zustellung bei bestehender Funkmeldung) ist auf E0 nicht vorhanden; sie entsteht nur in E7.

**Urteil.** FF2 ist als eigener Untersuchungsblock gerechtfertigt, wenn E7 durchgeführt wird und die Thesis die Identität IDS0 ≡ strict-Residuum ausspricht. Dann ist FF2 die Frage „was bedeutet das Fehlen des A3-Nachweises, und wann darf man es beurteilen“, aufgesetzt auf die FF1-Fusion, mit eigener Referenz und eigenem Prüffall. Ohne E7 müsste FF2 als Erweiterungskapitel der Fusionsbewertung (FF2.3 und Indikatoren) geführt werden; dann wären FF2 und FF2.2 in der Einleitung zu schwach beantwortet. **Kleinste Korrektur:** ein Absatz und eine Tabelle in der Methode („IDS0 verwendet die Paarung der FF1-Fusion mit erweitertem Fenster; neu sind Referenz, Ausgänge und Qualitätsarm“), plus E7. Keine Architekturänderung.

### 2.4 Was die IDS-Entscheidung tatsächlich stützt

| Aussage | stützt das IDS sie? | Begründung |
|---|---|---|
| zeitlich passende bekannte A3-Signatur | ja | das ist die Definition von `konsistent` (IDS0, IDS1) |
| übereinstimmende Ereignisklassen | nur als Spalte | `klassenkonflikt`, geht nicht in den Ausgang ein; 29 Konflikte, alle A1-Fehler |
| tatsächlicher Empfang durch den Client | nein | nur die Referenz (Klartext) weiß das; das IDS sieht ein Muster, 1785 B zeigt die Lücke |
| erwartbare Zustellung bei gültigem Abonnement | nur näherungsweise | `a3_pfad = aktiv` sagt „Client baut Verbindungen auf“, nicht „Abonnement gültig“; der Verfall ist erst an der Fehlerschleife erkennbar, also mit Latenz |
| ausgebliebene Zustellung | nein | der Ausgang `alarm` bedeutet „kein Zustellnachweis“; alle 15 E0-Alarme sind keine Nichtzustellungen |
| sicherheitsrelevante Abweichung | nein | legitime Ursachen (Statusreport, Verfall) sind nicht von anderen unterscheidbar |
| nachgewiesener Angriff | nein | kein Angriff im Design, keine Ursachenzuordnung |

**Anpassung:** Der Ausgang `alarm` sollte in der Thesis „ohne Zustellnachweis“ heißen, nicht „Nichtzustellung“ oder „Inkonsistenz“. Der Code bleibt unverändert; nur die Sprache wird präzise. Die Spezifikation v1 formuliert das schon in Abschnitt 1; die Einleitung spricht von „Inkonsistenzen“, das ist zu stark.

---

## 3. Bisherige Analysen und Ergebnisse: was lernen wir?

| Thema | 1 systemspezifischer Messwert | 2 beobachteter Fehlermechanismus | 3 methodisch übertragbare Erkenntnis | 4 Hypothese für andere Systeme | 5 noch nicht belegte allgemeine Behauptung |
|---|---|---|---|---|---|
| Kandidatenbildung, Klassifikation, Nachverarbeitung (A1) | 52-B-Frame, 13 Merkmale, 0,807, 37/64 FA, 0,465/h | Schließen bei aktivem Erschütterungszustand ohne zweiten Frame → shock (9/27); 5-s-Stufe nur über Poll-Überlappung; B1-Fenster an der Rückstellgrenze | Fehler nach Stufe trennen (Kandidat, Klasse, Nachverarbeitung) und nach Stratum (Zustand) berichten; Candidate Recall tautologisch, wenn der Anker aus demselben Strom stammt | Geräte, die einen absoluten Mehrbit-Zonenstatus melden und deren Bewegung einen zweiten Sensor auslöst, zeigen dieselbe Richtungsunschärfe | „Zigbee-Metadaten erlauben Ereignisrekonstruktion mit 80 %“ (eine Installation, ein Gerät je Typ) |
| Positionen A1/A2/A3 | A2 0,37–0,48 nur mit App; A3 0,975; Fusion 0,987 | Cloud-Pfad ist nur bei verbundener App ereignisgekoppelt; lokaler Pfad trägt die Meldungsart in der Größe | Beobachtbarkeit je Position als Matrix Position × Voraussetzung × Information; Fusion vorab festlegen | Hubs, die lokale Clients per Push/Long-Poll bedienen, liefern am lokalen Pfad mehr als am Cloud-Pfad | „lokale Pfade sind generell informativer“ |
| Holdout, Stresstest | GEN 6/10 bzw. 9/9; COMBI 7/11 bzw. 11/11 | derselbe Mechanismus (4/4 Schließen als shock) | kleiner Holdout eignet sich zur Mechanismusbestätigung, nicht zur Leistungsmessung; Wilson-Intervalle berichten | – | jede Prozentzahl aus GEN/COMBI als Leistung |
| E0 IDS0/IDS0_naiv/IDS1 | 143 Entscheidungen, 15/14/15 Alarme, 0 Enthaltungen | alle Alarme = A1-Statusreports (14) + 1785 B (1) | Null-Ergebnis mit disjunkter Ursache ist ein Ergebnis: ein qualitätsbewusster Arm ändert im Normalbetrieb nichts, wenn die Indikatoren an Normalbetrieb kalibriert sind | – | „IDS1 reduziert Fehlalarme“ (nicht gezeigt, E0 identisch) |
| Oracle × Classifier | 117/117; 143 vs. 117; 98/16/2/1 | Fehlalarme kommen ausschließlich aus A1; Klassenfehler sind für die Entscheidung folgenlos | Vierfelder-Oracle-Anordnung mit festen Nennern | andere zweistufige Erkenner: Vorstufenfehler teilen sich in entscheidungsrelevante und -irrelevante | – |
| Periodische Statusreports | 7 201,3 s, Zählerneustart, 52 B, 21 Fälle | identische Signatur wie Erschütterung; nur rückblickend (Rückstellspur 66/67 vs. 0/20) trennbar | Supervisions- oder Heartbeat-Berichte sind in metadatenbasierten Erkennern die strukturelle Fehlalarmquelle; ihre Periodik ist passiv messbar | Geräte mit Supervisionsintervall erzeugen periodische ereignisfreie Frames gleicher Länge wie Ereignisse | „ein Periodikfilter löst das“ (nicht evaluiert, Freeze) |
| A3-Nutzlastmehrdeutigkeit | 1785 = 1004 + 781 bei Zyklusphase 1,04 s (28/28) | Verschmelzung zweier Antworten in einem Block bei zyklischer Verbindung | Größenbasierte Signaturen brechen an Zyklusgrenzen; Phase relativ zum Zyklus ist ein notwendiges Kontextmerkmal | jeder Long-Poll/Keep-alive-Kanal mit periodischen Antworten | – |
| Funklücken, Beobachtungsqualität | 11 Sprünge = GT; Lückenlatenz 0,5–479 s; Fehlauslösung 3,1 s | Counter nur in Datenframes → Verlust erst beim nächsten Datenframe sichtbar; Zustellbursts täuschen die Fehlerschleife | Rückblickende Indikatoren dürfen nicht als zeitgerechte Qualität am Entscheidungszeitpunkt gezählt werden | Funkverlust ist in Polling-Netzen ohne Datenframes zwischen Ereignissen prinzipiell nicht rechtzeitig erkennbar | „IDS1 erkennt Funkverlust“ |
| Klassenkonflikte, Ereignisse ohne A1-Alert | 29 Konflikte, 2 A1-Fehlen | Konflikte = A1-Fehler (shock↔close, shock↔restore); Fehlen = B1 | Klassenkonsistenz als Sicherheitsmerkmal ist wertlos, solange die Vorstufe die Klassen verwechselt | – | „Klassenabgleich erhöht Sicherheit“ (V2) |

**Einschränkungen, die die Aussagen begrenzen (alle offen zu benennen):** Entwicklungsdaten für alle Schwellen und Tabellen (In-sample); Design-Leakage in FF1 (Variante und Hauptmodell nach OOF gewählt); Holdout dreimal berührt; n = 10 und 11 für GEN/COMBI; Konfundierung Zustand ↔ Haltezeit und Konfiguration ↔ Monat; Referenzanker aus demselben Funkstrom (tautologischer Candidate Recall); keine Verlustfälle an Zielen; ein Gerät je Typ, eine Firmware, ein Bediener; Ereignisse innerhalb eines Runs abhängig (festes Raster).

---

## 4. Geplante Ergänzungen, unabhängig bewertet

| Vorschlag | notwendig? | adressiert | Erkenntnisgewinn | schon abgedeckt? | mit vorhandenen Daten? | Aufwand | mögliches negatives Ergebnis | methodisch korrekt? | mein Urteil |
|---|---|---|---|---|---|---|---|---|---|
| **E7** Abonnementverfall | **ja** | FF2, FF2.2, L3/L4 | einziger realer Nichtzustellungsfall; Kosten der Enthaltung; Verhalten des Hubs bei Verfall (dokumentiert, aber nicht belegt) | nein (B-LONG hat keine Ereignisse im Verfall) | nein, 2 Aufnahmen | 2 × 24 h Vorlauf, 2 × 25 min, Skripte 6–8 h | H7-b widerlegt: Zustellung trotz Fehlerantworten → IDS1-Enthaltung dort unbegründet, IDS0-Alarme falsch; ebenfalls ein Ergebnis | ja, wenn Kategorie K-1 vorab festgelegt ist | **P0** |
| **E1** Client-Stopp | nein | FF2.1 Latenz, FF2.2 Enthaltung | gering: Stopp ist per 40-s-Regel trivial erkennbar, Enthaltung konstruktionsbedingt; nur die Latenzmessung ist eine Zahl | teilweise: E7 enthält den Stopp und Neustart des Clients beim Re-Subscribe, also eine E1-Phase | nein | 2–3 × 20 min plus Skripte | keines, das das Design ändert | ja | **P2**: nur ein Lauf (SIGKILL) falls Zeit; E7-Zeitlinie so anlegen, dass Stopp und Neustart ausgewertet werden |
| **G1** Path-only-Baseline | sinnvoll | L6 (stärkster Gutachtereinwand), FF2.1 | trennt „Pfadstörung erkannt“ von „Ereignis zugeordnet“; Latenzvergleich | teilweise: Zeitanteile auf E0 vorhanden; Phasenlatenz fehlt | E0 sofort, Störphasen erst mit E7 | 6 h | Pfadmonitor erkennt E7 und Stopp vollständig; der Abgleich fügt nur die Ereignisliste hinzu. Das ist zu erwarten und zu berichten | ja, mit getrennten Aufgaben; kein Gleichstand konstruieren | **P1**, klein halten (eine Tabelle, eine Abbildung) |
| **G2** bidirektionale Abdeckung mit Populationsbilanz | sinnvoll | L6, FF2.3, Geltungsgrenzen | macht die Ausschlüsse sichtbar: 120 → 117 → 143 Entscheidungen; A3-ohne-A1 = 0 an Zielen (tautologisch), 39 Folgen (R1), 2 A1-Fehlen mit A3 | **weitgehend ja** [V]: alle Zahlen stehen in `e0_*`, `a3_ohne_root.csv`, `events_anker.csv` | ja | 3 h (eine Tabelle, Tests) | Blindfleck ist leer; das ist ehrlich zu berichten, kein Befund | ja; der Bericht überschätzt den Blindfleck („möglicherweise übersehen“), die Daten sagen: an referenzierten Zielen nicht | **P1**, als Tabelle, kein eigenes Skript-Paket |
| Zusatzkennzahlen: Enthaltung bei bestätigter Nichtzustellung | **ja** | FF2.2 | ohne sie ist das E7-Ergebnis per `referenz.kategorie` immer `enthaltung_korrekt` | nein | ja (aus gespeicherten Referenzspalten) | 1 h | – | ja, als Zusatzkennzahl ohne v1-Änderung | **P0** |
| Entscheidungsabdeckung, Alarm- und Enthaltungskosten | sinnvoll | FF2.2 | Abdeckung = 115/117 ist schon ableitbar; „Kosten“ nur als Zählung, kein Kostenmodell | teilweise | ja | 1 h | – | nur, wenn „Kosten“ als Anzahl verdeckter Fälle definiert ist | **P1**, in G2-Tabelle |
| Ursachen der Vorstufenfehler | erledigt | FF2.3 | Phase 2 (Statusreports, +781 B) | ja | – | 0 | – | – | abgeschlossen |
| **V2** Klassenkonsistenz | nein | L7 | keiner: alle 29 Konflikte sind A1-Fehler [V] | ja | – | – | – | – | **Verwerfen** |
| **E2** synthetische Entfernung von A3 | nein | FF2.2 | zeigt nur, dass IDS0 ohne A3 alarmiert (tautologisch); kein Pfadzustand ändert sich | ja (Code getestet) | ja | 0 | – | als Experiment nicht aussagekräftig | **Verwerfen** als Thesis-Experiment; als Testfall behalten |
| **E4** Sniffer-Stopp | nein | FF2.1 | Funkverlust ist nur rückblickend erkennbar; das ist schon belegt | ja | – | – | – | – | **Verwerfen** |

**Widerspruch zu den Literaturberichten:** Der FF2-Bericht stuft E1 als Pflicht ein. Ich halte E1 für entbehrlich, weil der Client-Stopp beim Re-Subscribe in E7 ohnehin stattfindet und die Enthaltung bei inaktivem Pfad per Konstruktion eintritt. G2 wird im Bericht als Blindfleck-Analyse beschrieben; die Daten zeigen, dass der Blindfleck an referenzierten Zielen leer ist. G2 bleibt sinnvoll, aber als Populationsbilanz, nicht als Entdeckungsinstrument.

---

## 5. Eigene Vorschläge (geringer Aufwand, hoher Nutzen)

1. **Identitätsnachweis IDS0 ≡ strict-Residuum als Methodentabelle** (1 h). Die Kreuztabelle aus dieser Prüfung in die Thesis: zeigt, dass FF2 keine neuen Parameter einführt und auf den eingefrorenen FF1-Entscheidungen aufsetzt. Verwandelt einen möglichen Vorwurf („FF2 ist FF1 mit anderem Namen“) in eine Stärke (keine Doppelmodellierung, keine Nachoptimierung).
2. **Präregistrierung der E7-Vorhersagen** (0,5 h). Vor der Aufnahme in `AUFNAHMEPLAN_E1_E7.md` festschreiben, was IDS0, IDS0_naiv und IDS1 in den drei Phasen ausgeben müssen (aus B-LONG ableitbar: Fehlerschleife → 1630-B-Blöcke alle 1,33 s → IDS0_naiv konsistent, IDS0 alarm, IDS1 nicht_entscheidbar). Das macht E7 zu einem konfirmatorischen Test; der einzige offene Punkt ist H7-b (Hub stellt nicht zu und liefert nicht nach).
3. **E1 in E7 integrieren** (0 h zusätzlich). Die Zeitlinie von E7 um `client_stop_requested/completed` und `client_restart_ready` beim Re-Subscribe ergänzen; die Stopp-Phase wird wie E1 ausgewertet (Latenz bis `inaktiv`, Entscheidungen im Stopp). Spart zwei bis drei Aufnahmen.
4. **Fenstersensitivität als Nebenprodukt** (0 h). Die zwei Fälle, in denen das asymmetrische IDS-Fenster anders paart als D6 (±0,5 s), sind die Sensitivität des Fensters; zusammen mit der Zyklusphasenanalyse begründen sie [−0,5; +1,5] s ohne weitere Rechnung.
5. **Ausgangssprache „ohne Zustellnachweis“** (Text). Siehe 2.4.
6. **GEN/COMBI als Mechanismusbestätigung** (Text). Nicht „Holdout-Leistung 60 %“, sondern „der im Entwicklungssatz identifizierte Mechanismus (Schließen ohne zweiten Frame → shock) tritt im Holdout 4/4 und im Stresstest 4/4 auf; A3 und Fusion bleiben vollständig“. Das ist die ehrliche und stärkere Aussage bei n = 10.
7. **Tautologie des Candidate Recall benennen** (Text, G2-Tabelle). Der Referenzanker ist ein 52-B-Frame; A1-Verlust an Zielen ist in E0 unbeobachtbar. Gehört in die Geltungsgrenzen.
8. **Nichts Neues modellieren.** Kein Periodikfilter, keine Regel gegen den 1785-B-Fall, kein Burst-feste Fehlerschleife. Alle drei sind als Grenzen dokumentiert; eine Korrektur an E0 wäre Nachoptimierung.

Eine größere Änderung halte ich nicht für nötig. Der einzige Nachweis, der ohne neue Aufnahme nicht möglich ist, ist die reale Nichtzustellung; dafür reicht E7.

---

## 6. Generalisierbarkeit: A bis E

| Erkenntnis | A bekanntes Prinzip | B eigene Beobachtung (Testbed) | C übertragbarer Mechanismus (bedingt) | D methodischer Beitrag | E empirisch generalisiert |
|---|---|---|---|---|---|
| Informationsverfügbarkeit je Position | Positionsvergleiche existieren [Lit] | A2 nur mit App; A3 nur mit Client; A1 ohne Schlüssel | lokaler Push-Pfad trägt Meldungsart in der Größe, Cloud-Pfad hängt am App-Zustand: gilt für Hubs mit lokaler Push-API | Matrix Position × Voraussetzung × Information × Latenz auf einer Population | nein |
| Grenzen metadatenbasierter Rekonstruktion | Zustandsmehrdeutigkeit bekannt (ZLeaks, ZPA) | Primärsignatur identisch; 9/27 bei aktivem Zustand; 4/4 in GEN/COMBI | absoluter Mehrbit-Zonenstatus plus gekoppelter Zweitsensor → Richtung nur aus Folgeverkehr und Zustand ableitbar (IAS-Zone-Geräte) | Strata nach Zustand und Haltezeit mit Beleg | nein |
| Hintergrundverkehr | Periodik als FP-Quelle bekannt (ZLeaks, GHOST) | 7 201,3 s, Zählerneustart, 21 Fälle, einzige Baseline-FP-Quelle | Supervisionsberichte gleicher Länge wie Ereignisframes: jedes Zigbee-Gerät mit Supervision | Rückstellspur als retrospektiver Trenner | nein |
| Fehlerfortpflanzung mehrstufig | Khan, HoMonit [Lit] | 98/16/2/1; Klassenfehler folgenlos | in klassenagnostischen Konsistenzprüfern wirken nur Vorstufen-Fehlalarme und -Ausfälle, nicht Klassenfehler | Vierfelder-Oracle mit disjunkter Bilanz | nein |
| Einseitige Ereignisauslösung | IoTBystander beidseitig [Lit] | A3-ohne-A1 an Zielen 0; Folgen 39; A1-Fehlen 2 | A1-getriggerte Abgleiche übersehen genau Vorstufenausfälle; Blindfleck ist durch Referenz quantifizierbar | Populationsbilanz Labels → Referenz → Entscheidungen | nein |
| Nichtbeobachtung vs. Nichtzustellung | CP-IoT braucht Logs [Lit] | Counter-Lücken, E-W-D run01; 1630 B ohne Zustellung | Verkehr ist kein Zustellnachweis, Stille ist keine Nichtzustellung; Referenz muss beide trennen | dreiteilige Referenz (Sensormeldung, Zustellung, Pfad) | erst nach E7, nur für diesen Hub |
| Qualitätsbewusste Enthaltung | Pietraszek, Bauer, Taleb [Lit] | E0 identisch; E7 erwartet: Enthaltung im realen Fall | ein an Normalbetrieb kalibrierter Qualitätsarm enthält sich genau dann, wenn der Pfad erkennbar gestört ist, also im Fall, den man sehen will | Kategorien mit „Enthaltung bei bestätigter Nichtzustellung“ | nein |
| Zusatzinformation ereignisbezogener Korrelation | offen (L6) | G1 geplant | der Pfadmonitor sagt „gestört seit t“, der Abgleich sagt „Meldung X ohne Nachweis“; Mehrwert ist Ereignisliste, nicht frühere Erkennung | getrennte Aufgabenmessung | nein |

**Zulässige bedingte Aussagen:** „In einem hub-basierten Zigbee-System mit IAS-Zone-Sensoren und lokaler Long-Poll-API gilt …“. **Unzulässig:** „Smart-Home-Systeme …“, „Zigbee-Metadaten erlauben …“ ohne Bedingung, jede Prozentzahl als Eigenschaft der Methode. Andere Forscher können aufbauen auf: der Vierfelder-Anordnung, der Referenztrennung, der Beobachtbarkeitsmatrix und den benannten Mechanismen als Hypothesen für ihre Geräte.

---

## 7. Gesamturteil

1. **Konzept sinnvoll und ausreichend?** Ja für FF1 ohne Einschränkung. Ja für FF2 unter der Bedingung E7 und der ehrlichen Positionierung als Bewertung der Aussagegrenzen des A1↔A3-Abgleichs.
2. **IDS-Architektur geeignet für FF2?** Ja. Sie ist minimal, parameterfrei gegenüber FF1 (nur Fenster und Indikatoren) und referenzgetrennt. Ihre Grenze ist die Semantik des Ausgangs; die ist zu benennen, nicht zu ändern.
3. **Liefert FF2 zusätzliche Erkenntnis gegenüber FF1?** Auf E0 nur über FF2.3 (Oracle-Zellen, Fehlerbilanz) und die Indikatoren. Die Konsistenzentscheidung selbst ist auf E0 identisch mit dem Fusionsresiduum. Zusätzliche Erkenntnis entsteht durch die Referenztrennung und in E7.
4. **E1/E7 aussagekräftig genug?** E7 ja als Existenznachweis und Mechanismustest (n = 2, konfirmatorisch, Vorhersagen vorab); nicht als Ratenmessung. E1 bringt wenig; in E7 integrieren.
5. **Nur systemspezifisch:** alle Nutzlastgrößen, Takte, Fristen, Fehlercodes; alle Prozentzahlen; die Fehlalarmrate je Stunde; die Indikatorschwellen.
6. **Belastbar formulierbar:** die vier Mechanismen (Zustandsunschärfe, Supervisionsperiodik, Zyklusverschmelzung, Verfall als legitime Nichtzustellung) als bedingte Aussagen; die Methode (Vierfelder-Oracle, dreiteilige Referenz, Beobachtbarkeitsmatrix); das Null-Ergebnis von IDS1 auf Normalbetrieb mit der Erwartung, dass sich die Regel im realen Fall enthält.
7. **Zwingend zu ändern:** Bewertungsregel K-1 vor E7 festlegen (Zusatzkennzahl); E7 durchführen; Identität IDS0 ≡ strict-Residuum und Ausgangssprache „ohne Zustellnachweis“ in die Thesis; Geltungsgrenzen (Tautologie des Candidate Recall, Ausschlüsse, In-sample).
8. **Sinnvoll, nicht notwendig:** G1, G2 als Tabellen; Präregistrierung; E1 als Einzellauf; Fenstersensitivität als Notiz.
9. **ChatGPT-Vorschläge:** übernehmen: E7, G1 (klein), G2 (als Bilanz), Zusatzkennzahl Enthaltung bei Nichtzustellung, getrennte Nenner. Nicht übernehmen: E1 als Pflicht, V2, E4, „Kosten“ als Modell. Den Berichten widerspreche ich in der Einschätzung des Blindflecks (leer an Zielen) und der Notwendigkeit von E1.
10. **Eigene Vorschläge:** Abschnitt 5, Punkte 1 bis 8.

---

## 8. Priorisierte Entscheidungstabelle

| Maßnahme | adressierte Lücke/FF | erwarteter zusätzlicher Erkenntnisgewinn | notwendige Evidenz | Aufwand | Priorität |
|---|---|---|---|---|---|
| Bewertungsregel K-1: Zusatzkennzahl `enthaltung_bei_nichtzustellung` aus gespeicherten Referenzspalten, in Spezifikation als Zusatz v1.1 dokumentiert | FF2.2 | macht die Kosten der Enthaltung messbar; sonst Null per Konstruktion | Definition vor E7, Test | 1 h | **P0** |
| E7, 2 Läufe, mit Stopp/Neustart-Phase (E1 integriert), Vorhersagen präregistriert | FF2, FF2.1, FF2.2, L3/L4 | einziger realer Nichtzustellungsfall; Hub-Verhalten bei Verfall; Latenz der Indikatoren | 2 Aufnahmen, Client-Log, Zigbee-GT, Zeitlinie | Skripte 8 h, Aufnahmen 2 × 25 min nach 24 h Vorlauf, Auswertung 4 h | **P0** |
| `run_e1e7.py` über `eval_holdout.werte_aus` mit Trockenlauf auf einem Entwicklungsrun; Entscheidung R3 (Ausschlusslisten) | Voraussetzung E7 | – | Trockenlauf byteidentisch zu E0 auf demselben Run | 6 h | **P0** |
| Thesis: Identität IDS0 ≡ strict-Residuum, Ausgangssprache, Geltungsgrenzen, Positionierung nach Literaturbericht | FF2, Einleitung | verhindert den Hauptvorwurf; präzisiert den Beitrag | Kreuztabelle aus dieser Prüfung | 3 h Text | **P0** |
| Thesis Kap. 5/5c neu: Methode und Ergebnisse FF1 vollständig, FF2 E0 | FF1, FF2 | ohne Text keine Arbeit | vorhandene CSV, Tabellen | 25–35 h | **P0** |
| G2 als Populationsbilanz-Tabelle (120 → 117 → 143; A3-ohne-A1; A1-Fehlen; Tautologie) | L6, FF2.3, Grenzen | Transparenz der Ausschlüsse; beantwortet Gutachtereinwand 2 | vorhandene Dateien | 3 h | **P1** |
| G1 Path-only-Tabelle: Zustandsintervalle je Phase, Latenz, Fehlauslösungen; Ereignisbezug daneben | L6, FF2.1 | beantwortet Gutachtereinwand 1 ehrlich | E0 sofort, E7-Phasen danach | 6 h | **P1** |
| GEN/COMBI als Mechanismusbestätigung mit Wilson-Intervallen formulieren | FF1.1 | ehrlichere und stärkere Aussage | vorhandene Dokus | 2 h Text | **P1** |
| Fenstersensitivität [−0,5; +1,5] s als Notiz (2 Paarungsabweichungen, Zyklusphase) | FF2 Methode | begründet den einzigen eigenen Parameter | aus dieser Prüfung | 0,5 h | **P1** |
| E1 als Einzellauf (SIGKILL) | FF2.1 Latenz | Signatur kill vs. term | eine Aufnahme | 2 h | **P2** |
| Phase-2-Analysen 5 (Funklücken), 4 (Rückstelltiming) | FF2.1, FF1.1 | Text für Grenzen | vorhandene Daten | 5 h | **P2** |
| Phase-2-Analysen 3, 6, 7, 8 | FF1.1, FF1.2 | gering | – | 9 h | **Verwerfen** (Zeit) |
| V2 Klassenkonsistenz | L7 | keiner, Konflikte sind A1-Fehler | – | – | **Verwerfen** |
| E2 als Thesis-Experiment | FF2.2 | tautologisch | – | – | **Verwerfen** (Testfall behalten) |
| E4 Sniffer-Stopp | FF2.1 | schon belegt (rückblickend) | – | – | **Verwerfen** |
| neue Regeln (Periodikfilter, Burst-feste Fehlerschleife, 1785-B-Regel) | – | Nachoptimierung | – | – | **Verwerfen** |

---

## 9. Minimaler technischer Abschlussplan (22.10. bis 23.11.2026, 33 Tage)

| Woche | Technik (max. 12 h/Woche) | Thesis-Text |
|---|---|---|
| 22.–28.10. | K-1 Zusatzkennzahl + Test (1 h); Entscheidung R3; `run_e1e7.py` mit Trockenlauf (6 h); E7-Skripte unter `scripts/pi/` und Präregistrierung (3 h); G2-Tabelle (3 h); **E7 Lauf 1 starten** (Client-Vorlauf ab Tag 5) | Kap. 5 Methode FF1 (Problem A/B, A3, Fusion) aus den vorhandenen Dokus |
| 29.10.–4.11. | E7 Lauf 1 auswerten; E7 Lauf 2; G1 mit E7-Phasen (6 h) | Kap. 5 Methode FF2 (Architektur, Referenz, Identität zu strict); Kap. 4 Sensorereignisse |
| 5.–11.11. | E7 Lauf 2 auswerten; Tabellen `.tex` für FF1 (Tabular-Writer) (4 h); optional E1-Einzellauf | Kap. 5c Ergebnisse FF1 (Stufen, Positionen, Strata, GEN/COMBI) und FF2 (E0, E7, G1, G2) |
| 12.–18.11. | nur Korrekturen; Reproduzierbarkeitslauf aller Tests; `zahlen.tex` neu erzeugen | Diskussion, Grenzen, Fazit; Grundlagen-Platzhalter; Widersprüche (Client, Holdout, Entwicklungssatz); Bib-Migration |
| 19.–23.11. | nichts Neues | Lektorat, Abgabe |

Risiken: E7 Lauf scheitert am Transportfehler (`set -e`) oder an geänderter Firmware → Wiederholung kostet einen Tag; deshalb Lauf 1 in Woche 1 starten. Fällt E7 ganz aus, bleibt FF2 auf E0 plus FF2.3 und wird als Erweiterungskapitel der Fusionsbewertung geschrieben; FF2.2 wird dann als „nicht beantwortbar im Normalbetrieb, Enthaltung nie ausgelöst“ berichtet.

**Fehlende Originalbelege, die vor der Abgabe zu prüfen sind:** die Bosch-Aussagen (24 h, 5 min, Long-Poll scheitert nach Verfall) sind am Hersteller-Repository belegt; die Literaturaussagen (IoTBystander, CP-IoT SRA2, Pietraszek, Bauer, Khan) stammen aus den Berichten vom 19. und 21.10. und müssen beim Schreiben an den Seitenangaben der Berichte gegengelesen werden. Die Behauptung „kein exakt gleiches Versuchsdesign in der Literatur“ ist eine Korpusaussage über 35 Paper, keine weltweite.
