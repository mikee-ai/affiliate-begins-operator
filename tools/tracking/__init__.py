"""Module 06 — Pixel + postback wiring.

The course walks through three things in this module:
  1. Create + connect a FB Pixel to the lander
  2. Configure Digistore24 / Clickbank tracking integrations (UI-only on the
     third-party side — no public API to automate)
  3. Map URL → ViewContent and button → Lead in FB Event Setup Tool

(2) is unautomatable: Clickbank and Digistore24 require manual clicks in
their vendor dashboards (per lesson 02/04: "name it anything, paste your
Facebook pixel here, select 'order form', click save"). So these tools
return ACTIONABLE setup instructions instead of pretending to call
APIs that do not exist. (1) and (3) are partly automatable — pixel
injection works for existing landers, and the FB Conversions API can be
test-pinged to verify the Pixel ID + Access Token combo before going live.

For new landers, prefer `lander_build` which already injects the pixel
correctly. `tracking_inject_pixel` is for retrofitting existing pages.
"""
from __future__ import annotations

import os
from pathlib import Path

import httpx

from ..registry import tool


_PIXEL_HEAD_BLOCK = """\
<!-- Facebook Pixel -->
<script>
!function(f,b,e,v,n,t,s){if(f.fbq)return;n=f.fbq=function(){n.callMethod?
n.callMethod.apply(n,arguments):n.queue.push(arguments)};if(!f._fbq)f._fbq=n;
n.push=n;n.loaded=!0;n.version='2.0';n.queue=[];t=b.createElement(e);t.async=!0;
t.src=v;s=b.getElementsByTagName(e)[0];s.parentNode.insertBefore(t,s)}(window,
document,'script','https://connect.facebook.net/en_US/fbevents.js');
fbq('init', '{pixel_id}');
fbq('track', 'PageView');
fbq('track', 'ViewContent');
</script>
<noscript><img height="1" width="1" style="display:none"
src="https://www.facebook.com/tr?id={pixel_id}&ev=PageView&noscript=1"/></noscript>
"""


@tool(description="Retrofit an existing lander HTML with the FB Pixel (base + "
                  "PageView + ViewContent + noscript fallback). For new landers "
                  "prefer lander_build which embeds the pixel automatically.",
      risk="low",
      params={"lander_path": {"type": "string", "required": True},
              "pixel_id":    {"type": "string", "required": False,
                              "description": "Falls back to FB_PIXEL_ID env."}})
def tracking_inject_pixel(lander_path: str, pixel_id: str | None = None) -> dict:
    pid = pixel_id or os.environ.get("FB_PIXEL_ID")
    if not pid:
        return {"error": "FB_PIXEL_ID not provided"}
    p = Path(lander_path)
    html = p.read_text(encoding="utf-8")
    if f"fbq('init', '{pid}'" in html or f"fbq('init','{pid}'" in html:
        return {"already_present": True, "pixel_id": pid, "path": str(p)}
    block = _PIXEL_HEAD_BLOCK.replace("{pixel_id}", pid)
    if "</head>" not in html:
        return {"error": "no </head> in lander — cannot inject pixel"}
    html = html.replace("</head>", block + "\n</head>", 1)
    p.write_text(html, encoding="utf-8")
    return {"patched": str(p), "pixel_id": pid, "bytes": len(html)}


@tool(description="Return step-by-step Clickbank vendor-tracking setup "
                  "instructions for a given vendor + pixel. Clickbank's "
                  "tracking config is UI-only (no API), so the agent's job is "
                  "to surface the exact steps and URL for the human to click "
                  "through.",
      risk="low",
      params={"vendor_nickname": {"type": "string", "required": True},
              "pixel_id":        {"type": "string", "required": True}})
def tracking_bind_clickbank(vendor_nickname: str, pixel_id: str) -> dict:
    return {
        "platform": "clickbank",
        "vendor": vendor_nickname,
        "pixel_id": pixel_id,
        "setup_url": "https://accounts.clickbank.net/account/myProductsPage.htm",
        "steps": [
            "Log in to your Clickbank affiliate account",
            "Settings → My Account → Tracking (top nav)",
            f"Add new tracking source: name='Facebook Ads', pixel_id={pixel_id}",
            "Save",
            "Settings → Integrations → Facebook → Add integration",
            f"Paste pixel_id {pixel_id} + your FB Conversions API access token",
            "Test connection — should return 'success to our IP and call'",
            f"Use hop link: https://hop.clickbank.net/?affiliate=YOUR_NICKNAME&vendor={vendor_nickname}&tid=FB",
        ],
        "note": "Clickbank does not expose a public API for tracking configuration. This is a UI walkthrough.",
        "verification": "After setup, run tracking_capi_test(pixel_id, access_token) to confirm the combo accepts events.",
    }


@tool(description="Return step-by-step Digistore24 tracking + S2S-postback "
                  "setup instructions for a given product + pixel. Per Module "
                  "06 lesson 02. Digistore24 has a public API for some "
                  "tracking ops but the canonical flow the course teaches is "
                  "UI-driven, so we surface the steps.",
      risk="low",
      params={"product_id":         {"type": "string", "required": True},
              "pixel_id":            {"type": "string", "required": True},
              "capi_access_token":   {"type": "string", "required": False}})
def tracking_bind_digistore24(product_id: str, pixel_id: str,
                              capi_access_token: str | None = None) -> dict:
    token_hint = capi_access_token or os.environ.get("FB_GRAPH_ACCESS_TOKEN", "<your_FB_CAPI_token>")
    return {
        "platform": "digistore24",
        "product_id": product_id,
        "pixel_id": pixel_id,
        "setup_url": "https://www.digistore24.com/dashboard/account/tracking",
        "steps": [
            "Log in to your Digistore24 vendor/affiliate account",
            "Account → Tracking → 'Set up new tracking'",
            f"Name='Facebook Ads', insert Facebook pixel id {pixel_id}, select 'Order form' only (NOT 'order confirmation' or 'both')",
            "Save",
            "Account → S2S Postback → 'Add postback integration' → 'Facebook integration'",
            f"Paste pixel_id={pixel_id} + access_token={token_hint}",
            "Click Save → Test connection → should return 'congratulations, your service reported a success to our IP and call'",
            f"Affiliate link for this product: https://www.digistore24.com/redir/{product_id}/YOUR_NICKNAME/",
        ],
        "note": "Module 06 lesson 02 walks this exactly. Order-form-only is critical — other selections fire on the wrong event.",
        "verification": "After setup, run tracking_capi_test(pixel_id, access_token) and ensure FB Events Manager shows the test event.",
    }


@tool(description="Send a test event to the FB Conversions API to verify the "
                  "Pixel ID + Access Token combo. Returns the FB Graph "
                  "response. Use with test_event_code='TEST' so the event lands "
                  "in FB Events Manager → Test Events tab (not production).",
      risk="low",
      params={"pixel_id":        {"type": "string", "required": True},
              "access_token":    {"type": "string", "required": False,
                                  "description": "Falls back to FB_GRAPH_ACCESS_TOKEN env."},
              "test_event_code": {"type": "string", "required": False,
                                  "description": "Routes the event to FB Test Events. Default 'TEST'."},
              "event_name":      {"type": "string", "required": False,
                                  "description": "Default 'PageView'."}})
def tracking_capi_test(pixel_id: str, access_token: str | None = None,
                       test_event_code: str = "TEST",
                       event_name: str = "PageView") -> dict:
    token = access_token or os.environ.get("FB_GRAPH_ACCESS_TOKEN")
    if not token:
        return {"error": "FB_GRAPH_ACCESS_TOKEN not provided"}
    import time
    url = f"https://graph.facebook.com/v18.0/{pixel_id}/events"
    payload = {
        "data": [{
            "event_name": event_name,
            "event_time": int(time.time()),
            "action_source": "website",
            "event_source_url": "https://example.com/affiliate-begins-test",
            "user_data": {
                # Hashed test placeholder — FB requires at least one user-data field
                "client_ip_address": "127.0.0.1",
                "client_user_agent": "affiliate-begins-operator-test/1.0",
            },
        }],
        "test_event_code": test_event_code,
        "access_token": token,
    }
    try:
        with httpx.Client(timeout=15) as cli:
            r = cli.post(url, json=payload)
        return {"status_code": r.status_code, "response": r.json() if r.headers.get("content-type","").startswith("application/json") else r.text[:500]}
    except httpx.HTTPError as e:
        return {"error": "http_error", "message": str(e)}
