<p align="center">
  <img src="docs/assets/banner.svg" alt="OpenGoodixSPI — profile-driven Linux SPI transport for Goodix fingerprint modules" width="980">
</p>

<p align="center">
  <a href="https://github.com/PeshalaDilshan/OpenGoodixSPI/actions/workflows/ci.yml"><img src="https://github.com/PeshalaDilshan/OpenGoodixSPI/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  <img src="https://img.shields.io/badge/version-0.3.1--dev-orange" alt="Development version 0.3.1">
  <img src="https://img.shields.io/badge/license-GPL--2.0--only-blue" alt="GPL-2.0-only">
  <img src="https://img.shields.io/badge/platform-Linux-lightgrey" alt="Linux">
  <a href="https://github.com/PeshalaDilshan/OpenGoodixSPI/stargazers"><img src="https://img.shields.io/github/stars/PeshalaDilshan/OpenGoodixSPI?style=flat&label=stars" alt="GitHub stars"></a>
  <a href="https://github.com/PeshalaDilshan/OpenGoodixSPI/network/members"><img src="https://img.shields.io/github/forks/PeshalaDilshan/OpenGoodixSPI?style=flat&label=forks" alt="GitHub forks"></a>
</p>

<p align="center">
  <a href="#overview">Overview</a> ·
  <a href="#hardware-profiles">Hardware profiles</a> ·
  <a href="#build-and-test">Build and test</a> ·
  <a href="#diagnostics">Diagnostics</a> ·
  <a href="docs/README.md">Documentation</a> ·
  <a href="CONTRIBUTING.md">Contributing</a>
</p>

<p align="center">
  <img src="docs/assets/project-status.svg" alt="OpenGoodixSPI project and hardware profile status" width="980">
</p>

## Overview

OpenGoodixSPI is an experimental, profile-driven Linux kernel SPI transport
driver for Goodix fingerprint modules that are not yet supported by the
mainline Linux fingerprint stack.

The project focuses on the hardware-facing layer:

- ACPI device matching and per-hardware profile configuration.
- SPI framing, chip-select behaviour and reset GPIO management.
- Threaded IRQ reception with bounded buffering and backpressure.
- Multi-device character-device instances and transport state reporting.
- Validated frame parsing, with protocol tooling kept outside the kernel.

**This is not a complete fingerprint driver or authentication stack.** TLS
session setup, sensor calibration, image acquisition/decoding, enrollment,
matching, libfprint integration and desktop authentication are separate work
and are not currently provided by this kernel module.

## Hardware profiles

Profiles are deliberately independent. A shared Goodix vendor name or sensor
chip ID does not prove that two modules use the same host MCU, firmware,
electrical configuration or protocol sequence.

| ACPI ID | OpenGoodixSPI status | Notes |
|---|---|---|
| GXFP51A0 | **Transport enabled** | GF3658 / ST411 profile. Active SPI transport configuration; end-to-end hardware qualification with this driver is still pending. |
| GXFP5187 | Passive / unqualified | Optional profile-only discovery. Does not configure SPI, acquire GPIOs, request IRQs or exchange frames. |
| GXFP3287 | Passive / unqualified | Optional profile-only discovery. Does not configure SPI, acquire GPIOs, request IRQs or exchange frames. |
| GXFP0000 | Not registered | No verified hardware resource definition. |
| GXFP51B7 | Unsupported | Uses an EC/MMIO mailbox architecture, not this SPI transport. |
| GDIX51C0 | Not registered | Different host-facing MCU integration; requires its own profile. |
| GXFP5A8B | Research only | Independent bring-up and qualification are incomplete. |

See the [hardware compatibility matrix](docs/hardware/HARDWARE_COMPATIBILITY.md)
and the [profile qualification checklist](docs/hardware/PROFILE_QUALIFICATION.md).

## Driver capabilities

| Area | Current implementation |
|---|---|
| Profile registry | Table-driven ACPI profile matching |
| Multiple devices | Unique character-device and debugfs instances sharing one Linux device class |
| SPI transport | Profile-specific SPI mode, chip-select polarity, speed and framed transfers |
| Reset | ACPI GPIO resource mapping with profile-controlled polarity and timing |
| IRQ handling | Threaded IRQ reception, bounded 16-frame queue and backpressure |
| Frame validation | Outer header/length checks and inner Goodix checksum validation |
| Userspace interface | Character-device read/write, poll(), ioctls and partial reads |
| Safety controls | Blocks generic production/provisioning and firmware-update command groups |
| Serial identity | Driver metadata plus a profile-gated GXFP51A0 sensor OTP diagnostic |

The module does not automatically upload firmware or send speculative
initialization commands during probe.

## Identity and serial numbers

OpenGoodixSPI keeps the driver identity separate from the physical sensor
identity.

| Identifier | Value | Purpose |
|---|---|---|
| Driver serial | OGS-000001 | Stable identifier for the OpenGoodixSPI driver line |
| Driver version | 0.3.1 | Software version; currently unreleased |
| Release ID | OGS-0.3.1 | Human-readable release identifier |
| Build ID | Git revision | Identifies the source revision used to build the module |

Driver metadata is available through modinfo and the per-device sysfs
directory under /sys/class/opengoodix/.

The **sensor hardware serial** is stored in OTP and is different from
OGS-000001. A dedicated user-space diagnostic reads the documented serial
prefix on the GXFP51A0 / ST411 profile only. It checks the selected profile and
sensor chip ID, masks the serial by default, and never writes the complete OTP
block to disk. The kernel redacts 0xA6 OTP response payloads from debugfs.

Read the [device identity and serial policy](docs/hardware/DEVICE_IDENTITY_AND_SERIALS.md)
before using the full-serial option or sharing diagnostics.

## Build and test

### Requirements

- Linux development environment.
- GCC and GNU Make.
- Kernel headers matching the kernel you intend to build for.
- Python 3.10 or newer for offline protocol tools and tests.

### Build the kernel module

From the repository root:

~~~sh
make modules
~~~

To specify a kernel-header tree explicitly:

~~~sh
make -C driver KERNEL_DIR="/lib/modules/$(uname -r)/build" modules
~~~

### Run offline checks

~~~sh
make check
~~~

This runs the Python compile check and offline test suite. It does not access
the fingerprint sensor.

| CI job | Coverage |
|---|---|
| Python offline checks | Python 3.10, 3.11, 3.12 and 3.13 |
| Kernel module build | Ubuntu runner kernel headers, warnings enabled with W=1 |
| Release script | Bash syntax validation |

A passing build is not proof of physical sensor operation. The kernel module
must still be tested on each target board and ACPI profile.

### Load and inspect

Review the ACPI binding and make sure another driver does not already own the
SPI device before loading the module:

~~~sh
sudo insmod driver/opengoodixspi.ko
ls -l /dev/opengoodixspi-*
ls /sys/class/opengoodix/
~~~

Or use make load to build and load the module. Loading the active GXFP51A0
profile applies its configured hardware reset sequence.

Each bound device receives its own character-device node, named from the
Linux SPI device instance, for example:

~~~text
/dev/opengoodixspi-spi0.0
~~~

TRANSPORT_READY means the host-side transport is registered. It does not
mean the sensor has completed protocol initialization or is ready for
biometric authentication.

## Diagnostics

Run tools from the repository root. When exactly one device is present, the
diagnostics can discover it automatically. When multiple devices are bound,
select one with --device.

Check transport state:

~~~sh
sudo python3 tools/diagnostics/get_state.py
~~~

Read the documented firmware version and chip-ID register:

~~~sh
sudo python3 tools/diagnostics/read_chip_id.py
~~~

Read the GXFP51A0 sensor serial (masked by default):

~~~sh
sudo python3 tools/diagnostics/read_sensor_serial.py
~~~

The sensor-serial utility checks the profile and transport state, follows the
documented GXFP51A0 host command sequence, and verifies chip ID 0x2504
before requesting OTP. Displaying the full device-identifying serial requires
the explicit root-only --show-full option.

These utilities are low-level hardware diagnostics, not fingerprint enrollment
or verification applications. The character device is a privileged raw
hardware interface; do not grant access to untrusted local users.

## Architecture

The project keeps hardware transport separate from model-specific protocol
work:

~~~text
ACPI hardware profile
        |
        v
Linux SPI controller + reset GPIO + IRQ
        |
        v
OpenGoodixSPI kernel transport
        |
        v
Profile-specific userspace protocol layer
        |
        +--> TLS/session handling
        +--> sensor initialization and calibration
        +--> image acquisition and decoding
        |
        v
libfprint / fprintd integration (future work)
~~~

The kernel module owns SPI transport, reset and IRQ resources, framing,
buffering, locking and device lifetime. Model-specific initialization,
credentials, TLS and biometric policy belong in userspace.

## Repository layout

~~~text
.
├── .github/                 # CI, issue templates and review workflow
├── driver/                  # Linux kernel module and DKMS packaging
├── docs/
│   ├── architecture/        # Kernel boundary and character-device ABI
│   ├── assets/              # README banner and status dashboard
│   ├── development/         # Roadmap and release process
│   ├── hardware/            # Profiles and reverse-engineering findings
│   └── legal/               # Third-party material policy
├── research/                # Archived tools and vendor reference material
├── scripts/                 # Release packaging
├── tests/                   # Offline protocol and tooling tests
└── tools/
    ├── diagnostics/         # Hardware-facing utilities
    └── protocol/            # Offline packet codec and validators
~~~

## Documentation

- [Documentation index](docs/README.md)
- [Driver architecture and character-device ABI](docs/architecture/DRIVER_ARCHITECTURE.md)
- [Hardware compatibility](docs/hardware/HARDWARE_COMPATIBILITY.md)
- [GXFP51A0 research findings](docs/hardware/GXFP51A0_FINDINGS.md)
- [GXFP51A0 external transport and protocol reference](docs/hardware/GXFP51A0_EXTERNAL_REFERENCE.md)
- [Device identity and serial policy](docs/hardware/DEVICE_IDENTITY_AND_SERIALS.md)
- [Development roadmap](docs/development/ROADMAP.md)
- [Release process](docs/development/RELEASE_PROCESS.md)
- [Third-party material policy](docs/legal/THIRD_PARTY_MATERIAL.md)

## Contributing and security

Contributions are welcome. New hardware profiles must include their own
evidence for ACPI resources, SPI configuration, reset/IRQ behaviour and
protocol framing. Do not copy electrical settings from another Goodix family
without validating the complete host-facing module.

Please read [CONTRIBUTING.md](CONTRIBUTING.md),
[SECURITY.md](SECURITY.md), [SUPPORT.md](SUPPORT.md) and
[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) before opening a pull request or
reporting a vulnerability.

Never publish full OTP serials, firmware secrets, TLS keys, provisioning
material or unredacted fingerprint data.

---

<p align="center">
  <sub>OpenGoodixSPI · experimental Linux SPI transport · GPL-2.0-only</sub>
</p>
