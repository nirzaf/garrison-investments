---
name: garrisons-performance-optimizer
description: "Use when asked to measure or improve Garrisons query plans, transaction duration, memory, React requests, or startup bundles."
---

# Garrisons Performance Optimizer

Apply the shared [repository instructions](../../../AGENTS.md) first.

1. Capture a comparable baseline with the same toolchain, synthetic records and workload. Measure elapsed time, query round trips, transaction spans, peak memory, or cold/warm startup as appropriate. Check identical results before comparing timings.
2. Inspect query pagination, indexes and actor scope before optimizing. Use EXPLAIN on disposable data for PostgreSQL and [measure-startup.mjs](../../../frontend/scripts/measure-startup.mjs) for Vite entry closures.
3. Change the measured bottleneck. Preserve scopes, locks, Decimal values, private caching rules and test coverage. Compare workloads under identical settings.

## Verification

Run `node frontend/scripts/measure-startup.mjs` with frontend dependencies available for static bundle work. Report the measured closure separately from browser network timing, and run focused regressions.

For a frontend toolchain change, record separate clean-cache, warm-cache and cached Docker trials. Compare asset bytes and test counts before interpreting timings. Measure install savings separately from the hosted CI critical path. See the [Bun benchmark](../../../docs/BUN_MIGRATION_BENCHMARK.md) for the workload and rollback procedure.
