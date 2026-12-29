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

The current kernel transport does not read the OTP serial. It does not guess
OTP addresses, read lengths or command sequences. Those details must be
verified for each host MCU and sensor profile before a reader is implemented.
The GXFP51A0, GXFP5187, GXFP3287 and GDIX51C0 paths must not be assumed to share
the same OTP contract merely because they are Goodix devices.

## Planned handling requirements

A future OTP serial reader belongs in the profile-aware user-space protocol
layer, not in the generic kernel transport. It must:

1. Use a verified command, address, length and response sequence for the exact
   hardware profile.
2. Validate response length and integrity before interpreting the value.
3. Avoid reading or exporting unrelated OTP regions.
4. Keep the full serial out of kernel logs, debugfs, crash reports and normal
   diagnostic output.
5. Require explicit privileged access before returning the full value.
6. Display a masked value by default; use a documented keyed hash only when a
   stable pseudonymous identifier is needed.
7. Never send serial values to telemetry or include them in public issue reports.

No synthetic hardware serial will be generated when OTP is unavailable. A failed
OTP read must be reported as unavailable, not replaced with the driver serial
or an invented value.

## User-visible inspection

After loading the module, inspect the driver identity and profile for each
bound instance:

    ls /sys/class/opengoodix/
    cat /sys/class/opengoodix/<instance>/driver_serial
    cat /sys/class/opengoodix/<instance>/driver_version
    cat /sys/class/opengoodix/<instance>/build_id
    cat /sys/class/opengoodix/<instance>/profile_name
    cat /sys/class/opengoodix/<instance>/profile_id

The hardware serial is not currently available from sysfs or the diagnostic
utilities.
