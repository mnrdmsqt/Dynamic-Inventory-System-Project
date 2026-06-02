"""
Audit-log middleware — records all write operations (POST / PUT / PATCH / DELETE)
to the audit_logs table.
"""

import json
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.database import AsyncSessionLocal
from app.models.audit_log import AuditLog
from app.services.auth_service import decode_token


WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


class AuditLogMiddleware(BaseHTTPMiddleware):
    """Log every write request to the audit_logs table."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)

        if request.method not in WRITE_METHODS:
            return response

        # Extract user_id from JWT (best-effort, None if unauthenticated)
        user_id = None
        auth_header = request.headers.get("authorization", "")
        if auth_header.startswith("Bearer "):
            try:
                payload = decode_token(auth_header.split(" ", 1)[1])
                user_id = payload.get("user_id")
            except Exception:
                pass

        # Read request body (cached by Starlette if already consumed)
        payload_data = None
        try:
            body = await request.body()
            if body:
                payload_data = json.loads(body)
        except Exception:
            payload_data = None

        # Write audit log in its own session
        try:
            async with AsyncSessionLocal() as session:
                log_entry = AuditLog(
                    user_id=user_id,
                    endpoint=str(request.url.path),
                    method=request.method,
                    payload=payload_data,
                    response_status=response.status_code,
                )
                session.add(log_entry)
                await session.commit()
        except Exception:
            pass  # audit logging should never break the request

        return response
