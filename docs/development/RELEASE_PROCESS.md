# Release process

This checklist defines the minimum release gates for an OpenGoodixSPI version. A Git tag is not a substitute for hardware qualification.

## Before tagging

- [ ] `DRIVER_VERSION`, `MODULE_VERSION` and `PACKAGE_VERSION` agree.
- [ ] The `CHANGELOG.md` entry is finalized and dated.
- [ ] `make check` passes.
- [ ] The kernel module builds with `W=1` against the documented kernel range.
- [ ] `modinfo` reports the expected version, driver serial, release ID and build ID.
- [ ] Each active profile has its own hardware test report.
- [ ] The profile matrix and support claims match the evidence.
- [ ] No OTP serials, TLS keys, provisioning material or biometric payloads are present in logs, tests, fixtures or release notes.
- [ ] The source archive contains no unauthorized vendor driver binaries, firmware or other third-party materials.
- [ ] The release archive is inspected and contains only approved project files.

## Tag and publish

1. Merge reviewed release changes into the intended release branch.
2. Create an annotated, signed tag using the exact version, for example `v0.3.1`.
3. Build from the tag and record the Git commit/build ID.
4. Attach source archives and, only where reproducibility and compatibility are documented, prebuilt artifacts.
5. Publish release notes describing supported profiles, kernel range, installation/rollback steps and known limitations.
6. Verify the published archive and checksums from a clean download.

The allowlisted archive can be built locally with:

    make release-archive TAG=v0.3.1

The command requires a clean checkout and an existing local Git tag. It excludes
`research/`, including the relocated Goodix Windows reference bundle, by
construction, then writes a SHA-256 checksum under `dist/`.

## Required claims

Report these outcomes separately:

- Offline protocol and tooling tests.
- Kernel build against specific header versions.
- Physical hardware tests against exact boards and ACPI profiles.
- End-to-end sensor initialization, TLS, image capture and biometric functionality.

Do not label a release hardware-supported or production-ready when only the offline suite and kernel build have passed.
