#!/usr/bin/env python3
"""Wait for and display raw OpenGoodixSPI response-frame chunks."""
import os
import sys

DEV_PATH = "/dev/opengoodixspi"


def main() -> int:
    try:
        fd = os.open(DEV_PATH, os.O_RDONLY)
    except OSError as exc:
        print(f"Cannot open {DEV_PATH}: {exc}", file=sys.stderr)
        return 1

    print("Waiting for Goodix response frames; IRQs are not necessarily finger-touch events.")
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
