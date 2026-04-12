from __future__ import annotations

import errno
import socket

from .config import ConfigLoadError


def ensure_port_available(host: str, port: int) -> None:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind((host, port))
    except PermissionError as exc:
        raise ConfigLoadError(
            f"Unable to validate whether {host}:{port} is available in the current environment. "
            "Please rerun in an environment that permits socket binding, or choose another port manually."
        ) from exc
    except OSError as exc:
        if exc.errno == errno.EADDRINUSE:
            raise ConfigLoadError(
                f"Port {port} on host {host} is already in use. Please update app.port in config.local.yaml."
            ) from exc
        raise ConfigLoadError(f"Unable to validate port {host}:{port}: {exc}") from exc
