"""Guardrails. Every irreversible / spend / public-post tool call passes here."""
from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass

@dataclass
class Verdict:
    approved: bool
    reason: str = ""

def requires_confirmation(*, tool: str, args: dict, risk: str,
                          auto_approve: bool, dry_run: bool) -> Verdict:
    if dry_run:
        return Verdict(True, "dry_run")
    if auto_approve and risk != "irreversible":
        return Verdict(True, "auto_approve")

    print("\n" + "=" * 60, file=sys.stderr)
    print(f"⚠️  Operator wants to call: {tool}  (risk={risk})", file=sys.stderr)
    print(json.dumps(args, indent=2)[:1500], file=sys.stderr)
    print("=" * 60, file=sys.stderr)

    if not sys.stdin.isatty():
        return Verdict(False, "non-interactive shell + risky action")
    print("Approve? [y/N/edit]: ", end="", flush=True, file=sys.stderr)
    ans = sys.stdin.readline().strip().lower()
    if ans == "y":
        return Verdict(True, "human y")
    return Verdict(False, f"human declined ({ans!r})")
