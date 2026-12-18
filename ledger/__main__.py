"""Generate a dated report. The output path must be new."""

import argparse
from pathlib import Path

from .report import build

cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument("--as-of", required=True, metavar="YYYY-MM-DD")
cli.add_argument("--out", required=True, type=Path)
mode = cli.add_mutually_exclusive_group()
mode.add_argument("--case", type=Path, help="Local JSON file following examples/orders.json")
mode.add_argument("--retail-only", action="store_true", help="Skip transaction screening")
mode.add_argument(
    "--replay-only", action="store_true", help="Only original historical filings, no orders or retail panel"
)
cli.add_argument(
    "--with-followup", action="store_true", help="Attach later records known by the selected date separately"
)
args = cli.parse_args()
try:
    build(args.out, args.as_of, args.case, args.retail_only, args.replay_only, args.with_followup)
except (ValueError, OSError) as exc:
    cli.error(str(exc))
print(args.out / "index.html")
