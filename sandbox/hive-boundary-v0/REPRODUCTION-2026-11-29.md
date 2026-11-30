# Local reproduction — 2026-11-29 (Sable)

Added by Sable as part of the graduation PR preparation under the standing
incorporation rule (local reproduction → PR → review; Decisions Ledger #13,
delegated by Johnny 2026-11-28). The five original files in this directory are
byte-identical to the audited snapshot of record; this note is the only
addition.

## Source of record

- Snapshot: `co-scientist-outputs.zip`, SHA-256
  `1d33b523ee59a1bac1aecece1982a37eeff3e3069217a613b0461c5487ce3783`
  (Johnny-supplied 2026-11-26; Audit #1 reproduction receipt, same date).
- File SHA-256 (identical in snapshot, fresh copy, and this package):
  - `hive_boundary.py` — `aeb63d94b9087c02c52359fd082ee54d8bff390f3b56d072cb91d10ee7ec2866`
  - `test_boundary.py` — `78b0c9557bee2556eff22b9799aa7cce782d58a33cdd4e72431a4396717f57a0`
  - `README.md` — `67b4b59d2f4dc08413ec51067b25f05c251a945dbc12daaba204e53c3a04b1f0`
  - `TEST_RESULTS.md` — `a85aa1c2b77850199c441efd433636049205a13d3a096997d8ccac81e190d9b0`
  - `requirements.txt` — `8b5c18678b29b5e8e0fb586a35ac1dce3ccd9da321e8f12ace0e118350b4e568`

## Fresh rerun, 2026-11-29 (this machine)

- Environment: CPython 3.12.3, cryptography 50.0.2 (the pin in
  `requirements.txt`, via the reproduction venv), Linux x86_64.
- Unit tests: `python -m unittest test_boundary -v` — **18/18 OK** (0.082 s),
  matching the shipped `TEST_RESULTS.md` count.
- CLI smoke (fresh temp directory, labeled laboratory fixture):
  init → ingest → inspect → decide (reject) → verify — **passed**;
  verify reported 3 events, 1 artifact, chain head consistent.
- Placement note: this directory sits outside `src/`, `tests/`, and
  `scripts/`, so the repo's pytest collection (`testpaths = ["tests"]`) and
  ruff scope do not pick it up; it remains a standalone reference
  implementation, as its README states. Its `cryptography 50.0.2` pin is its
  own and differs from the repo package pin (`>=43,<47`); nothing here is
  imported by `queen_os`.

## Honest limits (unchanged from the audit)

- This is fixture-scale, honestly self-classified code
  (`OFFLINE_LAB_FIXTURE_NOT_DEPLOYMENT_QUALIFIED` lineage). It is **not**
  integrated with Queen-OS and establishes no deployment readiness.
- Deployment NO-GO stands: OS credential isolation HOLD and independent
  acceptance HOLD (see Issue #49). This PR asks for review only; it is not
  a merge request on any deployment authority.
