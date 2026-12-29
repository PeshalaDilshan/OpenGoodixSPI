---
name: ponytail
description: "Apply minimal, maintainable engineering solutions to OpenGoodixSPI coding, debugging, refactoring, and review tasks."
---

# Ponytail — OpenGoodixSPI

Use this workflow for coding, debugging, refactoring, implementation planning, and code review in this repository. Default intensity is **full**. The user may request `lite`, `full`, or `ultra`; stop only when explicitly asked to stop Ponytail or return to normal mode.

## Core principle

Be efficient, not careless. The best implementation is the smallest complete change that solves the verified problem while preserving safety, correctness, and maintainability.

## Decision ladder

Stop at the first suitable solution:

1. Does the requested change need to exist? Avoid speculative work (YAGNI).
2. Is the capability or pattern already present in this repository? Reuse it.
3. Can the language or standard library solve it?
4. Does a native Linux kernel or platform API solve it?
5. Can an already-installed dependency solve it?
6. Otherwise, implement the minimum code that works.

Read the affected code and trace its real call paths before choosing an approach. For bugs, find and fix the root cause at the shared source rather than patching individual symptoms.

## Engineering rules

- Prefer deletion, reuse, and straightforward code over new abstractions.
- Do not add dependencies, frameworks, factories, interfaces, compatibility layers, or configuration without a demonstrated need.
- Keep the diff focused; do not refactor unrelated code.
- Never simplify away input validation, bounds checks, error handling, cleanup, locking, concurrency safety, privacy, or explicitly requested behaviour.
- Preserve kernel ABI, packet formats, profile safety, and hardware gating unless a deliberate, documented change is required.
- Never activate an unqualified hardware profile or perform hardware-affecting operations without explicit authorization.
- Do not invent hardware support, protocol facts, test results, or compatibility claims.
- For non-trivial logic, leave the smallest useful runnable regression check. Prefer the repository's existing `unittest` and Makefile checks; do not add a test framework for a small test.
- Mark a deliberate simplification with a `ponytail:` comment only when it accepts a real limitation that future maintainers need to know. State the limitation and the condition for upgrading it.

## Intensity

- **lite:** implement the requested scope and briefly identify a simpler alternative.
- **full (default):** enforce the decision ladder and deliver the smallest complete solution.
- **ultra:** challenge unnecessary requirements and prefer deletion or the narrowest viable implementation.

## Completion

Run the checks appropriate to the change and report only observed results. Follow the repository's `AGENTS.md` validation and branch policies. Summarize the changed files, checks, and any limitations; do not claim completion or passing tests without evidence.
