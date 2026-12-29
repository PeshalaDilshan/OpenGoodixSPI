# OpenGoodixSPI roadmap

## Phase 0 — stable GXFP51A0 transport (this revision)

- Replace guessed probe commands and firmware loading with a non-destructive ACPI-profiled transport.
- Correct the GXFP51A0 active-high reset and SPI_CS_HIGH settings from hardware observations.
- Implement exact outer framing, length/checksum validation, safe read/write limits and IRQ-driven receive buffering.
- Add bounded queues, backpressure, error-state handling, reset recovery and device-removal lifetime safety.
- Add offline protocol tests, warning-enabled kernel builds, DKMS metadata and developer diagnostics.
- Gate: kernel build and protocol tests pass; physical GXFP51A0 transport tests still required.

## Phase 1 — supervised GXFP51A0 initialization

- Implement the observed opening sequence behind an explicit diagnostic command path.
- Verify firmware-version response, 0x82 register-read chip identity and OTP reads.
- Reproduce ACK and response sequencing using bounded timeouts and one documented retry boundary.
- Record sanitized hardware traces from more than one board.
- Never include firmware-update commands in the normal initialization path.

## Phase 2 — configuration and TLS

- Verify MCU configuration derivation and configuration checksum from public evidence.
- Implement model-specific configuration upload only after checksum and command sequence tests.
- Implement TLS-PSK key acquisition and TLS record transport for the ST411 firmware path.
- Test handshake, oversized records, record sequence numbers, timeout and session recovery.
- Keep credentials and private hardware fixtures out of the repository.

## Phase 3 — image acquisition

- Implement FDT/NAV setup and state handling.
- Read baseline and finger-down image data using exact-length, IRQ-driven reads.
- Decode packed image data and validate geometry against sanitized reference vectors.
- Keep image dumps developer-only and disabled in release builds.

## Phase 4 — libfprint integration

- Create a libfprint TOD driver for the verified GXFP51A0 path.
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
