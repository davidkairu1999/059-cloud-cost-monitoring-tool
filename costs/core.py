"""Strict immutable input, integer cents, explicit projection assumptions."""

import calendar
import csv
import hashlib
import io
import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

FIELDS = ["id", "date", "service", "region", "currency", "amount", "tags"]
MAX_BYTES = 5_000_000
MAX_ROWS = 10_000
NAME = re.compile(r"[a-z][a-z0-9_-]{0,39}\Z")


class BillingError(ValueError):
    """Input is invalid; no partial report is returned."""


def cents(value):
    if not isinstance(value, str) or not re.fullmatch(r"(?:0|[1-9][0-9]{0,8})\.[0-9]{2}", value):
        raise BillingError("amount must be nonnegative dollars with exactly two decimal places")
    whole, fraction = value.split(".")
    return int(whole) * 100 + int(fraction)


def money(value):
    sign = "-" if value < 0 else ""
    whole, fraction = divmod(abs(value), 100)
    return f"{sign}{whole}.{fraction:02}"


def day(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise BillingError("date must use YYYY-MM-DD")
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise BillingError("date is not a calendar date") from error


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise BillingError("duplicate JSON key")
        result[key] = value
    return result


def parse_json(text):
    try:
        return json.loads(text, object_pairs_hook=unique_object)
    except (ValueError, UnicodeError, RecursionError) as error:
        raise BillingError("invalid or duplicate-key JSON") from error


def tags(value):
    if len(value) > 2048:
        raise BillingError("tags exceed size bound")
    result = parse_json(value)
    if not isinstance(result, dict) or len(result) > 10:
        raise BillingError("tags must be an object with at most ten entries")
    for key, item in result.items():
        if not NAME.fullmatch(key) or not isinstance(item, str) or not 1 <= len(item) <= 64:
            raise BillingError("invalid tag name or value")
        if not item.isascii() or any(ord(char) < 32 or ord(char) > 126 for char in item):
            raise BillingError("tag values must be printable ASCII")
    return result


def read_bytes(path, limit=MAX_BYTES):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise BillingError("input must be an explicitly selected regular non-symlink file")
    with path.open("rb") as stream:
        content = stream.read(limit + 1)
    if len(content) > limit:
        raise BillingError("input exceeds size bound")
    return content


@dataclass(frozen=True)
class Record:
    identifier: str
    date: date
    service: str
    region: str
    cents: int
    tags: dict[str, str]


def load_billing(path):
    content = read_bytes(path)
    try:
        text = content.decode("utf-8-sig")
    except UnicodeError as error:
        raise BillingError("billing file must be UTF-8") from error
    reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
    records, seen = [], set()
    try:
        if reader.fieldnames != FIELDS:
            raise BillingError("CSV columns and ordering must exactly match the documented schema")
        for number, row in enumerate(reader, 2):
            if len(records) >= MAX_ROWS:
                raise BillingError("billing file exceeds 10000-record bound")
            if set(row) != set(FIELDS) or any(value is None for value in row.values()):
                raise BillingError(f"record {number}: missing or extra columns")
            identifier = row["id"]
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", identifier):
                raise BillingError(f"record {number}: invalid record id")
            if identifier in seen:
                raise BillingError(f"record {number}: duplicate record id")
            if row["currency"] != "USD":
                raise BillingError(f"record {number}: only USD is supported; no conversion occurs")
            if not NAME.fullmatch(row["service"]) or not NAME.fullmatch(row["region"]):
                raise BillingError(f"record {number}: invalid service or region")
            record = Record(
                identifier,
                day(row["date"]),
                row["service"],
                row["region"],
                cents(row["amount"]),
                tags(row["tags"]),
            )
            records.append(record)
            seen.add(identifier)
    except csv.Error as error:
        raise BillingError("malformed CSV quoting") from error
    return records, {"file": Path(path).name, "sha256": hashlib.sha256(content).hexdigest()}


def load_budgets(path):
    if path is None:
        return None
    result = parse_json(read_bytes(path, 16_384))
    if not isinstance(result, dict) or set(result) != {
        "currency",
        "monthly_budget",
        "service_budgets",
    }:
        raise BillingError("budget document requires currency, monthly_budget and service_budgets")
    if result["currency"] != "USD" or not isinstance(result["service_budgets"], dict):
        raise BillingError("budget must use USD and an object of service limits")
    if len(result["service_budgets"]) > 100:
        raise BillingError("at most 100 service budgets are supported")
    budgets = {"overall": cents(result["monthly_budget"]), "services": {}}
    for name, value in result["service_budgets"].items():
        if not NAME.fullmatch(name):
            raise BillingError("invalid budget service name")
        budgets["services"][name] = cents(value)
    return budgets


def report(
    records,
    source,
    *,
    start=None,
    end=None,
    services=(),
    regions=(),
    tag_filters=None,
    budgets=None,
    as_of=None,
):
    if start and end and start > end:
        raise BillingError("start date must not follow end date")
    if as_of and ((start and start > as_of.replace(day=1)) or (end and end < as_of)):
        raise BillingError("projection requires the full month-to-date interval")
    if any(not NAME.fullmatch(value) for value in [*services, *regions]):
        raise BillingError("service and region filters must use documented names")
    tags_wanted = tags(json.dumps(tag_filters or {}))
    selected = [
        row
        for row in records
        if (start is None or row.date >= start)
        and (end is None or row.date <= end)
        and (as_of is None or row.date <= as_of)
        and (not services or row.service in services)
        and (not regions or row.region in regions)
        and all(row.tags.get(key) == value for key, value in tags_wanted.items())
    ]
    monthly = {}
    for row in selected:
        key = row.date.isoformat()[:7]
        month = monthly.setdefault(
            key, {"month": key, "records": 0, "total_cents": 0, "services": {}}
        )
        month["records"] += 1
        month["total_cents"] += row.cents
        month["services"][row.service] = month["services"].get(row.service, 0) + row.cents
    alerts = []
    for key, month in sorted(monthly.items()):
        month["amount"] = money(month["total_cents"])
        month["services"] = dict(sorted(month["services"].items()))
        if budgets:
            limits = [("overall", month["total_cents"], budgets["overall"])]
            limits.extend(
                (name, month["services"].get(name, 0), cap)
                for name, cap in sorted(budgets["services"].items())
            )
            for scope, cost, cap in limits:
                if cost >= cap:
                    alerts.append(
                        {
                            "month": key,
                            "scope": scope,
                            "recorded_cents": cost,
                            "budget_cents": cap,
                            "status": "at_budget" if cost == cap else "over_budget",
                        }
                    )
    projection = None
    if as_of:
        month = monthly.get(as_of.isoformat()[:7])
        days = calendar.monthrange(as_of.year, as_of.month)[1]
        estimated = None
        if month is not None:
            quotient, remainder = divmod(month["total_cents"] * days, as_of.day)
            estimated = quotient + (2 * remainder >= as_of.day)
        projection = {
            "kind": "estimate_not_recorded_cost",
            "month": as_of.isoformat()[:7],
            "as_of": as_of.isoformat(),
            "elapsed_calendar_days": as_of.day,
            "calendar_days_in_month": days,
            "estimated_cents": estimated,
            "estimated_amount": money(estimated) if estimated is not None else None,
            "status": "estimated" if month else "no_records",
            "assumption": (
                "Complete selected records through as_of; absent days count as zero; "
                "linear daily rate; cent rounding half up."
            ),
        }
    total = sum(row.cents for row in selected)
    return {
        "schema": 1,
        "data_classification": "synthetic_fixture_only",
        "currency": "USD",
        "source": source,
        "input_records": len(records),
        "selected_records": len(selected),
        "recorded_total_cents": total,
        "recorded_total_amount": money(total),
        "filters": {
            "start": start.isoformat() if start else None,
            "end": end.isoformat() if end else None,
            "as_of": as_of.isoformat() if as_of else None,
            "services": sorted(services),
            "regions": sorted(regions),
            "tags": tags_wanted,
        },
        "months": [monthly[key] for key in sorted(monthly)],
        "budget_scope": "selected records only; limits apply independently to each month",
        "budget_status": (
            "not_configured" if budgets is None else "evaluated" if monthly else "no_records"
        ),
        "budget_alerts": alerts,
        "projection": projection,
    }


def render_text(data):
    lines = [
        "SYNTHETIC CLOUD COSTS — offline fixture report",
        "Currency: USD; no actual cloud prices",
        f"Records: {data['selected_records']}/{data['input_records']}",
        f"Recorded total: USD {data['recorded_total_amount']}",
    ]
    if not data["months"]:
        lines.append("No matching records; absence of records is not proof of zero spending.")
    for month in data["months"]:
        lines.append(
            f"\n{month['month']} recorded: USD {month['amount']} ({month['records']} records)"
        )
        lines.extend(
            f"  {name:<20} USD {money(value):>12}" for name, value in month["services"].items()
        )
    lines.append("\nLOCAL BUDGET ALERTS (selected records only)")
    lines.extend(
        f"  {item['month']} {item['scope']}: {item['status']} "
        f"USD {money(item['recorded_cents'])} / {money(item['budget_cents'])}"
        for item in data["budget_alerts"]
    )
    if data["budget_status"] == "not_configured":
        lines.append("  Not evaluated: no budgets supplied.")
    elif data["budget_status"] == "no_records":
        lines.append("  Not evaluated: no matching records.")
    elif not data["budget_alerts"]:
        lines.append("  None: recorded costs are below the supplied monthly limits.")
    if projection := data["projection"]:
        value = projection["estimated_amount"]
        lines.append(f"\nESTIMATE, NOT RECORDED: {projection['month']} as of {projection['as_of']}")
        lines.append(
            f"  USD {value}" if value is not None else "  Unavailable: no month-to-date records."
        )
        lines.append("  " + projection["assumption"])
    lines.append("\nSource SHA-256: " + data["source"]["sha256"])
    return "\n".join(lines)
