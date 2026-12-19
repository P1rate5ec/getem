"""Environment and local settings. Standard library only.

Every setting is read from GETEM_<NAME>; the angus-methods v2 name ANGUS_<NAME> is
still accepted as an alias (GETEM_* wins). Nothing here ever requires a cloud key.
"""

from __future__ import annotations

import os
import re
import stat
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


def local_allow_pairs() -> set[tuple[str, int]]:
    """The host:port pairs named in GETEM_NET_ALLOW_LOCAL, e.g. "localhost:11434,127.0.0.1:5000".

    This is the only way a loopback or private address may be contacted (see
    getem/core/http.py). An entry needs a host AND a port; anything else is ignored, so
    there is no wildcard and no "allow all local" spelling. Default: empty (deny)."""
    out: set[tuple[str, int]] = set()
    for item in (getenv("GETEM_NET_ALLOW_LOCAL") or "").split(","):
        m = re.fullmatch(r"\s*(\[[0-9a-fA-F:.]+\]|[A-Za-z0-9.\-]+):(\d{1,5})\s*", item)
        if m and 0 < int(m.group(2)) < 65536:
            out.add((m.group(1).strip("[]").lower(), int(m.group(2))))
    return out


def local_allowed(host: str | None, port: int | None) -> bool:
    return bool(host) and port is not None and ((host or "").strip("[]").lower(), int(port)) in local_allow_pairs()


def net_allowed(url: str) -> tuple[bool, str]:
    """Per-host network switches (names only). The loopback names pass these switches,
    but that alone does not let a request out: getem/core/http.py also resolves every
    host and refuses loopback and private addresses unless GETEM_NET_ALLOW_LOCAL names
    that exact host:port.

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


# -- owner-only files ---------------------------------------------------------------------
PRIVATE_DIR_MODE, PRIVATE_FILE_MODE = 0o700, 0o600
PERMISSION_FIXES: list[str] = []  # what harden_home() tightened in this process (shown by doctor)
_MAX_WALK = 20000


def _posix() -> bool:
    return os.name == "posix"


def make_private_dir(path: str | os.PathLike[str]) -> None:
    """Create a directory (and missing parents) for the owner only. An existing directory
    is left alone: call harden_home() to tighten the data directory."""
    p = Path(path)
    if p.is_dir():
        return
    if not p.parent.is_dir():
        make_private_dir(p.parent)
    try:
        os.mkdir(p, PRIVATE_DIR_MODE)
    except FileExistsError:
        return
    if _posix():
        os.chmod(p, PRIVATE_DIR_MODE)  # the umask can only take bits away, but be exact


def make_private_file(path: str | os.PathLike[str]) -> None:
    """Make sure a file exists with mode 600 (it is created empty if missing)."""
    if not _posix():
        Path(path).touch(exist_ok=True)
        return
    fd = os.open(path, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), PRIVATE_FILE_MODE)
    try:
        if stat.S_IMODE(os.fstat(fd).st_mode) != PRIVATE_FILE_MODE:
            os.fchmod(fd, PRIVATE_FILE_MODE)
    finally:
        os.close(fd)


def cache_dir() -> Path:
    """Cache directory: GETEM_CACHE_DIR, default ~/.cache/getem."""
    return Path(getenv("GETEM_CACHE_DIR") or os.path.join(
        os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "getem"))


def _is_ours(d: Path, markers: tuple[str, ...]) -> bool:
    """True when a directory is plainly getem's own, so tightening it cannot hurt anything
    else: owned by this user, not a symlink, not a shared (sticky) folder, not the user's
    home folder or one of its parents, and either named after getem or holding a getem file.
    GETEM_HOME=/tmp or GETEM_HOME=~ must never make getem chmod a shared folder."""
    try:
        st = os.lstat(d)
        if not stat.S_ISDIR(st.st_mode) or st.st_mode & stat.S_ISVTX or st.st_uid != os.geteuid():
            return False
        real, user_home = d.resolve(), Path.home().resolve()
        if real == user_home or real in user_home.parents or real == Path(real.anchor):
            return False
    except (OSError, RuntimeError):
        return False
    return "getem" in d.name.lower() or any((d / m).exists() for m in markers)


def _private_targets() -> list[tuple[Path, bool]]:
    """(path, is_dir) for everything that must be owner-only: GETEM_HOME, the token, the
    database and its SQLite side files (also when GETEM_DB points somewhere else), the
    feeds archive, and the cache folder (it holds prompts and fetched pages). Only these
    named things: nothing else in a folder is touched. Symlinks are never followed."""
    out: list[tuple[Path, bool]] = []

    def add(q: Path, is_dir: bool) -> None:
        if not q.is_symlink() and (q.is_dir() if is_dir else q.is_file()) and (q, is_dir) not in out:
            out.append((q, is_dir))

    root, db = home(), db_path()
    if _is_ours(root, ("api_token", "getem.db", "feeds")):
        add(root, True)
    add(root / "api_token", False)
    for q in (db, root / "getem.db"):
        for suffix in ("", "-wal", "-shm", "-journal"):
            add(Path(str(q) + suffix), False)
    feeds = root / "feeds"
    if feeds.is_dir() and not feeds.is_symlink():
        add(feeds, True)
        n = 0
        for base, dirs, files in os.walk(feeds, followlinks=False):
            for name in dirs:
                add(Path(base) / name, True)
            for name in files:
                add(Path(base) / name, False)
            n += len(dirs) + len(files)
            if n > _MAX_WALK:
                break
    cache = cache_dir()
    if _is_ours(cache, ()):
        add(cache, True)
    return out


def loose_permissions() -> list[dict[str, str]]:
    """Paths under getem's care that someone other than the owner can reach.
    Each item: {path, mode, want}. Always empty on a non-POSIX system."""
    if not _posix():
        return []
    out = []
    for q, is_dir in _private_targets():
        try:
            mode = stat.S_IMODE(os.lstat(q).st_mode)
        except OSError:
            continue
        if mode & 0o077:
            out.append({"path": str(q), "mode": f"{mode:04o}",
                        "want": f"{PRIVATE_DIR_MODE if is_dir else PRIVATE_FILE_MODE:04o}"})
    return out


def harden_home() -> list[dict[str, str]]:
    """Take group and other access away from everything loose_permissions() lists.
    Only bits are removed, never added. Returns what is still loose afterwards (for
    example a file owned by someone else)."""
    for item in loose_permissions():
        try:
            mode = stat.S_IMODE(os.lstat(item["path"]).st_mode)
            os.chmod(item["path"], mode & 0o700)
            note = f"{item['path']}: {item['mode']} -> {mode & 0o700:04o}"
            if note not in PERMISSION_FIXES and len(PERMISSION_FIXES) < 200:
                PERMISSION_FIXES.append(note)
        except OSError:
            pass
    return loose_permissions()


_HARDENED: set[str] = set()


def harden_home_once() -> None:
    """harden_home() the first time a process opens a given data folder (cheap afterwards)."""
    key = f"{home()}|{db_path()}"
    if key in _HARDENED:
        return
    _HARDENED.add(key)
    try:
        harden_home()
    except OSError:
        pass
