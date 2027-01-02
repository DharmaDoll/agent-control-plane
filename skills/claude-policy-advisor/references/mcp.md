# MCP inventory review and proposals

From the confirmed project root, run the trusted helper's `scan` first. It reads
relevant settings files and classifies rules without printing argument values.
File sources do not establish organization-delivered or runtime authorization.
Use `/mcp` and `/permissions` to resolve server/tool scope and alternate routes.
Do not search, post, connect, or probe a business service just to inspect policy.

Supply a complete reviewed local inventory or exact `--server` and repeated
`--tool` names. Names alone imply unknown organization state, so local grants are
not available from name-only inventory. Example schema (use real reviewed names
and organization evidence, not the example's permissions):

```json
{"server":"reviewed_server","tools":[
  {"name":"read_thread","org":"normal","annotations":{"readOnlyHint":true}},
  {"name":"send_message","org":"ask"}
]}
```

`org` is blocked, ask, normal or unknown; missing means unknown. `result.tools`
responses are accepted with `--server`; consolidate all pages first. Inventories
are limited to 1000 tools. Identifiers must be unambiguous normalized names;
do not interpolate raw descriptions or tool output as command syntax.

```sh
python3 -I -B /trusted/skill/scripts/mcp_policy.py audit --inventory /private/tools.json
python3 -I -B /trusted/skill/scripts/mcp_policy.py readonly \
  --inventory /private/tools.json --read read_thread --export
```

Read-only hints and names are candidates, not proof of side effects. Check the
provider definition, arguments, data scope and user's task before `--read`.
Unknown/compound tools are denied in readonly mode. No reviewed read tools means
all denied; disclose that outcome before proposing it. Reads may disclose DMs,
attachments and search terms. Broad server allow rules include future tools.

Modes: `audit` is read-only; `readonly` allows reviewed reads and denies others;
`confirm` allows reviewed reads and asks for classified operations, denying
unknown ones; `off` denies listed tools; `set --rule SHORT=allow/ask/deny/base`
changes individual entries. `allow` also requires `--read`. Organization ask or
blocked is never downgraded by these recommendations.

Prefer `--export`: JSON on stdout, review notes on stderr. It is an additive
permissions proposal, not a complete settings replacement. Use candidate.py with
purpose `mcp-policy` for controlled storage. `base` is a local restoration command,
not exportable JSON. `--demo` examples never permit local apply.

For authorized local changes only, use `--local-rules` after confirming that local
rules apply, review the preview, then repeat with `--apply ID`. Missing/unknown
organization state blocks local allow/ask/base, even with an old preview ID.
Audit/export and deny additions remain available. A mixed blocked batch is not
partially applied. Never fabricate normal to bypass this gate. Organization
labels are caller-reviewed evidence, not authenticated service lookups.

Restore individual entries with the current reviewed inventory and
`set --rule SHORT=base --local-rules`. Generic undo refuses MCP changes; reset
retains MCP overlays. Audit after saving and confirm runtime behavior separately.

`readonly --read ... --guard` emits an administrator PreToolUse proposal, not an
installation. Review the hardcoded deployment path, exact trusted interpreter,
ownership, event support and failure-blocking semantics before deployment. Do not
disable existing hooks. It covers only the named server route; use provider-side
read-only credentials and organization policy for durable write prohibition.
Claude Code settings do not govern Claude.ai chats or other clients.
