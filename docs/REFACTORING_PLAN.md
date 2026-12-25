# Refactoring- und Entwicklungsplan für ha_signalduino

> **Source of truth für mehrstufige Implementierung**
>
> Diese Datei ist verbindlicher Umsetzungsplan. Neue Entwicklungs- oder Agent-Sessions müssen diese Datei zuerst lesen, den aktuellen Status aktualisieren und offene Schritte in der vorgegebenen Reihenfolge fortführen. Der Plan darf erweitert werden, aber Architekturschichten, Kompatibilitätsziele und Akzeptanzkriterien nicht ohne dokumentierten Grund verändert werden.

## 1. Ziele

1. Neue Protokolle aus RFFHEM/SIGNALduino möglichst deklarativ und mit geringem Sondercode übernehmen können.
2. Protokollabhängige Nachbearbeitung und Payload-Auswertung sauber kapseln.
3. Home-Assistant-Empfehlungen für Integrationen, Config Entries, Entities, Geräte und Diagnosen einhalten.
4. Mehrere parallele 433-/868-MHz-ESPHome-Gateways mit unabhängigen Einstellungen unterstützen.
5. Bestehende Config Entries, Geräte und Benutzerfreigaben migrieren können.
6. Anwenderdokumentation und Entwicklerdokumentation trennen.

## 2. Verbindliche Designgrundsätze

- Der ESPHome-Teil bleibt protokollneutral. Er erkennt und serialisiert Funknachrichten, entscheidet aber nicht über Home-Assistant-Geräte oder Payloads.
- Ein Home-Assistant-Config Entry repräsentiert genau ein Gateway.
- Routing erfolgt primär über eine eindeutige `source_id`.
- Frequenz ist eine Gateway-Fähigkeit, keine globale Integrationseinstellung und nicht zwingend Teil einer Protokollentscheidung.
- Geräteidentitäten enthalten Gateway-Kontext plus Protokoll-ID und stabile Adresse. Veränderte Messwerte oder Tasten-Codes dürfen keinen Teil der Geräte-ID bilden.
- Protokoll-ID, Encoding, Bit-/Payload-Daten und anzeigefähige Adresse werden explizit modelliert und nicht über indirekte Encoding-Mappings wiederhergestellt.
- Einfache RFFHEM-Protokolle werden deklarativ verarbeitet. Sonderlogik wird nur über klar benannte Hooks ergänzt.
- Generischer Protocol-0-Fallback bleibt nur optional und niemals standardmäßig aktiviert.
- Unbekannte Sender werden nur im aktiven Lernmodus gesammelt und erst nach Benutzerfreigabe als Geräte verwendet.
- Bestehende Live-Captures sind verbindliche Kompatibilitätsfixtures.
- Änderungen erfolgen migrationsfähig und in kleinen, einzeln testbaren Schritten.

## 3. Ziel-Datenfluss

```text
ESP32/CC1101
  -> Rohpulse
  -> ESPHome-Nachrichtenformat MS / MU / MC
  -> Home-Assistant-Event mit source_id und Gateway-Metadaten
  -> Routing zum passenden Config Entry
  -> Parser
  -> Protokollfilter und Registry
  -> generische Pulsdemodulation
  -> optionale Post-Demodulation
  -> optionale Payload-Auswertung
  -> stabile Geräteidentität
  -> Lernen/Freigabe oder Geräteaktualisierung
  -> Home-Assistant-Entities und Events
```

## 4. Zielstruktur

```text
custom_components/ha_signalduino/
├── __init__.py
├── const.py
├── models.py
├── runtime.py
├── migrations.py
├── gateway.py
├── receiver.py
├── message.py
├── diagnostics.py
├── learning.py
├── device_options.py
├── notifications.py
├── protocols/
│   ├── __init__.py
│   ├── model.py
│   ├── registry.py
│   ├── engine.py
│   ├── filters.py
│   ├── post_demodulation.py
│   └── definitions/
│       ├── itv1.py
│       ├── freetec_32_1.py
│       ├── doorbell_41.py
│       ├── weather_0_1.py
│       └── weather_0_4.py
├── entities/
│   ├── __init__.py
│   ├── device_info.py
│   ├── events.py
│   ├── weather.py
│   ├── learning.py
│   └── diagnostics.py
├── config_flow.py
├── event.py
├── sensor.py
└── switch.py

esphome/
├── signalduino_rx.yaml
└── components/signalduino_ms/
    ├── __init__.py
    ├── signalduino_ms.h
    ├── signalduino_ms.cpp
    └── tests/                         # später einrichten

docs/
├── DEVELOPMENT.md
├── ARCHITECTURE.md
├── ESPHOME.md
├── MESSAGE_FORMATS.md
├── PROTOCOLS.md
├── MULTI_GATEWAY.md
├── TESTING.md
├── ROADMAP.md
└── REFACTORING_PLAN.md                # diese Datei
```

Die Zielstruktur ist nicht atomar einzuhalten: Jede Phase muss nach Abschluss weiterhin lauffähig sein.

## 5. Protokollmodell

### 5.1 Deklarative SIGNALduino-/RFFHEM-Felder

Eine `ProtocolSpec` muss, soweit anwendbar, folgende Eigenschaften abbilden:

- `id`, `name`, `comment`, `knownFreqs`
- `clockabs`, `clockpos`
- `one`, `zero`, `float`
- `sync`, `start`, `start2`, `starti`, `preSync`, `end`, `pause`
- `length_min`, `length_max`
- `format`
- `reconstructBit`
- `paddingbits`
- `remove_zero`
- `preamble`, `postamble`
- `modulematch`
- Entwicklungsstatus und Standardaktivierung
- empfohlene Home-Assistant-Rollen

### 5.2 Optionale Hooks

```python
frame_filter: Callable | None
post_demodulation: Callable | None
payload_decoder: Callable | None
device_identity: Callable | None
```

Diese Hooks sind getrennt verantwortlich für:

1. **Frame-Filter:** Sonderfälle vor oder nach der generischen Demodulation.
2. **Post-Demodulation:** Tristate, Rekonstruktion, Bitreihenfolge, Start-/Endbereinigung, Prüfsummen.
3. **Payload-Auswertung:** Temperatur, Feuchte, Kanal, Batterie, Alarm, Taste usw.
4. **Geräteidentität:** Auswahl stabiler Gerätefelder ohne veränderliche Mess- oder Tastenwerte.

### 5.3 Generischer Kern versus Sondercode

Der generische Engine-Code behandelt:

- Clock- und Toleranzprüfung
- Pattern-Matching
- `one`, `zero`, `float`, `sync` und `start`
- Bitlängen
- Padding und Postamble
- `reconstructBit`
- einfache Framing-Ausgabe
- Decoder-Priorität und Mehrdeutigkeit

In Protokollcode bleibt nur das, was nicht sinnvoll deklarativ darstellbar ist, beispielsweise:

- Sonderformen von Manchester
- Tristate-Konvertierung
- CRC oder Parity
- variable oder verschachtelte Payloads
- außergewöhnliches Framing
- protokollspezifische Geräteidentität

## 6. Nachrichtenformate

Zunächst ist `MS` vollständig zu erhalten. Die Architektur muss aber bereits folgende Typen modellieren:

- `MS`: synchronisiertes Pulsmuster
- `MU`: unsynchronisiertes Pulsmuster
- `MC`: Manchester-Nachricht

Ein ESPHome-Event soll perspektivisch mindestens folgende Felder transportieren:

```text
source_id
message_type
message
gateway_frequency_hz
```

Optionale Diagnosefelder dürfen RSSI oder Formatterstatus enthalten, sobald sie zuverlässig verfügbar sind.

## 7. Mehrere Gateways und Frequenzen

Jeder Config Entry steht für genau ein Gateway:

```text
rf-gateway-433-a   -> 433,920 MHz
rf-gateway-868-a   -> 868,350 MHz
rf-gateway-433-b   -> 433,920 MHz
```

Pro Gateway getrennt gespeichert werden:

- `source_id`
- Frequenz
- RX/TX-Fähigkeiten
- Protokoll-Whitelist
- Lernmodus
- Kandidaten
- freigegebene Geräte
- Diagnosedaten

Geräteidentität ist gateway-bezogen, beispielsweise:

```text
(source_id oder entry_id, protocol_id, address)
```

Bekannte Protokollfrequenzen aus RFFHEM dienen für UI-Vorschläge und Plausibilitätsdiagnose, zunächst aber nicht als harte Sperre.

Mehrfachempfang durch unterschiedliche Gateways wird in Phase 1 nicht automatisch zusammengeführt. Eine optionale Korrelations- und Deduplizierungsfunktion ist eine spätere Erweiterung.

## 8. Phasen und Status

Statuswerte: `NOT_STARTED`, `IN_PROGRESS`, `BLOCKED`, `DONE`.

### Phase 0 — Baseline absichern

Status: `DONE`

- [x] Vorhandene Tests ausführen und Baseline dokumentieren.
  - Baseline-Testlauf 2026-12-24: `python -m unittest discover -s tests -p 'test_*.py'`
  - Ergebnis vor Änderungen: 42 Tests erfolgreich.
  - Ergebnis nach erstem sicheren Fix: 44 Tests erfolgreich.
- [x] Live-Captures und bekannte Decoderergebnisse als Regressionstests sichern.
  - Bestehende ITv1-, Overflow-, FreeTec- und Wetter-0.4-Captures sind durch die Testbasis abgedeckt.
  - Zusätzliche Matcher-Regressions für kanonische und alte Wetter-0.4-Schlüssel ergänzt.
- [x] Fehler bei `matched_device_key` im Wetterpfad beheben und testen.
  - Approved-Key-Auflösung erfolgt jetzt vor Lern- und Wetterpfad.
  - Die reine Hilfsfunktion liegt in `device_options.py` und ist unit-testbar.
- [x] Nutzen von `button.py` klären: registrieren oder entfernen.
  - `button.py` ist nicht in `PLATFORMS` registriert; die Lernfunktion wird über `switch.py` abgebildet.
  - Geplante Entscheidung: `button.py` in Phase 6 entfernen, sofern bis dahin kein eigener Bedarf entsteht.
- [x] Aktuelle Options- und Geräteformate inventarisieren.
  - Config-Entry-Daten: `source_id`.
  - Optionen: `protocol_whitelist`, `learning_duration`, `pending_devices`, `approved_devices`.
  - Kandidaten-/Gerätefelder: `protocol_id`, `encoding`, `address`, `command`, `raw_bits`, `name`, `role`, `area_id`.
  - Runtime: `learning_until`, Listener-Sets, Wetterlesewerte/-Listener, Reload-Signatur sowie RF-Diagnose und Listener.
- [x] Nicht verwendete Konstanten und Helfer markieren.
  - `DATA_RUNTIME` ist unbenutzt und wird bei der Runtime-Typisierung entfernt.
  - `LEARNING_WINDOW_SECONDS` und `REQUIRED_LEARNING_FRAMES` werden derzeit nicht verwendet; `FrameConfirmer` ist nur durch Unit-Tests belegt und wird erst bei einer bewussten Lernrichtlinie wieder aktiviert oder entfernt.
  - `button.py` ist unregistrierter Altpfad und bleibt bis Phase 6 bestehen.
  - `APPROVED_DEVICES` und `PENDING_DEVICES` in `device_options.py` duplizieren Konfigurationskonstanten; sie werden in Phase 1 vereinheitlicht.

**Stand 2026-12-24:** Phase 0 abgeschlossen. 44 Tests sind grün, der Legacy-Wetterpfad ist abgesichert und Schema sowie tote Altpfade sind inventarisiert.

### Phase 1 — Modelle, Runtime und Migration

Status: `DONE`

- [x] `GatewayConfig`, `SignalDuinoMessage`, `DecodedFrame`, Candidate/Approved-Modelle erstellen.
  - In `models.py`; inklusive `MS`/`MU`/`MC`-Typen und v1-kompatibler Optionskonvertierung.
- [x] `SignalDuinoRuntimeData` typisieren.
  - Listener- und Messwertcontainer verwenden unabhängige Default-Factories.
  - Noch nicht in die Laufzeit integriert; die Integration erfolgt im nächsten Schritt atomar.
- [x] Runtime auf `ConfigEntry.runtime_data` umstellen.
  - `__init__.py`, Events, Sensoren, Switch und Altpfad `button.py` verwenden typisierten Runtime-Status.
  - Keine aktiven `hass.data`-Zugriffe verbleiben; `learning_is_active` akzeptiert bis zur Migration weiterhin Test-Dictionaries.
  - Lern-, Wetter- und Diagnoselisten werden durch Runtime-Helfer beziehungsweise direkte typisierte Sets aktualisiert.
- [x] Persistenzschema versionieren.
  - Config-Entry-Version wurde auf 2 erhöht.
  - `options_schema_version = 2` wird in vorhandenen und neuen Einträgen gespeichert.
- [x] Migration der bestehenden Geräte erstellen.
  - `migrations.py` normalisiert Whitelist, Lernzeit sowie Kandidaten- und Gerätemaps.
  - Bestehende Benutzerwerte bleiben erhalten; fehlende Gerätefelder werden ergänzt.
  - Zwei Migrationstests decken Erhalt und Normalisierung ab.
- [x] Geräteidentität gateway-bezogen machen.
  - Device-Registry-Identifier verwenden jetzt `sender:<source_id>:<device_key>`.
  - Event- und Wettersensor-Devices erhalten dieselbe gateway-spezifische Identität.
  - Geräteauswahl beim Löschen akzeptiert scoped und legacy Identifier.
  - Einzelne alte Registry-Geräte werden vor Platform-Setup auf scoped Identifier migriert; geteilte oder mehrdeutige Registry-Einträge bleiben unangetastet.
  - Regressionstest belegt, dass identische Sender-Keys auf zwei Gateways unterschiedliche Registry-IDs erhalten.

**Akzeptanz:** Bestehende Einträge bleiben erhalten; identische RF-Adressen verschiedener Gateways kollidieren nicht.

**Stand 2026-12-24:** Phase 1 ist abgeschlossen. Typisierte Modelle, `ConfigEntry.runtime_data`, Optionsschema-Migration auf Version 2 sowie gateway-spezifische Device-Registry-Identitäten sind umgesetzt; 52 Tests sind grün. Alte eindeutig zuordenbare Registry-Geräte werden auf scoped Identifier migriert. Nächster Schritt ist Phase 2: gemeinsamer `MS`-Parser und ESPHome-Grenze. Phase 8 dokumentiert Englisch als verbindliche Quellsprache.

### Phase 2 — Nachrichtenparser und ESPHome-Grenze

Status: `DONE`

- [x] Gemeinsamen `MS`-Parser aus `itv1.py` extrahieren.
  - `message.py` parst `MS`, `MU` und `MC` zentral in `SignalDuinoMessage`.
  - Diagnose und Event-Eingang verwenden den gemeinsamen Parser.
  - Alle bisherigen `MS`-Decoder in `itv1.py` nutzen das gemeinsame Parsermodell; ihre Capture-Tests bleiben unverändert grün.
- [x] Referenz-Fixtures zwischen C++ und Python festlegen.
  - `tests/fixtures/signalduino_messages.json` enthält serialisierte ESPHome-`MS`-Vertragsfälle für Sync, fehlenden Sync sowie Overflow/RSSI/Metadaten.
  - Der Python-Parser liest diese Fixtures direkt und prüft alle modellierten Kernfelder.
  - Die direkte Ausführung derselben Fixture-Datei aus einem C++-Test folgt als eigener ESPHome-Testpfad.
- [x] ESPHome-Formatter in fachlich benannte C++-Helfer aufteilen.
  - `signalduino_ms.cpp` trennt jetzt `group_pulse_patterns`, `detect_clock_pattern`, `detect_sync_pattern` und `serialize_ms_message`.
  - `esphome compile esphome/signalduino_rx.yaml` erzeugt die Firmware erfolgreich; die temporären Validierungs-Secrets wurden danach entfernt.
- [x] `message_type`, `source_id` und Gateway-Frequenzmetadaten vorsehen.
  - `SignalDuinoMessage` modelliert `source_id` und `gateway_frequency_hz` explizit.
  - `parse_signalduino_event` prüft die Konsistenz des deklarierten `message_type` mit der Roh-Prefixform und normalisiert die Frequenz nach Hertz.
  - Das ESPHome-Beispiel sendet `source_id`, `message_type`, `message` und `gateway_frequency_hz` in jedem Event.
- [x] Fehler- und Diagnoseklassen definieren.
  - `errors.py` definiert `SignalDuinoError`, `MessageParseError`, `UnsupportedMessageTypeError` und `GatewayMetadataError` mit stabilen Codes.
  - `ReceptionDiagnostics` modelliert Empfangsdiagnosen typisiert; die bestehende Dictionary-Schnittstelle bleibt kompatibel.
  - Strikte Parser liefern konkrete Fehlercodes, während die bisherigen tolerant `None` zurückgebenden APIs erhalten bleiben.

**Akzeptanz:** Python-Parser und ESPHome-Formatter verwenden kompatible Nachrichtenregeln und gemeinsame Fixtures.

**Stand 2026-12-24:** Zentraler Parser in `message.py` sowie strikte Parservarianten sind ergänzt; Event-Eingang, Diagnostik und alle bisherigen `MS`-Decoder verwenden ihn. Gemeinsame ESPHome-/Python-`MS`-Fixtures decken Sync, `SP=-1`, Overflow, RSSI und unbekannte Metadaten ab. Der ESPHome-Formatter ist in fachliche C++-Helfer aufgeteilt. Events transportieren und validieren `source_id`, `message_type` und `gateway_frequency_hz`. Typisierte Fehlercodes und `ReceptionDiagnostics` sind integriert. ESPHome-Firmware kompiliert erfolgreich; 61 Python-Tests sind grün. Offen bleibt die direkte Ausführung der gemeinsamen Fixtures im C++-Testpfad; dafür ist in der aktuellen Umgebung kein Host-C++-Compiler verfügbar.

### Phase 3 — Protokoll-Registry und generische Engine

Status: `DONE`

- [x] `ProtocolSpec` mit RFFHEM-relevanten Feldern erstellen.
  - `protocol_model.py` modelliert RFFHEM-Muster, Timing-, Framing-, Status- und Hook-Felder.
- [x] Explizite Protokoll-Registry einführen.
  - `PROTOCOL_REGISTRY` ist die Quelle für IDs, Namen, Encodings, Frequenzen, Standardaktivierung und empfohlene Rollen.
  - Die bisherigen `PROTOCOLS`-, `DEFAULT_PROTOCOL_IDS`-, Encoding- und Rollen-APIs bleiben kompatibel und werden aus der Registry abgeleitet.
- [x] Generische Demodulation, Priorität und Mehrdeutigkeitsauflösung umsetzen.
  - `protocol_engine.py` verarbeitet Clock-/Toleranzprüfung, Musterpaare, Sync-Segmente, Bitlängen, Padding, Rekonstruktion und Hook-Nachbearbeitung.
  - `demodulate_registered` und `resolve_registered` verwenden explizite Decoder-Prioritäten und stellen konkurrierende Protokoll-IDs dar.
  - Der Receiver nutzt die Registry und den generischen Engine-Pfad; konkrete Runtime-Decoderketten verbleiben nicht in `event.py`.
- [x] Registry- und Engine-Verhalten testgetrieben absichern.
  - Tests decken deklarative ITv1-/FreeTec-Demodulation, Clock-/Längenfehler, Registry-Reihenfolge sowie Priorität und Mehrdeutigkeit ab.
  - Registry-getriebene UI-, Encoding- und Rollenmetadaten sind ebenfalls getestet.

**Akzeptanz:** Ein einfaches Protokoll benötigt primär eine Definition, Registry-Eintrag und Tests. Erfüllt.

**Stand 2026-12-25:** `ProtocolSpec`, explizite Registry, generische Demodulation sowie Priorität und Mehrdeutigkeitsauflösung sind umgesetzt und durch die nachfolgenden Phasen auch im Runtime-Empfang verwendet. Protokoll-UI-Listen und Metadaten werden aus der Registry erzeugt. Alle fünf bekannten Legacy-Protokolle besitzen deklarative Definitionen und wurden in Phase 4 vollständig migriert. Die Phase-3-Prüfung wurde gegen Registry, Engine, Receiver und Tests wiederholt; 95 Python-Tests sind grün. Phase 3 ist damit abschließend verifiziert.

### Phase 4 — Bestehende Protokolle migrieren

Status: `DONE`

Migration in dieser Reihenfolge:

1. [x] Protokoll 3 / ITv1
   - Deklarative Muster-, Sync- und Längenregeln werden aus der Registry verwendet; `clockpos=0` erlaubt die belegten 195-µs-Live-Captures und die 300-µs-Synthetik.
   - Pulspaar-Demodulation läuft über `protocol_engine`; `itv1_device_identity` trennt PT2262/EV1527 in `DecodedFrame`-Adresse und Kommando.
   - Wiederholungen bleiben ITv1-spezifisch erhalten; alle vorhandenen ITv1-Captures sind durch explizite Engine-Ergebnistests abgesichert.
   - Der frühere `_decode_itv1_ms_legacy`-Implementierungspfad wurde nach Abschluss der Paritätsprüfung entfernt.
2. [x] FreeTec 32.1
   - Pulsdemodulation und Framing verwenden die deklarative Registry-Definition der Engine.
   - `freetec32_1_device_identity` erzeugt den stabilen `P32#`-Schlüssel und trennt Geräteidentität vom Bitpfad.
   - Die RFFHEM-Referenzaufnahme ist durch explizite Bits und Geräteidentität abgesichert.
3. [x] Protokoll 41
   - Demodulation verwendet die deklarativen 500-µs-Muster und die exakte 32-Bit-Länge aus der Registry.
   - Overflow bleibt protokollkonform als negativer Frame-Filter konfiguriert.
   - `doorbell41_device_identity` trennt `P41#`-Adresse und 16-Bit-Kommando vom generischen Bitpfad.
   - Synthetischer Positivfall, Overflow, Bitlänge und Dekodiergebnis sind explizit getestet.
4. [x] Wetter 0.1
   - `weather0_1.py` kapselt den Engine-Adapter und den stabilen Geräteidentitätshook.
   - Der Runtime-Empfang verwendet `decode_protocol_frames` mit der deklarativen Registry-Definition; `itv1.py` bietet nur noch einen dünnen Kompatibilitätswrapper.
   - Payload-Auswertung und `weather0_1_device_identity` sind als getrennte Registry-Hooks registriert.
   - Live-Capture, alle RFFHEM-Längen 24 bis 32 Bit, unbekannte Muster und stabile Geräteadressen sind durch explizite Ergebnisse getestet.
5. [x] Wetter 0.4
   - `weather0_4.py` kapselt den Engine-Adapter und den stabilen Geräteidentitätshook.
   - Der Runtime-Empfang verwendet `decode_protocol_frames` mit der deklarativen Registry-Definition; `itv1.py` bietet nur noch einen dünnen Kompatibilitätswrapper.
   - Payload-Auswertung und `weather0_4_device_identity` sind als getrennte Registry-Hooks registriert.
   - Der RFFHEM-Referenzframe ist durch explizite Bits und Geräteidentität abgesichert.

Je Protokoll:

- [x] RFFHEM-Definition dokumentiert übertragen.
- [x] Pulsdemodulation vom Sondercode trennen.
- [x] Notwendige Post-Demodulation isolieren; für die fünf migrierten Protokolle war kein zusätzlicher Post-Demodulations-Hook erforderlich.
- [x] Payload und Geräteidentität separat implementieren; Payload-Hooks sind nur bei Wetterprotokollen erforderlich.
- [x] Alle vorhandenen Captures unverändert übernehmen.
- [x] Positiv- und Negativtests ergänzen.
- [x] Erst nach bestandenen Tests alten Code entfernen.

**Akzeptanz:** Bestehende Ergebnisse bleiben kompatibel; `itv1.py` kann anschließend entfernt werden.

**Stand 2026-12-25:** Protokoll 3 / ITv1, FreeTec 32.1, Protokoll 41, Wetter 0.1 und Wetter 0.4 nutzen ausschließlich die generische Engine und die deklarative Registry. Alle fünf Protokolle erfüllen die geprüften Kriterien „Je Protokoll“; für Payloads beziehungsweise Post-Demodulation wurden nur dort Hooks eingesetzt, wo fachlich erforderlich. Die bisherigen Spezial- und Legacy-Decoderimplementierungen wurden entfernt. In `itv1.py` verbleiben ausschließlich dünne Kompatibilitätswrapper für bestehende Wetter-Imports sowie gemeinsame Modelle, Payload-Decoder und weitere noch nicht in Phase 5 ausgelagerte Hilfsfunktionen. 80 Tests sind grün. Nächster Schritt ist Phase 5 mit `receiver.py` und Gateway-Routing.

### Phase 5 — Empfang, Lernen und Geräteverarbeitung entkoppeln

Status: `DONE`

- [x] `receiver.py` für Gateway-Routing und Pipeline einführen.
- [x] Konkrete Protokolllogik vollständig aus `event.py` entfernen.
- [x] `learning.py` für Lernfenster und Kandidaten einführen.
- [x] Deduplizierung pro Gateway und Nachrichtentyp definieren.
- [x] Payload-Auswertung von Entity-Aktualisierung trennen.
- [x] Geräte-, Sensor- und Event-Pfade unabhängig testen.

**Stand 2026-12-25:** `receiver.py` routet Events anhand der `source_id`, parst und dekodiert sie über die Registry-Priorität. `event.py` enthält weder konkrete Decoder noch protokollspezifische Payload-Zweige; Payload-Hooks werden generisch über das Receiver-Modul ausgewertet. Der optionale Protokoll-0-Fallback bleibt in der Receiver-Schicht. Die bestehende Decoder-Priorität, insbesondere Wetter 0.4 vor 0.1, ist explizit festgelegt. `learning.py` kapselt Lernfensterzustände, Ablauf, Legacy-Geräteabgleich und Kandidatenpersistenz; `event.py`, `switch.py`, `sensor.py` und der Altpfad `button.py` verwenden diese gemeinsame Logik. `protocols.py` erhält die alte Lern-Hilfsfunktion nur als Kompatibilitätsimport. Empfangs-Deduplizierung erfolgt zentral und gateway-/nachrichtentypbezogen in `receiver.py`; transiente RSSI-Werte zählen nicht zur Nachrichtenstruktur. Der Zustand liegt pro Config-Entry-Runtime und wird vor Lernen, Payload-Auswertung oder Entity-Aktualisierung geprüft. Payload-Auswertung erfolgt ausschließlich über Registry-Hooks in `receiver.py`; `SignalDuinoRuntimeData.publish_payload` speichert Ergebnisse und informiert generische Listener. Sensor-Setup und Live-Aktualisierung kennen damit keine konkreten Payload-Decoder. Kompatibilitäts-Aliase für die bisherigen Wetterfelder bleiben erhalten. Geräte-Rekonstruktion, Sensor-Payload-Initialisierung und Event-versus-Payload-Dispatch sind als eigenständige, Home-Assistant-unabhängige Pfade getestet. 95 Python-Tests sind grün. Phase 5 ist abgeschlossen; als Nächstes beginnt Phase 6 mit gemeinsamer `DeviceInfo`-Erzeugung und Gateway-Service-Devices.

**Akzeptanz:** `event.py` kennt keinen konkreten Protokollnamen oder Decoder. Erfüllt durch die getrennten Plattformpfade, kanonische Reload-Signatur und vollständige Regressionstests.

### Phase 6 — Home-Assistant-Anpassung

Status: `DONE`

- [x] Gemeinsame `DeviceInfo`-Erzeugung einführen.
  - `entities/device_info.py` erzeugt Gateway- und Sender-`DeviceInfo` zentral.
  - Sender-Devices verwenden konsistent den gateway-bezogenen Identifier und verknüpfen sich über `via_device` mit ihrem Gateway.
  - Event-Devices nutzen jetzt ebenfalls den scoped Identifier statt des früheren ungescopten Legacy-Identifiers.
- [x] Gateway als Service Device modellieren.
  - Alle Gateway-Entities teilen dieselben `DeviceEntryType.SERVICE`-Metadaten.
- [x] Sensor-, Event- und Lern-Entities aufteilen.
  - `entities/learning.py`, `entities/events.py`, `entities/weather.py` und `entities/diagnostics.py` enthalten die konkreten Entity-Klassen.
- [x] Platform-Dateien auf schlanke Setups reduzieren.
  - `event.py`, `sensor.py` und `switch.py` enthalten nur Plattform-Setup beziehungsweise Empfangsorchestrierung.
- [x] `button.py` gemäß Phase 0 entfernen oder registrieren.
  - Die Start-/Stop-Buttons werden bewusst als `Platform.BUTTON` registriert, da Übersetzungen bereits vorhanden sind und sie als direkte Automation-zugängliche Aktionen nützlich bleiben.
  - Der Stop-Button meldet den manuellen Lernabschluss jetzt konsistent als Gateway-Aktivität.
- [x] Reload-Signatur und Optionen robust behandeln.
  - Die Signatur ist unabhängig von Whitelist- und Dictionary-Reihenfolge und betrachtet Gateway-ID, Whitelist, Lernzeit und freigegebene Geräte.
  - Änderungen an reinen Kandidatenoptionen lösen keinen Plattform-Reload aus.
- [x] Gerätebereich weiterhin über Device Registry setzen.
  - `apply_sender_area` setzt gespeicherte Bereiche für Event- und Wetter-Sender nach Entity-Erzeugung über die Device Registry.
- [x] Diagnoseplattform mit redigierten Werten ergänzen.
  - `async_get_config_entry_diagnostics` liefert Entry-, Options- und RF-Runtime-Diagnosen.
  - `source_id`, Namen, Adressen, Kommandos und Rohbits werden rekursiv redigiert; Qualitäts- und Protokollmetadaten bleiben nutzbar.
- [x] Übersetzungen über `strings.json`/`translations` konsistent halten.
  - `strings.json`, `translations/en.json` und `translations/de.json` haben dieselbe Struktur und Platzhalter.
  - Alle aktiv verwendeten Entity-Translation-Keys werden durch einen Regressionstest erfasst.
  - Der manuelle Lernabschluss des Switches verwendet jetzt dasselbe `learning_ended`-Aktivitätsereignis wie Button, Sensor-Timeout und Gateway-Aktivitätsentity.

**Stand 2026-12-25:** Gemeinsame `DeviceInfo`-Erzeugung für Gateway- und Sender-Devices ist implementiert. Gateway-Controls, Diagnose, Aktivitätsereignisse und Learning-Switch verwenden ein gemeinsames Service Device. Sender-Event- und Wettersensor-Entities verwenden konsistente gateway-spezifische Identifier; Event-DeviceInfo wurde dabei von der früheren ungescopten Identität korrigiert. Gespeicherte Gerätebereiche werden für Event- und Wetter-Entities gemeinsam über die Device Registry angewendet. Lern-, Event-, Wetter- und Diagnoseentities liegen getrennt unter `entities/`; `event.py`, `sensor.py` und `switch.py` sind auf schlanke Plattform-Setups beziehungsweise Orchestrierung reduziert. Die vorhandenen Learning-Buttons wurden bewusst registriert und verhalten sich bezüglich Aktivitätsereignissen konsistent zum Switch. Die Reload-Signatur ist kanonisch und ignoriert Reihenfolgen- sowie Kandidatenänderungen. Die Config-Entry-Diagnoseplattform liefert redigierte Entry-, Options- und RF-Laufzeitdaten, ohne Adressen, Kommandos oder Rohbits offenzulegen. Übersetzungsstruktur, Platzhalter und Entity-Schlüssel werden zwischen Quell- und Sprachdateien automatisch geprüft. 100 Python-Tests sind grün. Phase 6 ist abgeschlossen.

**Akzeptanz:** Setup, Reload, Unload, Löschung und Neustart funktionieren pro Gateway stabil. Erfüllt durch die getrennten Plattformpfade, kanonische Reload-Signatur und vollständige Regressionstests.

### Phase 7 — Multi-Gateway und 868 MHz

Status: `DONE`

- [x] Config Entry und Flow um Gateway-Frequenz/-Fähigkeiten erweitern.
  - Gateway-`frequency_hz`, RX- und TX-Fähigkeiten sind in `GatewayConfig` und Config-Entry-Daten modelliert.
  - Neue Einträge erfassen diese Werte im Config Flow; bestehende Einträge erhalten kompatible 433,92-MHz-/RX-Defaults.
  - Die Übersetzungsdateien enthalten die neuen Gateway-Felder.
- [x] Mehrere Gateways mit gleicher oder unterschiedlicher `source_id` sicher behandeln.
- [x] UI-Protokolle anhand bekannter Frequenzen priorisieren.
  - `known_freqs_hz` verschiebt passende Protokolle in Decoder- und UI-Reihenfolge nach vorn, ohne andere Protokolle hart auszuschließen.
- [x] Lernmodus, Whitelist und Diagnose pro Gateway isolieren.
  - Routing bleibt primär an `source_id` gebunden; Laufzeit, Deduplizierung, Lernmodus, Whitelist, Payloads und Diagnose sind bereits Config-Entry-spezifisch.
  - Abweichungen zwischen Event- und konfigurierter Gateway-Frequenz werden diagnostiziert, blockieren aber den Empfang nicht.
- [x] ESPHome-Beispiele für 433,92 und 868,35 MHz erstellen.
  - `signalduino_rx_433.yaml` und `signalduino_rx_868.yaml` parametrisieren die gemeinsame Basis `signalduino_rx.yaml` mit separater `source_id`, Frequenz und Node-Name; `api_encryption_key` wird pro lokalem Gateway-`secrets.yaml` bereitgestellt.
- [x] Tests für identische Adressen auf mehreren Gateways ergänzen.
  - Gleiche Sender-Keys erzeugen unterschiedliche scoped Device-Identifier und können nicht über den Identifier eines anderen Gateways entfernt werden.
- [x] Optionale spätere Cross-Gateway-Deduplizierung nur als separaten Meilenstein entwerfen.
  - `docs/MULTI_GATEWAY.md` hält die aktuelle per-Gateway-Isolation, Identitätsregeln, Frequenzdiagnose und die Voraussetzungen für eine spätere opt-in-Korrelation fest.
  - Cross-Gateway-Deduplizierung bleibt bis zu diesem separat abzuschließenden Meilenstein deaktiviert.

**Stand 2026-12-25:** Phase 7 ist abgeschlossen. Gateway-Frequenzen und RX/TX-Fähigkeiten sind persistiert, routing- und laufzeitbezogener Zustand bleibt strikt `source_id`-gebunden, und identische RF-Adressen erzeugen auf unterschiedlichen Gateways getrennte Geräte. Frequenzmetadaten priorisieren passende Protokolle, ohne andere Definitionen auszuschließen. Frequenzabweichungen werden diagnostiziert und mit der konfigurierten Gateway-Frequenz verarbeitet. Die 433,92- und 868,35-MHz-ESPHome-Beispiele wurden erfolgreich konfigurationsvalidiert. Cross-Gateway-Deduplizierung ist in `docs/MULTI_GATEWAY.md` ausschließlich als bewusste, opt-in fähige spätere Erweiterung entworfen; im aktuellen Empfangspfad findet keine automatische Zusammenführung statt. 105 Python-Tests sind grün. Nächster Schritt ist Phase 8, beginnend mit dem konsistenten Abschluss der englischen Entwickler- und Anwenderdokumentation.

### Phase 8 — Dokumentation und Wartbarkeit

Status: `DONE`

- [x] Sämtliche neue Entwickler- und Anwenderdokumentation primär auf Englisch erstellen.
  - `README.md` und alle neu erstellten beziehungsweise substanziell neu strukturierten Dateien unter `docs/` verwenden Englisch als verbindliche Quellsprache.
  - Der historisch gewachsene `REFACTORING_PLAN.md` bleibt vorerst in deutscher Sprache erhalten, damit verbindliche Status-, Kompatibilitäts- und Migrationsaussagen nicht durch eine rein sprachliche Vollübersetzung verändert werden. Die Datei ist ausdrücklich die dokumentierte Ausnahme.
- [x] `README.md` auf Anwenderdokumentation reduzieren.
  - Die englische README beschreibt Installation, ESPHome-Gateway, Protokollauswahl, Lernen/Freigabe, Diagnosen, Sicherheit, Grenzen und Problembehebung und verweist für technische Details auf `docs/`.
- [x] `docs/DEVELOPMENT.md` als KI- und Entwickler-Einstieg anlegen.
  - Der englische Einstieg verweist auf Plan, Roadmap und Fachdokumente und dokumentiert Erweiterungsgrenzen, Workflow, Python-/ESPHome-Validierung, Nachrichtenverträge, Migrationen, Datenschutz und Dokumentationspflichten.
- [x] `ARCHITECTURE.md` erstellen.
  - Die englische Dokumentation beschreibt Datenfluss, ESPHome-Grenze, Gateway-Routing, Runtime, Registry/Engine, Lern- und Freigabepfade, Entities, Migrationen, Diagnose sowie aktuelle Grenzen und Erweiterungsregeln.
- [x] `ESPHOME.md` erstellen.
  - Die englische Gateway-Anleitung beschreibt Hardware, Verdrahtung, gemeinsame und frequenzspezifische YAML-Konfigurationen, Secrets, Formatter, Eventvertrag, Tuning, Inbetriebnahme, Validierung, TX-Grenze und Fehlerbehebung.
- [x] `MESSAGE_FORMATS.md` für `MS`/`MU`/`MC` erstellen.
  - Die englische Referenz trennt Event-Hülle und Serialformat, dokumentiert `MS` vollständig, grenzt den derzeit nur modellierten `MU`-/`MC`-Status ab und beschreibt Parserregeln, Fehlercodes sowie Kompatibilitätsfixtures.
- [x] `PROTOCOLS.md` mit Copy-and-Paste-Anleitung erstellen.
  - Die englische Anleitung dokumentiert Registry-Eintrag, Engine-Felder, Hooks, stabile Geräteidentität, Payload-/Entity-Pfade, Priorität, Frequenzen, Standardaktivierung, Tests und eine vollständige Copy-and-Paste-Checkliste.
- [x] `MULTI_GATEWAY.md` erstellen.
  - Die Dokumentation ist auf Englisch verfasst und beschreibt Isolation, Routing, Frequenzpriorisierung sowie die bewusst deaktivierte zukünftige Cross-Gateway-Deduplizierung.
- [x] `TESTING.md` erstellen.
  - Die englische Testdokumentation ordnet alle Testmodule zu, definiert Live-Capture-, Protokoll-, Lern-, Multi-Gateway-, ESPHome-, Übersetzungs- und Redaktionsanforderungen und enthält eine Pre-Commit- sowie Änderungsmatrix.
- [x] `ROADMAP.md` erstellen und diese Datei synchron halten.
  - Die englische Roadmap fasst den aktuellen Phasenstand, unmittelbare Meilensteine, bewusst aufgeschobene C++-, Cross-Gateway-, TX- und Nachrichtenformatarbeiten sowie die Regeln zur kontinuierlichen Plansynchronisierung zusammen.

**Akzeptanz:** Neue Sessions können ohne historische Chatkontexte Architektur, Status und nächste Arbeitsschritte erfassen.

### Phase 9 — Finales Gesamt-Review

Status: `DONE`

Diese Phase beginnt nach Abschluss der vorherigen Phasen und ist der verbindliche letzte Schritt des Refactorings. Finding-Erfassung, Priorisierung, Abarbeitung und Freigabe sind abgeschlossen.

1. [x] Gesamtes Refactoring systematisch reviewen.
   - Architektur, Datenfluss, Kompatibilität und Migrationen gegen die Ziele und Designgrundsätze dieses Plans prüfen.
   - Alle offenen Risiken, Abweichungen, unbeabsichtigten Altpfade, Dokumentationslücken und unerledigten `TODO`-Marker erfassen.
   - Tests, Runtime- und ESPHome-Pfade als Einheit betrachten, nicht nur einzelne Teilmodule prüfen.
2. [x] Findings vollständig sammeln und dokumentieren, bevor Korrekturen beginnen.
   - Befunde in `docs/FINAL_REVIEW.md` mit eindeutiger ID, Schweregrad, betroffener Komponente, Beobachtung, Reproduktion und Akzeptanzkriterium festhalten.
   - Keine Findings während der Sammelphase direkt beheben; größere Folgearbeiten werden als priorisierte Arbeitseinheiten dokumentiert.
3. [x] Findings priorisieren und einen bestätigten Abarbeitungsplan erstellen.
   - Kritische und migrationsrelevante Befunde zuerst behandeln.
   - Bewusst akzeptierte befunde oder spätere Erweiterungen getrennt als begründete Entscheidung dokumentieren.
4. [x] Bestätigte Findings einzeln und testgetrieben abarbeiten.
    - Pro Finding Regressionstest, Korrektur, Validierung und aktualisierten Status dokumentieren.
    - Keine neue Review-Runde mit ungeprüften Mischänderungen zusammenfassen.
   - FR-001 bis FR-010 sind korrigiert und in `docs/FINAL_REVIEW.md` validiert; 120 Python-Tests sind grün.
   - FR-011 ist behoben: Roadmap, Plan und Review berichten denselben Abschlussstand; alle Findings FR-001 bis FR-011 sind verifiziert abgearbeitet.
5. [x] Abschlussprüfung und Freigabe dokumentieren.
   - Vollständige Python-Testbasis und verfügbare ESPHome-Builds beziehungsweise -Tests ausführen.
   - Status aller Findings, verbleibende Risiken und die Freigabeentscheidung in `docs/FINAL_REVIEW.md` festhalten.
   - Plan, Dokumentation und Implementierungsstand synchronisieren.

**Akzeptanz:** Alle Findings sind zunächst vollständig dokumentiert. Danach ist jedes Finding entweder verifiziert behoben oder mit nachvollziehbarer Begründung akzeptiert oder verschoben. Kritische oder migrationsrelevante Findings bleiben vor Abschluss nicht offen. Der finale Dokumentations-, Test- und Implementierungsstand ist konsistent.

**Wichtiger Ablauf:** Review und Finding-Erfassung sind von der Abarbeitung getrennt. Erst wenn die Findings dokumentiert und priorisiert sind, dürfen die zugehörigen Korrekturen umgesetzt werden.

### Phase 10 — Historischen `itv1.py`-Sammelpfad auflösen

Status: `DONE`

Review-Baseline für Phase 12: `2bb55c03e438021289037a62048ed96860945901`

Phase 10 entfernt die historisch irreführende Restabhängigkeit von `itv1.py`. Der generische Runtime-Decoderpfad wurde bereits in früheren Phasen migriert; diese Phase ordnet Hooks, Wetter-Payloads, Protokoll-0-Fallback und reine Testhilfen ihren fachlichen Modulen zu und löscht den Legacy-Sammelpfad anschließend vollständig. Es wird kein neuer Kompatibilitäts-Shim unter anderem Namen eingeführt.

Die Integration wird ab Phase 10 als Neuinstallation behandelt. Rückwärtskompatibilität mit bereits vorhandenen Config Entries, Optionen, Device-Registry-Identifikatoren oder Python-Importpfaden ist nicht zwingend erforderlich. Dieser Entschluss erlaubt das Entfernen von Altpfaden, statt sie in neuen Modulen fortzuführen. Persistierte Daten aus älteren Installationen dürfen in dieser Phase absichtlich inkompatibel werden, sofern die neue Installation vollständig testbar und dokumentiert ist.

1. [x] Fachmodule und Rückgabetypen vorbereiten.
   - `weather0_1.py` übernimmt `Weather0_1Reading` und `decode_weather0_1_payload`.
   - `weather0_4.py` übernimmt `Weather0_4Reading` und `decode_weather0_4_payload`.
   - `protocol_hooks.py` nimmt `itv1_device_identity`, `freetec32_1_device_identity` und `doorbell41_device_identity` auf.
   - `protocol_fallback.py` nimmt den ausschließlich opt-in verwendeten `decode_doorbell_ms`-Fallback für Protokoll 0 auf.
   - Decoder und Helpers geben direkt `DecodedFrame` zurück; `IntertechnoFrame` wird nicht als dauerhafte parallele Darstellung erhalten.
2. [x] Produktionsimporte umstellen.
   - `protocols.py` importiert Geräteidentität und Payload-Decoder aus den fachlichen Modulen.
   - `receiver.py` importiert den Protokoll-0-Fallback ausschließlich aus `protocol_fallback.py`.
   - `entities/weather.py` importiert Lesemodelle direkt aus `weather0_1.py` und `weather0_4.py`.
   - `weather0_1.py` und `weather0_4.py` haben keine Abhängigkeit mehr zu `itv1.py`.
   - Nach diesem Schritt darf kein Produktionsmodul `.itv1` oder `itv1` importieren.
3. [x] Reine Test- und Altpfade bereinigen.
   - `timings_to_ms` und zugehörige ITv1-Timing-Hilfen in `tests/helpers.py` verschieben.
   - Den ausschließlich in Tests verwendeten `FrameConfirmer` entfernen, sofern er nicht zuvor bewusst in die Lernrichtlinie integriert wird.
   - Vorhandene Kompatibilitätsfunktionen `decode_itv1`, `decode_itv1_ms`, `decode_doorbell41_ms`, `decode_freetec32_1_ms`, `decode_weather0_1_ms` und `decode_weather0_4_ms` nicht als neuen Shim ersetzen.
   - Tests direkt auf Registry-Engine, fachliche Hooks und Wettermodule umstellen.
4. [x] Paritätsprüfung vor Löschung durchführen.
   - PT2262- und EV1527-Adressen sowie Kommandos unverändert prüfen.
   - FreeTec 32.1 und Protokoll 41 gegen Referenzframes prüfen.
   - Wetter-0.1-/0.4-Payloads, stabile Geräteadressen und alle erlaubten Längen prüfen.
   - Overflow-, Wiederholungs-, Negativ- und Live-Capture-Regressionen unverändert ausführen.
   - Protokoll 0 bleibt standardmäßig deaktiviert und ausschließlich Opt-in.
5. [x] `itv1.py` und nicht mehr benötigte Altimporte löschen.
   - Keine Import-Referenz auf `itv1.py`, `.itv1` oder `from itv1` verbleibt.
   - Keine Kopie der gelöschten Sammeldatei unter historischem oder neuem Kompatibilitätsnamen verbleibt.
6. [x] Dokumentation und Tests abschließen.
   - `docs/ARCHITECTURE.md`, `docs/PROTOCOLS.md`, `docs/TESTING.md` und `docs/ROADMAP.md` auf die neuen Modulgrenzen aktualisieren.
   - Zielstruktur in Abschnitt 4 anpassen und die frühere Aussage „`itv1.py` kann anschließend entfernt werden“ als abgeschlossen dokumentieren.
   - Vollständige Python-Testbasis und `git diff --check` ausführen.
   - Nach Abschluss Status dieser Phase auf `DONE` setzen.

**Akzeptanz:** `itv1.py` existiert nicht mehr; Produktionscode, Tests und Dokumentation enthalten keine Referenz auf die Datei; aktive Hooks, Payload-Decoder und der optionale Protokoll-0-Fallback besitzen fachliche Module; alle bestehenden Regressionen bleiben grün und es entsteht kein Legacy-Shim oder paralleler Decoderpfad.

**Stand 2026-12-25:** `protocol_hooks.py`, `protocol_fallback.py`, `weather0_1.py` und `weather0_4.py` enthalten die fachlichen Hooks und Payloads. Tests verwenden die neue `tests/helpers.py`; `itv1.py`, `IntertechnoFrame` und `FrameConfirmer` sind entfernt. Alle 118 verbleibenden Python-Tests sind grün und `git diff --check` ist erfolgreich. Der nächste Schritt ist Phase 11.

### Phase 11 — Legacy-, Import- und Altbestand-Bereinigung

Status: `IN_PROGRESS`

Mit der bestätigten Neuinstallation können Altformate und reine Kompatibilitätsmechanismen entfernt werden. Diese Phase darf bewusst brechen, muss jedoch das aktuelle Schema, die aktuelle Registry und den vollständigen frischen Setup-/Reload-/Lernpfad konsistent halten.

1. [x] Tote Konstanten und doppelte Bezeichner entfernen.
   - `DATA_RUNTIME`, `LEARNING_WINDOW_SECONDS` und `REQUIRED_LEARNING_FRAMES` löschen.
   - Doppelte `APPROVED_DEVICES`- und `PENDING_DEVICES`-Konstanten aus `device_options.py` entfernen und ausschließlich die `CONF_*`-Konstanten aus `const.py` verwenden.
   - Vor der Entfernung Nutzungs- und Testsuchen wiederholen.
2. [x] Importstruktur vereinheitlichen.
   - Direkte Testimport-Fallbacks mit `try/except ImportError` aus Produktionsmodulen entfernen, sofern sie nur Top-Level-Testimports ermöglichen.
   - Tests über einen eindeutigen Paket- beziehungsweise Pfadkontext importieren, damit echte Importfehler nicht durch einen Fallback maskiert werden.
   - Relative Imports in Produktions- und Entity-Modulen als verbindlichen Standard dokumentieren.
3. [x] Bewusst veraltete Runtime-Kompatibilität entfernen.
   - `weather_listeners` und `weather_readings` aus `SignalDuinoRuntimeData` entfernen.
   - Alle verbliebenen Aufrufer auf `payload_listeners` und `payload_readings` umstellen.
   - `__init__.py` nur noch über die aktuellen typisierten Runtime-Felder migrieren.
4. [x] Persistenz- und Registry-Altpfade entfernen.
   - Die v1-Optionsmigration und Normalisierung alter, unvollständiger Geräteformate entfernen oder auf eine explizite aktuelle-Schema-Validierung reduzieren.
   - `matching_approved_device_key` nicht mehr für alte Wetter-0.4-Schlüssel auslegen; nur kanonische Geräteidentitäten akzeptieren.
   - Legacy-Device-Identifier und den Start-Migrationsschritt `_migrate_device_registry_identifiers` entfernen.
   - Gerätelöschung nur für aktuelle gateway-bezogene Identifier behandeln.
   - `ConfigEntry`-Version und `OPTIONS_SCHEMA_VERSION` auf das weiterhin verwendete aktuelle Schema ausrichten; tote Migrationsversionen entfernen.
5. [x] Tests nach fachlichen Bereichen ordnen.
   - `test_itv1.py` nach Abschluss von Phase 10 in fachliche Protokoll-, Hook- und Fallback-Tests umbenennen oder aufteilen.
   - Gemeinsam getestete Wetter-0.1-/0.4-Fälle auf `test_weather0_1.py` und `test_weather0_4.py` trennen.
   - Tests für bewusst entfernte Altformate nicht als Kompatibilitätsvertrag weiterführen; stattdessen neue frische Schemas und kanonische Identitäten testen.
6. [ ] Dokumentation und neue Installationsgrenze aktualisieren.
   - `README.md` und `docs/` nur noch das aktuelle Schema und aktuelle Modulstruktur beschreiben.
   - Historische Migrationen nicht länger als unterstütztes Verhalten ankündigen.
   - `docs/FINAL_REVIEW.md` um die bewusste Entscheidung „Neuinstallation ohne Rückwärtskompatibilität“ ergänzen.
   - Alle verbliebenen späteren Meilensteine wie C++-Fixture-Runner, TX, `MU`/`MC`, Cross-Gateway-Deduplizierung und Hardwarevalidierung getrennt lassen.

**Stand 2026-12-25:** Die erste Phase-11-Arbeitseinheit ist abgeschlossen: Die nicht verwendeten Konstanten `DATA_RUNTIME`, `LEARNING_WINDOW_SECONDS` und `REQUIRED_LEARNING_FRAMES` sind entfernt; `device_options.py` verwendet ausschließlich `CONF_APPROVED_DEVICES` und `CONF_PENDING_DEVICES` aus `const.py`. Vorherige Nutzungsuchen bestätigten die toten Konstanten, anschließend sind 118 Python-Tests sowie `git diff --check` grün. Nächste Arbeitseinheit ist die Vereinheitlichung der Importstruktur und das Entfernen reiner Top-Level-Testimport-Fallbacks.

**Akzeptanz:** Produktionscode enthält keine toten Runtime-, Import- oder Registry-Kompatibilitätspfade. Tests und Dokumentation verwenden ausschließlich aktuelle kanonische Identitäten und das aktuelle Schema. Ein frischer Config Entry kann eingerichtet, gelernt, freigegeben, neu geladen, entladen und entfernt werden. Die vollständige Testbasis bleibt grün; alte Installationen oder persistierte Altformate gelten ausdrücklich als nicht unterstützt.

### Spätere optionale Strukturmigration

Nach Phase 11 kann als eigener Meilenstein geprüft werden, ob die noch flachen Dateien `protocols.py`, `protocol_engine.py` und `protocol_model.py` in das ursprünglich dokumentierte Paket `protocols/` mit `model.py`, `registry.py`, `engine.py` und `definitions/` überführt werden. Diese Migration ist keine Voraussetzung für Phasen 10 und 11 und darf nicht mit ihrer Aufräumarbeit vermischt werden.

### Phase 12 — Delta-Review der Phasen 10 und 11

Status: `NOT_STARTED`

Für Phase 12 wird bewusst ein **Delta-Review**, kein weiteres primäres Vollreview, verwendet. Die zu prüfende Menge ist durch die gezielten Struktur- und Kompatibilitätsänderungen der Phasen 10 und 11 klar begrenzt. Vor Beginn der Implementierung von Phase 10 muss deshalb ein reproduzierbarer Baseline-Commit beziehungsweise Tag in dieser Phase eingetragen werden. Falls die Phasen nicht in Commits getrennt werden, wird die Baseline auf den letzten Revisionstand vor Phase 10 und der Zielstand auf den vollständig validierten Abschlussstand von Phase 11 gesetzt.

1. [ ] Baseline und Änderungsbereich festlegen.
   - Letzten Commit vor Phase 10 oder einen entsprechenden Tag als Baseline dokumentieren.
   - Delta gegen den Abschlussstand von Phase 11 mit Commit- oder Merge-Base-Referenz bilden, nicht ausschließlich mit einem Datum.
   - Alle staged-, unstaged- und neuen Dateien berücksichtigen, falls der Zielstand noch nicht committed ist.
2. [ ] Geänderte Modulgrenzen und direkt betroffene Aufrufer prüfen.
   - Hooks, Wetter-Payloads, Protokoll-0-Fallback und Decoder-Rückgaben
   - Imports, Importzyklen und entfernte Testimport-Fallbacks
   - aktuelle Options-, Runtime-, Lern-, Entity- und Device-Registry-Pfade
   - Unterschiede zwischen Dokumentation und tatsächlichem Modulbesitz
3. [ ] Entfernte Kompatibilität gezielt kontrollieren.
   - Keine versehentlichen Legacy-Shims oder parallel erhaltene Datenmodelle.
   - Keine Referenzen auf `itv1.py`, alte Wetter-Keys oder unscopte Sender-Identifier.
   - Bewusst entfernte Migrationspfade stimmen mit der dokumentierten Neuinstallationsgrenze überein.
   - Keine Sensitivitäts-, Diagnostik- oder Lifecycle-Regression durch die Bereinigung.
4. [ ] Regression und Testumfang des Deltas bewerten.
   - Jede absichtliche Verhaltensänderung besitzt positive und negative Regressionstests.
   - Bestehende Live-Captures, Protokollprioritäten und Payload-Ergebnisse bleiben, soweit sie nicht ausdrücklich geändert wurden, unverändert.
   - Enge betroffene Tests vor dem vollständigen Python-Lauf ausführen.
5. [ ] Findings getrennt erfassen und verifizieren.
   - Findings in `docs/FINAL_REVIEW.md` mit Baseline, Delta, Beobachtung, Risiko, Reproduktion und Akzeptanzkriterium ergänzen.
   - Keine Korrektur während der Review-Sammelphase vermischen.
   - Abgeschlossene Korrekturen einzeln mit Regressionstest erneut prüfen und als `Resolved` markieren.
6. [ ] Abschluss und Freigabe dokumentieren.
   - Vollständige Python-Testbasis und `git diff --check` ausführen.
   - ESPHome neu validieren, wenn der Delta eine ESPHome- oder Vertragsänderung enthält.
   - Baseline, Zielrevision, Reviewumfang, offene Risiken und Freigabeentscheidung in `docs/FINAL_REVIEW.md` festhalten.
   - Plan, Roadmap und Entwicklerdokumentation mit dem Review-Ergebnis synchronisieren.

**Akzeptanz:** Der vollständige Delta zwischen dem dokumentierten Stand vor Phase 10 und dem validierten Stand nach Phase 11 wurde auf unbeabsichtigte Änderungen, entfernte Kompatibilitätsreste, Importprobleme, Regressionen und Dokumentationsdrift geprüft. Alle kritischen Findings sind behoben; verbleibende Risiken sind bewusst dokumentiert. Die Review-Baseline und Zielrevision sind reproduzierbar.

**Nächster Schritt:** Vor Implementierungsbeginn von Phase 10 den Baseline-Commit oder Tag festhalten. Nach Phase 11 ausschließlich gegen diese dokumentierte Baseline reviewen.

## 9. Vorgehen pro Protokoll

Beim Hinzufügen eines Protokolls genau in dieser Reihenfolge:

1. Quelle und Protokoll-ID dokumentieren.
2. RFFHEM-Felder übertragen.
3. Vorhandene Referenzaufnahmen als Fixtures speichern.
4. Prüfen, ob der generische Engine-Code ausreicht.
5. Nur erforderliche Hooks implementieren.
6. Payload-Felder und stabile Geräteidentität festlegen.
7. Protokoll im Registry-Katalog ergänzen.
8. Positive und negative Tests ergänzen.
9. Protokoll zunächst als nicht standardmäßig aktiv kennzeichnen.
10. Mit realen Aufnahmen oder belegten Referenzen validieren.

## 10. Teststrategie

### Unit-Tests

- Parser für `MS`, später `MU` und `MC`
- Pattern-/Clock-/Sync-Matching
- Decoder-Priorität und Mehrdeutigkeit
- Post-Demodulation
- Payloads
- Geräteidentität
- Migration
- Lernlogik

### Protokolltests

- RFFHEM-Referenzframe
- vorhandene Live-Captures
- ungültige Bitlänge
- fehlende Sync-/Startsignale
- Overflow
- Wiederholungen
- stabile Geräte-ID
- aktiviertes und deaktiviertes Protokoll

### Home-Assistant-Tests

- mehrere Config Entries
- identische Adressen auf unterschiedlichen Gateways
- Lernen, Freigeben, Löschen und Relearning
- Optionen, Reload und Unload
- Entity- und Device-Registry
- Diagnose- und Zustandsaktualisierung

### ESPHome-Tests

Gemeinsame Fixtures für:

- Pattern-Clustering
- Clock-Erkennung
- Sync-Erkennung beziehungsweise `SP=-1`
- Overflow
- 254-Pulse-Grenze
- Nachrichtenserialisierung

## 11. Session-Handoff-Regeln

Jede Agent- oder Entwicklungssession muss:

1. Diese Datei vollständig lesen.
2. Den Status der Phasen prüfen.
3. Genau eine überschaubare Arbeitseinheit auswählen.
4. Vor dem Editieren relevante Quell- und Testdateien lesen.
5. Tests vor und nach der Änderung ausführen, soweit möglich.
6. Diese Datei aktualisieren:
   - Status der bearbeiteten Phase
   - erledigte Checkboxen
   - gefundene Abweichungen
   - offene Risiken
   - klare nächste Schritte
7. Keine abgeschlossene Checkbox ohne getestetes Ergebnis setzen.
8. Keine parallele, nicht abgeschlossene Strukturmigration offen lassen, ohne einen expliziten Recovery-Hinweis zu dokumentieren.

## 12. Aktueller Startpunkt

- Workspace: bestehende Custom Integration unter `custom_components/ha_signalduino`.
- Die Phasen 0 bis 9 sind abgeschlossen; Phase 2 und 5 sind trotz dokumentierter Restgrenzen als implementiert abgeschlossen.
- Empfang, Registry-Dekodierung, Lernen, Payload-Dispatch, Geräteidentität und Multi-Gateway-Routing sind getrennte Pfade.
- ESPHome erzeugt protokollneutralen `MS`-Text für 433,92- oder 868,35-MHz-Gateways.
- README ist eine englische Anwenderdokumentation; die englischen Fachdokumente liegen unter `docs/`.
- Phase 8 ist abgeschlossen. Der historische deutschsprachige Plan bleibt als dokumentierte Sprach-Ausnahme die verbindliche Detailquelle.
- Phase 9 ist abgeschlossen; FR-001 bis FR-011 sind verifiziert behoben, und die finale Freigabe ist in `docs/FINAL_REVIEW.md` dokumentiert.
- Phase 10 ist abgeschlossen: Der historische `itv1.py`-Sammelpfad wurde fachlich aufgeteilt und entfernt.
- Phase 11 ist in Bearbeitung: Tote Legacy-, Import-, Runtime- und Persistenzpfade werden mit bestätigter Neuinstallationsgrenze entfernt.
- Phase 12 führt danach das dokumentierte Delta-Review gegen Baseline `2bb55c03e438021289037a62048ed96860945901` durch. Die Integration wird ab Phase 10 als bewusst frische Installation behandelt. Davon getrennt bleiben die ausdrücklich dokumentierten späteren beziehungsweise hardwareabhängigen Meilensteine offen.

**Stand 2026-12-25:** Die Phasen 0 bis 10 sind abgeschlossen. Phase 10 entfernte `itv1.py`; 119 aktuelle Python-Tests sind grün. Beide ESPHome-Konfigurationsvalidierungen sind aus der vorherigen Phase weiterhin erfolgreich. Phase 11 ist `IN_PROGRESS`; Konstanten-, Bezeichner-, Import-, Runtime-, Persistenz-, Registry- und Testfachbereich-Bereinigung sind abgeschlossen. Als Nächstes werden die Dokumentation und Review-Unterlagen auf die bewusste Neuinstallationsgrenze ausgerichtet. Phase 12 (`NOT_STARTED`) führt danach das dokumentierte Delta-Review gegen Baseline `2bb55c03e438021289037a62048ed96860945901` durch. Die Integration wird ab Phase 10 als bewusst frische Installation behandelt. Davon getrennt bleiben die ausdrücklich dokumentierten späteren beziehungsweise hardwareabhängigen Meilensteine offen.
