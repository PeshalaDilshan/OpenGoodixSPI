# Developer tools

- `protocol/` contains the offline Goodix packet codec and validators. It does not access hardware.
- `diagnostics/` contains the supported character-device tools. They resolve the only available `/dev/opengoodixspi-*` instance automatically; when multiple instances are present, use `--device` to select one explicitly.

Example commands from the repository root:

    sudo python3 tools/diagnostics/get_state.py
    sudo python3 tools/diagnostics/read_chip_id.py --device /dev/opengoodixspi-spi0.0

Do not use raw diagnostic write access from untrusted users. Read each command's help and confirm that it is appropriate for the selected hardware profile before running it. The diagnostics are not fingerprint enrollment or authentication utilities.