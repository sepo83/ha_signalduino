"""Documentation drift checks for the protocol support matrix."""

from pathlib import Path
import re
import unittest

from ha_signalduino.protocols import PROTOCOL_REGISTRY


MATRIX_PATH = Path(__file__).resolve().parents[1] / "docs" / "PROTOCOL_MATRIX.md"


class ProtocolMatrixTests(unittest.TestCase):
    """Keep locally implemented rows aligned with the protocol registry."""

    def test_implemented_protocol_rows_match_protocol_registry(self) -> None:
        matrix = MATRIX_PATH.read_text(encoding="utf-8")
        table = matrix.split("<!-- protocol-matrix-start -->", 1)[1].split(
            "<!-- protocol-matrix-end -->", 1
        )[0]
        rows = []

        for line in table.splitlines():
            match = re.match(
                r"^\| `([^`]+)` \| .* \| (Yes|Divergent|—) \| "
                r"([^|]+) \| ([^|]+) \|",
                line,
            )
            if match:
                protocol_id, implemented, tested, activation = match.groups()
                if tested.strip() == "—":
                    continue
                protocol_id = protocol_id.split(" (ID ", 1)[0]
                rows.append(
                    (
                        protocol_id,
                        implemented.strip(),
                        activation.strip() == "Default",
                    )
                )

        self.assertEqual(
            [(protocol_id, enabled) for protocol_id, _, enabled in rows],
            [
                (protocol_id, spec.enabled_by_default)
                for protocol_id, spec in PROTOCOL_REGISTRY.items()
            ],
        )


if __name__ == "__main__":
    unittest.main()
