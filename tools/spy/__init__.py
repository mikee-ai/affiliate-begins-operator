"""Module 04 — competitor spy.

Free method (per course Module 04, lesson 01): scrape the public Facebook Ad
Library — no login — for currently-running ads. The course-taught trick is to
search the ANGLE keyword (e.g. "ice hack", "caribbean flush"), not the product
name — that's how you find the actual creatives affiliates run.

Anonymous FB Ad Library limitations:
- Returns a subset, not the full set of running ads
- Bot-flagged on aggressive scraping (our stealth profile mitigates, doesn't bypass)
- Soft-login interstitial may hide some cards
For deeper coverage wire a paid adapter (SpyHero/AdSpy/BigSpy) when keys are set.
"""
from __future__ import annotations

import asyncio
import re
from datetime import datetime
from pathlib import Path

import httpx

from ..registry import tool
from browser.playwright_human import PlaywrightHumanSession


_SCRAPE_JS = r"""(max) => {
  const out = [];
  const seen = new Set();

  // Walk text nodes looking for "Library ID:" — that's the stable per-card anchor
  const walker = document.createTreeWalker(
    document.body, NodeFilter.SHOW_TEXT,
    { acceptNode: n => /Library ID:\s*\d+/.test(n.nodeValue) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT }
  );

  const anchors = [];
  let node;
  while (node = walker.nextNode()) anchors.push(node);

  for (const a of anchors) {
    // Walk up to a container with substantive ad content
    let card = a.parentElement;
    for (let i = 0; i < 14 && card; i++) {
      if (card.innerText && card.innerText.length > 200) break;
      card = card.parentElement;
    }
    if (!card) continue;
    const text = card.innerText;
    const idMatch = text.match(/Library ID:\s*(\d+)/);
    if (!idMatch) continue;
    const id = idMatch[1];
    if (seen.has(id)) continue;
    seen.add(id);

    const started = (text.match(/Started running on (\w+ \d+,\s*\d{4})/) || [])[1] || null;
    const platform = /This ad has multiple versions/.test(text) ? 'multi' : 'single';

    // Image URL — prefer scontent (FB CDN), fall back to first non-static img
    let img = null;
    const imgs = card.querySelectorAll('img');
    for (const i of imgs) {
      if (i.src && i.src.includes('scontent')) { img = i.src; break; }
    }
    if (!img && imgs.length) {
      for (const i of imgs) {
        if (i.src && !i.src.includes('static') && i.naturalWidth > 64) { img = i.src; break; }
      }
    }

    // Advertiser page link — skip FB system pages (help, ads/library, etc)
    const isSystem = h => /facebook\.com\/(help|messenger|ads\/library|policies|safety|business|legal|ad_campaign|privacy|notes|terms|login)/i.test(h);
    const pageLink = Array.from(card.querySelectorAll('a[href*="facebook.com/"]'))
                       .map(a => a.href)
                       .find(h => h && !isSystem(h)) || null;

    // Advertiser handle from the page-URL path (e.g. /Ivan.Balabanov/ → Ivan.Balabanov)
    let advertiser = null;
    if (pageLink) {
      const m = pageLink.match(/facebook\.com\/([A-Za-z0-9._-]{2,})\/?(?:$|\?)/);
      if (m) advertiser = m[1];
    }

    // Ad copy: longest text block under 800 chars (skip ToS/UI strings)
    const blocks = Array.from(card.querySelectorAll('span, div'))
      .map(e => (e.innerText || '').trim())
      .filter(t => t.length > 40 && t.length < 1200)
      .filter(t => !/Library ID|Started running on|Sponsored|Active|See ad details|See summary|Why am I seeing/i.test(t.slice(0, 30)));
    blocks.sort((a, b) => b.length - a.length);
    const copy = blocks[0] || null;

    // Landing-page domain — first non-FB outgoing link
    const lpLink = Array.from(card.querySelectorAll('a[href]'))
      .map(a => a.href)
      .find(h => !/facebook\.com|fb\.me|messenger\.com/.test(h)) || null;

    out.push({
      library_id: id,
      started,
      platform,
      advertiser,
      advertiser_page: pageLink,
      image_url: img,
      copy,
      landing_url: lpLink,
    });
    if (out.length >= max * 3) break;  // overshoot so we can sort/dedupe
  }
  return out;
}"""


def _days_since(date_str):
    if not date_str:
        return None
    for fmt in ("%b %d, %Y", "%B %d, %Y"):
        try:
            return (datetime.utcnow() - datetime.strptime(date_str, fmt)).days
        except ValueError:
            continue
    return None


@tool(description="Search the public Facebook Ad Library (free, no login) for "
                  "currently-running ads matching `query`. Returns ads ranked by "
                  "days_running (Module 04 proxy for profitability). Per the "
                  "course: pass the ANGLE keyword (e.g. 'ice hack', 'caribbean "
                  "flush'), not the product name — that surfaces the actual "
                  "affiliate creatives. Anonymous endpoint is partial; wire a "
                  "paid spy tool for full coverage.",
      risk="low",
      params={"query":       {"type": "string",  "required": True},
              "country":     {"type": "string",  "required": False},
              "max_results": {"type": "integer", "required": False}})
def spy_fb_ad_library(query: str, country: str = "US", max_results: int = 10) -> dict:
    async def go():
        s = PlaywrightHumanSession()
        await s.open()
        try:
            url = (f"https://www.facebook.com/ads/library/"
                   f"?active_status=active&ad_type=all&country={country}"
                   f"&q={query.replace(' ', '+')}"
                   f"&search_type=keyword_unordered&media_type=all")
            await s.goto(url)
            await asyncio.sleep(4)
            # Scroll to trigger lazy-loaded cards
            for _ in range(6):
                await s.scroll(1500)
                await asyncio.sleep(1.5)
            cards = await s._page.evaluate(_SCRAPE_JS, max_results)
            return cards
        finally:
            await s.close()

    raw = asyncio.run(go())
    for c in raw:
        c["days_running"] = _days_since(c.get("started"))
    # Sort by days_running desc (None last); take top N
    raw.sort(key=lambda c: (c.get("days_running") is None, -(c.get("days_running") or 0)))
    ads = raw[:max_results]
    return {
        "query": query,
        "country": country,
        "count": len(ads),
        "ads": ads,
        "data_source": "fb_ad_library_anonymous",
        "note": ("Anonymous FB Ad Library returns a partial subset. "
                 "For full coverage set ADSPY_API_KEY / BIGSPY_API_KEY and "
                 "use a paid adapter (not yet wired)."),
    }


@tool(description="Download a competitor's creative (image/video) from URL. "
                  "Saves to out_dir and returns the local path.",
      risk="low",
      params={"url":     {"type": "string", "required": True},
              "out_dir": {"type": "string", "required": False}})
def spy_download_creative(url: str, out_dir: str = "./creatives") -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"[^A-Za-z0-9._-]", "_", url.rsplit("/", 1)[-1].split("?")[0]) or "creative"
    p = out / name
    with httpx.stream("GET", url, follow_redirects=True, timeout=30) as r:
        r.raise_for_status()
        with p.open("wb") as f:
            for ch in r.iter_bytes():
                f.write(ch)
    return {"saved": str(p), "size_bytes": p.stat().st_size}
