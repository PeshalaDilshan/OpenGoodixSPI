#!/usr/bin/env python3
"""OpenGoodixSPI framed-transport diagnostics (not a biometric tester)."""
from __future__ import annotations

import argparse
import errno
import fcntl
import os
import select
import struct
import sys
import time

from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "protocol"))

try:
    from .device import resolve_device
except ImportError:
    from device import resolve_device

from milan_protocol import (
    ProtocolError,
    build_outer_header,
    parse_frame,
    validate_host_command,
)

DEVICE_PATH = None
IOCTL_GET_STATE = 0x80044701
IOCTL_RESET = 0x00004702
STATE_MAP = {
    0: "OFFLINE",
    1: "PROFILE_ONLY",
    2: "TRANSPORT_READY (not biometric-ready)",
    3: "ERROR",
}


def read_exact(fd: int, size: int, deadline: float) -> bytes:
    poller = select.poll()
    poller.register(fd, select.POLLIN | select.POLLERR | select.POLLHUP)
    result = bytearray()
    while len(result) < size:
        remaining = deadline - time.monotonic()
        if remaining <= 0 or not poller.poll(max(1, int(remaining * 1000))):
            raise TimeoutError("timed out waiting for an IRQ-driven response frame")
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
        raise ProtocolError(f"invalid outer frame length: {length}")
    return parse_frame(header + read_exact(fd, length, deadline))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", default=DEVICE_PATH)
    parser.add_argument("--state", action="store_true")
    parser.add_argument("--reset", action="store_true")
    parser.add_argument("--cmd", help="one complete inner command packet as hex")
    parser.add_argument("--read", action="store_true", help="read one response frame")
    parser.add_argument("--timeout", type=float, default=10.0)
    parser.add_argument("-o", "--output", default="sensor-frame.bin")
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
        if args.state:
            raw = struct.pack("i", 0)
            result = fcntl.ioctl(fd, IOCTL_GET_STATE, raw)
            state = struct.unpack("i", result)[0]
            print(f"Driver state: {STATE_MAP.get(state, f'UNKNOWN ({state})')}")
        if args.reset:
            fcntl.ioctl(fd, IOCTL_RESET)
            print("Profile GPIO reset applied; queued frames cleared.")
        if args.cmd:
            command = bytes.fromhex(args.cmd)
            validate_host_command(command)
            parse_frame(build_outer_header(0xA0, len(command)) + command)
            sent = os.write(fd, command)
            if sent != len(command):
                raise OSError(f"short write: {sent}/{len(command)}")
            print(f"Sent {sent} command bytes: {command.hex(' ')}")
        if args.read:
            print("Waiting for one response frame (not necessarily an image)...")
            frame = read_frame(fd, args.timeout)
            raw = (bytes((frame.packet_type,)) +
                   len(frame.body).to_bytes(2, "little"))
            raw += bytes((sum(raw) & 0xFF,)) + frame.body
            with open(args.output, "wb") as output:
                output.write(raw)
            print(f"Saved {len(raw)} response bytes to {args.output}")
            print(f"Frame type 0x{frame.packet_type:02x}; TLS={frame.is_tls}")
        return 0
    except (OSError, ValueError, ProtocolError, TimeoutError, RuntimeError) as exc:
        print(f"Diagnostic failed: {exc}", file=sys.stderr)
        return 1
    finally:
        os.close(fd)


if __name__ == "__main__":
    raise SystemExit(main())
