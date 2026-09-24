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


# TODOS
def to_ns auslagern in utils, in 3 Dateien drin 