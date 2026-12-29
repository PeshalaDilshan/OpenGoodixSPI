#!/usr/bin/env python3
"""Read the OpenGoodixSPI transport/profile state."""
import argparse
import fcntl
import os
import struct
import sys

try:
    from .device import resolve_device
except ImportError:
    from device import resolve_device

DEVICE = None
IOCTL_GET_STATE = 0x80044701
IOCTL_RESET = 0x00004702
STATES = {
    0: "OFFLINE",
    1: "PROFILE_ONLY",
    2: "TRANSPORT_READY (not biometric-ready)",
    3: "ERROR",
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", default=DEVICE)
    parser.add_argument("--reset", action="store_true",
                        help="perform the active profile's hardware reset")
    args = parser.parse_args()

    try:
        device_path = resolve_device(args.device)
        fd = os.open(device_path, os.O_RDWR)
    except (OSError, RuntimeError) as exc:
        print(f"Cannot open {args.device or 'auto-discovery'}: {exc}", file=sys.stderr)
        return 1

    try:
        if args.reset:
            fcntl.ioctl(fd, IOCTL_RESET)
            print("Profile reset completed.")
        raw = struct.pack("i", 0)
        result = fcntl.ioctl(fd, IOCTL_GET_STATE, raw)
        state = struct.unpack("i", result)[0]
        print(f"Driver state: {STATES.get(state, f'UNKNOWN ({state})')}")
        return 0
    except OSError as exc:
        print(f"Driver ioctl failed: {exc}", file=sys.stderr)
        return 1
    finally:
        os.close(fd)


if __name__ == "__main__":
    raise SystemExit(main())
