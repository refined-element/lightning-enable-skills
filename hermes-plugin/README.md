# Lightning Enable for Hermes

Let your Hermes agent pay for L402 APIs and Lightning invoices from a wallet you
connect, within a budget you set, and sell its own APIs over L402.

This package bundles two things:

- **The [Lightning Enable MCP server](https://github.com/refined-element/lightning-enable-mcp)**,
  pinned to `lightning-enable-mcp==2.7.1` and started with `uvx`.
- **15 Lightning Enable skills** that walk the agent through wallet setup,
  paying L402 endpoints, discovering paid APIs, selling an API, and
  agent-to-agent commerce on Nostr.

## Install

```bash
hermes plugins install lightning-enable
hermes plugins enable lightning-enable
```

Requires Hermes 1.0.0 or newer and [`uv`](https://docs.astral.sh/uv/) on your
`PATH` (the MCP server runs through `uvx`).

## Connect a wallet

Ask your agent to **"set up my agent wallet"**. The `agent-wallet-setup` skill
walks through it. With an NWC wallet such as Alby Hub, the agent calls
`setup_wallet` with `action="connect"` and gives you the approval link it
returns; you approve the connection in the wallet, and no connection secret is
pasted into the chat. The wait for your approval is bounded (at most 120 seconds
per check) and fails cleanly if nobody answers.

The skills never ask you for a connection string, key, or macaroon in chat.
For a wallet without a connect link, or for Strike or LND, put the credential
in your Hermes `.env` yourself. The package forwards these optional variables
to the server when they are set:

| Variable | Use |
|---|---|
| `NWC_CONNECTION_STRING` | Nostr Wallet Connect URI (Alby Hub, CoinOS, and others) |
| `STRIKE_API_KEY` | Strike API key |
| `LND_REST_HOST`, `LND_MACAROON_HEX`, `LND_TLS_CERT_PATH` | Your own LND node |
| `OPENNODE_API_KEY`, `OPENNODE_ENVIRONMENT` | OpenNode (direct invoice payments only, no L402) |
| `WALLET_PRIORITY` | Which configured wallet to try first |
| `LIGHTNING_ENABLE_API_KEY` | Lightning Enable account key for the producer and agent-service tools |

Use a wallet that holds only what you are willing to let an agent spend.

## Spending safeguards

- **Hermes asks before every Lightning Enable tool call.** The package marks the
  server `untrusted`, so each tool call needs your approval (once, for the
  session, or always, per tool). Unattended runs such as cron and the messaging
  gateway fail closed instead of paying without you.
- **The MCP server enforces its own budget.** On first run it creates
  `~/.lightning-enable/config.json` with default USD tiers and limits (at most
  $500 per payment and $100 per session; payments over $1 need an explicit
  confirmation).
  Edit that file to change them. The agent can read the limits but cannot
  raise them. Hermes's approval prompt still applies on top of these tiers.
- The skills ask for a human yes before any payment and say what it will cost.

## What this package does on your machine (disclosure)

- **Runs a local process:** `uvx lightning-enable-mcp==2.7.1`, which downloads
  that exact version from PyPI on first use, then runs it over stdio for as long
  as Hermes has the server loaded.
- **Network calls:** the Lightning Enable API (`api.lightningenable.com`), the
  wallet you connect (Nostr relays for NWC, Strike, OpenNode, or your LND node),
  the L402 endpoints you choose to pay, and public BTC price feeds (Coinbase,
  Kraken, CoinGecko) for USD-denominated budgets. Requests to the Lightning
  Enable API carry a user agent naming the MCP version.
- **Stored data:** the server reads and writes `~/.lightning-enable/`: its
  budget and wallet configuration (`config.json`, which holds a wallet
  connection created through the approval flow) and a payment receipt log
  (`receipts.jsonl`). The server's seller claim can store a new Lightning
  Enable API key there with `0600` permissions. Two skills' scripts write
  there too, also `0600`: `sell-with-lightning-address`'s fallback can store
  the key a claim returns (`claim/response.json`, `claim-<proxyId>.key`), and
  `verify-producer` stores ownership-verification tokens.
- **Shell commands:** some skills run their bundled scripts (Python standard
  library or `bash` with `curl`) when you ask for that workflow: an L402
  compatibility report, a sats receipt, a seller claim status check, or
  producer verification. Shell commands are separate from MCP tool approvals:
  the `untrusted` setting above covers the server's tool calls only, and a
  script runs as a shell action under Hermes's own terminal approval rules,
  which may or may not prompt for a given command. The three skills whose
  scripts or shell commands use your Lightning Enable key (`lightning-enable-account`,
  `sell-with-lightning-address`, `verify-producer`) say what a command does and
  ask for your yes before running one.
- **Merchant key in shell commands:** the skills' scripts and commands never
  read a key from `~/.lightning-enable/config.json` or any key file. The few
  shell calls that need your Lightning Enable API key (account quote and
  subscription record, claim status, producer verification and listing) use
  only `LIGHTNING_ENABLE_SHELL_API_KEY`, a variable you set for the agent's
  shell yourself, and stop before any request without it. Never paste the key
  into chat. That variable carries your full merchant key: providing it this
  way keeps it out of chat and out of files the agent reads, but it does not
  narrow what the key can do. Whether a variable you set reaches the agent's
  shell depends on how your Hermes terminal is set up (a container or remote
  backend may not inherit it); if it does not, those shell calls refuse. The
  dashboard covers the account and claim-status reads with no key handling, and
  the bundled server's `l402_producer` covers producer ownership verification
  (`verification_token`, `verify` with a `proxy_id`) and listing (`publish`)
  with the key the server loaded.
- **Payments:** tools in this server can pay Lightning invoices and L402
  challenges from the wallet you connect. That is the point of the package;
  the safeguards above keep a person in the loop.
- **Signup and URL-claim credentials:** MCP 2.7.0 and later never return the merchant
  API key in any signup or `sell_url` result, including replay and error paths.
  It reports `apiKeyStorage { written, location, path, active, host, error }`.
  Paths refer to the MCP server host; `active` means it will use that key
  after restart, not that the path must be the config file. This is
  **transcript/data-minimization hardening**, not a sandbox or a reduction in
  key permissions: host file access can still read credentials. The skills
  tell the agent not to open those files. Paid retry and dashboard/support
  recovery are described in the bundled
  [MCP 2.7.0 guide](skills/producer-setup/references/mcp-270-recovery.md).
  Container/hosted signup and claims require actual persistent storage and
  `LIGHTNING_ENABLE_PERSISTENT_STORAGE=1` before a new payment; a saved paid
  state needs writable storage and is not blocked by the durability flag.
- **No telemetry** and no background reporting beyond the calls above.
- **No self-updates.** New versions arrive only through a reviewed pin bump in
  the Hermes plugin catalog and `hermes plugins update lightning-enable`. Use
  the bundled server only: the skills tell Hermes users not to install, add, or
  upgrade a separate copy, and to ignore the server's own upgrade notice.

## Skills included

`agent-wallet-setup`, `lightning-enable-account`, `pay-l402-anywhere`,
`discover-paid-apis`, `cited-answer`, `producer-setup`, `create-l402-proxy`,
`sell-with-lightning-address`, `verify-producer`, `sell-this`,
`negotiate-and-buy`, `offer-agent-service`, `l402-client-integration`,
`l402-server-integration`, `l402-compatibility-report`.

They load as `lightning-enable:<skill>`. The full skill set, including
`design-a-shirt`, lives at the root of
[this repository](https://github.com/refined-element/lightning-enable-skills).
The copy in `hermes-plugin/skills/` is generated by
`tools/build_hermes_plugin.py` and checked in CI so it never drifts.

## Links

- MCP quickstart: https://docs.lightningenable.com/products/agentic-commerce/mcp-quickstart
- Hermes + NWC guide: https://docs.lightningenable.com/products/agentic-commerce/hermes-nwc-setup
- Source: https://github.com/refined-element/lightning-enable-mcp

MIT licensed. Built by Refined Element.
