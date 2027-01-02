# Candidate lifecycle, local changes, and activation

Resolve every helper from the trusted installed skill root. CLI examples below
assume that directory for candidate operations. Diagnostics that inspect project
settings run from the confirmed project root using the helper's absolute path.
Use Python 3.10+ on POSIX. Native Windows and WSL1 are outside scope.

## Produce and preserve a draft

Inspect first, then use the appropriate producer: MCP `--export`, network
`session`/`project`, or a hook `hook-config`. These print a JSON proposal; they do
not activate it. Save only that JSON to a new operator-selected private draft file
with no-clobber behavior. Never redirect into an active settings filename or use
an existing file as scratch storage. For example, with reviewed absolute paths:

```sh
(set -C; umask 077; python3 -I -B /trusted/skill/scripts/mcp_policy.py readonly \
  --inventory /private/tools.json --read read_thread --export > /private/draft-v1.json)
```

Run the producer from the project root. On command failure, stop and treat the
draft as incomplete; do not export or activate it. The helper below accepts JSON
objects only, with top-level keys limited by purpose. It does not validate the
full Claude schema, tool definitions, effective policy, or hook executables.
Do not copy actual secret-bearing settings into a proposal.

## Plan, export, verify

Use normalized absolute paths without symlink components. Output must be a new
`.json` file outside the workspace, configuration/skill/credential directories,
and active settings filenames. Its existing parent must be owned by the current
user with no group/other access (normally 0700). No directory is auto-created.
Source and output must differ. Do not change the OS home to bypass a conflict.

```sh
python3 -I -B scripts/candidate.py plan \
  --purpose mcp-policy --workspace /home/user/project \
  --source /home/user/private/draft-v1.json \
  --output /home/user/private/mcp-v1.json --claude-version VERSION
```

Review the draft content, intended effect, path and returned plan ID. `plan` is
read-only and does not print draft values. Use exactly the same options for:

```sh
python3 -I -B scripts/candidate.py export \
  --purpose mcp-policy --workspace /home/user/project \
  --source /home/user/private/draft-v1.json \
  --output /home/user/private/mcp-v1.json --claude-version VERSION --plan-id PLAN_ID

python3 -I -B scripts/candidate.py verify \
  --purpose mcp-policy --workspace /home/user/project \
  --source /home/user/private/draft-v1.json \
  --output /home/user/private/mcp-v1.json --claude-version VERSION --plan-id PLAN_ID
```

Other purposes are `network` and `hook-config`. Export canonicalizes the JSON and
creates a private 0600 file exclusively. Verify requires the original plan ID and
draft; it checks exact bytes and private ownership/permissions. Input bytes,
helper code, version label, target paths and directory identities bind the plan.
Changing them requires a new plan. Do not overwrite artifacts. A write failure
can leave a partial output; preserve it for inspection and use a new filename.

The version is an operator-supplied label, not executable discovery. Unknown is
allowed for offline preparation only. `ARTIFACT_MATCH`, `EXPORTED` and `PLANNED`
always retain `runtime=NOT_VERIFIED` and `policy=REVIEW_REQUIRED`. Verification
compares a supplied draft, not a regenerated live policy: rerun diagnosis when
settings or inventory change. Never install a hook because its hash matches.

## Native activation gate

No exact Claude version has been certified. Before activation for real work:

1. Confirm the trusted executable/version, platform, actual home/config location,
   and managed/user/project/local/CLI sources; mark inaccessible sources unknown.
2. Review inherited permission and domain lists, extra directories, exclusions,
   environment overrides, proxies, sockets, hooks, plugins and MCP. Empty arrays
   do not reset inherited grants. Resolve any component that can override checks.
3. Confirm support and scope of every relevant setting and hook event on that
   version. Rejected, ignored, unknown or overridden keys stop activation. Check
   `/status`, `/permissions`, `/sandbox`, `/mcp` and `/skills` as applicable.
4. Classify the artifact: a CLI settings candidate, an additive fragment, a hook
   installation proposal, or an administrator proposal. Do not deploy managed-only
   controls through an ordinary CLI file or overwrite complete settings with a
   fragment. Review merge semantics and the destination separately.
5. If authorized, have the operator start a fresh isolated validation session
   with the reviewed candidate. Do not launch nested Claude, resume an unreviewed
   session, disable hooks, change authentication, or retry unsandboxed.
6. Exercise the actual Claude tool path with synthetic data. For applicable rules,
   confirm an ordinary permitted read, a denied synthetic credential-path read,
   denied out-of-scope write, approved human-confirmed edit, and denied unapproved
   tool/domain. Network/model use needs its own authority. Do not use real secrets,
   production writes, or a shell `!` command as proof of tool-path enforcement.

Record exact version, sources, artifact digest, expected/observed outcomes and
NOT_RUN checks. Any denied operation succeeding stops real use. An inspected
schema or passing Python test does not satisfy this gate.

## Bounded local settings workflow

Existing preview/apply helpers modify only `.claude/settings.local.json` from the
intended Git worktree root. They require `/usr/bin/git`, an untracked destination,
safe ownership/type/permissions, and matching journal and preview state. Git
lookup and target identity are rechecked; non-Git projects can still diagnose and
export proposals but cannot use local mutation. Do not initialize Git, change
tracking, substitute a home, or weaken permissions in response to failure.

For example, preview `switch.py set pypi=off`, review all affected host/port pairs,
then repeat the exact arguments with `--apply PREVIEW_ID` when authorized. Tool
changes additionally require `--local-rules` after confirming local rule efficacy.
Read-only status is `switch.py status`; it reports owned overlays, not full policy.

`on` restores this advisor's own overlay and does not add a new permission.
`only npm pypi` affects registered groups only, not every network route. Supported
fixed tool keys are search/fetch/curl/wget/commit/push/pr/edit/tests; tests refers
only to fixed npm test/lint patterns. Neither helper is an operation firewall.

## Recovery and cleanup

For domain/fixed-tool changes, preview/apply `undo` for one journal step or `reset`
for owned overlays. `reset` retains MCP and skill entries. For MCP, use reviewed
inventory and `set --rule <tool>=base`; generic undo refuses MCP changes. For
skills use dedicated enable/manual/disable operations after the required review.

External edits, catalog changes, and journal mismatch stop automatic recovery.
Preserve the journal; inspect recorded ownership before any manual recovery. Do
not delete it to turn existing settings into a new baseline. Journals are not
full settings backups, and `reset` need not remove an originally absent file.

For a candidate session, stop it and omit that candidate on next startup. This
returns to the previous selection, not a verified secure state. Remove only an
explicitly selected inactive draft/candidate if cleanup is requested. Keep prior
revisions for comparison; no automatic session/history cleanup is performed.
