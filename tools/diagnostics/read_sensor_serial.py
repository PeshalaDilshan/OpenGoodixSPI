#!/usr/bin/env python3
"""Read the GXFP51A0 sensor serial from OTP; never dump or save the OTP block."""

from __future__ import annotations

import argparse
import fcntl
import os
from pathlib import Path
import select
import struct
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    from .device import resolve_device
except ImportError:
    from device import resolve_device

from tools.protocol.milan_protocol import (
    GXFP51A0_OTP_SIZE,
    ProtocolError,
    build_sensor_otp_read,
    build_nop,
    build_driver_install,
    build_firmware_version_read,
    build_chip_id_read,
    parse_frame,
    parse_gxfp51a0_sensor_serial,
)


IOCTL_GET_STATE = 0x80044701
STATE_TRANSPORT_READY = 2
GXFP51A0_PROFILE_ID = 0x5100
MAX_OUTER_BODY_LENGTH = 0x7FFC


def sysfs_instance_path(device_path: str) -> Path:
    """Return the sysfs class directory that corresponds to a device node."""
    return Path("/sys/class/opengoodix") / Path(device_path).name


def require_gxfp51a0(device_path: str, fd: int) -> str:
    """Require the exact active profile and a healthy transport before I/O."""
    instance = sysfs_instance_path(device_path)
    try:
        profile_id = int((instance / "profile_id").read_text().strip(), 0)
        driver_serial = (instance / "driver_serial").read_text().strip()
    except (OSError, ValueError) as exc:
        raise RuntimeError(
            f"cannot verify the bound OpenGoodixSPI profile at {instance}"
        ) from exc

    if profile_id != GXFP51A0_PROFILE_ID:
        raise RuntimeError(
            f"OTP read is only enabled for GXFP51A0 (profile 0x5100); "
            f"selected profile is 0x{profile_id:04x}"
        )

    result = fcntl.ioctl(fd, IOCTL_GET_STATE, struct.pack("i", 0))
    state = struct.unpack("i", result[:4])[0]
    if state != STATE_TRANSPORT_READY:
        raise RuntimeError(
            f"transport is not ready (state {state}); no OTP command was sent"
        )
    return driver_serial


def read_exact(fd: int, size: int, deadline: float) -> bytes:
    poller = select.poll()
    poller.register(fd, select.POLLIN | select.POLLERR | select.POLLHUP)
    result = bytearray()

    while len(result) < size:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("timed out waiting for the OTP response")
        events = poller.poll(max(1, int(remaining * 1000)))
        if not events:
            raise TimeoutError("timed out waiting for the OTP response")
        try:
            chunk = os.read(fd, size - len(result))
        except BlockingIOError:
            continue
        if not chunk:
            raise RuntimeError("transport returned EOF while reading a frame")
        result.extend(chunk)

    return bytes(result)


def read_frame(fd: int, deadline: float):
    header = read_exact(fd, 4, deadline)
    body_length = int.from_bytes(header[1:3], "little")
    if not 1 <= body_length <= MAX_OUTER_BODY_LENGTH:
        raise ProtocolError(f"invalid outer frame length {body_length}")
    body = read_exact(fd, body_length, deadline)
    return parse_frame(header + body)



def wait_for_ack(fd: int, command_id: int, timeout: float) -> None:
    """Wait for the matching Goodix ACK frame, ignoring unrelated queued frames."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        frame = read_frame(fd, deadline)
        body = frame.body
        if (not frame.is_tls and len(body) >= 5 and body[0] == 0xB0
                and body[3] == command_id):
            return
    raise TimeoutError(f"no ACK for command 0x{command_id:02x}")


def wait_for_response(fd: int, command_id: int, timeout: float):
    """Wait for a validated non-TLS command response."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        frame = read_frame(fd, deadline)
        if not frame.is_tls and frame.body and frame.body[0] == command_id:
            return frame
    raise TimeoutError(f"no response for command 0x{command_id:02x}")


def send_command(fd: int, label: str, packet: bytes) -> None:
    written = os.write(fd, packet)
    if written != len(packet):
        raise OSError(f"short {label} command write: {written}/{len(packet)}")


def read_otp_response(fd: int, timeout: float) -> bytes:
    """Wait through any ACK frames and return only the validated 64-byte OTP."""
    frame = wait_for_response(fd, 0xA6, timeout)
    if len(frame.body) != 3 + GXFP51A0_OTP_SIZE + 1:
        raise ProtocolError(
            f"unexpected GXFP51A0 OTP response size: {len(frame.body)}"
        )
    if int.from_bytes(frame.body[1:3], "little") != GXFP51A0_OTP_SIZE + 1:
        raise ProtocolError("unexpected GXFP51A0 OTP inner length")

    # Return only the payload. The full response is never printed or saved.
    return frame.body[3:-1]


def mask_serial(serial: str) -> str:
    if len(serial) <= 4:
        return "*" * len(serial)
    return serial[:2] + ("*" * (len(serial) - 4)) + serial[-2:]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--device",
        default=None,
        help="specific /dev/opengoodixspi-* node (required when multiple sensors exist)",
    )
    parser.add_argument("--timeout", type=float, default=5.0)
    parser.add_argument(
        "--show-full",
        action="store_true",
        help="display the full device-identifying serial instead of a masked value",
    )
    args = parser.parse_args()

    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    if args.show_full and os.geteuid() != 0:
        print("--show-full requires root; use the masked default otherwise.", file=sys.stderr)
        return 1

    try:
        device_path = resolve_device(args.device)
        fd = os.open(device_path, os.O_RDWR | os.O_NONBLOCK)
    except (OSError, RuntimeError) as exc:
        print(f"Cannot open {args.device or 'auto-discovery'}: {exc}", file=sys.stderr)
        return 1

    try:
        driver_serial = require_gxfp51a0(device_path, fd)

        # Follow the documented GXFP51A0/ST411 host command preamble:
        # NOP -> DriverState::Install -> NOP -> EVK version -> chip ID -> OTP.
        # This does not reset, flash, provision or open a TLS session.
        send_command(fd, "initial NOP", build_nop())
        send_command(fd, "driver-state install", build_driver_install())
        wait_for_ack(fd, 0x96, args.timeout)
        send_command(fd, "post-install NOP", build_nop())

        send_command(fd, "EVK version query", build_firmware_version_read())
        wait_for_response(fd, 0xA8, args.timeout)

        send_command(fd, "sensor chip-ID query", build_chip_id_read())
        chip_frame = wait_for_response(fd, 0x82, args.timeout)
        if len(chip_frame.body) < 6:
            raise ProtocolError("chip-ID response is too short")
        chip_id = int.from_bytes(chip_frame.body[4:6], "little")
        if chip_id != 0x2504:
            raise RuntimeError(
                f"unexpected sensor chip ID 0x{chip_id:04x}; refusing OTP read"
            )

        send_command(fd, "OTP read", build_sensor_otp_read())
        otp = read_otp_response(fd, args.timeout)
        serial = parse_gxfp51a0_sensor_serial(otp)

        print(f"OpenGoodixSPI driver serial: {driver_serial}")
        if args.show_full:
            print(
                "Warning: the full sensor serial is device-identifying information "
                "and may be retained in terminal logs.",
                file=sys.stderr,
            )
            print(f"Sensor hardware serial: {serial}")
        else:
            print(f"Sensor hardware serial (masked): {mask_serial(serial)}")
        print("OTP payload was not printed or written to disk.")
        return 0
    except (OSError, RuntimeError, ProtocolError, TimeoutError) as exc:
        print(f"Sensor serial read failed: {exc}", file=sys.stderr)
        return 1
    finally:
        os.close(fd)


if __name__ == "__main__":
    raise SystemExit(main())
