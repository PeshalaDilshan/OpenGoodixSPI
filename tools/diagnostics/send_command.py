#!/usr/bin/env python3
"""Send one complete Goodix inner command packet to the kernel transport."""
import argparse
import os
import sys

from pathlib import Path

try:
    from .device import resolve_device
except ImportError:
    from device import resolve_device

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "protocol"))

from milan_protocol import (
    ProtocolError,
    build_outer_header,
    parse_frame,
    validate_host_command,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("hex_packet",
                        help="inner packet hex, including its length and checksum")
    parser.add_argument("--device", default=None)
    args = parser.parse_args()

    try:
        packet = bytes.fromhex(args.hex_packet)
        validate_host_command(packet)
        parse_frame(build_outer_header(0xA0, len(packet)) + packet)
        fd = os.open(resolve_device(args.device), os.O_WRONLY)
        try:
            written = os.write(fd, packet)
            if written != len(packet):
                raise OSError(f"short write: {written}/{len(packet)}")
        finally:
            os.close(fd)
        print(f"Sent {written} command bytes.")
        return 0
    except (ValueError, OSError, ProtocolError, RuntimeError) as exc:
        print(f"Command rejected: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
