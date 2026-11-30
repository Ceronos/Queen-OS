# Hive Boundary v0 — local qualification

Run recorded: 2026-11-19T21:06:48.845097+00:00

## Result

**18 unit tests passed**, plus one real CLI intake → inspection → rejection → verification workflow using an explicitly labeled laboratory fixture.

Environment: Python 3.14.4, cryptography 50.0.2, Linux x86_64. No dependencies were installed.

These are developer-run tests of the standalone reference implementation, not independent security acceptance, a live attack evaluation, a VM escape test, an Astra test, or proof of prompt-injection detection. No Queen-OS repository state was modified. No untrusted artifact was executed; no external target was contacted.

## Captured unit-test output

```text
test_binary_bytes_not_parsed (test_boundary.BoundaryTests.test_binary_bytes_not_parsed) ... ok
test_chain_deletion_detected_with_remaining_artifact (test_boundary.BoundaryTests.test_chain_deletion_detected_with_remaining_artifact) ... ok
test_cross_artifact_evidence_refused (test_boundary.BoundaryTests.test_cross_artifact_evidence_refused) ... ok
test_decision_requires_inspection (test_boundary.BoundaryTests.test_decision_requires_inspection) ... ok
test_duplicate_refused (test_boundary.BoundaryTests.test_duplicate_refused) ... ok
test_empty_ledger (test_boundary.BoundaryTests.test_empty_ledger) ... ok
test_event_tampering (test_boundary.BoundaryTests.test_event_tampering) ... ok
test_injection_stays_unknown (test_boundary.BoundaryTests.test_injection_stays_unknown) ... ok
test_intake_receipt_is_not_inspection (test_boundary.BoundaryTests.test_intake_receipt_is_not_inspection) ... ok
test_mismatched_signer_cannot_append (test_boundary.BoundaryTests.test_mismatched_signer_cannot_append) ... ok
test_oversize_refused_without_events (test_boundary.BoundaryTests.test_oversize_refused_without_events) ... ok
test_payload_tampering (test_boundary.BoundaryTests.test_payload_tampering) ... ok
test_persistent_reopen (test_boundary.BoundaryTests.test_persistent_reopen) ... ok
test_reject_is_terminal (test_boundary.BoundaryTests.test_reject_is_terminal) ... ok
test_review_does_not_authorize_execution (test_boundary.BoundaryTests.test_review_does_not_authorize_execution) ... ok
test_signed_intake (test_boundary.BoundaryTests.test_signed_intake) ... ok
test_state_tampering (test_boundary.BoundaryTests.test_state_tampering) ... ok
test_wrong_pin (test_boundary.BoundaryTests.test_wrong_pin) ... ok

----------------------------------------------------------------------
Ran 18 tests in 0.082s

OK
```

## CLI smoke test

```json
{
  "kind": "local CLI laboratory smoke test",
  "commands": [
    "init",
    "ingest",
    "inspect",
    "decide (reject)",
    "verify"
  ],
  "events_verified": 3,
  "artifacts_verified": 1,
  "result": "passed"
}
```

## What remains unproven

Host containment, detection quality, independent reviewer authentication, rollback resistance, key compromise recovery, availability under sustained load, crash/power-loss qualification, and interoperability with Queen-OS. See README.md for the threat model and next engineering gates.
