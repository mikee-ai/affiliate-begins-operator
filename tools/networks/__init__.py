"""Module 03 — Networks & offers (Clickbank, Digistore24, MaxBounty).

Clickbank's public marketplace is JS-rendered and CloudFront-gated, so anonymous
search returns no usable data. Live gravity/EPC requires a logged-in CB account.
Until the browser-layer scrape is wired, clickbank_top_offers reads from a
curated dataset of publicly documented evergreen offers (see data/).

Digistore24 ships with a real public Marketplace API; that one's live when the
API key is set.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import httpx

from ..registry import tool

_DATA_DIR = Path(__file__).parent / "data"


def _load_curated(network: str) -> dict:
    p = _DATA_DIR / f"{network}_offers.json"
    if not p.exists():
        return {}
    return json.loads(p.read_text())


def _match_niche_keys(catalog: dict, niche: str) -> list[str]:
    """Return catalog keys (niche names) that match the query niche."""
    q = niche.lower().strip()
    keys = [k for k in catalog if not k.startswith("_")]
    # exact
    if q in keys:
        return [q]
    # word overlap (e.g. 'puppy training' -> 'dog training')
    q_words = set(q.split())
    matches = [k for k in keys if q_words & set(k.split())]
    return matches


@tool(description="Search the Clickbank marketplace for offers in `niche`. "
                  "Returns offers sorted by max plausible gravity. NOTE: this "
                  "currently reads from a curated dataset of evergreen public "
                  "offers (live marketplace scrape requires a logged-in CB "
                  "account; will be wired via the browser layer later). The "
                  "agent should use these to plan, then verify current gravity "
                  "in CB Marketplace before committing real ad spend.",
      params={
          "niche":   {"type": "string", "required": True},
          "min_gravity": {"type": "number", "required": False},
          "limit":   {"type": "integer", "required": False},
      })
def clickbank_top_offers(niche: str, min_gravity: float = 5, limit: int = 10) -> dict:
    catalog = _load_curated("clickbank")
    if not catalog:
        return {"error": "curated dataset missing", "niche": niche}

    keys = _match_niche_keys(catalog, niche)
    if not keys:
        return {
            "niche": niche,
            "data_source": catalog.get("_meta", {}).get("verified_at", "curated"),
            "count": 0,
            "offers": [],
            "available_niches": [k for k in catalog if not k.startswith("_")],
            "note": "No curated offers for this niche. Use a covered niche or wire the browser-layer scrape.",
        }

    # Gather + filter + sort
    offers = []
    for k in keys:
        offers.extend(catalog[k])
    filtered = [o for o in offers if max(o["gravity_range"]) >= min_gravity]
    filtered.sort(key=lambda o: max(o["gravity_range"]), reverse=True)
    filtered = filtered[:limit]

    affid = os.environ.get("CLICKBANK_NICKNAME", "AFFID")
    for o in filtered:
        o = o  # in-place
        o["hop_link"] = o["hop_link"].replace("{AFFID}", affid)

    return {
        "niche": niche,
        "matched_categories": keys,
        "data_source": catalog.get("_meta", {}).get("verified_at", "curated"),
        "verify_note": "gravity_range is historical public. For commit-grade live numbers, open the marketplace logged in.",
        "count": len(filtered),
        "offers": filtered,
    }


@tool(description="List Digistore24 offers in `niche` via Marketplace API.",
      params={"niche": {"type": "string", "required": True},
              "limit": {"type": "integer", "required": False}})
def digistore_top_offers(niche: str, limit: int = 10) -> dict:
    key = os.environ.get("DIGISTORE24_API_KEY")
    if not key:
        return {"error": "DIGISTORE24_API_KEY not set"}
    url = "https://www.digistore24.com/api/call/listMarketplaceProducts"
    headers = {"X-DS-API-KEY": key, "Accept": "application/json"}
    with httpx.Client(timeout=30) as cli:
        r = cli.get(url, headers=headers, params={"keyword": niche, "page_size": limit})
    try:
        return r.json()
    except Exception:
        return {"status_code": r.status_code, "text": r.text[:1000]}


@tool(description="Score a niche on (1) competition density from spy data, "
                  "(2) Google Trends momentum, (3) average payout from networks.")
def niche_score(niche: str) -> dict:
    """Heuristic niche scoring for now. Combines:\n
    - whether a covered Clickbank dataset exists (signal of evergreen demand)
    - average max-gravity across covered offers (signal of competition + profit)
    Live trends + spy density come later when those modules are wired.
    """
    cb_catalog = _load_curated("clickbank")
    keys = _match_niche_keys(cb_catalog, niche)
    if not keys:
        return {
            "niche": niche,
            "covered": False,
            "recommendation": "pivot to a covered niche or wire live scrape",
        }
    offers = [o for k in keys for o in cb_catalog[k]]
    avg_max_grav = sum(max(o["gravity_range"]) for o in offers) / len(offers)
    avg_payout   = sum(o["avg_payout"] for o in offers) / len(offers)
    return {
        "niche": niche,
        "covered": True,
        "offer_count": len(offers),
        "avg_max_gravity": round(avg_max_grav, 1),
        "avg_payout_usd": round(avg_payout, 2),
        "verdict": (
            "strong" if avg_max_grav >= 50 and avg_payout >= 25 else
            "moderate" if avg_max_grav >= 20 else
            "weak (low competition, but also low affiliate momentum)"
        ),
    }
