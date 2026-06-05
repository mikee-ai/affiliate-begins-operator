"""Module 05 — Pre-lander builder.

The course (lesson 01) ranks 4 lander shapes:
  1. simple (headline+image+button) — high CTR, bad sales
  2. quiz — decent CTR, not great sales
  3. content (headline + image + medium story + CTA) — good CTR AND sales
  4. long-form story — best for supplements / weight-loss

For non-supplement offers like Doggy Dan, shape #3 is the course's
recommendation. That's what `lander_build` produces.

Optimization rules baked in (per lesson 03):
- mobile-first CSS: 18-22px body, 22-28px headline on mobile
- system fonts only (no web-font block; preserves PSI > 95)
- single inline CSS block (no external request)
- lazy-load hero image
- minimal JS: just the FB Pixel + Lead event on CTA click

The tool writes the HTML to disk. Deploy (to a domain) is a separate step
that's not in this tool — when the niche domain is bought, the operator
will move the file via the browser/WP/static-host adapter.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

from ..registry import tool


_TEMPLATE = """\
<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="index,follow">
<title>{title}</title>
<meta name="description" content="{meta_description}">
<style>
*{{box-sizing:border-box}}
html{{-webkit-text-size-adjust:100%}}
body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
  max-width:680px;margin:0 auto;padding:1rem 1.1rem;color:#1a1a1a;line-height:1.55;background:#fff}}
h1{{font-size:1.7rem;line-height:1.18;margin:.4rem 0 .6rem;font-weight:800;letter-spacing:-.01em}}
h2{{font-size:1.25rem;line-height:1.3;margin:1.5rem 0 .5rem;font-weight:700}}
.sub{{font-size:1.05rem;color:#444;margin:0 0 1rem;font-weight:500}}
p{{font-size:1.05rem;margin:.7rem 0}}
img{{max-width:100%;height:auto;border-radius:10px;display:block;margin:.8rem auto}}
.cta{{display:block;width:100%;padding:18px 14px;background:#e8542b;color:#fff;text-align:center;
  font-weight:800;border:0;border-radius:9px;text-decoration:none;margin:1.6rem 0 1rem;
  font-size:1.18rem;letter-spacing:.01em;box-shadow:0 2px 8px rgba(232,84,43,.25)}}
.cta:hover{{background:#d34a23}}
.proof{{background:#f6f4ee;border-left:3px solid #c8350e;padding:.75rem 1rem;margin:1rem 0;font-size:.98rem;color:#333}}
.proof em{{font-style:italic;color:#666;display:block;margin-top:.3rem;font-size:.9rem}}
.disclaimer{{font-size:.78rem;color:#888;border-top:1px solid #eee;padding-top:1rem;margin-top:2rem;line-height:1.45}}
.disclaimer a{{color:#888;text-decoration:underline}}
@media (min-width:680px){{
  h1{{font-size:2.1rem}}
  h2{{font-size:1.45rem}}
  p,.sub{{font-size:1.12rem}}
}}
</style></head>
<body>
<h1>{headline}</h1>
<p class="sub">{subheadline}</p>
<img src="{hero_img}" alt="{hero_alt}" loading="lazy">
{body_html}
{proof_html}
<a class="cta" id="cta" href="{offer_url}" rel="nofollow sponsored noopener" target="_blank">{cta_text}</a>
{secondary_body_html}
<a class="cta" id="cta2" href="{offer_url}" rel="nofollow sponsored noopener" target="_blank">{cta_text}</a>
<div class="disclaimer">
<p><strong>Affiliate disclosure:</strong> This page contains affiliate links. If you make a purchase
through these links, we may receive a commission at no extra cost to you. Results not typical;
individual results vary. {extra_disclosure}</p>
</div>
{pixel_block}
<script>
(function(){{
  var cta1=document.getElementById('cta'), cta2=document.getElementById('cta2');
  function lead(){{ try{{ if(window.fbq) fbq('track','Lead'); }}catch(e){{}} }}
  if(cta1) cta1.addEventListener('click', lead);
  if(cta2) cta2.addEventListener('click', lead);
  try{{ if(window.fbq) fbq('track','ViewContent'); }}catch(e){{}}
}})();
</script>
</body></html>
"""


_PIXEL_BLOCK = """\
<!-- Facebook Pixel -->
<script>
!function(f,b,e,v,n,t,s){{if(f.fbq)return;n=f.fbq=function(){{n.callMethod?
n.callMethod.apply(n,arguments):n.queue.push(arguments)}};if(!f._fbq)f._fbq=n;
n.push=n;n.loaded=!0;n.version='2.0';n.queue=[];t=b.createElement(e);t.async=!0;
t.src=v;s=b.getElementsByTagName(e)[0];s.parentNode.insertBefore(t,s)}}(window,
document,'script','https://connect.facebook.net/en_US/fbevents.js');
fbq('init', '{pixel_id}');
fbq('track', 'PageView');
</script>
<noscript><img height="1" width="1" style="display:none"
src="https://www.facebook.com/tr?id={pixel_id}&ev=PageView&noscript=1"/></noscript>
"""


def _proof_html(proof_blurbs):
    if not proof_blurbs:
        return ""
    out = []
    for p in proof_blurbs:
        if isinstance(p, str):
            out.append(f'<div class="proof">{p}</div>')
        else:
            quote = p.get("quote", "")
            byline = p.get("byline", "")
            out.append(f'<div class="proof">{quote}'
                       + (f'<em>— {byline}</em>' if byline else "")
                       + '</div>')
    return "\n".join(out)


def _body_html(paragraphs, start, stop):
    """Render paragraphs[start:stop]; first occurrence of a heading-like
    paragraph (prefix '## ') becomes <h2>."""
    out = []
    for para in paragraphs[start:stop]:
        if para.startswith("## "):
            out.append(f"<h2>{para[3:].strip()}</h2>")
        else:
            out.append(f"<p>{para.strip()}</p>")
    return "\n".join(out)


def _slugify(s):
    s = re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower()
    return s[:60] or "lander"


@tool(description="Build a content-style pre-lander HTML file (the course's "
                  "shape #3: headline + hero image + medium-form story + CTA). "
                  "Writes to out_path. Embeds the FB Pixel and ViewContent/Lead "
                  "events automatically when pixel_id is set (or FB_PIXEL_ID "
                  "env var is present). Includes FTC affiliate disclosure.",
      risk="low",
      params={
          "out_path":       {"type": "string", "required": True,
                             "description": "where to write the .html (will overwrite)"},
          "headline":       {"type": "string", "required": True,
                             "description": "the curiosity hook (the 80%-of-CTR field per lesson 04)"},
          "subheadline":    {"type": "string", "required": True},
          "hero_img":       {"type": "string", "required": True,
                             "description": "URL or absolute path to the hero image"},
          "hero_alt":       {"type": "string", "required": False},
          "body_paragraphs":{"type": "array",  "required": True,
                             "description": "list of paragraphs (3-7 recommended). "
                                            "Prefix with '## ' to render as <h2>."},
          "offer_url":      {"type": "string", "required": True,
                             "description": "the affiliate hop link"},
          "cta_text":       {"type": "string", "required": False},
          "proof_blurbs":   {"type": "array",  "required": False,
                             "description": "list of strings or {quote, byline} objects"},
          "pixel_id":       {"type": "string", "required": False,
                             "description": "FB Pixel ID. Falls back to FB_PIXEL_ID env."},
          "meta_description":{"type":"string","required": False},
          "extra_disclosure":{"type":"string","required": False,
                             "description": "additional disclaimer text appended to the FTC line"},
      })
def lander_build(
    out_path: str,
    headline: str,
    subheadline: str,
    hero_img: str,
    body_paragraphs: list,
    offer_url: str,
    hero_alt: str = "",
    cta_text: str = "Yes — Show Me",
    proof_blurbs: list | None = None,
    pixel_id: str | None = None,
    meta_description: str = "",
    extra_disclosure: str = "",
) -> dict:
    pid = pixel_id or os.environ.get("FB_PIXEL_ID", "")
    # Split body into top half + bottom half so CTA repeats mid-page (course
    # recommends two CTAs for long-ish pages: one above-fold, one near the end)
    n = len(body_paragraphs)
    half = max(1, (n + 1) // 2) if n > 2 else n

    html = _TEMPLATE.format(
        title=headline,
        meta_description=meta_description or subheadline[:155],
        headline=headline,
        subheadline=subheadline,
        hero_img=hero_img,
        hero_alt=hero_alt or headline,
        body_html=_body_html(body_paragraphs, 0, half),
        secondary_body_html=_body_html(body_paragraphs, half, n) if n > half else "",
        proof_html=_proof_html(proof_blurbs),
        offer_url=offer_url,
        cta_text=cta_text,
        extra_disclosure=extra_disclosure,
        pixel_block=_PIXEL_BLOCK.format(pixel_id=pid) if pid else "",
    )

    p = Path(out_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(html, encoding="utf-8")
    return {
        "written": str(p),
        "bytes": len(html),
        "has_pixel": bool(pid),
        "paragraphs": n,
        "ctas": 2,
        "slug": _slugify(headline),
    }
