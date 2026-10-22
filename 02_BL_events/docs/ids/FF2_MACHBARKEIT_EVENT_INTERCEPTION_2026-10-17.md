# FF2 – Machbarkeitsprüfung Event-Interception-Erkennung im Testbed (17.10.2026)

Grundlage: Repository `02_BL_events` und `berichte/historie/repo-analyse.md` (nur gelesen; Pfade
relativ zu `02_BL_events/`), Dokus zu A2/A3/Baselines, Literatur aus
`FF2_LITERATUR_LUECKEN_FORSCHUNGSFRAGE_2026-10-17.md`. Keine Versuche, keine
Netzänderung, keine Implementierung. Kennzeichnung: **[Repo]** belegt,
**[Aufnahme]** in vorhandenen Mitschnitten beobachtet, **[Protokoll]** aus dem
dokumentierten Protokollverhalten plausibel, **[Linux]** allgemeines Kernelverhalten,
im Testbed nicht verifiziert, **[ungeklärt]**.

**Kurzfassung.** Das Testbed erlaubt kontrollierte Kommunikationsausfälle,
Verzögerungen und eine router-seitige Blockade des Cloud-Pfads, aber **keine sauber
nachweisbare selektive Unterdrückung einer einzelnen Sensorbenachrichtigung an einem
Punkt, der vom passiven Beobachter aus sichtbar ist**. Grund: Der Raspberry Pi ist
zugleich Router mit NAT, Messpunkt (eth0) und A3-Client. Am lokalen Pfad (8444)
fallen Beobachter und Empfänger zusammen; am Cloud-Pfad (443) sitzt der Beobachter
vor dem Router, dort ist eine Blockade sichtbar, aber nur als Transportstau, nicht
als stilles Verschwinden einer Meldung, und die Ereignissichtbarkeit an A2 ist
schwach (FF1.2). **Ergebnis: B (eingeschränkt untersuchbar).** Die Forschungsfrage ist
auf Beobachtbarkeit und Unterscheidbarkeit von Unterbrechungen der Meldekette
einzugrenzen; die router-seitige Blockade des Cloud-Pfads ist der einzige
literaturkonforme Angriffsvertreter (ChatterHub: kompromittierter Router).

---

## A. Verifizierte Testbed-Architektur

| Element | Befund | Beleg |
|---|---|---|
| Controller | Bosch SHC II, 192.168.4.25, Zigbee-Koordinator | `NEW_analysis_captures/analyse_kern.py` Z. 202–204 [Repo] |
| Raspberry Pi | eth0 = 192.168.4.1 (Smart-Home-Subnetz), wlan0 = 192.168.0.107 (Heimnetz); Gateway mit dnsmasq, `ip_forward`, MASQUERADE auf wlan0; zugleich Aufnahmerechner und API-Client | `docs/evt-old/live_tracking_vorgehen.md` Z. 254–255; `docs/evt-old/IDS_Projekt_Anmerkungen.md` Z. 7120–7121, 7150; `berichte/historie/repo-analyse.md` Z. 226–228 [Repo] |
| Weg zur Cloud | Controller → eth0 des Pi → NAT → wlan0 → Heimnetz. Physisch belegt: Cloud-Pakete an den Controller tragen auf eth0 die Pi-MAC als Quelle | `pipeline_output/extracted/eth/B-LONG/run01/B-LONG_run01_ETH0.csv` Z. 265, 8644 [Aufnahme] |
| L2-Segment | Punkt-zu-Punkt, zwei MACs/IPs (Controller, Pi); Switch oder Direktkabel ungeklärt | `IDS_Projekt_Anmerkungen.md` Z. 23 [Repo] |
| Capture | ein eth0-Mitschnitt ohne Filter auf dem Pi (`tshark -i eth0 -w`), A2/A3 erst offline nach Port getrennt; Zigbee über nRF52840 an `/dev/ttyACM0`, Kanal 11 | `capture_event_final.sh` Z. 66–68, 741–745; `berichte/historie/repo-analyse.md` Z. 215, 226–229 [Repo] |
| Messpunkt relativ zum Eingriff | eth0 liegt **vor NAT** (LAN-Seite). [Linux] Ankommende Pakete werden vor netfilter (PREROUTING/INPUT/FORWARD) erfasst; abgehende nach netfilter und nach der qdisc. Der Kommentar „Egress-Capture liegt VOR der qdisc“ in `capture_pilot.sh` Z. 456–458 widerspricht dem üblichen Kernelverhalten und ist ungetestet | `capture_pilot.sh` Z. 452–463 [Repo]; Rest [Linux] |
| A3-Client | `start_longpoll.sh` auf dem Pi: ein `curl` je Zyklus (neue TCP- und TLS-Verbindung), `RE/subscribe`, dann Endlosschleife `RE/longPoll` mit Server-Timeout 30 s; `set -euo pipefail`, kein `--max-time`, kein Retry, kein Backoff; Fehlerantworten werden geloggt und die Schleife läuft weiter | `start_longpoll.sh` Z. 2, 29–34, 50–90; `capture_event_final.sh` Z. 579–583, 617–618 [Repo]. [Inferenz, ungetestet] Ein Transportfehler von `curl` beendet das Skript wegen `set -e` |
| A3 auf Paketebene | Leerlauf: je 31,31 s eine Verbindung aus drei Blöcken `4226|1551`, `781|1457`, `787|31`; Client öffnet, Abbau mit FIN des Clients plus 2–3 RST; Ereignis: dritter Block 1004–1060 B statt 787 B; Latenz Median 0,25 s | `docs/baseline_analyse_uebersicht.md` Z. 148–164; `docs/ereignis_analyse_uebersicht.md` Z. 219–226; `docs/problem_b_a3.md` Z. 176 [Aufnahme] |
| A2 auf Paketebene | Dauer-TLS-Verbindungen des Controllers (5–7, bis 19,5 h); Lebenszeichen `35|31` alle 10,00 s; leere Bestätigungspaare alle 20,48 s; Takt-Verbindung alle 300,3 s mit DNS; Abbau mit FIN des Controllers; ereignisgekoppelte Blöcke nur bei verbundener App (C/D), in A/B 0 von 118 | `baseline_analyse_uebersicht.md` Z. 152–164, 238, 321; `docs/problem_b_a2.md` Z. 33–34, 112 [Aufnahme] |
| Natürliche Störungen in Aufnahmen | `cloud_neuaufbau` 4× (B-B run02 683,9–707,6 s), `verbindungsversuch` 4× (SYN ohne Antwort über ~69 s), `client_fehlerschleife` 1× (2939 Fehlerantworten -32001 in 92,5 s), `sniffer_loss` 5×; TCP-Wiederholungen 20 ms (August) bis 400 ms (September) | `pipeline_output/analysis_new/baseline/baseline_sonderintervalle.csv` Z. 3–27; `baseline_analyse_uebersicht.md` Z. 100–110, 319–320 [Aufnahme] |
| Störläufe | geplant in `capture_pilot.sh` (P-CLIENT-B, P-ZBOFF-B, P-ETHBLOCK-B, P-DELAY-B); Skript manipuliert nichts, Eingriff „extern“, Mittel und Ort offen; `dataset_pilots/` existiert nicht | `capture_pilot.sh` Z. 18–24, 41–44, 403–484; `docs/bestandsaufnahme_2026-10-15.md` Z. 109, 257 [Repo] |
| Passive Indizien vorhanden | eth0-Felder: TCP-Flags, `tcp.analysis.retransmission` (tshark-versionsabhängig), Längen, Richtungen, DNS-Namen; Verbindungstabelle mit FIN/RST/`syn_wiederholt`/`ohne_antwort`; Sonderintervalle; Zigbee-Security-Counter ohne Schlüssel lesbar; Counter-Lücken bisher nur auf GT-/Sperrseite | `utils/fields.py` Z. 11–36; `analyse_kern.py` Z. 1485–1515, 2241–2246; `prepare/build_zigbee_ground_truth.py` Z. 45, 72 [Repo] |
| Fehlende Indizien | kein Merkmal „Zeit seit letztem Poll“, kein Link-Status (carrier), keine passive Counter-Lücke als Merkmal; A2/A3 nicht live angebunden | `problem_b/live_tracker.py` Z. 20 [Repo] |
| Ungeklärt | Upstream-Router, Netz des Handys, iptables-/dnsmasq-Stand auf dem Pi, Verhalten von Client und Controller bei Unterbrechung (Nachlieferung?), Bedeutung des +781-B-Blocks und des Fehlercodes -32001 | – |

Hinweis: Das in der Session-Memory notierte „FIN von der Cloud bei 683,9 s,
12,5-kB-Download“ ist im Repo so nicht belegt; belegt sind Intervallbeginn 683,897 s,
ein Neuaufbau mit drei Aufbauten/einem Abbau und ~13 kB Takt-Aufbau.

---

## B. Technische Eingriffsmöglichkeiten

| Eingriff | Realisierbar? | Ort / Kontrolle | Wirkung auf Anwendungsmeldung | Wirkung auf TCP/TLS/Long-Poll | Unabhängiger Wirkungsnachweis | Entspricht ChatterHub? | Sichtbar am Messpunkt eth0? |
|---|---|---|---|---|---|---|---|
| **A. Selektive Event Interception am lokalen Pfad (8444)** | **nein** am passiv sichtbaren Punkt | Der einzige Hop ist Controller → Pi über ein Kabel; Empfänger = Messrechner. Ein Verwerfen vor dem Empfänger wäre nur im Controller (keine Kontrolle) oder durch ein zwischengeschaltetes Gerät (nicht vorhanden) möglich. Ein DROP in `INPUT` des Pi liegt **nach** dem Capture [Linux] | Client erhält die Antwort nicht | curl wartet, Server-Timeout 30 s, dann Transportfehler → Skript endet [Inferenz] | `longpoll_events.jsonl` zeigt fehlende Meldung | nur als Angriff auf den Client-Host selbst | **nein**: eth0 zeigt die Zustellung; der passive Beobachter würde „konsistent“ sehen, obwohl der Client nichts erhielt. Umgekehrt: DROP in `OUTPUT` (Anfrage nie gesendet) sieht aus wie Client-Stopp |
| **A′. Selektive Interception am Cloud-Pfad (443) durch den Router** | **teilweise** | FORWARD-DROP auf dem Pi für Controller → Cloud, längenselektiv (`-m length`) oder zeitselektiv während Ereignissen; Keepalives passieren lassen | nur bei verbundener App (C/D) existiert ein ereignisgekoppelter Block (A2 ohne App 0/118); betroffen ist dann die App-Abfrage (alle ~20 s), nicht eine Push-Meldung | TLS-Record liegt in einer Dauerverbindung: verworfene Segmente werden wiederholt, Verbindung stockt oder wird neu aufgebaut; kein „stilles“ Verschwinden [Protokoll] | App-Benachrichtigung bleibt aus (manuell protokollieren) | **ja**, Modell „kompromittierter Router“ (ChatterHub S. 2, 11–12) | **ja**: Controller-Segmente erreichen eth0 vor dem Drop; Retransmissions, SYN ohne Antwort, Neuaufbau sichtbar; cloud → Controller-Pakete, die upstream verloren gehen, fehlen schlicht |
| **B. Paketverlust mit TCP-Wiederholung** | ja (FORWARD-DROP mit `statistic`/`probability`, oder netem loss auf wlan0) | Pi | Meldung kommt verzögert an | Retransmissions nach RTO (20–400 ms Grundlatenz je Tag) | Vergleich Sende- und Empfangszeit (A3: Client-Log; A2: App) | nein, legitime Störung | ja (Wiederholungen auf eth0) |
| **C. Verzögerte Zustellung** | ja (`tc netem` auf eth0 Egress: trifft Pi → Controller inkl. weitergeleiteter Cloud-Antworten; auf wlan0: nur Cloud-Pfad) | Pi | Meldung kommt nach dem Fenster | 8444: Block verschiebt sich; 443: RTT steigt, evtl. Wiederholungen | Zeitstempel Client-Log vs. Zigbee-Anker | nein, legitim | ja, wenn der Abgriff nach der qdisc liegt [Linux; Skriptkommentar behauptet Gegenteil → Sichtbarkeitstest Pflicht] |
| **D. Verbindungsunterbrechung** | ja: Kabel ziehen (eth0: trifft A2 **und** A3), oder FORWARD-DROP/wlan0 down (nur A2) | Pi/Kabel | keine Zustellung während der Unterbrechung; Nachlieferung durch Controller **ungeklärt** | eth0 gezogen: kein Verkehr; wlan0 down: Controller-SYN/Wiederholungen ohne Antwort (wie `verbindungsversuch` in Baselines) | Client-Log, App | nein, legitim | ja |
| **E. Reiner Beobachtungsverlust** | ja: Sniffer stoppen/entfernen (`P-ZBOFF` nutzt Batterie des Sensors, das ist etwas anderes) | Pi/Sniffer | Zustellung unverändert | keine | Client-Log zeigt Meldung, A1 nicht | nein | ja (Counter-Lücke am Zigbee-Security-Counter, ohne Schlüssel lesbar) |

**Folgerung.** Eine Paketfilterregel erzeugt keine selektive Unterdrückung einer
einzelnen TLS-Anwendungsnachricht; sie erzeugt einen Transportstau oder Abbruch der
betroffenen Verbindung. Das ist am Cloud-Pfad trotzdem der Angriffsklasse zuzurechnen
(ChatterHub hat genau so gearbeitet), am lokalen Pfad aber vom passiven Beobachter
prinzipiell nicht zu sehen, weil er mit dem Empfänger zusammenfällt.

---

## C. Beobachtbarkeitsmatrix (Konfiguration D: App und Client aktiv)

| Szenario | Ground Truth | A1 (Zigbee) | A2 (443) | A3 (8444) | Zusätzliche Indizien | Fehlende Indizien | Unterscheidbar von | Maximal zulässige IDS-Aussage | Status |
|---|---|---|---|---|---|---|---|---|---|
| S0 Normal | Label + Zigbee-Bits + Client-Log | 52-B-Meldung | ereignisgekoppelter App-Block innerhalb ~20 s (nur C/D) | abweichender dritter Block ≤ 0,8 s | 31,31-s-Zyklus intakt, 10-s-Lebenszeichen | – | – | konsistent | [Aufnahme] |
| S1 Client gestoppt | Zeitstempel SIGTERM | wie S0 | wie S0 | keine 8444-Verbindungen mehr; letzter Zyklus endet mit FIN/RST | 443 läuft weiter, Lebenszeichen intakt | – | S2 (dort fehlt auch 443); S6/A nicht trennbar, falls A nach dem Capture läge | „lokaler Pfad trägt nicht (Client fehlt)“, nicht entscheidbar bzgl. Zustellung | [Protokoll], Lauf fehlt |
| S2 Ethernet getrennt | Zeitstempel Kabel | wie S0 | **kein** Verkehr | kein Verkehr; Client stirbt vermutlich beim nächsten Zyklus [Inferenz] | völlige Stille auf eth0 | Link-Status nicht erfasst | S1 (443 fehlt), S3 | „IP-Pfad nicht verfügbar“, nicht entscheidbar | [Protokoll], Lauf fehlt |
| S2′ nur Uplink (wlan0) blockiert | Zeitstempel Regel | wie S0 | Controller-SYN/Retransmissions ohne Antwort, später Neuaufbau (Muster `verbindungsversuch`) | **unverändert** (lokal) | 8444-Zyklus intakt | Ursache (Upstream-Ausfall vs. Router-Blockade) nicht sichtbar | von S2, S1; **nicht** von A′-total | „Cloud-Pfad gestört“, Ursache nicht entscheidbar | [Aufnahme] (natürliche Fälle), Eingriff fehlt |
| S3 Verzögerung (netem) | Zeitstempel, Delay-Wert | wie S0 | Blöcke später, RTT ↑ | dritter Block später als 0,8 s; evtl. in nächstem Zyklus | Zyklus verschoben, keine Abbrüche | – | von S1/S2 ja; von S6-kurz nur über Fenstergrenze | „verspätet konsistent“ bei adaptivem Fenster | [Protokoll], Lauf fehlt |
| S4 Paketverlust mit Wiederholung | Verlustrate | wie S0 | Retransmissions, Zustellung verzögert | Retransmissions, Block ggf. verzögert | Wiederholungsrate ↑ | 20–400 ms Grundrauschen je Tag | von S3 nur über Wiederholungsmarker | „konsistent, verzögert“ | [Aufnahme] (natürliche Wiederholungen), Eingriff fehlt |
| S5 Sniffer sieht Ereignis nicht | Client-Log/Zigbee-GT anderer Quelle | **Lücke**, Security-Counter springt | wie S0 | wie S0 | Counter-Lücke (passiv) | – | von allen: A3 ja, A1 nein | „unerwartetes IP-Ereignis“ = Beobachtungsverlust am Funk | [Aufnahme] 5 natürliche Fälle |
| S6 selektive Unterdrückung | Regel-Zeitstempel + ausbleibende App-Benachrichtigung | wie S0 | **nur A′**: Ereignisblock-Segmente wiederholt, Lebenszeichen laufen weiter, ggf. Neuaufbau | **unverändert** (lokal) bzw. bei Variante A: Zustellung sichtbar | zeitliche Kopplung „A1-Ereignis → Stau genau danach“ | ob der Stau ereignisselektiv oder zufällig ist | von S2′ nur über Selektivität und zeitliche Kopplung; von S4 über Dauer | „verdächtige Unterdrückung am Cloud-Pfad“ nur mit Kopplung + Selektivität; **nie** „Angriff bewiesen“ | nur durch Versuch prüfbar |

Konfiguration B (Client, keine App): A2 trägt keine Ereignisse, S6 am Cloud-Pfad ist
dort nicht beobachtbar; nur S1–S5 untersuchbar.

---

## D. Minimaler Machbarkeitstest

Ziel: ohne IDS klären, ob S6 am Cloud-Pfad reproduzierbar, nachweisbar und von S2′
unterscheidbar ist, und ob die Capture-Sichtbarkeit so ist wie angenommen. Alle
Eingriffe nur im eigenen Testbed, auf dem Pi, durch Selina; nichts davon ist hier
ausgeführt.

| Nr | Test (Konfiguration D, je 10–15 min, 4 Ereignisse) | Prüfziel | Erwartung | Abbruch-/Entscheidungskriterium |
|---|---|---|---|---|
| T0 | Sichtbarkeitstest: `tc netem delay 2000ms` auf eth0, ein Ereignis; Vergleich eth0-Zeitstempel vs. Client-Log | Liegt der Egress-Abgriff vor oder nach der qdisc? | Verzögerung in eth0 sichtbar [Linux] | Unsichtbar → S3 nur auf wlan0 realisierbar; Skriptkommentar korrigieren |
| T1 | Client SIGTERM (P-CLIENT-B) | A3-Signatur von S1; stirbt 443 nicht | 8444 stoppt mit FIN/RST, 443 unverändert | – |
| T2 | Uplink-Blockade total: FORWARD-DROP für Controller-IP (oder wlan0 down) 90 s | S2′-Signatur; Nachlieferung durch Controller nach Ende? | SYN/Retransmissions ohne Antwort; Neuaufbau nach Ende | Wenn der Controller nach Ende nachliefert, ist „Unterdrückung“ nur Verzögerung |
| T3 | **Selektive Blockade**: FORWARD-DROP nur während 30 s um ein Ereignis, Lebenszeichen passieren lassen (z. B. `-m length` oberhalb der 35/31-B-Pakete oder zeitlich getriggert); gleichzeitig App beobachten | Bleibt die App-Benachrichtigung aus? Bleibt die Verbindung „lebendig“? Ist der Stau ereignisgekoppelt sichtbar? | Ereignisblock wiederholt, Lebenszeichen laufen; Benachrichtigung bleibt aus oder kommt nach Freigabe | **Kernkriterium:** Kommt die Benachrichtigung nach Freigabe doch an (TCP liefert nach), ist S6 im Testbed nur Verzögerung → Ergebnis B. Bleibt sie aus und ist der Stau an A1 gekoppelt → S6 bedingt reproduzierbar |
| T4 | Wiederholung T3 ohne Ereignis (Negativkontrolle) | Erzeugt die Regel allein Artefakte? | kein Stau, weil kein Ereignisblock | Stau trotzdem → Regel verrät Szenario (Artefakt) |
| T5 | Sniffer 60 s stoppen bei Ereignis | S5-Signatur passiv (Counter-Lücke) | Counter springt, A3 normal | – |

Aufwand: 1 Tag Vorbereitung (Regeln, Sichtbarkeitstest, App-Protokollierung) +
0,5 Tag Aufnahmen + 0,5 Tag Sichtung ≈ 2 Tage (±0,5). Auswertung mit vorhandenen
Werkzeugen (`analyse_kern.py` Blöcke/Verbindungen, `build_candidates_a3.py`,
Live-Tracker A1 im Replay).

---

## E. Bewertung des IDS-MVP

- **Eingaben:** A1 ↔ A3 allein reicht **nicht** für die Interception-Frage: Am
  lokalen Pfad gibt es keinen beobachtbaren Eingriffspunkt, und S1/S2 sind dort nur
  „Client fehlt“. Nötig ist A2 als Kanalzustandsquelle (Lebenszeichen, SYN ohne
  Antwort, Neuaufbau, Wiederholungen) und, für S6, die ereignisgekoppelten
  A2-Blöcke (nur C/D).
- **Zeitfenster:** ableitbar: A1-Latenz 4,6 s + A3 0,25–0,8 s (+781-B-Fälle 0,4–1,1 s
  später); A2 App-Abfrage ~20,14 s → Fenster A2 ≥ 25 s; Verzögerungen verschieben
  das Fenster, daher Fenster-Sensitivität berichten.
- **Zulässige Entscheidungen:** konsistent; „lokaler Pfad trägt nicht“ (Client
  fehlt, mit Beleg 8444-Stille); „IP-Pfad nicht verfügbar“ (eth0-Stille oder SYN
  ohne Antwort); „verspätet“; „Beobachtungsverlust am Funk“ (Counter-Lücke);
  „Cloud-Pfad gestört, zeitlich an Ereignis gekoppelt“. **Nicht zulässig:** „Angriff
  erkannt“ und „Meldung unterdrückt“ ohne unabhängigen Zustellnachweis.
- **Gefahr, nur den Client-Zustand zu erkennen:** real. Ohne T3 würde das IDS
  ausschließlich S1/S2 vom Normalfall trennen. Das wäre Störungserkennung, keine
  Angriffserkennung, und muss so benannt werden.
- **Vierter Ausgang „unerwartetes IP-Ereignis“:** für die Interception-Frage nicht
  nötig; nützlich nur als S5-Indikator (Beobachtungsverlust am Funk). Optional.
- **Einfacherer Detektor:** ja. Ein Zustandsautomat über Kanalzustände
  (8444-Zyklus aktiv, 443-Lebenszeichen, Stau/Neuaufbau) plus ereignisweiser Abgleich
  genügt; keine ML.
- **Baselines:** „fehlend = Alarm“ mit gleichem Fenster ist fair; HAWatcher-60 s
  optional. Oracle- vs. Classifier-Ereignisse bleibt eine Evaluationsbedingung.
- **Vorbedingungen vor Implementierung:** T0 (Sichtbarkeit), T2/T3 (Nachlieferung,
  Selektivität, App-Nachweis), Festlegung Konfiguration D, Dokumentation der
  iptables-/dnsmasq-Konfiguration auf dem Pi, Client-Verhalten bei Transportfehler
  (ggf. `--max-time` und Reconnect ergänzen, sonst sind S1 und S2 am lokalen Pfad
  identisch).

---

## F. Abschließende Entscheidung: **B – nur eingeschränkt untersuchbar**

Begründung: (1) Selektive Event Interception ist am lokalen Pfad konstruktionsbedingt
nicht beobachtbar (Beobachter = Empfänger; `berichte/historie/repo-analyse.md` Z. 226–228;
`IDS_Projekt_Anmerkungen.md` Z. 1271–1272). (2) Am Cloud-Pfad ist eine
router-seitige Blockade realisierbar und sichtbar, entspricht dem ChatterHub-Modell,
erzeugt aber Transportstau statt stillem Verschwinden; ob die Meldung endgültig
ausbleibt oder nachgeliefert wird, ist ungeklärt (T3). (3) Ereignisse sind an A2 nur
mit App und nur schwach sichtbar (FF1.2: Macro-F1 0,33–0,45); eine ereignisweise
Aussage „diese Meldung wurde unterdrückt“ ist damit nicht belastbar. (4) Legitime
Ursachen (S1–S5) sind reproduzierbar und untereinander über eth0-Indizien weitgehend
trennbar; das ist der gesicherte Teil.

**Eine engere Alternative (empfohlen):** FF2 als Frage nach **Beobachtbarkeit und
Unterscheidbarkeit von Unterbrechungen der Meldekette aus passiven Metadaten**, mit
der router-seitigen Blockade des Cloud-Pfads als einzigem Angriffsvertreter:

> *Welche Unterbrechungen der Funk-IP-Meldekette eines Smart-Home-Controllers
> (Client-Ausfall, Verbindungsabbruch, Verzögerung, Beobachtungsverlust, router-seitige
> Blockade des Cloud-Pfads) lassen sich durch einen passiven, schlüssellosen
> Konsistenzabgleich von Funk- und IP-Beobachtung erkennen und nach Ursache trennen,
> und welche bleiben nicht entscheidbar?*

Literaturbezug unverändert: Event Loss/Interception als Klasse (HAWatcher S. 4;
CP-IoT S. 15), kompromittierter Router (ChatterHub S. 2, 11–12), logfreie Erkennung
offen (CP-IoT S. 13), legitime Ursachen (CP-IoT S. 15; Dash S. 9–10), Standardregel
„fehlend = Alarm“ (Jiang S. 4; Sadikin S. 16; Lara S. 12), nicht-binärer Ausgang
(van der Aa S. 6; Pegoraro S. 25). Der Erkenntnisbeitrag ist dann ehrlich: eine
Beobachtbarkeitsmatrix mit nachgewiesenen Grenzen, in der „Unterdrückung“ nur als
„an Ereignisse gekoppelte Blockade“ erscheint und am lokalen Pfad prinzipiell
unsichtbar bleibt. Ein negatives T3-Ergebnis wird Teil der Antwort.

Nicht empfohlen: die ursprüngliche Fassung „Unterdrückung sicherheitsrelevanter
Meldungen erkennen“ beizubehalten, weil der Wirkungsnachweis am lokalen Pfad fehlt
und am Cloud-Pfad von einem noch offenen Versuch abhängt.

---

## G. Nächster konkreter Arbeitsschritt

1. Auf dem Pi den Ist-Stand dokumentieren: `iptables -S`, `iptables -t nat -S`,
   `tc qdisc show`, dnsmasq-Status, tshark-Version (nur lesen, in `docs/` ablegen).
2. T0 und T3 als Erstes durchführen (Konfiguration D, App auf dem Handy mit
   protokollierten Benachrichtigungszeiten): Sichtbarkeit der qdisc und Frage
   „Nachlieferung oder endgültiger Verlust“. Das entscheidet zwischen B-eng
   (Alternative in F) und einem Rest von A (ereignisgekoppelte Blockade erkennbar).
3. Erst danach FF2 im Wortlaut festlegen und den Zustandsautomaten (Abschnitt E)
   implementieren; vorher den Client um `--max-time` und Reconnect ergänzen, sonst
   sind S1 und S2 am lokalen Pfad nicht trennbar.

Keine Datei außer diesem Bericht wurde geändert; Forschungsfragen und LaTeX
unverändert.
