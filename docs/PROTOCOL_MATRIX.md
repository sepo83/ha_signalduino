# SIGNALduino Protocol Support Matrix

This matrix separates upstream protocol declarations from this integration's implemented and tested behavior. It is based on Ralf9's SIGNALduino FHEM implementation in [SIGNALduinoAdv_FHEM](https://github.com/Ralf9/SIGNALduinoAdv_FHEM) and cross-referenced with the broader registry in [RFD-FHEM/RFFHEM](https://github.com/RFD-FHEM/RFFHEM).

Reference revisions used for this inventory:

- [`Ralf9/SIGNALduinoAdv_FHEM`](https://github.com/Ralf9/SIGNALduinoAdv_FHEM) repository revision `33865de88b1ea507f5b7deb309aecfd72388ed04`;
- [`signalduino_protocols.pm`](https://github.com/Ralf9/SIGNALduinoAdv_FHEM/blob/master/FHEM/lib/signalduino_protocols.pm), identified by the source header as `v3.5.5-Ralf9`;
- [`RFD-FHEM/RFFHEM`](https://github.com/RFD-FHEM/RFFHEM) repository revision `8b71e510d671682df07466ef58becda159698732` for the broader upstream inventory.

The RFFHEM source supplies the shared upstream baseline. Ralf9's implementation is the named original implementation requested for this project and adds several retained variants, including `32.1` and the 200-series FIFO definitions.

## Combined upstream and integration inventory

The table is the maintenance boundary tested against `PROTOCOL_REGISTRY`. `Implemented` means the integration has an executable decoder or capture hook. `Tested` means at least one focused regression test covers positive decoding; it does not imply every device variant or live capture is validated. `—` means no implementation or focused test exists here.

The message format is derived from RFFHEM fields: `sync`/timed pulse-pair definitions become `MS`, start-only pulse-pair definitions become `MU`, `clockrange`/Manchester definitions become `MC`, and radio FIFO definitions become `MN`. Original captures remain the authority when this derived classification is ambiguous.

<!-- protocol-matrix-start -->

| Upstream key / ID | Device or protocol | Frequency | Format | Implemented | Tested | Activation | Reference, captures, and limitations |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `0` | weather (v1) | 433.92 MHz | MS | Divergent | test_protocol_fallback | Optional fallback | Local protocol 0 is a generic fallback, not the upstream weather-v1 decoder. FHEM client `CUL_TCM97001`. |
| `0.1` | weather (v2) | 433.92 MHz | MS | Yes | test_weather0_1* | Default | Upstream registry definition plus local focused tests. FHEM client `CUL_TCM97001`. |
| `0.2` | weather (v3) | 433.92 MHz | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `CUL_TCM97001`. |
| `0.3` | weather (v4) | 433.92 MHz | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `CUL_TCM97001`. |
| `0.4` | weather (v5) | 433.92 MHz | MS | Yes | test_weather0_4* | Optional | Upstream registry definition plus local focused tests. FHEM client `CUL_TCM97001`. |
| `0.5` | weather (v6) | 433.92 MHz | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `CUL_TCM97001`. |
| `1` | Conrad RSL v1 | Unspecified | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_RSL`. |
| `2` | Arduino | Unspecified | MS | — | — | — | Upstream registry definition; no local decoder/capture. Ralf9 advanced source also contains this key. Upstream development flag `m`. FHEM client `SD_AS`. |
| `3` | chip xx2260 / xx2262 | 433.92 MHz | MS | Yes | test_itv1 / receiver | Default | Local ITv1 implementation; fixed-clock FreeTec precedence is resolved and regression-tested. FHEM client `IT`. |
| `3.1 (ID 3)` | itv1_sync40 | 433.92 MHz | MS | — | — | — | RFFHEM definition emits protocol ID 3; not registered locally. Ralf9 advanced source also contains this key. FHEM client `IT`. |
| `4` | arctech2 | Unspecified | MS | — | — | — | Upstream registry definition; no local decoder/capture. Ralf9 advanced source also contains this key. FHEM client `IT`. |
| `5` | Unitec | Unspecified | MU | — | — | — | Upstream registry definition; no local decoder/capture. Ralf9 advanced source also contains this key. Upstream development flag `y`. |
| `6` | TCM 218943 | 433.92 MHz | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `CUL_TCM97001`. |
| `7` | Weather | 433.92 MHz | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS07`. |
| `7.1` | Weather | 433.92 MHz | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS07`. |
| `8` | TX3 Protocol | Unspecified | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `CUL_TX`. |
| `9` | weather | 433.92 MHz / 868.35 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS09`. |
| `10` | Oregon Scientific v2\|v3 | Unspecified | MC | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `OREGON`. |
| `11` | Arduino | Unspecified | MC | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_AS`. |
| `12` | Hideki | 433.92 MHz | MC | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `Hideki`. |
| `13` | FLAMINGO FA21 | 433.92 MHz | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `FLAMINGO`. |
| `13.1` | FLAMINGO FA22RF / FA21RF / LM-101LD | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `FLAMINGO`. |
| `13.2 (ID 13)` | LM-101LD | 433.92 MHz | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `FLAMINGO`. |
| `14` | LED X-MAS | 433.92 MHz | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `15` | TCM 234759 Bell | Unspecified | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_BELL`. |
| `16` | Dooya | Unspecified | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `Dooya`. |
| `17` | arctech / Intertechno | 433.92 MHz | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `IT`. |
| `17.1` | Intertechno | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `IT`. |
| `18` | Oregon Scientific v1 | 433.92 MHz | MC | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `OREGON`. |
| `19` | minify | Unspecified | MU | — | — | — | Upstream registry definition; no local decoder/capture. |
| `20` | RCnoName20 | 433.92 MHz | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `20.1` | RCnoName20 | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `21` | Einhell Garagedoor | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. |
| `22` | HAMULiGHT | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `23` | Pearl | Unspecified | MS | — | — | — | Upstream registry definition; no local decoder/capture. |
| `24` | Visivo remote | 315 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `25` | les led remote | Unspecified | MS | — | — | — | Upstream registry definition; no local decoder/capture. |
| `26` | xavax | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `27` | EFTH-800 | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `28` | IC Ledspot | Unspecified | MU | — | — | — | Upstream registry definition; no local decoder/capture. |
| `29` | HT12e | Unspecified | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `30` | diverse | Unspecified | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `31` | LTECH | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. |
| `32` | wireless doorbell | 433.92 MHz | MU | Divergent | — | — | Current MU definition; Ralf9 retains the older MS definition separately as key 32.1. FHEM client `SD_BELL`. |
| `32.1 (ID 32)` | FreeTec PE-6946 | 433.92 MHz | MS | Yes | test_protocol_32_1 | Default | Ralf9 upstream definition for the older MS capture path. Local registry keeps the key as 32.1. FHEM client `SD_BELL`. |
| `33` | weather | 433.92 MHz | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `33.1` | TFA 30.3200 | 433.92 MHz | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `33.2` | Tchibo | 433.92 MHz | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `34` | QUIGG \| LIBRA \| Mandolyn \| Pollin ISOTRONIC | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `35` | HomeEasy HE800 | Unspecified | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `IT`. |
| `36` | remote | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. |
| `37` | Bresser 7009994 | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `38` | NC-3911 | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `39` | X10 Protocol | Unspecified | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `RFXX10REC`. |
| `40` | Romotec | Unspecified | MU | — | — | — | Upstream registry definition; no local decoder/capture. |
| `41` | wireless doorbell | 433.92 MHz | MS | Yes | test_protocol_41 | Default | Upstream registry definition plus local focused tests. FHEM client `SD_BELL`. |
| `42` | wireless doorbell | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_BELL`. |
| `43` | Somfy RTS | 433.42 MHz | MC | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SOMFY`. |
| `44` | BresserTemeo | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `44.1 (ID 44)` | BresserTemeo | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `45` | Revolt | Unspecified | MU | — | — | — | Upstream registry definition; no local decoder/capture. Ralf9 advanced source also contains this key. FHEM client `Revolt`. |
| `46` | SKXxxx, GF0x0x | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `47` | Maverick | 433.92 MHz | MC | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS_Maverick`. |
| `48` | TFA JOKER | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `49` | GT-9000 | 433.92 MHz | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_GT`. |
| `49.1` | GT-9000 | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_GT`. |
| `49.2` | GT-9000 | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_GT`. |
| `50` | Opus_XT300 | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `51` | weather | 433.92 MHz | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `52` | Oregon Scientific PIR | 433.92 MHz | MC | — | — | — | Upstream registry definition; no local decoder/capture. |
| `53` | AHFL 433 B2 | 433.92 MHz | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `54` | TFA 30.3233.01 | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `54.1` | TFA 30.3233.01 | 433.92 MHz | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `55` | QUIGG_GT-1000 | Unspecified | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `IT`. |
| `56` | AC114-xxB | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `57` | m-e | Unspecified | MC | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_BELL`. |
| `58` | TFA 30.3208.0 | 433.92 MHz | MC | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `59` | AK-HD-4 | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. |
| `60` | WS2000 | Unspecified | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `CUL_WS`. |
| `61` | FS10 | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `FS10`. |
| `62` | Clarus_Switch | Unspecified | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `IT`. |
| `63` | Warema | Unspecified | MU | — | — | — | Upstream registry definition; no local decoder/capture. Upstream development flag `y`. |
| `64` | WH2 | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `65` | HomeEasy HE_EU | Unspecified | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `IT`. |
| `66` | WS7035 | Unspecified | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `CUL_TX`. |
| `67` | WS7053 | Unspecified | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `CUL_TX`. |
| `68` | OR28V | 433.92 MHz | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `69` | Hoermann | 433.92 MHz / 868.35 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `70` | FHT80TF | 868.35 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `CUL_FHTTK`. |
| `71` | PEARL | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `72` | Siro shutter | Unspecified | MC | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `Siro`. |
| `72.1 (ID 72)` | Siro shutter | Unspecified | MC | — | — | — | Upstream registry definition; no local decoder/capture. Upstream development flag `m`. FHEM client `Siro`. |
| `73` | FHT80 | 868.35 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `FHT`. |
| `74` | FS20 | 868.35 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `FS20`. |
| `74.1` | FS20 | 868.35 MHz | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `FS20`. |
| `75` | Conrad RSL v2 | Unspecified | MU | — | — | — | Upstream registry definition; no local decoder/capture. Upstream development flag `y`. FHEM client `SD_RSL`. |
| `76` | LED XM21 | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `77` | NANO_DS1820_4Fach | Unspecified | MU | — | — | — | Upstream registry definition; no local decoder/capture. Upstream development flag `y`. FHEM client `CUL_TX`. |
| `78` | BeSmart_Sx | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. Ralf9 advanced source also contains this key. FHEM client `SD_UT`. |
| `79` | wireless doorbell | Unspecified | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_BELL`. |
| `80` | EM1000WZ | 868.35 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `CUL_EM`. |
| `81` | SA-434-1 | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `82` | Fernotron | Unspecified | MU | — | — | — | Upstream registry definition; no local decoder/capture. Upstream development flag `m`. FHEM client `Fernotron`. |
| `83` | RH787T, BeEasy_TX | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `84` | IAN 283582 / TV-4848 | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `85` | TFA 30.3222.02 | Unspecified | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `86` | BOSCH \| CAME \| Novy \| Neff \| Refsta Topdraft | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `87` | JAROLIFT | 433.92 MHz | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_Keeloq`. |
| `88` | HCS300/HCS301 | 433.92 MHz / 868.35 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_Keeloq`. |
| `89` | TFA 30.3221.02 | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `90` | mumbi \| MANAX | 433.92 MHz | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `91` | Atlantic security | 433.92 MHz / 868.35 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `91.1` | Atlantic security | 433.92 MHz / 868.35 MHz | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `92` | KRINNER Lumix | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `93` | ESTO Lighting GmbH | 433.92 MHz | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `94` | Atech | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `95` | Techmar | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `96` | Grothe Mistral SE | 868.35 MHz | MC | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_BELL`. |
| `97` | Momento | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `98` | GEA-028DB | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_BELL`. |
| `99` | Navaris 44344.04 | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `100` | Lacrosse mode 1 | 868.3 MHz | MN | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `LaCrosse`. |
| `101` | PCA 301 | 868.950 MHz | MN | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `PCA301`. |
| `102` | KoppFreeControl | 868.3 MHz | MN | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `KOPP_FC`. |
| `103` | Lacrosse mode 2 | 868.3 MHz | MN | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `LaCrosse`. |
| `104` | TR60C-1 | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `105` | BF-301 | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `106` | GT-TMBBQ-01 | Unspecified | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `107` | WH51 433.92 MHz | 433.92 MHz | MN | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `107.1` | WH51 868.35 MHz | 868.35 MHz | MN | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `108` | Bresser 5in1 | 868.300 MHz | MN | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `109` | Rojaflex | 433.92 MHz | MN | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_Rojaflex`. |
| `110` | ADE_WS_1907 | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `111` | TS-FT002 | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `112` | Avantek | 433.3 MHz | MN | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_BELL`. |
| `113` | GFGT_433_B1 | 433.92 MHz | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `114` | TR401 | Unspecified | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `115` | Bresser 6in1 | 868.300 MHz | MN | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `116` | WH57 | 433.92 MHz | MN | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `116.1` | WH57 | 868.35 MHz | MN | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `117` | Bresser 7in1 | 868.300 MHz | MN | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `118` | Meikee | Unspecified | MU | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `118.1` | Meikee | Unspecified | MS | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_UT`. |
| `119` | Funkbus | Unspecified | MC | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `SD_WS`. |
| `120` | TFA 35.1077.54.S2 | 868.35 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. Ralf9 advanced source also contains this key. FHEM client `SD_WS`. |
| `121` | Busch-Transcontrol | Unspecified | MU | — | — | — | Upstream registry definition; no local decoder/capture. Ralf9 advanced source also contains this key. FHEM client `SD_UT`. |
| `122` | TM40 | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. Ralf9 advanced source also contains this key. FHEM client `SD_WS`. |
| `123` | IBS-P01R | 433.92 MHz | MN | — | — | — | Upstream registry definition; no local decoder/capture. Ralf9 advanced source also contains this key. FHEM client `SD_WS`. |
| `125` | Fine Offset WH31 / DP50 | 868.35 MHz | MN | Yes | test_weather_wh31 + two-channel live WH31 | Default | Ralf9 protocol 125 capture, payload, integrity, channel-aware identity, and successful two-channel live reception with plausible values. FHEM client `SD_WS`. |
| `126 (ID 125)` | WH40 | 868.35 MHz | MN | — | — | — | Upstream registry definition; no local decoder/capture. Ralf9 advanced source also contains this key. FHEM client `SD_WS`. |
| `127` | RCnoName127 | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. Ralf9 advanced source also contains this key. FHEM client `SD_UT`. |
| `127.1` | RCnoName127 | 433.92 MHz | MS | — | — | — | Upstream registry definition; no local decoder/capture. Ralf9 advanced source also contains this key. FHEM client `SD_UT`. |
| `128` | RCnoName128 | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. Ralf9 advanced source also contains this key. FHEM client `SD_UT`. |
| `128.1` | RCnoName128 | 433.92 MHz | MS | — | — | — | Upstream registry definition; no local decoder/capture. Ralf9 advanced source also contains this key. FHEM client `SD_UT`. |
| `129` | FT-0835 | 433.92 MHz | MC | — | — | — | Upstream registry definition; no local decoder/capture. Ralf9 advanced source also contains this key. FHEM client `SD_WS`. |
| `130` | CREATE_6601TL | 433.92 MHz | MS | — | — | — | Upstream registry definition; no local decoder/capture. Ralf9 advanced source also contains this key. FHEM client `SD_UT`. |
| `131` | Bresser lightning | 868.300 MHz | MN | — | — | — | Upstream registry definition; no local decoder/capture. Ralf9 advanced source also contains this key. FHEM client `SD_WS`. |
| `132` | HA-HX2 | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. Ralf9 advanced source also contains this key. FHEM client `SD_UT`. |
| `133` | WMBus_S | 868.300 MHz | MN | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `WMBUS`. |
| `134` | WMBus_T | 868.950 MHz | MN | — | — | — | Upstream registry definition; no local decoder/capture. FHEM client `WMBUS`. |
| `135` | TFA 30.3255.02 | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. Ralf9 advanced source also contains this key. FHEM client `SD_WS`. |
| `136` | EMOS E06016 wind | 433.92 MHz | MU | — | — | — | Upstream registry definition; no local decoder/capture. Ralf9 advanced source also contains this key. FHEM client `SD_WS`. |
| `12.1 (ID 12)` | Hideki protocol not invert | Unspecified | MC | — | — | — | Present in Ralf9 advanced source only; firmware development/test variant. FHEM client `Hideki`. |
| `43.1` | Somfy RTS no fix | 433.42 MHz | MC | — | — | — | Present in Ralf9 advanced source only. FHEM client `SOMFY`. |
| `119.1` | Funkbus | 433.420 MHz | MC | — | — | — | Present in Ralf9 advanced source only. FHEM client `IFB`. |
| `124` | FB-Powerboat | Unspecified | MU | — | — | — | Present in Ralf9 advanced source only; no RFD-FHEM baseline row and no local implementation. |
| `124.1` | FB-Powerboat | Unspecified | MS | — | — | — | Present in Ralf9 advanced source only; no RFD-FHEM baseline row and no local implementation. |
| `198` | VONDOM RGBW LED Blumentopf | Unspecified | MU | — | — | — | Present in Ralf9 advanced source only; no RFD-FHEM baseline row and no local implementation. |
| `199` | HT21E (BEG) | Unspecified | MU | — | — | — | Present in Ralf9 advanced source only; development flag `y`. FHEM client `SD_UT`. |
| `200` | Honeywell ActivLink | 868.35 MHz | MU | — | — | — | Present in Ralf9 advanced source only. Doorbell and PIR variants. |
| `200.1` | Honeywell ActivLink | 868.35 MHz | MU | — | — | — | Present in Ralf9 advanced source only. Doorbell and PIR variants. |
| `201` | WS1080 | 868.3 MHz | MN | — | — | — | Present in Ralf9 advanced source only. FHEM client `LaCrosse`. |
| `202` | TX22 | 868.3 MHz | MN | — | — | — | Present in Ralf9 advanced source only. FHEM client `LaCrosse`. |
| `203` | TX38 | 868.3 MHz | MN | — | — | — | Present in Ralf9 advanced source only. FHEM client `LaCrosse`. |
| `204` | WH24 / WH65A/B | 868.3 MHz | MN | Yes | test_weather_wh65 / live capture | Default | Ralf9 upstream definition with sync `2DD4`, 2-FSK FIFO mode, and FHEM client `SD_WS`. |
| `205` | WH25 / WH25A / WH32B | 868.3 / 868.35 MHz | MN | Yes | test_weather_wh25 + live SD_WS_205 | Default | Ralf9 protocol 205 capture and Sum-8; the live seven-byte sender delivered plausible temperature, humidity, and pressure. Battery polarity remains an open known issue for a FHEM cross-check. FHEM client `SD_WS`. |
| `205.1` | WH25 / WH25A | 868.3 MHz | MN | Via 205 | test_weather_wh25 | Via 205 | Integrated into the protocol-205 capture path; a valid reversed-nibble bitsum yields an eight-byte normalized frame. FHEM client `SD_WS`. |
| `206` | W136 | 868.3 MHz | MN | — | — | — | Present in Ralf9 advanced source only. FHEM client `SD_WS`. |
| `207` | Bresser Profi 7in1 | 868.35 MHz | MN | — | — | — | Present in Ralf9 advanced source only. FHEM client `SD_WS`. |
| `208` | WMBus S | 868.3 MHz | MN | — | — | — | Present in Ralf9 advanced source only. FHEM client `WMBUS`. |
| `209` | WMBus T | 868.9497 / 434.475 MHz | MN | — | — | — | Present in Ralf9 advanced source only. FHEM client `WMBUS`. |
| `210` | WMBus C | 868.9497 / 434.475 MHz | MN | — | — | — | Present in Ralf9 advanced source only. FHEM client `WMBUS`. |
| `212` | HMS | Unspecified | MC | — | — | — | Present in Ralf9 advanced source only. FHEM client `HMS`. |
| `214` | WH68 | 868.35 MHz | MN | — | — | — | Present in Ralf9 advanced source only. FHEM client `SD_WS`. |
| `215` | MAX | 868.3 MHz | MN | — | — | — | Present in Ralf9 advanced source only. FHEM client `CUL_MAX`. |
| `216` | ESA2000 | Unspecified | MC | — | — | — | Present in Ralf9 advanced source only. FHEM client `ESA2000`. |
| `217` | Vevor 7in1 | 868.3 MHz | MN | — | — | — | Present in Ralf9 advanced source only. FHEM client `SD_WS`. |
| `218` | Eberle Instat r1 | 868 MHz | MU | — | — | — | Present in Ralf9 advanced source only. |
| `218.1` | Eberle Instat r1 | 868 MHz | MU | — | — | — | Present in Ralf9 advanced source only. |
<!-- protocol-matrix-end -->

## Interpretation rules and known gaps

- A protocol being listed upstream does not make it supported by this integration.
- Local protocol IDs may intentionally differ from current upstream keys. Such deviations must be explicit and must not be merged by name alone. `32.1` is preserved as an upstream Ralf9 key; `204` is also defined upstream in Ralf9 even though it is absent from the current RFD-FHEM `Data.pm` inventory.
- `0` is not a universal compatibility path. The local fallback is opt-in and does not implement RFFHEM weather protocol 0.
- Upstream `32` currently describes a `MU` FreeTec PE-6946 path, while upstream/local `32.1` retains the older `MS` path. The two must be compared with preserved captures, especially because protocol 3 can also match similar bell signals.
- `knownFreqs` is an inclusion boundary in this integration; configured gateways expose and decode only protocols matching their frequency.
- New protocols remain disabled by default until positive, negative, overlap, identity, and Home Assistant lifecycle evidence exists.
