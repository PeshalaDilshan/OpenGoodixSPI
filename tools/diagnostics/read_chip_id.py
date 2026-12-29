#!/usr/bin/env python3
"""Read the documented GXFP51A0 firmware version and 0x82 chip register."""
from __future__ import annotations

import argparse
import errno
import os
import select
import sys
import time

from pathlib import Path

try:
    from .device import resolve_device
except ImportError:
    from device import resolve_device

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "protocol"))

from milan_protocol import (
    ProtocolError,
    build_chip_id_read,
    build_firmware_version_read,
    build_nop,
    parse_frame,
)


DEVICE = None


def read_exact(fd: int, size: int, deadline: float) -> bytes:
    poller = select.poll()
    poller.register(fd, select.POLLIN | select.POLLERR | select.POLLHUP)
    result = bytearray()
    while len(result) < size:
        remaining = deadline - time.monotonic()
        if remaining <= 0 or not poller.poll(max(1, int(remaining * 1000))):
            raise TimeoutError("timed out waiting for an IRQ-driven response")
        try:
            part = os.read(fd, size - len(result))
        except OSError as exc:
            if exc.errno in (errno.EAGAIN, errno.ENODATA):
                continue
            raise
        if not part:
            raise RuntimeError("transport returned EOF")
        result.extend(part)
    return bytes(result)


def read_frame(fd: int, timeout: float):
    deadline = time.monotonic() + timeout
    header = read_exact(fd, 4, deadline)
    length = int.from_bytes(header[1:3], "little")
    if not 1 <= length <= 32764:
        raise ProtocolError(f"invalid frame length {length}")
    body = read_exact(fd, length, deadline)
    return parse_frame(header + body)


def send(fd: int, label: str, packet: bytes) -> None:
    written = os.write(fd, packet)
    if written != len(packet):
        raise OSError(f"{label}: short write {written}/{len(packet)}")
    print(f"TX {label}: {packet.hex(' ')}")


def collect(fd: int, timeout: float, limit: int = 4):
    frames = []
    for _ in range(limit):
        try:
            frame = read_frame(fd, timeout)
        except TimeoutError:
            break
        frames.append(frame)
        print(f"RX type=0x{frame.packet_type:02x}: {frame.body.hex(' ')}")
    return frames


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", default=DEVICE)
    parser.add_argument("--timeout", type=float, default=1.0)
    args = parser.parse_args()
    if args.timeout <= 0:
        parser.error("--timeout must be positive")

    try:
        device_path = resolve_device(args.device)
        fd = os.open(device_path, os.O_RDWR | os.O_NONBLOCK)
    except (OSError, RuntimeError) as exc:
        print(f"Cannot open {args.device or 'auto-discovery'}: {exc}", file=sys.stderr)
        return 1

    try:
        send(fd, "NOP", build_nop())
        send(fd, "firmware-version query (0xA8)", build_firmware_version_read())
        version_frames = collect(fd, args.timeout)
        for frame in version_frames:
            if not frame.is_tls and frame.body[0] == 0xA8:
                version = frame.body[3:-1].split(b"\x00", 1)[0]
                try:
                    print("Firmware: " + version.decode("ascii"))
                except UnicodeDecodeError:
                    print("Firmware response is not printable ASCII.")
        send(fd, "chip-ID register read (0x82)", build_chip_id_read())
        id_frames = collect(fd, args.timeout)
        matches = [f for f in id_frames if not f.is_tls and f.body[0] == 0x82]
        if not matches or len(matches[-1].body) < 7:
            print("No valid 0x82 register-read response received.", file=sys.stderr)
            return 2
        chip_id = int.from_bytes(matches[-1].body[4:6], "little")
        print(f"Sensor chip ID: 0x{chip_id:04x}")
        return 0
    except (OSError, RuntimeError, ProtocolError, TimeoutError) as exc:
        print(f"Diagnostic failed: {exc}", file=sys.stderr)
        return 1
    finally:
        os.close(fd)


if __name__ == "__main__":
    raise SystemExit(main())
