from __future__ import annotations

import os

import uvicorn


def run() -> None:
    uvicorn.run(
        "tjsp_api.app:app",
        host=os.getenv("TJSP_API_HOST", "127.0.0.1"),
        port=int(os.getenv("TJSP_API_PORT", "8000")),
        reload=os.getenv("TJSP_API_RELOAD", "").lower() in {"1", "true", "yes"},
    )


if __name__ == "__main__":
    run()
