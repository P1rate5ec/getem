"""Tiny JSON Schema subset: validate model output and build schema-shaped mock data.

Covers type, properties, required, items, enum, minItems. Enough for step output
contracts without a dependency.
"""

from __future__ import annotations

from typing import Any

_T = {"object": dict, "array": list, "string": str, "integer": int, "number": (int, float),
      "boolean": bool, "null": type(None)}


def validate(value: Any, schema: dict[str, Any], path: str = "$") -> list[str]:
    errs: list[str] = []
    t = schema.get("type")
    types = t if isinstance(t, list) else ([t] if t else [])
    if types:
        ok = any(isinstance(value, _T[x]) and not (x in ("integer", "number") and isinstance(value, bool))
                 for x in types if x in _T)
        if not ok:
            return [f"{path}: expected {'/'.join(types)}, got {type(value).__name__}"]
    if "enum" in schema and value not in schema["enum"]:
        errs.append(f"{path}: {value!r} not in {schema['enum']}")
    if isinstance(value, dict):
        for k in schema.get("required", []):
            if k not in value:
                errs.append(f"{path}: missing '{k}'")
        for k, sub in (schema.get("properties") or {}).items():
            if k in value:
                errs += validate(value[k], sub, f"{path}.{k}")
    if isinstance(value, list):
        if len(value) < schema.get("minItems", 0):
            errs.append(f"{path}: needs at least {schema['minItems']} items")
        if "items" in schema:
            for i, v in enumerate(value[:200]):
                errs += validate(v, schema["items"], f"{path}[{i}]")
    return errs


def example(schema: dict[str, Any], hint: str = "mock") -> Any:
    """A minimal instance that satisfies the schema (used by the mock provider)."""
    if "enum" in schema:
        return schema["enum"][0]
    t = schema.get("type")
    t = t[0] if isinstance(t, list) else t
    if t == "object":
        props = schema.get("properties") or {}
        return {k: example(v, f"{hint}.{k}") for k, v in props.items()}
    if t == "array":
        n = max(1, schema.get("minItems", 1))
        return [example(schema.get("items", {"type": "string"}), hint) for _ in range(n)]
    return {"string": f"[{hint}]", "integer": 0, "number": 0.0, "boolean": False, "null": None}.get(
        t or "string", f"[{hint}]")


def strict(schema: dict[str, Any]) -> dict[str, Any]:
    """Copy with additionalProperties false and every property required on each object
    (the shape strict structured-output APIs expect)."""
    s = dict(schema)
    if s.get("type") == "object":
        props = {k: strict(v) for k, v in (s.get("properties") or {}).items()}
        s["properties"] = props
        s["required"] = list(props)
        s["additionalProperties"] = False
    if s.get("type") == "array" and isinstance(s.get("items"), dict):
        s["items"] = strict(s["items"])
    s.pop("minItems", None) if s.get("type") == "array" and s.get("minItems", 0) > 1 else None
    return s
