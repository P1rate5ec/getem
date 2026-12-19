"""Base Tool interface. Subclass, set 'spec', optionally add hooks:

def gather_<step_name>(self, ctx) -> Any
def analyze_<step_name>(self, ctx) -> Any
"""

from __future__ import annotations

from typing import Any, ClassVar

from .spec import ToolSpec


class Tool:
    spec: ClassVar[ToolSpec]

    @property
    def slug(self) -> str:
        return self.spec.slug

    def hooks(self) -> frozenset[str]:
        return frozenset(n for n in dir(self) if n.startswith(("gather_", "analyze_")))

    def roles(self) -> dict[str, str]:
        return {f.name: f.effective_role for f in self.spec.inputs}

    def validate(self, data: Any) -> tuple[dict[str, Any], list[str]]:
        """Apply defaults (null -> default) and type checks. Returns (clean_input, errors)."""
        if not isinstance(data, dict):
            return {}, [f"input must be a JSON object, got {type(data).__name__}"]
        errors: list[str] = []
        clean: dict[str, Any] = {}
        known = {f.name for f in self.spec.inputs}
        for f in self.spec.inputs:
            value = data.get(f.name)
            if value is None:
                value = f.default_value()
            err = f.check(value)
            if err:
                errors.append(err)
            clean[f.name] = value
        for extra in sorted(set(data) - known):
            errors.append(f"unknown input '{extra}' (known: {', '.join(sorted(known))})")
        return clean, errors

    def watch_input(self, offline: bool) -> dict[str, Any] | None:
        """The input a scheduled run ('getem watch') uses when the user saved none.
        None means: use the bundled example. Radar methods override this so a daily
        run follows the live feed instead of re-scanning the example's sample day."""
        return None

    def example_input(self) -> dict[str, Any]:
        """A skeleton input file built from the spec."""
        skel: dict[str, Any] = {}
        for f in self.spec.inputs:
            if f.default is not None:
                skel[f.name] = f.default_value()
            elif f.type == "list":
                skel[f.name] = [{k.rstrip("?"): f"<{t}>" for k, t in (f.item_schema or {}).items()}] if f.item_schema else []
            elif f.type == "dict":
                skel[f.name] = {}
            elif f.type == "bool":
                skel[f.name] = False
            elif f.type in ("int", "float"):
                skel[f.name] = 0
            else:
                skel[f.name] = f"<{f.description or f.name}>"
        return skel

    def describe(self) -> dict[str, Any]:
        s = self.spec
        return {
            "slug": s.slug,
            "title": s.title,
            "method": s.method,
            "summary": s.summary,
            "verdict": s.verdict,
            "verdict_why": s.verdict_why,
            "readability": s.readability,
            "risk_level": s.risk_level,
            "warnings": list(s.warnings),
            "inputs": [
                {
                    "name": f.name,
                    "type": f.type,
                    "required": f.required,
                    "default": f.default,
                    "description": f.description,
                    "role": f.effective_role,
                    **({"choices": list(f.choices)} if f.choices else {}),
                    **({"item_schema": f.item_schema} if f.item_schema else {}),
                }
                for f in s.inputs
            ],
            "steps": [
                {
                    "name": st.name,
                    "kind": st.kind,
                    "description": st.description,
                    **({"connector": st.connector} if st.connector else {}),
                    **({"structured_output": True} if st.output_schema else {}),
                }
                for st in s.steps
            ],
            "compliance": [
                {"id": c.id, "description": c.description, "blocking": c.blocking}
                for c in s.compliance
            ],
            "caveats": list(s.caveats),
            "excluded_features": list(s.excluded_features),
            "sources": [{"title": x.title, "href": x.href} for x in s.sources],
            "state_of_the_art": s.sota,
            "video": {"url": s.video_url, "date": s.video_date},
        }
