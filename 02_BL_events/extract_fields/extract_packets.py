#Umsetzung in Stufe 2: nach dem Einlesen jeder Paket-CSV sort_values("frame_time_epoch", kind="stable"), danach erst IAT und Fensterzuordnung.
## -->  alle Kanäle, nicht nur die fünf auffälligen Dateien 

##Umsetzung: frame_time_epoch als Text einlesen und in Integer-Nanosekunden umrechnen, oder mit Decimal arbeiten. Für pandas ist pd.to_datetime(..., unit=None) mit datetime64[ns] ebenfalls exakt.

##Für jeden Run gilt:

##gueltig_von  = max(erster ETH0-Zeitstempel, erster Zigbee-Zeitstempel)
##gueltig_bis  = min(letzter ETH0-Zeitstempel, letzter Zigbee-Zeitstempel##)
##Dieses Fenster wird in Stufe 2 als zwei Spalten je Run geführt und in der QC ausgegeben. Alle Fenster für Ereignisse und für die Nullverteilung werden darauf beschnitten.


##Grundgesamtheit nicht die ETH0-Dauer sein, sondern der gemeinsame Bereich. Sonst entstehen Fenster ohne Zigbee-Abdeckung, in denen zigbee-basierte Merkmale strukturell leer sind — das Modell würde „kein Zigbee-Frame" als Signal lernen, obwohl es ein Aufnahmeartefakt ist.

#Betroffene Runlängen: 0,0–7,5 s Abzug je Run, bei B-LONG 1,9 s von 86 400 s.