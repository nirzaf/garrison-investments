"""Conservative Playwright browser-test selector for CI push/PR runs."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ZERO_SHA_RE = re.compile(r"^0+$")

DOC_PATH_PREFIXES = ("docs/", ".agents/")
DOC_EXTENSIONS = {".md", ".png", ".jpg", ".jpeg", ".webp", ".svg"}
PROJECT_SKILL_METADATA_RE = re.compile(
    r"\.agents/skills/garrisons-[a-z0-9]+(?:-[a-z0-9]+)*/agents/openai\.yaml"
)

FULL_SUITE_PATH_PARTS = (
    ".github/workflows/",
    "backend/requirements",
    "backend/pyproject.toml",
    "backend/Dockerfile",
    "backend/alembic/",
    "backend/tests/browser_fixtures.py",
    "backend/app/main.py",
    "backend/app/config.py",
    "backend/app/database.py",
    "backend/app/utils/permissions.py",
    "backend/app/api/dependencies.py",
    "backend/scripts/select_browser_tests.py",
    "docs/openapi.json",
    "frontend/package",
    "frontend/bun.lock",
    "frontend/bunfig.toml",
    "frontend/.bun-version",
    "frontend/vite.config",
    "frontend/playwright.config",
    "frontend/tsconfig",
    "frontend/public/sw.js",
    "frontend/public/report-",
    "frontend/Dockerfile",
    "frontend/index.html",
    "frontend/src/main.tsx",
    "frontend/src/BusinessPortal.tsx",
    "frontend/src/App.tsx",
    "frontend/src/context/",
    "frontend/src/components/layout/",
    "frontend/src/components/shared/",
    "frontend/src/styles/",
    "frontend/src/api/client.ts",
    "frontend/src/api/errors.ts",
    "frontend/src/api/schema.d.ts",
    "frontend/src/useDebouncedSearch.ts",
    "frontend/e2e/fixtures/",
    "frontend/e2e/vite.config.ts",
    "frontend/e2e/ci-shard-1.txt",
)

FULL_SUITE_TOKENS = (
    "/auth",
    "/users",
    "/notifications",
    "/activity_log",
    "/audit",
    "/support",
    "/roles",
    "/security",
    "/approvals",
    "/dashboard",
    "offlineQueue",
)

DOMAIN_SPEC_MAP: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = (
    (
        (
            "backend/app/api/v1/documents",
            "backend/app/api/v1/photos",
            "backend/app/api/v1/suppliers",
            "backend/app/api/v1/finance",
            "backend/app/api/v1/quotations",
            "backend/app/services/document_service",
            "backend/app/services/photo_service",
            "backend/app/services/supplier_service",
            "backend/app/services/storage_service",
            "backend/app/services/finance_service",
            "backend/app/services/quotation_service",
            "backend/app/services/idempotency",
            "backend/app/repositories/document_repository",
            "backend/app/repositories/photo_repository",
            "backend/app/schemas/documents",
            "backend/app/schemas/photos",
            "backend/app/schemas/suppliers",
            "backend/app/schemas/finance",
            "backend/app/schemas/quotations",
            "frontend/src/api/documents",
            "frontend/src/api/photos",
            "frontend/src/api/inventory",
            "frontend/src/api/finance",
            "frontend/src/api/quotations",
            "frontend/src/pages/documents/",
            "frontend/src/pages/photos/",
            "frontend/src/pages/suppliers/",
            "frontend/src/pages/finance/",
            "frontend/src/pages/quotations/",
        ),
        (
            "media-documents.e2e.ts",
            "quotations.e2e.ts",
            "finance-workflows.e2e.ts",
            "offline-isolation.e2e.ts",
            "reliability-accessibility.e2e.ts",
        ),
    ),
    (
        (
            "backend/app/api/v1/imports",
            "backend/app/services/import_service",
            "backend/app/services/import_validation",
            "backend/app/schemas/imports",
            "backend/app/tasks/imports",
            "backend/scripts/validate_import_sources.py",
            "frontend/src/api/imports",
            "frontend/src/pages/admin/ImportPage",
        ),
        (
            "import-workflow.e2e.ts",
            "project-setup.e2e.ts",
            "inventory-registration-correction.e2e.ts",
            "materials-analytics.e2e.ts",
        ),
    ),
    (
        (
            "backend/app/api/v1/hr",
            "backend/app/services/hr",
            "backend/app/repositories/hr",
            "backend/app/schemas/hr",
            "backend/app/models/hr",
            "backend/app/services/site_attendance",
            "frontend/src/api/hr",
            "frontend/src/api/siteAttendance",
            "frontend/src/pages/hr/",
        ),
        (
            "business-roles.e2e.ts",
            "hr-data-quality.e2e.ts",
            "hr-dropdowns.e2e.ts",
            "hr-leave-policy.e2e.ts",
            "role-navigation.e2e.ts",
            "reliability-accessibility.e2e.ts",
        ),
    ),
    (
        (
            "backend/app/api/v1/projects",
            "backend/app/api/v1/inventory",
            "backend/app/api/v1/analytics",
            "backend/app/services/project",
            "backend/app/services/inventory",
            "frontend/src/api/projects",
            "frontend/src/api/analytics",
            "frontend/src/pages/projects/",
            "frontend/src/pages/inventory/",
            "frontend/src/pages/analytics/",
        ),
        (
            "project-setup.e2e.ts",
            "inventory-catalogue.e2e.ts",
            "inventory-registration-correction.e2e.ts",
            "materials-analytics.e2e.ts",
        ),
    ),
    (
        ("frontend/src/api/inventory",),
        ("inventory-catalogue.e2e.ts",),
    ),
    (
        (
            "backend/app/api/v1/reports",
            "backend/app/api/v1/supervisor_updates",
            "backend/app/services/daily_report",
            "backend/app/services/supervisor_update",
            "frontend/src/pages/reports/",
        ),
        (
            "daily-report.e2e.ts",
            "supervisor-draft.e2e.ts",
            "offline-isolation.e2e.ts",
            "approval-delegation.e2e.ts",
        ),
    ),
)


@dataclass(frozen=True)
class SelectionResult:
    mode: str  # "none" | "selected" | "full"
    specs: list[str]
    reason: str
    changed_paths: list[str]


def available_e2e_specs(repo_root: Path) -> list[str]:
    e2e_dir = repo_root / "frontend" / "e2e"
    return sorted(p.name for p in e2e_dir.glob("*.e2e.ts") if p.is_file())


def parse_git_diff_nul(payload: bytes) -> list[str]:
    tokens = [part.decode("utf-8", errors="strict") for part in payload.split(b"\x00") if part]
    paths: list[str] = []
    idx = 0
    while idx < len(tokens):
        status = tokens[idx]
        idx += 1
        if not status:
            continue
        code = status[0]
        if code in {"R", "C"}:
            if idx + 1 >= len(tokens):
                raise ValueError(f"Malformed NUL git diff rename entry for status {status!r}")
            paths.append(tokens[idx])
            paths.append(tokens[idx + 1])
            idx += 2
        else:
            if idx >= len(tokens):
                raise ValueError(f"Malformed NUL git diff entry for status {status!r}")
            paths.append(tokens[idx])
            idx += 1
    return paths


def is_doc_only_path(path: str) -> bool:
    if path == "docs/openapi.json":
        return False
    if PROJECT_SKILL_METADATA_RE.fullmatch(path):
        return True
    ext = Path(path).suffix.lower()
    if path.startswith(DOC_PATH_PREFIXES) and ext in DOC_EXTENSIONS:
        return True
    if "/" not in path and ext == ".md":
        return True
    return False


def _git_changed_paths(repo_root: Path, base: str, head: str) -> list[str]:
    proc = subprocess.run(
        ["git", "diff", "--name-status", "-z", base, head],
        cwd=str(repo_root),
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip() or "git diff failed"
        raise RuntimeError(err)
    return parse_git_diff_nul(proc.stdout)


def select_specs(
    repo_root: Path,
    *,
    event: str,
    base: str | None = None,
    head: str | None = None,
    changed_paths: list[str] | None = None,
) -> SelectionResult:
    all_specs = available_e2e_specs(repo_root)
    if not all_specs:
        raise RuntimeError("No Playwright specs found under frontend/e2e")

    if event == "workflow_dispatch":
        return SelectionResult("full", all_specs, "workflow_dispatch runs full suite", [])

    if changed_paths is None:
        if not base or not head or ZERO_SHA_RE.match(base):
            return SelectionResult(
                "full",
                all_specs,
                "missing or zero base SHA; selecting full browser suite",
                [],
            )
        try:
            changed_paths = _git_changed_paths(repo_root, base, head)
        except Exception as exc:
            return SelectionResult(
                "full",
                all_specs,
                f"git diff unavailable ({exc}); selecting full browser suite",
                [],
            )

    if not changed_paths:
        return SelectionResult(
            "full",
            all_specs,
            "empty diff on non-manual event; conservatively selecting full suite",
            [],
        )

    if all(is_doc_only_path(path) for path in changed_paths):
        return SelectionResult(
            "none",
            [],
            "not selected: documentation-only",
            changed_paths,
        )

    all_spec_set = set(all_specs)
    selected: set[str] = set()
    for path in changed_paths:
        if is_doc_only_path(path):
            continue
        if any(part in path for part in FULL_SUITE_PATH_PARTS) or any(
            token in path for token in FULL_SUITE_TOKENS
        ):
            return SelectionResult(
                "full",
                all_specs,
                f"shared/critical path touched: {path}",
                changed_paths,
            )

        if path.startswith("frontend/e2e/") and path.endswith(".e2e.ts"):
            spec_name = Path(path).name
            if spec_name not in all_spec_set:
                return SelectionResult(
                    "full",
                    all_specs,
                    f"deleted or missing spec path: {path}",
                    changed_paths,
                )
            selected.add(spec_name)
            continue

        matched_domain = False
        for prefixes, specs in DOMAIN_SPEC_MAP:
            if any(path.startswith(prefix) for prefix in prefixes):
                selected.update(spec for spec in specs if spec in all_spec_set)
                matched_domain = True

        if not matched_domain:
            return SelectionResult(
                "full",
                all_specs,
                f"unmapped changed path conservatively triggers full suite: {path}",
                changed_paths,
            )

    if not selected:
        return SelectionResult(
            "full",
            all_specs,
            "no mapped specs matched; selecting full suite",
            changed_paths,
        )

    ordered = [spec for spec in all_specs if spec in selected]
    return SelectionResult(
        "selected",
        ordered,
        f"selected {len(ordered)} spec(s) for targeted domain changes",
        changed_paths,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[2],
    )
    parser.add_argument(
        "--event",
        choices=["push", "pull_request", "workflow_dispatch"],
        required=True,
    )
    parser.add_argument("--base", default="")
    parser.add_argument("--head", default="HEAD")
    parser.add_argument("--changed-files-nul", type=Path, default=None)
    parser.add_argument("--output-json", type=Path, default=None)
    parser.add_argument("--github-output", type=Path, default=None)
    args = parser.parse_args(argv)

    changed_override: list[str] | None = None
    if args.changed_files_nul is not None:
        changed_override = parse_git_diff_nul(args.changed_files_nul.read_bytes())

    result = select_specs(
        args.repo_root.resolve(),
        event=args.event,
        base=args.base,
        head=args.head,
        changed_paths=changed_override,
    )
    payload = {
        "mode": result.mode,
        "run_browser": result.mode != "none",
        "reason": result.reason,
        "specs": result.specs,
        "changed_paths": result.changed_paths,
    }
    text = json.dumps(payload, indent=2)
    print(text)
    if args.output_json is not None:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(text + "\n", encoding="utf-8")
    if args.github_output is not None:
        with args.github_output.open("a", encoding="utf-8") as fh:
            fh.write(f"mode={result.mode}\n")
            fh.write(f"run_browser={'true' if result.mode != 'none' else 'false'}\n")
            fh.write(f"reason={result.reason}\n")
            fh.write(f"specs_json={json.dumps(result.specs)}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
