"""Entry point: Commerce API + MCP server in one app.

Run locally:
    .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
Then:
    GET  http://127.0.0.1:8000/health
    POST http://127.0.0.1:8000/api/eval/token   -> bearer token
    MCP  http://127.0.0.1:8000/mcp              (Streamable HTTP)
"""

import os

try:
    from .api import app, create_app
except ImportError:  # pragma: no cover
    from api import app, create_app

__all__ = ["app", "create_app"]


def main():
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))


if __name__ == "__main__":
    main()
