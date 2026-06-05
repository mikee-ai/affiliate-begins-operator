# affiliate-begins operator — project memory

Loaded at the start of every `claude` session in this directory. Keep it
factual, short, and current.

## What this is

mikee's MIT-licensed Python AI operator that executes the **Affiliate Begins**
13-module paid-traffic affiliate-marketing playbook end-to-end. Shipped from
`affiliate.mikee.ai/downloads` as v1.0.0. The course + free download is the
lead magnet for mikee's broader AI agency stack.

## Architecture (skim before editing)

- `orchestrator/agent.py` — Claude tool-use loop. ~140 lines. Imports the
  vanilla `anthropic` SDK and calls `client.messages.create(...)`. Reads
  `ANTHROPIC_BASE_URL` / `ANTHROPIC_MODEL` / `ANTHROPIC_FAST_MODEL` from env.
- `orchestrator/policy.py` — gates `risk={high,irreversible}` tool calls
  behind y/N prompts (`requires_confirmation`). Never bypass.
- `orchestrator/rag.py` — local ChromaDB over `knowledge/playbook/module_*.md`
  + `knowledge/MASTER_PLAYBOOK.md`. Embeddings via `bge-small-en-v1.5`
  (local, sentence-transformers). Built once with
  `python -m orchestrator.rag build`. Index at `knowledge/chromadb/`
  (gitignored, regenerable).
- `tools/registry.py` — `@tool` decorator → JSON-schema for `client.messages`
  tool_use. **Note**: per-property `"required": True` flags are stripped
  before serialization because Ollama's strict parser rejects them
  (Anthropic ignores extra fields, Ollama does not). See the comment block.
- `tools/<module>/__init__.py` — module-specific tools. Most ship as **stubs**
  that return contract-shaped placeholders. Real implementations land
  module-by-module — see *Status* below.
- `runners/full_pipeline.py` — drives the agent through Modules 03→09.
  Defaults to dry-run. `--live` flips spend gates on but
  `policy.requires_confirmation` still asks y/N.

## Runtime — local LLM via spark's LiteLLM proxy

mikee runs everything on **local models**, not the Anthropic API. The
operator code stays untouched; we route the Anthropic SDK to a local
LiteLLM proxy on spark via env vars:

- `ANTHROPIC_BASE_URL=http://127.0.0.1:4000` (spark-local LiteLLM)
- `ANTHROPIC_MODEL=qwen2.5-32b` (alias → `ollama_chat/qwen2.5:32b-instruct`)
- `ANTHROPIC_FAST_MODEL=qwen2.5-7b-fast` (vLLM-hosted, ~3-5× faster)
- The proxy is mikee's pre-existing `litellm-proxy.service` on spark, not
  one we own — config at `/home/mikeeshattuk/litellm-proxy/config.yaml`.

The Mac copy at `~/affiliate-begins` is the **dev surface**. Spark is the
**runtime** (because that's where the LLM is). Workflow:

1. Edit on Mac.
2. `rsync -av --delete --exclude='.venv' --exclude='__pycache__'
   --exclude='knowledge/chromadb' ~/affiliate-begins/ spark:affiliate-begins/`
3. `ssh spark "cd ~/affiliate-begins && set -a && source secrets.env &&
   set +a && uv run python -m runners.full_pipeline ..."`

## Status — module-by-module

All 13 modules now have real implementations (or honest UI-walkthrough returns where no API exists). Last updated 2026-05-26.

| Module | Tool surface | State |
| --- | --- | --- |
| 02 FB warmup | `tools/facebook/` | **real** (browser-driven via PlaywrightHumanSession). **SKIP** for the current campaign — mikee has an active BM. Kept for ban-day recovery. |
| 03 Networks | `tools/networks/` | **real** — curated Clickbank dataset for dog training; Digistore24 wired to live API when key is set. |
| 04 Spy | `tools/spy/` | **real** — FB Ad Library scrape via stealth Playwright; anchors parsing on "Library ID:" text. |
| 05 Landers | `tools/landers/` | **real** — content-style HTML (course's #3 shape), mobile-first CSS, FB Pixel + FTC disclosure + 2 CTAs. |
| 06 Tracking | `tools/tracking/` | **real** — inject_pixel + bind_clickbank/digistore24 (UI walkthroughs, no API exists) + capi_test (real FB Graph ping). |
| 07 Traffic test | `tools/facebook/` | **real** — FB Marketing API v18.0; `fb_create_traffic_campaign` + `fb_create_adset` + `fb_create_lookalike` + `fb_upload_custom_audience`. **All forced status=PAUSED** (cost-minimum). |
| 08 Sales | `tools/facebook/` | **real** — `fb_create_conversion_campaign` duplicates winning Traffic adsets into OUTCOME_LEADS with Pixel-bound promoted_object. PAUSED. |
| 09 Scaling | `tools/facebook/` | **real** — `fb_vertical_scale` (+pct on budget) + `fb_horizontal_duplicate` (clone adset with fresh lookalike) + `fb_campaign_insights` (read-only spend/CTR/CPC/conversions). PAUSED. |
| 10 Bans | `recovery/ban-day-playbook.md` | **real** — three-path preflight playbook: GoLogin backup profile, agency ad account (Lemonads + AdsBudget with intake URLs), virtual-card swap (Wise + Revolut). Not reactive; written before any ban event. |
| 11 WordPress | `tools/wordpress/` | **real** — `wp_publish_post` + `wp_get_post` via WP REST API with app-password auth. Returns structured `missing_credentials` payload when env unset. |
| 12 SEO | `tools/seo/` | **real** — `seo_write_article` (anti-AI-slop system prompt, 2 CTAs, optional out_path) + `seo_plagiarism_check` (real DuckDuckGo HTML check, no API key needed). |
| 13 YouTube | `tools/youtube/` | **real** — `yt_write_script` ([TIMECODE]-marked, no-URL-in-script rule) + `yt_thumbnail_prompt` (3 variants) + `yt_upload` (OAuth-gated with actionable next_step when missing). |

## Locked decisions (from clarification rounds)

- **Niche**: dog training (low FB policy heat, evergreen Clickbank inventory)
- **Network**: clickbank
- **Offer**: **Doggy Dan — The Online Dog Trainer** (`tdct`). Higher avg
  payout ($39.50) + rebill membership. Runner-ups: Brain Training For Dogs,
  SitStayFetch. Agent picked it on 2026-05-25.
- **FB BM**: mikee has an active one. Skip Module 02.
- **Spend posture**: gate-by-gate y/N on every irreversible tool call. No
  hard cap; mikee approves each step. `--auto-approve` is never set.
- **Lander host**: fresh niche-specific domain via Namecheap (~$10/yr).
  Not bought yet; Phase 4 of the master plan.
- **No multi-accounting, no leaked hashed audience files, no FB
  auto-publish**. Course's own warnings — we follow them.

## Karpathy guidelines (apply on every change)

1. **Think before coding.** Surface assumptions; ask when unclear.
2. **Simplicity first.** Minimum code. No speculative features.
3. **Surgical changes.** Touch only what the request requires. Don't refactor
   adjacent code.
4. **Goal-driven.** Define a verifiable success criterion per change.

Full skill: `~/.claude/skills/karpathy-guidelines/SKILL.md`.

## Working with /goal, /ultraplan, /ultrareview, /agents

These four CLI features are configured to work in this repo (git
initialized; project-level sub-agents live in `.claude/agents/`).

### `/goal`

Set a verifiable end state and Claude keeps working until a Haiku judge says
the condition holds. Examples for this project:

```text
/goal Module 04 spy tool returns ≥3 real running FB ads for "dog training"
      in JSON with {ad_id, days_running, headline, image_url, cta}.
      Verify by running it and showing the JSON output.
```

```text
/goal The dog-training pre-lander returns 200 OK on a real domain, contains
      the FB Pixel base + ViewContent + Lead events, has an FTC affiliate
      disclosure footer, and loads under 2s on mobile (curl + Lighthouse).
```

A goal is session-scoped — re-set on each new session if you want it active.

### `/ultraplan`

For richer plan drafting than local plan mode. Useful when planning the
next module's implementation or planning the full lander → traffic-test
sequence. Requires git repo (we have one) + Claude.ai web account.

```text
/ultraplan implement Module 04 (FB Ad Library spy) so the agent can return
           the top 5 currently-running dog-training ads with their creative,
           landing-page URL, and days-running estimate
```

### `/ultrareview`

Multi-agent cloud code review. Run **before** merging substantial module
work back to main. 3 free runs on Pro, then $5-20 per run as credits. No
GitHub remote needed — the no-arg form bundles the local branch.

```text
/ultrareview        # reviews current branch vs main
```

### `/agents`

Sub-agents live in `.claude/agents/`. See that directory's files for the
current set. The agents are intended to be invoked by Claude *during* a
session when their task description matches. They are NOT the operator's
Python tools.

## Common operations

- **Build the RAG index** (one-time, regenerates after `knowledge/` edits):
  `uv run python -m orchestrator.rag build`
- **Smoke-test the agent loop on Module 03** (real tool, qwen2.5-32b):
  `uv run python -m orchestrator.agent 'Pick the best Clickbank dog-training offer' --module 03`
- **Full-pipeline dry-run** (kicks off the whole 03→09 chain in dry-run):
  `uv run python -m runners.full_pipeline --niche "dog training" --network clickbank --budget 45`
- **Test a single tool directly** (no LLM):
  `uv run python -c "from tools.networks import clickbank_top_offers; import json; print(json.dumps(clickbank_top_offers('dog training'), indent=2))"`

## Not in scope

- Auto-approving spend (`--auto-approve` is never set; we always y/N).
- Running on Anthropic's hosted models — everything goes through the
  spark LiteLLM proxy.
- Multi-niche campaigns. One niche at a time per the course's own guidance.
- Modifying mikee's shared LiteLLM proxy config. Read-only consumer.
