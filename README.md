# OpenGoodixSPI

![Linux kernel module](https://img.shields.io/badge/Linux-kernel%20module-blue)
![License](https://img.shields.io/badge/license-GPL--2.0--only-green)
[![CI](https://github.com/PeshalaDilshan/OpenGoodixSPI/actions/workflows/ci.yml/badge.svg)](https://github.com/PeshalaDilshan/OpenGoodixSPI/actions/workflows/ci.yml)

OpenGoodixSPI is an experimental, profile-driven Linux SPI transport driver for
Goodix fingerprint modules. It provides ACPI profile matching, profile-specific
SPI configuration, reset GPIO handling, IRQ-driven frame reception, packet
validation and a bounded character-device interface.

> **Project status:** this is a transport driver, not a complete fingerprint
> authentication stack. Sensor initialization, calibration, TLS session
> establishment, image acquisition/decoding, matching, enrollment, verification,
> libfprint integration and desktop authentication are not complete. A profile
> being present in the table does not mean that its hardware has passed
> qualification.

## Current hardware profiles

| ACPI ID | Profile status | Notes |
|---|---|---|
| GXFP51A0 | Active transport profile | GF3658 / ST411 path. Kernel-module and physical-board validation are still required before describing a target system as supported. |
| GXFP5187 | Passive, unqualified | Discovery only when explicitly opted in. Does not configure SPI, acquire GPIOs, request IRQs or exchange frames. |
| GXFP3287 | Passive, unqualified | Discovery only when explicitly opted in. Does not configure SPI, acquire GPIOs, request IRQs or exchange frames. |

GXFP0000 is not registered. GXFP51B7 uses a different EC/MMIO mailbox architecture.
GDIX51C0 and GXFP5A8B require independent bring-up and must not inherit the
GXFP51A0 settings. See the [hardware compatibility matrix](docs/hardware/HARDWARE_COMPATIBILITY.md)
and [profile qualification process](docs/hardware/PROFILE_QUALIFICATION.md).

## Transport features

- Per-device profile data: ACPI ID, internal profile ID, SPI configuration,
  reset resource index/polarity and reset timing.
- One shared Linux device class with unique character-device and debugfs names
  for multiple SPI instances.
- Profile-aware reset handling using GPIO descriptor logical polarity.
- Threaded IRQ reception, bounded 16-frame queue, backpressure and partial reads.
- Outer-frame length/header validation and inner Goodix checksum validation.
- Nonblocking reads, poll, reset recovery and open-file lifetime handling.
- Firmware-update and production/provisioning command groups blocked in the
  generic raw-write path.
- No speculative command or firmware upload during probe.
- Explicit GXFP51A0-only OTP serial diagnostic with profile gating, masked output and kernel-log redaction.

## Driver identity

OpenGoodixSPI uses three separate software identifiers:

| Field | Current value | Meaning |
|---|---|---|
| Driver serial | OGS-000001 | Stable project/driver-line identifier. It is not a sensor serial. |
| Driver version | 0.3.1 | Software release version. |
| Release ID | OGS-0.3.1 | Human-readable release label. |
| Build ID | 12-character Git commit | Traceable source revision embedded at build time; source archives report source-archive. |

The serial, version, build ID and selected profile are exposed in the per-device
sysfs directory under /sys/class/opengoodix/. The kernel module also exposes
its metadata through modinfo.

The sensor's hardware serial is a different value stored in device OTP. This
transport revision does not read or expose it. See the
[device identity and serial policy](docs/hardware/DEVICE_IDENTITY_AND_SERIALS.md). OTP access will be added only
after the exact profile-specific read procedure and offsets are verified. A
future reader must keep the full value out of kernel logs, debugfs and public
diagnostic output.

## Repository layout

    .
    ├── .github/                 # CI, issue forms and pull-request template
    ├── driver/                  # Linux kernel module and DKMS packaging
    ├── docs/
    │   ├── architecture/        # Kernel boundary and character-device ABI
    │   ├── development/         # Roadmap and engineering process
    │   └── hardware/            # Compatibility and reverse-engineering findings
    ├── research/              # Archived reverse-engineering tools and notes
    ├── tests/
    │   └── protocol/            # Offline protocol unit tests
    └── tools/
        ├── diagnostics/         # Hardware-facing diagnostic commands
        └── protocol/            # Offline packet codec and validators

Start at [the documentation index](docs/README.md). See [CHANGELOG.md](CHANGELOG.md) for changes, [CITATION.cff](CITATION.cff) for citation metadata, [tools/README.md](tools/README.md) for developer utilities, [research/](research/README.md) for archived investigations and [the third-party material policy](docs/legal/THIRD_PARTY_MATERIAL.md) for distribution restrictions.

## Build

Requirements: GCC, Make and headers matching the target kernel.

Build the kernel module:

    make modules

Build against an explicit kernel-header tree:

    make -C driver KERNEL_DIR=/usr/src/linux-headers-$(uname -r) modules

The build embeds the current Git commit as a build ID when the source tree has
Git metadata. DKMS source archives without Git metadata use source-archive.

## Source release archive

From a clean checkout with an existing version tag, create an allowlisted source archive and SHA-256 file:

    make release-archive TAG=v0.3.1

The release script excludes the research archive and third-party Windows driver bundle. See the [release checklist](docs/development/RELEASE_PROCESS.md).

## Offline checks

These checks do not access physical hardware:

    make check

- make lint-python compile-checks the protocol tooling and tests.
- make test runs offline packet codec tests.
- make modules builds the out-of-tree kernel module.

## Load and inspect

Review the ACPI binding and ensure another driver does not own the SPI device
before loading:

    sudo insmod driver/opengoodixspi.ko
    ls -l /dev/opengoodixspi-*
    ls /sys/class/opengoodix/

Use the instance-specific device node when running a diagnostic command. The
node name is based on the Linux SPI device name, for example
/dev/opengoodixspi-spi0.0.

A state of TRANSPORT_READY means only that the host-side transport was
registered. It does not mean that sensor initialization or biometric
authentication is ready.

## Character-device ABI

Each active instance exposes one privileged character device.

**Write:** one complete inner Goodix command packet:

    command:u8 | inner_length:LE16 | payload | checksum:u8

The inner length includes the checksum byte. Supported framing includes the
0xAA complement, the observed 0x88 no-checksum marker and checksum-plus-one for
no-ACK commands. The kernel adds the outer 0xA0 header and sends header and body
as separate SPI messages with the observed 2 ms gap.

**Read:** a complete outer response frame returned as a byte stream:

    outer_type:u8 | body_length:LE16 | header_checksum:u8 | body[body_length]

Reads may be partial. Continue until 4 + body_length bytes have been consumed.
poll() reports queued response frames; O_NONBLOCK returns EAGAIN when no
frame is ready. Outer 0xB0 contains TLS records; outbound TLS-record transmission
and TLS session setup are deferred.

GOODIX_IOC_RESET applies the selected profile's hardware reset sequence and
clears queued frames. It does not send a soft-reset command or flash firmware.
GOODIX_IOC_GET_STATE reports transport/profile state only.

The device node is a privileged raw hardware interface. Do not grant it to
untrusted local users.

## Safety boundaries

- No automatic firmware request or firmware update is performed.
- The generic write path rejects production/provisioning (0xE*) and
  firmware-update (0xF*) command groups.
- A response frame is not necessarily a fingerprint image, and an IRQ is not
  necessarily a finger-touch event.
- Do not publish OTP contents, full hardware serials, TLS keys, provisioning
  material or unredacted biometric payloads.

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md) and
[SUPPORT.md](SUPPORT.md) before submitting a patch. New ACPI IDs require their
own evidence-backed profile and a sanitized hardware test report.
