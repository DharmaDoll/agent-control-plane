# Adopt Claude Policy Advisor as a self-contained skill

Decision date: 2027-01-02.

The user confirmed redistribution/modification permission and requested formal
integration incorporating the strengths of `claude-code-hardening`. The supported
distribution is now `skills/claude-policy-advisor/`. The original archive and its
first fixes under `reviews/claude-policy-advisor-v5/` are historical evidence,
not a runtime or installation source. Existing untracked drafts are unaffected.

## Roles

| Skill | Responsibility | Boundary |
| --- | --- | --- |
| claude-code-hardening | Select a task-based baseline and generate reproducible settings | Does not diagnose arbitrary third-party code or replace service-side policy |
| claude-policy-advisor | Inspect third-party skills, diagnose refusals, review MCP, preserve proposals and manage bounded overlays | Does not replace the baseline generator or certify native enforcement |

Keep the baseline generator canonical instead of copying it. Neither skill
imports files from the other. The advisor adopts selection by needed capability,
plan/export/verify, private no-overwrite artifacts, explicit configuration-source
review, separate activation and synthetic checks, and bounded recovery. It retains
existing supported local changes as an explicitly requested workflow; it does not
make them the default response to diagnosis.

## Problem and deterministic mechanism

An agent can mistake a config proposal for installed protection, choose too much
access, or overwrite active settings while fixing a refusal. Untrusted skills and
tool metadata can also misrepresent their permissions and side effects.

Task-based routing constrains which workflow to use. The candidate helper binds
reviewed JSON, purpose, workspace, destination, version label and helper bytes to
a plan ID. It uses descriptor-relative reads/writes, rejects links/unsafe output
paths, creates a private new file exclusively, and verifies exact bytes. It never
activates settings. Existing mutation helpers retain explicit preview IDs, Git
target checks, change ownership records and dedicated restoration paths.

The trusted helper, interpreter, Git executable, local configuration and reviewed
input are the trust boundary. The personal approval registry is not an external
approver. Organization labels are not authenticated service state. Native checks
must establish version support, all effective sources and actual denied behavior.

## Residual risks and exclusions

Artifact verification is against the supplied draft, not regenerated runtime
policy; it is neither a full schema validator nor approval of hook commands.
Static scans remain heuristic, same-user hostile races remain outside the lock's
guarantee, and untracked files can still be shared. Organization-wide policy,
privileged unattended operation, active hook installation and native sandbox
certification are not delivered by this adoption.

Use the advisor for diagnosis and reviewable proposals. Do not use it as a sandbox,
automatic malware approval, independent admin approval, or an authentication
workaround. Formal repository support does not mean runtime enforcement was tested.

## Distribution and validation

The fixed installer catalogue includes the advisor as the seventh skill. README
and installation instructions include it. Instructions and technical references
are English; README is Japanese. Existing localized diagnostic output and input
detection remain compatible. `assets/` holds catalog/profiles/examples,
`scripts/` the helpers, `evals/` isolated tests, and `references/` detailed guidance.

See [validation](../skills/claude-policy-advisor/evals/validation.md) for actual
results and unexecuted native/agent checks. Provenance and permission are recorded
in [sources](../skills/claude-policy-advisor/references/sources.md); no unverified
upstream license identifier was invented.
