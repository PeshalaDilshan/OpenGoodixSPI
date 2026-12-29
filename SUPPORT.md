# Support policy

OpenGoodixSPI is an experimental Linux kernel transport driver. Support is profile-specific; the presence of an ACPI ID in the registry does not by itself mean that the hardware is supported.

## Current scope

- GXFP51A0: active transport profile; kernel-module and physical-hardware validation remain required for each target system.
- GXFP5187 and GXFP3287: passive profile definitions only; not enabled for normal binding and not supported for data transfer.
- Other Goodix families: unsupported unless explicitly listed as active in the hardware compatibility guide.

## Before opening an issue

Include the laptop or board model, ACPI ID, kernel version, distribution, controller/firmware context, exact command sequence and sanitized kernel logs. Never include full OTP serials, provisioning secrets, TLS keys or unredacted fingerprint images.

Use the hardware-profile issue template when proposing a new device family.
