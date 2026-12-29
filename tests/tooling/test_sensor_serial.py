import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.diagnostics.read_sensor_serial import mask_serial
from tools.protocol.milan_protocol import (
    build_sensor_otp_read,
    parse_gxfp51a0_sensor_serial,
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


if __name__ == "__main__":
    unittest.main()
