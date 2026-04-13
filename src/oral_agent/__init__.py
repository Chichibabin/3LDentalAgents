from __future__ import annotations

import ctypes
import importlib.util
import os
import site
import sys
from pathlib import Path
from typing import Any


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


def _shadow_broken_user_site_modules() -> None:
    """Prevent neo4j optional imports from loading broken user-local pandas/pyarrow."""
    raw_user_sites = [getattr(site, "USER_SITE", ""), getattr(site, "USER_BASE", "")]
    user_site_packages = site.getusersitepackages()
    if isinstance(user_site_packages, list):
        raw_user_sites.extend(user_site_packages)
    else:
        raw_user_sites.append(user_site_packages)
    user_sites = [str(Path(path).expanduser().resolve()) for path in raw_user_sites if path]

    for module_name in ("pandas", "pyarrow"):
        try:
            spec = importlib.util.find_spec(module_name)
        except (ImportError, ValueError):
            spec = None
        origin = getattr(spec, "origin", "") if spec else ""
        if origin:
            resolved_origin = str(Path(origin).expanduser().resolve())
            if any(resolved_origin.startswith(user_site) for user_site in user_sites):
                sys.modules.setdefault(module_name, None)


_shadow_broken_user_site_modules()
_preload_conda_runtime_libs()

__all__ = ["Settings", "build_graph", "load_settings", "run_turn"]


def __getattr__(name: str) -> Any:
    if name in {"Settings", "load_settings"}:
        from oral_agent.config import Settings, load_settings

        exports = {"Settings": Settings, "load_settings": load_settings}
        return exports[name]
    if name == "build_graph":
        from oral_agent.graph import build_graph

        return build_graph
    if name == "run_turn":
        from oral_agent.orchestration.runner import run_turn

        return run_turn
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
