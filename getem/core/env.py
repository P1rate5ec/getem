"""Environment and local settings. Standard library only.

Every setting is read from GETEM_<NAME>; the angus-methods v2 name ANGUS_<NAME> is
still accepted as an alias (GETEM_* wins). Nothing here ever requires a cloud key.
"""

from __future__ import annotations

import os
import urllib.parse
from pathlib import Path

_ALIASES = {"GETEM_PLUGIN_PATH": ("ANGUS_METHODS_PLUGIN_PATH", "ANGUS_PLUGIN_PATH")}
LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


def getenv(name: str, default: str | None = None) -> str | None:
    """Read GETEM_X, falling back to the legacy ANGUS_X alias."""
    v = os.environ.get(name)
    if v:
        return v
    legacy = _ALIASES.get(name) or (("ANGUS_" + name[len("GETEM_"):],) if name.startswith("GETEM_") else ())
    for alt in legacy:
        v = os.environ.get(alt)
        if v:
            return v
    return default


def flag(name: str) -> bool:
    return (getenv(name) or "").strip().lower() in ("1", "true", "yes", "on")


def home() -> Path:
    """Data directory: GETEM_HOME, default ~/.local/share/getem."""
    return Path(getenv("GETEM_HOME") or os.path.join(
        os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "getem"))


def db_path() -> Path:
    """SQLite file: GETEM_DB, default <GETEM_HOME>/getem.db."""
    return Path(getenv("GETEM_DB") or home() / "getem.db")


def repo_root() -> Path:
    """The folder that holds the getem package (the checkout for an editable install)."""
    return Path(__file__).resolve().parents[2]


def _hosts(name: str) -> set[str]:
    return {h.strip().lower() for h in (getenv(name) or "").split(",") if h.strip()}


def net_allowed(url: str) -> tuple[bool, str]:
    """Per-host network switches. Loopback is always allowed.

    GETEM_OFFLINE=1        deny every non-loopback host
    GETEM_NET_DENY=a,b     deny these hosts (and their subdomains)
    GETEM_NET_ALLOW=a,b    if set, allow only these hosts (and their subdomains)
    """
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    if host in LOOPBACK_HOSTS:
        return True, ""
    if flag("GETEM_OFFLINE"):
        return False, "GETEM_OFFLINE is set"

    def match(hosts: set[str]) -> bool:
        return any(host == h or host.endswith("." + h) for h in hosts)

    if match(_hosts("GETEM_NET_DENY")):
        return False, f"host '{host}' is switched off by GETEM_NET_DENY"
    allow = _hosts("GETEM_NET_ALLOW")
    if allow and not match(allow):
        return False, f"host '{host}' is not in GETEM_NET_ALLOW"
    return True, ""
