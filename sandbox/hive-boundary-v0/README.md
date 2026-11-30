# Hive Boundary v0 — offline evidence-bound intake

## Status and scope

A standalone reference implementation for the first Queen-OS security boundary. It is **not integrated with Queen-OS**, not a production deployment, not an execution sandbox, not a malware or prompt-injection detector, and not an autonomous red-team engine. No repository changes, installations, model calls, network reconnaissance, counterattacks, or Astra operations were performed.

The implemented slice is deliberately narrow: retain bounded incoming bytes as quarantined data, sign observations, require artifact-bound inspection evidence for an explicit operator decision, and detect specified local integrity violations. The artifact is never executed, expanded, rendered, sent to a model, or exported into trusted Hive state.

The tests are labeled laboratory inputs. They exercise real code, database writes, cryptographic signing, verification, and refusal paths. They do not simulate successful protection against a live attacker or establish hostile-code containment.

## Implemented workflow

1. **Intake:** at most 1 MiB per artifact; content-addressed SHA-256 identity; original bytes retained in SQLite. The source string is explicitly an unauthenticated claim.
2. **Inspection:** only byte length, strict UTF-8 decodability, and NUL presence. Maliciousness and injection status remain `unknown`. No general document or archive parser is invoked.
3. **Decision:** an operator supplies a reviewer claim, rationale, and the receipt of an inspection of this exact artifact. The terminal outcome is `rejected` or `reviewed_data`. The latter is **not** an authorization to execute, invoke tools, modify memory, or influence a production model.
4. **Evidence:** Ed25519-signed, hash-linked events bind the original artifact digest, operation, details, timestamp, and previous event hash. All mutations first verify existing evidence, then update state and append their receipt in one SQLite transaction. An invalid operation rolls back.
5. **Verification:** checks signatures against a supplied public-key pin, event sequence and chain, artifact digests, inventory, and current state against event replay.

Duplicate content is refused rather than silently treated as a new intake. Multiple source observations of identical content and re-review workflows are not implemented. Source claims and reviewer text are bounded but remain untrusted strings; downstream viewers must escape them.

## Run on the Astra

Requires Python 3.12+ on Linux and `cryptography` (tested here with Python as reported in `TEST_RESULTS.md`, cryptography 50.0.2). No GPU is needed. Have your engineer provision the dependency using your approved package process; this session installed nothing. The CLI uses Linux file flags and is not qualified for Windows.

After extracting the bundle into a trusted working directory, run these commands from that directory. Replace `incoming.bin` with a local regular file you intentionally want to intake. Use a private directory with a restrictive umask. Do not run as root.

```bash
umask 077
python3 hive_boundary.py --db boundary.sqlite --public public.key --key signing.key init
python3 hive_boundary.py --db boundary.sqlite --public public.key --key signing.key ingest incoming.bin --source operator-supplied
```

Record the returned artifact digest, then:

```bash
python3 hive_boundary.py --db boundary.sqlite --public public.key --key signing.key inspect ARTIFACT_SHA256
```

Record the returned inspection receipt hash. Reject by default:

```bash
python3 hive_boundary.py --db boundary.sqlite --public public.key --key signing.key decide ARTIFACT_SHA256 --inspection INSPECTION_RECEIPT --reviewer OPERATOR --rationale 'Not accepted as reviewed data'
```

Only if explicitly intended, append `--approve-data` instead. This changes a database label only; it does not promote the bytes into another system.

Verification does not need the private key:

```bash
python3 hive_boundary.py --db boundary.sqlite --public public.key verify
python3 -m unittest discover -s . -p 'test_*.py' -v
```

All global flags must precede the subcommand. `init` refuses to replace existing paths. Initialization spans separate filesystem operations and is **not crash-atomic**; inspect partial initialization manually rather than overwriting it. Normal state/event changes are SQLite transactions. A failed CLI operation returns a Python error and a nonzero exit code.

## Threat model and honest limitations

**Protected against within this implementation's assumptions:** accidental or unauthorized modification of stored payloads, states, or signed event bodies; wrong verification key; admission without matching inspection evidence; oversized payload intake; duplicate intake; a decision silently granting execution authority.

**Trusted:** Python, cryptography, SQLite, OS, filesystem, operator, signing process, and the independently retained public-key pin. Public-key storage alongside the database is convenient for local testing but does not make the pin independent. A hostile local host is outside this prototype's protection.

**Not established:**

- Hostile-code isolation. SQLite BLOB storage is logical quarantine, not a VM or security boundary against a host exploit. The receiving process still handles untrusted bytes.
- That reviewed data is true, nonmalicious, or safe to feed to an LLM. Human approval can be wrong. No detector can be inferred from the metadata check.
- Independent reviewer identity. The reviewer is an operator-supplied claim signed by the same local service key; there is no separate reviewer credential, quorum, or enforced role separation.
- Resistance to a compromised signer, stolen key, database deletion, or coherent rollback of database and events. A valid old database can verify. Production needs independently witnessed heads, protected keys, key rotation/revocation, and anchored freshness.
- Authoritative time. UTC timestamps are host-clock claims, not trusted timestamps.
- Availability, sustained input flooding, global storage quotas, retention, secret handling/DLP, multi-host operation, or concurrent-process stress. The 1 MiB cap is per artifact, not an overall storage bound. Verification currently scans all records and scales poorly.
- Safe paths in hostile directories. CLI input refuses final-component symlinks and nonregular files, but trusted parent directories, database paths and key paths are assumed. No filesystem race-resistance qualification has been performed.
- Crash/power-loss behavior beyond SQLite's normal transaction mechanism, independent attestation, production authorization, or broad security certification.

A signature establishes which key signed specific bytes, not that those bytes describe the truth. The event encoding is project-local sorted ASCII JSON, **not a claim of RFC 8785 compliance or Queen-OS receipt compatibility**.

## Target architecture beyond v0

```text
Untrusted source
  -> bounded ingress / rate and storage limits
  -> raw quarantine + signed intake evidence
  -> disposable inspection VM (no Hive credentials; egress denied)
  -> constrained, still-untrusted findings
  -> independently credentialed policy/approval service
  -> data-only staging / separate action authorization
  -> trusted Hive services

Externally witnessed receipt heads and revocation/recovery span these steps.
```

A genuine inspection cell should be a disposable VM or comparably justified isolation boundary when executing hostile content. Containers can be an additional layer, not an assumed complete defense. Inspection output must never directly become instructions or capabilities.

### Next engineering gates

1. **Independent security review:** agree asset inventory, trust boundaries, authorized test scope, severity taxonomy and acceptance criteria. Decide which artifacts can ever reach models and under which authority.
2. **Identity and evidence:** separate reviewer/service keys, explicit signed decisions, anchored heads, anti-replay/freshness rules, key compromise recovery and provenance compatibility with the actual Queen-OS interfaces. Preserve existing engineers' authority boundaries.
3. **Host containment:** engineer an OS-level or VM-based disposable inspection runner with no production secrets, egress enforcement, bounded compute/storage, teardown, and independent escape/egress tests. No runtime execution permission should be inferred from this prototype.
4. **Evidence broker:** restricted schemas, resource caps, safe presentation, source-to-claim links, and adversarial tests of instruction laundering through findings. A schema alone does not prove semantic safety.
5. **Adversarial learning loop:** separately credentialed red team, defender, and evaluator; authorized isolated targets; preserved original failures; held-out attacks; legitimate-use regression tests. Neither team can edit the evaluator or its receipts.
6. **Recovery:** dependency graphs for influenced beliefs/artifacts, revocation propagation, disconnected-hive reconciliation, signed checkpoints, and recovery drills.

Deception experiments can use owned honeypots and canaries. Returning scout observations must re-enter quarantine. Source addresses are not reliable actor attribution. External testing requires explicit authorization; automatic hack-back is not part of this design.

## Files

- `hive_boundary.py`: executable library and CLI.
- `test_boundary.py`: 18 local unit tests.
- `requirements.txt`: tested dependency pin.
- `TEST_RESULTS.md`: captured test run and qualification limits.
- `README.md`: this specification, operating instructions, and staged build gates.
