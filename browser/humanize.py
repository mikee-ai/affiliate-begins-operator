"""
Human-motion primitives. Pure functions over Playwright page+mouse — no global
state. Tested headed; values tuned from a published study of human pointer
behavior plus public Ghost-Cursor heuristics.
"""
from __future__ import annotations

import asyncio
import math
import random
from dataclasses import dataclass

import numpy as np

# ---- Mouse path ----------------------------------------------------------

@dataclass
class Point:
    x: float
    y: float

def _bezier(points: list[Point], t: float) -> Point:
    """De Casteljau."""
    pts = points[:]
    while len(pts) > 1:
        pts = [Point(a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t) for a, b in zip(pts, pts[1:])]
    return pts[0]

def _control_points(src: Point, dst: Point) -> list[Point]:
    """3 control points between src and dst with curvature scaled to distance."""
    dist = math.hypot(dst.x - src.x, dst.y - src.y)
    n = random.randint(3, 5)
    pts = [src]
    for i in range(1, n - 1):
        frac = i / (n - 1)
        # Base point on the straight line
        bx = src.x + (dst.x - src.x) * frac
        by = src.y + (dst.y - src.y) * frac
        # Perpendicular jitter, scaled to distance
        nx, ny = -(dst.y - src.y), (dst.x - src.x)
        norm = max(math.hypot(nx, ny), 1)
        nx, ny = nx / norm, ny / norm
        sigma = min(dist * 0.18, 80)
        jit = random.gauss(0, sigma)
        pts.append(Point(bx + nx * jit, by + ny * jit))
    pts.append(dst)
    return pts

async def move_to(page, x: int, y: int, *, current: tuple[float, float] | None = None) -> None:
    """Slide the mouse from current position to (x,y) on a bezier curve."""
    if current is None:
        # We don't have a reliable getter for current cursor in Playwright,
        # so we assume the last move target — caller should track it. For the
        # very first move, start from a corner-ish location.
        current = (random.randint(0, 300), random.randint(0, 300))
    src = Point(*current)
    dst = Point(x, y)

    # 1-in-6 overshoot
    if random.random() < 0.16:
        overshoot = Point(
            dst.x + random.uniform(5, 15) * random.choice([-1, 1]),
            dst.y + random.uniform(5, 15) * random.choice([-1, 1]),
        )
        await _bezier_glide(page, src, overshoot)
        await asyncio.sleep(random.uniform(0.04, 0.09))
        src = overshoot

    await _bezier_glide(page, src, dst)

async def _bezier_glide(page, src: Point, dst: Point) -> None:
    ctrl = _control_points(src, dst)
    dist = math.hypot(dst.x - src.x, dst.y - src.y)
    steps = max(15, min(120, int(dist / 4)))
    for i in range(1, steps + 1):
        t = i / steps
        # ease-in-out (cosine) — humans accelerate then decelerate
        ease = 0.5 - 0.5 * math.cos(math.pi * t)
        p = _bezier(ctrl, ease)
        await page.mouse.move(
            p.x + random.gauss(0, 0.6),
            p.y + random.gauss(0, 0.6),
            steps=1,
        )
        # log-normal per-step delay
        await asyncio.sleep(min(0.04, max(0.002, random.lognormvariate(math.log(0.008), 0.4))))

# ---- Click ---------------------------------------------------------------

async def click_at(page, x: int, y: int, *, current=None) -> None:
    await move_to(page, x, y, current=current)
    await asyncio.sleep(random.uniform(0.08, 0.25))   # dwell
    await page.mouse.down()
    await asyncio.sleep(random.uniform(0.04, 0.12))   # down-up
    await page.mouse.up()

async def click_selector(page, selector: str, *, current=None) -> tuple[int, int]:
    """Resolve selector → bounding box → human-click. Returns final cursor (x,y)."""
    el = page.locator(selector).first
    await el.scroll_into_view_if_needed()
    box = await el.bounding_box()
    if not box:
        raise RuntimeError(f"no bounding box for {selector!r}")
    # Aim inside the element, biased toward center but with Gaussian spread
    tx = box["x"] + box["width"] / 2 + random.gauss(0, box["width"] / 6)
    ty = box["y"] + box["height"] / 2 + random.gauss(0, box["height"] / 6)
    tx = max(box["x"] + 2, min(box["x"] + box["width"] - 2, tx))
    ty = max(box["y"] + 2, min(box["y"] + box["height"] - 2, ty))
    await click_at(page, int(tx), int(ty), current=current)
    return int(tx), int(ty)

# ---- Type ----------------------------------------------------------------

async def type_humanly(page, text: str, *, wpm: int = 55, typo_rate: float = 0.025) -> None:
    # Mean inter-keystroke delay for `wpm` words/min, assuming 5 chars/word
    mean_delay = 60.0 / (wpm * 5)
    for i, ch in enumerate(text):
        # Occasional typo
        if random.random() < typo_rate and ch.isalpha():
            wrong = chr(ord(ch) + random.choice([-1, 1, 2, -2]))
            await page.keyboard.type(wrong, delay=0)
            await asyncio.sleep(random.uniform(0.15, 0.4))
            await page.keyboard.press("Backspace")
            await asyncio.sleep(random.uniform(0.05, 0.15))
        await page.keyboard.type(ch, delay=0)
        d = max(0.02, random.gauss(mean_delay, mean_delay * 0.35))
        # Word-boundary "thinking pauses"
        if ch == " " and random.random() < 0.07:
            d += random.uniform(0.3, 0.9)
        await asyncio.sleep(d)

# ---- Scroll --------------------------------------------------------------

async def scroll_smoothly(page, total_dy: int, *, current=None) -> None:
    if current is None:
        # Make sure the cursor is over the viewport
        await page.mouse.move(random.randint(200, 1000), random.randint(200, 600))
    remaining = total_dy
    direction = 1 if total_dy >= 0 else -1
    while abs(remaining) > 0:
        step = direction * random.randint(60, 160)
        if abs(step) > abs(remaining):
            step = remaining
        await page.mouse.wheel(0, step)
        remaining -= step
        await asyncio.sleep(random.uniform(0.05, 0.13))
    # Tiny back-scroll re-read once in a while
    if random.random() < 0.3:
        await asyncio.sleep(random.uniform(0.4, 1.2))
        await page.mouse.wheel(0, -random.randint(40, 120))

# ---- Idle ----------------------------------------------------------------

async def idle_read(min_s: float = 0.8, max_s: float = 2.5) -> None:
    await asyncio.sleep(random.uniform(min_s, max_s))
