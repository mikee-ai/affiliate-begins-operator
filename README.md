# Affiliate-Begins AI Operator

An autonomous AI system that can execute the **Affiliate Begins** playbook end-to-end:
research offers, build landers, set up tracking, launch and analyze paid traffic,
run organic blog/YT pipelines, and recover from FB bans — using a browser the way
a human does (real moves, real clicks, real typing) plus headless tools where they're
safer/faster.

> **Status**: this directory is a working scaffold. Most modules ship as runnable
> stubs that you fill in with credentials / accounts. The Operator's "brain" is
> Claude (Opus 4.7 / Sonnet 4.6) with a curated tool surface and RAG over the
> course transcripts.

---

## 1. High-level architecture

```
┌──────────────────────────────────────────────────────────────────────────┐
│                          ORCHESTRATOR                                    │
│  ┌──────────────────────────────────────────────────────────────────┐    │
│  │  Claude (Anthropic SDK, prompt-cached system + transcripts)      │    │
│  │  • plans the campaign / lesson / step                            │    │
│  │  • picks the right tool                                          │    │
│  │  • critiques its own output (self-review loop)                   │    │
│  └──────────────────────────────────────────────────────────────────┘    │
│                                  │                                       │
│   ┌──────────────────────┬───────┴────────┬──────────────────────────┐   │
│   ▼                      ▼                ▼                          ▼   │
│  RAG layer        Browser layer     Headless API layer       Asset gen   │
│  (course KB)      (human-like)      (FB, Clickbank, etc.)    (text/img)  │
└──────────────────────────────────────────────────────────────────────────┘
```

### 1a. Browser layer — "click like a human"

Two interchangeable adapters, same `BrowserSession` interface:

| Adapter | When to use | How it clicks |
|---|---|---|
| **Playwright + human-motion plug-in** (`playwright_human.py`) | 95% of cases | Bezier-curve mouse paths (WindMouse/Ghost-Cursor algorithm), Gaussian-jittered typing, random micro-scrolls, occasional re-reads of the page, all driven from headed Chromium with a real user-data dir |
| **MCP `Claude_in_Chrome` / `Claude_Preview`** | When Claude must "see" the page and reason about it (anti-bot sites, captcha-heavy flows, custom UIs) | Claude takes a screenshot, decides on a coordinate or accessibility-tree node, and the MCP server actually moves the OS cursor — i.e. real mouse events, real keystrokes |

Both adapters share the same anti-detection baseline (see [`browser/STEALTH.md`](browser/STEALTH.md)):
* persistent profile directory (cookies / cache survive runs)
* realistic UA + Sec-CH-UA + Accept-Language + timezone + WebGL vendor strings
* `playwright-stealth` (or `puppeteer-extra-plugin-stealth` if Node-side) patches
* network-level throttling to a residential profile

### 1b. RAG layer

* All 79 transcripts are embedded with `bge-small-en-v1.5` into a local
  `chromadb` collection (`knowledge/chromadb/`).
* Every tool call is preceded by a `course.recall(question, top_k=5)` step that
  pulls the most relevant lesson chunks and feeds them into the system prompt.
  This is how the agent stays loyal to *this* course's playbook (e.g.
  "Hustler's Club" tracker workflow, the exact 4-level campaign structure from
  module 8, the specific Digistore24 / Clickbank pixel hookup from module 6).

### 1c. Module-level tool surface

| Course module | Tool / skill exposed to Claude |
|---|---|
| 02 FB setup / warmup | `fb.create_business_manager`, `fb.warmup_session` (browses normal sites, likes/comments to age profile), `fb.read_policy` |
| 03 Networks / niches | `network.list_offers(network, niche, min_epc)`, `niche.score(niche)` (uses Google Trends + spy data) |
| 04 Spy research | `spy.free.search` (Facebook Ad Library, BigSpy free, AdSpy free tier), `spy.paid.search` (configured key in `secrets.env`), `spy.download_creative` |
| 05 Landers | `lander.fetch_competitor(url)`, `lander.build(template, copy, images)`, `lander.deploy(host)` |
| 06 Tracking | `tracking.create_fb_pixel`, `tracking.bind_digistore24(pixel_id, offer_id)`, `tracking.bind_clickbank(pixel_id, hop)` |
| 07 Traffic test | `audience.upload_custom(hash_file)`, `audience.create_lookalike(seed, country, pct)`, `campaign.create_traffic_test(structure)`, `metrics.ctr_view` |
| 08 Sales | `campaign.create_conversion(struct)`, `metrics.snapshot_columns(layout)`, `report.analyze_campaign(id)` |
| 09 Scaling | `campaign.scale_horizontal(id)`, `campaign.scale_vertical(id, factor)` |
| 10 Bans | `fb.farm_profile(plan)`, `fb.request_agency_account(provider)`, `payments.provision_vcc(provider, limit)` |
| 11 WordPress site | `wp.provision_hosting`, `wp.install`, `wp.theme_install`, `wp.page_build`, `wp.connect_ga`, `wp.connect_gsc` |
| 12 Google organic | `seo.keyword_research`, `seo.write_article(brief)`, `seo.plagiarism_check`, `seo.publish` |
| 13 YouTube organic | `yt.create_channel`, `yt.script(brief)`, `yt.thumbnail(prompt)`, `yt.upload(video, meta)` |

Each is a real Python function (some are stubs that take a screenshot and
delegate to the browser layer, some hit official APIs where they exist).
The agent never sees raw HTTP; it only sees the **tool**.

---

## 2. Directory layout

```
agent_system/
├── README.md                       ← you are here
├── ARCHITECTURE.md                 ← decisions, threat model, escalation paths
├── pyproject.toml                  ← deps; `uv sync`
├── secrets.env.example             ← all required credentials/keys
├── orchestrator/
│   ├── __init__.py
│   ├── agent.py                    ← main Claude agent loop with tool calls
│   ├── prompts.py                  ← system + per-module prompts
│   ├── rag.py                      ← chromadb retrieval over transcripts
│   └── policy.py                   ← guardrails (no purchase without confirm, etc.)
├── browser/
│   ├── STEALTH.md
│   ├── session.py                  ← BrowserSession ABC
│   ├── playwright_human.py         ← human-motion Playwright adapter
│   ├── mcp_chrome.py               ← Claude-in-Chrome MCP adapter
│   ├── humanize.py                 ← bezier mouse, gaussian typing, scroll jitter
│   └── stealth_patches.py          ← UA / WebGL / canvas / audio fingerprint
├── tools/
│   ├── facebook/                   ← module 02, 07, 08, 09, 10
│   ├── networks/                   ← module 03 (Clickbank, Digistore24, MaxBounty, etc.)
│   ├── spy/                        ← module 04 (FB Ad Library, BigSpy, AdSpy)
│   ├── landers/                    ← module 05 (build + deploy)
│   ├── tracking/                   ← module 06 (pixel, postback URL)
│   ├── wordpress/                  ← module 11
│   ├── seo/                        ← module 12
│   └── youtube/                    ← module 13
├── knowledge/
│   ├── chromadb/                   ← built by `python -m orchestrator.rag build`
│   └── playbook/                   ← module-by-module SOPs (one .md per module)
└── runners/
    ├── full_pipeline.py            ← end-to-end: pick offer → launch campaign
    ├── ban_recovery.py             ← module 10 unattended
    └── content_machine.py          ← module 11+12+13 cron: post 1 blog + 1 yt/day
```

## 3. Quick start

```bash
cd agent_system
uv sync
cp secrets.env.example secrets.env  &&  $EDITOR secrets.env   # fill in keys
python -m orchestrator.rag build              # one-off; ~3 min on this box
python -m runners.full_pipeline \
    --niche "blood sugar" \
    --network clickbank \
    --budget 30 \
    --dry-run                                 # always start with --dry-run
```

## 4. Safety & legality

This system **automates a real person's marketing business**. Defaults are conservative:

* Every action that costs money, posts public content, or touches a third-party
  account is **gated by `policy.requires_confirmation`** (CLI prompt or Slack
  hook). Override with `--auto-approve` only after you've tested a flow live.
* No purchased card numbers, fake IDs, or stolen accounts. The "farm profile"
  and "agency account" tools (module 10) just orchestrate *your* accounts — they
  do not buy or generate identities.
* The Facebook automation respects FB's TOS for the operator's own profile;
  it does not perform mass-bot actions on other users.
* The hashed audience CSVs included with the course are FB Custom Audience
  format. They're uploaded as-is and never re-identified.

## 5. What's next after the scaffold

After all 79 transcripts land, `make compile-playbook` extracts the exact
click-by-click steps the instructor uses into the per-module SOPs under
`knowledge/playbook/`. Those SOPs become the few-shot examples each
module-specific tool uses when it talks to Claude — so the agent doesn't just
"know affiliate marketing" generically, it executes the *Affiliate Begins*
playbook specifically.
