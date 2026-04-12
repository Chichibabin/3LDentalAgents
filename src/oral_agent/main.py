from __future__ import annotations

import os

import uvicorn

from oral_agent.api import create_app
from oral_agent.config import load_settings
from oral_agent.ports import ensure_port_available

os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")


def main() -> None:
    settings = load_settings()
    ensure_port_available(settings.app.host, settings.app.port)
    uvicorn.run(create_app(settings), host=settings.app.host, port=settings.app.port, reload=False)


if __name__ == "__main__":
    main()
