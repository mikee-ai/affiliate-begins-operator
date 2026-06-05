"""
End-to-end runner: from "I want to try the Blood Sugar niche on Clickbank" to
a live, tracked, ready-to-scan campaign. Hands control to the Operator agent
which decides which modules' tools to invoke and in what order.

Always start with --dry-run.

  python -m runners.full_pipeline --niche "blood sugar" --network clickbank --budget 30
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Allow running as `python -m runners.full_pipeline` from project root
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from orchestrator.agent import AgentRun, Operator


PROMPT = """\
You are kicking off a new affiliate-marketing campaign.

Inputs:
  niche  = {niche}
  network = {network}
  daily_budget_usd = {budget}

Execute the *Affiliate Begins* playbook end-to-end:

  Module 03  pick a single offer in {niche} on {network} with high gravity / EPC
  Module 04  spy on 5 currently-running competitor ads
  Module 05  build a quiz-style pre-lander based on the winning competitor angle
  Module 06  inject the FB pixel + bind postback for chosen offer
  Module 07  upload one of the provided hashed Custom Audiences in /07-MODULE TRAFFIC TESTING
             (pick the one matching the niche), build a 1% lookalike, then create
             a Traffic-objective test campaign at ${budget}/day with 3 angles × 3 audiences
  After 48h: pivot the winning combos to a Conversions campaign (module 08), then scale (module 09)

For each step, narrate WHAT you're about to do and WHY before calling the tool.
"""

def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--niche", required=True)
    p.add_argument("--network", required=True, choices=["clickbank", "digistore24", "maxbounty"])
    p.add_argument("--budget", type=float, required=True)
    p.add_argument("--live", action="store_true", help="opposite of --dry-run")
    p.add_argument("--auto-approve", action="store_true")
    args = p.parse_args()

    run = AgentRun(
        task=PROMPT.format(niche=args.niche, network=args.network, budget=args.budget),
        dry_run=not args.live,
        auto_approve=args.auto_approve,
    )
    Operator().run(run)
    return 0

if __name__ == "__main__":
    sys.exit(main())
