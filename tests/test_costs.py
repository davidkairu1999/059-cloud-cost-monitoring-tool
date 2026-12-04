import csv
import hashlib
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

from costs import core
from costs.__main__ import main

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures/billing.csv"


def file_with(tmp_path, changes=None, rows=None):
    record = {
        "id": "r1",
        "date": "2024-02-01",
        "service": "compute",
        "region": "lab-east-1",
        "currency": "USD",
        "amount": "0.10",
        "tags": '{"team":"platform"}',
    }
    record.update(changes or {})
    path = tmp_path / "input.csv"
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=core.FIELDS)
        writer.writeheader()
        writer.writerows(rows or [record])
    return path


@pytest.mark.parametrize(
    "value,expected", [("0.00", 0), ("0.10", 10), ("0.29", 29), ("999999999.99", 99999999999)]
)
def test_exact_amounts(value, expected):
    assert core.cents(value) == expected
    assert core.money(expected) == value


@pytest.mark.parametrize(
    "value",
    [
        "1",
        "1.1",
        "1.001",
        "01.00",
        "-1.00",
        "+1.00",
        "1e2",
        "NaN",
        "Infinity",
        " 1.00",
        "1000000000.00",
        1,
        None,
    ],
)
def test_invalid_amounts(value):
    with pytest.raises(core.BillingError):
        core.cents(value)


@pytest.mark.parametrize(
    "value", ["2023-02-29", "2024-2-01", "2024-13-01", "0000-01-01", "2024-01-01Z"]
)
def test_invalid_dates(value):
    with pytest.raises(core.BillingError):
        core.day(value)


def test_filters_months_and_exact_totals():
    records, source = core.load_billing(FIXTURE)
    all_data = core.report(records, source)
    assert all_data["recorded_total_cents"] == 7500
    assert [(m["month"], m["total_cents"]) for m in all_data["months"]] == [
        ("2026-10", 1000),
        ("2026-11", 5500),
        ("2026-12", 1000),
    ]
    selected = core.report(
        records,
        source,
        start=date(2026, 11, 1),
        end=date(2026, 11, 30),
        services=["compute"],
        regions=["lab-east-1"],
        tag_filters={"team": "platform", "env": "dev"},
    )
    assert selected["selected_records"] == 2
    assert selected["recorded_total_cents"] == 4000
    assert core.report(records, source, regions=["lab-west-1"])["recorded_total_cents"] == 971
    assert (
        core.report(records, source, tag_filters={"team": "platform"})["recorded_total_cents"]
        == 6529
    )


def test_budgets_equal_and_exceeded():
    records, source = core.load_billing(FIXTURE)
    budgets = core.load_budgets(ROOT / "fixtures/budgets.json")
    data = core.report(records, source, budgets=budgets)
    assert [(a["month"], a["scope"], a["status"]) for a in data["budget_alerts"]] == [
        ("2026-11", "overall", "over_budget"),
        ("2026-11", "compute", "over_budget"),
        ("2026-11", "storage", "at_budget"),
    ]


def test_projection_is_separate_cutoff_and_exact():
    records, source = core.load_billing(FIXTURE)
    data = core.report(records, source, start=date(2026, 11, 1), as_of=date(2026, 11, 15))
    assert data["recorded_total_cents"] == 4321
    assert data["projection"]["estimated_cents"] == 8642
    assert data["projection"]["kind"] == "estimate_not_recorded_cost"
    assert data["selected_records"] == 3


def test_leap_month_and_half_up_rounding(tmp_path):
    records, source = core.load_billing(file_with(tmp_path, {"amount": "0.01"}))
    data = core.report(records, source, as_of=date(2024, 2, 2))
    assert data["projection"]["calendar_days_in_month"] == 29
    assert data["projection"]["estimated_cents"] == 15  # 1 cent * 29/2, exact half-up.
    assert (
        core.report(records, source, as_of=date(2024, 2, 29))["projection"]["estimated_cents"] == 1
    )


def test_projection_refuses_partial_interval():
    with pytest.raises(core.BillingError, match="full month"):
        core.report([], {}, start=date(2026, 11, 2), as_of=date(2026, 11, 15))
    with pytest.raises(core.BillingError, match="full month"):
        core.report([], {}, end=date(2026, 11, 14), as_of=date(2026, 11, 15))
    with pytest.raises(core.BillingError, match="start date"):
        core.report([], {}, start=date(2026, 12, 1), end=date(2026, 11, 1))


def test_zero_data_is_not_zero_spending():
    data = core.report(
        [], {"sha256": "0" * 64}, budgets={"overall": 0, "services": {}}, as_of=date(2026, 11, 15)
    )
    assert (
        data["recorded_total_cents"] == 0 and data["months"] == [] and data["budget_alerts"] == []
    )
    assert data["projection"]["estimated_cents"] is None
    assert "not proof of zero spending" in core.render_text(data)
    assert "Unavailable" in core.render_text(data)


@pytest.mark.parametrize(
    "changes",
    [
        {"id": ""},
        {"id": "bad id"},
        {"currency": "EUR"},
        {"service": ""},
        {"region": "bad region"},
        {"date": "2026-02-29"},
        {"amount": "0.009"},
        {"tags": "[]"},
        {"tags": '{"x":1}'},
        {"tags": '{"team":"a","team":"b"}'},
        {"tags": '{"bad key":"x"}'},
        {"tags": '{"team":"line\\nbreak"}'},
        {"tags": "{"},
        {"tags": json.dumps({str(n): "x" for n in range(11)})},
        {"tags": json.dumps({"team": "x" * 65})},
    ],
)
def test_invalid_records_fail_entire_file(tmp_path, changes):
    with pytest.raises(core.BillingError):
        core.load_billing(file_with(tmp_path, changes))


def test_duplicates_rejected_even_identical_and_before_filters(tmp_path):
    path = file_with(tmp_path)
    with path.open("a") as stream:
        stream.write(path.read_text().splitlines()[1] + "\n")
    with pytest.raises(core.BillingError, match="duplicate record"):
        core.load_billing(path)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "id,date\na,b\n",
        ",".join(core.FIELDS) + "\na,b\n",
        ",".join(core.FIELDS) + "\na,b,c,d,e,f,g,h\n",
        ",".join(core.FIELDS) + '\n"unclosed',
    ],
)
def test_csv_shape_and_quoting(tmp_path, text):
    path = tmp_path / "bad.csv"
    path.write_text(text)
    with pytest.raises(core.BillingError):
        core.load_billing(path)


def test_utf8_bounds_symlinks_and_missing(tmp_path, monkeypatch):
    path = file_with(tmp_path)
    with pytest.raises(core.BillingError, match="size"):
        core.read_bytes(path, 2)
    monkeypatch.setattr(core, "MAX_ROWS", 0)
    with pytest.raises(core.BillingError, match="record bound"):
        core.load_billing(path)
    path.write_bytes(b"\xff")
    with pytest.raises(core.BillingError, match="UTF-8"):
        core.load_billing(path)
    link = tmp_path / "link.csv"
    link.symlink_to(path)
    with pytest.raises(core.BillingError, match="non-symlink"):
        core.load_billing(link)
    with pytest.raises(core.BillingError):
        core.load_billing(tmp_path / "absent.csv")


@pytest.mark.parametrize(
    "value",
    [
        {},
        [],
        {"currency": "EUR", "monthly_budget": "1.00", "service_budgets": {}},
        {"currency": "USD", "monthly_budget": "1.001", "service_budgets": {}},
        {"currency": "USD", "monthly_budget": "1.00", "service_budgets": []},
        {"currency": "USD", "monthly_budget": "1.00", "service_budgets": {"bad name": "1.00"}},
    ],
)
def test_invalid_budget(tmp_path, value):
    path = tmp_path / "budget.json"
    path.write_text(json.dumps(value))
    with pytest.raises(core.BillingError):
        core.load_budgets(path)


def test_actual_cli_json_text_errors_and_source_preservation():
    before = FIXTURE.read_bytes()
    modified = FIXTURE.stat().st_mtime_ns
    command = [sys.executable, "-m", "costs", str(FIXTURE)]
    result = subprocess.run(
        command + ["--format", "json", "--budgets", "fixtures/budgets.json"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )
    data = json.loads(result.stdout)
    assert data["recorded_total_amount"] == "75.00"
    assert data["source"]["sha256"] == hashlib.sha256(before).hexdigest()
    text = subprocess.run(
        command + ["--as-of", "2026-11-15"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    ).stdout
    assert "ESTIMATE, NOT RECORDED" in text and "86.42" in text
    error = subprocess.run(
        command + ["--start", "wrong"], cwd=ROOT, capture_output=True, text=True, timeout=10
    )
    assert error.returncode == 2 and error.stdout == "" and "Error:" in error.stderr
    assert FIXTURE.read_bytes() == before and FIXTURE.stat().st_mtime_ns == modified


def test_cli_tag_validation_and_no_budget(capsys):
    assert main([str(FIXTURE), "--tag", "team=platform", "--format", "json"]) == 0
    assert json.loads(capsys.readouterr().out)["recorded_total_cents"] == 6529
    assert main([str(FIXTURE), "--tag", "missing-equals"]) == 2
    assert main([str(FIXTURE), "--tag", "team=a", "--tag", "team=b"]) == 2
    assert main([str(FIXTURE), "--service", "none"]) == 0
    assert "No matching records" in capsys.readouterr().out


def test_money_and_json_edge_cases():
    assert core.money(-1) == "-0.01"
    assert core.load_budgets(None) is None
    with pytest.raises(core.BillingError):
        core.tags("x" * 2049)
    with pytest.raises(core.BillingError):
        core.tags('{"x":"é"}')
    with pytest.raises(core.BillingError):
        core.parse_json('{"x":1,"x":2}')
