"""Tests for gateway routing and the protocol-neutral reception pipeline."""

import unittest

from ha_signalduino.errors import (
    UnsupportedComponentVersionError,
    UnsupportedContractVersionError,
    UnsupportedMessageTypeError,
)
from ha_signalduino.device_options import approved_device_frame
from ha_signalduino.models import DecodedFrame, SignalDuinoRuntimeData
from ha_signalduino.receiver import (
    decode_frame_payload,
    dispatch_approved_frame,
    frame_has_payload_decoder,
    receive_signalduino_event,
    reception_is_duplicate,
)
from ha_signalduino.message import parse_signalduino_event_strict
from ha_signalduino.protocols import protocols_for_frequency


class ReceiverTests(unittest.TestCase):
    def test_accepts_legacy_and_supported_contract_versions(self) -> None:
        base = {
            "source_id": "rf-gateway-433",
            "message_type": "MS",
            "message": "MS;P0=300;D=01;CP=0;SP=-1;",
        }

        legacy = receive_signalduino_event(base, "rf-gateway-433")
        supported = receive_signalduino_event(
            {
                **base,
                "message": "MS;P0=300;D=01;CP=0;SP=-1;CV=1;",
                "signalduino_contract_version": 1,
            },
            "rf-gateway-433",
        )

        assert legacy is not None and supported is not None
        self.assertIsNone(legacy.message.contract_version)
        self.assertIsNone(legacy.message.component_version)
        self.assertEqual(supported.message.contract_version, 1)
        self.assertEqual(supported.message.component_version, 1)

    def test_rejects_unsupported_contract_version_before_decoding(self) -> None:
        with self.assertRaises(UnsupportedContractVersionError) as error:
            receive_signalduino_event(
                {
                    "source_id": "rf-gateway-433",
                    "message_type": "MS",
                    "message": "MS;P0=300;D=01;CP=0;SP=-1;",
                    "signalduino_contract_version": 2,
                },
                "rf-gateway-433",
            )

        self.assertEqual(
            error.exception.code,
            "unsupported_contract_version",
        )

    def test_rejects_unsupported_component_version_before_decoding(self) -> None:
        with self.assertRaises(UnsupportedComponentVersionError) as error:
            receive_signalduino_event(
                {
                    "source_id": "rf-gateway-433",
                    "message_type": "MS",
                    "message": (
                        "MS;P0=300;D=01;CP=0;SP=-1;CV=2;"
                    ),
                    "signalduino_contract_version": 1,
                },
                "rf-gateway-433",
            )

        self.assertEqual(error.exception.code, "unsupported_component_version")
        self.assertEqual(error.exception.version, 2)

    def test_routes_and_decodes_itv1_event(self) -> None:
        message = (
            "MS;P0=300;P1=-9300;P2=900;P3=-300;"
            "D=01" + "23" * 24 + ";CP=0;SP=1;"
        )
        result = receive_signalduino_event(
            {
                "source_id": "rf-gateway-433",
                "message_type": "MS",
                "gateway_frequency_hz": 433_920_000,
                "message": message,
            },
            "rf-gateway-433",
        )

        self.assertIsNotNone(result)
        assert result is not None
        self.assertEqual(result.message.raw, message)
        self.assertEqual(len(result.frames), 1)
        self.assertEqual(result.frames[0].protocol_id, "3")
        self.assertEqual(result.frames[0].encoding, "pt2262")

    def test_ignores_events_for_another_gateway_before_parsing(self) -> None:
        self.assertIsNone(
            receive_signalduino_event(
                {"source_id": "rf-gateway-868", "message": "invalid"},
                "rf-gateway-433",
            )
        )

    def test_rejects_valid_but_unsupported_event_types(self) -> None:
        with self.assertRaises(UnsupportedMessageTypeError):
            receive_signalduino_event(
                {
                    "source_id": "rf-gateway-433",
                    "message_type": "MU",
                    "message": "MU;P0=400;D=01;CP=0;",
                },
                "rf-gateway-433",
            )

    def test_payload_dispatch_uses_registered_hook(self) -> None:
        message = (
            "MS;P0=450;P1=-9450;P2=-1800;P3=-4050;"
            "D=01" + "03" * 12 + "02" * 20 + ";CP=0;SP=1;"
        )
        result = receive_signalduino_event(
            {"source_id": "gateway", "message_type": "MS", "message": message},
            "gateway",
        )

        self.assertIsNotNone(result)
        assert result is not None
        frame = result.frames[0]
        self.assertEqual(frame.protocol_id, "0.4")
        self.assertTrue(frame_has_payload_decoder(frame))
        self.assertIsNotNone(decode_frame_payload(frame))

    def test_deduplicates_equal_structure_within_window(self) -> None:
        recent = {}
        first = {
            "source_id": "gateway",
            "message_type": "MS",
            "message": "MS;P0=300;D=01;CP=0;SP=-1;R=10;",
        }
        second = {**first, "message": first["message"].replace("R=10", "R=20")}

        first_result = receive_signalduino_event(first, "gateway", recent, 10.0)
        second_result = receive_signalduino_event(second, "gateway", recent, 10.2)

        assert first_result is not None and second_result is not None
        self.assertFalse(first_result.duplicate)
        self.assertTrue(second_result.duplicate)

    def test_duplicate_tracking_expires(self) -> None:
        recent = {}
        data = {
            "source_id": "gateway",
            "message_type": "MS",
            "message": "MS;P0=300;D=01;CP=0;SP=-1;",
        }

        receive_signalduino_event(data, "gateway", recent, 10.0)
        result = receive_signalduino_event(data, "gateway", recent, 10.4)

        assert result is not None
        self.assertFalse(result.duplicate)

    def test_duplicate_tracking_is_gateway_and_type_scoped(self) -> None:
        recent = {}
        first = parse_signalduino_event_strict(
            {"source_id": "gateway-a", "message": "MS;P0=300;D=01;CP=0;"}
        )
        other_gateway = parse_signalduino_event_strict(
            {"source_id": "gateway-b", "message": "MS;P0=300;D=01;CP=0;"}
        )
        other_type = parse_signalduino_event_strict(
            {"source_id": "gateway-a", "message": "MU;P0=300;D=01;CP=0;"}
        )

        self.assertFalse(reception_is_duplicate(first, recent, 10.0))
        self.assertFalse(reception_is_duplicate(other_gateway, recent, 10.1))
        self.assertFalse(reception_is_duplicate(other_type, recent, 10.2))

    def test_device_path_reconstructs_approved_frame(self) -> None:
        frame = approved_device_frame(
            {
                "protocol_id": "3",
                "encoding": "ev1527",
                "address": "1" * 20,
                "command": "0100",
                "raw_bits": "1" * 20 + "0100",
            }
        )

        self.assertEqual(frame.protocol_id, "3")
        self.assertEqual(frame.device_key, "ev1527_" + "1" * 20)
        self.assertEqual(frame.bits, "1" * 20 + "0100")

    def test_sensor_path_redecodes_persisted_payload(self) -> None:
        bits = f"{0x5A:08b}1011{(-52 & 0xFFF):012b}{57:08b}"
        frame = approved_device_frame(
            {
                "protocol_id": "0.1",
                "encoding": "weather0.1",
                "address": "P0.1#AURIOL:5A",
                "command": bits,
                "raw_bits": bits,
            }
        )

        payload = decode_frame_payload(frame)

        self.assertIsNotNone(payload)
        assert payload is not None
        self.assertEqual(payload.model, "AURIOL")
        self.assertEqual(payload.temperature, -5.2)
        self.assertIsNone(payload.humidity)

    def test_event_path_dispatches_non_payload_frame(self) -> None:
        frame = DecodedFrame("3", "ev1527", "0" * 24, "0" * 20, "0000")
        runtime = SignalDuinoRuntimeData()

        destination = dispatch_approved_frame(frame, frame.device_key, runtime)

        self.assertEqual(destination, "event")
        self.assertEqual(runtime.payload_readings, {})

    def test_payload_path_publishes_without_event_dispatch(self) -> None:
        bits = "1001100110110000001111010110"
        frame = DecodedFrame(
            "0.1", "weather0.1", bits, "P0.1#Mebus:9B", bits
        )
        runtime = SignalDuinoRuntimeData()

        destination = dispatch_approved_frame(frame, frame.device_key, runtime)

        self.assertEqual(destination, "payload")
        self.assertIsNotNone(runtime.payload_readings.get(frame.device_key))

    def test_payload_path_reports_invalid_payload(self) -> None:
        frame = DecodedFrame(
            "0.1",
            "weather0.1",
            f"{int('0007FF00', 16):032b}",
            "P0.1#AURIOL:00",
            "00000000000001111111111100000000",
        )
        runtime = SignalDuinoRuntimeData()

        destination = dispatch_approved_frame(frame, frame.device_key, runtime)

        self.assertEqual(destination, "payload_invalid")
        self.assertEqual(runtime.payload_readings, {})

    def test_protocol_0_4_dispatches_all_registered_frame_lengths(self) -> None:
        payload_bits = "01011111100000000011110101110001"
        for bit_count in range(32, 37):
            with self.subTest(bit_count=bit_count):
                bits = payload_bits + "0" * (bit_count - 32)
                frame = DecodedFrame(
                    "0.4", "weather0.4", bits, f"P0.4#{bits[:8]}", bits
                )
                runtime = SignalDuinoRuntimeData()

                destination = dispatch_approved_frame(
                    frame, frame.device_key, runtime
                )

                self.assertEqual(destination, "payload")
                self.assertIsNotNone(runtime.payload_readings.get(frame.device_key))

    def test_frequency_filters_unsupported_protocols(self) -> None:
        compatible = protocols_for_frequency(868_350_000)

        self.assertEqual(
            set(compatible),
            {"125", "204", "205"},
        )
        self.assertEqual(compatible[0], "204")

    def test_frequency_mismatch_is_non_fatal_and_reports_configured_frequency(self) -> None:
        message = (
            "MS;P0=300;P1=-9300;P2=900;P3=-300;"
            "D=01" + "23" * 24 + ";CP=0;SP=1;"
        )
        result = receive_signalduino_event(
            {
                "source_id": "gateway",
                "message_type": "MS",
                "gateway_frequency_hz": 868_350_000,
                "message": message,
            },
            "gateway",
            expected_frequency_hz=433_920_000,
        )

        assert result is not None
        self.assertTrue(result.frequency_mismatch)
        self.assertEqual(result.message.gateway_frequency_hz, 433_920_000)
        self.assertTrue(result.frames)

    def test_missing_legacy_frequency_uses_configured_gateway_frequency(self) -> None:
        message = (
            "MS;P0=300;P1=-9300;P2=900;P3=-300;"
            "D=01" + "23" * 24 + ";CP=0;SP=1;"
        )
        result = receive_signalduino_event(
            {
                "source_id": "gateway",
                "message_type": "MS",
                "message": message,
            },
            "gateway",
            expected_frequency_hz=868_350_000,
        )

        self.assertIsNotNone(result)
        assert result is not None
        self.assertFalse(result.frequency_mismatch)
        self.assertEqual(result.message.gateway_frequency_hz, 868_350_000)
        self.assertFalse(result.frames)

    def test_receives_protocol_204_mn_packet(self) -> None:
        message = "MN;D=245067E287410000000100020000008C14;R=71;"
        result = receive_signalduino_event(
            {
                "source_id": "rf-gateway-868",
                "message_type": "MN",
                "gateway_frequency_hz": 868_350_000,
                "message": message,
            },
            "rf-gateway-868",
            expected_frequency_hz=868_350_000,
        )

        self.assertIsNotNone(result)
        assert result is not None
        self.assertEqual(len(result.frames), 1)
        self.assertEqual(result.frames[0].protocol_id, "204")
        self.assertEqual(result.frames[0].address, "P204#50")

    def test_receives_protocol_125_mn_packet(self) -> None:
        result = receive_signalduino_event(
            {
                "source_id": "rf-gateway-868",
                "message_type": "MN",
                "gateway_frequency_hz": 868_350_000,
                "message": "MN;D=3024817F1CF56500000000000000000000000000;R=18;",
            },
            "rf-gateway-868",
            expected_frequency_hz=868_350_000,
        )

        self.assertIsNotNone(result)
        assert result is not None
        self.assertEqual(len(result.frames), 1)
        self.assertEqual(result.frames[0].protocol_id, "125")
        self.assertEqual(result.frames[0].address, "P125#24:CH1")

    def test_receives_protocol_205_mn_packet(self) -> None:
        result = receive_signalduino_event(
            {
                "source_id": "rf-gateway-868",
                "message_type": "MN",
                "gateway_frequency_hz": 868_350_000,
                "message": "MN;D=E23A874127101B00000000000000000000000000;R=18;",
            },
            "rf-gateway-868",
            expected_frequency_hz=868_350_000,
        )

        self.assertIsNotNone(result)
        assert result is not None
        self.assertEqual(len(result.frames), 1)
        self.assertEqual(result.frames[0].protocol_id, "205")
        self.assertEqual(result.frames[0].address, "P205#23")

    def test_freetec_live_bursts_resolve_before_itv1(self) -> None:
        captures = (
            (
                "MS;P0=171;P1=-6071;P2=-592;P3=569;P4=-220;P5=214;"
                "D=0102023434023434340202023434023434340234020202343401520"
                "234340234343402020234340234343402340202023434010202343402"
                "343434020202343402343434023402020234340102023434023434340"
                "20202343402343434023402020234340152;CP=0;SP=1;O;",
                "P32#371BA3",
            ),
            (
                "MS;P0=158;P1=-6324;P2=575;P3=-249;P4=-650;P5=200;P6=150;"
                "D=0123042323042323042304232304042323230423040404232301230"
                "423230423230423042323040423232304230404042323012304232304"
                "232354230423230464232323642364040423230123042323042323042"
                "30423230404232323042304040423230123;CP=0;SP=1;O;",
                "P32#B6B3A3",
            ),
        )

        for message, expected_address in captures:
            with self.subTest(expected_address=expected_address):
                result = receive_signalduino_event(
                    {
                        "source_id": "rf-gateway-433",
                        "message_type": "MS",
                        "gateway_frequency_hz": 433_920_000,
                        "message": message,
                    },
                    "rf-gateway-433",
                    expected_frequency_hz=433_920_000,
                )

                self.assertIsNotNone(result)
                assert result is not None
                self.assertTrue(result.frames)
                self.assertTrue(
                    all(frame.protocol_id == "32.1" for frame in result.frames)
                )
                self.assertEqual(result.frames[0].address, expected_address)

    def test_routes_protocol_204_mn_fifo_event(self) -> None:
        result = receive_signalduino_event(
            {
                "source_id": "rf-gateway-868",
                "message_type": "MN",
                "gateway_frequency_hz": 868_350_000,
                "message": "MN;D=245067E287410000000100020000008C14;R=71;",
            },
            "rf-gateway-868",
            expected_frequency_hz=868_350_000,
        )

        self.assertIsNotNone(result)
        assert result is not None
        self.assertEqual(len(result.frames), 1)
        self.assertEqual(result.frames[0].protocol_id, "204")
        self.assertEqual(result.frames[0].address, "P204#50")


if __name__ == "__main__":
    unittest.main()
