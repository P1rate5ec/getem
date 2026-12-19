import pytest


@pytest.fixture(autouse=True)
def _isolate(monkeypatch, tmp_path):
    """No real keys, no shared cache, no network connectors unless a test opts in."""
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OPENAI_BASE_URL", "GETEM_MODEL", "YOUTUBE_API_KEY", "SAM_API_KEY",
              "GETEM_ALLOW_CLOUD", "GETEM_CONTACT", "GETEM_OFFLINE", "GETEM_NET_DENY", "GETEM_NET_ALLOW",
              "GETEM_NET_ALLOW_LOCAL"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("GETEM_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setenv("GETEM_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("GETEM_NO_OLLAMA", "1")  # never probe a real local server in tests

    # The store rejects dates in the future. Fixtures carry fixed dates (late 2026, early 2027),
    # so pin the store's clock after them: the suite gives the same answer on any day.
    import datetime
    import getem.store as store_mod
    monkeypatch.setattr(store_mod, "today", lambda: datetime.date(2027, 6, 30))

    def no_network(*a, **k):
        raise AssertionError("tests must not touch the network")
    import getem.connectors as con
    monkeypatch.setattr(con, "request", no_network)

    # Second guard: anything that reaches the shared HTTP client may only talk to loopback
    # (the tests' own fake servers).
    import urllib.parse
    import getem.core.http as http
    real = http._urlopen

    def loopback_only(req, *a, **k):
        url = req.full_url if hasattr(req, "full_url") else str(req)
        host = urllib.parse.urlsplit(url).hostname
        if host not in ("127.0.0.1", "localhost", "::1"):
            raise AssertionError(f"tests must not touch the network: {url}")
        return real(req, *a, **k)
    monkeypatch.setattr(http, "_urlopen", loopback_only)


def allow_local_port(monkeypatch, port, hosts=("127.0.0.1", "localhost")):
    """Name host:port pairs in GETEM_NET_ALLOW_LOCAL for the rest of one test.

    getem refuses loopback and private addresses unless GETEM_NET_ALLOW_LOCAL names the
    exact host:port (product default: empty). A test that runs its own fake server opens
    that one port explicitly with this helper or the allow_local fixture; nothing else on
    the machine becomes reachable."""
    import os
    have = [x for x in os.environ.get("GETEM_NET_ALLOW_LOCAL", "").split(",") if x]
    monkeypatch.setenv("GETEM_NET_ALLOW_LOCAL", ",".join(dict.fromkeys(have + [f"{h}:{port}" for h in hosts])))


@pytest.fixture
def allow_local(monkeypatch):
    """allow_local(port): let getem's HTTP client reach 127.0.0.1:<port> in this test."""
    return lambda port, hosts=("127.0.0.1", "localhost"): allow_local_port(monkeypatch, port, hosts)
