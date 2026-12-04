# Verification

Local final results are recorded in `docs/verification.json`; terminal output is
captured in `docs/demo.txt`. These are actual native Python 3.12 checks on the
Mac, not claims about an unobserved CI run. Application and verifier source
SHA-256 values in the JSON bind this evidence to the shipped source files;
the installed wheel's application files also matched those source bytes.

Measured locally on macOS arm64 with Python 3.12.2: **67 tests passed, zero
skipped**. Statement coverage was 208/210 (99.05%); branch coverage was 85/88
(96.59%); combined coverage was 98.32%. Hash-locked installation, dependency
consistency, Ruff lint/format, source distribution and wheel build passed.
The tooling audit checked 39 pinned distributions and reported zero known
vulnerabilities. All nine installed-wheel CLI checks passed; both fixture hashes
and modification times were preserved, and the temporary environment was removed.

Reproduce the exact setup and check commands in the README. The dev lock pins
versions and hashes, including build tooling. Ruff checks source and formatting;
pytest records branch coverage, JUnit and JSON evidence. Dependency auditing
queries a vulnerability database for the tool lock: zero known findings is a
point-in-time observation, not proof of absence. The application wheel declares
no runtime dependencies. Container/image scans and infrastructure checks are
not applicable because this project has no containers or infrastructure.

Automated coverage includes exact cents, malformed amounts/dates/CSV/JSON,
currency restrictions, duplicate IDs before filters, size bounds, name/tag
validation, month edges, AND/OR filters, inclusive cutoffs, per-month budget
thresholds, absent-data status, explicit zero costs, leap-year projection and
half-up rounding. Tests also invoke the real module CLI and verify source bytes
and modification times remain unchanged.

`python -m build --no-isolation` creates the source distribution and wheel using
the installed pinned tools. `scripts/verify_wheel.py` then creates a disposable
venv with no installer packages and uses the development installer to install
the exact wheel with network/dependency resolution disabled. It verifies the
import comes from that environment, not the checkout, and exercises nine actual
console commands: monthly budget text; projection JSON and text; combined
filters; absent-record projection; invalid date; duplicate ID behind an
excluding filter; absent budgets; and below-budget output.

The installed-wheel evidence includes its SHA-256, nine outcomes, fixture hashes,
unchanged byte/mtime checks and disposable-environment cleanup. Evidence is
written in a `finally` block on failure as well. `evidence/` and generated build
files are ignored; selected sanitized results are committed under `docs/`.

The workflow repeats the same checks on Linux with pinned action revisions and
read-only repository permissions. It uploads only the explicit evidence files
and distribution artifacts. A passing local run must not be presented as proof
that this workflow has run. The publication gate requires the exact published
commit to pass [this workflow](https://github.com/davidkairu1999/059-cloud-cost-monitoring-tool/actions/workflows/ci.yml),
with its actual artifact results reviewed. The external batch release checkpoint
records that immutable commit, successful run URL, Linux results, and published
blob verification, avoiding a self-referential commit identifier in these docs.
