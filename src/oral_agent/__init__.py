from __future__ import annotations

import ctypes
import os
from pathlib import Path


def _preload_conda_runtime_libs() -> None:
    """Prefer the active conda runtime libraries before stdlib C extensions load."""
    prefix = os.environ.get("CONDA_PREFIX")
    if not prefix:
        return

    lib_dir = Path(prefix) / "lib"
    if not lib_dir.exists():
        return

    existing_ld_path = os.environ.get("LD_LIBRARY_PATH", "")
    ld_parts = [part for part in existing_ld_path.split(":") if part]
    lib_dir_str = str(lib_dir)
    if lib_dir_str not in ld_parts:
        os.environ["LD_LIBRARY_PATH"] = ":".join([lib_dir_str, *ld_parts])

    for library_name in (
        "libstdc++.so.6",
        "libgcc_s.so.1",
        "libicui18n.so.78",
        "libicuuc.so.78",
        "libicudata.so.78",
    ):
        library_path = lib_dir / library_name
        if not library_path.exists():
            continue
        try:
            ctypes.CDLL(str(library_path), mode=ctypes.RTLD_GLOBAL)
        except OSError:
            continue


_preload_conda_runtime_libs()

from oral_agent.config import Settings, load_settings
from oral_agent.graph import build_graph
from oral_agent.orchestration.runner import run_turn

__all__ = ["Settings", "build_graph", "load_settings", "run_turn"]
