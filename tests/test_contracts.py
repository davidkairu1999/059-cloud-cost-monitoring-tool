import json
from datetime import date
from pathlib import Path

import pytest

from costs import core
from costs.__main__ import main

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures/billing.csv"


def test_service_and_region_lists_are_or_and_tag_filters_are_and():
    records, source = core.load_billing(FIXTURE)
    data = core.report(
        records,
        source,
        services=["storage", "functions"],
        regions=["lab-east-1", "lab-west-1"],
        tag_filters={"team": "research", "env": "dev"},
    )
    assert data["selected_records"] == 3
    assert data["recorded_total_cents"] == 971
    assert (
        core.report(records, source, tag_filters={"team": "research", "env": "prod"})[
            "selected_records"
        ]
        == 0
    )


def test_inclusive_dates_and_monthly_budgets_apply_after_filtering():
    records, source = core.load_billing(FIXTURE)
    budgets = core.load_budgets(ROOT / "fixtures/budgets.json")
    data = core.report(
        records,
        source,
        start=date(2026, 10, 31),
        end=date(2026, 11, 1),
        budgets=budgets,
    )
    assert data["selected_records"] == 2
    assert [m["total_cents"] for m in data["months"]] == [1000, 1234]
    assert data["budget_status"] == "evaluated" and data["budget_alerts"] == []
    assert "below the supplied monthly limits" in core.render_text(data)


@pytest.mark.parametrize("configured,expected", [(False, "not_configured"), (True, "no_records")])
def test_no_data_and_no_configuration_are_distinct(configured, expected):
    data = core.report(
        [],
        {"sha256": "0" * 64},
        budgets={"overall": 0, "services": {}} if configured else None,
    )
    assert data["budget_status"] == expected
    assert "Not evaluated" in core.render_text(data)


def test_zero_cost_records_are_known_zero_but_no_record_month_is_unavailable():
    records = [core.Record("zero", date(2024, 2, 1), "compute", "lab-east-1", 0, {})]
    data = core.report(records, {}, as_of=date(2024, 2, 29))
    assert data["projection"]["estimated_cents"] == 0
    assert data["projection"]["status"] == "estimated"
    assert core.report(records, {}, as_of=date(2024, 3, 1))["projection"]["status"] == "no_records"


def test_deeply_nested_budget_json_is_a_controlled_validation_error(tmp_path, capsys):
    path = tmp_path / "nested.json"
    path.write_text("[" * 2000 + "0" + "]" * 2000)
    assert main([str(FIXTURE), "--budgets", str(path)]) == 2
    captured = capsys.readouterr()
    # JSON parser nesting limits differ across supported Python 3.12 patch versions.
    # Both a parser rejection and the top-level budget-schema rejection must remain
    # controlled CLI validation failures rather than leaking a traceback.
    assert not captured.out
    assert captured.err.startswith("Error: ") and "Traceback" not in captured.err


def test_budget_input_preservation_and_duplicate_keys(tmp_path, capsys):
    path = tmp_path / "budgets.json"
    path.write_bytes((ROOT / "fixtures/budgets.json").read_bytes())
    before, modified = path.read_bytes(), path.stat().st_mtime_ns
    assert main([str(FIXTURE), "--budgets", str(path), "--format", "json"]) == 0
    assert json.loads(capsys.readouterr().out)["budget_status"] == "evaluated"
    assert (path.read_bytes(), path.stat().st_mtime_ns) == (before, modified)
    path.write_text('{"currency":"USD","currency":"USD"}')
    with pytest.raises(core.BillingError, match="duplicate-key"):
        core.load_budgets(path)


def test_invalid_filter_and_missing_input_are_controlled_errors(capsys, tmp_path):
    assert main([str(FIXTURE), "--service", "bad service"]) == 2
    assert not capsys.readouterr().out
    assert main([str(tmp_path / "absent.csv")]) == 2
    assert not capsys.readouterr().out
