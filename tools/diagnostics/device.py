#!/usr/bin/env python3
"""Resolve an OpenGoodixSPI character device without guessing between sensors."""

from __future__ import annotations

import glob
import os


LEGACY_DEVICE = "/dev/opengoodixspi"
DEVICE_PATTERN = "/dev/opengoodixspi-*"


def resolve_device(explicit: str | None = None) -> str:
    """Return an explicit path or discover the only available driver instance."""
    if explicit:
        return explicit

    if os.path.exists(LEGACY_DEVICE):
        return LEGACY_DEVICE

    candidates = sorted(path for path in glob.glob(DEVICE_PATTERN)
                        if os.path.exists(path))
    if len(candidates) == 1:
        return candidates[0]
    if not candidates:
        raise FileNotFoundError(
            "No OpenGoodixSPI device found; load the module and check /dev"
        )

    choices = ", ".join(candidates)
    raise RuntimeError(
        "Multiple OpenGoodixSPI instances found. Select one with --device: "
        + choices
    )
