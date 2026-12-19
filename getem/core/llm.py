"""Pluggable LLM providers. The default is local-first: Ollama if it is running,
otherwise the offline mock. Cloud providers are used only when asked for by name
(--provider anthropic / openai) or when GETEM_ALLOW_CLOUD=1 is set.

- OllamaProvider: local Ollama through its OpenAI-compatible endpoint
  (GETEM_OLLAMA_URL, default http://localhost:11434/v1; model GETEM_MODEL or qwen3).

- AnthropicProvider: native Claude Messages API. Structured JSON output through
  output_config.format (JSON Schema), prompt caching on the system prompt, usage
  and cost tracking. Opt-in only.
- OpenAICompatibleProvider: any /chat/completions endpoint (OpenAI, OpenRouter,
  vLLM, Ollama, LM Studio). json_schema structured output where supported. No API
  key needed for local endpoints.
- MockProvider: deterministic and offline; returns schema-shaped data so every
  pipeline runs in tests.

All real providers share: retries with backoff and Retry-After, timeouts, an
on-disk response cache (GETEM_CACHE_DIR, disable with --no-cache or
GETEM_NO_CACHE=1), and normalised LLMError failures.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from . import schema as jsonschema
from .env import flag, getenv
from .http import DiskCache, HTTPError, local_service, request


class LLMError(RuntimeError):
    pass


# Approximate list prices, USD per million tokens (input, output). Estimates for the
# cost line in reports only; check your provider's current pricing.
PRICES: dict[str, tuple[float, float]] = {
    "opus": (5.0, 25.0),
    "sonnet": (3.0, 15.0),
    "haiku": (1.0, 5.0),
    "gpt-5-mini": (0.25, 2.0),
    "gpt-5": (1.25, 10.0),
    "gpt-4o-mini": (0.15, 0.6),
}


def estimate_cost(model: str, tokens_in: int, tokens_out: int) -> float | None:
    for key, (pi, po) in PRICES.items():
        if key in model:
            return round(tokens_in / 1e6 * pi + tokens_out / 1e6 * po, 5)
    return None


@dataclass
class LLMResponse:
    text: str
    data: Any = None  # parsed JSON when a schema / json_mode was requested
    model: str = ""
    provider: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    finish_reason: str = ""
    latency_s: float = 0.0
    cached: bool = False
    schema_errors: list[str] = field(default_factory=list)

    @property
    def cost_usd(self) -> float | None:
        return 0.0 if self.cached else estimate_cost(self.model, self.input_tokens, self.output_tokens)

    def to_dict(self) -> dict[str, Any]:
        return {
            "model": self.model, "provider": self.provider, "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens, "cache_read_tokens": self.cache_read_tokens,
            "finish_reason": self.finish_reason, "latency_s": round(self.latency_s, 2),
            "cached": self.cached, "cost_usd": self.cost_usd,
        }


_FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.S)


def parse_json(text: str) -> Any:
    """Parse JSON, tolerating code fences and leading/trailing prose."""
    if text is None:
        raise ValueError("empty response")
    t = text.strip()
    m = _FENCE.match(t)
    if m:
        t = m.group(1)
    try:
        return json.loads(t)
    except ValueError:
        start = min([i for i in (t.find("{"), t.find("[")) if i >= 0], default=-1)
        end = max(t.rfind("}"), t.rfind("]"))
        if start >= 0 and end > start:
            return json.loads(t[start:end + 1])
        raise


class LLMProvider(ABC):
    name = "base"
    remote = True

    def __init__(self, *, model: str | None = None, cache: bool = True, max_tokens: int = 8000,
                 timeout: float = 180, retries: int = 3, **_: Any) -> None:
        self.model = model or ""
        self.max_tokens = max_tokens
        self.timeout = timeout
        self.retries = retries
        self._cache = DiskCache("llm", enabled=cache)

    def complete(self, prompt: str, *, system: str = "", json_mode: bool = False,
                 schema: dict[str, Any] | None = None, step: str = "",
                 max_tokens: int | None = None) -> LLMResponse:
        """Return an LLMResponse. Results are cached on disk by content hash."""
        mt = max_tokens or self.max_tokens
        key = DiskCache.key(self.name, self.model, system, prompt, schema, json_mode, mt)
        hit = self._cache.get(key) if self.remote else None
        if hit:
            r = LLMResponse(**{k: v for k, v in hit.items() if k in LLMResponse.__dataclass_fields__})
            r.cached = True
            return r
        t0 = time.monotonic()
        r = self._complete(prompt, system=system, json_mode=json_mode or bool(schema),
                           schema=schema, step=step, max_tokens=mt)
        r.latency_s = time.monotonic() - t0
        r.provider = self.name
        if json_mode or schema:
            try:
                r.data = parse_json(r.text)
            except (ValueError, TypeError) as e:
                r.schema_errors = [f"invalid JSON: {e}"]
            else:
                if schema:
                    r.schema_errors = jsonschema.validate(r.data, schema)
        if self.remote and not r.schema_errors and r.finish_reason not in ("length", "max_tokens"):
            self._cache.set(key, {k: getattr(r, k) for k in LLMResponse.__dataclass_fields__})
        return r

    @abstractmethod
    def _complete(self, prompt: str, *, system: str, json_mode: bool,
                  schema: dict[str, Any] | None, step: str, max_tokens: int) -> LLMResponse:
        ...


class MockProvider(LLMProvider):
    """Deterministic offline provider. Accepts and ignores provider kwargs (model, ...)."""

    name = "mock"
    remote = False

    def __init__(self, **kw: Any) -> None:
        super().__init__(**{**kw, "cache": False})
        self.model = "mock"
        self.calls: list[dict[str, Any]] = []

    def _complete(self, prompt, *, system, json_mode, schema, step, max_tokens):
        self.calls.append({"step": step, "system": system, "prompt": prompt, "schema": schema})
        digest = hashlib.sha256(prompt.encode()).hexdigest()[:8]
        if schema:
            text = json.dumps(jsonschema.example(schema, f"mock:{step}"))
        elif json_mode:
            text = json.dumps({"mock": True, "step": step, "prompt_sha256": digest, "items": []})
        else:
            first = next((ln.strip() for ln in prompt.splitlines() if ln.strip()), "")
            text = (f"[mock:{step or 'llm'}:{digest}] Dry-run response. The prompt began: "
                    f'"{first[:140]}". Start Ollama (ollama serve) for real output.')
        return LLMResponse(text=text, model="mock", finish_reason="stop",
                           input_tokens=len(prompt) // 4, output_tokens=len(text) // 4)


class AnthropicProvider(LLMProvider):
    """Claude via the Messages API (https://api.anthropic.com/v1/messages)."""

    name = "anthropic"
    DEFAULT_MODEL = "claude-sonnet-5-5"

    def __init__(self, api_key: str | None = None, base_url: str | None = None,
                 model: str | None = None, **kw: Any) -> None:
        super().__init__(model=model, **kw)
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY", "")
        self.base_url = (base_url or os.environ.get("ANTHROPIC_BASE_URL", "https://api.anthropic.com")).rstrip("/")
        self.model = (model or getenv("GETEM_ANTHROPIC_MODEL")
                      or getenv("GETEM_MODEL") or self.DEFAULT_MODEL)
        if not self.api_key:
            raise LLMError("ANTHROPIC_API_KEY is not set (use --provider mock for a dry run)")
        self._structured_ok = True

    def _post(self, body: dict[str, Any]) -> dict[str, Any]:
        try:
            return request(f"{self.base_url}/v1/messages", method="POST", json_body=body,
                           headers={"anthropic-version": "2023-06-01"},
                           secret_headers={"x-api-key": self.api_key},
                           timeout=self.timeout, retries=self.retries, backoff=2.0)
        except HTTPError as e:
            raise LLMError(f"anthropic: {e}") from e

    def _complete(self, prompt, *, system, json_mode, schema, step, max_tokens):
        body: dict[str, Any] = {
            "model": self.model,
            "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": prompt}],
        }
        sys_text = system
        if json_mode and not (schema and self._structured_ok):
            sys_text += "\nRespond with one valid JSON object only, no prose or code fences."
        if sys_text:
            # cache_control lets repeated runs of the same tool reuse the system prefix
            body["system"] = [{"type": "text", "text": sys_text, "cache_control": {"type": "ephemeral"}}]
        if schema and self._structured_ok:
            body["output_config"] = {"format": {"type": "json_schema",
                                                "schema": jsonschema.strict(schema)}}
        try:
            d = self._post(body)
        except LLMError as e:
            if "output_config" in body and "HTTP 400" in str(e):
                # model or gateway without structured outputs: fall back to prompt-level JSON
                self._structured_ok = False
                return self._complete(prompt, system=system, json_mode=True, schema=schema,
                                      step=step, max_tokens=max_tokens)
            raise
        if d.get("type") == "error":
            raise LLMError(f"anthropic: {d.get('error')}")
        text = "".join(b.get("text", "") for b in d.get("content", []) if b.get("type") == "text")
        stop = d.get("stop_reason") or ""
        if stop == "refusal":
            raise LLMError("anthropic: the model refused this request")
        u = d.get("usage") or {}
        r = LLMResponse(text=text, model=d.get("model", self.model), finish_reason=stop,
                        input_tokens=(u.get("input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0),
                        output_tokens=u.get("output_tokens") or 0,
                        cache_read_tokens=u.get("cache_read_input_tokens") or 0)
        if not text.strip():
            raise LLMError(f"anthropic: empty response (stop_reason={stop}); raise --max-tokens")
        return r


class OpenAICompatibleProvider(LLMProvider):
    name = "openai"
    DEFAULT_MODEL = "gpt-5-mini"

    def __init__(self, api_key: str | None = None, base_url: str | None = None,
                 model: str | None = None, temperature: float | None = None, **kw: Any) -> None:
        super().__init__(model=model, **kw)
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.base_url = (base_url or os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.model = model or getenv("GETEM_OPENAI_MODEL") or getenv("GETEM_MODEL") or self.DEFAULT_MODEL
        self.temperature = temperature
        if not self.api_key and "api.openai.com" in self.base_url:
            raise LLMError("OPENAI_API_KEY is not set (local endpoints such as Ollama need only OPENAI_BASE_URL)")
        self._schema_ok = True

    def _complete(self, prompt, *, system, json_mode, schema, step, max_tokens):
        sys_text = system
        if json_mode:
            sys_text += "\nRespond with a single valid JSON object."  # OpenAI requires the word JSON
        messages = ([{"role": "system", "content": sys_text}] if sys_text else []) + [
            {"role": "user", "content": prompt}]
        body: dict[str, Any] = {"model": self.model, "messages": messages,
                                "max_completion_tokens": max_tokens}
        if self.temperature is not None:
            body["temperature"] = self.temperature
        if schema and self._schema_ok:
            body["response_format"] = {"type": "json_schema", "json_schema": {
                "name": (step or "output")[:60], "schema": jsonschema.strict(schema), "strict": True}}
        elif json_mode:
            body["response_format"] = {"type": "json_object"}
        try:
            d = request(f"{self.base_url}/chat/completions", method="POST", json_body=body,
                        secret_headers={"Authorization": f"Bearer {self.api_key}"} if self.api_key else None,
                        timeout=self.timeout, retries=self.retries)
        except HTTPError as e:
            if schema and self._schema_ok and e.status == 400:
                self._schema_ok = False
                return self._complete(prompt, system=system, json_mode=True, schema=schema,
                                      step=step, max_tokens=max_tokens)
            raise LLMError(f"openai: {e}") from e
        try:
            choice = d["choices"][0]
            msg = choice["message"]
        except (KeyError, IndexError, TypeError) as e:
            raise LLMError(f"openai: unexpected response {str(d)[:300]}") from e
        if msg.get("refusal"):
            raise LLMError(f"openai: refusal: {msg['refusal'][:200]}")
        text = msg.get("content")
        if text is None:
            raise LLMError(f"openai: no content (finish_reason={choice.get('finish_reason')})")
        u = d.get("usage") or {}
        return LLMResponse(text=text, model=d.get("model", self.model),
                           finish_reason=choice.get("finish_reason") or "",
                           input_tokens=u.get("prompt_tokens") or 0,
                           output_tokens=u.get("completion_tokens") or 0)


OLLAMA_DEFAULT_URL = "http://localhost:11434/v1"
OLLAMA_DEFAULT_MODEL = "qwen3"


def ollama_url() -> str:
    return (getenv("GETEM_OLLAMA_URL") or OLLAMA_DEFAULT_URL).rstrip("/")


def ollama_reachable(timeout: float = 0.6) -> bool:
    """Quick probe of the local Ollama server (GET /api/tags). Never raises."""
    if flag("GETEM_NO_OLLAMA"):
        return False
    base = ollama_url()
    root = base[:-3] if base.endswith("/v1") else base
    try:
        with local_service(base):  # the configured Ollama host:port only (getem/core/http.py)
            d = request(f"{root}/api/tags", timeout=timeout, retries=0)
        return isinstance(d, dict)
    except Exception:
        return False


class OllamaProvider(OpenAICompatibleProvider):
    """Local Ollama. No key, nothing leaves the machine. Costs nothing."""

    name = "ollama"
    DEFAULT_MODEL = OLLAMA_DEFAULT_MODEL

    def __init__(self, model: str | None = None, base_url: str | None = None, **kw: Any) -> None:
        kw.pop("api_key", None)
        super().__init__(api_key="", base_url=base_url or ollama_url(),
                         model=model or getenv("GETEM_OLLAMA_MODEL") or getenv("GETEM_MODEL")
                         or self.DEFAULT_MODEL, **kw)
        self.api_key = ""  # never forward a cloud key to a local endpoint

    def _complete(self, prompt, **kw):  # type: ignore[no-untyped-def]
        with local_service(self.base_url):  # the configured Ollama host:port only
            return super()._complete(prompt, **kw)


_PROVIDERS: dict[str, type[LLMProvider]] = {
    "mock": MockProvider,
    "ollama": OllamaProvider,
    "anthropic": AnthropicProvider,
    "openai": OpenAICompatibleProvider,
}
CLOUD_PROVIDERS = frozenset({"anthropic", "openai"})


def register_provider(name: str, cls: type[LLMProvider]) -> None:
    _PROVIDERS[name] = cls


def resolve_auto() -> str:
    """Local first: ollama if reachable. A cloud provider is picked automatically only
    when GETEM_ALLOW_CLOUD=1 (a key on its own never selects one). Otherwise mock."""
    if ollama_reachable():
        return "ollama"
    if flag("GETEM_ALLOW_CLOUD"):
        if os.environ.get("ANTHROPIC_API_KEY"):
            return "anthropic"
        if os.environ.get("OPENAI_API_KEY") or os.environ.get("OPENAI_BASE_URL"):
            return "openai"
    return "mock"


def get_provider(name: str = "auto", **kwargs: Any) -> LLMProvider:
    """auto = ollama if the local server answers, else mock (cloud only with
    GETEM_ALLOW_CLOUD=1). Unknown kwargs are ignored by every provider."""
    if name == "auto":
        name = resolve_auto()
    if name not in _PROVIDERS:
        raise LLMError(f"unknown provider '{name}'; known: {sorted(_PROVIDERS)}")
    kwargs = {k: v for k, v in kwargs.items() if v is not None}
    return _PROVIDERS[name](**kwargs)
