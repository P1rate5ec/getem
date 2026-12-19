"""Declarative, typed description of a tool: inputs, steps, prompts, risks.

v2 adds: item schemas and roles on inputs, connectors / output schemas / evidence
requirements on steps, and a self-check (ToolSpec.lint) run by tests and the generator.
"""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field
from typing import Any, Literal

FieldType = Literal["str", "int", "float", "bool", "list", "dict", "url"]
StepKind = Literal["gather", "llm", "analyze"]
Verdict = Literal["Solid", "Useful with caveats", "Overhyped", "Risky"]
RiskLevel = Literal["low", "medium", "high"]
# intent = free text the user writes about what they want (scanned for deceptive asks)
# corpus = third-party text (reviews, posts, documents): never scanned as intent, fenced as data
# config = settings, numbers, flags; sensitive = personal data (masked in prompts and reports)
FieldRole = Literal["intent", "corpus", "config", "sensitive"]

_PY_TYPES: dict[str, tuple[type, ...]] = {
    "str": (str,),
    "url": (str,),
    "int": (int,),
    "float": (int, float),
    "bool": (bool,),
    "list": (list,),
    "dict": (dict,),
}
_ITEM_TYPES: dict[str, tuple[type, ...]] = {**_PY_TYPES, "any": (object,), "number": (int, float)}
VAR_RE = re.compile(r"\{\{\s*([\w.]+)\s*\}\}")
VERDICTS = ("Solid", "Useful with caveats", "Overhyped", "Risky")
RISKS = ("low", "medium", "high")


def _type_ok(value: Any, tname: str, table: dict[str, tuple[type, ...]]) -> bool:
    if tname in ("int", "float", "number") and isinstance(value, bool):
        return False
    return isinstance(value, table.get(tname, (object,)))


@dataclass(frozen=True)
class InputField:
    name: str
    type: FieldType = "str"
    description: str = ""
    required: bool = True
    default: Any = None
    choices: tuple[Any, ...] | None = None
    # For list inputs: {"key": "type"} each dict item should match. Keys ending in "?" are optional.
    item_schema: dict[str, str] | None = None
    role: FieldRole | None = None
    min_items: int = 0

    @property
    def effective_role(self) -> str:
        if self.role:
            return self.role
        if self.type == "str" and not self.choices:
            return "intent"
        return "corpus" if self.type == "list" else "config"

    def default_value(self) -> Any:
        return copy.deepcopy(self.default)

    def check(self, value: Any) -> str | None:
        """Return an error message, or None if the value is acceptable."""
        if value is None or (self.required and isinstance(value, str) and not value.strip()):
            return f"'{self.name}' is required" if self.required else None
        if not _type_ok(value, self.type, _PY_TYPES):
            return f"'{self.name}' must be {self.type}, got {type(value).__name__}"
        if self.type == "url" and not str(value).startswith(("http://", "https://")):
            return f"'{self.name}' must be an http(s) URL"
        if self.choices is not None and value not in self.choices:
            return f"'{self.name}' must be one of {list(self.choices)}"
        if self.type == "list":
            if len(value) < self.min_items:
                return f"'{self.name}' needs at least {self.min_items} item(s)"
            if self.item_schema:
                for i, item in enumerate(value):
                    if not isinstance(item, dict):
                        return f"'{self.name}[{i}]' must be an object"
                    for k, t in self.item_schema.items():
                        opt = k.endswith("?")
                        key = k.rstrip("?")
                        if key not in item or item[key] is None:
                            if not opt:
                                return f"'{self.name}[{i}]' is missing '{key}'"
                            continue
                        if not _type_ok(item[key], t, _ITEM_TYPES):
                            return (f"'{self.name}[{i}].{key}' must be {t}, "
                                    f"got {type(item[key]).__name__}")
        return None


@dataclass(frozen=True)
class Step:
    """One pipeline step.

    kind="gather":  collect data. Order: the from_input field if the user supplied it,
                    then the tool's gather_<name> hook, then 'connector' (a free, legal
                    public API in getem.connectors, unless --offline), else a
                    "missing" result naming source_hint.
    kind="llm":     render 'prompt' ({{var}} placeholders from the context) and send it
                    to the provider. output_schema (JSON Schema) turns on structured
                    output. 'requires' lists context keys that must hold data, else the
                    step is skipped instead of letting the model guess.
    kind="analyze": a named analyzer from getem.analyzers, or the tool's
                    analyze_<name> hook. "$name" params pull values from the context.
    """

    name: str
    kind: StepKind
    description: str = ""
    prompt: str = ""
    system: str = ""
    from_input: str | None = None
    source_hint: str = ""
    analyzer: str | None = None
    params: dict[str, Any] = field(default_factory=dict)
    connector: str | None = None
    connector_params: dict[str, Any] = field(default_factory=dict)
    output_schema: dict[str, Any] | None = None
    requires: tuple[str, ...] = ()
    max_tokens: int | None = None

    def variables(self) -> set[str]:
        return {m.split(".")[0] for m in VAR_RE.findall(self.prompt)}


@dataclass(frozen=True)
class Source:
    title: str
    href: str
    site: str = ""


@dataclass(frozen=True)
class ComplianceRule:
    """A named check run before any step. See core/compliance.py for the
    available check ids. blocking=True stops the run on failure."""

    id: str
    check: str
    description: str
    blocking: bool = True
    params: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ToolSpec:
    slug: str
    title: str
    method: str
    summary: str
    inputs: tuple[InputField, ...]
    steps: tuple[Step, ...]
    verdict: Verdict
    verdict_why: str
    readability: int
    research: str
    critique: str
    caveats: tuple[str, ...] = ()
    risk_level: RiskLevel = "low"
    warnings: tuple[str, ...] = ()
    compliance: tuple[ComplianceRule, ...] = ()
    excluded_features: tuple[str, ...] = ()
    sources: tuple[Source, ...] = ()
    video_url: str = ""
    video_date: str = ""
    tags: tuple[str, ...] = ()
    sota: str = ""  # state of the art 2025-2026, from the research brief

    def lint(self, analyzers: set[str] | None = None, hooks: frozenset[str] = frozenset(),
             connectors: set[str] | None = None) -> list[str]:
        """Static checks: names, placeholders, $params, analyzers, connectors, literals."""
        errs: list[str] = []
        inputs = {f.name for f in self.inputs}
        if not re.fullmatch(r"[a-z0-9-]{1,64}", self.slug):
            errs.append(f"bad slug '{self.slug}'")
        if self.verdict not in VERDICTS:
            errs.append(f"bad verdict {self.verdict!r}")
        if self.risk_level not in RISKS:
            errs.append(f"bad risk {self.risk_level!r}")
        seen: set[str] = set()
        for st in self.steps:
            if st.name in inputs:
                errs.append(f"step '{st.name}' shadows an input")
            if st.name in seen:
                errs.append(f"duplicate step '{st.name}'")
            known = inputs | seen
            for v in st.variables():
                if v not in known:
                    errs.append(f"step '{st.name}': placeholder '{v}' is not an input or earlier step")
            for r in st.requires:
                if r not in known:
                    errs.append(f"step '{st.name}': requires unknown '{r}'")
            for k, v in st.params.items():
                if isinstance(v, str) and v.startswith("$") and v[1:] not in known:
                    errs.append(f"step '{st.name}': param {k}={v} is not an input or earlier step")
                if k == "source" and isinstance(v, str) and v.split(".")[0] not in known:
                    errs.append(f"step '{st.name}': source '{v}' is not an input or earlier step")
            if st.from_input and st.from_input not in inputs:
                errs.append(f"step '{st.name}': from_input '{st.from_input}' is not an input")
            if st.kind == "analyze" and analyzers is not None:
                if f"analyze_{st.name}" not in hooks and (st.analyzer or "collect") not in analyzers:
                    errs.append(f"step '{st.name}': unknown analyzer '{st.analyzer}'")
            if st.connector and connectors is not None and st.connector not in connectors:
                errs.append(f"step '{st.name}': unknown connector '{st.connector}'")
            for k, v in st.connector_params.items():
                if isinstance(v, str) and v.startswith("$") and v[1:] not in known:
                    errs.append(f"step '{st.name}': connector param {k}={v} unknown")
            seen.add(st.name)
        for c in self.compliance:
            if "field" in c.params and c.params["field"] not in inputs:
                errs.append(f"rule '{c.id}': field '{c.params['field']}' is not an input")
            for k in (c.params.get("when") or {}):
                if k not in inputs:
                    errs.append(f"rule '{c.id}': when-field '{k}' is not an input")
        return errs
