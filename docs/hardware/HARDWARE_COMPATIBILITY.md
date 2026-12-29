# Hardware compatibility guide

Goodix fingerprint modules are not interchangeable by vendor name or even by sensor-die ID. A module includes a sensor die and a host-facing controller/MCU; board wiring, reset polarity, chip-select behaviour, MCU firmware, TLS provisioning and image geometry can differ.

## OpenGoodixSPI profile matrix

| ACPI ID / family | Host interface | OpenGoodixSPI status | Important distinction |
|---|---|---|---|
| GXFP51A0 | Direct SPI + GPIO IRQ/reset | Active transport profile | ST411 firmware path; mode 0 + SPI_CS_HIGH; active-high reset. |
| GXFP5187 | Direct SPI + GPIO | Profile-only | Separate working libfprint TOD implementation and board-specific reset/PSK details. |
| GXFP3287 | Reported SPI family | Profile-only | No validated OpenGoodixSPI profile yet. |
| GXFP0000 | Unknown | Not registered | Do not bind until its ACPI resources and host interface are identified. |
| GXFP51B7 | EC/MMIO mailbox | Unsupported by this SPI driver | Host does not enumerate a conventional SPI slave for this ACPI device. |
| GDIX51C0 | SPI through a different host-facing MCU | Not registered | Shares 0x2504 / ChicagoHS sensor identity but not necessarily the MCU or firmware contract. |
| GXFP5A8B | Reported SPI | Research only | Independent bring-up is incomplete; do not infer GXFP51A0 compatibility. |

## GXFP51A0 / GF3658 ST411

These findings are based on public reverse-engineering reports and a separately maintained Linux implementation. They are the basis for the OpenGoodixSPI profile, but still require validation using this kernel module on actual hardware.

| Property | Finding |
|---|---|
| ACPI HID | GXFP51A0 |
| Sensor chip ID | 0x2504 |
| Sensor type | 12, ChicagoHS |
| Active image array | 80 columns × 64 rows |
| Reported firmware | GF_ST411SEC_APP_14115 |
| Host-facing MCU | STM32 / ST411 family on the reported target |
| SPI | Mode 0, 8 bits/word, 1 MHz in the Linux first-contact reference |
| Chip select | Linux requires SPI_CS_HIGH on the reported GXFP51A0 boards, despite ACPI active-low declaration |
| IRQ | ACPI GpioInt, active-high and level-triggered |
| Reset | ACPI GpioIo at _CRS index 1 in the documented board; active-high |
| Reset sequence | Assert HIGH for 10 ms, release LOW, then allow about 100 ms for startup |

GPIO offset 264 is a reported board mapping, not a universal constant. The driver maps reset from the ACPI resource instead of hardcoding a gpiochip offset.

**Reset correction:** an earlier OpenGoodixSPI patch described LOW for 10 ms followed by HIGH for 100 ms. That leaves an active-high reset asserted. The corrected sequence is HIGH for 10 ms followed by LOW.

**Chip-ID correction:** 0xF0 belongs to the firmware-upgrade command family. The register-read path is 0x82. Do not use 0xF0 as a diagnostic chip-ID request.

**Do not flash firmware because a read returns 0xFF.** An all-0xFF read is an idle/high-impedance or transport-state observation, not proof that the MCU is waiting for firmware. The GXFP51A0 Windows traces report that the target firmware is already installed during normal operation.

## Related implementations

- https://github.com/szlukabence/goodix-fingerprint-spi-linux — exact GXFP51A0 first-contact and protocol investigation.
- https://github.com/GodsQuantum/Huawei-Matebook-13-Linux — separate GXFP51A0 libfprint driver and hardware QA evidence.
- https://github.com/berkekbgz/libfprint-goodix-spi — GDIX51C0 end-to-end libfprint reference. Its host-facing MCU integration must not be assumed identical.
- https://github.com/Sigfrodr/libfprint-goodixtls — GXFP5187 / GXFP51A7 libfprint TOD reference, with different MCU and image dimensions.
- https://github.com/lexakimov/goodix51c0_spi-reversing — detailed GDIX51C0 protocol-reversing reference.

## GXFP51B7 distinction

GXFP51B7 uses an EC/MMIO mailbox rather than the host-facing SPI architecture targeted here. It requires a separate platform/mailbox driver and is not matched by this SPI driver.

## Support policy

An ACPI ID is enabled for active transport only after its bus mode, CS polarity, reset/IRQ wiring, host MCU, firmware version and initial protocol sequence are verified. A shared sensor chip ID or Goodix command name is insufficient evidence of module compatibility.
