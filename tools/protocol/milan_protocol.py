#!/usr/bin/env python3
"""Offline-testable Goodix Milan-SPI packet codec."""

from __future__ import annotations

from dataclasses import dataclass
import struct

OUTER_MESSAGE = 0xA0
OUTER_TLS = 0xB0
NULL_CHECKSUM = 0x88
CHECKSUM_SEED = 0xAA
MAX_BODY_LENGTH = 0x7FFC
GXFP51A0_OTP_SIZE = 64


class ProtocolError(ValueError):
    """The received packet does not match the documented wire contract."""


def _checksum(data: bytes) -> int:
    return (CHECKSUM_SEED - sum(data)) & 0xFF


def build_command(command: int, payload: bytes = b"", *,
                  no_checksum: bool = False) -> bytes:
    """Build an inner command packet (command, LE length, payload, checksum)."""
    if not 0 <= command <= 0xFF:
        raise ValueError("command must fit in one byte")
    if len(payload) > 0xFFFD:
        raise ValueError("payload is too large for the 16-bit Goodix length")

    prefix = bytes((command,)) + struct.pack("<H", len(payload) + 1) + payload
    if no_checksum:
        checksum = NULL_CHECKSUM
    else:
        checksum = _checksum(prefix)
        # The packed command's low bit marks no-ACK; its checksum is +1.
        if command & 0x01:
            checksum = (checksum + 1) & 0xFF
    return prefix + bytes((checksum,))


def build_outer_header(packet_type: int, body_length: int) -> bytes:
    """Build the four-byte outer SPI header; the kernel adds it on write()."""
    if not 0 <= packet_type <= 0xFF:
        raise ValueError("packet type must fit in one byte")
    if not 1 <= body_length <= MAX_BODY_LENGTH:
        raise ValueError("body length is outside the supported frame range")
    prefix = bytes((packet_type,)) + struct.pack("<H", body_length)
    if (packet_type & 0xF0) not in (OUTER_MESSAGE, OUTER_TLS):
        raise ValueError("outer packet type must use the A or B message class")
    return prefix + bytes((sum(prefix) & 0xFF,))


@dataclass(frozen=True)
class GoodixFrame:
    packet_type: int
    body: bytes

    @property
    def is_tls(self) -> bool:
        return (self.packet_type & 0xF0) == OUTER_TLS


def parse_frame(frame: bytes) -> GoodixFrame:
    """Validate and decode a complete outer frame returned by the kernel."""
    if len(frame) < 5:
        raise ProtocolError("frame is shorter than its header and minimum body")
    packet_type = frame[0]
    if (packet_type & 0xF0) not in (OUTER_MESSAGE, OUTER_TLS):
        raise ProtocolError(f"unsupported outer packet type 0x{packet_type:02x}")
    body_length = int.from_bytes(frame[1:3], "little")
    if body_length == 0 or body_length > MAX_BODY_LENGTH:
        raise ProtocolError(f"invalid outer body length {body_length}")
    if frame[3] != (sum(frame[:3]) & 0xFF):
        raise ProtocolError("outer header checksum mismatch")
    if len(frame) != body_length + 4:
        raise ProtocolError(
            f"outer length says {body_length} bytes, received {len(frame) - 4}"
        )

    body = frame[4:]
    if (packet_type & 0xF0) == OUTER_MESSAGE:
        if len(body) < 4:
            raise ProtocolError("Goodix command body is too short")
        inner_length = int.from_bytes(body[1:3], "little")
        if inner_length + 3 != len(body):
            raise ProtocolError("inner Goodix command length mismatch")
        if body[-1] != NULL_CHECKSUM:
            expected = _checksum(body[:-1])
            if body[0] & 0x01:
                expected = (expected + 1) & 0xFF
            if body[-1] != expected:
                raise ProtocolError("inner Goodix checksum mismatch")

    return GoodixFrame(packet_type=packet_type, body=body)


def validate_host_command(packet: bytes) -> None:
    """Reject malformed packets and firmware/provisioning command groups."""
    if len(packet) < 4:
        raise ProtocolError("inner command packet is too short")
    if packet[0] >> 4 in (0x0E, 0x0F):
        raise ProtocolError(
            "production/provisioning and firmware-update commands are blocked"
        )
    inner_length = int.from_bytes(packet[1:3], "little")
    if inner_length + 3 != len(packet):
        raise ProtocolError("inner Goodix command length mismatch")
    if packet[-1] != NULL_CHECKSUM:
        expected = _checksum(packet[:-1])
        if packet[0] & 0x01:
            expected = (expected + 1) & 0xFF
        if packet[-1] != expected:
            raise ProtocolError("inner Goodix checksum mismatch")


def build_nop() -> bytes:
    """Known no-ACK NOP packet with the documented 0x88 checksum sentinel."""
    return build_command(0x00, b"\x00\x00\x00\x00", no_checksum=True)


def build_driver_install() -> bytes:
    """Set the documented GXFP51A0 host driver state to installed."""
    return build_command(0x96, b"\x01\x00")


def build_chip_id_read() -> bytes:
    """Read four bytes from sensor register 0x0000 (observed GXFP51A0 form)."""
    return build_command(0x82, b"\x00\x00\x00\x04\x00")


def build_firmware_version_read() -> bytes:
    """Read the MCU firmware version via the observed 0xA8 command."""
    return build_command(0xA8, b"\x00\x00")


def build_sensor_otp_read() -> bytes:
    """Read the 64-byte OTP block on the qualified GXFP51A0 / ST411 path."""
    return build_command(0xA6, b"\x00\x00")


def parse_gxfp51a0_sensor_serial(otp: bytes) -> str:
    """Extract the leading ASCII serial field from a verified 64-byte OTP block.

    The exact GXFP51A0 reference documents the serial at the start of OTP.
    The field is NUL-terminated in the observed response; the remainder of the
    calibration block is deliberately not interpreted here.
    """
    if len(otp) != GXFP51A0_OTP_SIZE:
        raise ProtocolError(
            f"GXFP51A0 OTP must be {GXFP51A0_OTP_SIZE} bytes, got {len(otp)}"
        )

    serial_field = otp.split(b"\x00", 1)[0]
    if not 1 <= len(serial_field) <= 16:
        raise ProtocolError("OTP serial field has an unexpected length")
    if any(byte < 0x21 or byte > 0x7E for byte in serial_field):
        raise ProtocolError("OTP serial field is not printable ASCII")

    try:
        return serial_field.decode("ascii")
    except UnicodeDecodeError as exc:
        raise ProtocolError("OTP serial field is not ASCII") from exc
