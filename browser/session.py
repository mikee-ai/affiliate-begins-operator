"""Abstract browser session — every adapter implements the same surface so the
agent's tools don't care whether they're driving Playwright or MCP-Chrome."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

@dataclass
class ClickTarget:
    """Either a CSS/role selector, or absolute viewport coordinates."""
    selector: str | None = None
    x: int | None = None
    y: int | None = None
    description: str = ""        # for logging / vision-LLM disambiguation

class BrowserSession(ABC):
    @abstractmethod
    async def open(self) -> None: ...
    @abstractmethod
    async def close(self) -> None: ...
    @abstractmethod
    async def goto(self, url: str, *, wait_until: str = "domcontentloaded") -> None: ...
    @abstractmethod
    async def click(self, target: ClickTarget) -> None: ...
    @abstractmethod
    async def type(self, target: ClickTarget, text: str, *, secret: bool = False) -> None: ...
    @abstractmethod
    async def scroll(self, dy: int = 400, *, smooth: bool = True) -> None: ...
    @abstractmethod
    async def screenshot(self, path: str | None = None) -> bytes: ...
    @abstractmethod
    async def read_text(self, selector: str | None = None) -> str: ...
    @abstractmethod
    async def wait_for(self, selector: str, *, timeout_ms: int = 15_000) -> None: ...
    @abstractmethod
    async def url(self) -> str: ...
