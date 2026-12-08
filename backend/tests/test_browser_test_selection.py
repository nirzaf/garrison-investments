"""Tests for conservative CI browser-test selection."""

from __future__ import annotations

from pathlib import Path

from scripts.select_browser_tests import (
    available_e2e_specs,
    parse_git_diff_nul,
    select_specs,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_METADATA_PATH = ".agents/skills/garrisons-release-engineer/agents/openai.yaml"


def test_parse_git_diff_nul_includes_both_sides_of_rename_and_deletions() -> None:
    payload = (
        b"R100\x00docs/OLD.md\x00frontend/src/pages/documents/DocumentsPage.tsx\x00"
        b"D\x00frontend/src/components/shared/Dialog.tsx\x00"
        b"M\x00backend/app/services/import_service.py\x00"
    )
    paths = parse_git_diff_nul(payload)
    assert paths == [
        "docs/OLD.md",
        "frontend/src/pages/documents/DocumentsPage.tsx",
        "frontend/src/components/shared/Dialog.tsx",
        "backend/app/services/import_service.py",
    ]


def test_documentation_only_change_returns_explicit_not_selected_reason() -> None:
    result = select_specs(
        REPO_ROOT,
        event="push",
        changed_paths=["README.md", "docs/OPERATIONS_AND_DEPLOYMENT.md", "docs/archive/OLD.md"],
    )
    assert result.mode == "none"
    assert result.specs == []
    assert result.reason == "not selected: documentation-only"


def test_project_skill_metadata_is_documentation_only() -> None:
    result = select_specs(
        REPO_ROOT,
        event="push",
        changed_paths=["docs/OPERATIONS_AND_DEPLOYMENT.md", SKILL_METADATA_PATH],
    )
    assert result.mode == "none"
    assert result.specs == []
    assert result.reason == "not selected: documentation-only"


def test_project_skill_metadata_does_not_override_other_paths() -> None:
    change = "frontend/e2e/reliability-accessibility.e2e.ts"
    result = select_specs(REPO_ROOT, event="push", changed_paths=[SKILL_METADATA_PATH, change])
    assert result.mode == "selected"
    assert result.specs == ["reliability-accessibility.e2e.ts"]

    for path in [
        ".agents/skills/garrisons-release-engineer/agents/other.yaml",
        ".agents/skills/unknown/agents/openai.yaml",
        ".github/workflows/ci.yml",
        "docs/openapi.json",
        "frontend/public/sw.js",
    ]:
        result = select_specs(REPO_ROOT, event="push", changed_paths=[SKILL_METADATA_PATH, path])
        assert result.mode == "full", path
        assert result.specs == available_e2e_specs(REPO_ROOT)


def test_openapi_doc_change_falls_back_to_full_suite() -> None:
    result = select_specs(REPO_ROOT, event="push", changed_paths=["docs/openapi.json"])
    assert result.mode == "full"
    assert result.specs == available_e2e_specs(REPO_ROOT)


def test_missing_or_zero_base_or_workflow_dispatch_selects_full_suite() -> None:
    all_specs = available_e2e_specs(REPO_ROOT)
    assert select_specs(REPO_ROOT, event="workflow_dispatch").specs == all_specs
    assert (
        select_specs(REPO_ROOT, event="push", base="0" * 40, head="abc123").mode == "full"
    )
    assert select_specs(REPO_ROOT, event="push", base="nonexistent-sha", head="HEAD").mode == "full"


def test_unknown_path_or_shared_client_dependency_falls_back_to_full_suite() -> None:
    all_specs = available_e2e_specs(REPO_ROOT)
    for path in [
        "backend/requirements.lock",
        "frontend/package-lock.json",
        "frontend/public/sw.js",
        "frontend/src/api/client.ts",
        "frontend/src/components/shared/Dialog.tsx",
        "frontend/src/pages/notifications/NotificationsPage.tsx",
        "frontend/src/pages/admin/AuditLogPage.tsx",
        "backend/app/services/auth_service.py",
        "unknown/new_tooling/script.py",
    ]:
        result = select_specs(REPO_ROOT, event="push", changed_paths=[path])
        assert result.mode == "full", path
        assert result.specs == all_specs


def test_frontend_package_toolchain_changes_always_run_all_browser_specs() -> None:
    paths = parse_git_diff_nul(b"D\x00frontend/package-lock.json\x00A\x00frontend/bun.lock\x00")
    paths += ["frontend/package.json", "frontend/bunfig.toml", "frontend/.bun-version"]
    for path in paths:
        result = select_specs(REPO_ROOT, event="push", changed_paths=[path])
        assert result.mode == "full"
        assert result.specs == available_e2e_specs(REPO_ROOT)
        assert result.reason == f"shared/critical path touched: {path}"


def test_rename_out_of_shared_directory_triggers_full_suite_via_old_path() -> None:
    payload = b"R100\x00frontend/src/components/shared/Legacy.tsx\x00docs/ARCHIVED.md\x00"
    paths = parse_git_diff_nul(payload)
    result = select_specs(REPO_ROOT, event="push", changed_paths=paths)
    assert result.mode == "full"


def test_backend_domain_changes_select_browser_consumers() -> None:
    catalogue_result = select_specs(
        REPO_ROOT, event="push", changed_paths=["backend/app/api/v1/inventory.py"]
    )
    assert catalogue_result.mode == "selected"
    assert "inventory-catalogue.e2e.ts" in catalogue_result.specs
    catalogue_client_result = select_specs(
        REPO_ROOT, event="push", changed_paths=["frontend/src/api/inventory.ts"]
    )
    assert catalogue_client_result.mode == "selected"
    assert "inventory-catalogue.e2e.ts" in catalogue_client_result.specs

    doc_result = select_specs(
        REPO_ROOT, event="push", changed_paths=["backend/app/services/supplier_service.py"]
    )
    assert doc_result.mode == "selected"
    assert set(doc_result.specs) == {
        "finance-workflows.e2e.ts",
        "media-documents.e2e.ts",
        "offline-isolation.e2e.ts",
        "quotations.e2e.ts",
        "reliability-accessibility.e2e.ts",
    }

    imp_result = select_specs(
        REPO_ROOT, event="push", changed_paths=["backend/app/services/import_service.py"]
    )
    assert imp_result.mode == "selected"
    assert set(imp_result.specs) == {
        "import-workflow.e2e.ts",
        "inventory-registration-correction.e2e.ts",
        "materials-analytics.e2e.ts",
        "project-setup.e2e.ts",
    }

    hr_result = select_specs(
        REPO_ROOT, event="push", changed_paths=["frontend/src/pages/hr/HREmployeePicker.tsx"]
    )
    assert hr_result.mode == "selected"
    assert "business-roles.e2e.ts" in hr_result.specs
    assert "hr-dropdowns.e2e.ts" in hr_result.specs


def test_deleted_or_directly_changed_spec_handled_conservatively() -> None:
    direct = select_specs(
        REPO_ROOT, event="push", changed_paths=["frontend/e2e/reliability-accessibility.e2e.ts"]
    )
    assert direct.mode == "selected"
    assert direct.specs == ["reliability-accessibility.e2e.ts"]

    deleted = select_specs(
        REPO_ROOT, event="push", changed_paths=["frontend/e2e/does-not-exist.e2e.ts"]
    )
    assert deleted.mode == "full"
