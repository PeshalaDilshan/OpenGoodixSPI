import sys
import unittest
import struct
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.diagnostics.read_sensor_serial import (
    mask_serial,
    read_otp_response,
    wait_for_ack,
    require_gxfp51a0,
)
from tools.protocol.milan_protocol import (
    build_sensor_otp_read,
    build_driver_install,
    parse_gxfp51a0_sensor_serial,
    build_command,
    build_outer_header,
    parse_frame,
    ProtocolError,
)


class SensorSerialTests(unittest.TestCase):
    def test_driver_otp_command_is_read_only_a6_request(self):
        self.assertEqual(build_sensor_otp_read().hex(" "), "a6 03 00 00 00 01")

    def test_serial_is_masked_by_default(self):
        self.assertEqual(mask_serial("TEST123"), "TE***23")

    def test_short_serial_is_fully_masked(self):
        self.assertEqual(mask_serial("ABCD"), "****")

    def test_serial_parser_reads_only_nul_terminated_prefix(self):
        otp = b"UNIT42\x00" + bytes(57)
        self.assertEqual(parse_gxfp51a0_sensor_serial(otp), "UNIT42")

    def test_serial_parser_rejects_wrong_block_size(self):
        with self.assertRaises(ProtocolError):
            parse_gxfp51a0_sensor_serial(bytes(32))


    @patch("tools.diagnostics.read_sensor_serial.fcntl.ioctl")
    @patch("tools.diagnostics.read_sensor_serial.Path.read_text")
    def test_profile_guard_rejects_unqualified_device_before_io(self, read_text, ioctl):
        read_text.return_value = "0x5187\n"
        with self.assertRaisesRegex(RuntimeError, "only enabled for GXFP51A0"):
            require_gxfp51a0("/dev/opengoodixspi-spi0.0", 123)
        ioctl.assert_not_called()

    @patch("tools.diagnostics.read_sensor_serial.fcntl.ioctl")
    @patch("tools.diagnostics.read_sensor_serial.Path.read_text")
    def test_profile_guard_requires_transport_ready(self, read_text, ioctl):
        read_text.side_effect = ["0x5100\n", "OGS-000001\n"]
        ioctl.return_value = struct.pack("i", 3)
        with self.assertRaisesRegex(RuntimeError, "transport is not ready"):
            require_gxfp51a0("/dev/opengoodixspi-spi0.0", 123)

    @patch("tools.diagnostics.read_sensor_serial.read_frame")
    def test_otp_reader_skips_ack_and_returns_only_validated_payload(self, read_frame):
        otp = b"UNIT42\x00" + bytes(57)
        ack = build_command(0xB0, bytes.fromhex("a6 07"))
        ack_frame = parse_frame(build_outer_header(0xA0, len(ack)) + ack)
        response = build_command(0xA6, otp)
        otp_frame = parse_frame(build_outer_header(0xA0, len(response)) + response)
        read_frame.side_effect = [ack_frame, otp_frame]

        self.assertEqual(read_otp_response(123, 1.0), otp)


    def test_driver_install_command_vector(self):
        self.assertEqual(build_driver_install().hex(" "), "96 03 00 01 00 10")

    @patch("tools.diagnostics.read_sensor_serial.read_frame")
    def test_wait_for_ack_matches_command_identifier(self, read_frame):
        ack = build_command(0xB0, bytes.fromhex("96 03"))
        ack_frame = parse_frame(build_outer_header(0xA0, len(ack)) + ack)
        read_frame.return_value = ack_frame
        self.assertIsNone(wait_for_ack(123, 0x96, 1.0))


if __name__ == "__main__":
    unittest.main()
