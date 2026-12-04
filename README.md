# 059 — Cloud Cost Monitoring Tool

An offline terminal dashboard for explicitly supplied **synthetic billing CSV**.
Python 3.12 validates every record before filtering, aggregates exact integer
cents, evaluates monthly budgets and labels projections separately from recorded
fixture costs. The application has no third-party runtime dependencies or
network operations. Fixture amounts and regions are invented, not cloud prices.

Native implementation and installed-package verification passed. A published
release is accepted only after its exact commit passes the
[CI workflow](https://github.com/davidkairu1999/059-cloud-cost-monitoring-tool/actions/workflows/ci.yml);
the batch release checkpoint records that commit and matching run. Personal learning remains pending.

## Run

Prerequisite: Python 3.12, on macOS or Linux. From this repository:

```sh
python3.12 -m costs fixtures/billing.csv --budgets fixtures/budgets.json
python3.12 -m costs fixtures/billing.csv --start 2026-11-01 --as-of 2026-11-15
python3.12 -m costs fixtures/billing.csv --service storage --service functions \
  --region lab-west-1 --tag team=research --tag env=dev --format json
python3.12 -m costs --help
```

The terminal report shows recorded totals and service breakdowns for each month,
local budget alerts, projection assumptions and the input SHA-256. JSON includes
integer cents and decimal display strings. `--start`, `--end` and `--as-of` are
inclusive. Repeated service or region options mean OR within that category;
different categories and tag pairs combine with AND. Names are case-sensitive.
An invalid file or option returns exit status 2 and no partial report.

The supplied eight records total USD 75.00: October 10.00, November 55.00 and
December 10.00. November through the 15th records USD 43.21 and estimates USD
86.42 for the month. These are fixture calculations, not actual expenditure.
See [the captured installed-package demonstration](docs/demo.txt).

## Input contract

CSV columns must appear exactly in this order:
`id,date,service,region,currency,amount,tags`. UTF-8, optionally with a BOM, is
accepted. CSV quoting must be valid; blank physical lines are ignored by the CSV
reader. Files must be explicitly selected regular files, not final-component
symlinks, with at most 5,000,000 bytes and 10,000 records.

| Field | Rule |
| --- | --- |
| `id` | Unique across the entire file, including excluded records; 1–64 ASCII letters, digits, `_` or `-`, beginning with a letter or digit |
| `date` | Actual calendar date, exact `YYYY-MM-DD` |
| `service`, `region` | Lowercase letter followed by up to 39 lowercase letters, digits, `_` or `-` |
| `currency` | Exactly `USD`; currencies are never mixed or converted |
| `amount` | Nonnegative decimal string, exactly two decimal places; maximum `999999999.99`; no signs, exponent notation, leading zeroes or floats |
| `tags` | JSON object, at most ten entries and 2,048 characters; keys follow the service name rule; values are 1–64 printable ASCII characters; duplicate keys rejected |

See [fixtures/billing.csv](fixtures/billing.csv) for CSV escaping of JSON tags.
No row is silently deduplicated or repaired. The input is opened only for reading;
reports go to standard output. Supplying real billing or confidential tags is
outside this demonstration's scope.

## Budgets, missing data and estimates

[fixtures/budgets.json](fixtures/budgets.json) defines `currency`,
`monthly_budget` and `service_budgets`. Amounts use the same USD string format.
Limits apply independently to each selected month after filters. Equal cost
produces `at_budget`; greater cost produces `over_budget`; below a limit produces
no alert. A configured service absent from an otherwise selected month contributes
zero, so a zero limit can produce `at_budget`. Alerts are local output only.

`budget_status` distinguishes `not_configured`, `no_records` and `evaluated`.
Absent months do not get invented zero rows or budget assessments. A zero report
total with no records is not proof of zero spending.

`--as-of` also excludes later records and estimates **only its calendar month**.
The selected date window must include the entire month-to-date interval. The
estimate is recorded month-to-date cents × days in month ÷ elapsed calendar days,
rounded half up to one cent using integer arithmetic. A zero-cost record permits
a zero estimate; no records in that month produces an unavailable estimate.
Complete selected records through the cutoff are an explicit assumption, not a
completeness check: missing days count as zero and sparse input can understate
the estimate. There is no seasonality, invoice-delay, credit, tax, forecast-budget
alert or price-model adjustment. Prior selected months remain recorded totals.

## Verify and build

Dependency downloads and the vulnerability lookup need network access; running
the installed application and wheel smoke checks does not.

```sh
python3.12 -m venv .venv
export PIP_CACHE_DIR="$PWD/.cache/pip"
.venv/bin/python -m pip install --require-hashes -r requirements-dev.txt
.venv/bin/python -m pip check
.venv/bin/ruff check costs tests scripts
.venv/bin/ruff format --check costs tests scripts
mkdir -p evidence .scratch/build-temp
.venv/bin/pytest --cov=costs --cov-branch --cov-report=term-missing \
  --cov-report=json:evidence/coverage.json --junitxml=evidence/tests.xml
.venv/bin/python -m pip_audit -r requirements-dev.txt --require-hashes \
  --disable-pip --format json --output evidence/tooling-audit.json
TMPDIR="$PWD/.scratch/build-temp" .venv/bin/python -m build --no-isolation
.venv/bin/python scripts/verify_wheel.py
```

The build uses the hash-locked installed setuptools and wheel tools. The smoke
script installs the exact built wheel with `--no-index --no-deps` into a new
temporary environment, runs its console entry point away from the source tree,
then removes that environment. Its evidence includes the wheel hash, source
preservation checks and actual CLI outcomes. Do not run with a redirected scratch
or evidence directory. Nothing stays running: each CLI command exits. Cleanup is
limited to this repository's generated `.venv/`, `.cache/`, `.scratch/`,
`evidence/`, `build/`, `dist/` and `*.egg-info/` if no longer needed; retain
evidence before removing it. No infrastructure or global cleanup is needed.

See [architecture](docs/architecture.md), [verification](docs/verification.md),
[project report](docs/project-report.md) and [learning guide](docs/learning-guide.md).
Previous-period comparisons and service variance are reserved for independent
learning and are deliberately absent.
