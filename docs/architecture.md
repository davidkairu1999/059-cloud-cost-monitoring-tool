# Architecture and decisions

```text
Explicit synthetic CSV ── strict bounded reader ── validated records
                                                      │
Optional budget JSON ── schema validation              │
                         │                            ▼
                         └─────────► inclusive date/service/region/tag selection
                                                      │
                                                      ▼
                               month → exact cents + service totals
                                         │                   │
                              recorded budget alerts     as-of estimate
                                         └─────────┬─────────┘
                                                   ▼
                                      text terminal / JSON stdout
```

There are no network services, cloud SDKs, credential readers, background jobs,
containers or dashboard server. `costs/core.py` owns validation, aggregation,
budget evaluation, estimation and presentation. `costs/__main__.py` parses CLI
options and converts expected validation or filesystem failures to exit status
2. A successful report returns 0. The installed console command is
`synthetic-costs`; `python -m costs` uses the same entry point.

The CSV is completely validated before selection. Consequently a duplicate ID,
wrong currency or malformed row cannot disappear behind a filter. The report
contains both input and selected counts. Data and budgets are read-only;
billing-source SHA-256 binds an output to the exact input bytes, including line
endings. The hash identifies content, not whether that content is authentic or
complete. Filename metadata uses the basename, not an absolute user path.

Strict decimal strings become integer cents once at the input boundary. All
summation and comparisons use integers. Projection divides an integer numerator
and rounds the remainder half up; it never uses binary floating point. Output
keeps recorded amounts, budget alerts and estimated amounts separate. Service
and month ordering are deterministic for review and machine comparison.

Files, record count, tag size and service-budget count are bounded. Names are
allowlisted; tags reject control characters and non-ASCII values. Error messages
do not echo full input records. There is no account access, real pricing data,
spend automation or automatic alert transport. This is a local teaching tool,
not an accounting system. It does not promise race-proof reads against a hostile
local process replacing files during execution; use stable owned fixture files.

`scripts/verify_wheel.py` is separate development tooling. It installs a known
wheel offline into an owned disposable environment and invokes the real CLI
from outside the checkout import path. It checks the imported package location,
version and absence of runtime dependencies, exact reports, validation failures,
fixture hash/mtime preservation and environment cleanup. The application itself
never invokes subprocesses or writes report files.

The CI workflow installs hash-locked tools, lints, tests, audits, builds and runs
that installed-wheel check. Audit traffic is a development check, not application
traffic. No secrets or write permissions are required. Publication state and
learning completion are tracked separately from the local implementation.
