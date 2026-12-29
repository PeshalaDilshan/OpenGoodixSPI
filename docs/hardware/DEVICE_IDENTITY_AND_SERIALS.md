# Device identity and serial-number policy

OpenGoodixSPI keeps software identity separate from physical sensor identity.
The values are not interchangeable.

## Driver identity

| Identifier | Value | Scope |
|---|---|---|
| Driver serial | OGS-000001 | Stable identifier for the OpenGoodixSPI driver line |
| Driver version | 0.3.1 | Software release version |
| Release ID | OGS-0.3.1 | Human-readable release identifier |
| Build ID | 12-character Git commit | Exact source revision used for the build |

The driver serial is intentionally stable across releases. It identifies this
driver project; it is not intended to uniquely identify an installed copy.
The build ID distinguishes source revisions. A build made from a source archive
without Git metadata reports source-archive.

The module metadata is visible with modinfo. Per-device sysfs metadata is
published below /sys/class/opengoodix/<instance>/:

- driver_serial
- driver_version
- build_id
- profile_name
- profile_id

The selected profile and its profile ID identify the driver's interpretation
of the host-facing module, not the unique physical sensor.

## Sensor hardware serial

The sensor serial is a per-device value stored in OTP on the sensor/module.
It is distinct from the driver serial, driver version, build ID and Linux SPI
device name.

### GXFP51A0 / GF3658 ST411

A GXFP51A0-specific user-space reader is implemented at
`tools/diagnostics/read_sensor_serial.py`. It follows the documented non-destructive host sequence: NOP, DriverState
Install (`0x96`), NOP, EVK version query (`0xA8`), chip-ID query (`0x82`) and
OTP read (`0xA6 03 00 00 00 01`). It checks the expected sensor chip ID `0x2504`,
waits for the ACK and response frames, validates the outer and inner frame
checksums, and requires a 64-byte OTP payload. It does not reset the device,
update firmware, write provisioning data or start a TLS session.

The GXFP51A0 protocol reference describes the initial OTP field as an ASCII
sensor serial, terminated by NUL in the observed response. The reader extracts
only that prefix. It does not write the OTP block to disk or print the raw
payload. The serial is masked by default; displaying the full value requires
the explicit `--show-full` option.

The reader refuses to send the command unless the selected sysfs profile ID
is `0x5100` and the transport state is `TRANSPORT_READY`. When multiple
sensors are bound, the user must select the device node with `--device`.
The kernel suppresses the contents of `0xA6` response frames from debugfs
logging, even when the debug parameter is enabled.

Protocol evidence:
- [GXFP51A0 protocol reference — OTP command and response](https://github.com/szlukabence/goodix-fingerprint-spi-linux/blob/main/docs/PROTOCOL.md)
- [GXFP51A0 reference command sequence](https://github.com/szlukabence/goodix-fingerprint-spi-linux/blob/main/tools/framing.py)

This implementation is specific to the GXFP51A0 / ST411 profile. It is not
enabled for GXFP5187, GXFP3287, GDIX51C0 or other Goodix families. Their OTP
layouts, MCU interfaces and command sequences must be separately verified.

## Handling requirements

1. Validate response length and integrity before interpreting the serial.
2. Avoid reading or exporting unrelated OTP regions.
3. Keep the full serial out of kernel logs, debugfs, crash reports and normal
   diagnostic output.
4. Require explicit privileged access before displaying the full value.
5. Display a masked value by default.
6. Never send serial values to telemetry or include them in public issue reports.
7. Do not generate a synthetic hardware serial when OTP is unavailable. A
   failed OTP read must be reported as unavailable, not replaced with the
   driver serial or an invented value.

## User-visible inspection

After loading the module, inspect the driver identity and profile for each
bound instance:

    ls /sys/class/opengoodix/
    cat /sys/class/opengoodix/<instance>/driver_serial
    cat /sys/class/opengoodix/<instance>/driver_version
    cat /sys/class/opengoodix/<instance>/build_id
    cat /sys/class/opengoodix/<instance>/profile_name
    cat /sys/class/opengoodix/<instance>/profile_id

Read the masked GXFP51A0 sensor serial with:

    sudo python3 tools/diagnostics/read_sensor_serial.py

Use `--show-full` only when the full device-identifying value is required.
The raw 64-byte OTP block is not emitted by the utility.
