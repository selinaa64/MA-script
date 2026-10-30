# Baseline-Analyse: was gemacht wurde, warum, und was daraus folgt

Stand: 02.10.2026. Bezieht sich auf `NEW_analysis_captures/analyze_baseline.py`,
`NEW_analysis_captures/analyse_kern.py` und die Ausgaben unter
`pipeline_output/analysis_new/baseline/`. Seit dem 02.10. stehen die Schritte,
das Einordnen, die Hilfsfunktionen und alle Suchparameter in `analyse_kern.py`,
damit die Ereignisanalyse dieselben Funktionen benutzt; `analyze_baseline.py`
enthält nur noch Laden, S2, S3, F2 und den Durchlauf. Beim Aufteilen blieben
alle 47 Ausgabedateien bytegleich.
Alle Zahlen stammen aus diesen Ausgaben. Plan dazu:
`docs/feature_sets_event_classifier_ids_aktualisiert_v3.md`, Phase 1.

Alle Schritte des Durchlaufs sind umgesetzt. S4 (August gegen September) und
F1 (Fensterprofil) sind zurückgestellt. Eine deskriptive Übersicht der
zeitlichen Stabilität (Takte, Blocklängen, Versätze je Run, Tag und
60-min-Segment) gibt es seit 27.10.2026 getrennt in
`ff1_auswertung/ff1_zeitstabilitaet.py`; sie ersetzt S4 nicht als Schritt des
Durchlaufs.

---

## 1. Ziel und Datengrundlage

Die Baseline-Analyse beschreibt, wie der Verkehr aussieht, wenn niemand etwas
tut. Sie ist die Bezugsgröße für drei spätere Schritte: die Ereignisanalyse
(was ändert sich?), die Merkmalsauswahl (was trennt Ereignis von Hintergrund?)
und das IDS (was ist normal?).

Ausgewertet werden 13 Baseline-Aufnahmen:

| Gruppe | Aufnahmen | Dauer | wofür |
|---|---|---|---|
| kurz | B-A (2), B-B (4), B-C (1), B-D (2) | je rund 15 min | Vergleich der Konfigurationen |
| session | B-SESSION (2) | je rund 15 min | App wird geöffnet und geschlossen |
| lang | B-LONG (Konf. B, 24 h), B-LONG-A (Konf. A, 12 h) | 36 h | langsame Takte, seltene Vorgänge |

Feste Regeln im Skript:

- Gelesen werden nur aufbereitete Daten aus `pipeline_output/prepared/`.
- Zeiten bleiben ganzzahlig in Nanosekunden.
- Erst je Run rechnen, dann über Runs zusammenfassen. Nie über Pakete poolen,
  sonst bestimmen die beiden Langzeitaufnahmen alles.
- Die Ground Truth dient nur zum Prüfen und Markieren, nie als Kennzahl.
- Schwellen sind benannte Parameter mit Begründung; Zahlen werden gemessen.
- Ab Z2 steht jede Kennzahl zweimal da: Umfang `alles` und Umfang
  `ohne_sonderintervalle`.

---

## 2. Die Schritte

| Schritt | Frage | Ausgabe |
|---|---|---|
| 0 | Stimmt die Eingabe? Was liegt vor? | `baseline_runs.csv` |
| S2 | Kennt die Referenz in einer Baseline eine Sensormeldung? | Konsole; Abbruch bei Verstoß |
| U1 | Was liegt je Run vor, bevor etwas gedeutet wird? | `zigbee_inventar.csv`, `eth_inventar.csv`, `zeitverlauf/`, `auffaelligkeiten.csv` |
| S3 | Welche Zeitbereiche sind kein gewöhnlicher Ruhezustand? | `baseline_sonderintervalle.csv` |
| Z2 | Wie verhält sich jeder Knoten zeitlich? | `baseline_zigbee_knoten.csv`, `baseline_zigbee_pollfolgen.csv` |
| Z3 | Welche Längen und welche Austausche gibt es? | `baseline_zigbee_laengen.csv`, `baseline_zigbee_austausch.csv` |
| Z4 | Wie laufen Zähler und Sequenznummern? | `baseline_zigbee_zaehler.csv`, `baseline_zigbee_wiederholungen.csv` |
| E2 | In welchen Blöcken läuft der eth0-Verkehr? | `baseline_eth_bloecke.csv`, `baseline_eth_blockklassen.csv` |
| E3 | Wie verhalten sich die Verbindungen? | `baseline_eth_verbindungen.csv` |
| T | Welche Mechanismen wiederholen sich, und wie oft liegen sie in einem Fenster? | `baseline_takte.csv` |
| KR | Wie oft schlägt ein Kandidatengenerator ohne Ereignis an? | `baseline_kandidaten.csv`, `baseline_kandidaten_zeitpunkte.csv` |
| K1 | Wie oft liegt um einen Funkzeitpunkt zufällig eth0-Verkehr? | `baseline_koinzidenz.csv` |
| F2 | Welche Größen verraten die Konfiguration? | `baseline_konfiguration.csv`, `baseline_konfiguration_runs.csv` |

Warum diese Reihenfolge: Der Überblick (U1) kommt vor den Sonderintervallen
(S3), weil man die Grenzen erst festlegen kann, wenn man die Aufnahmen gesehen
hat. Alle späteren Schritte bauen auf den Spalten auf, die U1 ergänzt
(Senderrolle, Rahmenart, Dienst, Richtung), und auf den Intervallen aus S3.
T fasst Z2, Z3 und E2 zusammen; KR braucht T als Bezugsliste; K1 braucht die
Kandidaten aus KR.

Umbauten gegenüber dem ursprünglichen Gerüst:

- Z1 (Zusammensetzung Zigbee), E1 (Dienste eth0), V1 und V2 (Einordnen) sind
  in U1 aufgegangen.
- Die Tabelle `PFADKLASSEN` wurde durch `DIENSTE_A2` ersetzt (`tcp_443`,
  `tcp_8444`, `dns_53`, `ntp_123`, `nicht_ip`, `sonstige`, dazu
  `messrechner`). Es gibt nur noch ein Namensschema.

---

## 3. Was je Schritt herauskam

### S2 Ereignisfreiheit
In keiner der 13 Baselines kennt die Referenz eine Sensormeldung. Belegt durch
die Zigbee-Referenz in allen 13 und zusätzlich durch den Long-Poll in 9. Sechs
Meldungen ohne Sensorbezug: fünf in B-LONG um das Software-Update (ab
27 954 s), eine in B-SESSION run01.

### U1 Überblick
- **Zigbee** ist in allen Konfigurationen gleich zusammengesetzt: rund 40 %
  ACKs, 37 % Data Requests, 21 % Frames des Koordinators, unter 2 % Datenframes
  der Sensoren.
- **eth0** trennt sich nach Konfiguration. `tcp_8444` gibt es nur in B und D.
  Unter A2 (ohne 8444) sieht B wie A aus (340 bis 390 kB je Stunde) und D wie C
  (880 bis 950).
- **Rollen** werden über die EUI-64 zugeordnet. Data Requests tragen nur die
  Kurzadresse; die Zuordnung wird je Run aus Frames gelernt, die beides tragen.

### S3 Sonderintervalle (29 Stück)
| Art | Quelle | Fundstellen |
|---|---|---|
| sniffer_loss | Counter-Lücke, eingegrenzt über die MAC-Sequenznummer | 5 |
| systemmeldung | API-Meldung ohne Sensorbezug | 6 |
| update_download | SoftwareUpdate-Meldungen; Beginn am ersten Paket der Update-Verbindung | 1 (B-LONG) |
| app_sitzung | Kontextmarker | 2 |
| client_fehlerschleife | Fehlerantworten im Long-Poll-Mitschnitt | 1 (B-LONG, letzte 92,5 s) |
| cloud_neuaufbau | nur am Verkehr: Abbau und Aufbau in einem Vorgang | 4 |
| verbindung_ausser_takt | nur am Verkehr | 6 |
| verbindungsversuch | nur am Verkehr: SYN ohne Antwort | 4 |

Markiert ist unter 1 % der Zeit der Langzeitaufnahmen und rund 21 % von
B-SESSION.

### Z2 Knoten und Takte
- Poll-Takt: Bewegungsmelder 15,02 s, Kontaktknoten 7,50 s, in allen Runs
  gleich und praktisch ohne Streuung.
- Schnelle Pollfolge: Abstände von 0,50 s (ab der dritten Stelle zu 98 bis
  99 % zwischen 480 und 520 ms). 8 Polls in rund 3 s beim Bewegungsmelder,
  13 Polls in rund 7 s beim Kontaktknoten.
- **657 von 658 Pollfolgen folgen auf einen Datenframe desselben Knotens.**
  Eine Pollfolge ist kein Ereigniszeichen, sondern folgt auf jeden Check-in.
- Längste Pause eines Knotens: zwei Takte (30 s bzw. 15 s).

### Z3 Längen und Austausch
Ein Austausch ist die Folge der Datenframes zwischen einem Knoten und dem
Koordinator, zum Beispiel `K>C:46 C>K:43 C>K:49 K>C:43`.

| Takt | Knoten | Signatur |
|---|---|---|
| 540,8 s | Bewegung | zwei Check-ins, mit 51 B bzw. mit 46 und 48 B |
| 1620,3 s | Kontakt | `K>C:46 C>K:43 C>K:49 K>C:43` |
| 7201,3 s | Kontakt | `K>C:52 C>K:43` und `K>C:50 C>K:43`, je einmal |
| 28 807 s | Kontakt | `K>C:57 C>K:43 C>K:47 K>C:43` |

52 B kommt in der Baseline nur vom Kontaktknoten und nur als 2-Stunden-Bericht
vor (18-mal in 36 h). 51 B gibt es nie allein.

### Z4 Zähler und Wiederholungen
- Der Security-Counter läuft bei keinem Gerät je rückwärts.
- Zwei Arten von Wiederholung: auf der MAC-Schicht (gleiche MAC-Sequenz, gleicher
  Counter, 1,6 bis 48 ms später, Kette bis 3) und Rundrufe des Koordinators auf
  der Netzwerkschicht (gleiche NWK-Sequenz, **neuer** Counter, Median 322 ms).
- Die NWK-Sequenznummer ist für das IDS ungeeignet: Ihr scheinbares
  Zurücklaufen ist ein Artefakt der Sendereihenfolge.

### E2 Blockstruktur
- Blöcke werden innerhalb der Verbindung gebildet. Die trennende Pause kommt
  aus dem Tal der Abstandsverteilung (443: 1,78 s; 8444: 0,24 s).
- Zwei Klassen je Block: exakt (Pakete und Bytes je Richtung) und robust
  (Nutzlast je Richtung, Toleranz 1 B). Auf 443 sind es 255 exakte und
  63 robuste Klassen, auf 8444 15 und 9.
- 8444: jede Abfrage ist eine Verbindung aus drei Blöcken
  (`4226|1551`, `781|1457`, `787|31`), alle 31,31 s.
- 443: Lebenszeichen `35|31` alle 10,00 s; leere Bestätigungspaare alle
  20,48 s je Verbindung; Takt-Verbindung alle 300,3 s.

### E3 Verbindungsverhalten
| | tcp_443 | tcp_8444 |
|---|---|---|
| wer öffnet | Zentrale | lokaler Client |
| Aufbauten je Stunde | 12,1 | 110 bis 118 |
| Dauer | 300,3 s | 31,2 s |
| Abbau beginnt mit | FIN der Zentrale | FIN des Clients, danach 2 bis 3 RST des Clients |
| TLS-Datenrecords je Stunde | rund 900 (A, B), rund 2900 (C, D) | 670 bis 705 |

### T Taktkatalog
39 Reihen, 26 davon taktfest (Streuung bis 5 %). Anteil der zufällig gelegten
Fenster, die einen Mechanismus enthalten:

| Mechanismus | Periode | 5 s | 10 s | 40 s | 60 s |
|---|---|---|---|---|---|
| Poll Kontaktknoten | 7,50 s | 67 % | 100 % | 100 % | 100 % |
| 443 Lebenszeichen | 10,00 s | 50 % | 100 % | 100 % | 100 % |
| Poll Bewegungsmelder | 15,02 s | 34 % | 68 % | 100 % | 100 % |
| 8444-Zyklus | 31,31 s | 16 % | 32 % | 100 % | 100 % |
| Aufbau Takt-Verbindung 443 | 300,3 s | 2 % | 3 % | 14 % | 20 % |
| Check-in Bewegung, je Signatur | 540,7 s | 1 % | 2 % | 7 % | 11 % |
| Check-in Kontakt | 1620,3 s | 0 % | 1 % | 2 % | 4 % |
| 52-B-Bericht | 7201,3 s | 0 % | 0 % | 1 % | 1 % |

### KR Kandidatenrate
| Generator | Regel | Fehlkandidaten |
|---|---|---|
| A1 `zigbee_laenge` | 52 B von einem Sensorknoten | 0 in kurzen Runs; 0,50 je Stunde in beiden Langzeitaufnahmen, alle mit Signatur `K>C:52 C>K:43` |
| A3 `lp_zyklus` | 8444-Verbindung ungleich Leerlaufzyklus | 79 in 26,0 h (3,0 je Stunde, Umfang alles; davon 73 Fehlerschleife und 5 Systemmeldungen, 78 in B-LONG); außerhalb der Sonderintervalle 1 in 25,7 h (0,04 je Stunde). Beide Umfänge gehören zusammen berichtet; die Kandidatenrate ist nicht die Fehlalarmrate des finalen Detektors |
| A2 `cloud_block` | 443-Block außerhalb von Takt-Verbindungen und Bezugsliste | A, B: 0 in kurzen Runs, 0,3 bis 0,4 je Stunde in Langzeit; C, D: 165 bis 182 je Stunde |

### K1 Kanalkopplung
Im Ruhezustand koppeln die Kanäle nicht: Um einen Zigbee-Austausch liegt
eth0-Verkehr genauso oft wie um einen beliebigen Zeitpunkt.

Seit dem 02.10.2026 zählt K1 symmetrisch: ein Block gehört zum Anker, wenn er
höchstens ±0,5 s entfernt beginnt (`KOPPLUNG_TOLERANZ_S`, festgelegt aus der
Ereignisanalyse, D6). Vorher zählte nur Verkehr nach dem Anker, und die
Tabelle galt für 2 s.

| Block in ±0,5 s | Zufall | bei Austausch Bewegung | bei Austausch Kontakt | bei 52-B-Frame (2-h-Bericht) |
|---|---|---|---|---|
| irgendein A2-Block | 21 bis 32 % | 26 % | 29 % | 2 von 18 |
| A2-Kandidat | 0 % (A, B), rund 5 % (C, D) | 0,2 % | 0 % | 0 von 18 |
| irgendein 8444-Block | 7 % | 7 % | 1 % | 0 von 12 |
| A3-Kandidat | 0 % | 0 % | 0 % | 0 von 12 |

### F2 Konfigurationstest
32 Kenngrößen je Run aus den früheren Schritten, verglichen über die neun
kurzen Runs (A 2, B 4, C 1, D 2). Zwei Achsen: App verbunden (A, B gegen C, D)
und lokaler Client (A, C gegen B, D). Eine Kenngröße „trennt", wenn sich die
Wertebereiche beider Seiten nicht überlappen und die Mediane sich um
mindestens 5 % unterscheiden.

| Sicht | App-Achse | Client-Achse |
|---|---|---|
| A1 Zigbee | 0 von 9 trennen | 0 von 9 |
| A2 eth0 ohne 8444 | 6 von 14 trennen | 0 von 15 |
| A3 eth0 mit 8444 (nur B und D) | 2 von 8 trennen | – |

Trennend unter A2: Bytes je Stunde (Faktor 2,5), Pakete je Stunde,
TLS-Datenrecords je Stunde (Faktor 3,1), Richtungsanteil auf 443 (52 % gegen
59 %), Kandidatenrate (0 gegen 167 bis 182 je Stunde) und die Zufallsrate für
einen Kandidaten-Folgeblock (0 gegen 10 %).

Beide Erwartungen aus dem Arbeitsplan werden von den neun kurzen Runs nicht
widerlegt: Das Kriterium trennt keine der neun Funk-Kenngrößen nach App oder
Client, und unter A2 unterscheiden sich B von A und D von C nicht erkennbar.
Das ist ein deskriptiver Befund auf A 2, B 4, C 1, D 2 Runs, kein
Unabhängigkeits- oder Äquivalenznachweis (Formulierung geschärft 27.10.2026;
vorher „hängt nicht von der Konfiguration ab“).

---

## 4. Probleme und wie sie gelöst wurden

| Problem | Lösung |
|---|---|
| In drei kurzen Runs sendet der Kontaktknoten keinen einzigen Frame mit EUI-64; seine Rolle wäre „unbekannt". | Rückfall auf die Zuordnung aus den anderen Aufnahmen, nur wenn eindeutig, und in der Spalte `rolle_quelle` markiert. |
| ICMP-Pakete zitieren ein fremdes Paket; tshark liefert zwei Protokollnummern und zwei Adresspaare. | Zählt als ICMP unter `sonstige`; als Adresse gilt die äußere. |
| Vergleich mit dem Wireshark-I/O-Graphen zeigte 13 statt 16 ACKs. | Der Filter `wpan.fcf == 0x0002` trifft nur ACKs ohne Pending-Bit. Richtig ist `wpan.frame_type == 0x2`. |
| Eine Counter-Lücke markierte in B-B run01 479 s, also 54 % des Runs. | Eingrenzung über die MAC-Sequenznummer: Der Frame fehlt dort, wo sie springt (10,9 s). Bei Mehrdeutigkeit bleibt die ganze Spanne. Die Pipeline sperrt weiter die ganze Spanne; die Abweichung steht im Docstring von S3. |
| Der Update-Download beginnt 0,9 s vor der ersten API-Meldung (853 kB). | Beginn des Intervalls am ersten Paket der Verbindung mit den meisten Bytes. |
| Der 300-s-Takt ließ sich nicht an der Verbindungsdauer erkennen (abgeschnitten am Rand, länger bei Wiederholungen). | Erkennung am DNS-Namen vor dem SYN; der häufigste Name der Aufnahme wird gemessen. Trifft alle 463 Takt-Verbindungen. |
| „Beginn bis Ende der Verbindung" hätte fast ganz B-LONG markiert (neue Dauerverbindungen leben 19,5 h). | Markiert wird nur die Aufbauphase bis zur ersten Pause über 5 s. |
| Sonderintervalle wirken über beide Kanäle; eine Zigbee-Lücke blendet in B-B run01 eine Takt-Verbindung aus. | Bewusst so gelassen und im Docstring von S3 begründet. |
| Die „schnellen Pollfolgen ohne Ereignis" aus dem Arbeitsplan waren keine eigene Erscheinung. | Z2 zeigt: Sie folgen auf jeden Check-in. |
| Aussage „beim Öffnen der App pollt die Zentrale die Sensoren". | Zurückgenommen: In B-SESSION run01 waren es zwei planmäßige Check-ins. |
| Die NWK-Sequenz des Koordinators lief scheinbar 128-mal rückwärts. | Artefakt: wiederholte Rundrufe und verzögert zugestellte Frames an schlafende Knoten. Belegzeilen `nwk_rundruf` und `nwk_gezielt` haben keinen Rückwärtsschritt. |
| Auf 8444 öffnet der Client, nicht die Zentrale; die erste Zählung fand keinen Verbindungsaufbau. | SYN beider Richtungen zählen; Spalten sagen, wer öffnet. |
| Exakte Blockklassen zerfielen (ein ACK oder RST mehr ergibt eine neue Klasse). | Zusätzlich robuste Klasse aus der Nutzlast je Richtung mit 1 B Toleranz. |
| Die Klasse `0\|0` war ein Sammelbecken. | Blöcke ohne Nutzlast behalten ihre exakte Klasse mit dem Vorsatz `leer`. |
| Angeschnittene Blöcke am Fensterrand und reine Wiederholungsblöcke erzeugten Scheinklassen. | Spalten `angeschnitten` und `nur_wiederholung`; solche Blöcke zählen nicht in die Klassen. |
| Abstände über Verbindungen hinweg verdeckten den Takt (4,7 s statt 20,48 s). | Abstand zusätzlich innerhalb derselben Verbindung. |
| Der Takt-Aufbau stand im Katalog in drei Zeilen (drei Größen). | Zusätzliche Reihe `aufbau takt-verbindung`, am Mechanismus festgemacht. |
| Langsame Takte verlieren im Umfang ohne Sonderintervalle ihre Periode. | Vorerst akzeptiert: Für solche Reihen gilt die Periode aus dem Umfang alles; KR liest sie von dort. |
| Kandidaten auf 8444 lagen 30 s neben der Meldung. | Verankerung am ersten abweichenden Block statt am Verbindungsbeginn. |
| TLS-Records über mehrere Pakete sind nicht sichtbar (Extraktion setzt Segmente nicht zusammen). | TLS-Zählungen sind als Untergrenze ausgewiesen; `tls_ohne_record` und `anteil_ohne_record_kopf` messen, wie viel fehlt. |
| In F2 galt eine praktisch konstante Größe als trennend (Lebenszeichen auf 443: 355,9 gegen 356,0 je Stunde). | Zusätzlich zum Vergleich der Wertebereiche muss der Unterschied der Mediane mindestens 5 % betragen (`F2_MIN_UNTERSCHIED`). |

Zwei Arbeitsfehler von mir, beide ohne Folgen für die Ergebnisse: Beim Einbau
des eth0-Inventars landete ein Block an der falschen Stelle (aus der Sicherung
wiederhergestellt), und eine Konstante wurde vor ihrer Definition benutzt.

---

## 5. Was das für die Merkmale des Ereignisklassifikators bedeutet

### Zigbee (Sicht A1)

**Aussichtsreich**

- **Austausch-Signatur am Anker.** Die Folge aus Richtung und Länge ist das,
  was ein Beobachter von einem Vorgang sieht. Der Ruhezustand kennt wenige,
  feste Signaturen. Aufeinanderfolgende gleiche Tokens müssen zusammengefasst
  werden, sonst zerfällt ein Vorgang bei jeder Wiederholung in neue Klassen.
- **52 B eines Sensorknotens als Kandidatenanker.** Vom Bewegungsmelder kommt
  52 B in der Baseline nie, vom Kontaktknoten alle 7201 s.
- **Das Paar 52 B gefolgt von 51 B.** Es kommt in keiner Baseline vor.
- **Poll-Verhalten des Kandidatenknotens:** Abstände um 0,5 s, Zahl der Polls
  und Dauer der Folge. Die Dauer unterscheidet die Knoten (rund 3 s gegen
  rund 7 s) ohne Adresse.
- **Pending-Bit im ACK:** zeigt, dass der Koordinator Daten für den Knoten hat.
  Noch nicht als Spalte aufgenommen.

**Vorsicht**

- **Eine Pollfolge allein trennt nicht.** Sie folgt auf jeden Check-in.
- **51 B allein trennt nicht.** Es kommt alle 9 Minuten im Check-in vor.
- **Der 2-Stunden-Bericht ist der härteste Hard Negative:** Ereignislänge,
  Pollfolge und die Signatur `K>C:52 C>K:43`. Ob ein echtes Kontaktereignis
  dieselbe Signatur hat, entscheidet die Ereignisanalyse. Ist sie gleich,
  bleibt nur der Zeitpunkt.

**Ungeeignet**

- Anteile über ganze Aufnahmen (ACK, Polls): Protokoll-Grundlast, immer gleich.
- Frames des Koordinators mit 45 und 49 B: Rundrufe, 64 % der Bytes, ohne
  Information.
- Die Rollen „Bewegung" und „Kontakt" selbst: stammen aus der EUI-64.
- Abstand von Wiederholungen: Geräteeigenschaft.

### eth0 am Netzübergang (Sicht A2)

**Aussichtsreich**

- **Blöcke außerhalb des Hintergrunds, in A und B.** Dort schlägt der
  Generator fast nie an (0,3 bis 0,4 je Stunde).
- **Robuste Blockklasse** (Nutzlast je Richtung) statt Paket- und Bytezahl:
  unempfindlich gegen ACKs und RST.
- **Richtungsanteil und TLS-Datenrecords im Fenster,** bezogen auf die
  Grundlast des Runs.

**Vorsicht**

- **In C und D gibt es keinen brauchbaren Generator.** Der Verkehr der
  App-Verbindung ist unregelmäßig und erzeugt 165 bis 182 Kandidaten je Stunde.
- **Absolute Bytes und Records verraten die Konfiguration** (Faktor 2,5 bis 3
  zwischen A/B und C/D). Merkmale müssen relativ oder je Konfiguration sein.
- **Der Aufbau der Takt-Verbindung** (12 bis 15 kB alle 300 s) ist der
  wichtigste Hard Negative. Er hat mehrere Größen und muss am Mechanismus
  erkannt werden, nicht an der Größe.

**Ungeeignet**

- TCP-Wiederholungen: hängen an der Laufzeit zur Cloud am Aufnahmetag
  (20 ms im August, im September bis 400 ms).
- Zahl der Dauerverbindungen (5 oder 7): hängt am Aufnahmezeitpunkt.
- DNS, ARP, mDNS, NTP: fester Takt oder Rauschen.

### eth0 im lokalen Netz (Sicht A3)

- **Der Leerlauf ist bytegenau:** drei Blöcke je Verbindung, eine Folge deckt
  99,8 % aller Verbindungen. Jede Abweichung ist sichtbar. Das stützt die
  Regeltabelle aus dem Arbeitsplan statt eines Modells.
- **Auch die Zeit trägt:** Eine Verbindung, die vor Ablauf der 31,2 s endet,
  ist eine sofortige Antwort.
- Einschränkung bleibt: Der Client ist das eigene Messinstrument. RST und
  Verbindungsaufbau sind sein Verhalten.

### Fusion

- **„Zigbee-Kandidat mit A3-Kandidat in ±0,5 s" hat im Ruhezustand die
  Zufallsrate null.** Das ist das schärfste Cross-Layer-Merkmal.
- **„Zigbee-Kandidat mit irgendeinem eth0-Block in ±0,5 s" ist wertlos:**
  Schon der Zufall liefert 21 bis 32 %.
- Für A2 trägt die Kopplung nur in A und B.

### Fenster und Negativklasse

- **Ein Fenster von rund 5 s enthält keinen Mechanismus sicher.** Zählmerkmale
  schwanken dann je nach Phasenlage. Ab 40 s sind die schnellen Takte immer
  enthalten, und der 300-s-Aufbau steckt in jedem siebten Fenster.
- **Zufällig gezogene IDLE-Fenster enthalten die Zigbee-Hard-Negatives
  praktisch nie** (52-B-Bericht: 1 % bei 60 s). Sie müssen gezielt verankert
  werden. Die Zeitpunkte liegen bereit:
  `baseline_kandidaten_zeitpunkte.csv`, `baseline_zigbee_austausch.csv`,
  `baseline_zigbee_pollfolgen.csv`.
- **Sonderintervalle gehören nicht in IDLE:** App-Sitzung, Update,
  Fehlerschleife, Cloud-Neuaufbau. Als eigene Hard Negatives sind sie wertvoll.
- **Der Vor- und Nachlauf der App-Sitzung aus dem Arbeitsplan ist überholt:**
  Die erhöhten Werte waren der normale 13-kB-Aufbau der Takt-Verbindung.

---

## 6. Was das für das IDS bedeutet

**Normalwerte, an denen sich Regeln festmachen lassen**

| Größe | Normal | mögliche Regel |
|---|---|---|
| Security-Counter je Gerät | steigt immer; gleicher Wert höchstens 48 ms später | bekannter Counter nach längerer Zeit = Replay |
| Poll-Takt | 15,02 s bzw. 7,50 s; längste Pause zwei Takte | Knoten länger als 30 s bzw. 15 s stumm = Ausfall oder Störung |
| Check-in | 540,8 s bzw. 1620,3 s, auf unter 1 s genau | ausbleibender Check-in |
| 52-B-Bericht | alle 7201,3 s | 52 B außerhalb des Rasters ohne Folgeverkehr |
| 8444-Zyklus | 31,31 s, drei feste Blöcke | abweichender Zyklus ohne Funkframe davor |
| Takt-Verbindung 443 | 300,3 s, ein DNS-Name | Verbindung zu anderem Namen, anderer Takt |
| Kopplung | kein A3-Kandidat nach einem Funkframe im Ruhezustand | Meldung ohne Funkframe, Funkframe ohne Meldung |

**Was im Normalbetrieb vorkommt und kein Alarm sein darf**

- Wiederholungen auf der MAC-Schicht, bis zu drei hintereinander.
- Rundrufe des Koordinators mit neuem Counter (rund 35 % seiner Frames).
- Verluste des Sniffers: 0,05 % der adressierten Frames in den
  Langzeitaufnahmen, 0,4 % in den kurzen Runs.
- Cloud-Neuaufbau, fehlgeschlagene Verbindungsversuche (11 SYN über 69 s),
  Software-Update, App-Sitzung, Systemmeldungen.
- Zwei Größen des Takt-Aufbaus; der Wechsel fiel in B-LONG mit dem
  Update-Download zusammen.

**Wovon das IDS die Finger lassen sollte**

- NWK-Sequenznummer (Reihenfolge-Artefakt).
- TCP-Wiederholungen und RST je Stunde als feste Schwelle (hängen an Laufzeit
  und Zeitverhalten).
- Anwesenheit seltener Längen (50, 53, 55, 57 B) als Anomalie: Sie gehören zu
  langsamen Takten.

**Einschränkung:** Alle Normalwerte stammen aus einer Installation, einer
Firmware und zwei Aufnahmewochen. Die Takte sind Eigenschaften dieser Geräte.

---

## 7. Offene Punkte

- **F2 ist nur beschreibend** (neun kurze Runs, C mit einem). Der Vergleich
  auf Fensterebene (F1) ist zurückgestellt, ebenso S4 (August gegen September).
- **Pending-Bit der ACKs** als Spalte: noch nicht entschieden.
- **Grenze der Fehlerschleife in S3** liegt 0,18 s nach dem ersten
  abweichenden Block.
- **Genauere Regel für langsame Takte** im Umfang ohne Sonderintervalle:
  zurückgestellt.
- **Die Länge 52 B** ist in KR ein Parameter, belegt an 388 Referenzframes.
  Die Ereignisanalyse muss sie als Messung ausweisen.
- **Der Arbeitsplan v3** kennt U1, die neuen Sonderintervall-Arten und die
  überholten Zahlen zur App-Sitzung noch nicht.
- **In der Thesis** ist zu nennen, dass die Analyse Counter-Lücken eingrenzt
  und die Pipeline die ganze Spanne sperrt.
- **Beacons eines unbekannten Senders** kommen in den Ereignisruns vor, in
  keiner Baseline (Ad-hoc-Beobachtung, noch nicht untersucht).
- Nichts davon ist committet.

## 8. Suchparameter im Skript

Alle stehen als benannte Konstanten am Anfang von `analyse_kern.py`
(`PRUEF_REIHE` und `F2_MIN_UNTERSCHIED` in `analyze_baseline.py`).

| Parameter | Wert | wofür |
|---|---|---|
| `BIN_KURZ_NS`, `BIN_LANG_NS` | 10 s, 60 s | Zeitverlauf |
| `SPITZE_QUANTIL`, `SELTEN_PRO_H` | 0,99; 1 je Stunde | Auffälligkeiten |
| `LUECKE_EINGRENZEN` | an | Counter-Lücken eingrenzen |
| `DNS_VORLAUF_NS`, `AUFBAU_PAUSE_NS`, `EPISODE_LUECKE_NS`, `KETTE_TOL_NS` | 5 s, 5 s, 30 s, 1 s | Verbindungen außerhalb des Takts |
| `PRUEF_RAND_NS` | 60 s | Gegenprobe der Sonderintervalle |
| `POLL_SCHNELL_ANTEIL`, `FOLGE_MIN_ABSTAENDE`, `FOLGE_UMFELD_NS` | 0,5; 3; 1 s | Pollfolgen |
| `AUSTAUSCH_LUECKE_NS` | 2 s | Austausch |
| `NWK_WDH_FENSTER_NS` | 10 s | Rundruf-Wiederholung |
| `TAL_KANTEN`, `TAL_ANTEIL` | 4 Klassen je Dekade; 0,1 % | Blockpause aus der Verteilung |
| `NUTZLAST_TOLERANZ_B` | 1 B | robuste Blockklasse |
| `FENSTERLAENGEN_S`, `TAKT_MIN_EREIGNISSE`, `TAKT_STREUUNG_MAX`, `TAKT_VERB_MIN_ANTEIL` | 2 bis 60 s; 3; 5 %; 0,8 | Taktkatalog |
| `KANDIDAT_LAENGEN_B` | 52 | Kandidatengenerator A1 |
| `KOPPLUNG_TOLERANZEN_S` | 0,5 bis 5 s | Kanalkopplung |
| `F2_MIN_UNTERSCHIED` | 5 % | Konfigurationstest |
