"""Modules 02, 07, 08, 09, 10 — Facebook Ads workflow.

Module 02 (account warmup) uses the browser layer (PlaywrightHumanSession)
because BM creation + warmup are inherently UI flows. Modules 07/08/09
(campaign creation, conversion pivot, scaling) use the FB Marketing API
v18.0 directly — faster, more reliable, and supports `status=PAUSED`
natively so we can stand up campaign structure for $0 and let the user
unpause manually when ready.

Cost-minimum posture: every campaign/adset/ad created by these tools is
**forced to PAUSED**. No flag can override that here — the only way to
serve impressions is for the human to unpause inside business.facebook.com.

Required env (set in secrets.env) for Modules 07-09:
- FB_GRAPH_ACCESS_TOKEN  (system-user or marketing-API token with ads_management scope)
- FB_AD_ACCOUNT_ID       (act_<digits> — the `act_` prefix is added if missing)
"""
from __future__ import annotations

import asyncio
import os
from pathlib import Path

import httpx

from ..registry import tool
from browser.playwright_human import PlaywrightHumanSession
from browser.session import ClickTarget


def _run(coro):
    """Bridge async browser code into sync tool calls Claude can invoke."""
    return asyncio.run(coro)


# ============================================================================
# FB Marketing API helpers (Modules 07-09)
# ============================================================================

_FB_API_VERSION = "v18.0"


def _missing_marketing_creds():
    miss = [k for k in ("FB_GRAPH_ACCESS_TOKEN", "FB_AD_ACCOUNT_ID")
            if not os.environ.get(k)]
    return miss or None


def _ad_account():
    # Safe lookup — when missing, _graph() will return a missing_credentials
    # payload before this string is ever sent to FB.
    a = os.environ.get("FB_AD_ACCOUNT_ID", "act_MISSING")
    return a if a.startswith("act_") else f"act_{a}"


def _graph(method: str, path: str, **kwargs):
    """Single FB Graph API call. Returns (status_code, json_body)."""
    miss = _missing_marketing_creds()
    if miss:
        return 0, {"error": "missing_credentials", "missing": miss}
    token = os.environ["FB_GRAPH_ACCESS_TOKEN"]
    url = f"https://graph.facebook.com/{_FB_API_VERSION}/{path}"
    params = kwargs.pop("params", {}) or {}
    params["access_token"] = token
    try:
        with httpx.Client(timeout=60) as cli:
            r = cli.request(method, url, params=params, **kwargs)
        body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {"raw": r.text[:600]}
        return r.status_code, body
    except httpx.HTTPError as e:
        return 0, {"error": "http_error", "message": str(e)}


# ============================================================================
# Module 02 — BM open + profile warmup (UI flows, browser-driven)
# ============================================================================

@tool(description="Open business.facebook.com, log in with credentials from "
                  "FB_EMAIL/FB_PASSWORD, and confirm Business Manager exists.",
      risk="low")
def fb_open_business_manager() -> dict:
    async def go():
        s = PlaywrightHumanSession()
        await s.open()
        try:
            await s.goto("https://business.facebook.com/")
            if "login" in (await s.url()):
                await s.type(ClickTarget(selector="input[name='email']"), os.environ["FB_EMAIL"])
                await s.type(ClickTarget(selector="input[name='pass']"), os.environ["FB_PASSWORD"], secret=True)
                await s.click(ClickTarget(selector="button[name='login']"))
                await s.wait_for("[aria-label='Business Manager']", timeout_ms=30_000)
            await s.scroll(400)
            return {"url": await s.url(), "ok": True}
        finally:
            await s.close()
    return _run(go())


@tool(description="Warmup routine: browse the FB feed casually for `minutes` to "
                  "age the profile/cookies before doing real ad work. Module 02 "
                  "of the course is emphatic — fresh ad accounts that immediately "
                  "launch campaigns get flagged.",
      risk="low")
def fb_warmup_profile(minutes: int = 8) -> dict:
    async def go():
        s = PlaywrightHumanSession()
        await s.open()
        try:
            await s.goto("https://www.facebook.com/")
            end = asyncio.get_event_loop().time() + minutes * 60
            while asyncio.get_event_loop().time() < end:
                await s.scroll(600)
                await asyncio.sleep(2.5)
                await s.scroll(900)
                await asyncio.sleep(3.0)
            return {"warmed_minutes": minutes}
        finally:
            await s.close()
    return _run(go())


# ============================================================================
# Module 07 — Traffic test (Marketing API, status=PAUSED)
# ============================================================================

@tool(description="List recent campaigns in the configured ad account. "
                  "Verification tool — read-only.",
      risk="low",
      params={"limit": {"type": "integer", "required": False}})
def fb_list_campaigns(limit: int = 25) -> dict:
    status, body = _graph(
        "GET", f"{_ad_account()}/campaigns",
        params={"fields": "id,name,status,effective_status,objective,daily_budget,created_time",
                "limit": limit},
    )
    if status != 200:
        return {"error": status, "body": body}
    return {"count": len(body.get("data", [])), "campaigns": body.get("data", [])}


@tool(description="Create a Traffic-objective test campaign as taught in Module "
                  "07. Forced to status=PAUSED — never serves impressions until "
                  "you unpause manually in business.facebook.com. Returns the "
                  "campaign id for follow-up adset/ad creation.",
      risk="high",
      params={"name":          {"type": "string", "required": True,
                                "description": "campaign name (e.g. 'dog-training traffic-test 2026-05')"},
              "daily_budget":  {"type": "number", "required": True,
                                "description": "campaign-level daily budget in USD. The smallest viable test is $1."},
              "spend_cap":     {"type": "number", "required": False,
                                "description": "lifetime spend cap in USD. Default: 5x daily_budget."}})
def fb_create_traffic_campaign(name: str, daily_budget: float,
                                spend_cap: float | None = None) -> dict:
    cap = spend_cap if spend_cap else daily_budget * 5
    status, body = _graph(
        "POST", f"{_ad_account()}/campaigns",
        data={
            "name": name,
            "objective": "OUTCOME_TRAFFIC",
            "status": "PAUSED",                  # FORCED — see module docstring
            "special_ad_categories": "[]",
            "daily_budget": int(daily_budget * 100),   # FB API expects cents
            "spend_cap": int(cap * 100),
        },
    )
    if status != 200:
        return {"error": status, "body": body}
    return {"campaign_id": body.get("id"), "status": "PAUSED",
            "daily_budget_usd": daily_budget, "spend_cap_usd": cap,
            "next_step": "Create adsets under this campaign with fb_create_adset(...). All forced PAUSED."}


@tool(description="Create an adset under a campaign. Targets by FB Audience "
                  "Network interests OR a custom-audience id. Forced "
                  "status=PAUSED. Module 07's 3x3 matrix is built by calling "
                  "this 9 times with different (angle_name, audience) pairs.",
      risk="high",
      params={"campaign_id":   {"type": "string", "required": True},
              "name":          {"type": "string", "required": True,
                                "description": "adset name (e.g. 'angle:recall x audience:lal-1pct')"},
              "daily_budget":  {"type": "number", "required": True,
                                "description": "adset daily budget in USD. Smallest viable = $1."},
              "destination_url":{"type": "string", "required": True,
                                "description": "lander URL the ad sends traffic to"},
              "interests":     {"type": "array",  "required": False,
                                "description": "list of FB interest IDs (strings). Use either interests or custom_audience_id."},
              "custom_audience_id":{"type": "string", "required": False,
                                "description": "FB custom or lookalike audience id"},
              "countries":     {"type": "array",  "required": False,
                                "description": "ISO-2 codes (default ['US'])"},
              "age_min":       {"type": "integer", "required": False},
              "age_max":       {"type": "integer", "required": False}})
def fb_create_adset(campaign_id: str, name: str, daily_budget: float,
                    destination_url: str,
                    interests: list | None = None,
                    custom_audience_id: str | None = None,
                    countries: list | None = None,
                    age_min: int = 25, age_max: int = 65) -> dict:
    targeting = {
        "geo_locations": {"countries": countries or ["US"]},
        "age_min": age_min, "age_max": age_max,
    }
    if interests:
        targeting["flexible_spec"] = [{"interests": [{"id": i} for i in interests]}]
    if custom_audience_id:
        targeting["custom_audiences"] = [{"id": custom_audience_id}]

    status, body = _graph(
        "POST", f"{_ad_account()}/adsets",
        data={
            "name": name,
            "campaign_id": campaign_id,
            "status": "PAUSED",
            "daily_budget": int(daily_budget * 100),
            "billing_event": "IMPRESSIONS",
            "optimization_goal": "LINK_CLICKS",
            "destination_type": "WEBSITE",
            "targeting": str(targeting).replace("'", '"'),
        },
    )
    if status != 200:
        return {"error": status, "body": body}
    return {"adset_id": body.get("id"), "status": "PAUSED",
            "daily_budget_usd": daily_budget, "destination_url": destination_url}


@tool(description="Create a Lookalike Audience from an existing Custom Audience "
                  "seed via the Marketing API. The lookalike inherits whatever "
                  "the seed audience contains (lander visitors via Pixel, "
                  "hashed customer list, etc).",
      risk="high",
      params={"seed_audience_id": {"type": "string", "required": True},
              "country":          {"type": "string", "required": True,
                                   "description": "ISO-2 (e.g. 'US')"},
              "ratio_pct":        {"type": "integer", "required": False,
                                   "description": "1..10 (% of country population). Default 1 (most similar)."},
              "name":             {"type": "string", "required": False}})
def fb_create_lookalike(seed_audience_id: str, country: str,
                         ratio_pct: int = 1, name: str | None = None) -> dict:
    nm = name or f"LAL {ratio_pct}% {country} of {seed_audience_id}"
    spec = ('{"type":"similarity","country":"' + country
            + '","ratio":' + str(ratio_pct / 100.0) + '}')
    status, body = _graph(
        "POST", f"{_ad_account()}/customaudiences",
        data={
            "name": nm,
            "subtype": "LOOKALIKE",
            "origin_audience_id": seed_audience_id,
            "lookalike_spec": spec,
        },
    )
    if status != 200:
        return {"error": status, "body": body}
    return {"audience_id": body.get("id"), "name": nm,
            "country": country, "ratio_pct": ratio_pct}


@tool(description="Upload a SHA-256-hashed Custom Audience CSV/TXT as a seed "
                  "audience. The file must contain one SHA-256 hash per line "
                  "(lowercased email or phone, salt-free per FB's spec).",
      risk="high",
      params={"hash_file": {"type": "string", "required": True,
                            "description": "absolute path to .csv or .txt with one SHA-256 hash per line"},
              "name":      {"type": "string", "required": True,
                            "description": "audience label inside FB"},
              "description":{"type": "string", "required": False}})
def fb_upload_custom_audience(hash_file: str, name: str, description: str = "") -> dict:
    path = Path(hash_file)
    if not path.exists():
        return {"error": "hash_file not found", "path": str(path)}
    # Step 1: create empty audience
    status, body = _graph(
        "POST", f"{_ad_account()}/customaudiences",
        data={
            "name": name,
            "subtype": "CUSTOM",
            "description": description or "operator-uploaded hashed list",
            "customer_file_source": "USER_PROVIDED_ONLY",
        },
    )
    if status != 200:
        return {"error": status, "body": body, "stage": "create_audience"}
    audience_id = body["id"]
    # Step 2: upload hashes in batches (FB caps payload at ~10k per request)
    hashes = [ln.strip() for ln in path.open() if ln.strip()]
    batch_size = 5000
    added = 0
    for i in range(0, len(hashes), batch_size):
        chunk = hashes[i:i+batch_size]
        payload = ('{"schema":"EMAIL_SHA256","data":'
                   + str([[h] for h in chunk]).replace("'", '"') + '}')
        s2, b2 = _graph(
            "POST", f"{audience_id}/users",
            data={"payload": payload},
        )
        if s2 != 200:
            return {"error": s2, "body": b2, "stage": "upload_users",
                    "audience_id": audience_id, "added": added}
        added += len(chunk)
    return {"audience_id": audience_id, "rows_uploaded": added, "name": name}


# ============================================================================
# Module 08 — Conversion campaign (pivot from winning Traffic adset)
# ============================================================================

@tool(description="Duplicate winning Traffic-campaign adsets into a new "
                  "Conversion-objective campaign optimised for Lead events. "
                  "Forced status=PAUSED. Per Module 08: after the Traffic test "
                  "names a winning angle+audience pair, you pivot to the "
                  "Conversion objective + the 4-level structure.",
      risk="high",
      params={"name":             {"type": "string", "required": True},
              "winning_adset_ids":{"type": "array",  "required": True,
                                   "description": "list of adset ids from the Traffic test that hit your CTR/CPC thresholds"},
              "daily_budget":     {"type": "number", "required": True,
                                   "description": "per-adset daily budget in USD. Smallest viable = $5."},
              "pixel_id":         {"type": "string", "required": False,
                                   "description": "FB Pixel id. Falls back to FB_PIXEL_ID env."},
              "event_name":       {"type": "string", "required": False,
                                   "description": "default 'Lead'. Switch to 'Purchase' after >=50 weekly leads per Module 08."}})
def fb_create_conversion_campaign(name: str, winning_adset_ids: list,
                                   daily_budget: float,
                                   pixel_id: str | None = None,
                                   event_name: str = "Lead") -> dict:
    pid = pixel_id or os.environ.get("FB_PIXEL_ID")
    if not pid:
        return {"error": "missing_pixel_id", "next_step": "set FB_PIXEL_ID in secrets.env or pass pixel_id"}
    # 1) Create the campaign
    status, body = _graph(
        "POST", f"{_ad_account()}/campaigns",
        data={
            "name": name,
            "objective": "OUTCOME_LEADS",
            "status": "PAUSED",
            "special_ad_categories": "[]",
        },
    )
    if status != 200:
        return {"error": status, "body": body, "stage": "create_campaign"}
    campaign_id = body["id"]
    # 2) For each winning adset, fetch its targeting and duplicate into the new campaign
    created = []
    for src_id in winning_adset_ids:
        s2, b2 = _graph("GET", src_id, params={"fields": "name,targeting,destination_type"})
        if s2 != 200:
            return {"error": s2, "body": b2, "stage": "read_source_adset", "src_id": src_id}
        new_name = (b2.get("name", "") + " · CONV") or "converted adset"
        s3, b3 = _graph(
            "POST", f"{_ad_account()}/adsets",
            data={
                "name": new_name,
                "campaign_id": campaign_id,
                "status": "PAUSED",
                "daily_budget": int(daily_budget * 100),
                "billing_event": "IMPRESSIONS",
                "optimization_goal": "OFFSITE_CONVERSIONS",
                "promoted_object": '{"pixel_id":"' + pid + '","custom_event_type":"' + event_name.upper() + '"}',
                "targeting": str(b2.get("targeting", {})).replace("'", '"'),
            },
        )
        if s3 != 200:
            return {"error": s3, "body": b3, "stage": "create_conv_adset", "src_id": src_id}
        created.append({"src": src_id, "new": b3.get("id"), "name": new_name})
    return {"campaign_id": campaign_id, "status": "PAUSED",
            "adsets_created": created, "optimizing_for": event_name,
            "pixel_id": pid}


# ============================================================================
# Module 09 — Scaling
# ============================================================================

@tool(description="Vertical scale: bump an adset's daily budget by `pct` "
                  "(Module 09 default: +20% every 48h). Returns the new budget. "
                  "Does NOT unpause the adset — that stays the human's call.",
      risk="high",
      params={"adset_id": {"type": "string",  "required": True},
              "pct":      {"type": "integer", "required": False,
                           "description": "percent increase. default 20."}})
def fb_vertical_scale(adset_id: str, pct: int = 20) -> dict:
    # 1) Read current budget
    status, body = _graph("GET", adset_id, params={"fields": "name,daily_budget,status"})
    if status != 200:
        return {"error": status, "body": body, "stage": "read"}
    current_cents = int(body.get("daily_budget", 0))
    new_cents = int(current_cents * (1 + pct / 100.0))
    # 2) Set new budget
    s2, b2 = _graph("POST", adset_id, data={"daily_budget": new_cents})
    if s2 != 200:
        return {"error": s2, "body": b2, "stage": "write"}
    return {
        "adset_id": adset_id, "name": body.get("name"),
        "old_budget_usd": current_cents / 100,
        "new_budget_usd": new_cents / 100,
        "pct_applied": pct,
        "status": body.get("status"),
    }


@tool(description="Horizontal scale: duplicate a winning adset into the same "
                  "campaign with a fresh lookalike audience (Module 09 default: "
                  "ratio_pct one step out from the original — if seed was 1%, "
                  "duplicate to 2%). New adset forced PAUSED.",
      risk="high",
      params={"adset_id":     {"type": "string",  "required": True,
                               "description": "the winning adset to duplicate"},
              "new_audience_id":{"type": "string", "required": True,
                               "description": "the fresh lookalike to target"},
              "name_suffix":  {"type": "string", "required": False,
                               "description": "appended to the new adset name. default '· dup'"}})
def fb_horizontal_duplicate(adset_id: str, new_audience_id: str,
                             name_suffix: str = "· dup") -> dict:
    # Read source adset
    status, body = _graph(
        "GET", adset_id,
        params={"fields": "name,campaign_id,daily_budget,billing_event,optimization_goal,targeting,destination_type,promoted_object"},
    )
    if status != 200:
        return {"error": status, "body": body, "stage": "read_source"}
    # Swap targeting.custom_audiences to the new one
    targeting = body.get("targeting", {}) or {}
    targeting["custom_audiences"] = [{"id": new_audience_id}]
    payload = {
        "name": f'{body.get("name", "adset")} {name_suffix}',
        "campaign_id": body["campaign_id"],
        "status": "PAUSED",
        "daily_budget": body["daily_budget"],
        "billing_event": body.get("billing_event", "IMPRESSIONS"),
        "optimization_goal": body.get("optimization_goal", "LINK_CLICKS"),
        "targeting": str(targeting).replace("'", '"'),
    }
    if body.get("promoted_object"):
        payload["promoted_object"] = str(body["promoted_object"]).replace("'", '"')
    s2, b2 = _graph("POST", f"{_ad_account()}/adsets", data=payload)
    if s2 != 200:
        return {"error": s2, "body": b2, "stage": "create_dup"}
    return {"new_adset_id": b2.get("id"), "src_adset_id": adset_id,
            "new_audience_id": new_audience_id, "status": "PAUSED"}


@tool(description="Read campaign-level insights (spend, impressions, clicks, "
                  "CTR, CPC, conversions) for the last N days. Module 08's "
                  "metric columns are derived from these fields. Read-only.",
      risk="low",
      params={"campaign_id": {"type": "string",  "required": True},
              "days":        {"type": "integer", "required": False,
                              "description": "default 7"}})
def fb_campaign_insights(campaign_id: str, days: int = 7) -> dict:
    status, body = _graph(
        "GET", f"{campaign_id}/insights",
        params={
            "fields": "spend,impressions,clicks,ctr,cpc,actions,cost_per_action_type",
            "date_preset": f"last_{days}d" if days in (7, 14, 28, 30, 90) else "last_7d",
        },
    )
    if status != 200:
        return {"error": status, "body": body}
    return {"campaign_id": campaign_id, "days": days, "data": body.get("data", [])}
