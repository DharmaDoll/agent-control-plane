# Claude Policy Advisor v5 adoption assessment

Date: 2026-12-31

On 2027-01-02, after redistribution/modification permission was confirmed, the
user requested formal adoption with the hardening workflow's strengths. The
current distribution and decision are documented in
[the adoption record](../../docs/claude-policy-advisor.md). The findings and
recommendation below remain a historical assessment of the original archive.

This document records the original archive assessment. The user subsequently
authorized fixes to findings 1–3; see [remediation and validation](REMEDIATION.md).
The ZIP remains unchanged, while `source/` now contains the patched review copy.
Original line references and the 44-test baseline below refer to the archive.

## Decision

Do not adopt the archive unchanged as a distributable skill. Reuse selected
designs after narrowing their scope and fixing the findings below. Prioritize a
read-only third-party skill reviewer; consider network diagnostics and MCP
inventory review separately. Keep the existing `claude-code-hardening` skill as
the canonical settings-candidate workflow.

The archive and its extracted files are review inputs, not installed skills.
No active Claude configuration, hook, approval registry, or existing skill was
changed. The existing untracked `skills_plan/` directory was left untouched.

## Provenance

- Input: user-specified `claude-policy-advisor-v5.zip` in Windows Downloads.
- Local archive: `claude-policy-advisor-v5.zip` beside this document.
- Extracted source: `source/claude-policy-advisor/` (24 archive entries).
- Archive SHA-256:
  `b3ea2c8a1900b783bebdc303b793970386b33c955ac3a152c266d15047da607f`.
- Archive paths, symlink entries, and individual entry sizes were checked before
  extraction. Original source remains preserved in the unchanged ZIP.
- No license or upstream revision identifier is included in the archive. Confirm
  provenance and redistribution permission before publishing adapted code.

## Fit with this repository

Useful characteristics:

- Standard-library Python, bounded inputs, strict JSON parsing, and offline
  diagnosis avoid dependency installation and live service side effects.
- Preview IDs bind proposed changes to settings, journal state, and intended
  operations. Existing restrictions are generally preserved through an overlay.
- The skill scanner uses descriptor-relative traversal, rejects links and special
  files, limits resource use, and hashes file content and modes.
- Diagnostics generally avoid printing raw configuration and error bodies.
- The documentation distinguishes static evidence from actual runtime controls.

The main mismatch is scope. One skill combines network diagnosis, local settings
mutation, managed profile generation, MCP policy review, skill scanning, approval
records, and runtime hooks. It also assumes organizational tiers and administration
that this personal collection does not otherwise require. Its skill instructions
and technical documentation are Japanese; adopted instructions and technical docs
would need English versions under this repository's conventions.

## Findings

### 1. Write preconditions remain instructions instead of enforced checks

Evidence: `source/claude-policy-advisor/README.md:20`,
`source/claude-policy-advisor/switch.py:259` and the subsequent write path.

The documentation requires an untracked, non-shared local settings file, but the
writer checks ownership, permissions, file type, and fingerprints without checking
Git tracking or establishing the intended repository root. A writable subdirectory
can be treated as the project. A caller can therefore meet the helper's checks
while violating the documented target constraints.

This is a significant adoption blocker for direct configuration writes, not proof
that the supplied CLI was used incorrectly here. Move repository identity and
tracked-file checks into the deterministic mechanism. Where sharing cannot be
established locally, require an explicit reviewed target or export only a new
candidate. The existing hardening skill already follows candidate-only behavior.

### 2. The scanner silently drops hosts and MCP identifiers after 64

Evidence: `source/claude-policy-advisor/skill_scan.py:98` and `:104`.

Both collections stop accepting entries at 64 without marking the result
incomplete or truncated. A synthetic skill containing 65 distinct HTTPS hosts
produced:

```json
{"fixture_hosts":65,"reported_hosts":64,"complete":true,"truncated":false,"decision":"REVIEW"}
```

The file digest still covers the content, so this does not establish a content
change-detection bypass. It does mean inventory, permission comparison, and
`new_hosts` / `new_mcp` summaries can omit relevant destinations or tools without
disclosing that omission. Flag the limit as incomplete and add regression fixtures
before reusing the scanner.

### 3. Unknown organizational MCP policy does not block local changes in code

Evidence: `source/claude-policy-advisor/mcp_policy.py:208` and `:240`.

An inventory item defaults to `org=unknown`. The implementation adds a warning but
can continue to a local-change preview when `--local-rules` is supplied, including
an allow rule for an explicitly reviewed read operation. The skill instructions
instead say to export proposals when organizational controls are unknown.

The flag attests that local permission rules are effective; it does not resolve
the individual item's organizational state. Enforce the documented distinction in
the helper. This is a gap between workflow and implementation, not evidence that
an actual managed deny is overridden at runtime.

### 4. Approval storage is not an independent authorization boundary

Evidence: `source/claude-policy-advisor/skill.py` defaults the registry to a directory
under the user's home; `skill_guard.py:70` accepts a registry owned by the current
user or root. Reviewer identity is a supplied label.

This is useful for personal review records and change detection. It cannot prove
independent administrator approval when the same identity can modify the registry,
reviewed code, or hook installation. For personal use, label it as a local review
record. For organizational enforcement, define externally managed ownership and
protected installation, or leave enforcement out of this project.

### 5. Configuration compatibility is not runtime validation

The current official references document exec-form hook `args`, `onFailure`, the
skill hook events, and `skillOverrides`; these are not rejected here as invented
settings. However, the Python tests invoke helper scripts directly and do not
establish how a particular Claude version loads or enforces the generated settings.

[Official hooks reference](https://code.claude.com/docs/en/hooks) documents version
requirements for failure-blocking behavior.
[Official settings reference](https://code.claude.com/docs/en/settings-reference#skilloverrides)
describes skill visibility controls and their marketplace-plugin limitation.
These pages were consulted on the assessment date. No installed Claude version was
certified, no full profile schema audit was performed, and no Claude session was
launched.

## Recommended adoption boundary

| Component | Recommendation | Required work |
| --- | --- | --- |
| Third-party skill static scan and file manifest | Highest-value reuse | Fix silent limits; keep read-only; separate generic inspection from Claude settings |
| Network error diagnosis | Useful optional extension | Keep offline and advisory; distinguish unresolved settings sources; preserve redaction |
| MCP inventory and permission comparison | Useful separate capability | Require complete inventory; keep name heuristics advisory; enforce unknown-policy handling |
| Settings overlay / undo / reset | Defer | Enforce target identity and preconditions; review concurrent writes and recovery; reconcile with existing hardening workflow |
| Approval registry and runtime guard | Defer | Define trust ownership, supported loading paths, version compatibility, and failure tests |
| Managed matsu/take/ume profiles | Reference material only | Do not replace task-based hardening samples with organization-wide policy defaults |

Avoid making the independent scanner import network diagnosis and the settings
writer just to inspect files. Extract only the small pure functions needed; do not
introduce a shared framework unless reuse demonstrates a need. Adopted skills must
remain self-contained under `skills/<name>/`.

## Control pattern and limitations

- Problem: third-party instructions and scripts can introduce unexpected access,
  execution, or external destinations.
- Unsafe behavior: automatically installing or running them to decide whether they
  are safe, or treating keyword matches as authorization decisions.
- Trust boundary: candidate contents are data; the reviewed scanner is trusted
  code. A local review record is not an external approver.
- Deterministic mechanism: bounded read-only traversal, file manifests, explicit
  incomplete results, and reproducible differences for human review.
- Residual risks: static scanning misses dynamic behavior and external code;
  filenames and hosts can themselves contain sensitive information; runtime
  loading can change after inspection. Content fingerprints are not provenance.
- Do not use this pattern as a sandbox, a substitute for service-side permissions,
  an automatic malware verdict, or proof of organizational approval.

## Executed validation

After inspecting the helper and test code, ran these supplied test entry points
using `python3 -I -B` from the repository root:

| Entry point | Result |
| --- | --- |
| `source/claude-policy-advisor/test_switch.py` | 8 passed |
| `source/claude-policy-advisor/test_mcp.py` | 11 passed |
| `source/claude-policy-advisor/test_network.py` | 12 passed |
| `source/claude-policy-advisor/test_skill.py` | 13 passed |

Total: 44 passed, no failures. Tests create disposable project/home fixtures and
synthetic inputs; no live service calls or active configuration writes were used.
They do not certify Claude runtime enforcement or cover the findings above.
The additional 65-host fixture reproduced finding 2. Findings 1, 3, and 4 are code
and documentation review results, not live-service attack demonstrations.

Not executed: agent-behavior evaluations, Claude runtime integration, managed policy
deployment, service/OAuth authorization checks, full schema validation, and
concurrent-writer or crash-injection tests.
