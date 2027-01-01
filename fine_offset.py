"""Shared integrity helpers for Fine Offset FIFO protocols."""

# SPDX-License-Identifier: GPL-3.0-or-later


def crc8(data: bytes, polynomial: int = 0x31) -> int:
    """Calculate an MSB-first CRC-8 value."""
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = ((crc << 1) ^ polynomial) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc
