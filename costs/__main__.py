"""CLI never writes to the supplied source, makes network requests or reads credentials."""

import argparse
import json
import sys

from costs.core import BillingError, day, load_billing, load_budgets, render_text, report


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Offline reports from explicitly synthetic billing CSV."
    )
    parser.add_argument("file", help="explicit synthetic billing CSV")
    parser.add_argument("--start")
    parser.add_argument("--end")
    parser.add_argument("--service", action="append", default=[])
    parser.add_argument("--region", action="append", default=[])
    parser.add_argument("--tag", action="append", default=[], metavar="KEY=VALUE")
    parser.add_argument("--budgets")
    parser.add_argument("--as-of", help="inclusive cutoff and calendar-day monthly projection")
    parser.add_argument("--format", choices=["text", "json"], default="text")
    args = parser.parse_args(argv)
    try:
        tag_filters = {}
        for item in args.tag:
            key, separator, value = item.partition("=")
            if not separator or not key or not value or key in tag_filters:
                raise BillingError("each tag filter requires a unique KEY=VALUE")
            tag_filters[key] = value
        rows, source = load_billing(args.file)
        data = report(
            rows,
            source,
            start=day(args.start) if args.start else None,
            end=day(args.end) if args.end else None,
            services=args.service,
            regions=args.region,
            tag_filters=tag_filters,
            budgets=load_budgets(args.budgets),
            as_of=day(args.as_of) if args.as_of else None,
        )
        print(
            json.dumps(data, indent=2, sort_keys=True)
            if args.format == "json"
            else render_text(data)
        )
        return 0
    except (BillingError, OSError) as error:
        message = (
            str(error) if isinstance(error, BillingError) else "unable to read selected input file"
        )
        print(f"Error: {message}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
