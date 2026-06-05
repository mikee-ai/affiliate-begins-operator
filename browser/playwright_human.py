"""Headed Playwright session that drives Chromium with human-feel motion."""
from __future__ import annotations

import asyncio
import os
import random
from pathlib import Path

from playwright.async_api import async_playwright, BrowserContext, Page

from .humanize import (
    click_at, click_selector, idle_read, move_to,
    scroll_smoothly, type_humanly,
)
from .session import BrowserSession, ClickTarget
from .stealth_patches import STEALTH_JS

USER_AGENT = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

class PlaywrightHumanSession(BrowserSession):
    def __init__(self, profile_dir: str | None = None, headless: bool | None = None,
                 proxy: str | None = None, viewport=(1366, 768)) -> None:
        self.profile_dir = Path(profile_dir or os.environ.get("BROWSER_USER_DATA_DIR", "./.browser_profile"))
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        self.headless = (os.environ.get("BROWSER_HEADLESS", "false").lower() == "true"
                         if headless is None else headless)
        self.proxy = proxy or os.environ.get("PROXY_URL") or None
        self.viewport = viewport
        self._pw = None
        self._ctx: BrowserContext | None = None
        self._page: Page | None = None
        self._cursor: tuple[int, int] = (
            random.randint(100, 500), random.randint(100, 400)
        )

    async def open(self) -> None:
        self._pw = await async_playwright().start()
        launch_kwargs = dict(
            user_data_dir=str(self.profile_dir),
            headless=self.headless,
            viewport={"width": self.viewport[0], "height": self.viewport[1]},
            user_agent=USER_AGENT,
            locale="en-US",
            timezone_id="America/Los_Angeles",
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-default-browser-check",
                "--disable-features=IsolateOrigins,site-per-process",
                "--start-maximized",
            ],
        )
        if self.proxy:
            launch_kwargs["proxy"] = {"server": self.proxy}
        self._ctx = await self._pw.chromium.launch_persistent_context(**launch_kwargs)
        await self._ctx.add_init_script(STEALTH_JS)
        self._page = self._ctx.pages[0] if self._ctx.pages else await self._ctx.new_page()

    async def close(self) -> None:
        if self._ctx:
            await self._ctx.close()
        if self._pw:
            await self._pw.stop()

    async def goto(self, url: str, *, wait_until: str = "domcontentloaded") -> None:
        assert self._page
        await self._page.goto(url, wait_until=wait_until)
        await idle_read(1.0, 2.8)

    async def click(self, target: ClickTarget) -> None:
        assert self._page
        if target.selector:
            self._cursor = await click_selector(self._page, target.selector, current=self._cursor)
        else:
            assert target.x is not None and target.y is not None
            await click_at(self._page, target.x, target.y, current=self._cursor)
            self._cursor = (target.x, target.y)

    async def type(self, target: ClickTarget, text: str, *, secret: bool = False) -> None:
        assert self._page
        # Focus by clicking the target first
        if target.selector or (target.x is not None and target.y is not None):
            await self.click(target)
        await asyncio.sleep(random.uniform(0.15, 0.35))
        await type_humanly(self._page, text)

    async def scroll(self, dy: int = 400, *, smooth: bool = True) -> None:
        assert self._page
        if not smooth:
            await self._page.mouse.wheel(0, dy)
            return
        await scroll_smoothly(self._page, dy, current=self._cursor)

    async def screenshot(self, path: str | None = None) -> bytes:
        assert self._page
        return await self._page.screenshot(path=path, full_page=False)

    async def read_text(self, selector: str | None = None) -> str:
        assert self._page
        if selector:
            return (await self._page.locator(selector).first.inner_text()).strip()
        return (await self._page.locator("body").inner_text()).strip()

    async def wait_for(self, selector: str, *, timeout_ms: int = 15_000) -> None:
        assert self._page
        await self._page.locator(selector).first.wait_for(timeout=timeout_ms)

    async def url(self) -> str:
        assert self._page
        return self._page.url
