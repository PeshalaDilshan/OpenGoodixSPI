# GXFP51A0 external implementation — transport and protocol reassessment

**Status:** research reference; not an OpenGoodixSPI hardware qualification report.

This document records useful technical findings from the independently maintained
[GodsQuantum/Huawei-Matebook-13-Linux](https://github.com/GodsQuantum/Huawei-Matebook-13-Linux)
repository and the contributor report in
[OpenGoodixSPI issue #15](https://github.com/PeshalaDilshan/OpenGoodixSPI/issues/15#issuecomment-8193212498).

The reference is used as an engineering knowledge source. OpenGoodixSPI remains
an independent Linux kernel SPI transport implementation. No source code from
the reference driver is copied by this research update.

## Scope and hardware identity

The reference repository contains a userspace SPI/libfprint implementation for
GXFP51A0 / GF3658 Milan / ST411. Its documentation includes observations from
more than one MateBook 13 board generation. Do not merge these board reports
into one universal electrical profile.

The reference hardware documentation describes a 2021 WRTB-WXX9 board with:

- ACPI device GXFP51A0 at \\_SB.PCI0.SPI1.SPBA.
- SPI1 / CS0, mode 0, 8 bits per word, four-wire.
- GPIO48 as active-high, level-triggered IRQ/readiness.
- GPIO264 as the reset/control output.
- A 10 MHz ACPI SPI frequency on that reported board.

The reference driver README separately reports its validated SPI configuration
as mode 0 + SPI_CS_HIGH at 1 MHz. This is a meaningful difference between
reported ACPI configuration and the reference driver's stated validation
configuration. It is not evidence that every GXFP51A0 board should run at
10 MHz.

GPIO offsets 48 and 264 are board-specific Linux GPIO-chip offsets, not
portable identifiers. The OpenGoodixSPI driver must continue to resolve reset
and IRQ resources through the target's ACPI/SPI device rather than hardcoding
these offsets. A virtual Linux IRQ number must never be treated as a GPIO
offset.

## Transport findings

### SPI configuration and chip select

The reference reports mode 0, 8 bits per word and active-high chip select
(SPI_CS_HIGH) for its GXFP51A0 target. It documents both 1 MHz validation
and a 10 MHz ACPI configuration on a different board report.

OpenGoodixSPI currently configures mode 0, 8 bits per word, SPI_CS_HIGH
and 1 MHz. Keep this conservative profile unchanged until a specific target
board is identified and the higher frequency is independently qualified.

### Reset

The reference documents this reset sequence for its reported GXFP51A0 board:

1. Assert reset HIGH for approximately 10 ms.
2. Release reset LOW.
3. Allow approximately 100 ms for MCU startup.

This agrees with the current OpenGoodixSPI GXFP51A0 reset profile. GPIO264 is
only the reference board's mapping; OpenGoodixSPI should retain ACPI resource
mapping and profile-controlled polarity/timing.

### Write framing

The reference documents the same two-transaction write pattern already used
by OpenGoodixSPI:

1. Send the four-byte outer header in its own SPI transaction.
2. Wait approximately 2 ms.
3. Send the complete inner command in a separate SPI transaction.

Keep the separate chip-select boundaries. Do not combine these transfers
without new protocol and physical-controller evidence.

### Receive and IRQ behaviour

The reference's receive path waits until GPIO48 is observed HIGH, reads exactly
four header bytes, validates the header and little-endian length, and then
reads exactly the announced body length. It treats an all-FF header as a
terminal silent/high-impedance observation and does not issue a speculative
follow-up read.

OpenGoodixSPI already performs bounded exact-length header/body reads and
rejects invalid lengths before reading the body. It also attempts to drain
multiple queued frames while the IRQ line remains asserted.

A remaining implementation detail deserves explicit qualification: the kernel
driver uses irq_get_irqchip_state(..., IRQCHIP_STATE_LINE_LEVEL, ...) to
check whether the line is still asserted. Some IRQ controllers do not expose
that state. On such controllers, the current helper stops the same-thread
drain after the first frame and relies on normal IRQ delivery for subsequent
frames. The reference's userspace GPIO48 polling is not directly portable to
the kernel IRQ abstraction. Verify the target irqchip behaviour and consecutive
ACK/response delivery before changing this design.

Do not equate an ACK and its command response with two distinct physical IRQ
edges. The reference reports that both frames can be drained in one asserted
level window.

## Protocol findings for future userspace work

The reference protocol notes describe these separate concepts:

- Outer A/B framing and the outer header checksum.
- Inner command framing, little-endian length and the Goodix 0xAA-complement
  checksum, including observed exceptions.
- Generic B/0 acknowledgement handling, where the payload identifies the
  packed command being acknowledged.
- A/4 EVK-version response handling as a separate response phase.
- Distinct command ACK and command-response waits/retry boundaries.

The reference also documents a DriverState:Install preamble and
GetEvkVersion sequence observed in Windows. These are protocol-layer findings,
not instructions to add commands to kernel probe. OpenGoodixSPI must not send
speculative initialization traffic during probe.

### FDT-down response variation

The reference documents a separate GXFP51A0 report in which FDT-down command
0x32 receives a valid B/0 ACK followed by a separate checksum-valid 20-byte
FDT report whose internal tag is 0x32. Another path had expected tag 0x36.
The report records 70 of 72 second responses arriving 60–88 ms after the ACK
in that particular test set; two were missing during post-match cleanup.

This is evidence of a response-format variation worth investigating in a
future userspace protocol implementation. It is not a kernel transport change,
not a universal rule for all GXFP51A0 boards, and not sufficient reason to
accept ACK-only completion or weaken validation. Keep command ACK validation
separate from typed response validation and fail closed when required data is
missing.

## What the independent implementation establishes

The contributor's 29 December 2026 issue comment reports successful daily
fingerprint authentication using the reference libfprint-based implementation.
This is meaningful evidence that a complete Linux software path exists for at
least the contributor's target configuration.

It does not establish that OpenGoodixSPI's kernel module has been tested on
that hardware. The reference uses a userspace transport and has its own
libfprint, TLS, image and matching layers. OpenGoodixSPI's kernel module
currently provides SPI transport, reset/IRQ handling, framing and a privileged
character-device interface only.

The reference's image geometry, TLS setup, configuration, FDT state machine,
capture flow and matcher are higher-layer information. They should inform
future userspace research, not be pulled into the kernel module.

## Privacy and provenance

The issue contributor explicitly withdrew the offer to share captures because
they contain biometric data. Do not request, reproduce, commit or redistribute
raw fingerprint captures, templates, private journals, per-unit OTP values,
serial numbers, TLS-PSK/PMK material or provisioning secrets.

Use public source and sanitized metadata-only observations. The external
repository's driver subtree has its own LGPL-2.1-or-later provenance and
attribution requirements. This research note records behaviour and does not
copy that implementation's source.

## References

- [OpenGoodixSPI issue #15 — contributor report](https://github.com/PeshalaDilshan/OpenGoodixSPI/issues/15#issuecomment-8193212498)
- [GodsQuantum/Huawei-Matebook-13-Linux](https://github.com/GodsQuantum/Huawei-Matebook-13-Linux)
- [Reference hardware findings](https://github.com/GodsQuantum/Huawei-Matebook-13-Linux/blob/main/fingerprint/docs/hardware.md)
- [Reference protocol evidence](https://github.com/GodsQuantum/Huawei-Matebook-13-Linux/blob/main/fingerprint/docs/protocol.md)
- [Reference transport implementation](https://github.com/GodsQuantum/Huawei-Matebook-13-Linux/blob/main/fingerprint/driver/goodix51a0/gx51_transport.c)
- [Reference driver and validation notes](https://github.com/GodsQuantum/Huawei-Matebook-13-Linux/blob/main/fingerprint/driver/goodix51a0/README.md)
- [Reference provenance](https://github.com/GodsQuantum/Huawei-Matebook-13-Linux/blob/main/fingerprint/PROVENANCE.md)
