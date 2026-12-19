"""Plugin registry with auto-discovery.

Tools are found in three places:
  1. every module in the getem.methods package;
  2. installed packages exposing the entry-point group "getem.methods";
  3. extra directories listed in GETEM_PLUGIN_PATH (os.pathsep-separated; the old name
     ANGUS_METHODS_PLUGIN_PATH is still accepted).
     Drop a .py file defining a Tool subclass there. These files are executed as
     trusted code, like any Python import.

A broken plugin never hides the others: failures are collected in registry.failures
and shown by 'getem list' and 'doctor'.
"""

from __future__ import annotations

import importlib
import importlib.util
import inspect
import os
import pkgutil
import sys
from importlib import metadata
from pathlib import Path
from types import ModuleType

from .base import Tool
from .env import getenv


class UnknownToolError(LookupError):
    pass


class Registry:
    def __init__(self) -> None:
        self._tools: dict[str, type[Tool]] = {}
        self._discovered = False
        self.failures: list[str] = []
        self.plugin_files: list[str] = []

    def register(self, cls: type[Tool]) -> type[Tool]:
        """Register a Tool subclass (usable as a decorator)."""
        slug = cls.spec.slug
        existing = self._tools.get(slug)
        if existing is not None and existing is not cls:
            raise ValueError(f"duplicate tool slug '{slug}' ({existing.__module__} vs {cls.__module__})")
        self._tools[slug] = cls
        return cls

    def _scan_module(self, mod: ModuleType, *, local_only: bool = True) -> None:
        for _, obj in inspect.getmembers(mod, inspect.isclass):
            if (issubclass(obj, Tool) and obj is not Tool and "spec" in obj.__dict__
                    and (not local_only or obj.__module__ == mod.__name__)):
                self.register(obj)

    def _safe(self, label: str, fn) -> None:
        try:
            fn()
        except Exception as e:
            self.failures.append(f"{label}: {type(e).__name__}: {e}")

    def discover(self, force: bool = False) -> "Registry":
        if self._discovered and not force:
            return self
        if force:
            self._tools.clear()
            self.failures.clear()
            self.plugin_files.clear()
        from .. import methods as tools_pkg

        for info in pkgutil.iter_modules(tools_pkg.__path__):
            if not info.name.startswith("_"):
                name = f"{tools_pkg.__name__}.{info.name}"
                self._safe(name, lambda n=name: self._scan_module(importlib.import_module(n)))
        try:
            eps = (list(metadata.entry_points(group="getem.methods"))
                   + list(metadata.entry_points(group="angus_methods.tools")))
        except Exception as e:  # pragma: no cover
            eps = []
            self.failures.append(f"entry points: {e}")
        for ep in eps:
            def load(ep=ep):
                obj = ep.load()
                if inspect.ismodule(obj):
                    self._scan_module(obj, local_only=False)
                else:
                    self.register(obj)
            self._safe(f"entry point {ep.name}", load)
        for d in filter(None, (getenv("GETEM_PLUGIN_PATH") or "").split(os.pathsep)):
            for path in sorted(Path(d).glob("*.py")):
                name = f"getem_plugin_{abs(hash(str(path.resolve())))}_{path.stem}"

                def load_file(path=path, name=name):
                    mod = sys.modules.get(name)
                    if mod is None:
                        spec = importlib.util.spec_from_file_location(name, path)
                        if not (spec and spec.loader):
                            raise ImportError(f"cannot load {path}")
                        mod = importlib.util.module_from_spec(spec)
                        sys.modules[name] = mod
                        spec.loader.exec_module(mod)
                    self._scan_module(mod)
                    self.plugin_files.append(str(path))
                self._safe(str(path), load_file)
        self._discovered = True
        return self

    def get(self, slug: str) -> Tool:
        self.discover()
        if slug not in self._tools:
            import difflib
            close = difflib.get_close_matches(slug, self._tools, n=3)
            hint = f" Did you mean: {', '.join(close)}?" if close else " Try 'getem list'."
            raise UnknownToolError(f"unknown tool '{slug}'.{hint}")
        return self._tools[slug]()

    def slugs(self) -> list[str]:
        self.discover()
        return sorted(self._tools)

    def all(self) -> list[Tool]:
        return [self.get(s) for s in self.slugs()]


registry = Registry()


def discover(force: bool = False) -> Registry:
    return registry.discover(force=force)
