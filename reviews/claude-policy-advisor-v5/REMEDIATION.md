# Local remediation of Claude Policy Advisor v5

Date: 2026-12-31. Scope: the user's requested fixes to assessment findings 1–3.
The original ZIP is unchanged. The patched copy is `source/claude-policy-advisor/`;
it has not been installed, activated, committed, or promoted to `skills/`.

## Behavior changes

### Settings target verification

`switch.write_target` uses read-only commands through `/usr/bin/git`. It requires
the current directory to be the worktree root and the local settings path to be
absent from the index. Missing Git, command failure, timeout, malformed repository
state, a non-Git directory, and a nested working directory fail closed. No Git
initialization, ignore changes, authentication changes, or automatic untracking
are performed.

The subprocess environment excludes inherited Git redirects and global/system
configuration. The worktree path, Git directory path, and Git directory identity
are included in the preview. Validation is repeated inside the advisor's lock
before settings writes. Read-only status and exports do not acquire this Git
requirement. Test projects now initialize disposable local Git repositories.

Residual limits: a root check cannot infer the user's intended repository if the
user selected a different valid root. Untracked files can still be shared by
sync tools or later staged. Local Git configuration and the installed Git binary
remain trusted inputs. The advisor lock does not lock out Git or arbitrary
same-user processes; concurrent hostile modification is not covered by these
checks. This is not an organizational enforcement boundary.

### Incomplete inventory reporting

`skill_scan.text_scan` retains up to 64 distinct hosts and 64 distinct MCP names.
The first additional distinct entry sets `truncated=true`, marks the scan
incomplete, and adds a bounded inventory-limit finding. Duplicate entries do not
consume capacity or create false overflow. Existing enrollment checks reject
incomplete scans. Full file fingerprints still cover the input bytes.

Earlier approvals that relied on silently truncated summaries require review;
the patch does not rewrite existing approval records or automatically certify
them. Splitting review scopes helps investigate an overflow but does not grant
permission to enroll an incomplete full-skill scan.

### Unknown MCP policy and restoration

`mcp_policy.run` prevents local `allow`, `ask`, and `base` operations on an item
whose `org` is missing or `unknown`, including with `--local-rules` or an old
preview ID. Audit and proposal export remain available, and explicit deny rules
can still be added. A blocked mixed batch does not partially apply other edits.
Known organizational `ask` and `blocked` handling is preserved.

Generic restoration cannot bypass this review: `switch.py undo` refuses a change
to MCP entries, and `reset` preserves MCP entries while resetting domain and
fixed-tool overlays. Restore individual MCP entries using a reviewed inventory:

```sh
python3 -I -B mcp_policy.py set --inventory /path/to/reviewed-inventory.json \
  --rule reviewed_tool=base --local-rules
```

Apply only after reviewing the resulting preview, using the same command and its
preview ID. No inventory `org` label is a live authorization check; do not fabricate
`normal` to enable a write. Read-only service permissions and actual runtime
settings still require independent verification.

## Executed validation

The original archive's baseline was 44 passing tests. Added regressions were run
before implementation: wrong-root/non-Git/tracked-target checks, unknown-policy
checks, and host/MCP overflow assertions failed for the expected missing behavior.
The fixes were then implemented and the affected suites rerun. Additional checks
cover corrupted index data, repository replacement, policy changes after preview,
and restoration through the generic CLI.

Final commands (from repository root):

```sh
python3 -I -B reviews/claude-policy-advisor-v5/source/claude-policy-advisor/test_switch.py
python3 -I -B reviews/claude-policy-advisor-v5/source/claude-policy-advisor/test_mcp.py
python3 -I -B reviews/claude-policy-advisor-v5/source/claude-policy-advisor/test_network.py
python3 -I -B reviews/claude-policy-advisor-v5/source/claude-policy-advisor/test_skill.py
```

| Suite | Result |
| --- | --- |
| Settings switch | 13 passed |
| MCP policy | 15 passed |
| Network diagnosis | 12 passed |
| Skill inspection and registry | 14 passed |
| Total | **54 passed; no failures or skips** |

Tests use disposable local projects, review registries, and synthetic data. The
repository's own index and active Claude settings were not modified. Existing
untracked drafts were preserved. No dependencies or live-service calls were needed.

Not run: Claude runtime enforcement, agent behavior evaluation, cross-platform
validation, forced concurrent-writer/crash tests, and managed deployment.

## Security Report

Guided by: file-handling-and-uploads, authorization-access-control,
input-validation-injection, and mcp-security.

### Unchecked settings destination

- **Issue**: missing deterministic target validation.
- **Location**: `source/claude-policy-advisor/switch.py`, `write_target` / `run`.
- **Severity**: Medium.
- **Status**: Remediated for the identified root/index checks.
- **Action**: enforce Git root and untracked index status, bind preview to checkout,
  and recheck before writing; fail closed on inspection errors.
- **Residual risk**: same-user races, non-Git sharing, and user-selected wrong roots
  remain outside the guarantee described above.

### Silent inventory truncation

- **Issue**: incomplete scan presented with completion indicators.
- **Location**: `source/claude-policy-advisor/skill_scan.py`, `text_scan`.
- **Severity**: Medium.
- **Status**: Remediated.
- **Action**: report distinct-entry overflow as incomplete and prevent enrollment;
  regression coverage includes 64, 65, and duplicate entries in both inventories.
- **Residual risk**: static analysis remains heuristic; earlier approvals need
  review and are not automatically revoked.

### Unknown organizational policy permits local relaxation

- **Issue**: missing authorization precondition in the local policy workflow.
- **Location**: `source/claude-policy-advisor/mcp_policy.py`, `run`, and
  `switch.py`, `selection` / `run`.
- **Severity**: Medium.
- **Status**: Remediated for unknown-policy and generic restoration paths.
- **Action**: restrict unknown states to audit/export or deny additions; require
  reviewed inventory for MCP restoration; prevent generic undo/reset relaxation.
- **Residual risk**: organizational state is a caller-reviewed attestation, not
  independently queried live-service authorization.

### Personal registry is not independent administrator approval

- **Issue**: trust-boundary limitation, not an independent approval service.
- **Location**: `source/claude-policy-advisor/skill_guard.py`, approval registry.
- **Severity**: Informational.
- **Status**: Mitigated through explicit documentation; deployment unchanged.
- **Action**: clarify the personal-record role in README, skill instructions, and
  third-party review documentation; no new authentication framework introduced.
- **Residual risk**: a same-user writable registry cannot prove independent
  authorization. Organization-wide enforcement remains deferred.
