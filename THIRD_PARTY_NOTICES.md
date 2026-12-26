# Third-party notices

`ha_signalduino` is licensed under GPL-3.0-or-later. See [LICENSE](LICENSE).

## Ralf9/RFFHEM

This project uses protocol knowledge, timing definitions, payload layouts, CRC behavior, and reference captures derived from the RFFHEM/SIGNALduino ecosystem, including:

- `Ralf9/RFFHEM`, <https://github.com/Ralf9/RFFHEM>
- `FHEM/lib/signalduino_protocols.pm`
- `FHEM/00_SIGNALduino.pm`
- `FHEM/14_SD_WS.pm`

RFFHEM is distributed under the GNU General Public License, version 3. See <https://github.com/Ralf9/RFFHEM/blob/master/LICENSE>.

## Ralf9/SIGNALDuino

The message format and parts of the pulse-framing behavior are based on the SIGNALduino project and the `dev-r422_cc1101` implementation:

- `Ralf9/SIGNALDuino`, <https://github.com/Ralf9/SIGNALDuino>
- `SIGNALduinoAdv/signalDecoder4.cpp` and related files

The relevant SIGNALduino source identifies itself as GPL-3.0-or-later. See <https://github.com/Ralf9/SIGNALDuino>.

## Other runtime dependencies

The integration and example firmware also use Home Assistant, ESPHome, ESP-IDF, and their dependencies. Those projects and components remain under their respective licenses and are not relicensed by this repository. Generated ESPHome build artifacts are excluded from this repository's source distribution.

## Project branding

The SVG graphics in `assets/` and PNG integration-brand graphics in `brand/` are original to this project and are licensed with the project under GPL-3.0-or-later. They use general house and radio-wave motifs in Home Assistant-inspired colors, but they are not official Home Assistant or SIGNALduino logos and do not indicate endorsement.
