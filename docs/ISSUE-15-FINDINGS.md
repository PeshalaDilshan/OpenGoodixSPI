# GXFP51A0 findings and corrections

This document consolidates the GXFP51A0 findings used by the OpenGoodixSPI transport profile. External hardware findings are not claims that OpenGoodixSPI itself has passed a hardware test.

## Hardware identity

The documented MateBook 13 GXFP51A0 / GF3658 target is reported as:

- ACPI ID: GXFP51A0
- Sensor chip ID: 0x2504
- Sensor type: 12 (ChicagoHS)
- Active array: 80 × 64
- Firmware: GF_ST411SEC_APP_14115
- Host-facing MCU: STM32 / ST411 family

The sensor-die identity does not fully identify the module. GDIX51C0 work also reports 0x2504 / ChicagoHS, but its host-facing MCU/firmware integration may differ.

## ACPI reset GPIO

The reported GXFP51A0 ACPI resource order is:
- _CRS GPIO index 0: GpioInt
- _CRS GPIO index 1: reset GpioIo

The reset line is active-high. The working GXFP51A0 reference sequence is:
1. Drive reset HIGH for approximately 10 ms.
2. Drive reset LOW to release the MCU.
3. Allow approximately 100 ms for MCU startup.

An earlier OpenGoodixSPI patch used LOW for 10 ms followed by HIGH for 100 ms. That polarity/order was incorrect for the later-confirmed GXFP51A0 reset semantics and left the MCU held in reset. The new profile maps _CRS index 1 and applies the corrected sequence.

GPIO offset 264 is a reported board mapping, not a universal constant. The driver consumes the ACPI GPIO resource instead of hardcoding a gpiochip offset.

## SPI configuration

The reported working GXFP51A0 Linux bring-up uses:
- SPI mode 0
- 8 bits per word
- SPI_CS_HIGH
- 1 MHz in the first-contact diagnostic

SPI_CS_HIGH is a target-specific Linux observation, although the ACPI resource declares active-low chip select. Do not apply it indiscriminately to GXFP5187, GXFP3287 or other parts.

## Protocol corrections

The Goodix Milan-SPI framing has two layers.

Outer header:
~~~text
type:u8 | body_length:LE16 | sum(type, length_lo, length_hi):u8
~~~

Inner command:
~~~text
command:u8 | inner_length:LE16 | payload | checksum:u8
~~~

The inner length includes the trailing checksum byte. The usual checksum is the 0xAA complement; 0x88 is an observed no-checksum sentinel. Commands with the no-ACK low bit set use the usual checksum plus one; 0xAF is one observed example.

Important command facts:
- 0x82: sensor register read, used for chip/register identification.
- 0xA8: firmware/EVK version query.
- 0xA2: MCU/sensor soft-reset command.
- 0xF0: firmware-upgrade command family, not chip ID.

## Firmware handling

The GXFP51A0 reference reports the target firmware is already installed and normal initialization does not require automatic firmware upload. An all-0xFF SPI response does not establish that the MCU is waiting for firmware.

OpenGoodixSPI therefore:
- does not request goodix_fp.bin during probe;
- does not issue 0xF0 / 0xF1 firmware-update commands;
- does not infer bootloader state from all-zero or all-0xFF responses;
- leaves firmware extraction as separate research, not a runtime install step.

## Current kernel-module scope

The GXFP51A0 profile configures SPI, maps and releases reset, registers the IRQ and exposes a bounded framed transport. It does not yet perform complete sensor initialization, MCU configuration upload, TLS handshake, image capture or biometric matching.

The transport still needs validation on physical GXFP51A0 hardware before the project describes it as hardware-supported.

## External references

- https://github.com/szlukabence/goodix-fingerprint-spi-linux — exact GXFP51A0 first-contact and protocol investigation.
- https://github.com/GodsQuantum/Huawei-Matebook-13-Linux — separate GXFP51A0 libfprint driver and hardware QA evidence.
- https://github.com/berkekbgz/libfprint-goodix-spi — GDIX51C0 end-to-end libfprint reference; its host MCU integration must not be assumed identical.
- https://github.com/Sigfrodr/libfprint-goodixtls — GXFP5187 / GXFP51A7 libfprint TOD reference.
- https://github.com/lexakimov/goodix51c0_spi-reversing — GDIX51C0 protocol-reversing reference.
