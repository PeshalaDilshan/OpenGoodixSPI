# Hardware profile qualification

An ACPI match entry is not a support claim. A profile can be enabled for
transport only after its host interface and electrical/protocol behaviour have
been qualified independently.

## Required evidence

| Area | Evidence required |
|---|---|
| Identification | ACPI ID, board model/revision, host-facing controller/MCU and firmware family |
| Bus | SPI controller, mode, bits per word, frequency range and chip-select polarity |
| Reset | ACPI resource index, GPIO polarity, assertion time and startup delay |
| IRQ | ACPI resource, edge/level semantics, active polarity and acknowledgement behaviour |
| Framing | Outer header format, length range, header checksum and message/TLS type |
| Protocol | Inner command format, checksum exceptions, ACK behaviour and safe read-only query vectors |
| Recovery | Timeouts, reset boundary, retry rules and behaviour after partial transfers |
| Identity | Sensor chip identity and firmware identifier; OTP serial is handled separately and privately |
| Validation | Build result plus sanitized test report from the actual target board |

## Profile lifecycle

1. **Research:** collect public references and identify the complete host-facing
   module, not just the sensor die.
2. **Passive registration:** add an ACPI profile with transport disabled and no
   electrical settings copied from another family.
3. **Discovery:** verify ACPI resource parsing without changing SPI settings,
   acquiring reset GPIO, requesting an IRQ or exchanging packets.
4. **Electrical qualification:** independently verify SPI, reset and IRQ
   behaviour with conservative limits.
5. **Protocol qualification:** use only documented, non-destructive commands;
   add offline vectors for packet construction and validation.
6. **Active enablement:** activate transport only after the preceding evidence
   is reviewed and a board-specific test report is recorded.
7. **Release qualification:** test repeated probe/remove, error recovery,
   nonblocking reads, multiple instances and the supported kernel-header range.

## Required test report

Record the source commit, module version/build ID, kernel version, board model,
ACPI ID, SPI controller, reset/IRQ observations, commands executed, expected
and actual responses, and pass/fail results.

Never publish full OTP serials, TLS-PSK material, provisioning keys, firmware
secrets or unredacted fingerprint images. An offline protocol test passing is
not evidence that hardware works. A kernel build passing is also not hardware
validation.
