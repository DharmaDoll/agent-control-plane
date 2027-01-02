---
name: claude-code-hardening
description: Review Claude Code CLI hardening, recommend a settings sample for source review, local development or public dependency retrieval, and generate a reproducible candidate with activation checks and recovery. Use for hardening setup, configuration review or update revalidation; not ordinary coding or organizational policy deployment.
---

# Claude Code hardening

Prepare a bounded local-tool policy for Claude Code. This skill is self-contained
and can be invoked as `/claude-code-hardening` in Claude Code. Its Python 3.10+
helper uses only the standard library on POSIX systems.

Keep this workflow for initial task-based sandbox candidates. Third-party skill
inspection, network refusal diagnosis and MCP permission review belong to the
separate `claude-policy-advisor` skill when available. Neither skill depends on
the other at runtime; do not combine their outputs automatically or treat an
advisor proposal as a replacement for this baseline's activation gate.

**Current evidence: candidate generation and artifact checks only. No Claude Code
version is runtime-certified.** The helper neither starts Claude nor changes its
active settings. Do not describe a generated candidate as installed, active,
offline, or sandbox-verified. Read [operations.md](references/operations.md)
for exact commands and the activation gate.

## Inspect before changing anything

Establish the requested operation, workspace, OS home, actual Claude config
directory, trusted executable and exact CLI version. Never substitute another
home to bypass a conflict. Inspect only relevant setting names and classifications;
do not dump config bodies, environment values, MCP URLs, credentials or logs.

Account for user, project, local, command-line and managed settings, environment
overrides, hooks, plugins, MCP and additional directories. Use the existing
session's `/status`, `/permissions` and `/sandbox` views where available. Report
unknown sources as `REVIEW_REQUIRED`; do not infer defaults or remove controls.
An inspection request authorizes no export, activation, probes, cleanup or upgrade.

Read [sources.md](references/sources.md) when interpreting settings or updating
compatibility. Third-party templates are design references, not authority to run
their hooks or overwrite settings. Settings lists merge; an empty list does not
remove inherited permissions, sandbox exclusions, network grants or write paths.

## Recommend a sample for the task

Start with what the user wants to do. Read
[scenarios.md](references/scenarios.md) for selection criteria, examples and
limitations; use `python3 -B scripts/harden.py samples` for the built-in catalogue.

| User's task | Recommended sample |
| --- | --- |
| Read source/documents without executing code | `code-review` |
| Edit/build/test with dependencies already available | `local-development` |
| Retrieve public npm dependencies, then edit/test | `npm-dependencies` |
| Retrieve public PyPI dependencies, then edit/test | `pypi-dependencies` |

Recommend the narrowest sample that meets the stated task. A language or manifest
alone is not a reason to add network grants. Explain the recommendation, added
domains and limitations before export. If the user's intent is already clear,
use it without asking again. Otherwise ask whether shell execution or public
dependency retrieval is needed; do not ask the user to design a JSON policy.

The network samples add only named public-registry domains to the development
baseline. These are host grants, not download-only or package-specific permissions.
No sample enables automatic shell approval or removes credential protection.
GitHub writes, cloud operations, private registries, Docker sockets, unattended
CI and organizational enforcement need separate design; do not mislabel one of
these samples as a ready-made solution for them. Read
[limitations.md](references/limitations.md) before proposing activation or exceptions.

## Prepare the selected sample

Run `plan --sample <ID>` with [scripts/harden.py](scripts/harden.py). Review the
selected sample, generated settings, output destination and plan ID.
A plan does not inspect effective settings or establish compatibility.
Export the accepted plan to a new private
candidate file outside the workspace. Existing authorization to create that
candidate is sufficient; ask only for missing authority or a material scope change.
The helper does not merge into any `settings.json` and never overwrites a file.

Preserve default protections. If an exception is necessary, explain its impact
and obtain authorization for the named scope. This initial helper has no opt-out
or arbitrary-settings switch; do not hand-edit its output and call it verified.
Treat a custom policy as separate compatibility work, with separate evidence.

## Verify, activate and report separately

`verify` checks candidate bytes against the generator. `ARTIFACT_MATCH` means
only that; runtime enforcement remains `NOT_VERIFIED`. Changed inputs, helper
or file bytes require a fresh plan and a new output path.

Only proceed to activation when the user has authorized it and the version,
effective sources and isolation checks in operations.md can be established.
Stop when a required key is unsupported, silently ignored, overridden, or unknown.
Do not install dependencies, upgrade Claude, change authentication, disable
existing hooks or retry outside the sandbox to make verification pass.

Use a new session with the reviewed `--settings` candidate only after that review.
The initial session is a validation session with synthetic data, not permission
to work on sensitive data. Do not launch it automatically. A shell `!` command
does not test Claude's sandboxed tool execution.

Report the candidate path, sample and selection reason, exact version, artifact
result, unresolved settings layers, and native tests actually run. Keep static checks, agent
evaluations and live enforcement results separate; see
[validation.md](evals/validation.md). Native Windows and WSL1 are outside scope.

## Recovery

Stop the candidate session and omit its `--settings` argument on the next launch
to return to the previous configuration. This restores the previous selection,
not a security guarantee. Keep previous candidate files for comparison; use a
new filename for each revision. Delete only an explicitly selected inactive
artifact when cleanup is requested. There is no automatic history purge or
modification of authentication, MCP, project configuration or managed policy.
