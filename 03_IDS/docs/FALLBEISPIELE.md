# FF2 – Vier reale Fälle durch die gesamte Implementierung (Stand 20.10.2026)

Alle Zahlen stammen aus `03_IDS/output/e0_entscheidungen.csv` (Zelle `classifier_lrxdetektor`), `02_BL_events/pipeline_output/problem_b/kandidaten_gt.csv`, `klassifikation/vorhersagen.csv` (pooled, LR), `a3/kandidaten_roh.csv` und `prepared/ground_truth/api_events.csv`. Zeiten relativ zum A1-Root (`root_ns`). Code-Pfad je Schritt in Klammern.

## Fall 1 – korrekt rekonstruiertes und lokal zugestelltes Öffnen (E-W-B run02, Root `k00005`, 160,9 s)

| Schritt | Was passiert | Daten | Code |
|---|---|---|---|
| Physische Handlung | Bediener öffnet das Fenster, Tastendruck-Label `window_open` Trial 3 | `events.csv` | – |
| Sensormeldung (R) | Statuswechsel CLOSED→OPEN als 52-B-Datenframe, Anker ok | `events_anker.csv`, `E-W-B_run02_0005` | `prepare/build_zigbee_ground_truth.py` |
| A1-Kandidat und Merkmale (S) | 52-B-Frame Knoten→Koordinator wird Root (R1); Kontext −0,5/+4,5 s: `n_k2c_52 = 2` (zweiter Frame = Erschütterungsreport nach 1,87 s), `n_c2k_43 = 2`, `n_polls = 8`, `erster_poll_s = 0,50`, `n_ack_pending = 2` | `kandidaten_gt.csv` | `problem_b/build_candidates.py`, `features/build_features.py` |
| A1-Klassifikation (S) | LR (OOF, Falte 2): `window_open` mit p = 1,00; B1_trigger: nicht unterdrückt → **Alert** | `vorhersagen.csv`, `dedup/meldungen.csv` | `problem_b/classify_candidates.py`, `regeln.py` |
| A3-Kandidat (S) | Long-Poll-Verbindung weicht vom Leerlaufzyklus ab: Blockfolge `4226\|1551 > 781\|1457 > neu 1004\|31`, Beginn **−0,010 s** vor dem Root (Pi-Uhr vs. Sniffer-Uhr), Nutzlast 1004 → Tabelle: `window_open` | `a3/kandidaten_roh.csv`, `a3_tabelle_primary.csv` | `problem_b/build_candidates_a3.py`, `ids/eingaben.a3_detektor` |
| Paarung | Fenster [−0,5; +1,5] s enthält genau diesen Kandidaten; der zweite Kandidat (1060 = shock, +1,86 s) liegt außerhalb und gehört zur induzierten Erschütterung | – | `ids/entscheider.paare_kausal_fenster` |
| Entscheidungszeit | `t_dec = root + 4,6 s`; Indikatoren bei `t_dec`: `a3_pfad = aktiv`, keine Stille, keine Lücke | – | `ids/zustand.Zustand.at` |
| IDS | IDS0, IDS0_naiv, IDS1: **konsistent**; kein Klassenkonflikt (A1 `window_open` = A3 `window_open`) | `e0_entscheidungen.csv` | `ids/entscheider.entscheide` |
| Referenz (R) | API-Klartext `ShutterContact OPEN` **+0,131 s** nach dem Root; danach `VIBRATION_DETECTED` +1,965 s; Client-Log: Zyklus in den 40 s vor `t_dec` ohne Fehler → Pfad verfügbar | `api_events.csv`, `longpoll_events.jsonl` | `ids/referenz.bewerte` |
| Bewertung | `richtig` | – | `ids/referenz.kategorie` |

**Erkenntnis:** Der Zustellblock beginnt vor dem Klartext-Empfang (−0,010 s gegen Root; Klartext +0,131 s), weil der Block mit dem Beginn der Antwort startet und `entscheidbar_ns` erst am Blockende liegt. Der Normalfall braucht keine Qualitätsinformation; alle drei Varianten stimmen überein. 128 von 143 Entscheidungen der Classifier-Zelle verlaufen so.

## Fall 2 – A1-Fehlalarm: Statusreport ohne Zustandswechsel (E-M-B run03, Root `k00007`, 676,8 s)

| Schritt | Was passiert | Daten |
|---|---|---|
| Physische Handlung | keine: Bewegungsmelder-Run, das Fenster wird nicht berührt; nächstes Label (Bewegung) 133 s entfernt | `labels.csv` |
| Sensormeldung (R) | kein Statuswechsel in `zigbee_events.csv` → `gt_typ = ohne_referenz`; die GT-Statistik zählt in E-M-B 9–11 „Statusreports ohne Wechsel“ je Run | `zigbee_run_gt.csv` |
| A1-Kandidat (S) | 52-B-Datenframe des **Kontaktsensors** (0x748c) mit 43-B-Antwort und 11-Poll-Kette; einziger 52-B-Frame des Knotens im Run; `zweiter_52_vorhanden = 0`, `n_polls = 8`, `erster_poll_s = 0,50` → Signatur wie eine Ereignismeldung ohne Folgeframe | Rohframes `prepared/zigbee/E-M-B/run03` |
| A1-Klassifikation (S) | LR: `shock` (p = 0,59; `window_close` 0,40); B1: nicht unterdrückt → **Alert** | `vorhersagen.csv` |
| A3 (S) | kein Kandidat innerhalb ±10 s | `kandidaten_roh.csv` |
| IDS | IDS0, IDS0_naiv: **Alarm**; IDS1: Pfad aktiv, keine Lücke → **Alarm** | `e0_entscheidungen.csv` |
| Referenz (R) | keine API-Meldung ±10 s; Pfad verfügbar | `api_events.csv` |
| Bewertung | `unbegruendet_a1_fehlalarm` | – |

**Erkenntnis:** Der Controller stellt Statusreports ohne Zustandswechsel nicht an den Long-Poll zu; der passive Beobachter sieht aber einen Frame, der von einer Erschütterung ohne Folgeframe nicht zu unterscheiden ist (identische Primärsignatur `K>C:52 C>K:43`). Alle 14 Alarme der Classifier-Zelle auf E0 haben diese Ursache (12 2-h-Berichte in B-LONG, 2 Kontaktsensor-Reports in E-M-B); sie bestimmen die Fehlalarmrate der Kette (0,483 je h auf 31,06 h). Für FF2.3: Diese Alarme entstehen ausschließlich aus A1-Fehlalarmen; die Oracle-Zellen haben sie nicht. Welcher Mechanismus den Report auslöst (Attributbericht, Check-in), ist ohne Schlüssel nicht bestimmbar.

## Fall 3 – Zustellung mit tabellenfremder Nutzlast (E-W-B run01, Root `k00001`, 45,0 s)

| Schritt | Was passiert | Daten |
|---|---|---|
| Physische Handlung | Öffnen, Trial 1 (erstes Ereignis des Runs) | `events.csv` |
| Sensormeldung (R) | OPEN-Report, Anker ok | `events_anker.csv` |
| A1 (S) | LR `window_open` p = 1,00; zweiter 52-B-Frame nach 1,96 s; Alert | `vorhersagen.csv` |
| A3 (S) | erster Kandidat **+1,114 s** nach dem Root mit Blockfolge `4226\|1551 > neu 1785\|1488` und Nutzlast **1785 B** = 1004 + 781 B; die 781-B-Komponente ist der sonst eigene Block `781\|1457`, der hier mit der Ereignisantwort verschmilzt (erste Antwort nach dem Subscribe). Tabelle: **unknown**. Zweiter Kandidat +2,37 s: 1841 B = 1060 + 781 (Erschütterung), ebenfalls unknown | `kandidaten_roh.csv`, `regeln_a3.py` („auch nicht bekannte Nutzlast + 781 B“) |
| Paarung | Kandidat liegt im Fenster [−0,5; +1,5] s (bei D6 ±0,5 s läge er außerhalb) | – |
| IDS | IDS0: unknown ist kein Zustellnachweis → **Alarm**; IDS0_naiv: **konsistent**; IDS1: Pfad aktiv → **Alarm** | `e0_entscheidungen.csv` |
| Referenz (R) | API `ShutterContact OPEN` **+1,299 s**, `VIBRATION_DETECTED` +2,549 s; Pfad verfügbar | `api_events.csv` |
| Bewertung | IDS0/IDS1: `unbegruendet_zustellung_vorhanden`; IDS0_naiv: `richtig` | – |

**Erkenntnis:** Der einzige Fall in E0, in dem IDS0 und IDS0_naiv differieren. Die eingefrorene Tabellenregel kostet hier einen unbegründeten Alarm (1 von 117 Zielen), weil die A3-Nutzlast systemabhängig verschoben ist; die naive Regel wäre hier richtig, versagt aber in der Fehlerschleife (Fall 4). Der Fall zeigt auch, warum das Fenster bis +1,5 s reicht: die Zustellung erfolgte 1,1–1,3 s nach dem Funkframe. In der FF2.3-Fehlerbilanz erscheint er als `a3_nur_unknown`.

## Fall 4 – 2-h-Bericht in der Langzeitaufnahme (B-LONG run01, Root `k00001`, 7 053 s) und die Fehlerschleife danach

Der 2-h-Supervisionsbericht ist ein 52-B-Frame ohne Zustandswechsel (`gt_typ = bericht_2h`); LR: `shock` (p = 0,58); kein A3-Kandidat, keine API-Meldung → Alarm, `unbegruendet_a1_fehlalarm`; zwölf solcher Alarme in 24 h ergeben die Baseline-Fehlalarmrate 0,462 je h. 37 s nach dem letzten dieser Berichte (86 268 s) beginnt bei 86 305 s die Fehlerschleife des Clients (Abonnement 24 h alt): im Gültigkeitsfenster der Aufnahme (bis 86 398 s) 74 Fehlerantworten und 73 A3-Kandidaten mit Nutzlast 1630 im 1,33-s-Takt, Indikator `fehlerschleife` 89,9 s lang; das Client-Log lief 62 min länger (2 939 Fehlerantworten insgesamt). Kein A1-Alert fällt hinein; dass Sensormeldungen in dieser Phase ausbleiben, ist nicht beobachtet (Hypothese H7-b). Hätte einer hineingefallen: IDS0_naiv „konsistent“ (falsch, Verkehr ≠ Zustellung), IDS0 „Alarm“, IDS1 „nicht entscheidbar“. Genau dieser Fall wird in E7 kontrolliert erzeugt (`AUFNAHMEPLAN_E1_E7.md`).
