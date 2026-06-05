"""Module 12 — SEO / blog content pipeline.

The course frames Module 12 as the parallel organic stack — daily AI-drafted
articles that compound over 6-12 months. The agent generates them; mikee
reviews + publishes. This file produces the article; the publish step lives
in Module 11 (WordPress) when creds are wired.

Per the course (lesson 01): the goal is a long-form blog post that ranks
for a niche keyword + naturally CTAs to the affiliate offer.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

import httpx
from anthropic import Anthropic

from ..registry import tool


_CLAUDE = None
def _claude() -> Anthropic:
    global _CLAUDE
    if _CLAUDE is None:
        _CLAUDE = Anthropic()
    return _CLAUDE


def _slugify(s: str) -> str:
    s = re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower()
    return s[:60] or "article"


_SYSTEM = """You are a senior SEO writer for an affiliate-marketing site.
You write like a knowledgeable friend — concrete, specific, no AI tells.

Rules:
- Use the target keyword in the H1, the first paragraph, one H2, and the meta
  description.
- 1500-2200 words. Use <h2> for major sections and <h3> for sub-sections.
- End with a 6-question FAQ in <h2>FAQ</h2> followed by <h3>question</h3><p>answer</p>.
- Include exactly two CTAs to the affiliate offer URL — one near the middle
  (after a 'how it works' section), one in the conclusion. Use <a href="..."
  rel="nofollow sponsored noopener" target="_blank">anchor text</a>.
- Avoid AI giveaways: no "in this comprehensive guide", no "delve into",
  no "in conclusion", no "it's important to note", no "tapestry of",
  no "moreover" / "furthermore" pile-ups.
- For affiliate-platform safety: no medical claims, no income claims, no
  "guaranteed" results.
- Output ONLY the HTML body (start with <h1>, no <html>/<head>/<body>
  wrappers, no preamble, no markdown fences).
"""


@tool(description="Generate a 1500-2200 word SEO article in the Affiliate-"
                  "Begins house style. H1+H2/H3 structure, FAQ section, two "
                  "in-body CTAs to offer_url. Writes HTML to out_path if "
                  "provided. Uses the local LiteLLM-routed model (set by "
                  "ANTHROPIC_MODEL).",
      risk="low",
      params={"keyword":   {"type": "string", "required": True},
              "offer_url": {"type": "string", "required": True},
              "intent":    {"type": "string", "required": False,
                            "description": "informational | commercial | review"},
              "tone":      {"type": "string", "required": False,
                            "description": "default: knowledgeable-friend"},
              "out_path":  {"type": "string", "required": False,
                            "description": "Optional path to save the HTML article. Slugified from keyword if omitted+out_dir set."},
              "out_dir":   {"type": "string", "required": False,
                            "description": "If out_path omitted but out_dir set, save to out_dir/<slug>.html"}})
def seo_write_article(keyword: str, offer_url: str,
                      intent: str = "commercial",
                      tone: str = "knowledgeable-friend",
                      out_path: str | None = None,
                      out_dir: str | None = None) -> dict:
    model = os.environ.get("ANTHROPIC_MODEL", "claude-opus-4-7")
    user_prompt = (
        f"Write the SEO article now.\n"
        f"Target keyword: {keyword}\n"
        f"Search intent: {intent}\n"
        f"Tone: {tone}\n"
        f"Affiliate offer URL (for the two CTAs): {offer_url}\n"
    )
    msg = _claude().messages.create(
        model=model, max_tokens=4000,
        system=_SYSTEM,
        messages=[{"role": "user", "content": user_prompt}],
    )
    html = next((b.text for b in msg.content if b.type == "text"), "").strip()
    # Strip accidental markdown fences if the model added them despite the rule
    html = re.sub(r"^```(?:html)?\s*", "", html)
    html = re.sub(r"\s*```$", "", html)

    word_count = len(re.findall(r"\w+", re.sub(r"<[^>]+>", " ", html)))
    cta_count = len(re.findall(r"<a [^>]*href=", html))

    saved = None
    if out_path or out_dir:
        p = Path(out_path) if out_path else Path(out_dir) / f"{_slugify(keyword)}.html"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(html, encoding="utf-8")
        saved = str(p)

    return {
        "keyword": keyword,
        "html_body": html if not saved else f"[written to {saved}]",
        "word_count": word_count,
        "cta_count": cta_count,
        "tokens_in": msg.usage.input_tokens,
        "tokens_out": msg.usage.output_tokens,
        "saved": saved,
    }


@tool(description="Sanity-check originality by sampling 16-word shingles from "
                  "the article and querying DuckDuckGo HTML for exact-match "
                  "hits. Free, no API key. Hits>0 means at least one phrase "
                  "appears verbatim elsewhere — review before publishing.",
      risk="low",
      params={"text":     {"type": "string",  "required": True},
              "sample_n": {"type": "integer", "required": False}})
def seo_plagiarism_check(text: str, sample_n: int = 5) -> dict:
    # Strip HTML, build shingles, sample N, query DDG HTML for exact phrase
    plain = re.sub(r"<[^>]+>", " ", text)
    plain = re.sub(r"\s+", " ", plain).strip()
    words = plain.split()
    if len(words) < 32:
        return {"error": "text too short for shingle check (<32 words)"}
    # 16-word shingles, every 40 words for sparse sampling
    shingles = [" ".join(words[i:i+16]) for i in range(0, len(words)-16, 40)]
    import random
    sample = random.sample(shingles, min(sample_n, len(shingles)))

    hits = []
    with httpx.Client(timeout=15, follow_redirects=True,
                      headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Chrome/121"}) as cli:
        for s in sample:
            quoted = f'"{s}"'
            try:
                r = cli.get("https://html.duckduckgo.com/html/", params={"q": quoted})
                # DDG returns "No results" in HTML when zero matches
                has_results = ("result__title" in r.text and "No results" not in r.text[:8000])
                hits.append({"shingle": s[:80] + "...", "hit": has_results})
            except httpx.HTTPError:
                hits.append({"shingle": s[:80] + "...", "hit": None, "error": "http"})

    hit_count = sum(1 for h in hits if h["hit"])
    return {
        "sampled": len(sample),
        "hits": hit_count,
        "details": hits,
        "verdict": (
            "clean" if hit_count == 0 else
            "review_recommended" if hit_count <= 1 else
            "likely_derivative — rewrite before publishing"
        ),
    }
