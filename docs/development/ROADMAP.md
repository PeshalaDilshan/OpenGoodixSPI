# OpenGoodixSPI roadmap

## Phase 0 — stable GXFP51A0 transport (this revision)

- Replace guessed probe commands and firmware loading with a non-destructive ACPI-profiled transport.
- Correct the GXFP51A0 active-high reset and SPI_CS_HIGH settings from hardware observations.
- Implement exact outer framing, length/checksum validation, safe read/write limits and IRQ-driven receive buffering.
- Add bounded queues, backpressure, error-state handling, reset recovery and device-removal lifetime safety.
- Add offline protocol tests, warning-enabled kernel builds, DKMS metadata and developer diagnostics.
- Gate: kernel build and protocol tests pass; physical GXFP51A0 transport tests still required.

## External reference baseline — December 2026

The independent GodsQuantum/Huawei-Matebook-13-Linux project reports a
working GXFP51A0 userspace/libfprint authentication path. Its public hardware
and protocol notes are now part of our research references; its implementation
is not an OpenGoodixSPI dependency and its source is not being imported.

The next kernel-transport qualification must specifically verify:
- Actual target IRQ trigger/level behaviour and consecutive ACK/response
  delivery, including the fallback when IRQCHIP_STATE_LINE_LEVEL is
  unsupported by the irqchip.
- Exact header/body read boundaries and behaviour after all-FF/all-zero
  observations.
- Board-specific SPI frequency. Keep the current 1 MHz profile until a
  higher rate is qualified on the exact target board.
- The already-matching split header/body write sequence and reset timing.

See [GXFP51A0 external reference reassessment](../hardware/GXFP51A0_EXTERNAL_REFERENCE.md).

## Phase 1 — supervised GXFP51A0 initialization

- Derive a minimal, non-destructive userspace diagnostic sequence from the
  independently documented NOP, DriverState:Install and GetEvkVersion flow.
- Keep ACK state and command-response state separate; do not assume two
  physical IRQ edges are required.
- Verify firmware-version response and 0x82 register-read chip identity before
  attempting any later protocol stage.
- Treat unknown A/4 payload bytes as unresolved; do not turn deterministic
  test fixtures into production constants.
- Use bounded timeouts and documented retry limits; keep all initialization
  outside kernel probe.
- Record sanitized, metadata-only hardware traces from more than one board.
- Never include firmware-update commands in the normal initialization path.

## Phase 2 — configuration and TLS

- Verify MCU configuration derivation and configuration checksum from public evidence.
- Implement model-specific configuration upload only after checksum and command sequence tests.
- Implement TLS-PSK key acquisition and TLS record transport for the ST411 firmware path.
- Test handshake, oversized records, record sequence numbers, timeout and session recovery.
- Keep credentials and private hardware fixtures out of the repository.

## Phase 3 — image acquisition

- Implement FDT/NAV setup and state handling using per-board typed response evidence; validate ACK and the required FDT report separately.
- Investigate the reported 0x32 versus 0x36 FDT-down report-tag variation without accepting incomplete proofs.
- Read baseline and finger-down image data using exact-length, IRQ-driven reads.
- Decode packed image data and validate geometry against sanitized reference vectors.
- Keep image dumps developer-only and disabled in release builds.

## Phase 4 — libfprint integration

- Build an OpenGoodixSPI-backed libfprint transport adapter for the independently researched GXFP51A0 protocol; do not import the reference project's userspace SPI implementation.
- Implement open/close, enroll, verify, identify, cancellation and finger-status semantics.
- Use a proven/native sensor matcher; do not assume ChicagoHS algorithm compatibility solely from the shared die identifier.
- Preserve password/PIN fallback and document small-area sensor limitations.

## Phase 5 — reliability and distribution

- Validate suspend/resume, cold boot, device detach/rebind, repeated open/close and transport recovery.
- Add hardware acceptance reports for every active ACPI profile.
- Build against multiple supported kernel headers and pin compatibility ranges.
- Package only after hardware gates pass; pursue upstream kernel/libfprint discussions separately.

## Other device families

GXFP5187, GXFP3287, GDIX51C0, GXFP51B7 and GXFP5A8B remain separate work items. A new profile is enabled only after its host MCU, firmware, SPI/CS behaviour, reset/IRQ resources and protocol have been independently confirmed.
