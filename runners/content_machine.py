"""
Cron-friendly runner that produces 1 blog post + 1 YouTube script per day for
the configured niche, drafting them to WordPress (status=draft) and saving
the YT script + thumbnail prompt to disk for human review.

  0 7 * * *  cd /path && uv run python -m runners.content_machine --niche "blood sugar"
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from orchestrator.agent import AgentRun, Operator


PROMPT = """\
It is {date}. Produce today's organic content for niche '{niche}':

  1. Use seo_write_article on a fresh long-tail keyword (call seo tools to pick one);
     publish as a WordPress draft (wp_publish_post status='draft').
  2. Use yt_write_script on a related video angle; save the script and a
     thumbnail prompt into /tmp/today_yt.txt.

Stay loyal to module 12 (SEO) and module 13 (YouTube) of the playbook —
H2/H3 structure, FAQ, hook in 3s, etc.
"""

def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--niche", required=True)
    p.add_argument("--live", action="store_true")
    args = p.parse_args()
    Operator().run(AgentRun(
        task=PROMPT.format(niche=args.niche, date=dt.date.today().isoformat()),
        dry_run=not args.live,
    ))
    return 0

if __name__ == "__main__":
    sys.exit(main())
