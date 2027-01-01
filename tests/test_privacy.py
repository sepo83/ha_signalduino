"""Regression tests for privacy-safe default logging."""

from pathlib import Path
import unittest


class PrivacyRegressionTests(unittest.TestCase):
    def test_default_logs_do_not_include_raw_rf_fields(self) -> None:
        event_source = (
            Path(__file__).parents[1] / "event.py"
        ).read_text(encoding="utf-8")

        self.assertNotIn(
            '"Ignoring unsupported HA SignalDuino event: %s (%s)", event_data',
            event_source,
        )
        self.assertNotIn(
            '"Ignoring malformed HA SignalDuino event payload: %s", event_data',
            event_source,
        )
        self.assertNotIn('Ignoring duplicate HA SignalDuino reception: %s", message', event_source)
        self.assertNotIn('HA SignalDuino MS frame not decoded: %s", message', event_source)
        self.assertNotIn(
            '_LOGGER.warning(\n                "HA SignalDuino %s frame not decoded"',
            event_source,
        )
        self.assertNotIn("frame.device_key,\n                )", event_source)

    def test_esphome_defaults_do_not_dump_raw_messages(self) -> None:
        root = Path(__file__).parents[1] / "esphome"
        for filename in ("signalduino_rx_433.yaml", "signalduino_rx_868.yaml"):
            with self.subTest(filename=filename):
                yaml = (root / filename).read_text(encoding="utf-8")

                self.assertIn("event: esphome.signalduino_ms", yaml)
                self.assertIn("level: INFO", yaml)
                self.assertNotIn("dump: raw", yaml)
                if filename.endswith("_868.yaml"):
                    self.assertIn('ESP_LOGD("main", "HA SignalDuino: %s"', yaml)
                    self.assertIn('log_message = "MN;D="', yaml)
                else:
                    self.assertIn('format: "HA SignalDuino: %s"', yaml)
                    self.assertIn(
                        'level: DEBUG\n          format: "HA SignalDuino: %s"', yaml
                    )


if __name__ == "__main__":
    unittest.main()
