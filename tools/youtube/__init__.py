"""Module 13 — YouTube channel automation.

The course (Module 13) treats YouTube as the second leg of the organic
stack — weekly faceless review videos that compound over 12+ months.
The agent generates the script + thumbnail prompt; the human (or AI
voice) records, edits, uploads.

Script + thumbnail-prompt generation are pure LLM calls — testable here.
Channel creation and upload require Google OAuth (GOOGLE_OAUTH_CLIENT_JSON)
and are left as stubs until those creds are wired.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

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
    return s[:60] or "video"


_SCRIPT_SYSTEM = """You write YouTube scripts for affiliate-review videos.
Style: conversational, specific, no AI tells. The viewer should feel like
a friend who's done the research is telling them what to buy.

Structure — strict:
1. 3-second hook (pattern: bold claim or unexpected question, on screen <= 6 words)
2. Open loop ('I'll show you why X by the end of this video')
3. 5 numbered sections, each with a [TIMECODE 0:00] marker
4. CTA section: 'first link in the description' to the affiliate offer
5. Outro: soft re-CTA + sub prompt

Constraints:
- Plain text only. No markdown headings, no asterisks.
- No medical claims, no income claims, no 'guaranteed'.
- Reference the affiliate URL only as 'first link in the description' —
  never paste the URL into the spoken script.
- 130-150 words per minute is the spoken rate; target script length matches.
"""


@tool(description="Generate a YouTube script for an affiliate-review video. "
                  "Returns plain-text script with [TIMECODE] markers. Optional "
                  "out_path saves to disk.",
      risk="low",
      params={"keyword":   {"type": "string",  "required": True},
              "offer_url": {"type": "string",  "required": True,
                            "description": "the affiliate hop link (referenced as 'first link in description', not pasted in script)"},
              "minutes":   {"type": "integer", "required": False,
                            "description": "target spoken duration. default 8"},
              "out_path":  {"type": "string",  "required": False},
              "out_dir":   {"type": "string",  "required": False}})
def yt_write_script(keyword: str, offer_url: str, minutes: int = 8,
                    out_path: str | None = None,
                    out_dir: str | None = None) -> dict:
    model = os.environ.get("ANTHROPIC_MODEL", "claude-opus-4-7")
    target_words = minutes * 140
    user = (f"Write the YouTube script.\n"
            f"Topic / keyword: {keyword}\n"
            f"Target spoken duration: {minutes} minutes (~{target_words} words)\n"
            f"Affiliate offer (do NOT paste the URL in script — reference as "
            f"'first link in the description'): {offer_url}\n")
    msg = _claude().messages.create(
        model=model, max_tokens=4000,
        system=_SCRIPT_SYSTEM,
        messages=[{"role": "user", "content": user}],
    )
    script = next((b.text for b in msg.content if b.type == "text"), "").strip()
    word_count = len(re.findall(r"\w+", script))
    timecodes = len(re.findall(r"\[TIMECODE", script))

    saved = None
    if out_path or out_dir:
        p = Path(out_path) if out_path else Path(out_dir) / f"{_slugify(keyword)}.txt"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(script, encoding="utf-8")
        saved = str(p)

    return {
        "keyword": keyword,
        "script": script if not saved else f"[written to {saved}]",
        "word_count": word_count,
        "timecode_markers": timecodes,
        "target_words": target_words,
        "tokens_in": msg.usage.input_tokens,
        "tokens_out": msg.usage.output_tokens,
        "saved": saved,
    }


@tool(description="Generate three YouTube thumbnail prompts (variants) for an "
                  "image model, in the high-CTR review-video style. Returns "
                  "list of prompt strings ready for Flux/SDXL/Imagen.",
      risk="low",
      params={"keyword": {"type": "string", "required": True},
              "vibe":    {"type": "string", "required": False,
                          "description": "extra direction (e.g. 'shocked face + reaction')"}})
def yt_thumbnail_prompt(keyword: str, vibe: str = "shocked-reaction + bright text") -> dict:
    base = (f"YouTube thumbnail, 1280x720, ultra-bold high-contrast composition, "
            f"large readable text (3-5 words max), centered subject, dramatic "
            f"lighting, no copyrighted logos, no watermarks. Topic: {keyword}.")
    variants = [
        f"{base} Style: {vibe}. Yellow text on black stroke, red arrow pointing at the main element.",
        f"{base} Style: split-screen comparison (left=problem, right=solution), green checkmark on right side.",
        f"{base} Style: extreme close-up of subject, white text with red drop-shadow, '?' or '!' emphasis.",
    ]
    return {"keyword": keyword, "vibe": vibe, "variants": variants}


@tool(description="Upload a local video to the configured YouTube channel. "
                  "Requires GOOGLE_OAUTH_CLIENT_JSON + YT_CHANNEL_ID. NOT yet "
                  "wired — returns a contract placeholder so the agent doesn't "
                  "block earlier modules.",
      risk="irreversible",
      params={"video_path": {"type": "string", "required": True},
              "title":      {"type": "string", "required": True},
              "description":{"type": "string", "required": True},
              "tags":       {"type": "array",  "required": False},
              "privacy":    {"type": "string", "required": False,
                             "description": "public | unlisted | private. default unlisted."}})
def yt_upload(video_path: str, title: str, description: str,
              tags: list | None = None, privacy: str = "unlisted") -> dict:
    if not os.environ.get("GOOGLE_OAUTH_CLIENT_JSON"):
        return {
            "error": "GOOGLE_OAUTH_CLIENT_JSON not set",
            "next_step": "1) Create OAuth client in Google Cloud Console with YouTube Data API v3 scope. 2) Download client_secret.json. 3) Set GOOGLE_OAUTH_CLIENT_JSON=/path/to/client_secret.json in secrets.env. 4) Re-run.",
        }
    # When creds are present, wire to google-api-python-client resumable upload.
    return {
        "not_implemented": True,
        "would_upload": video_path,
        "title": title,
        "privacy": privacy,
        "note": "OAuth detected but uploader code not wired yet. Implement YouTube Data API v3 resumable upload here.",
    }
