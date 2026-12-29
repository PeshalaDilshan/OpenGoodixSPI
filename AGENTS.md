# AGENTS.md — OpenGoodixSPI Engineering Instructions

These instructions apply to the entire repository. Follow them before making
changes, whether working as an automated coding agent, reviewer, or contributor.
More specific `AGENTS.md` files in subdirectories may add constraints but must
not weaken the safety, evidence, or branch policies defined here.

## 1. Project identity and scope

OpenGoodixSPI is an experimental, profile-driven Linux kernel SPI transport
driver for selected Goodix fingerprint sensor platforms.

The kernel module is responsible for:
- ACPI-based device/profile matching.
- SPI transport framing and transaction sequencing.
- Reset GPIO and interrupt resources.
- Bounded packet buffering, validation, locking, and device lifecycle.
- A documented character-device interface and transport state reporting.

The kernel module is not a complete fingerprint stack. Do not move model-specific
initialization, TLS/session management, firmware provisioning, image processing,
biometric matching, enrollment, or authentication policy into the kernel driver.

Keep these layers separate:
1. Linux kernel SPI transport.
2. Model-specific user-space protocol/session implementation.
3. TLS and image acquisition.
4. Biometric backend and desktop integration.

Never imply that transport readiness means fingerprint authentication works.

## 2. Branch and release policy

The repository uses two long-lived branches:

- `main`: stable, reviewed, release-quality history.
- `beta`: active development and integration branch.

Rules:
- Treat `beta` as the default base for all new development.
- Create feature, fix, research, and documentation branches from the latest
  `beta` when work needs isolation. Use focused names such as
  `feature/<topic>`, `fix/<topic>`, `docs/<topic>`, or
  `research/<topic>`.
- Merge completed work into `beta` through reviewed pull requests. Small,
  low-risk documentation-only changes may be committed directly to `beta`
  only when the repository owner explicitly requests it.
- Never commit routine development directly to `main`.
- Promote a tested, reviewed `beta` state to `main` through a pull request
  from `beta` to `main`. Include release notes and evidence for the exact
  commit being promoted.
- Do not force-push, reset, rebase-push, or delete `main` or `beta`.
- Do not rewrite shared branch history. Preserve contributor commits.
- Do not create a release tag from `beta` unless the release process explicitly
  selects and verifies that exact commit.
- Keep `main` protected. Do not weaken branch protection or bypass required
  checks to make a merge possible.

If a requested task targets `main` directly, stop and use a development branch
unless the user explicitly requests an emergency hotfix. Emergency hotfixes
must be minimal, reviewed, tested, and back-ported to `beta`.

## 3. Understand before editing

Before changing code:
1. Inspect the current branch, working tree, recent history, and relevant files.
2. Read the applicable documentation and trace the affected code path end to end.
3. Search for all callers, consumers, and related profile definitions.
4. Identify the actual root cause and the smallest safe change.
5. Check whether an existing helper, kernel API, standard-library feature, or
   repository tool already solves the problem.

Do not assume that a file, symbol, profile, command, or workflow exists. Verify
it in the checked-out repository. Do not overwrite unrelated user changes.

Prefer the smallest complete solution:
- Reuse existing code and conventions.
- Prefer kernel and language standard APIs over new dependencies.
- Avoid speculative abstractions, compatibility layers, generic frameworks,
  duplicated helpers, and scaffolding for hypothetical future requirements.
- Do not add a dependency unless the requirement cannot reasonably be met with
  existing tools and APIs.
- Do not broaden the task or refactor unrelated code.

Minimalism must never remove validation, safe error handling, resource cleanup,
concurrency protection, privacy controls, or explicitly requested behaviour.

## 4. Hardware and profile safety

Hardware assumptions must be explicit and evidence-based.

- Never mark a sensor or board as supported solely because an ACPI ID matches.
- Never copy electrical or protocol settings from one Goodix family to another
  based only on vendor name, sensor-die identity, or apparent similarity.
- Keep unqualified profiles passive and non-operational.
- Do not enable SPI traffic, GPIO access, IRQ handling, or profile activation
  for an unqualified device.
- Do not add speculative probe commands, firmware updates, provisioning,
  destructive operations, or undocumented command sequences.
- Preserve bounded transfers, bounded queues, packet-length validation,
  checksum validation, timeout handling, and safe device teardown.
- Respect chip-select boundaries, transfer delays, IRQ semantics, reset
  polarity, and profile-specific timing.
- Keep multi-instance behaviour correct. Do not introduce global state that
  causes one sensor instance to interfere with another.
- Do not claim hardware validation unless the exact hardware was physically
  tested and the evidence is recorded.

A profile qualification proposal must document, where applicable:
- Exact board/laptop model and ACPI identifier.
- SPI mode, clock limit, chip-select behaviour and transaction timing.
- IRQ resource, trigger type and observed behaviour.
- Reset GPIO mapping, polarity and timing.
- Host controller/MCU and sensor identity.
- Captured command/response evidence and packet format.
- Kernel version, driver revision, test procedure and sanitized results.

Keep the compatibility matrix, profile registry, qualification notes, and README
support claims consistent.

## 5. Kernel-driver engineering

For C and kernel changes:
- Follow Linux kernel coding conventions and use APIs compatible with the
  project's documented kernel support range.
- Check return values and propagate meaningful errno values.
- Validate user-controlled lengths and data before use.
- Avoid unbounded allocation, unbounded waits, unsafe integer conversions,
  unchecked copies, and assumptions about packet contents.
- Use the correct locking primitive and document lock ordering when needed.
- Ensure every acquired resource has a correct error-path and removal cleanup.
- Make interrupt and workqueue teardown safe against concurrent file operations.
- Keep user/kernel ABI changes explicit and documented.
- Avoid sleeping in atomic context and avoid doing unnecessary work in IRQ
  context.
- Do not add debug output that leaks sensitive device data.

Do not silently change ioctl numbers, packet formats, sysfs names, device-node
naming, or other externally consumed interfaces. Treat ABI changes as deliberate
compatibility changes and update the architecture documentation and tools.

## 6. Protocol and diagnostic tooling

Python tooling under `tools/` is for offline protocol validation and supported
diagnostics.

- Keep offline codecs deterministic and independent of physical hardware.
- Validate packet boundaries, lengths, checksums, and malformed input.
- Keep hardware access explicit and opt-in.
- Never make diagnostic tools silently send write commands or reset hardware.
- Require an explicit device selection when multiple devices are present.
- Keep destructive or provisioning command groups unavailable.
- Preserve safe defaults and clear command help.

Use the existing test framework and standard library. Do not introduce a new
test dependency for a small test that can be expressed with `unittest`.

## 7. Privacy, security, and third-party material

Treat fingerprint-related data as highly sensitive.

Never commit or publish:
- Full sensor OTP serials or unredacted hardware identifiers when avoidable.
- TLS keys, PSKs, credentials, tokens, private keys, or provisioning secrets.
- Raw fingerprint images, templates, biometric samples, or personal data.
- Unredacted logs or dumps containing sensitive device material.

Use synthetic fixtures and sanitized logs. Mask identifiers by default and make
any full-value diagnostic output an explicit, privileged opt-in.

Do not copy, modify, redistribute, package, or publish third-party binaries,
firmware, extracted sections, vendor source, or proprietary documentation unless
the applicable license and written permissions clearly allow it. The
`research/` directory is not an exception to copyright or redistribution rules.
Release archives must continue to exclude unapproved research material.

Follow `SECURITY.md` for vulnerability handling and `docs/legal/` for
third-party material requirements.

## 8. Required validation

Choose checks that match the change. Do not claim a check passed unless it was
actually run and its result was observed.

Repository checks:
```sh
make check
```

Kernel module build:
```sh
make modules
```

For a warning-sensitive kernel build, use the CI-equivalent `W=1` build path
documented in the workflow. Do not invent a kernel-header version or claim
compatibility beyond the versions actually built.

For Python changes:
- Add or update focused `unittest` coverage.
- Run the relevant test module, then `make check`.
- Keep tests deterministic and offline.

For driver changes:
- Build against available matching kernel headers.
- Review compiler warnings and the resulting module metadata.
- Do not load, unload, reset, or probe hardware unless the user explicitly
  authorizes hardware interaction and the target device is confirmed.
- Report physical hardware validation separately from compilation and offline
  tests.

For documentation-only changes:
- Check links, paths, commands, profile names, and claims against the repository.
- Do not run irrelevant hardware operations.

Before completion, inspect:
```sh
git diff --check
git status --short
git diff --stat
```

Report checks as one of:
- Passed: executed successfully.
- Failed: executed and failed; include the relevant reason.
- Not run: not executed, with a brief reason.

## 9. Documentation and change management

- Update documentation when behaviour, interfaces, requirements, or support
  status changes.
- Keep documentation factual, concise, and tied to observable implementation.
- Distinguish confirmed facts, external reports, hypotheses, and unverified
  research.
- Never fabricate benchmarks, test results, coverage, hardware support, or
  release readiness.
- Preserve existing project terminology and versioning conventions.
- Add a changelog entry for user-visible changes when appropriate; do not add
  noise for internal edits that do not warrant a release note.
- Keep comments focused on why behaviour is necessary, not restating the code.

Pull requests must:
- Target `beta` for normal development.
- Have a focused title and explain the problem, approach, and user-visible
  impact.
- List affected hardware profiles and interfaces.
- Include exact validation commands and observed results.
- State clearly what was not tested, especially physical hardware.
- Include sanitized logs or reproducible evidence when relevant.
- Call out security, privacy, ABI, compatibility, or third-party licensing
  implications.

## 10. Agent operating rules

- Do not push, merge, tag, publish a release, alter repository settings, or
  change branch protection unless the user explicitly asks for that action.
- Do not force-push or delete branches.
- Do not modify secrets or request that secrets be pasted into chat or issues.
- Do not run privileged or hardware-affecting commands without explicit
  authorization.
- Do not mark issues, profiles, or release gates complete without evidence.
- If requirements are ambiguous but a safe, reversible default is clear, use it
  and state the assumption. Ask one concise question when a decision affects
  safety, compatibility, data integrity, licensing, or release policy.
- Keep the final report concise: summarize changed files, validation performed,
  known limitations, and the resulting commit/branch when available.

## 11. Ponytail engineering workflow

For coding, debugging, refactoring, implementation planning, and code review,
follow the repository-local Ponytail skill at
`.agents/skills/ponytail/SKILL.md`. Its default intensity is **full**.
Use the user's requested intensity when specified.

Ponytail requires the smallest complete solution, but it must not weaken this
file's hardware safety, validation, privacy, security, licensing, ABI, or branch
requirements. This file remains authoritative when a conflict exists.

## 12. Source of truth

When instructions or claims conflict, use this precedence:
1. Explicit user direction for the current task, unless unsafe or unlawful.
2. This file and any applicable more-specific `AGENTS.md` instructions.
3. Current implementation and tests.
4. Maintained project documentation.
5. External reports and unverified research.

Do not silently resolve contradictions by inventing behaviour. Flag material
conflicts and preserve the safer behaviour until verified.
