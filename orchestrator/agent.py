"""
Claude-driven agent loop.

The agent receives a task (e.g. "launch a Blood Sugar campaign on Clickbank for
$30/day"), retrieves relevant lessons from the course KB, then iteratively calls
the tools registered in `tools/registry.py` until the task is complete.

Why this shape:
* One model, one loop — easy to reason about.
* Prompt-caching: the system prompt + retrieved course excerpts are cached on
  every step, so each follow-up tool turn is cheap.
* Critic pass: every "irreversible" tool result is fed to a Haiku critic that
  rates risk before the next step runs. If risk is HIGH, the loop pauses for
  human approval via `policy.requires_confirmation`.
"""
from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field

from anthropic import Anthropic
from rich.console import Console
from rich.markdown import Markdown

from . import policy, prompts, rag
from tools import registry

console = Console()

@dataclass
class AgentRun:
    task: str
    module_hint: str | None = None      # e.g. "07" to pin retrieval to Module 7
    dry_run: bool = True
    auto_approve: bool = False
    max_steps: int = 40
    transcript: list[dict] = field(default_factory=list)


class Operator:
    def __init__(self) -> None:
        self.client = Anthropic()
        self.model = os.environ.get("ANTHROPIC_MODEL", "claude-opus-4-7")
        self.fast_model = os.environ.get("ANTHROPIC_FAST_MODEL", "claude-haiku-4-5-20251001")
        self.tools_schema = registry.tools_schema()
        self.tools_impl = registry.tools_impl()

    def run(self, run: AgentRun) -> str:
        course_context = rag.retrieve(run.task, module=run.module_hint, top_k=8)

        system = [
            {"type": "text", "text": prompts.SYSTEM},
            {"type": "text", "text": prompts.PLAYBOOK_PREAMBLE},
            # Mark course excerpts as cacheable — they're the biggest chunk
            # and rarely change between steps.
            {
                "type": "text",
                "text": prompts.course_excerpts_block(course_context),
                "cache_control": {"type": "ephemeral"},
            },
        ]

        messages = [{"role": "user", "content": run.task}]

        for step in range(run.max_steps):
            response = self.client.messages.create(
                model=self.model,
                max_tokens=2500,  # lowered from 4096 to prevent qwen3-vl:30b-a3b-instruct OOM on spark
                system=system,
                tools=self.tools_schema,
                messages=messages,
            )
            messages.append({"role": "assistant", "content": response.content})
            run.transcript.append({"step": step, "stop_reason": response.stop_reason})

            for block in response.content:
                if block.type == "text" and block.text.strip():
                    console.print(Markdown(block.text))

            if response.stop_reason != "tool_use":
                final = next((b.text for b in response.content if b.type == "text"), "")
                return final

            tool_results = []
            for block in response.content:
                if block.type != "tool_use":
                    continue
                result = self._execute_tool(block.name, block.input or {}, run)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": result if isinstance(result, str) else json.dumps(result),
                })
            messages.append({"role": "user", "content": tool_results})

        return "max_steps reached"

    def _execute_tool(self, name: str, args: dict, run: AgentRun) -> object:
        spec = next((t for t in self.tools_schema if t["name"] == name), None)
        if spec is None:
            return {"error": f"unknown tool {name}"}

        risk = spec.get("x-risk", "low")
        if risk in ("high", "irreversible"):
            verdict = policy.requires_confirmation(
                tool=name, args=args, risk=risk,
                auto_approve=run.auto_approve, dry_run=run.dry_run,
            )
            if not verdict.approved:
                return {"declined": verdict.reason}

        if run.dry_run and risk != "low":
            return {"dry_run": True, "would_have_called": name, "with": args}

        impl = self.tools_impl[name]
        try:
            return impl(**args)
        except Exception as e:                  # noqa: BLE001 — surface to model
            return {"error": type(e).__name__, "message": str(e)}


def main() -> int:
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("task")
    p.add_argument("--module", dest="module_hint", default=None)
    p.add_argument("--dry-run", action="store_true", default=True)
    p.add_argument("--live", dest="dry_run", action="store_false")
    p.add_argument("--auto-approve", action="store_true")
    args = p.parse_args()

    op = Operator()
    final = op.run(AgentRun(
        task=args.task, module_hint=args.module_hint,
        dry_run=args.dry_run, auto_approve=args.auto_approve,
    ))
    console.rule("[bold green]Final")
    console.print(Markdown(final or "_(no final answer)_"))
    return 0

if __name__ == "__main__":
    sys.exit(main())
