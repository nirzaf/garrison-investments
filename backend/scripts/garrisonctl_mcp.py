"""Local read-only MCP tools using the authenticated Garrisons CLI transport."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from collections.abc import Callable
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any, Literal
from uuid import UUID

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from scripts import garrisonctl_auth, garrisonctl_documents, garrisonctl_hr, garrisonctl_support
from scripts.garrisonctl import DEFAULT_URL, VERSION, public_envelope
from scripts.garrisonctl_common import CONFLICT, CLIError, Context, normalize_url

Realm = Literal["business", "support"]


class Inputs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DocumentInputs(Inputs):
    document_id: UUID = Field(description="Exact authorized document UUID.")


class OfferInputs(Inputs):
    offer_id: UUID = Field(description="Exact recruitment offer UUID.")


class LeaveInputs(Inputs):
    request_id: UUID = Field(description="Leave request UUID in your assigned review scope.")


class QuotationInputs(Inputs):
    quotation_id: UUID = Field(description="Exact quotation UUID in your allowed scope.")


class VersionInputs(QuotationInputs):
    limit: Annotated[int, Field(strict=True, ge=1, le=50)] = 25
    offset: Annotated[int, Field(strict=True, ge=0, le=10000)] = 0


def _fields(row: Any, names: str) -> dict[str, Any]:
    if not isinstance(row, dict):
        raise TypeError("Expected a portal record")
    return {key: row[key] for key in names.split() if key in row}


def _document(ctx: Context, args: DocumentInputs) -> dict[str, Any]:
    row = garrisonctl_documents.document_status(ctx, str(args.document_id))
    row.pop("title", None)
    return row


def _offer(ctx: Context, args: OfferInputs) -> dict[str, Any]:
    return _fields(
        garrisonctl_hr.offer_status(ctx, str(args.offer_id)),
        "id status version_number valid_until updated_at allowed_actions document_version_id",
    )


def _leave(ctx: Context, args: LeaveInputs) -> dict[str, Any]:
    row = ctx.request("GET", f"/api/v1/hr/leave/requests/{args.request_id}/decision")
    if not isinstance(row, dict) or row.get("id") != str(args.request_id):
        raise CLIError("The portal returned a different leave request.", CONFLICT)
    return _fields(row, "id status record_revision approval_route route_status allowed_actions")


def _employee_data_quality(ctx: Context, _: Inputs) -> dict[str, Any]:
    row = garrisonctl_hr.employee_data_quality(ctx, limit=1, offset=0)
    return {"total": row.total, "issue_counts": row.issue_counts.model_dump()}


def _quotation(ctx: Context, args: QuotationInputs) -> dict[str, Any]:
    return _fields(
        garrisonctl_documents.quotation_status(ctx, str(args.quotation_id)),
        "id status record_revision can_edit",
    )


def _versions(ctx: Context, args: VersionInputs) -> dict[str, Any]:
    return garrisonctl_documents.quotation_versions(
        ctx, str(args.quotation_id), args.limit, args.offset
    )


def _recovery(ctx: Context, _: Inputs) -> dict[str, Any]:
    row = garrisonctl_support.recovery_status(ctx)
    catalog, progress = row["catalog"], row["progress"]
    return {
        "busy": row["busy"],
        "catalog_checked_at": catalog["checked_at"] if catalog is not None else None,
        "isolated_target_configured": bool(catalog and catalog["isolated_restore"]),
        "verified_restore_points": [
            _fields(point, "backup_set_id manifest_sha256 snapshot_at published_at")
            for point in (catalog["points"] if catalog is not None else [])
        ],
        "progress": _fields(progress, "command_id stage failed updated_at") if progress else None,
        "confirm_in": "Super Admin → Recovery → Backup & Restore",
    }


@dataclass(frozen=True)
class Tool:
    description: str
    inputs: type[Inputs]
    read: Callable[[Context, Any], dict[str, Any]]


def _business_session(ctx: Context, _: Inputs) -> dict[str, Any]:
    ctx.identity()
    return {"authenticated": True, "realm": "business"}


def _technical_session(ctx: Context, _: Inputs) -> dict[str, Any]:
    result = garrisonctl_support.company_context(ctx)
    return {
        "authenticated": True,
        "realm": "support",
        "recovery_available": any(
            row["key"] == "recovery_operations" and row["enabled"] is True
            for row in result["features"]
        ),
    }


BUSINESS_TOOLS = {
    "garrisons_session": Tool(
        "Check the configured business session against the portal.", Inputs, _business_session
    ),
    "garrisons_document_status": Tool(
        "Read an authorized document's version statuses, archive availability and actions. "
        "The tool does not download or recover files.",
        DocumentInputs,
        _document,
    ),
    "garrisons_hr_offer_status": Tool(
        "Read the current recruitment offer version and the actions projected by the server. "
        "Use the existing CLI or HR portal for changes.",
        OfferInputs,
        _offer,
    ),
    "garrisons_hr_leave_review_status": Tool(
        "Read the authorized review state, route and revision for one leave request.",
        LeaveInputs,
        _leave,
    ),
    "garrisons_hr_data_quality_summary": Tool(
        "Read counts of employee data-quality issues if authorized for sensitive HR records. "
        "The result contains no employee records.",
        Inputs,
        _employee_data_quality,
    ),
    "garrisons_quotation_status": Tool(
        "Read an authorized quotation's status, revision and edit availability.",
        QuotationInputs,
        _quotation,
    ),
    "garrisons_quotation_versions": Tool(
        "List retained PDF version metadata for an authorized quotation.",
        VersionInputs,
        _versions,
    ),
}
SUPPORT_TOOLS = {
    "garrisons_session": Tool(
        "Check the configured technical sign-in and the server's recovery availability.",
        Inputs,
        _technical_session,
    ),
    "garrisons_recovery_status": Tool(
        "Read approved SharePoint restore points and runner progress as the sole operator. "
        "Use Super Admin → Recovery → Backup & Restore to confirm and run backup or restore.",
        Inputs,
        _recovery,
    ),
}


def _result(
    tool: Tool,
    arguments: dict[str, Any],
    opts: argparse.Namespace,
    origin: str,
    *,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    try:
        validated = tool.inputs.model_validate(arguments)
    except ValidationError:
        return {
            "outcome": "error",
            "errors": [{"message": "Invalid tool arguments."}],
            "data": None,
            "request_id": None,
        }
    with ExitStack() as stack:
        client = stack.enter_context(
            httpx.Client(
                base_url=origin,
                timeout=15,
                follow_redirects=False,
                trust_env=False,
                transport=transport,
            )
        )
        ctx = Context(client, origin, opts.realm, garrisonctl_auth.Session(opts, stack, origin))
        try:
            result, errors = tool.read(ctx, validated), []
        except CLIError as error:
            result, errors = None, [{"message": str(error), "details": error.details}]
        except (OSError, KeyError, TypeError, ValueError, httpx.HTTPError):
            result, errors = None, [{"message": "The tool could not verify the portal response."}]
        return public_envelope(
            {
                "outcome": "error" if errors else "success",
                "data": result,
                "errors": errors,
                "request_id": ctx.request_id,
            },
            ctx.secrets,
        )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--realm", choices=("business", "support"), default="business")
    parser.add_argument("--base-url", help="Fixed business API origin")
    parser.add_argument("--session-file", type=Path, help="Private CLI session file")
    parser.add_argument("--token-file", type=Path, help="Private short-lived business token file")
    return parser


def _origin(opts: argparse.Namespace) -> str:
    if opts.realm == "support":
        if opts.base_url or opts.token_file:
            raise CLIError("Technical tools require the dedicated support origin and CLI session.")
        return garrisonctl_support.ORIGIN
    origin = normalize_url(opts.base_url or os.getenv("GARRISON_API_BASE_URL") or DEFAULT_URL)
    if origin == garrisonctl_support.ORIGIN:
        raise CLIError("Use the support realm for the dedicated technical origin.")
    return origin


def build_server(opts: argparse.Namespace, *, transport: httpx.BaseTransport | None = None):
    from mcp.server import Server
    from mcp.types import CallToolResult, TextContent, ToolAnnotations
    from mcp.types import Tool as MCPTool

    origin = _origin(opts)
    tools = SUPPORT_TOOLS if opts.realm == "support" else BUSINESS_TOOLS
    server = Server("garrisons", version=VERSION)

    @server.list_tools()
    async def list_tools() -> list[MCPTool]:
        return [
            MCPTool(
                name=name,
                description=tool.description,
                inputSchema=tool.inputs.model_json_schema(),
                annotations=ToolAnnotations(
                    readOnlyHint=True,
                    destructiveHint=False,
                    idempotentHint=True,
                    openWorldHint=True,
                ),
            )
            for name, tool in tools.items()
        ]

    @server.call_tool(validate_input=False)
    async def call_tool(name: str, arguments: dict[str, Any]) -> CallToolResult:
        tool = tools.get(name)
        if tool is None:
            result = {
                "outcome": "error",
                "data": None,
                "errors": [{"message": "This tool is unavailable for the configured realm."}],
            }
        else:
            result = await asyncio.to_thread(
                _result, tool, arguments, opts, origin, transport=transport
            )
        return CallToolResult(
            isError=result["outcome"] == "error",
            structuredContent=result,
            content=[TextContent(type="text", text=json.dumps(result, ensure_ascii=False))],
        )

    return server


async def _serve(opts: argparse.Namespace) -> None:
    from mcp.server.stdio import stdio_server

    server = build_server(opts)
    async with stdio_server() as (reader, writer):
        await server.run(reader, writer, server.create_initialization_options())


def main() -> None:
    try:
        asyncio.run(_serve(build_parser().parse_args()))
    except CLIError as error:
        raise SystemExit(str(error)) from None
    except ModuleNotFoundError as error:
        if error.name == "mcp":
            print("Install the optional Garrisons MCP lock before launching.", file=sys.stderr)
            raise SystemExit(2) from None
        raise


if __name__ == "__main__":
    main()
