import logging
import shutil
import subprocess
import sys

import uvicorn
from fastapi import FastAPI

from qoder_api.config import settings
from qoder_api.errors import global_exception_handler
from qoder_api.routes import messages, tokens

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    app = FastAPI(
        title="qoder-api",
        description="Anthropic-compatible proxy for qodercli",
        version="0.1.0",
        docs_url="/docs",
    )

    # routers
    app.include_router(messages.router)
    app.include_router(tokens.router)

    # global error handler
    app.add_exception_handler(Exception, global_exception_handler)

    @app.get("/health")
    async def health() -> dict:
        return {"status": "ok"}

    return app


def _check_startup() -> None:
    """Validate environment before accepting requests."""
    # qodercli binary
    path = shutil.which(settings.qodercli_path) or settings.qodercli_path
    if not shutil.which(path):
        logger.error("qodercli not found at '%s'. Install it first.", settings.qodercli_path)
        sys.exit(1)

    try:
        result = subprocess.run(
            [settings.qodercli_path, "--version"],
            capture_output=True, text=True, timeout=5,
        )
        version = result.stdout.strip() or result.stderr.strip()
        logger.info("qodercli found: %s", version)
    except Exception as e:
        logger.warning("Could not get qodercli version: %s", e)

    # PAT token
    if not settings.qoder_pat:
        logger.error(
            "QODER_PERSONAL_ACCESS_TOKEN is not set. "
            "qodercli will likely fail to authenticate."
        )
        sys.exit(1)

    # optional API key warning
    if not settings.api_key:
        logger.warning("API_KEY not set — proxy is running without authentication.")


app = create_app()


def cli() -> None:
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    _check_startup()
    uvicorn.run(
        "qoder_api.main:app",
        host=settings.host,
        port=settings.port,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    cli()
