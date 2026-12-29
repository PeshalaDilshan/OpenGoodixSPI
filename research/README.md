# Research archive

This directory contains historical reverse-engineering scripts and evidence that are not part of the supported driver interface or release build.

## Legacy tools

The scripts in `legacy-tools/` were written during early probing. Some contain speculative command assumptions or old device/debugfs paths. The scripts that write to the sensor are intentionally disabled. Do not re-enable them or run their command sequences against a live device without reviewing the current hardware findings and obtaining profile-specific evidence.

- `analyze_log.py` and `find_firmware.py` are offline heuristics. Their output is not proof of firmware identity, a protocol implementation or hardware compatibility.
- `deep_scan.py`, `dump_chip_id.py`, `scan_addresses.py` and `scan_commands.py` are disabled because they contain unverified or obsolete hardware command paths.
- `live_monitor.py` uses an old debugfs path and is retained only as historical material.

Use `tools/diagnostics/` for the supported, bounded transport diagnostics and `tools/protocol/` for offline codec functionality.

## Vendor reference material

The `FingerPrint_driver_1.1.124.12/` directory is retained under this research folder as an unmodified third-party Windows driver reference bundle. It is not OpenGoodixSPI source and is not required to build or test this project. Its own `README.md` records the redistribution restriction and the directory is excluded from source-release archives. See the [third-party material policy](../docs/legal/THIRD_PARTY_MATERIAL.md) before publishing or distributing copies.
