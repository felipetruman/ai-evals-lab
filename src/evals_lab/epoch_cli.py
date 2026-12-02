"""Validate Future AGI Epoch plans and review evidence without network calls."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .epoch import EpochPlan, review_epoch


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    for command in ("plan", "review"):
        subparser = subcommands.add_parser(command)
        subparser.add_argument("--plan", required=True, type=Path)
        subparser.add_argument("--output", type=Path)
    subcommands.choices["review"].add_argument("--evidence", required=True, type=Path)
    args = parser.parse_args()

    try:
        plan = EpochPlan.read(json.loads(args.plan.read_text(encoding="utf-8")))
        if args.command == "review":
            evidence = json.loads(args.evidence.read_text(encoding="utf-8"))
            report = review_epoch(plan, evidence)
            eligible = report["eligible_for_human_review"]
        else:
            report = plan.preflight()
            eligible = report["eligible"]
        serialized = json.dumps(report, ensure_ascii=False, indent=2)
        if args.output:
            inputs = [args.plan]
            if args.command == "review":
                inputs.append(args.evidence)
            if args.output.exists() and any(args.output.samefile(path) for path in inputs):
                raise ValueError("--output must use a different file from --plan and --evidence")
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(serialized + "\n", encoding="utf-8")
        print(serialized)
        return 0 if eligible else 2
    except (ValueError, OSError) as exc:
        print(f"INPUT_ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
