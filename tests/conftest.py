import pytest


@pytest.fixture(autouse=True)
def _isolate(monkeypatch, tmp_path):
    """No real keys, no shared cache, no network connectors unless a test opts in."""
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OPENAI_BASE_URL", "GETEM_MODEL", "YOUTUBE_API_KEY", "SAM_API_KEY",
              "GETEM_ALLOW_CLOUD", "GETEM_CONTACT", "GETEM_OFFLINE", "GETEM_NET_DENY", "GETEM_NET_ALLOW"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("GETEM_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setenv("GETEM_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("GETEM_NO_OLLAMA", "1")  # never probe a real local server in tests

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
