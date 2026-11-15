# SignalDuino for Home Assistant

## Ziel

Diese Custom Integration soll Funktelegramme eines ESP32 mit CC1101 empfangen und in Home-Assistant-Geräte und Ereignisse übersetzen. Die Firmware soll zunächst 433.92 MHz mit ASK/OOK empfangen. 868 MHz und Senden sind spätere Ausbaustufen.

Als Referenz dienen die Empfangs- und Protokolldaten aus [Ralf9/SIGNALDuino](https://github.com/Ralf9/SIGNALDuino/tree/dev-r422_cc1101) und [Ralf9/RFFHEM](https://github.com/Ralf9/RFFHEM). Das ELEPOWSTAR-Klingelsignal ist noch nicht aufgenommen. Intertechno/PT2262 ist daher eine Arbeitshypothese, keine bestätigte Gerätezuordnung.

## Architektur

1. Der CC1101 demoduliert das Funksignal; ESPHome `remote_receiver` erfasst die Roh-Timings.
2. Die lokale ESPHome-Komponente `signalduino_ms` gruppiert die Pulse zu `P`-Mustern und serialisiert `MS;P...;D=...;CP=...;SP=...;`.
3. ESPHome sendet die vollständige MS-Zeile als `esphome.signalduino_ms`-Event mit `source_id` über die Native API an Home Assistant. Die `radio_frequency`-Entities bleiben für RF-Fähigkeiten und den vorbereiteten Sendepfad vorhanden.
4. Die Integration filtert nach `source_id`, loggt und demoduliert das MS-Format für das vermutete ITv1-Protokoll 3. Unbekannte Signale werden nicht automatisch als Geräte angelegt.
5. Nach erfolgreicher Dekodierung erzeugt die Integration ein Home-Assistant-Gerät pro Senderadresse und ein `event`-Entity für Tastendrücke.

Die Roh-Timings bleiben innerhalb ESPHome. Die lokale Komponente gruppiert sie auf dem ESP und erzeugt den SignalDuino-MS-Text. `homeassistant.event` sendet diesen dann als Nutzdatenfeld im Native-API-Event `esphome.signalduino_ms`, ohne MQTT oder einen Textsensor-Zustand zu verwenden.

Die Komponente bildet das MS-Feldformat und eine erste pulsbasierte Mustergruppierung nach. Sie ist noch keine vollständige, zustandsgetreue Portierung der `SignalDetectorClass` aus `signalDecoder4.cpp`; Details wie Wiederholungszusammenfassung und Framegrenzen müssen mit realen Klingelaufnahmen gegen das Original verglichen werden.

Die ESPHome-`radio_frequency`-Schnittstelle ist experimentell. ESPHome und Home Assistant müssen eine kompatible Version mit RF-Empfang über die Native API verwenden. Die `frequency`-Angabe an der RF-Entität beschreibt deren Fähigkeiten; die CC1101-Abstimmung erfolgt mit `cc1101.frequency`.

## ESPHome-Konfiguration

Die vollständige Node-Konfiguration liegt in [esphome/signalduino_rx.yaml](esphome/signalduino_rx.yaml). Sie bindet die lokale Komponente aus `esphome/components/signalduino_ms` ein (`path: components` ist relativ zu dieser YAML) und gleicht die frühere, funktionierende Konfiguration ab: GDO0/GPIO16 ist die TX-Datenleitung, GDO2/GPIO17 der separate RX-Eingang. Senden schaltet den CC1101 vorübergehend in TX und danach zurück in RX. Die Integration erwartet den `source_id` aus den ESPHome-Substitutions. Zwei Radio-Frequency-Entities exponieren Empfang und Senden; WLAN-Signal, Uptime, ESPHome-Version und Restart stehen zur Diagnose bereit. Ein Fallback-Access-Point ist deaktiviert. Die Datei enthält API-Verschlüsselung und damit verschlüsseltes OTA. Lege lokal `esphome/secrets.yaml` mit `wifi_ssid`, `wifi_password` und `esphome_api_encryption_key` an; die Datei wird von Git ignoriert. Das Board ist auf `esp32dev` gesetzt wie in der Referenzkonfiguration; beim Wemos D1 mini ESP32 und Zy-ESP32E die jeweilige ESPHome-Boardkennung und GPIO-Aufdrucke prüfen.

`dump: raw` ist für die Inbetriebnahme hilfreich und kann nach erfolgreichem Empfang entfallen. Die endgültigen Werte für Filter, Idle-Zeit, SPI-Pins und CC1101-Parameter müssen mit dem verwendeten ESP32-Board und CC1101-Modul geprüft werden.

## Hardwareverdrahtung

Das DSUN-CC1101-Modul wird per SPI angeschlossen. `SI` ist MOSI (Daten zum CC1101), `SO` ist MISO (Daten vom CC1101). In der abgeglichenen RX/TX-Konfiguration liegt GDO0 an GPIO16 und wird vom `remote_transmitter` angesteuert; GDO2 an GPIO17 liefert die Empfangsdaten an `remote_receiver`.

| DSUN CC1101 | Wemos D1 mini ESP32 | Zy-ESP32E | Zweck |
| --- | --- | --- | --- |
| VCC | 3V3 | 3V3 | Versorgung, 3.3 V |
| GND | GND | GND | Gemeinsame Masse |
| SCK | D5 / GPIO18 | GPIO18 | SPI-Takt |
| MISO / SO | D6 / GPIO19 | GPIO19 | SPI-Daten vom CC1101 |
| MOSI / SI | D7 / GPIO23 | GPIO23 | SPI-Daten zum CC1101 |
| CSN | D8 / GPIO5 | GPIO5 | SPI Chip Select |
| GDO0 | D4 / GPIO16 | GPIO16 | TX-Datenleitung |
| GDO2 | D3 / GPIO17 | GPIO17 | RX-Datenstrom |

Diese Aufteilung entspricht der früher funktionierenden Konfiguration. ESPHome schaltet den CC1101 über `cc1101.begin_tx`/`begin_rx` passend zum Sendezyklus um.

Die Zy-ESP32E-Angaben sind GPIO-Nummern, keine zugesicherten Header-Aufdrucke; vor dem Anschluss die Platinenrevision prüfen. GPIO5 ist beim klassischen ESP32 ein Strapping-Pin. Diese CSN-Belegung wurde bereits erfolgreich verwendet; falls der ESP32 mit angeschlossenem Modul nicht zuverlässig startet, zuerst den CSN-Pin und dessen Pegel während des Bootens prüfen. Das CC1101-Modul mit 3.3 V versorgen, alle GNDs verbinden und keine 5-V-Logik an die CC1101-Signale legen.

## Intertechno-Beispiel

RFFHEM führt ITv1/PT2262 als Protokoll 3. Die Definition beschreibt `one = [3, -1]`, `zero = [1, -3]` und Sync `[1, -31]`, jeweils relativ zur erkannten Taktzeit. Ein gekürzter SIGNALduino-Mitschnitt aus diesem Protokoll sieht beispielsweise so aus:

```text
MS;P1=-905;P2=896;P3=-317;P4=303;P5=-9299;D=454123...;CP=4;SP=5;
```

`P1` bis `P5` sind Pulsdauern mit Vorzeichen: positiv für High/Mark, negativ für Low/Space. `D` ist keine Bitfolge, sondern eine Folge von Verweisen auf diese Muster. `CP=4` und `SP=5` verweisen auf Clock- und Sync-Muster.

Mit den Beispielzeiten entspricht `P4=303` ungefähr einer Takteinheit. Damit gilt:

- `P2=896` gefolgt von `P3=-317` ist ungefähr `[3, -1]`, also eine `1`.
- `P4=303` gefolgt von `P1=-905` ist ungefähr `[1, -3]`, also eine `0`.
- `P4=303` gefolgt von `P5=-9299` ist ungefähr `[1, -31]`, also die Sync-Pause und Frame-Grenze.

Im vollständigen Mitschnitt beginnt `D` mit `45` für die Sync-Sequenz; danach werden die Puls-Paare zu Symbolen demoduliert. Die ESPHome-Komponente normalisiert die Pulsdauern und bildet daraus die MS-Muster; die Integration dekodiert anschließend die Sequenz nach der ITv1-Definition. Das genaue Aufteilen in Adresse, Taste und Befehl wird anhand der echten Klingelaufzeichnungen verifiziert; ELEPOWSTAR darf nicht allein aufgrund der Vermutung als Intertechno behandelt werden. Protokoll 17 ist eine andere Arctech/Intertechno-Variante und wird nicht mit ITv1 gleichgesetzt.

## Home-Assistant-Gerät

Die erste Version ist empfangsseitig. Eine Klingel-Taste wird deshalb als Ereignis und nicht als schaltbarer `switch` modelliert.

1. Beim Einrichten trägt der Benutzer dieselbe `source_id` ein wie in `esphome.signalduino_rx.yaml`.
2. Die Integration hört auf `esphome.signalduino_ms` und verarbeitet ausschließlich Events mit dieser `source_id`.
3. Ein neuer Sender wird erst angelegt, wenn derselbe vollständige 24-Bit-Frame zweimal innerhalb von zwei Sekunden empfangen wurde. Das reduziert Fehlgeräte durch einzelne zufällige Frames.
4. Für PT2262-kompatible Frames bilden die ersten acht Tristate-Symbole die Gerätekennung; bei EV1527-kompatiblen Frames dienen die ersten 20 Bits als Kennung. Tasten-/Befehlsdaten sind nicht Teil der Gerätekennung.
5. Das Gerät erhält ein `event`-Entity `Button`. Ein bestätigter Frame löst das Button-Ereignis `press` mit Protokoll, Codierung, Adresse, Befehlsbits und Rohbits als Ereignisattributen aus.
6. Wiederholte identische Frames innerhalb von 400 ms werden nach der Erkennung zu einem Tastendruck zusammengefasst. Frames ohne passende Timingform werden im Debug-Log als MS-Text sichtbar, erzeugen aber kein Gerät.

Die Aufteilung in Adresse und Befehl folgt den üblichen PT2262-/EV1527-Frameformen, ist aber für die ELEPOWSTAR-Klingel noch nicht bestätigt. Die Empfangs-Timing-Liste enthält nicht automatisch alle Metadaten eines SIGNALduino-Frames, etwa dessen RSSI-Feld.

## Implementierungsstand

- Implementiert: Konfigurationsfluss zur Auswahl der ESPHome-`source_id`.
- Implementiert: ESPHome-SignalDuino-`MS`-Formatter und Native-API-Eventtransport, ITv1-Decoder, PT2262-Tristate-/EV1527-Bitklassifikation, wiederholte Frame-Bestätigung und dynamische `event`-Geräte.
- Implementiert: Burst-Deduplizierung sowie Diagnose-Entities im ESPHome-YAML.
- Geprüft: neun Parser-Unit-Tests und ESPHome-Konfiguration/Firmware-Build mit ESPHome 2026.9.0, einschließlich der lokalen MS-Komponente und des Native-API-Events. Der Build meldet den erwarteten Strapping-Pin-Hinweis für GPIO5 als CSN.
- Die bisher gelieferten Rohframes wurden bei unbetätigter Klingel aufgenommen. Sie bestätigen den Empfang, werden vom ITv1-Parser aber verworfen und sind kein Klingel-Protokollmitschnitt.
- Noch zu verifizieren: Home-Assistant-Laufzeittest und mindestens drei Klingelbetätigungen; Home Assistant ist in der aktuellen Entwicklungsumgebung nicht installiert.
- Noch zu verifizieren: Die konkrete Feldaufteilung und Intertechno-Zuordnung der ELEPOWSTAR-Klingel.
- Später: Senden aus der Integration und 868 MHz als eigene CC1101-Konfiguration ergänzen.

## Referenzen

- [SIGNALDuino-Firmware, Branch `dev-r422_cc1101`](https://github.com/Ralf9/SIGNALDuino/tree/dev-r422_cc1101)
- [RFFHEM SIGNALduino-Modul](https://github.com/Ralf9/RFFHEM/blob/master/FHEM/00_SIGNALduino.pm)
- [RFFHEM SIGNALduino-Protokolldefinitionen](https://github.com/Ralf9/RFFHEM/blob/master/FHEM/lib/signalduino_protocols.pm)
- [ESPHome CC1101-Komponente](https://github.com/esphome/esphome/tree/dev/esphome/components/cc1101)
- [ESPHome RF-Proxy](https://github.com/esphome/esphome/tree/dev/esphome/components/ir_rf_proxy)
- [Home Assistant ESPHome-RF-Empfang](https://github.com/home-assistant/core/blob/dev/homeassistant/components/esphome/radio_frequency.py)