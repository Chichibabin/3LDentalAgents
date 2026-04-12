from __future__ import annotations

import errno
import unittest
from unittest.mock import patch

from oral_agent.config import ConfigLoadError
from oral_agent.ports import ensure_port_available


class _FakeSocket:
    def __init__(self, bind_error=None):
        self.bind_error = bind_error

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def setsockopt(self, *args, **kwargs):
        return None

    def bind(self, address):
        if self.bind_error is not None:
            raise self.bind_error


class EnsurePortAvailableTestCase(unittest.TestCase):
    def test_permission_error_is_wrapped(self) -> None:
        with patch("socket.socket", return_value=_FakeSocket(PermissionError("denied"))):
            with self.assertRaises(ConfigLoadError):
                ensure_port_available("127.0.0.1", 7860)

    def test_address_in_use_is_wrapped(self) -> None:
        err = OSError(errno.EADDRINUSE, "already in use")
        with patch("socket.socket", return_value=_FakeSocket(err)):
            with self.assertRaises(ConfigLoadError):
                ensure_port_available("127.0.0.1", 7860)
