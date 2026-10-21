# FF2 – Evaluationsprotokoll (Version 1, 20.10.2026)

Verbindliches Protokoll für die Auswertung von FF2.1–FF2.3. Technische Festlegungen: `03_IDS/docs/SPEZIFIKATION_v1.md` (eingefroren 19.10.2026); Code: `03_IDS/`. Aufnahmen: `03_IDS/docs/AUFNAHMEPLAN_E1_E7.md` (Entwurf, nicht freigegeben). Änderungen am Protokoll nur mit neuer Version und Begründung; nach Beginn der Bestätigungsläufe (E1, E7) keine Änderung von Regeln, Schwellen, Fenstern, Kategorien.

## 1. Zuordnung Lücke → Forschungsfrage → Experiment → Messgröße

| Lücke (Synthese v3; Zuordnung durch die Literaturprüfung zu bestätigen) | FF | Experiment | Messgröße |
|---|---|---|---|
| L2.5 Beobachtbarkeit definierter Störungen je Position | FF2.1 | E0 (Fehlauslösung), E1 (Client-Stopp), E7 (Verfall), natürliche Counter-Lücken, E4 optional | Indikator-Fehlauslösung je h; Latenz Stopp → `inaktiv`, Verfall → `fehlerschleife`, Lücke → Counter-Sprung; Beobachtbarkeitsmatrix mit „ununterscheidbar“-Zellen |
| L2.2 Beobachtungsqualität als Entscheidungszustand im Strom gegen „fehlend = Alarm“ | FF2.2 | E0, E1, E7, E2 | je Variante: begründete/unbegründete Alarme, korrekte/unbegründete Enthaltungen, Übersehen (real, synthetisch), Anteil nicht entscheidbar, Latenz |
| L2.3 Fehlerfortpflanzung Vorstufe → Detektor mit Oracle-Baseline | FF2.3 | FF2.3-Zellen auf E0 (vorhanden), E7 | Differenzen der Zellen, disjunkte Fehlerbilanz je Sensormeldung |

## 2. Beobachterperspektive

Betreiber am Controller-Anschluss (eth0-Metadaten) mit Funksniffer; kein Zigbee-, kein TLS-Schlüssel, keine Plattformlogs; lokaler Long-Poll-Client als Voraussetzung für A3; dessen Klartext nur Referenz. Entscheidungen nur aus Daten ≤ `t_dec`.

## 3. Versionierte Regeln und Schwellen (v1)

Fenster [−0,5; +1,5] s; `t_dec = max(root + 4,6 s, entscheidbar_ns)`; `a3_pfad` 40 s / Fehlerschleife ≥ 4 Aufbauten je 10 s; `eth0_still` 30 s; `a2_luecke` 30 s (Kontext); `a1_funk` 60 s; Zustellnachweis = tabellenbekannte Nutzlast (8 Werte); Client-Log-Referenz 40 s; Nachlauf 60 s. **Alle Schwellen stammen aus E0 (Baselines B, B-LONG) und den FF1-Entwicklungsruns; E0-Kennzahlen sind Entwicklungskennzahlen.** Sensitivität (berichten, nicht wählen): Fenster ±0,5 / +3,0 s; Schwellen ±1 Takt; Nutzlasttabelle mit/ohne +781-B-Varianten (nur als Sensitivität, Regel bleibt).

## 4. Daten- und Referenzquellen

Siehe Spezifikation Abschn. 3. Entwicklungsdaten: E0 (27 B/D-Runs, 31,06 h). Bestätigungsdaten: E1 (≥ 2 Läufe), E7 (2 Läufe), E4 optional; erst nach Einfrieren (Manifest, Code-Stand) aufgenommen und ausgewertet. Ausgeschlossen überall: `E-W-B-GEN`, `E-COMBI`.

## 5. Untersuchungsbedingungen, Positiv- und Negativkontrollen

| Bedingung | Rolle | Positivkontrolle für | Negativkontrolle für |
|---|---|---|---|
| E0 Normalbetrieb | Nullbaseline; Fehlauslösung | – | Alarme (0 reale Nichtzustellungen), Enthaltungen (0) |
| E1 Client-Stopp | Pfad gestoppt | `a3_pfad = inaktiv`, korrekte Enthaltung | Enthaltung außerhalb des Stopps |
| E7 Verfall | Pfad unzuverlässig, erwartete reale Nichtzustellung | begründeter Alarm (IDS0), `fehlerschleife` (IDS1) | Zustellung vor/nach Verfall |
| E2 synthetische Nichtbeobachtung | Funktionskontrolle Matcher/Fenster | Meldequote 100 % | – |
| natürliche Counter-Lücken, E-W-D run01 | Funkseite | Counter-Sprung, A3 ohne A1 | – |
| E4 optional | Funkseite kontrolliert | Latenz | – |

## 6. Oracle- und Classifier-Vergleiche (FF2.3)

Zellen: Oracle×Oracle, Classifier×Oracle, Oracle×Detektor, Classifier×Detektor (LR; RF, D7 als Zusatz), jeweils IDS0, IDS0_naiv, IDS1, auf denselben Runs, Zeitregeln und Referenzen. Populationen unterscheiden sich absichtlich (Oracle 117 Alerts; Classifier LR 143): Unterschiede werden als A1-Fehlalarm, A1-Fehlen, Klassenverwechslung, A3-Detektor-/Zuordnungs-/Nutzlastfehler ausgewiesen (Fehlerbilanz, Priorität `a1_fehlen > a1_klasse_falsch > a3_fehlt > a3_nur_unknown > a3_ausserhalb_fenster > ok`). Zulässige Kausalaussage: „Der Wechsel genau einer Eingabe verändert die Entscheidungen um …“; unzulässig: Aussagen über Erkennung realer Inkonsistenzen außerhalb von E7.

## 7. Metriken und Nenner

| Kennzahl | Zähler | Nenner |
|---|---|---|
| unbegründete Alarme je h | `unbegruendet_*` | Exposition der Population (E0: 31,06 h) und Baseline-Stunden (25,98 h), beide |
| Erkennung (E7, E2) | begründete Alarme | Entscheidungen mit `ref_zustellung = nein` (E7) bzw. entfernte Einträge (E2) |
| Anteil nicht entscheidbar | `nicht_entscheidbar` | Entscheidungen der Variante |
| korrekte Enthaltung | `enthaltung_korrekt` | `nicht_entscheidbar` |
| Informationsverlust | Nichtzustellungen ohne Alarm (nach `ref_pfad`) | Nichtzustellungen gesamt |
| A1-Fehlen | Sensormeldungen ohne Alert | Sensormeldungen (117 in E0) |
| Indikatorlatenz | Zeit Ereignis → Zustandswechsel | je Störepisode |
| Fehlauslösung | Episoden `inaktiv`/`fehlerschleife`/`eth0_still` bei verfügbarem Pfad laut Client-Log | Stunden |

## 8. Zeitliche Entscheidungsregeln

Kausale Paarung in Zeitfolge, eins zu eins, nächster freier Eintrag; `t_dec` wie oben; Indikatoren bei `t_dec` aus Daten ≤ `t_dec`; keine rückwirkende Umdeutung; Entscheidungen innerhalb der Indikatorlatenz werden gesondert ausgewiesen.

## 9. Statistische Auswertung

Zählungen mit festen Nennern; Wilson-Intervalle nur deskriptiv; Spanne je Run; keine Signifikanztests bei ≤ 3 Läufen; Ereignisse eines Runs gelten als abhängig (ein Bediener, festes Raster). Ergebnisse werden je Lauf und gepoolt berichtet.

## 10. Sensitivitätsanalysen

Fenster (±0,5; +1,5; +3,0 s), Schwellen ±1 Takt, Nutzlasttabelle ±781-B-Varianten, Classifier LR/RF/D7, Client-Log-Referenzfenster 40 s vs. 70 s (zwei Zyklen). Keine Variante wird nach Ergebnis gewählt.

## 11. Fehlende und unsichere Referenzen

Anker `zeit_unsicher`/`kein_zigbee`: nicht in Hauptkennzahlen, in der Detailtabelle geführt. Run ohne Client-Log: `ref_pfad = unbekannt`, keine Bewertung der Enthaltung. Verspätete Zustellung (+1,5 bis +60 s): `verspaetet`, zählt als Zustellung; nach Re-Subscribe nachgelieferte Meldungen: eigene Kategorie, keine Zustellung des Ereignisses. Sniffer-Lücke im Störfenster: Ausschluss des Laufs (vorab).

## 12. Unabhängige Bestätigungsläufe

Vor der ersten Aufnahme: Spezifikation v1 und `03_IDS/output/manifest.json` (SHA-256 der Eingaben) sowie der Code-Stand werden festgehalten (Commit nur auf Anweisung). Auswertung von E1/E7 mit unveränderten Skripten; Abweichungen von den Hypothesen werden berichtet. Keine Schwellenänderung nach Sicht auf E1/E7; eine Änderung erzeugt Version v2 und erfordert neue Bestätigungsläufe.

## 13. Kriterien „Forschungsfrage beantwortet“

- **FF2.1:** beantwortet, wenn für jede Störart (Stopp, Verfall, Funklücke; Uplink aus natürlichen Fällen) Erkennbarkeit, Latenz und Fehlauslösung mit Referenz vorliegen und die Ununterscheidbarkeiten benannt sind; auch bei negativen Befunden (z. B. Funk nur rückblickend).
- **FF2.2:** beantwortet, wenn IDS0, IDS0_naiv und IDS1 auf E0, E1, E7, E2 in allen fünf Dimensionen vorliegen und E7 die Frage „Enthaltung vs. begründeter Alarm bei realer Nichtzustellung“ in eine der beiden Richtungen entschieden hat; das Null-Ergebnis auf E0 ist Teil der Antwort. Nicht beantwortet, wenn E7 ausfällt (dann Eingrenzung auf Entscheidungsverschiebung, Rückfrage L-1).
- **FF2.3:** beantwortet mit der Fehlerbilanz aller Zellen auf E0 und E7; bereits jetzt belegt für E0 (Nullbaseline, 14 A1-Fehlalarme, 2 A1-Fehlen, 16 Klassenverwechslungen, 1 Nutzlastfall).
