# Contributing to OpenGoodixSPI

Thank you for helping improve OpenGoodixSPI. The project is an experimental,
profile-driven Linux SPI transport driver. Contributions must keep hardware
assumptions explicit and preserve safe defaults.

## Project boundaries

The kernel module owns SPI transport, ACPI profile selection, reset GPIO,
interrupt reception, packet validation, bounded buffering and device
lifecycle. Model-specific initialization, OTP parsing, TLS, image processing
and biometric matching belong in separate user-space components.

Do not describe a sensor as supported merely because its ACPI ID is registered.
GXFP5187 and GXFP3287 are passive profile entries until their hardware has
been independently qualified.

## Development setup

Requirements:

- Linux with development packages for the target kernel
- GCC, Make and the matching kernel headers
- Python 3.10 or newer for offline protocol tooling

Run the offline checks:

    make check

Build the kernel module:

    make modules

Build against a specific kernel-header tree:

    make -C driver KERNEL_DIR=/path/to/kernel/headers modules

## Engineering expectations

- Follow Linux kernel C coding style and use the kernel APIs available in the
  project's documented kernel range.
- Keep transport code independent from model-specific protocol orchestration.
- Add or update offline tests for protocol codec changes.
- Validate lengths, checksums, timeouts and error paths before using packet data.
- Keep allocations, queues and transfers bounded.
- Never add speculative probe commands, automatic firmware updates or
  provisioning operations.
- Do not log OTP serial values, provisioning data, TLS keys or biometric images.
- Make profile-specific electrical and protocol settings explicit.
- Keep documentation and the hardware compatibility matrix in sync.

## Hardware profile contributions

A new profile proposal must include evidence for:

- ACPI identifiers and host-facing interface
- SPI mode, clock and chip-select polarity
- IRQ resource and trigger behaviour
- Reset GPIO mapping, polarity and timing
- Host MCU, firmware family and sensor identity
- Initial command/response sequence and packet format
- A sanitized test report from the actual target board

Do not copy a working profile from a different Goodix family based only on the
vendor name or shared sensor-die identifier. Passive profiles must remain
non-operational until the evidence is complete.

## Pull requests

Use the pull-request template. Keep changes focused and provide exact commands
and results. Separate externally reported findings from tests performed with
this driver. Kernel build success, offline test success and physical hardware
validation are distinct gates and must be reported separately.

## Issue reports

Use the appropriate issue template. Include the ACPI ID, laptop or board model,
distribution, kernel version, reproduction steps and sanitized logs. Never
publish full OTP serials, firmware secrets, TLS-PSK material or unredacted
fingerprint data.
