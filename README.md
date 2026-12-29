# OpenGoodixSPI

OpenGoodixSPI is an experimental Linux kernel transport driver for Goodix SPI fingerprint modules. The kernel component owns ACPI profile selection, SPI configuration, reset GPIO, IRQ reception, packet validation and bounded buffering. Model-specific initialization, TLS and biometric processing are intended for a user-space protocol backend and libfprint.

**This revision is a stable transport baseline, not a complete fingerprint-authentication driver.** TLS session setup, complete sensor initialization, calibration, image capture, matching, enrollment and verification are not implemented here.

## Current implementation

The profile registry currently contains GXFP51A0 (active transport), GXFP5187 (passive/unqualified) and GXFP3287 (passive/unqualified). Passive profiles are not bound by default; set `enable_profile_only=1` only when intentionally testing profile discovery. A passive profile does not configure SPI, acquire reset GPIO, request IRQs or exchange packets.

The first active profile is GXFP51A0 / GF3658 ST411:

- Mode 0, 8 bits per word, SPI_CS_HIGH, initially qualified at 1 MHz.
- Reset acquired from ACPI _CRS index 1, not a hardcoded GPIO offset.
- Active-high reset: HIGH for 10 ms, release LOW, then 100 ms startup delay.
- Outer packet framing, observed 2 ms header/body separation and inner checksum validation.
- Threaded IRQ reception, bounded 16-frame queue, asserted-level draining and backpressure.
- Partial reads, poll, nonblocking reads, bounded transfers and device-removal lifetime handling.
- No automatic firmware request, speculative command during probe or bootloader inference from 0xFF.
- Generic raw writes reject production/provisioning (0xE*) and firmware-update (0xF*) command groups.

## Hardware profile status

| ACPI ID / family | Status | Notes |
|---|---|---|
| GXFP51A0 | Active transport profile | ST411 / ChicagoHS path; physical validation of this kernel module remains required. |
| GXFP5187 | Registered passive profile | Opt-in only; no validated transport settings yet. |
| GXFP3287 | Registered passive profile | Opt-in only; no validated transport settings yet. |
| GXFP0000 | Not registered | Add only after identifying its hardware resources and protocol. |
| GXFP51B7 | Unsupported by this SPI driver | EC/MMIO mailbox architecture, not a host-facing SPI slave. |
| GDIX51C0 | Not registered | Different host-facing MCU integration despite shared 0x2504 / ChicagoHS sensor identity. |
| GXFP5A8B | Research only | Independent bring-up is incomplete. |

See HARDWARE_COMPATIBILITY.md for the device distinctions and docs/ROADMAP.md for the development plan.

## Build

Requirements: kernel headers for the target kernel, GCC and Make.

~~~sh
make
~~~

To build against a specific kernel-header tree:

~~~sh
make KERNEL_DIR=/usr/src/linux-headers-$(uname -r)
~~~

Load only after reviewing the device binding and ensuring another driver does not own the SPI device:

~~~sh
sudo insmod driver/opengoodixspi.ko
sudo python3 tools/get_state.py
~~~

TRANSPORT_READY means only that the host-side transport has been registered. It does not mean the fingerprint sensor completed initialization or can authenticate.

## Character-device ABI

The active profile exposes /dev/opengoodixspi.

**Write:** one complete inner Goodix command packet:

~~~text
command:u8 | inner_length:LE16 | payload | checksum:u8
~~~

The inner length includes the checksum byte. Supported framing includes the 0xAA complement, the observed 0x88 no-checksum marker and checksum-plus-one for no-ACK commands. The kernel adds the outer 0xA0 header and sends header and body as separate SPI messages with the observed 2 ms gap.

**Read:** a complete outer response frame returned as a byte stream:

~~~text
outer_type:u8 | body_length:LE16 | header_checksum:u8 | body[body_length]
~~~

Reads may be partial. Continue until 4 + body_length bytes have been consumed. poll() reports queued response frames; O_NONBLOCK returns EAGAIN when no frame is ready.

Outer 0xA0 contains Goodix command packets. Outer 0xB0 contains TLS records; the inner Goodix checksum is not applied to them. Outbound TLS-record transmission and TLS session setup are deferred.

GOODIX_IOC_RESET applies the profile GPIO reset and clears queued frames. It does not send a soft-reset command or flash firmware. GET_STATE reports transport/profile state only.

The device node is a privileged raw hardware interface. Do not grant it to untrusted local users.

Malformed/failed IRQ frames pause further IRQ reads and move the transport to ERROR to avoid a level-triggered interrupt storm. Use the reset ioctl to return to a known reset boundary and retry.

## Protocol tools and tests

The offline codec in tools/milan_protocol.py constructs and validates the packet formats without accessing hardware.

~~~sh
make test
~~~

The narrow GXFP51A0 diagnostic tools can query the firmware version and 0x82 chip-register path, inspect transport state, reset the profile or read a response frame. An IRQ frame is not necessarily a finger-touch event, and a response frame is not necessarily a fingerprint image.

## Not implemented in this revision

- Complete model-specific initialization and calibration.
- Vendor MCU configuration upload or patching.
- TLS-PSK acquisition, handshake, record transmission and session recovery.
- Image capture, image decoding and sensor-specific preprocessing.
- ChicagoHS or other native matcher integration.
- libfprint TOD, fprintd, PAM and desktop integration.
- Suspend/resume, cold-boot and multi-board hardware certification.

Firmware-update commands are excluded from automatic probe and from the generic transport write path. 0xF0 is a firmware-upgrade command, not a chip-ID query. The driver does not request goodix_fp.bin from /lib/firmware.

## Contributing

New ACPI IDs require their own evidence-backed profile: bus mode and CS polarity, speed, reset/IRQ wiring, MCU and firmware identity, packet framing, command sequencing and a hardware test report. Do not copy the GXFP51A0 profile to another Goodix module based only on the vendor name or sensor die ID.
