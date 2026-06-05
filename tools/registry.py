"""
Tool registry. Each `@tool` decorated function is exposed to the agent.

A tool is JUST a Python function. Metadata it can attach via `meta=`:
  * risk: "low" | "high" | "irreversible"  → drives policy gating
  * description / params              → JSON schema for Claude tool_use

This module is intentionally thin so adding a tool is a one-decorator change.
"""
from __future__ import annotations

import inspect
from typing import Callable, get_type_hints

_REGISTRY: dict[str, dict] = {}

def tool(*, description: str, risk: str = "low",
         params: dict[str, dict] | None = None) -> Callable:
    def deco(fn: Callable) -> Callable:
        name = fn.__name__
        sig = inspect.signature(fn)
        hints = get_type_hints(fn)
        # Auto-derive params from signature if not given explicitly
        if params is None:
            props, required = {}, []
            for pname, p in sig.parameters.items():
                ann = hints.get(pname, str)
                ts = "string"
                if ann is int: ts = "integer"
                elif ann is float: ts = "number"
                elif ann is bool: ts = "boolean"
                elif ann is list or getattr(ann, "__origin__", None) is list: ts = "array"
                elif ann is dict or getattr(ann, "__origin__", None) is dict: ts = "object"
                props[pname] = {"type": ts, "description": ""}
                if p.default is inspect.Parameter.empty:
                    required.append(pname)
            schema = {"type": "object", "properties": props, "required": required}
        else:
            # Strip per-property 'required' flags (Ollama's strict parser rejects
            # them); promote to the JSON-Schema parent-level required list.
            schema = {
                "type": "object",
                "properties": {
                    k: {kk: vv for kk, vv in v.items() if kk != "required"}
                    for k, v in params.items()
                },
                "required": [k for k, v in params.items() if v.get("required", True)],
            }
        _REGISTRY[name] = {"fn": fn, "schema": schema,
                           "description": description, "risk": risk}
        return fn
    return deco

def tools_schema() -> list[dict]:
    return [
        {
            "name": name,
            "description": meta["description"],
            "input_schema": meta["schema"],
            "x-risk": meta["risk"],
        }
        for name, meta in _REGISTRY.items()
    ]

def tools_impl() -> dict[str, Callable]:
    return {name: meta["fn"] for name, meta in _REGISTRY.items()}

# Importing the submodules has the side-effect of registering tools.
from . import facebook, networks, spy, landers, tracking, wordpress, seo, youtube   # noqa: F401,E402
