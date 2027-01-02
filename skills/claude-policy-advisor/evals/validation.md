# Validation record

Date: 2027-01-02. Target: the formal `claude-policy-advisor` working-tree skill,
including relocated helpers/assets, candidate lifecycle and distribution entry.

## Automated local results

| Suite | Result | Evidence scope |
| --- | --- | --- |
| Settings switch | 13 passed | Git root/index checks, preview identity, existing overlays, restoration |
| MCP policy | 15 passed | Unknown-policy blocks, stale previews, export, dedicated recovery, guard inputs |
| Network diagnosis | 12 passed | Error classification, refusal evidence, redaction, candidate output |
| Skill inspection | 14 passed | Static fixtures, limits, review records, change detection and visibility controls |
| Candidate artifacts | 10 passed | No-overwrite lifecycle, exact bytes, stale plans, metadata/link/size/mode checks |
| **Advisor total** | **64 passed** | No failures or skips |
| Distribution helper | **45 passed** | All seven names, both agent roots, fixed-commit installation and verification, actual advisor-only installation |

The advisor suite ran from the repository, then from a standalone copy outside
the repository. The standalone copy ran all 64 tests successfully. After a final
change to expose fixed diagnostic reasons without raw parser/filesystem values,
the candidate suite was rerun. All 10 tests passed. The distribution fixture
installs the actual advisor alone, runs its profile-producing and profile-checking
helpers plus candidate CLI help, then verifies installed files. It has no runtime
dependency on the review archive or another skill.

Commands from the repository root:

```sh
python3 -B -m unittest discover -s skills/claude-policy-advisor/evals -p 'test_*.py' -v
python3 -B -m unittest discover -s skills/claude-policy-advisor/evals -p 'test_candidate.py' -q
python3 -B -m unittest discover -s tests -p 'test_manage_skills.py' -q
```

From an independently copied skill directory:

```sh
python3 -B -m unittest discover -s evals -p 'test_*.py' -q
```

Tests use disposable projects, synthetic configuration and local Git repositories.
No Claude session, live service, authentication change or active hook installation
is involved. Candidate export is not activation. Documentation link and Python
syntax checks supplement the behavioral tests; they are not native checks.

## Not executed

- Agent-behavior evaluations in [scenarios.md](scenarios.md).
- Native Claude version compatibility, effective settings and actual tool-path
  sandbox/permission probes.
- macOS/WSL2 runtime validation, corporate policy deployment or service-side OAuth
  checks. POSIX helper tests here were executed on Linux.
- Hostile concurrent modification, crash injection and machine-compromise tests.

There is no runtime-certified Claude version. Report artifact checks, local
configuration saves and native enforcement separately. Formal distribution does
not upgrade any of these NOT_RUN outcomes to PASS.

## Security report

Guided by file handling, authorization, input validation and MCP boundaries.

### Candidate overwrite or unintended activation

- **Issue**: uncontrolled artifact destination and conflation of save with activate.
- **Location**: `scripts/candidate.py`, `run`, `directory`, `read_file`.
- **Severity**: Medium.
- **Status**: Prevented in the new workflow.
- **Action**: normalize absolute paths, reject links/protected locations, require
  a private output parent, bind plans, create exclusively with 0600 mode, verify
  bytes, and always report native NOT_VERIFIED/policy REVIEW_REQUIRED.
- **Residual risk**: draft semantics and hook commands need review; caller-supplied
  version labels and same-user hostile races are not certification. Interrupted
  writes may leave a partial artifact, which must not be overwritten or activated.

### Regression of reviewed policy checks during adoption

- **Issue**: losing target, overflow or unknown-policy checks while relocating code.
- **Location**: `scripts/switch.py`, `skill_scan.py`, `mcp_policy.py` and evals.
- **Severity**: Medium.
- **Status**: Prevented through retained checks and regression coverage.
- **Action**: preserve the remediated behavior and verify it in the standalone
  distribution, including the dedicated MCP restoration path.
- **Residual risk**: static inventories and organizational labels are reviewed
  inputs, not live service authorization; Git checks do not cover non-Git sharing.

### Overstated personal approval or native enforcement

- **Issue**: a local registry or matching candidate can be mistaken for independent
  approval or proven isolation.
- **Location**: SKILL.md, references/limitations.md, references/operations.md.
- **Severity**: Informational.
- **Status**: Mitigated through explicit boundaries and separate activation gate.
- **Action**: keep native certification unset, classify personal registry records
  correctly, and document source/version review and synthetic native checks.
- **Residual risk**: administrator ownership and runtime checks remain deployment
  requirements; this skill is not an unattended enforcement service.
