# Bun migration and benchmark

## Candidate and environment

The baseline is `main` at `a22e460486b865904adb94ff65c02a76019592a6`. The checkout and remote matched and the working tree was clean before the migration. A local recovery archive captured the npm frontend and its OpenAPI input before edits. The archive SHA-256 was `75b544d39920a1abf09938a14fb25d7cda36556363c9c4eb6fa616d184d3788c`.

| Component | Measured version |
| --- | --- |
| Host | macOS 27.2.1 (26B131), Mac16,11, Apple M4 Pro, 12 cores, 24 GiB RAM |
| Host toolchain | Node.js 24.19.0, npm 11.17.0, Bun 1.4.5 (`a7733435c`) |
| Frontend | React 19.3.1, Vite 8.3.8, TypeScript 5.9.3, Tailwind 4.3.5, Vitest 5.1.0, Playwright 1.65.0 |
| Browser | Google Chrome 158.0.8127.89 |
| Docker | CLI 29.8.0, engine 29.8.2, Linux arm64 OrbStack VM with 12 CPUs and 11.7 GiB RAM |
| Container toolchain | Node.js 24.22.3, Bun 1.4.5, pinned Alpine bases and Nginx |
| Disposable integration services | Python 3.14.7, PostgreSQL 19.0, Redis 7.4.12, Silo `RELEASE.2026-11-09T00-00-00Z`, Alembic `202605310118` |

Bun 1.4.5 is pinned in the [frontend manifest](../frontend/package.json). The build copies Bun from a digest-pinned Alpine image into the existing Node 24 stage. The [Bun configuration](../frontend/bunfig.toml) keeps Node as the script runtime and leaves mode-specific `.env` loading to Vite. The production stage still supplies static files to Nginx. [Bun release](https://github.com/oven-sh/bun/releases/tag/bun-v1.4.5), [Bun configuration reference](https://bun.com/docs/runtime/bunfig).

## Dependency and output parity

- Bun imported the npm lock before its removal. All 342 locked package name/version and integrity pairs matched as a multiset, including entries with absent upstream integrity values. There were zero npm lock lifecycle-script flags and zero install lifecycle hooks in installed manifests. The `minimatch@10` override remains `11.0.8`, and Redocly retains `minimatch` `5.1.9`.
- The installed macOS graph contained 301 versioned package entries and 546 declared dependency or peer resolution checks per toolchain. The only resolution difference was that an unused optional `@hookform/resolvers` Ajv adapter could see ESLint's hoisted `ajv@6.15.0`. The adapter declares `ajv@^8.12.0` and the portal uses the Zod adapter. The isolated-linker probe also exposed the optional dependency. All active app and tooling resolutions matched.
- The production build had 71 files and 2,637,143 bytes under each package manager. Every relative filename and SHA-256 matched, including the service worker and JavaScript and CSS chunks. No application source, API schema, or generated TypeScript contract changed.
- A reused Docker workspace included Playwright's generated error report in Tailwind's scan during one amd64 check. Docker now excludes `test-results` and `playwright-report`. In clean contexts, all 71 file hashes matched within each architecture. The npm and Bun static images were each 17,851,890 bytes on amd64 and 18,414,804 bytes on arm64.
- The pinned CI setup restores the Bun download cache by OS, architecture, Bun version, manifest, lockfile and configuration hash. Both integration paths use frozen installs and local executables. Frontend CI runs an informational advisory scan, retaining advisory visibility from npm's install. Bun toolchain changes select the full Chrome suite. [Setup action](https://github.com/oven-sh/setup-bun), [Bun audit reference](https://bun.com/docs/pm/cli/audit).

## Local measurements

Five trials per toolchain used isolated copies of the same frontend source, Node 24, the same Chrome binary and disposable fixtures. Cold installs started with a new package-download cache and no `node_modules`. Warm installs reused only the download cache and removed `node_modules` again. Local npm installs used `npm ci --no-audit --no-fund` to time package work. The hosted and Docker npm baselines retained standard `npm ci`. Vite and TypeScript direct timings used `node` against the installed CLI. Production builds timed the full package script including type checking. Each Vitest trial ran 120 tests in 19 files.

Development time runs from process launch to an HTTP success on the local Vite server. HMR times the change of an accepted test module until Chrome displays the new value and verifies that the page was not reloaded. Playwright times two real production-preview scenarios with one worker, covering lost project-create acknowledgement and blocked offline storage. Each trial passed two tests. Each Docker pair built the production `dist` target with `--no-cache` and immediately rebuilt it with layers retained. First trials included resolving and unpacking locally uncached base layers. That work differed by Dockerfile, so the Docker range includes bootstrap costs as well as subsequent warm-base trials.

Numbers are wall-time medians in seconds with minimum and maximum in brackets, except where noted. Positive savings indicate lower time or size with Bun.

| Metric | npm median [range] | Bun median [range] | Absolute saving | Relative saving |
| --- | ---: | ---: | ---: | ---: |
| Cold dependency install | 9.713 [6.267–10.853] | 3.639 [3.191–3.948] | 6.074 s | 62.5% |
| Warm dependency install | 2.252 [2.233–2.570] | 0.254 [0.246–0.261] | 1.998 s | 88.7% |
| Installed dependency disk (MiB, `du -sk`) | 297.648 [297.648–298.844] | 297.852 [297.703–298.297] | −0.203 MiB | −0.1% |
| Development server startup | 0.191 [0.187–0.233] | 0.153 [0.137–0.184] | 0.038 s | 20.1% |
| Chrome HMR | 0.076 [0.022–0.181] | 0.077 [0.023–0.181] | −0.001 s | −1.7% |
| ESLint | 2.815 [2.744–3.675] | 2.932 [2.805–3.963] | −0.117 s | −4.1% |
| TypeScript `--noEmit` | 4.901 [4.841–4.938] | 5.015 [4.957–5.108] | −0.114 s | −2.3% |
| Generate OpenAPI TypeScript | 1.068 [0.987–1.113] | 0.967 [0.946–1.003] | 0.101 s | 9.5% |
| Check OpenAPI TypeScript | 0.675 [0.666–0.707] | 0.610 [0.607–0.641] | 0.065 s | 9.6% |
| Vitest | 3.374 [3.339–3.452] | 3.465 [3.365–3.663] | −0.090 s | −2.7% |
| Vite bundle only | 0.380 [0.363–0.387] | 0.375 [0.360–0.427] | 0.004 s | 1.2% |
| Production build | 6.057 [5.948–6.110] | 6.042 [6.013–6.185] | 0.015 s | 0.2% |
| Playwright production-preview pair | 9.973 [9.233–11.650] | 9.970 [9.605–10.032] | 0.003 s | 0.0% |
| Docker dependency install step | 6.2 [6.1–9.3] | 4.2 [3.6–6.1] | 2.0 s | 32.3% |
| Docker no-cache build | 13.925 [13.630–20.954] | 12.026 [11.349–15.679] | 1.898 s | 13.6% |
| Docker cached build | 0.453 [0.400–0.463] | 0.456 [0.449–0.472] | −0.002 s | −0.5% |

Install time accounts for the consistent local gain. Development startup saved 38 ms. The observed lint, test, build and HMR differences are small in this sample. Standalone Python OpenAPI generation stays on the same backend toolchain. The timed OpenAPI rows cover the migrated TypeScript generator and consistency check.

The production `dist` image measured 18,414,807 bytes with npm and 18,414,804 bytes with Bun. The preview image measured 872,833,052 and 769,025,976 bytes respectively, a reduction of 103,807,076 bytes (11.9%). Preview contains build tools and is separate from the production static image.

Five additional Docker pairs used clean source contexts, preloaded base images and the final ignore rules. The order alternated between npm and Bun to limit drift. No-cache medians were 15.978 s [14.837–17.608] and 12.660 s [12.103–18.483], a saving of 3.318 s (20.8%). Cached medians were 0.462 s [0.448–0.838] and 0.506 s [0.446–0.567], a difference of 44 ms with overlapping ranges.

| Host peak RSS (MiB, `/usr/bin/time -lp`) | npm median [range] | Bun median [range] |
| --- | ---: | ---: |
| Cold dependency install | 443.1 [407.3–483.2] | 125.7 [112.8–125.8] |
| Warm dependency install | 848.8 [837.8–853.8] | 10.9 [10.8–10.9] |
| TypeScript | 660.4 [657.2–682.3] | 658.4 [656.7–663.5] |
| Production build | 659.8 [654.7–675.4] | 537.0 [535.0–542.8] |
| Docker build client | 49.0 [48.5–61.2] | 48.7 [48.3–65.3] |

These are command-tree RSS readings as reported by macOS. Docker client RSS excludes the separate Linux build VM. In a separate single-run profile using fresh, 4 GiB cgroups in the same Linux arm64 preview images, cold install charged 868,106,240 bytes for npm and 439,238,656 bytes for Bun at peak. The production build charged 1,079,427,072 and 1,044,602,880 bytes respectively. These figures include filesystem cache. BuildKit daemon and VM-wide peaks were not instrumented.

The Docker cold-build comparison includes moving npm's incidental advisory call out of the image build and into CI. The no-audit host install comparison holds advisory work constant. The separate local Bun advisory scan completed in 0.28 s and reported no advisories in 326 checked packages at the time of measurement.

## Native Bun runtime probe

One exploratory pass invoked the same installed CLI files explicitly with `node` and with `bun`. Both passed ESLint and TypeScript, built with Vite, passed 120 Vitest tests, and collected 127 Chrome cases. Node/Bun wall times were 3.055/3.276 s for lint, 5.628/5.240 s for type checking, 0.700/0.777 s for Vite, 0.908/1.063 s for Vitest, and 0.396/0.363 s for Playwright collection. These probes ran during acceptance testing and are too noisy for a runtime speed claim. Chrome execution and Docker preview used Node 24. Bun remains scoped to package management and launching scripts.

## Hosted baseline

The npm predecessor run completed in 21m49s, including about 2s of queue time. The frontend job ran for 16m13s. `setup-node` took 2s and logged a cache hit. `npm ci` took 8s and frontend build took 13s. Disposable browser service preparation took 32s. The second backend test shard took 21m46s and determined the pipeline wait. The associated deployment took 120s, with 112s in the Hostinger release entrypoint. The receipt does not separate frontend image preparation from that host step. [npm CI run](https://github.com/nirzaf/garrison-investments/actions/runs/46372622826), [npm deployment](https://github.com/nirzaf/garrison-investments/actions/runs/46375428974).

The exact npm source run at `a22e460` passed all five jobs in 20m15s. The frontend job took 18m19s with a confirmed cache hit, 3s for Node setup, 9s for `npm ci`, 15s for build, 34s for disposable fixture preparation and 1,008s for Chrome collection and execution. Chrome ran 21 specs with 126 passed and one custody-mode skip. The second backend shard was still the critical path at 20m12s. The associated production workflow took 140s, with 131s in the Hostinger release entrypoint including Alembic `202605310117` to `202605310118`. [Exact npm CI run](https://github.com/nirzaf/garrison-investments/actions/runs/46392899255), [exact npm deployment](https://github.com/nirzaf/garrison-investments/actions/runs/46396074839).

Bun hosted cache hits, action setup time, matched-workload job durations and deployment preparation are unverified. The Bun changes are local. Collect those measurements from an authorized exact-candidate workflow run with equivalent specs, fixtures, workers and cache states. Use the CI step timings for setup, restore, installation, advisory scan and build. Report those separately from the slowest required job and the host release step.

## Verification receipts

| Check | Local result |
| --- | --- |
| `bun install --frozen-lockfile` | Exit 0 in a candidate workspace containing only the Bun lockfile. A disposable manifest drift probe exited 1 without changing the lock. |
| `bun run lint`, `bun run api:types:check`, `bun run build` | Exit 0. Lint, generated types, TypeScript and Vite output were checked with Node 24. |
| `bun run test` and the CI JUnit invocation | Exit 0, 120 passed in 19 files. The CI-style invocation created a JUnit report. |
| `BROWSER_TEST_PREBUILT=true bun run test:browser --workers=2` | Exit 0, 126 passed and one intentional custody-mode skip in 5.5 min. The skipped case passed separately in 6.5 s using `SUPPORT_CUSTODY_MODE=single_owner` on a separate database. |
| `.venv/bin/ruff check .`, `.venv/bin/mypy .`, `.venv/bin/python scripts/export_openapi.py --check` | Exit 0. Mypy checked 507 source files. Both checked-in OpenAPI contracts matched the baseline. |
| `.venv/bin/alembic upgrade head` | Exit 0 on fresh disposable browser and PostgreSQL regression databases. Head `202605310118`. The migration set was unchanged. |
| Browser selector, OpenAPI and CI guard regressions | Exit 0, 12 passed in 2.36 s. Added coverage checks both the removed npm lock and Bun input files select every Chrome spec. |
| `.venv/bin/pytest -q -rs` | Exit 0, 3,085 passed, six opt-in cases skipped, and 18 warnings in 19m29s. All six skipped cases passed in the separate disposable Docker ingress run below. |
| `RUN_FORWARD097_STACK=1 RUN_SYNTHETIC_MAINTENANCE_NGINX=1 .venv/bin/pytest -q -rs tests/test_forward097_stack.py tests/test_maintenance_ingress.py` | Exit 0, 15 passed in 184.30 s against disposable infrastructure. |
| Docker smoke and static-output comparison | ARM64 Vite preview ran on Node 24.22.3. Disposable pinned Nginx served the client-route fallback, entry script and service worker. Clean npm and Bun output hashes matched within both Linux architectures, and generated browser reports did not affect the candidate output. |
| Workflow, configuration and skills | `actionlint` passed. Production, development and retired staging Compose files validated with the example environment. Host release shell syntax and three updated project skill metadata checks passed. |
| `graphify update .` | Exit 0. AST extraction refreshed the code graph with 11,947 nodes and 145,687 edges. The HTML view exceeded Graphify's node limit. |

An additional Ruff format probe would reformat two touched Python test files. The baseline reproduced both formatting findings, so their unrelated formatting was left as-is.

The first full Bun Chrome run had 125 passes, one custody-mode skip and one `ENOENT` failure because the benchmark snapshot omitted `docs/import_templates/users.csv`. Restoring the checked-in import templates to the snapshot fixed the fixture setup. The entire suite reran on a fresh database without changing test assertions or timeouts. The npm lockfile was removed from the working tree after compatibility checks and retained in the local recovery checkpoint.

## Rollback

For local comparison, use a fresh detached checkout of `a22e460486b865904adb94ff65c02a76019592a6` and run its original `npm ci` under Node 24. This restores matching npm scripts, CI inputs and Docker context without overwriting current working files. If a published Bun change needs reversal, revert the scoped toolchain commit through the standard reviewed pipeline. Restore the npm lockfile, scripts, workflow, selector and image build inputs together. This migration requires no database migration, object-store change, or dependency-volume deletion. The [operations runbook](OPERATIONS_AND_DEPLOYMENT.md#production-deployments-from-github-actions) governs any production release or rollback.
