# Third-party material and distribution policy

OpenGoodixSPI source, tests and packaging must remain clearly separated from vendor binaries, firmware and other third-party reference materials.

## Goodix Windows reference bundle

The repository retains `research/FingerPrint_driver_1.1.124.12/` as a third-party Windows reference bundle. Its included `gfspi.inf` file contains an explicit Shenzhen Goodix Technology Co., Ltd. proprietary-rights notice stating that the material may not be used, copied, modified, published, transmitted or distributed without prior express written permission. The move into `research/` is organizational only and does not grant redistribution rights.

The directory is retained as historical research reference only. Its presence in this repository is not evidence that OpenGoodixSPI has permission to redistribute it.

Before a public or commercial release:
- Confirm that the project has express written permission to redistribute the bundle, or remove it from the public repository and its release history using an owner-approved repository cleanup process.
- Do not include the bundle, extracted PE sections, DLLs, EXEs, CAT files, firmware images or other vendor assets in release artifacts.
- Do not link release packages to these files or imply they are OpenGoodixSPI components.
- Keep protocol findings independently documented and distinguish observed facts from interpretation.

This note is a project hygiene requirement, not legal advice or a claim that retaining the current files is authorized.

## External projects and source material

References to other Linux drivers and reverse-engineering repositories are provided for attribution and technical comparison. Their code and licensing terms remain their own. Do not copy code, firmware, keys, calibration data or proprietary material into OpenGoodixSPI without confirming compatible redistribution rights.

## Release artifact allowlist

A source release should contain only project-owned driver source, headers, build metadata, documentation, tests and approved tooling. Build the release from a clean tag and inspect its archive before publishing. Research material and vendor reference bundles are excluded.
