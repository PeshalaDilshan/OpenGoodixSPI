import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.protocol.milan_protocol import (
    ProtocolError,
    build_chip_id_read,
    build_firmware_version_read,
    build_nop,
    build_outer_header,
    parse_frame,
    validate_host_command,
)


class MilanProtocolTests(unittest.TestCase):
    def test_outer_header_known_vector(self):
        self.assertEqual(build_outer_header(0xA0, 8), bytes.fromhex("a0 08 00 a8"))

    def test_nop_known_vector(self):
        self.assertEqual(build_nop(), bytes.fromhex("00 05 00 00 00 00 00 88"))

    def test_chip_id_read_known_vector(self):
        self.assertEqual(
            build_chip_id_read(),
            bytes.fromhex("82 06 00 00 00 00 04 00 1e"),
        )

    def test_firmware_version_request(self):
        self.assertEqual(
            build_firmware_version_read(),
            bytes.fromhex("a8 03 00 00 00 ff"),
        )

    def test_ack_frame_known_vector(self):
        raw = bytes.fromhex("a0 06 00 a6 b0 03 00 a8 03 4c")
        frame = parse_frame(raw)
        self.assertEqual(frame.packet_type, 0xA0)
        self.assertEqual(frame.body, bytes.fromhex("b0 03 00 a8 03 4c"))

    def test_tls_outer_frame_does_not_apply_goodix_checksum(self):
        body = bytes.fromhex("16 03 03 00 01")
        header = build_outer_header(0xB0, len(body))
        frame = parse_frame(header + body)
        self.assertTrue(frame.is_tls)
        self.assertEqual(frame.body, body)

    def test_rejects_bad_outer_checksum(self):
        raw = bytearray.fromhex("a0 06 00 a6 b0 03 00 a8 03 4c")
        raw[3] ^= 1
        with self.assertRaisesRegex(ProtocolError, "outer header checksum"):
            parse_frame(bytes(raw))

    def test_rejects_bad_inner_checksum(self):
        raw = bytearray.fromhex("a0 06 00 a6 b0 03 00 a8 03 4c")
        raw[-1] ^= 1
        with self.assertRaisesRegex(ProtocolError, "inner Goodix checksum"):
            parse_frame(bytes(raw))

    def test_no_ack_command_checksum_plus_one(self):
        raw = bytes.fromhex("a0 09 00 a9 af 06 00 55 5c bf 00 00 86")
        frame = parse_frame(raw)
        self.assertEqual(frame.body[0], 0xAF)

    def test_no_ack_builder_uses_plus_one_checksum(self):
        from milan_protocol import build_command
        packet = build_command(0x01, b"\x00")
        ordinary = (0xAA - sum(packet[:-1])) & 0xFF
        self.assertEqual(packet[-1], (ordinary + 1) & 0xFF)

    def test_host_command_policy_blocks_provisioning_and_firmware_groups(self):
        from milan_protocol import build_command
        for command in (0xE0, 0xE4, 0xF0, 0xFE, 0xFF):
            with self.subTest(command=command):
                packet = build_command(command, b"\x00")
                with self.assertRaisesRegex(ProtocolError, "blocked"):
                    validate_host_command(packet)

    def test_host_command_policy_accepts_safe_read_command(self):
        validate_host_command(build_chip_id_read())

    def test_rejects_inner_length_mismatch(self):
        raw = bytearray.fromhex("a0 06 00 a6 b0 03 00 a8 03 4c")
        raw[5] = 0x04
        raw[3] = (raw[0] + raw[1] + raw[2]) & 0xFF
        with self.assertRaisesRegex(ProtocolError, "inner Goodix command length"):
            parse_frame(bytes(raw))


if __name__ == "__main__":
    unittest.main()
