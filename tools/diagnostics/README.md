# Diagnostic utilities

These utilities communicate with an already-bound OpenGoodixSPI character device. They are transport diagnostics, not enrollment, verification or biometric authentication tools.

Run from the repository root, for example:

    sudo python3 tools/diagnostics/get_state.py
    sudo python3 tools/diagnostics/read_chip_id.py

When exactly one instance exists, the scripts discover its device node. When
multiple sensors are bound, pass an explicit --device path, for example:

    sudo python3 tools/diagnostics/get_state.py --device /dev/opengoodixspi-spi0.0

Use only with hardware whose profile is explicitly supported. Treat raw frames and device logs as sensitive. Do not attach unredacted OTP, firmware or credential material to public issues.
