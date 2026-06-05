"""
Adapter that drives the user's *real* Chrome via the `Claude_in_Chrome` MCP
server. Use this when the page is heavily anti-bot (Cloudflare Turnstile, FB
checkpoint, account-recovery flows) and we want a vision-LLM to look at it and
decide.

Implementation note: this file is intentionally a thin shim. When running
inside the Claude Code harness, the MCP tools (`mcp__Claude_in_Chrome__*`) are
already exposed to the model — the agent will call them directly via tool_use.
This shim exists so the same `BrowserSession` API works in non-MCP contexts
too (e.g. a pytest fixture or a `runners/*.py` script invoked from cron),
in which case we shell out to a local MCP client.
"""
from __future__ import annotations

import asyncio
import json
import os
import subprocess

from .session import BrowserSession, ClickTarget


class MCPChromeSession(BrowserSession):
    def __init__(self, mcp_cmd: str | None = None) -> None:
        # In-harness: model calls the MCP tools directly. Outside harness:
        # configure `mcp_cmd` to point at a local `mcp` client binary.
        self.mcp_cmd = mcp_cmd or os.environ.get("MCP_CHROME_CMD")

    async def open(self) -> None:
        await self._call("browser.connect", {})

    async def close(self) -> None:
        await self._call("browser.disconnect", {})

    async def goto(self, url: str, *, wait_until: str = "domcontentloaded") -> None:
        await self._call("navigate", {"url": url, "wait_until": wait_until})

    async def click(self, target: ClickTarget) -> None:
        if target.selector:
            await self._call("computer", {"action": "left_click", "selector": target.selector})
        else:
            await self._call("computer", {"action": "left_click", "x": target.x, "y": target.y})

    async def type(self, target: ClickTarget, text: str, *, secret: bool = False) -> None:
        if target.selector or target.x is not None:
            await self.click(target)
        await self._call("computer", {"action": "type", "text": text})

    async def scroll(self, dy: int = 400, *, smooth: bool = True) -> None:
        await self._call("computer", {"action": "scroll", "dy": dy})

    async def screenshot(self, path: str | None = None) -> bytes:
        res = await self._call("preview_screenshot", {})
        data = bytes.fromhex(res["png_hex"])
        if path:
            with open(path, "wb") as f:
                f.write(data)
        return data

    async def read_text(self, selector: str | None = None) -> str:
        res = await self._call("get_page_text", {"selector": selector} if selector else {})
        return res.get("text", "")

    async def wait_for(self, selector: str, *, timeout_ms: int = 15_000) -> None:
        await self._call("find", {"selector": selector, "timeout_ms": timeout_ms})

    async def url(self) -> str:
        res = await self._call("read_page", {})
        return res.get("url", "")

    # -- bridging plumbing --------------------------------------------------
    async def _call(self, tool: str, args: dict) -> dict:
        if not self.mcp_cmd:
            raise RuntimeError(
                "MCP_CHROME_CMD not set; this adapter is meant to run from "
                "inside the Claude Code harness where MCP tools are already "
                "wired in. For standalone use, install a local MCP client and "
                "point MCP_CHROME_CMD at it."
            )
        proc = await asyncio.create_subprocess_exec(
            *self.mcp_cmd.split(), tool, json.dumps(args),
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        out, err = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(f"mcp call failed: {err.decode()[:500]}")
        return json.loads(out.decode() or "{}")
