# SignalDuino for Home Assistant

## Ziel

Diese Custom Integration soll Funktelegramme eines ESP32 mit CC1101 empfangen und in Home-Assistant-Geräte und Ereignisse übersetzen. Die Firmware soll zunächst 433.92 MHz mit ASK/OOK empfangen. 868 MHz und Senden sind spätere Ausbaustufen.

Als Referenz dienen [Ralf9/SIGNALDuino](https://github.com/Ralf9/SIGNALDuino/tree/dev-r422_cc1101), insbesondere `signalDecoder4.cpp`, und die Protokolldefinitionen in [RFFHEM](https://github.com/Ralf9/RFFHEM/blob/master/FHEM/lib/signalduino_protocols.pm). Beide Live-Aufnahmen passen zu RFFHEM-Protokoll 3 / ITv1: Clock etwa 195 µs, `one=[3,-1]`, `zero=[1,-3]`, Sync `[1,-31]`. Die dekodierte EV1527-Adresse `371BA` und Tastenbits `0011` stimmen mit FHEM `IT 1527x371ba 0011 0000` für `ha_klingel_tuer` überein. FHEM lässt Protokoll 32.1 ebenfalls zu, aber diese Aufnahmen passen nicht zu dessen Timingdefinition.

Der generische Klingel-/Unbekannt-Fallback mit Protokoll-ID `0` ist standardmäßig deaktiviert. Er kann optional in der Protokoll-Whitelist aktiviert werden, erzeugt aber nur heuristische Kandidaten und kann bekannte Sender bei schlechter Erkennung falsch abbilden.

Die lokale ESPHome-Komponente leitet auch Rohbursts ohne eindeutig erkanntes Sync-Paar als `SP=-1` weiter. Solche Aufnahmen werden nur bei aktiviertem generischem Protokoll `0` als Lernkandidaten verarbeitet; bloße `remote.raw`-Ausgaben sind dagegen noch keine Home-Assistant-Lernereignisse.

## Architektur

1. Der CC1101 demoduliert das Funksignal; ESPHome `remote_receiver` erfasst die Roh-Timings.
2. Die lokale ESPHome-Komponente `signalduino_ms` gruppiert die Pulse zu `P`-Mustern und serialisiert `MS;P...;D=...;CP=...;SP=...;`.
3. ESPHome sendet die vollständige MS-Zeile als `esphome.signalduino_ms`-Event mit `source_id` über die Native API an Home Assistant. Die `radio_frequency`-Entities bleiben für RF-Fähigkeiten und den vorbereiteten Sendepfad vorhanden.
4. Die Integration filtert nach `source_id` und dekodiert ITv1, Protokoll 0.1, Protokoll 0.4, FreeTec 32.1 und Protokoll 41 anhand ihrer jeweiligen Regeln. Der optional aktivierbare generische Fallback mit Protokoll-ID `0` erzeugt nur einen Kandidaten.
5. Dekodierte Sender werden im Lernmodus nur gesammelt. Erst die ausdrückliche Benutzerfreigabe legt ein Home-Assistant-Gerät mit Klingel-, Taster- oder Remote-Rolle an.

Die Roh-Timings bleiben innerhalb ESPHome. Die lokale Komponente gruppiert sie auf dem ESP und erzeugt den SignalDuino-MS-Text. `homeassistant.event` sendet diesen dann als Nutzdatenfeld im Native-API-Event `esphome.signalduino_ms`, ohne MQTT oder einen Textsensor-Zustand zu verwenden.

Die Komponente bildet das MS-Feldformat und eine erste pulsbasierte Mustergruppierung nach. Sie ist noch keine vollständige, zustandsgetreue Portierung der `SignalDetectorClass` aus `signalDecoder4.cpp`; Details wie Wiederholungszusammenfassung und Framegrenzen müssen mit realen Klingelaufnahmen gegen das Original verglichen werden.

Die ESPHome-`radio_frequency`-Schnittstelle ist experimentell. ESPHome und Home Assistant müssen eine kompatible Version mit RF-Empfang über die Native API verwenden. Die `frequency`-Angabe an der RF-Entität beschreibt deren Fähigkeiten; die CC1101-Abstimmung erfolgt mit `cc1101.frequency`.

## ESPHome-Konfiguration

Die vollständige Node-Konfiguration liegt in [esphome/signalduino_rx.yaml](esphome/signalduino_rx.yaml). Sie bindet die lokale Komponente aus `esphome/components/signalduino_ms` ein (`path: components` ist relativ zu dieser YAML): GDO0/GPIO16 ist TX, GDO2/GPIO17 ist RX. Senden schaltet den CC1101 vorübergehend in TX und danach zurück in RX. Die Integration erwartet die `source_id` aus den ESPHome-Substitutions. Zwei Radio-Frequency-Entities exponieren Empfang und Senden; WLAN-Signal, Uptime, ESPHome-Version und Restart dienen der Diagnose. Ein Fallback-Access-Point ist deaktiviert. API-Verschlüsselung aktiviert verschlüsseltes OTA. Lege `esphome/secrets.yaml` mit `wifi_ssid`, `wifi_password` und `rf_gateway_433__encryption_key` an; der Dateipfad wird von Git ignoriert. Das Board ist `esp32dev`; beim Wemos D1 mini ESP32 und Zy-ESP32E Boardkennung und GPIO-Aufdrucke prüfen.

`dump: raw` ist für die Inbetriebnahme hilfreich und kann nach erfolgreichem Empfang entfallen. Der Receiver-Filter steht auf `80us`, knapp unter SIGNALduinos 90-µs-Pulsgrenze; so bleiben die kurzen ITv1-Pulse der Klingel erhalten. Die übrigen Werte für Idle-Zeit, SPI-Pins und CC1101-Parameter müssen mit dem verwendeten ESP32-Board und CC1101-Modul geprüft werden.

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

In den Live-Mitschnitten ist `CP=0` und `SP=1`; `D` beginnt mit `01` für das Sync-Paar. Danach werden Puls-Paare nach ITv1 dekodiert. Die resultierenden 24 Bits zerfallen in die EV1527-Adresse `371BA` und die Tastenbits `0011`. Das abschließende `O` kennzeichnet einen auf 254 Pulse begrenzten Burst; vollständige Frames vor dieser Grenze bleiben dekodierbar. Protokoll 17 ist eine andere Arctech/Intertechno-Variante und wird nicht mit ITv1 gleichgesetzt.

## Home-Assistant-Gerät

Die erste Version ist empfangsseitig. Funktelegramme werden nicht als schaltbare Empfänger modelliert; bestätigte Rollen werden als Home-Assistant-Event-Entities dargestellt.

1. Beim Einrichten trägt der Benutzer dieselbe `source_id` ein wie in `esphome/signalduino_rx.yaml`.
2. Die Integration hört auf `esphome.signalduino_ms` und verarbeitet ausschließlich Events mit dieser `source_id`.
3. Die empfangenen MS-Daten können wegen SIGNALduino-`O` auf 254 Pulse begrenzt sein. Vollständige Daten vor der Überlaufgrenze werden trotzdem ausgewertet.
4. Für EV1527 bilden die ersten 20 Bits die Geräteadresse. Die Adresse allein bestimmt keine Rollen oder Gerätearten.
5. FreeTec 32.1 wird getrennt nach seinen RFFHEM-Regeln `clockabs=150`, `one=[4,-2]`, `zero=[1,-4]`, `sync=[1,-43]` und 24 Datenbits erkannt.
6. Wiederholungen eines bereits bestätigten Geräts werden innerhalb von 400 ms pro Sender beziehungsweise nach Tastencode dedupliziert.

Die lokale ESPHome-Komponente bildet zentrale SIGNALduino-Muster-, Clock- und Sync-Prüfungen nach, ist aber noch keine vollständige zustandsgetreue Portierung von `SignalDetectorClass`. Echte Klingel-, Sensor- oder Remote-Aufnahmen müssen gegen reale Telegramme geprüft werden.

## Implementierungsstand

- Implementiert: Konfigurationsfluss zur Auswahl der ESPHome-`source_id`.
- Implementiert: ESPHome-`MS`-Formatter mit SIGNALduino-Clock-/Sync-Gates, Native-API-Eventtransport und Decoder für ITv1, FreeTec 32.1 und Protokoll 41.
- Implementiert: Zeitbegrenzte Lernfenster über einen Umschalter **Learning mode** und einen Countdown-Sensor **Learning time remaining**; jeder gültig dekodierte, neue Sender wird beim ersten Frame gesammelt. Wiederholungsintervalle werden nicht vorausgesetzt, weil Temperatur- oder Wettersensoren sehr lange zwischen Telegrammen senden können. Mehrdeutige Rollen werden manuell ausgewählt; eindeutige Wetterrollen werden automatisch zugeordnet, die Freigabe bleibt manuell.
- Implementiert: Deutsche und englische UI-Texte sowie lokalisierte Entity-Namen. `strings.json` ist die englische Quellübersetzung, `translations/de.json` enthält die deutsche Fassung.
- Implementiert: Diagnose-Entities für geschätzte Funk-Signalqualität und Empfangsstatus. Die Qualität basiert auf Sync-Erkennung, Muster-/Pulsanzahl und Burst-Überlauf, nicht auf echter RSSI. Status und Fehlerursache erscheinen zusätzlich als Attribute (`last_error`, `last_protocol`, `last_address`, `sync_found`, `overflow`, `quality_basis`).
- Geprüft: 40 Python-Unit-Tests, einschließlich overflowiger Live-Klingel-, RFFHEM-32.1-, Wetter-, Funkdiagnose-, Wiederanlern- und Lernmetadatenfälle.
- Im Livebetrieb bestätigt: Beide FHEM-Klingelknöpfe werden in Home Assistant erkannt und lösen Klingelereignisse aus.
- Noch zu verifizieren: Ein reproduzierbarer ESPHome-Firmware-Build aus einer sauberen Build-Umgebung; der vorhandene Build-Cache dieses Entwicklungscontainers ist nicht mehr vollständig.
- Später: Senden aus der Integration und 868 MHz als eigene CC1101-Konfiguration ergänzen.

## Nächste Schritte

1. **Protokollkatalog und Protokoll-Whitelist:** Einen nachvollziehbaren Katalog aus den RFFHEM-Protokolldefinitionen pflegen. Die Auswahl in Home Assistant zeigt ID und Klartextname, zum Beispiel `3 — ITv1`. Freigebar sind nur Protokolle, deren Decoder in dieser Integration unterstützt werden. Die Auswahl wird in den Integrationsoptionen gespeichert und zur Laufzeit angewendet. Das entspricht FHEMs `whitelist_IDs`, das Protokoll-IDs filtert, nicht einzelne Senderadressen.
2. **Zeitbegrenzter Anlernmodus:** Der Nutzer startet und beendet das Lernen ausdrücklich und wählt eine Laufzeit. Außerhalb dieses Fensters werden unbekannte Sender ignoriert. Während des Lernens werden gültig dekodierte, aber noch nicht freigegebene Sender nur als Kandidaten gesammelt; sie lösen noch keine Klingel- oder Button-Events aus.
3. **Kandidat prüfen und bestätigen:** Für jeden Kandidaten zeigt Home Assistant Protokoll-ID und -Name, dekodierte Adresse sowie einen Beispiel-Tastencode. Vor der Freigabe bestimmt der Nutzer Anzeigename, Rolle (zum Beispiel Klingel oder Taster), gegebenenfalls Tastenzuordnung und Raum. Erst die ausdrückliche Bestätigung legt das Gerät an und erlaubt Events.
4. **Sender-Whitelist persistieren:** Bestätigte Sender werden anhand der Kombination aus Protokoll-ID und Adresse gespeichert. Eine Sperrliste wird nicht umgesetzt. Alle bestätigten Sender werden mit der vom Nutzer gewählten Rolle übernommen; keine Adresse ist bereits voreingestellt.
5. **Nachbarsignale und Kollisionen:** Ein fremder Sender mit anderer Adresse bleibt bis zur Bestätigung wirkungslos. Funktelegramme authentifizieren den Sender nicht; ein fremdes Gerät mit exakt derselben Protokoll-ID und Adresse ist nicht unterscheidbar. Das sollte die UI beim Aktivieren des Lernmodus erklären.
6. **FHEM-Abgleich:** Protokoll-Whitelist und Geräte-Whitelist bleiben getrennte Einstellungen. RFFHEMs Protokollkatalog ist Quelle für IDs und Namen; die Home-Assistant-Senderfreigabe ist eine zusätzliche, lokale Schutz- und Auswahlstufe.

## Design-Grundsatz

Der Quellcode enthält keine individuellen Geräte-Konfigurationen, Senderadressen, Klingelnamen, Räume oder sonstigen persönlichen Freigaben. Die Integration bleibt unabhängig von den Geräten eines einzelnen Nutzers generisch und funktioniert mit neuen Sendern ausschließlich über den zeitbegrenzten Anlernmodus und die ausdrückliche Freigabe in Home Assistant.

Konkrete Adressen, Klingelnamen oder Mitschnitte dürfen in der Dokumentation und in Tests als Beispiele verwendet werden. Sie dürfen jedoch nicht als Laufzeitlogik, Standardfreigabe oder Gerätezuordnung in die Integration eingebettet werden.

## Anlernen und Gerätefreigabe

1. Der Benutzer aktiviert den Umschalter **Learning mode** und wählt optional die gewünschte Laufzeit in den Integrationsoptionen.
2. Während des aktiven Fensters wird jeder gültig dekodierte, neue Sender beim ersten Frame als Kandidat gesammelt. Es wird keine Wiederholungsanzahl oder ein festes Sendeintervall vorausgesetzt.
3. Für einen neuen Kandidaten öffnet die Notification unter „Einstellungen → Geräte & Dienste → SignalDuino → Konfigurieren“ die Kandidatenprüfung. Die Aktivitäten `sender_detected`, `sender_approved`, `sender_rejected` und `sender_removed` enthalten jeweils `sensor_id`; Freigabe, Ablehnung und Löschung ergänzen den Anzeigenamen beziehungsweise die Rolle.
4. In den Integrationsoptionen kann der Benutzer den Kandidaten ablehnen oder ausdrücklich bestätigen.
5. Vor der Freigabe wählt der Benutzer Anzeigename, bei mehrdeutigen Protokollen die Rolle (Klingel, Taster oder Remote) sowie optional einen Raum. Eindeutige Protokolle wie Wettersensoren erhalten ihre Rolle automatisch, bleiben aber manuell freizugeben.
6. Erst nach Bestätigung wird ein bestätigter Sender persistiert und als Home-Assistant-Gerät unter der Integration angelegt. Klingeln erzeugen `ring`-Events, Taster und Remotes `press`-Events.
7. Ein freigegebenes Gerät kann unter „Einstellungen → Geräte & Dienste → Geräte“, im Dreipunktmenü des Geräts, über **Löschen** wieder entfernt werden. Dadurch wird auch die gespeicherte Freigabe gelöscht; ein erneuter Empfang im Lernmodus kann es anschließend wieder als neuen Kandidaten erkennen.
8. Mehrdeutige Rollen werden nicht aus Adresse, Encoding oder anderem Vorwissen abgeleitet.

Nach Ablauf oder beim manuellen Ausschalten des Umschalters wird der Anlernmodus beendet. Ausstehende Kandidaten bleiben zur späteren Prüfung erhalten.

## Referenzen

- [SIGNALDuino-Firmware, Branch `dev-r422_cc1101`](https://github.com/Ralf9/SIGNALDuino/tree/dev-r422_cc1101)
- [RFFHEM SIGNALduino-Modul](https://github.com/Ralf9/RFFHEM/blob/master/FHEM/00_SIGNALduino.pm)
- [RFFHEM SIGNALduino-Protokolldefinitionen](https://github.com/Ralf9/RFFHEM/blob/master/FHEM/lib/signalduino_protocols.pm)
- [ESPHome CC1101-Komponente](https://github.com/esphome/esphome/tree/dev/esphome/components/cc1101)
- [ESPHome RF-Proxy](https://github.com/esphome/esphome/tree/dev/esphome/components/ir_rf_proxy)
- [Home Assistant ESPHome-RF-Empfang](https://github.com/home-assistant/core/blob/dev/homeassistant/components/esphome/radio_frequency.py)