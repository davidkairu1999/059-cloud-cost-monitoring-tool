# Learning guide — pending personal work

Implementation evidence does not establish personal mastery. Documentation
review, code walkthrough, independent change and interview practice remain
pending until the learner performs them.

## Reading order

1. Run the README examples and compare them with `docs/demo.txt`.
2. Read the eight synthetic records and the budget document; calculate November
   totals by hand before reading the code.
3. Follow `cents`, `day`, `tags` and `load_billing` in `costs/core.py`. Explain why
   validation precedes filtering and why duplicate IDs cannot be auto-merged.
4. Trace `report`: selection, month grouping, per-month budgets and the separate
   projection. Then read `render_text` and `costs/__main__.py`.
5. Read the tests, then the installed-wheel verification script and CI workflow.
   Explain the difference between source tests and executing the built package.

## Predict, run, explain

- Predict November's recorded total and the as-of November 15 estimate. Change
  the cutoff to November 16 and explain both changes before running it.
- Predict how `--service storage --service functions` differs from adding two
  tag options. Confirm that the former is OR and the latter is AND.
- Predict the distinction between no records, an explicit zero-cost record,
  no budget document and an exact-budget match. Check the JSON status fields.
- Explain why February 2024 uses 29 days. For one cent recorded by February 2,
  calculate the projection without a floating-point number.

## Debugging exercises

Work only on copied synthetic fixtures in an owned scratch directory, preserving
the checked-in originals. Add a duplicate ID outside a selected date range and
explain why the entire file still fails. Try an invalid leap date, an extra CSV
column, duplicate JSON tag keys and a three-decimal amount. Each should fail
without a partial report. Compare source hashes before and after.

Remove a day from a copied fixture and inspect the estimate. The program cannot
distinguish an absent bill from a zero-cost day; describe the assumption that
makes the result usable and the risk that remains. Explain why a partial
month-to-date date filter is rejected but sparse input is not detected.

## Interview practice

- Why are integer cents suitable here? Which requirements would need a different
  representation or currency-specific minor-unit rules?
- How do inclusive cutoffs interact with multi-month recorded totals and a
  single-month projection?
- Why are budget checks applied after selection, and what does an empty selected
  month mean?
- What does a source hash prove, and what does it not prove?
- Which assertions require the installed package rather than imported source?
- What would reconciliation, credits or late invoices require beyond this lab?

## Reserved independent challenge — unimplemented

Add previous-period cost comparison with explainable service-level variance and
zero-baseline handling. Define the comparison periods and missing-data contract
before coding. Preserve exact arithmetic and distinguish unavailable percentage
change from a zero percentage. Add your own boundary and regression tests. This
feature and its learning completion are deliberately pending; the current
implementation contains no previous-period comparison.
