# SignalDuino for Home Assistant

## Ziel

Diese Custom Integration soll Funktelegramme eines ESP32 mit CC1101 empfangen und in Home-Assistant-Geräte und Ereignisse übersetzen. Die Firmware soll zunächst 433.92 MHz mit ASK/OOK empfangen. 868 MHz und Senden sind spätere Ausbaustufen.

Als Referenz dienen [Ralf9/SIGNALDuino](https://github.com/Ralf9/SIGNALDuino/tree/dev-r422_cc1101), insbesondere `signalDecoder4.cpp`, und die Protokolldefinitionen in [RFFHEM](https://github.com/Ralf9/RFFHEM/blob/master/FHEM/lib/signalduino_protocols.pm). Die Live-Aufnahme passt zu RFFHEM-Protokoll 3 / ITv1: Clock etwa 195 µs, `one=[3,-1]`, `zero=[1,-3]`, Sync `[1,-31]`. Die dekodierte EV1527-Adresse `371BA` und Tastenbits `0011` stimmen mit FHEM `IT 1527x371ba 0011 0000` für `ha_klingel_tuer` überein. Protokoll 32.1 ist zwar in der Whitelist, aber diese Aufnahme passt nicht zu dessen Timingdefinition.

## Architektur

1. Der CC1101 demoduliert das Funksignal; ESPHome `remote_receiver` erfasst die Roh-Timings.
2. Die lokale ESPHome-Komponente `signalduino_ms` gruppiert die Pulse zu `P`-Mustern und serialisiert `MS;P...;D=...;CP=...;SP=...;`.
3. ESPHome sendet die vollständige MS-Zeile als `esphome.signalduino_ms`-Event mit `source_id` über die Native API an Home Assistant. Die `radio_frequency`-Entities bleiben für RF-Fähigkeiten und den vorbereiteten Sendepfad vorhanden.
4. Die Integration filtert nach `source_id` und dekodiert ITv1, FreeTec 32.1 und Protokoll 41 anhand ihrer jeweiligen Regeln. Eine generische Klingelklassifikation bleibt nur für unbekannte, vollständige MS-Frames als Fallback.
5. Erkannte Klingeln erzeugen ein Home-Assistant-Gerät mit `ring`-Event; für 32.1 wird der dekodierte `P32#`-Code als Kennung verwendet.

Die Roh-Timings bleiben innerhalb ESPHome. Die lokale Komponente gruppiert sie auf dem ESP und erzeugt den SignalDuino-MS-Text. `homeassistant.event` sendet diesen dann als Nutzdatenfeld im Native-API-Event `esphome.signalduino_ms`, ohne MQTT oder einen Textsensor-Zustand zu verwenden.

Die Komponente bildet das MS-Feldformat und eine erste pulsbasierte Mustergruppierung nach. Sie ist noch keine vollständige, zustandsgetreue Portierung der `SignalDetectorClass` aus `signalDecoder4.cpp`; Details wie Wiederholungszusammenfassung und Framegrenzen müssen mit realen Klingelaufnahmen gegen das Original verglichen werden.

Die ESPHome-`radio_frequency`-Schnittstelle ist experimentell. ESPHome und Home Assistant müssen eine kompatible Version mit RF-Empfang über die Native API verwenden. Die `frequency`-Angabe an der RF-Entität beschreibt deren Fähigkeiten; die CC1101-Abstimmung erfolgt mit `cc1101.frequency`.

## ESPHome-Konfiguration

Die vollständige Node-Konfiguration liegt
in [esphome/signalduino_rx.yaml](esphome/signalduino_rx.yaml). Sie bindet die lokale Komponente aus `esphome/components/signalduino_ms` ein (`path: components` ist relativ zu dieser YAML) und gleicht die frühere, funktionierende Konfiguration ab: GDO0/GPIO16 ist die TX-Datenleitung, GDO2/GPIO17 der separate RX-Eingang. Senden schaltet den CC1101 vorübergehend in TX und danach zurück in RX. Die Integration erwartet den `source_id` aus den ESPHome-Substitutions. Zwei Radio-Frequency-Entities exponieren Empfang und Senden; WLAN-Signal, Uptime, ESPHome-Version und Restart stehen zur Diagnose bereit. Ein Fallback-Access-Point ist deaktiviert. Die Datei enthält API-Verschlüsselung und damit verschlüsseltes OTA. Lege lokal `esphome/secrets.yaml` mit `wifi_ssid`, `wifi_password` und `esphome_api_encryption_key` an; die Datei wird von Git ignoriert. Das Board ist auf `esp32dev` gesetzt wie in der Referenzkonfiguration; beim Wemos D1 mini ESP32 und Zy-ESP32E die jeweilige ESPHome-Boardkennung und GPIO-Aufdrucke prüfen.

`dump: raw` ist für die Inbetriebnahme hilfreich und kann nach erfolgreichem Empfang entfallen. Der Receiver-Filter steht auf `80us`, damit Pulse ab der in SIGNALduino verwendeten 90-µs-Untergrenze erhalten bleiben. Das ist für FreeTec 32.1 wichtig: dessen Soll-Clock ist 150 µs; ein Filter von 250 µs würde diese Pulse verwerfen. Die übrigen Werte für Idle-Zeit, SPI-Pins und CC1101-Parameter müssen mit dem verwendeten ESP32-Board und CC1101-Modul geprüft werden.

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
3. Die empfangenen MS-Daten können wegen SIGNALduino-`O` auf 254 Pulse begrenzt sein. Vollständige 24-Bit-Frames vor der Überlaufgrenze werden trotzdem dekodiert; unvollständige Enddaten werden ignoriert.
4. Für EV1527 bilden die ersten 20 Bits die Geräteadresse. Bei den in FHEM hinterlegten Adressen `371BA` und `B6B3A` erzeugt die Integration ein `ring`-Event; andere EV1527-Sender bleiben normale Button-Events.
5. FreeTec 32.1 wird getrennt nach seinen RFFHEM-Regeln `clockabs=150`, `one=[4,-2]`, `zero=[1,-4]`, `sync=[1,-43]` und 24 Datenbits erkannt.
6. Wiederholungen derselben Klingeladresse innerhalb von 400 ms werden als ein Klingelereignis behandelt.

Die lokale ESPHome-Komponente bildet aktuell zentrale SIGNALduino-Muster-, Clock- und Sync-Prüfungen nach, aber noch nicht die vollständige Pufferbewegung und Wiederholungsverwaltung. Für die bekannte FHEM-Türklingel werden EV1527-Adresse `371BA` und Tastenbits `0011` dekodiert.

## Implementierungsstand

- Implementiert: Konfigurationsfluss zur Auswahl der ESPHome-`source_id`.
- Implementiert: ESPHome-`MS`-Formatter mit SIGNALduino-Clock-/Sync-Gates, Native-API-Eventtransport und Decoder für ITv1, FreeTec 32.1 und Protokoll 41.
- Implementiert: Burst-Deduplizierung sowie Diagnose-Entities im ESPHome-YAML.
- Geprüft: 15 Python-Unit-Tests, einschließlich des dokumentierten RFFHEM-32.1-MS-Frames und der zwei Live-Klingelbursts.
- Noch zu verifizieren: ESPHome-Firmware-Build und Live-Empfang nach der Änderung von Filter und Formatter; der vorhandene Build-Cache verweist auf ein nicht mehr vorhandenes CMake-Binary.
- Noch zu verifizieren: Home-Assistant-Laufzeittest nach Neuladen der Integration und Flashen der aktuellen ESPHome-Komponente.
- Später: Senden aus der Integration und 868 MHz als eigene CC1101-Konfiguration ergänzen.

## Referenzen

- [SIGNALDuino-Firmware, Branch `dev-r422_cc1101`](https://github.com/Ralf9/SIGNALDuino/tree/dev-r422_cc1101)
- [RFFHEM SIGNALduino-Modul](https://github.com/Ralf9/RFFHEM/blob/master/FHEM/00_SIGNALduino.pm)
- [RFFHEM SIGNALduino-Protokolldefinitionen](https://github.com/Ralf9/RFFHEM/blob/master/FHEM/lib/signalduino_protocols.pm)
- [ESPHome CC1101-Komponente](https://github.com/esphome/esphome/tree/dev/esphome/components/cc1101)
- [ESPHome RF-Proxy](https://github.com/esphome/esphome/tree/dev/esphome/components/ir_rf_proxy)
- [Home Assistant ESPHome-RF-Empfang](https://github.com/home-assistant/core/blob/dev/homeassistant/components/esphome/radio_frequency.py)