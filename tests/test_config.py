from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from oral_agent.config import ConfigLoadError, load_settings

VALID_CONFIG = """
llm:
  provider: dashscope
  api_key: \"sk-test-key\"
  base_url: \"https://dashscope.aliyuncs.com/compatible-mode/v1\"
  model: \"qwen-plus\"

app:
  host: \"127.0.0.1\"
  port: 7860
  debug: true
"""


class LoadSettingsTestCase(unittest.TestCase):
    def write_config(self, content: str) -> Path:
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        path = Path(temp_dir.name) / "config.local.yaml"
        path.write_text(content, encoding="utf-8")
        return path

    def test_load_settings_success(self) -> None:
        settings = load_settings(self.write_config(VALID_CONFIG))
        self.assertEqual(settings.llm.provider, "dashscope")
        self.assertEqual(settings.app.port, 7860)

    def test_missing_config_raises_clear_error(self) -> None:
        missing_path = Path(tempfile.gettempdir()) / "missing-config.local.yaml"
        if missing_path.exists():
            missing_path.unlink()
        with self.assertRaises(ConfigLoadError):
            load_settings(missing_path)

    def test_invalid_base_url_fails_validation(self) -> None:
        config_path = self.write_config(VALID_CONFIG.replace("https://dashscope.aliyuncs.com/compatible-mode/v1", "dashscope"))
        with self.assertRaises(ConfigLoadError):
            load_settings(config_path)
