#!/usr/bin/env python3
"""Wait for and display raw OpenGoodixSPI response-frame chunks."""

import argparse
import os
import sys

try:
    from .device import resolve_device
except ImportError:
    from device import resolve_device


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", default=None,
                        help="instance path; auto-discovery requires exactly one device")
    args = parser.parse_args()

    try:
        device_path = resolve_device(args.device)
        fd = os.open(device_path, os.O_RDONLY)
    except (OSError, RuntimeError) as exc:
        print(f"Cannot open {args.device or 'auto-discovery'}: {exc}",
              file=sys.stderr)
        return 1

    print(f"Waiting for Goodix response frames on {device_path}; IRQs are not necessarily finger-touch events.")
    try:
        while True:
            data = os.read(fd, 4096)
            if data:
                print(f"Received {len(data)} bytes: {data[:32].hex(' ')}")
    except KeyboardInterrupt:
        return 0
    except OSError as exc:
        print(f"Transport read failed: {exc}", file=sys.stderr)
        return 1
    finally:
        os.close(fd)


if __name__ == "__main__":
    raise SystemExit(main())
