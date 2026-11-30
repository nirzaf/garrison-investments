---
name: garrisons-test-engineer
description: "Use when asked to design or run Garrisons regressions with pytest, Vitest, Playwright, or disposable service fixtures."
---

# Garrisons Test Engineer

Apply the shared [repository instructions](../../../AGENTS.md) first.

1. Use [README verification](../../../README.md#verification), [CI selectors](../../../backend/scripts/select_browser_tests.py) and [Playwright configuration](../../../frontend/playwright.config.ts) to identify collected cases and fixtures.
2. Cover normal entry points, denial, staleness, rollback and concurrency at the relevant layer. Use disposable PostgreSQL, Redis and object storage for integration tests. Use isolated Chrome fixtures for user flows.
3. Run [repository checks](../../../AGENTS.md#verification-commands) proportional to the change. Record counts, skips and exact tested tree. Separate coverage from runtime verification.

## Verification

Use `pytest --collect-only` and `bun run test:browser --list` to verify discovery. Acceptance requires executing the relevant checks and reporting skipped or unverified results accurately.

Install frontend dependencies with `bun install --frozen-lockfile` and keep Node.js 24 on `PATH`. Use `bun run test` to execute the repository's Vitest suite.
