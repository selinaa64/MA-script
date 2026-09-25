## schritt 1 extract packets
### build_cmd()


Der Befehl baut die tshark-Kommandozeile für Stufe 1: tshark -r <pcap> [Optionen] -T fields -e <feld1> -e <feld2> … — also „lies die Datei, gib pro Paket eine Zeile mit genau diesen Feldern aus". Die Optionen im Einzelnen, mit Begründung und ehrlicher Einschätzung, was davon verzichtbar wäre:

-o tcp.desegment_tcp_streams:FALSE (nur ETH0)

Was: Schaltet Wiresharks TCP-Reassemblierung ab. Standardmäßig setzt tshark TLS-Records, die über mehrere TCP-Segmente verteilt sind, wieder zusammen und hängt die TLS-Felder an das letzte Segment des Records.

Warum: Deine Messgrößen sind Zeitstempel und Länge einzelner Pakete — eine CSV-Zeile muss einem Paket entsprechen. Mit Reassemblierung würde eine Zeile plötzlich Felder tragen, die zu Bytes aus früheren Paketen gehören; Zeitbezug und Paketzählung (Zeilenzahl == capinfos-Paketzahl!) wären kaputt.

Begründbarkeit: methodisch zwingend, gehört in die Thesis — inklusive des ehrlichen Tradeoffs (1 von 111 874 Records bekommt den undefinierten Typ 25, weil ein Segment mitten in einem Record beginnt). Nur für ETH0, weil es auf dem Zigbee-Kanal kein TCP gibt.

-T fields

Ausgabeformat „Feldtabelle" statt Paket-Dump/PDML/JSON. Ohne das gibt es keine tabellarische Ausgabe — zwingend.

-E header=n

tshark schreibt keine eigene Kopfzeile. Nötig, weil das Skript die Kopfzeile selbst schreibt: mit den eigenen Spaltennamen aus fields.py (z. B. frame_time_epoch statt frame.time_epoch) plus den fünf Provenienzspalten (group, condition, run, channel, source_file), die tshark gar nicht kennt. Zwingend im gegebenen Design.

-E separator=,

Komma als Trennzeichen (tshark-Default wäre Tab). Inhaltlich beliebig — begründbar schlicht damit, dass die Ausgabe eine reguläre CSV sein soll, die pandas/csv ohne Sonderkonfiguration liest. Reines Implementierungsdetail, gehört nicht in die Thesis.

-E occurrence=a — die wichtigste der drei E-Optionen

Was: Gibt alle Vorkommen eines Felds im Paket aus, nicht nur das erste (Default f = first).

Warum: Ein einzelnes ETH-Paket kann mehrere TLS-Records enthalten — in deinem Datensatz betrifft das 13 019 Pakete. Mit dem Default würde je Paket stillschweigend nur der erste Record-Typ und die erste Record-Länge überleben; jede Aussage über Record-Größenverteilungen wäre verzerrt, und zwar unsichtbar. Empirisch begründbar, gehört als „Extraktion vor Aggregation"-Entscheidung in die Thesis.

-E aggregator=|

Was: Verbindet diese Mehrfachwerte mit | statt mit dem Default — und der Default-Aggregator ist ausgerechnet das Komma.

Warum: Zusammen mit separator=, wäre der Default fatal: Ein Paket mit drei TLS-Records würde drei zusätzliche Kommas in die Zeile injizieren → Spaltenverschiebung, still korrupte CSV. aggregator=| ist also keine Geschmacksfrage, sondern die zwingende Konsequenz aus occurrence=a + Komma-Separator. Beide gehören als Paar begründet.

-E quote=d

Was: Setzt jeden Feldwert in doppelte Anführungszeichen.

Ist das die unnötige Option? In der Praxis fast: Bei deinen 24+28 Feldern (Zahlen, Adressen, Ports, Flags) enthält praktisch kein Einzelwert je ein Komma, und Mehrfachwerte sind schon per | entschärft. Der Datensatz würde vermutlich auch ohne quote=d identisch parsen. Trotzdem würde ich sie behalten: Sie ist die einzige Absicherung gegen den Restfall (z. B. ein exotischer dns_qry_name), ein einziges unquotiertes Komma würde die Spalten still verschieben, und dein Einlesecode verlässt sich explizit darauf („csv.reader versteht die Anführungszeichen von tshark", extract_packets.py). Kosten: null. Das ist defensive Redundanz, keine Notwendigkeit — und genau so würde ich es einordnen: verzichtbar im Erwartungsfall, billige Versicherung gegen den Fehlerfall, der sonst unentdeckt bliebe (die QC prüft Zeilenzahl gegen capinfos, aber eine Spaltenverschiebung innerhalb einer Zeile fiele erst viel später auf).

Für die Thesis

In den Text gehören nur zwei Entscheidungen: die abgeschaltete Desegmentierung (mit Begründung + Typ-25-Artefakt) und occurrence=a/aggregator (Mehrfach-Records bleiben vollständig erhalten, 13 019 betroffene Pakete). Separator, Quoting und Header-Unterdrückung sind Implementierungsdetails ohne methodische Bedeutung — nach deinem eigenen Kriterium nicht beschreiben. Vollständig reproduzierbar ist der Befehl ohnehin: Er steht je Datei wortwörtlich in der Spalte tshark_cmd der extraction_manifest.csv.


## Schritt 2A
Versatz	Verlust
Frage	wer früher, um wie viel?	wie viel Beobachtungszeit weg (auf eth0 bezogen)?

end_offset = zigbee_last − eth_last beantwortet „wer hörte zuerst auf?" — negativ heißt: Zigbee endete 0,193 s vor ETH. loss_end beantwortet „wie viel gemeinsame Beobachtungszeit fehlt dadurch am Ende?"


## Schritt 3A
margin_start: wie nah am start vom fenster liegt event 
margin_end:wie nah am ende vom fenster liegt event
Was ginge bei margin 20 s schief (bei Fensterhälfte 35 s)?
Das Ereignisfenster [Anker−5 s, Anker+35 s] würde 15 s über valid_to hinausragen — in einen Bereich, in dem die prepared-Daten (K12-beschnitten) schlicht keine Pakete mehr enthalten. Zwei schlechte Optionen: Fenster verwerfen (Trainingsbeispiel verloren) oder gestutzt berechnen — dann fehlen systematisch die späten Anteile (z. B. der ~30-s-Restore des Erschütterungssensors, der für die Klassentrennung wichtig ist), und die effektive Fensterlänge würde selbst zum Klassensignal. Deshalb überwacht min_margin_s das (K13), und deshalb erzwingt dein Aufnahmeskript den 60-s-Post-Roll — die 37,8 s globales Minimum sind kein Glück, sondern Konstruktion.

Welche Fehler holt man sich mit Label-verankerten Fenstern ins Training?
Drei Schichten: (a) Jitter — Labels streuen um Reaktionszeit (hier +0,25 s, teils Sekunden), die Fenster lägen uneinheitlich relativ zum echten Frame-Burst, zeitaufgelöste Merkmale (Teilfenster-Profile!) verschmieren. (b) Systematik — das Modell lernt Eigenheiten deines Protokollierverhaltens statt Sensorphysik. (c) Am wichtigsten: Train/Deploy-Mismatch — im Live-Betrieb gibt es keine Labels; der Anker muss aus dem Verkehr selbst kommen. Trainiert man auf Label-Ankern, evaluiert man ein anderes System als das, das später läuft. Deine Pipeline hat das sogar quantifiziert: Das anker_validierung-Experiment misst Label- vs. Frame-Anker mit ΔF1 = \AnkerDelta{} (0,009) bei Median-Versatz 0,07 s — Frame-Anker sind der Standard, und die Zahl belegt, dass die Entscheidung wenig kostet und Konsistenz kauft.

## schritt 3b
Typ	Labels	API-Meldungen des Dienstes	Verhältnis
Motion	30 motion	30 LatestMotion	1:1 ✓ genau deine Erwartung
Window	70 open/close	70 ShutterContact	1:1 ✓ — plus 96 VibrationSensor obendrauf
Shock	30 shock	60 VibrationSensor	1:2 ✗
Schritt 1: Nicht jeder Kontaktwechsel löst eine Erschütterung aus.
Von den 70 open/close in den Fenster-Runs:

48 haben eine neue Erschütterungs-Episode ausgelöst
17 fielen in eine noch laufende Episode („maskiert" — die ~30 s seit dem letzten Trigger waren noch nicht um, der Sensor meldet dann nichts Neues)
5 haben gar nichts ausgelöst (Sensor hat schlicht nicht angeschlagen)

48 + 17 + 5 = 70 ✓

Schritt 2: Jede Episode erzeugt zwei Meldungen.
Der VibrationSensor meldet immer paarweise: einmal VIBRATION_DETECTED (Start) und ~30 s später einmal NO_VIBRATION (die automatische Rückstellung).

Schritt 3: Rechnung.
48 Episoden × 2 Meldungen = 96.

## schritt 3c
Warum es trotzdem 276 Zeilen sind (mehr Meldungen als gematchte Labels), davon 134 unlabeled — und die Zahl geht exakt auf:

unlabeled-Meldungen	Anzahl	Grund
induzierte Erschütterungs-Onsets (shock_from_open/_from_close)	34 + 18 = 52	Das Fensteröffnen/-schließen rüttelt den Sensor — niemand hat geklopft, also gibt es per Protokollregel kein Label („erfasst werden ausschließlich bewusst ausgelöste Handlungen")
Rückstellungen (NO_VIBRATION, event_role=restore)	82	Rückstellungen sind Sensorautomatik ~30 s später — dafür existiert nie eine Handlung
Summe	134	= \NOhneLabel ✓

Und 142 + 134 = 276 = \NEvalZeilen ✓.

Die 142 labeled sind also: alle Open/Close-, Motion- und eigenständigen Shock-Meldungen (Klopfen, 30 Stück = \NShockEigenstaendig) in den Long-Poll-Runs, die ihr Label innerhalb der Toleranz gefunden haben.

## Stufe 3d
 Sperrintervalle für Negativbeispiele

 Warum −60 s (PRE_ROLL): Das ist die maximal vorgesehene Merkmalsfensterbreite. Gedanke: Ein Negativfenster, dessen Anker kurz vor einem Ereignis liegt, reicht nach vorn in das Ereignis hinein — und zwar höchstens um seine eigene Breite. 60 s wurde als Obergrenze für jede denkbare Fenstergeometrie gewählt (die tatsächlichen Fenster sind mit 40 s [−5, +35] schmaler — der Puffer deckt also auch Designänderungen ab, ohne dass die Sperrintervalle neu gerechnet werden müssten).

Warum +150 s (POST_ROLL), also asymmetrisch großzügiger: Nach einer Meldung ist nicht nur die Fensterbreite das Problem, sondern der nachlaufende Verkehr, der selbst keine eigene Meldung erzeugt: die Fast-Poll-Phase (~0,5-s-Takt) nach Ereignissen, Ereignisframes ohne API-Entsprechung (K30), verzögerte Zustellungen. 150 s ≈ Fensterbreite + reichlich Raum für diesen unbeobachteten Nachlauf. Wichtig, und im Kommentar explizit: Die ~30-s-Rückstellung des Erschütterungssensors muss der Nachlauf nicht abdecken — sie ist eine eigene Meldung in eval_events und bekommt ihr eigenes Sperrintervall.

e combi run1: erstes window open und danach motion gleiches from_ns wegen gültigkeitsfenster: 
Weil beide Intervalle am Gültigkeitsfenster-Anfang gekappt wurden — der Wert 1787030606323781000 ist exakt valid_from_ns von E-COMBI/run01 (bestätigt in run_index.csv: der Zigbee-Mitschnitt startete dort 2,18 s nach ETH, also definiert er den Fensterbeginn 05:23:26,32 UTC). 

Was wo tatsächlich herauskommt, steuern die Sperrintervalle:

Run-Typ	Negativquelle?	Warum
Baselines B/D (B-B, B-D, B-LONG, B-SESSION)	ja	freie Zeit + API-Referenz bestätigt „wirklich ereignisfrei"
Baselines A/C — inkl. B-LONG-A (12 h!) und B-A	ja	keine gelabelten Ereignisse → kein no_api_reference-Block; dort wurde nichts ausgelöst, und es läuft kein Client, dessen Fehlen etwas verbergen würde… genauer: es gibt schlicht keine Ereignisse laut Protokoll
Event-Runs B/D	ja, Restzeit	Ereignisse + Ränder (−60/+150) sind gesperrt, die Lücken dazwischen sind belegt frei (API-Referenz vorhanden)
Event-Runs A/C	nein, komplett gesperrt	no_api_reference: dort ist bekannt, wann gelabelt wurde, aber nicht, ob der Sensor zusätzlich ungelabelt ausgelöst hat — „keine Ereignisse bekannt" ≠ „keine vorhanden"


## Analysis
### allgemein 4 scripte
Die vier Analyse-Skripte (02_BL_events/analysis/)

Teil 1 — analyze_traffic.py → traffic_volume.csv
Misst: Mengenbilanz je Run und Kanal über alle Pipeline-Zustände (pcap → extract → cut → window), Paket-/Byte-Raten, größte Sendepausen, funkseitigen Verlust über Zählerlücken, plus die Null-Prüfungen (check_) und Fensterrand-/Paarungs-/K10-Kontrollen.
Warum wir es brauchen: Es ist der Beleg, dass alle nachfolgenden Merkmale auf vollständigen Daten rechnen (Pipeline verliert nachweislich nichts, Funkverlust beziffert als untere Schranke). Liefert die Kapitel-4-Datengrundlage und die Baseline-Raten, gegen die sich Ereignisse abheben müssen.

Teil 2 — analyze_event_structure.py → event_structure.json
Misst (Zigbee): Baseline-Zusammensetzung (Protokollanteil gesamt + je Run), Poll-Takte je Knoten, Fast-Poll nach Meldungen (jetzt: nur auslösender Knoten, alle IATs, <2 s als Kategorie), 2-h-Heartbeat, Kopplung Kontakt→Shock, Restore (standalone vs. Retrigger), Label→Frame-Versatz je Klasse, Motion-Doppelburst.
Warum: Die Zeitkonstanten sind die Herleitungsbasis von Kapitel 5 — Fensterbreite (Restore), Anker-Entscheidung (Versätze), Segmentierungskonstanten (Restore-Band 28–38,5 s, Heartbeat-Filter, Merge-Fenster). Ohne dieses Skript hingen all diese Konstanten an Notizen — von denen mehrere nachweislich falsch waren.

Teil 3 — analyze_eth_structure.py → eth_structure.json
Misst (ETH): Zuordnung des ~10-s-Grundtakts zum Cloud-Kanal, Long-Poll-Leerlaufzyklus (31,31 s / 38 Pakete), 443-Burst-Abstände (300-s-Behauptung widerlegt), Zustellblock- vs. Leerlaufblock-Größen, Label→Blockstart-Versatz (4,39 s → Fenster-Vorlauf), Port-Raten je Konfiguration (App verdoppelt Cloud, Client addiert ~1,3/s).
Warum: Begründet die ETH-Merkmalsregeln (keine reinen Zählmerkmale — Blockgrößen überlappen; Struktur statt Menge) und den 5-s-Fenster-Vorlauf; die Konfigurations-Mechanik ist zugleich das Leakage-Argument der Merkmalssätze.

Teil 4 — analyze_signatures.py → signatures.json
Misst: 52-B-Anker-Abdeckung (276/276 = 100 %), das 52-B-Inventar (außer 33 Motion-Zweitbursts und 20 Heartbeats kein Frame ohne Meldung), Framefolgen je Ereignisklasse (Motion-[52,51,…]-Signatur; Close mit sichtbarem induziertem Shock), Retransmission-Abstände (2,7–18,8 ms).
Warum: Das ist die empirische Rechtfertigung der Kandidaten-Segmentierung (warum 52 B der Anker ist, was der Heartbeat-Filter wegfiltern muss, warum das 5-s-Dedup-Band drei Größenordnungen Sicherheitsabstand hat) und der Stoff der Sensorereignis-Subsections.

Dazu als Verteiler: make_thesis_numbers.py macht aus allen vier Artefakten (plus Eval-Artefakten) die 147 zahlen.tex-Makros — kein Wert steht doppelt, keiner von Hand.

Was noch fehlt — die IDS-Analysen (Fahrplan 2A–2D, bewusst separater Zweig)

Diese vier bauen auf Teil 1–4 auf, gehören aber zum Defender-Zweig und kommen erst nach dessen Scope-Freeze:

2A — Δt_IDS-Kalibrierung: Zigbee-Anker → verschlüsselter 8444-Burst (nicht api_events!) je Ereignistyp, getrennt B/D, isoliert vs. gekoppelt. Braucht einen 8444-Burst-Detektor als Beobachtungsgröße (Teil 3 liefert die Blocklogik als Vorlage). → entscheidet die Delay-/Missing-Schwellen und empirisch die Frage, ob der Event-Classifier fürs IDS nötig ist.
2B — Poll-Normalprofil fürs IDS: Teil 2 liefert die Takte; fürs IDS fehlt die Lücken-Seite — längste legitime Poll-Pausen je Knoten, Idle getrennt von Ereignisumgebung, als Kalibrierung des Poll-Ausfall-Detektors (kontinuierlicher Pfad).
2C — Replay-Abgrenzungsregel: Teil 4 hat die Retransmission-Charakteristik (≤18,8 ms) gemessen — fehlt noch die daraus abgeleitete Counter-Monotonie-/Frequenzregel samt Negativkontrolle über die 73 echten Retransmissions.
2D — Calibration/Test-Inventur: die Zuordnung aller Runs zu Kalibrierung / benignem Test / Angriffstest (B-LONG-Zeitsplit), bevor irgendeine Schwelle gewählt wird.

Dazu später die Auswertung der Pilot-Aufnahmen (dataset_pilots/ — eigener Einleser, da bewusst außerhalb der Pipeline) und optional Lücke D aus Kapitel 4 (B-SESSION/On-Demand-Sync — reine Beschreib-Section, kein IDS-Blocker).

Kurz: Angreifer-Seite analytisch komplett; IDS-Seite hat ihren festgezogenen Analyseplan und wartet planmäßig auf den Startschuss — 2A wäre der erste Schritt, sobald du den IDS-Zweig öffnest.
### analysis traffic
- read_valid_windows() — aus run_index.csv

  - Holt je Run eine einzige Zahl: die Fensterdauer valid_to_ns − valid_from_ns daraus: 
    - window_duration_s und daraus window_rate_per_s (window_rate_per_s  = Pakete im Fenster  ÷  Bezugsdauer zb 988 Pakete ÷ 903,15 s  =  1,094 Pakete pro Sekunde)/ window_bytes_per_s (window_bytes_per_s = Bytes im Fenster   ÷  Bezugsdauer)
    - window_edge_gap_s = Fensterdauer − Paketspanne (Zeit (Sekunden) innerhalb des Fensters, in der an den Rändern keine Pakete liegen)
      - Das Fenster beginnt bei t = 0 (relativ), dauert 903,15 s. Nach dem Beschnitt ist das erste überlebende ETH-Paket bei t_rel = 2,234 s
      - Paketspanne  = 900,70 − 2,23 = 898,46 s
      - edge_gap     = 903,15 − 898,46 ≈ 4,7 s
      - Diese ~4,7 s sind leere Zeit im gültigen Fenster: 2,2 s am Anfang (zwischen Fensterstart und Frame 9) plus ~2,5 s am Ende. Die Pakete, die vor dem Fensterstart lagen (Frame 1–8), sind dagegen cut_before_window — die zählen hier nicht mit, die Zeit davor gehört gar nicht zum Fenster.
      - (leere Zeit vom Fensterstart bis zum ersten Paket) + (leere Zeit vom letzten Paket bis zum Fensterende).
      - Die Spalte trennt die beiden Seiten nicht — es ist eine Summe.
    - --> für bezugsdauer nimmt script nicht tatsächliche run time sondern run time von gültigskeitsfenster
- read_capture_meta() — aus capture_meta.csv
  - Holt je Datei den pcap-Zustand: packet_count, duration_s, time_precision. Gebraucht für:
  - Die pcap_*-Spalten — der Vergleichsanker „unveränderte Aufnahme", dieselben Zahlen, die Wireshark in der Statistik zeigt. Jeder kann die Zeile also gegen das Original-PCAP gegenprüfen.
  - Die eine Hälfte von check_extract_delta = pcap_packets − extract_packets — der Beweis, dass tshark beim Extrahieren nichts verworfen hat. Ohne capture_meta gäbe es keinen von der Pipeline unabhängig ermittelten Sollwert (mit der bekannten Einschränkung: Konsistenz-, keine unabhängige Prüfung).
  - pcap_time_precision — dokumentiert je Zeile die Auflösungsgrenze (ns vs. µs), relevant sobald jemand mit diesen Zahlen Kanäle vergleicht.
  
- read_prepare_manifest() — aus prepare_manifest.csv --> nur Sachen aus csv holen für spätere schritte, nichts ableien 
  - Holt je Datei den extract- und cut-Zustand, also was Stufe 2B protokolliert hat:
    - extract_packets (= n_eingelesen) — die zweite Hälfte von check_extract_delta und die Basis von cut_total = extract_packets − window_packets. Wichtig: cut_total wird gemessen (Differenz zur tatsächlich vorliegenden Datei), nicht einfach übernommen.
    - cut_before_window / cut_after_window — die Manifest-Angabe, wogegen die Messung geprüft wird: check_cut_delta = cut_total − (before + after). Ist das nicht 0, hat der Beschnitt etwas anderes entfernt, als er protokolliert hat.
    - window_max_iat_s — die längste Pause im Fenster; laut Kommentar später fürs „Budget an ereignisfreien Strecken" gebraucht (und praktisch der Ausfalldetektor: ~10 s = Hintergrundtakt).
    - extract_unsorted_packets — dokumentiert die Eingabe-Eigenschaft „wie viele Pakete standen unsortiert da" (die fünf bekannten ETH-Dateien). Der Kommentar erklärt die Präfix-Entscheidung: Es beschreibt die Eingabe von Stufe 2, nicht ein Prüfergebnis — deshalb extract_ und nicht check_

- counter_gaps() beantwortet die Frage: Wie viele Zigbee-Frames wurden gesendet, die der Sniffer nie empfangen hat?
  - Jeder Zigbee-Knoten nummeriert seine gesicherten Frames fortlaufend durch (der zbee_sec_counter im Security-Header, im Klartext lesbar): 4711, 4712, 4713, … Wenn der Sniffer die Stände 4711, 4712, 4715 gesehen hat, dann müssen 4713 und 4714 gesendet worden sein — sonst gäbe es die 4715 nicht. Der Sender vergibt keine Nummern für Frames, die er nicht funkt. Zwei fehlende Nummern = zwei Frames, die unterwegs verloren gingen
  - loss_nodes	wie viele Knoten überhaupt Zähler hatten
loss_gaps	Anzahl der Lücken
loss_frames	Summe der fehlenden Frames (im Beispiel: 2)
loss_max_gap	größte Einzellücke
# TODOS
def to_ns auslagern in utils, in 3 Dateien drin 