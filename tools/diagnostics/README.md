# Diagnostic utilities

These utilities communicate with an already-bound OpenGoodixSPI character device. They are transport diagnostics, not enrollment, verification or biometric authentication tools.

Run from the repository root, for example:

    sudo python3 tools/diagnostics/get_state.py
    sudo python3 tools/diagnostics/read_chip_id.py

When exactly one instance exists, the scripts discover its device node. When
multiple sensors are bound, pass an explicit --device path, for example:

    sudo python3 tools/diagnostics/get_state.py --device /dev/opengoodixspi-spi0.0

Use only with hardware whose profile is explicitly supported. Treat raw frames and device logs as sensitive. Do not attach unredacted OTP, firmware or credential material to public issues.


## GXFP51A0 sensor serial

Read the serial prefix from the GXFP51A0 / GF3658 ST411 64-byte OTP block:

```sh
sudo python3 tools/diagnostics/read_sensor_serial.py
```

The command checks profile ID 0x5100 and transport state, then follows the
documented NOP / DriverState Install / EVK version / chip-ID / OTP sequence.
It verifies chip ID 0x2504 before reading the serial. It does not reset,
flash firmware, provision the sensor or open TLS. The serial is masked by default. Use
`--show-full` only when the full device-identifying value is genuinely needed:

```sh
sudo python3 tools/diagnostics/read_sensor_serial.py --show-full
```

For systems with multiple sensors, select an instance explicitly with
`--device /dev/opengoodixspi-spi0.0`. The complete OTP block is never printed
or written to a file. This command is not applicable to passive or unqualified
profiles.
