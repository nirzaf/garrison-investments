import os
import re
from uuid import UUID

import structlog
from fastapi import Request, Response

from app.database import AsyncSessionLocal
from app.observability.context import bind_log_context
from app.services.audit_service import AuditService
from app.utils.exceptions import AppException
from app.utils.request import get_client_ip
from app.utils.security import decode_access_token

logger = structlog.get_logger("app.middleware.audit")

_SKIPPED_PATHS = {"/health", "/health/readiness"}
_GIT_SHA_RE = re.compile(r"^[a-f0-9]{40}$")
_SAFE_ERROR_CODE_RE = re.compile(r"^[A-Z0-9_]{1,64}$")
_SAFE_ROUTE_TEMPLATE_RE = re.compile(r"^[/A-Za-z0-9_{}.-]{1,255}$")


def _client_ip(request: Request) -> str | None:
    return get_client_ip(request)


def _authenticated_user_id(request: Request) -> UUID | None:
    authorization = request.headers.get("Authorization")
    if not authorization:
        return None

    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        return None

    try:
        payload = decode_access_token(token)
    except AppException:
        return None

    subject = payload.get("sub")
    return UUID(subject) if subject else None


async def audit_authenticated_request(request: Request, response: Response) -> None:
    if request.url.path in _SKIPPED_PATHS or (
        not request.url.path.startswith("/api/") and not request.url.path.startswith("/health")
    ):
        return

    user_id = _authenticated_user_id(request)
    bind_log_context(
        user_id=str(user_id) if user_id else None,
        ip_address=_client_ip(request),
        endpoint=request.url.path,
        method=request.method,
    )

    severity = (
        "ERROR"
        if response.status_code >= 500
        else "WARNING"
        if response.status_code >= 400
        else "INFO"
    )
    route_context = request.scope.get("fastapi", {}).get("effective_route_context")
    route_context = route_context or request.scope.get("route")
    route_template = getattr(route_context, "path", "unmatched")
    if not isinstance(route_template, str) or not _SAFE_ROUTE_TEMPLATE_RE.fullmatch(route_template):
        route_template = "unmatched"
    diagnostic_fields: dict[str, str] = {}
    if response.status_code >= 400:
        raw_code = getattr(request.state, "diagnostic_error_code", None)
        raw_sha = str(getattr(request.state, "diagnostic_release_sha", "")).strip().lower()
        if not _GIT_SHA_RE.fullmatch(raw_sha):
            raw_sha = os.environ.get("APP_COMMIT_SHA", "").strip().lower()
        diagnostic_fields = {
            "error_code": (
                raw_code if isinstance(raw_code, str) and _SAFE_ERROR_CODE_RE.fullmatch(raw_code)
                else "HTTP_ERROR"
            ),
            "route_template": route_template,
            "release_sha": raw_sha if _GIT_SHA_RE.fullmatch(raw_sha) else "unknown",
        }

    try:
        async with AsyncSessionLocal() as session:
            await AuditService(session).record(
                action="http.request",
                event_type="api_request",
                severity=severity,
                user_id=user_id,
                entity_type="request",
                ip_address=_client_ip(request),
                endpoint=request.url.path,
                http_method=request.method,
                status_code=response.status_code,
                user_agent=request.headers.get("User-Agent"),
                comments=f"{request.method} {request.url.path} -> {response.status_code}",
                context_payload={
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": response.status_code,
                    "request_id": getattr(request.state, "request_id", None),
                    "session_id": getattr(request.state, "session_id", None),
                    **diagnostic_fields,
                },
            )
            await session.commit()
    except Exception:
        logger.warning(
            "request_audit_failed",
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
        )
