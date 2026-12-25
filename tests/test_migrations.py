"""Tests for current config-entry options schema validation."""

import unittest

from ha_signalduino.const import (
    CONF_APPROVED_DEVICES,
    CONF_LEARNING_DURATION,
    CONF_OPTIONS_SCHEMA_VERSION,
    CONF_PENDING_DEVICES,
    CONF_PROTOCOL_WHITELIST,
    OPTIONS_SCHEMA_VERSION,
)
from ha_signalduino.migrations import options_match_current_schema


class OptionsSchemaTests(unittest.TestCase):
    def test_accepts_complete_current_options(self) -> None:
        device = {
            "protocol_id": "0.4",
            "encoding": "weather0.4",
            "address": "P0.4#01011111",
            "command": "sample",
            "raw_bits": "0" * 32,
            "name": "Patio sensor",
            "role": "weather",
            "area_id": "outside",
        }
        options = {
            CONF_OPTIONS_SCHEMA_VERSION: OPTIONS_SCHEMA_VERSION,
            CONF_PROTOCOL_WHITELIST: ["0.4"],
            CONF_LEARNING_DURATION: 60,
            CONF_PENDING_DEVICES: {},
            CONF_APPROVED_DEVICES: {"weather0.4_P0.4#01011111": device},
        }

        self.assertTrue(options_match_current_schema(options))

    def test_rejects_legacy_or_incomplete_options(self) -> None:
        valid = {
            CONF_OPTIONS_SCHEMA_VERSION: OPTIONS_SCHEMA_VERSION,
            CONF_PROTOCOL_WHITELIST: ["3"],
            CONF_LEARNING_DURATION: 120,
            CONF_PENDING_DEVICES: {},
            CONF_APPROVED_DEVICES: {},
        }

        for options in (
            {**valid, CONF_OPTIONS_SCHEMA_VERSION: 1},
            {key: value for key, value in valid.items() if key != CONF_PENDING_DEVICES},
            {**valid, CONF_PROTOCOL_WHITELIST: "3"},
            {
                **valid,
                CONF_APPROVED_DEVICES: {
                    "legacy": {"encoding": "ev1527", "address": "legacy"}
                },
            },
        ):
            with self.subTest(options=options):
                self.assertFalse(options_match_current_schema(options))


if __name__ == "__main__":
    unittest.main()
