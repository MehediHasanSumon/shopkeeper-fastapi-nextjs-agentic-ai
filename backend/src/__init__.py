from __future__ import annotations

import os

import uvicorn

from .main import app

__all__ = ["app", "main"]


def main() -> None:
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run(
        "pulseai_backend.main:app",
        host=host,
        port=port,
        reload=True,
    )
