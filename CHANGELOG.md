# Changelog

All notable project changes are recorded here. This project follows Semantic Versioning for tagged software releases. Dates are added only when a release is published.

## [0.3.1] - Unreleased

### Added
- README banner and theme-aware project-status dashboard.
- Stable OpenGoodixSPI driver-line serial OGS-000001.
- Per-device sysfs identity fields for driver serial, version, build ID and selected hardware profile.
- Multi-device-safe shared Linux device class and unique per-instance device nodes.
- Hardware identity, profile qualification, security, support and contributor documentation.
- Device-node auto-discovery for diagnostics, with explicit selection required when multiple devices are present.
- Offline tests for device-node resolution, protocol codecs and OTP serial parsing.
- GXFP51A0-only OTP serial diagnostic with masked output by default.
- GXFP51A0 cross-board transport and protocol reassessment using the independent GodsQuantum reference, without importing its implementation.

### Changed
- Relocated the historical Goodix Windows reference bundle into `research/` without changing its tracked file contents.
- Reorganized protocol code, diagnostics, tests and documentation by responsibility.
- Promoted module/package version to 0.3.1.
- Embedded the Git source revision as a module build ID when available.
- Made reset assertion use GPIO descriptor logical polarity for profile-driven active-high and active-low resources.
- Kept passive profiles from mutating SPI configuration.

### Fixed
- Reuse a single character-device class across multiple SPI device instances.
- Fixed imports and test discovery after the project structure migration.

### Safety
- Archived speculative hardware-probing utilities outside the supported diagnostics directory and disabled device-writing legacy scripts.
- Kept the physical sensor OTP serial separate from the driver serial; added the verified GXFP51A0 0xA6 serial read path while leaving other profile families disabled.
- Redacted OTP response payloads from kernel debugfs logging.

## [0.3.0]

Initial multi-profile transport baseline. See Git history for detailed changes and hardware qualification documents for current support status.
