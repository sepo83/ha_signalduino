"""Regression tests for privacy-safe default logging."""

from pathlib import Path
import unittest


class PrivacyRegressionTests(unittest.TestCase):
    def test_default_logs_do_not_include_raw_rf_fields(self) -> None:
        event_source = (
            Path(__file__).parents[1] / "event.py"
        ).read_text(encoding="utf-8")

        self.assertNotIn(
            '"Ignoring unsupported SignalDuino event: %s (%s)", event_data',
            event_source,
        )
        self.assertNotIn(
            '"Ignoring malformed SignalDuino event payload: %s", event_data',
            event_source,
        )
        self.assertNotIn('Ignoring duplicate SignalDuino reception: %s", message', event_source)
        self.assertNotIn('SignalDuino MS frame not decoded: %s", message', event_source)
        self.assertNotIn("frame.device_key,\n                )", event_source)

    def test_esphome_defaults_do_not_dump_raw_messages(self) -> None:
        root = Path(__file__).parents[1] / "esphome"
        for filename in ("signalduino_rx_433.yaml", "signalduino_rx_868.yaml"):
            with self.subTest(filename=filename):
                yaml = (root / filename).read_text(encoding="utf-8")

                self.assertIn("level: INFO", yaml)
                self.assertIn("event: esphome.signalduino_ms", yaml)
                if filename.endswith("_868.yaml"):
                    self.assertIn("format: \"SignalDuino packet: %u bytes\"", yaml)
                    self.assertIn("level: DEBUG\n          format: \"SignalDuino packet: %u bytes\"", yaml)
                    self.assertNotIn("dump: raw", yaml)
                else:
                    self.assertIn("format: \"SignalDuino: %s\"", yaml)
                    self.assertIn("level: DEBUG\n          format: \"SignalDuino: %s\"", yaml)


if __name__ == "__main__":
    unittest.main()
