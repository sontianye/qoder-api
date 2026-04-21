from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse


def anthropic_error(
    status_code: int,
    error_type: str,
    message: str,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"type": "error", "error": {"type": error_type, "message": message}},
    )


def bad_request(message: str) -> JSONResponse:
    return anthropic_error(400, "invalid_request_error", message)


def unauthorized(message: str = "Invalid API key") -> JSONResponse:
    return anthropic_error(401, "authentication_error", message)


def internal_error(message: str) -> JSONResponse:
    return anthropic_error(500, "api_error", message)


def timeout_error(message: str = "Request timed out") -> JSONResponse:
    return anthropic_error(504, "api_error", message)


async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    return internal_error(f"Unexpected error: {exc}")
