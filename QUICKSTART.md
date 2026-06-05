# Affiliate-Begins Operator — Quickstart

Welcome. You're 5 minutes away from your first dry run.

## 1. Install

```bash
# Install uv (one-time, if you don't have it)
curl -LsSf https://astral.sh/uv/install.sh | sh    # macOS/Linux
# Windows: powershell -c "irm https://astral.sh/uv/install.ps1 | iex"

cd affiliate-begins-operator
uv sync
playwright install chromium
```

## 2. Configure

```bash
cp secrets.env.example secrets.env
# Edit secrets.env — only ANTHROPIC_API_KEY is required for dry runs.
```

Get a key at https://console.anthropic.com (5 USD lasts weeks of testing).

## 3. Build the RAG index

```bash
python -m orchestrator.rag build
```

Takes ~3 min, embeds the playbook (in `knowledge/`) into a local Chroma DB.

## 4. First dry run

```bash
python -m runners.full_pipeline \
    --niche "blood sugar" \
    --network clickbank \
    --budget 30 \
    --dry-run
```

The agent narrates its plan. No money spent. No FB calls made.

## 5. Going live

When you're ready, add your FB + network credentials to `secrets.env`, drop
`--dry-run`, add `--live`. You'll be prompted `y/N` at every irreversible step.

## Read more

- `knowledge/MASTER_PLAYBOOK.md` — the entire course in one file
- `knowledge/playbook/module_*.md` — per-module deep notes
- `README.md` — architecture overview
- https://affiliate.mikee.ai — the full HTML course + support
