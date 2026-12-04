# Project 059 report

**Native implementation and installed-package verification passed.** Release
acceptance additionally requires a matching successful CI run for the exact
published commit, recorded in the batch release checkpoint. Repository:
<https://github.com/davidkairu1999/059-cloud-cost-monitoring-tool>.
No public cloud deployment exists or is needed.

The application turns explicitly supplied synthetic billing records into an
offline terminal dashboard or structured JSON. Full-file validation rejects
duplicates and invalid data before filtering. Exact integer cents support
monthly/service aggregation, local budget thresholds and separately labeled
calendar-day projections. The selected source is never updated by the tool.

Local evidence is recorded in `docs/verification.json` and `docs/demo.txt`.
The measured local result is 67 passing tests, 99.05% statement coverage,
96.59% branch coverage (98.32% combined), and zero known vulnerabilities across
39 audited development distributions. Ruff, dependency consistency and both
distribution builds passed.
Tests verify arithmetic, dates, malformed inputs, month/filter boundaries,
budgets, projection assumptions and source preservation. The actual built wheel
is installed into a disposable environment and its console entry point executes
nine verification commands outside the source import path. Build and dependency
audit results accompany the evidence. The maintained build-tool lock includes
setuptools 84.2.1 and wheel 0.48.0; no application runtime libraries are required.

The eight invented records total USD 75.00 across three months. November's
USD 55.00 exceeds its synthetic overall budget of USD 50.00; the storage total
exactly equals its USD 10.00 limit. The November 15 cutoff records USD 43.21 and
separately estimates USD 86.42. These figures demonstrate computation, not real
cloud prices, real billing or achieved savings.

Design choices favor a small auditable pipeline: immutable source reads,
strict decimal strings, no implicit currency conversion, deterministic output
and explicit missing-data states. Estimates assume a complete selected
month-to-date dataset and a constant daily rate; missing days count as zero.
There is no invoice reconciliation, credit support, external notification or
automated spend control.

Résumé evidence after release verification: implemented an offline Python
billing-analysis CLI with exact monetary arithmetic, strict validation,
multi-dimensional filters, budget alerts, projections and installed-package
verification. Refer to measured test and audit results rather than claiming
unmeasured performance, business savings or production cloud experience.

Documentation review, personal code walkthrough and independently implemented
change remain pending. The reserved previous-period comparison and service
variance challenge is unimplemented. Use **Implemented** only after publication
and matching CI verification; **Completed** requires the learner's real review
and independent practice.
