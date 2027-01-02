# Choose the narrowest workflow

| Task | Recommended workflow | Additional authority |
| --- | --- | --- |
| Inspect an unpacked third-party skill | `skill.py scan` | Read candidate files, never execute them |
| Review installed skill inventory | `list`, bounded `audit` | Read known roots; no installation or approval implied |
| Diagnose a failed public package download | `network.py diagnose` | No retry, network request or allowlist change |
| Review service tool permissions | `mcp_policy.py audit` | Reviewed complete inventory; no service calls |
| Preserve an MCP/network/hook proposal | Producer output, `candidate.py plan/export/verify` | Create named inactive draft/candidate files |
| Add/remove a local restriction | Operation-specific preview/apply | Explicit target and scope, effective-source and version review |
| Prepare a new coding sandbox baseline | Separate `claude-code-hardening` workflow | Not performed by this skill |
| Enforce a company policy | Separate administrative design | Personal settings and records are insufficient |

For a baseline, the separate hardening skill selects `code-review` when source
can be read without commands, `local-development` when commands/tests are needed
and dependencies exist, or an npm/PyPI sample when public retrieval is necessary.
Do not run this advisor's Python scanner under a promise of command-free source
review. Do not request network access merely because a package manifest exists.

For network diagnosis use the actual refusal evidence. Unknown endpoints or
organization controls result in a request for review, not automatic expansion of
policy. For MCP, verify definitions, arguments, side effects and data scope before
using `--read`. Tool names and read-only annotations are not authorization.

Prefer candidate output when effects are uncertain. Describe the proposed added
capability and inherited restrictions before exporting. A settings fragment does
not remove inherited lists. Exported hooks contain executable commands; their
integrity is not a guarantee that installing them is safe.

The bundled organizational profiles remain explicit reference material. Do not
select matsu/take/ume as a personal baseline or replace task-based selection with
a claim about confidentiality. No tier authorizes sending prohibited data.
