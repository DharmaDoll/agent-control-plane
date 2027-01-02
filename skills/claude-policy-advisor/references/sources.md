# Provenance and compatibility evidence

The initial source was the user-supplied `claude-policy-advisor-v5.zip`, SHA-256
`b3ea2c8a1900b783bebdc303b793970386b33c955ac3a152c266d15047da607f`.
On 2027-01-02 the user explicitly confirmed permission to redistribute and modify
it. This records authorization; it does not invent an upstream license identifier
or independently certify authorship. The repository's review archive preserves
the original and the first remediation. It is not a runtime dependency.

This formal skill preserves the remediated target checks, inventory overflow
handling and MCP policy gates, moves helpers/assets/tests into conventional
subdirectories, and supplies English instructions/references. Existing Japanese
diagnostic messages and Japanese-input detection remain for compatibility; code
comments and new interfaces are English. README is Japanese.

From this repository's `claude-code-hardening` design, the skill adopts capability-
based selection, separation of candidate creation from activation, an exact-byte
artifact result distinct from native enforcement, explicit configuration-source
review, synthetic native checks, and bounded recovery. It does not copy the
baseline generator or import another skill at runtime.

Official references consulted on 2027-01-02:

- [Claude Code settings](https://code.claude.com/docs/en/settings-reference):
  setting scopes and skill visibility controls.
- [Hooks reference](https://code.claude.com/docs/en/hooks): event contracts,
  exec-form arguments, and failure-blocking behavior/version requirements.
- [Skills reference](https://code.claude.com/docs/en/skills): loading, invocation,
  and product-specific frontmatter behavior.

Documentation availability is not native-version certification. Check the exact
installed version and effective settings before activation. These references are
not authority to fetch or execute candidate code, install hooks, or modify policy.
