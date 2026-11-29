"""Start the stub API on an ephemeral port and print a JSON line with the base URL."""
from __future__ import annotations

import json
import os
import socket
import sys

import uvicorn

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import describe_backend, load_settings  # noqa: E402
from app.main import create_app  # noqa: E402


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def main() -> int:
    settings = load_settings()
    port = int(os.environ.get("CRM_E2E_PORT", "0") or 0) or free_port()
    app = create_app(settings)
    print(
        json.dumps(
            {
                "event": "listening",
                "port": port,
                "base_url": "http://127.0.0.1:%d" % port,
                "backend": describe_backend(settings.database_url),
            }
        ),
        flush=True,
    )
    uvicorn.run(app, host=settings.host, port=port, log_level="warning", access_log=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())