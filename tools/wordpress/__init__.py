"""Module 11 — WordPress publish via the REST API.

Auth: WP application-password (Basic auth header). Most WP installs >= 5.6
support this out of the box — Users → Profile → Application Passwords →
"Add New". No paid hosting required; works against any self-hosted WP.

Required env (set in secrets.env):
- WP_SITE_URL (e.g. https://yoursite.com — no trailing /wp-json)
- WP_ADMIN_USER (the WP login username, NOT email)
- WP_ADMIN_PASSWORD (the application-password, NOT the WP login password)
"""
from __future__ import annotations

import os

import httpx

from ..registry import tool


def _missing_creds():
    miss = [k for k in ("WP_SITE_URL", "WP_ADMIN_USER", "WP_ADMIN_PASSWORD")
            if not os.environ.get(k)]
    return miss or None


def _auth():
    return (os.environ["WP_ADMIN_USER"], os.environ["WP_ADMIN_PASSWORD"])


def _base():
    return os.environ["WP_SITE_URL"].rstrip("/") + "/wp-json/wp/v2"


@tool(description="Publish a post via the WordPress REST API. Default "
                  "status='draft' so nothing goes live without a follow-up "
                  "edit; pass status='publish' to publish immediately. "
                  "Returns the post id + permalink for verification.",
      risk="high",
      params={"title": {"type": "string", "required": True},
              "html_body": {"type": "string", "required": True},
              "status": {"type": "string", "required": False,
                         "description": "draft | publish | future. default draft."},
              "categories": {"type": "array", "required": False,
                             "description": "list of category IDs (ints)"},
              "tags": {"type": "array", "required": False,
                       "description": "list of tag IDs (ints)"}})
def wp_publish_post(title: str, html_body: str, status: str = "draft",
                    categories: list | None = None, tags: list | None = None) -> dict:
    miss = _missing_creds()
    if miss:
        return {
            "error": "missing_credentials",
            "missing": miss,
            "next_step": ("Generate a WP application password at <WP_SITE_URL>/wp-admin/profile.php "
                          "→ Application Passwords → Add New. Set WP_SITE_URL, WP_ADMIN_USER, "
                          "WP_ADMIN_PASSWORD in secrets.env. Then re-run."),
        }
    try:
        with httpx.Client(auth=_auth(), timeout=60) as cli:
            r = cli.post(f"{_base()}/posts", json={
                "title": title, "content": html_body, "status": status,
                "categories": categories or [], "tags": tags or [],
            })
    except httpx.HTTPError as e:
        return {"error": "http_error", "message": str(e)}
    if r.status_code >= 400:
        return {"error": r.status_code, "body": r.text[:500]}
    j = r.json()
    return {"id": j["id"], "link": j["link"], "status": j["status"]}


@tool(description="GET a published WordPress post by id and return title + "
                  "URL + HTTP status. Use this to verify a publish worked "
                  "end-to-end before claiming done.",
      risk="low",
      params={"post_id": {"type": "integer", "required": True}})
def wp_get_post(post_id: int) -> dict:
    miss = _missing_creds()
    if miss:
        return {"error": "missing_credentials", "missing": miss}
    try:
        with httpx.Client(auth=_auth(), timeout=30) as cli:
            r = cli.get(f"{_base()}/posts/{post_id}")
            if r.status_code != 200:
                return {"error": r.status_code, "body": r.text[:400]}
            j = r.json()
            # HEAD the public URL too — confirms the post is actually reachable
            head = cli.head(j["link"], follow_redirects=True)
            return {
                "id": j["id"],
                "title": j.get("title", {}).get("rendered", ""),
                "link": j["link"],
                "wp_status": j.get("status"),
                "public_http": head.status_code,
            }
    except httpx.HTTPError as e:
        return {"error": "http_error", "message": str(e)}
