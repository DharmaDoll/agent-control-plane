# Network refusal diagnosis

Use the actual failure and `/sandbox` evidence. Do not infer a sandbox denial from
generic HTTP 403, DNS, TLS, authentication, timeouts or rate limits. Diagnosis is
offline: it never opens sockets, retries a command, changes authentication,
installs dependencies, logs raw errors, or edits settings.

From the project root, using a trusted installed helper:

```sh
python3 -I -B /trusted/skill/scripts/network.py diagnose \
  --reason policy --endpoint files.pythonhosted.org:443 --json
```

Use `policy` only when evidenced. Other reasons are managed, deny, proxy, command,
dns, tls, auth, rate and connect. An endpoint must be a validated host:port, never
a credential-bearing URL or command fragment. If a normal local error excerpt is
authorized, pass it on stdin without including tool command text or transcripts.
Missing/ambiguous host or port yields identify; it is not guessed into a grant.

| Result | Action |
| --- | --- |
| check / identify | Resolve evidence; no configuration changes |
| restore | Preview `switch.py set GROUP=on`; disclose every host restored |
| review / request | Prepare an unsent review request; prefer approved mirrors |
| session | Only after endpoint approval, generate one next-session proposal |

`session --endpoint HOST:PORT` prints a bounded candidate for one catalog endpoint.
`project --endpoint HOST:PORT` prints an additive fragment only when local policy
appears eligible. The generator stops on recognized denial/managed restrictions.
Unknown effective sources still block real activation. Use candidate.py with
purpose `network` to preserve a reviewed draft; do not replace existing arrays
or auto-launch Claude. Host grants allow sending data, not just downloading.

`hook-config` prints a PostToolUseFailure diagnostic proposal. Install only after
separate authority and the native gate; managed-only hook policy needs an admin.
The hook suppresses raw input, credential URL paths/queries and unregistered host
names. It does not parse tool commands or transcripts. WebFetch, WebSearch, MCP,
and pre-execution permission denials are separate channels; a shell-network rule
does not control them. Malformed diagnostic-hook input produces no diagnosis.

The catalog is in `assets/catalog.json`. Example corporate hosts are placeholders,
not usable production endpoints. Do not add endpoints automatically or disable
strict allowlisting to make a command work. Always include making no change as an
option. Full effective settings, organization delivery and actual proxy/firewall
behavior remain outside this static diagnosis.
