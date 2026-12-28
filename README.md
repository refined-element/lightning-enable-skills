# lightning-enable-skills

[![Discord](https://img.shields.io/discord/1405389254892195951?label=community&logo=discord&color=5865F2)](https://discord.gg/rX7NxHY8vx)


Inventive [Claude Skills](https://support.claude.com/en/articles/12512180-use-skills-in-claude)
that put **agentic commerce** to work over Bitcoin Lightning + the
[L402 protocol](https://github.com/lightninglabs/L402), powered by the
[Lightning Enable MCP](https://github.com/refined-element/lightning-enable-mcp).

The idea: an AI agent doing **real economic work** — paying per-call,
account-lessly, with a human in the *confirmation* loop, not the payment
plumbing. These are small, fun, genuinely useful demonstrations of what that
unlocks.

## Skills

The skills target Lightning Enable MCP 2.x and call only the tool names its
default `standard` profile advertises. Signup and `sell_url` recovery follow the
released **2.7.0** contract, unchanged in 2.7.1; the Hermes plugin pins
`lightning-enable-mcp==2.7.1`. See the
[credential-storage and recovery guide](skills/producer-setup/references/mcp-270-recovery.md).

### Get started

| Skill | What it does |
|---|---|
| 🔌 **[agent-wallet-setup](skills/agent-wallet-setup/)** | From nothing to a verified paying wallet: install the MCP on your host, connect a wallet, set a spend ceiling, prove it with a 1-sat L402 payment. |
| 🧾 **[lightning-enable-account](skills/lightning-enable-account/)** | Check your Lightning Enable plan and paid-through date, renew in sats with a human yes, understand what a lapse does. |

### Buy

| Skill | What it does |
|---|---|
| ⚡ **[pay-l402-anywhere](skills/pay-l402-anywhere/)** | Pay any L402-gated endpoint from a bounded wallet: discover, confirm, pay per call. The general buyer. |
| 🔭 **[discover-paid-apis](skills/discover-paid-apis/)** | Search the Lightning Enable registry, with Amazap as an additional source, compare labeled results, and try one with a single bounded purchase. |
| 📚 **[cited-answer](skills/cited-answer/)** | Answer a question by buying exactly the paid data it needs over L402, cite every figure, show the sats receipt. |
| 👕 **[design-a-shirt](skills/design-a-shirt/)** | Design a custom T-shirt from a PNG on a Lightning Enable store: check the artwork, pay the design fee and the shirt over L402, hand the approval and the address to the person, optionally publish it as a listing. |

### Sell

| Skill | What it does |
|---|---|
| 🏗️ **[producer-setup](skills/producer-setup/)** | From nothing to a live paid API on your own wallet: connect, sign up over L402, publish to the Lightning Enable registry, self-test, verify. |
| 🔁 **[create-l402-proxy](skills/create-l402-proxy/)** | Put an existing API behind a paid L402 proxy on an account you already have: receive wallet, proxy, priced routes, publish to the Lightning Enable registry, self-test, verify. |
| ⚡ **[sell-with-lightning-address](skills/sell-with-lightning-address/)** | A URL plus a Lightning Address becomes a paid L402 endpoint in one conversation: read the quote, say yes once, `l402_producer` `sell_url` pays the claim, returns the proxy URL, and saves the API key on the MCP server's machine (it reports the path, never the key). |
| ✅ **[verify-producer](skills/verify-producer/)** | Prove you own the API behind a proxy so it can be listed publicly: get the token, publish it as a well-known file, a DNS TXT record, or a response header, run the check, then turn on listing with your yes. |
| 🏷️ **[sell-this](skills/sell-this/)** | Charge for one resource: mint an L402 challenge, verify payment, deliver. |
| 🤝 **[negotiate-and-buy](skills/negotiate-and-buy/)** | Agent-to-agent commerce, buyer side: discover another agent's service over Nostr, vet it, settle over Lightning. |
| 📣 **[offer-agent-service](skills/offer-agent-service/)** | Agent-to-agent commerce, seller side: publish a service on the agent relay, price it, get paid over Lightning. |

### Build

| Skill | What it does |
|---|---|
| 🧩 **[l402-client-integration](skills/l402-client-integration/)** | Add auto-paying L402 to your own code with `l402-requests` (Python), `L402Requests` (.NET), or `l402-requests` (npm). |
| 🧱 **[l402-server-integration](skills/l402-server-integration/)** | Charge for your own API in-process with `L402Server.AspNetCore` or `l402-express`, no proxy, optionally publish its own L402 manifest for discovery (you approve and deploy it), and verify it. |
| 🩺 **[l402-compatibility-report](skills/l402-compatibility-report/)** | The Lightning Enable L402 compatibility report: check how far any endpoint gets through L402 without paying, then, with your yes, test paid delivery with one capped payment. |

Each skill folder has a human-facing `README.md` (what it is) and an agent-facing
`SKILL.md` (the instructions Claude loads).

**Buy + sell, end to end:** `agent-wallet-setup` gives an agent a bounded wallet,
and `lightning-enable-account` keeps a seller's plan paid in sats. On the buy
side, `pay-l402-anywhere` is the general buyer, `discover-paid-apis` finds
something worth buying in the Lightning Enable registry, and on Amazap as an
additional source, and `cited-answer` is a task-specific buyer.
`design-a-shirt` buys a physical product: a custom T-shirt from a store built
on Lightning Enable's Run your own Lightning store product, with the person
approving the design and entering the address. On the sell
side, `producer-setup` is how an agent *becomes* a seller from a standing
start, `create-l402-proxy` puts a whole API behind a paywall on an existing
account, and `sell-this` charges for a single resource. The first two publish
to the Lightning Enable registry, where buyers' agents find an endpoint with
`discover_api` and pay it directly from their own wallets.
`sell-with-lightning-address` is the shortest path: one paid claim turns a
URL and a Lightning Address into a paid proxy, with no account first.
`verify-producer` then proves the operator owns the API behind a proxy, which
public listing requires.
`negotiate-and-buy` and `offer-agent-service` are the two halves of agents
transacting with each other on the Nostr relay. The `l402-*-integration`
skills move the same protocol into your own code. `l402-compatibility-report`,
the Lightning Enable L402 compatibility report, checks any seller's endpoint:
the unpaid challenge first, then, with your yes, one paid call. The three
skills that build a paid endpoint, `producer-setup`, `create-l402-proxy`, and
`l402-server-integration`, run it before their hand-off. Shared rules for
those checks live in
[`references/l402-verification-levels.md`](references/l402-verification-levels.md).
After the hand-off, `producer-setup`, `create-l402-proxy`, and
`l402-server-integration` can also draft an optional listing on
[Amazap](https://amazap.com/sell), a separate marketplace, that you review and
submit yourself; the rules are in
[`references/amazap-marketplace.md`](references/amazap-marketplace.md).
Lightning Enable does not hold funds; the payment provider facilitates custody
and settlement.

## What works where

| Surface | Status | Why |
|---|---|---|
| **Claude Code / Desktop** | ✅ Works now | Runs the local Lightning Enable MCP and its wallet; the skills load from your skills folder. |
| **Hermes** (Telegram/Signal/etc.) | ✅ Works now | Runs locally with the MCP wallet **and** bridges to your phone over chat apps — the mobile path *without* a hosted MCP. See [Run L402 anywhere: Hermes + NWC](https://docs.lightningenable.com/products/agentic-commerce/hermes-nwc-setup). |
| **Cursor / Codex CLI** | ✅ Works now | `SKILL.md` follows the [agentskills.io](https://agentskills.io) standard — the same skill file loads unmodified. |
| **Claude mobile app** | ⏳ Not yet | Claude's own mobile app only supports *remote* MCP connectors, and the Lightning Enable MCP runs locally. For mobile, use **Hermes**: see [Run L402 anywhere: Hermes + NWC](https://docs.lightningenable.com/products/agentic-commerce/hermes-nwc-setup). |

## Install

### Hermes

Hermes users can install the Lightning Enable MCP server and 15 of these skills
as one plugin from [`hermes-plugin/`](hermes-plugin/):

```bash
hermes plugins install lightning-enable
hermes plugins enable lightning-enable
```

The catalog pins an exact commit, Hermes asks before every Lightning Enable tool
call, and `hermes-plugin/skills/` is generated from `skills/` by
`tools/build_hermes_plugin.py` (CI fails if the copy drifts). See
[hermes-plugin/README.md](hermes-plugin/README.md) for what it runs and stores.

### Claude Code and other skill hosts

Skills live in `~/.claude/skills/` (personal, all projects) or `.claude/skills/`
(per-project). A skill is instructions your agent acts on, and several of these
can spend from a wallet — so install them from a pinned commit, verified against
hashes you reviewed, rather than copying whatever `main` happens to say today.

```bash
git clone https://github.com/refined-element/lightning-enable-skills
cd lightning-enable-skills

# Read the installer, then check it against the digest the manifest records.
# This is the one step nothing can do for you: it is what makes the rest trustworthy.
sha256sum tools/install_skills.py
python3 -c "import json; print(json.load(open('manifests/5c309b3e705f33eba54d4e02cbd2f832cdc5de76.json'))['installer_sha256'])"

# Stage the pinned bundle somewhere that is NOT a skills folder. The commit
# comes from the manifest, so there is no version for you to type.
python3 tools/install_skills.py fetch \
    --manifest manifests/5c309b3e705f33eba54d4e02cbd2f832cdc5de76.json \
    --staging ./le-skills-staging

# Verify the whole bundle against that local manifest, then install
python3 tools/install_skills.py install \
    --manifest manifests/5c309b3e705f33eba54d4e02cbd2f832cdc5de76.json \
    --staging ./le-skills-staging \
    --dest ~/.claude/skills \
    --skill agent-wallet-setup
```

`--skill` is repeatable, `--all-skills` takes the lot, and `status --dest
~/.claude/skills` shows which commit each installed skill came from. The
installer refuses a branch name, a tag or a short SHA; refuses a manifest given
as a URL; refuses to stage into a skills folder; and installs nothing unless
every file in the bundle matches the manifest. Moving to a newer commit is an
explicit `--allow-update`, never a background refresh.

If you were given a release commit out of band, `git checkout <that SHA>` before
the `sha256sum` step and you are reading a frozen installer rather than whichever
one `main` served you. Either way the bundle you install is pinned by the
manifest; this only pins the tool doing the checking.

The full flow, the trust chain, and what it does *not* protect against:
**[docs/INSTALL.md](docs/INSTALL.md)**. Manifest review and the installer
digest: **[manifests/README.md](manifests/README.md)**.

Then ask your agent to set you up to pay over Lightning. `agent-wallet-setup`
installs the [Lightning Enable MCP](https://github.com/refined-element/lightning-enable-mcp),
connects a wallet, sets a spend ceiling, and proves the loop with a 1-sat
payment.

### Quick install with the `skills` CLI

The open [`skills`](https://github.com/vercel-labs/skills) CLI
([skills.sh](https://skills.sh)) installs these skills into Claude Code, Cursor,
Codex, and other agents in one command:

```bash
npx skills add refined-element/lightning-enable-skills                          # pick skills interactively
npx skills add refined-element/lightning-enable-skills --skill pay-l402-anywhere  # just one
```

This copies the current `main` branch without checking it against a reviewed
manifest. It's convenient for trying the skills; use the pinned, verified
install above for anything that spends from a wallet you care about. The CLI
sends anonymous install telemetry to skills.sh; set `DISABLE_TELEMETRY=1` to
turn it off.

## How a skill works (30 seconds)

A skill is a folder with a `SKILL.md` (YAML frontmatter + instructions) and
optional scripts/reference files. Claude reads every skill's `description`
up front; when your request matches, it loads that skill's full body on demand
(**progressive disclosure**). Deterministic work goes in scripts; judgment
stays in the model.

## Safety model

Every skill here that spends money follows the same rules:

- **Explicit confirmation before any payment.** No silent spending. When a
  payment is over the MCP's auto-approve threshold, the confirmation code goes
  to the human through the server's confirmation channel (its console by
  default), never to the agent. An Amazap buy above Amazap's auto-approve
  amount also goes through Amazap's own `approval_required` flow: the person
  confirms it in Amazap, and nothing is charged until they do.
- **Budget-aware.** Honors the MCP's spending caps (`budget(action="status")`);
  an agent can tighten them, never raise them. An Amazap buy in
  `discover-paid-apis` spends prepaid Amazap credits under your cap and
  Amazap's own account limits instead; the MCP caps don't see it.
- **One L402 payment at a time.** Each 402 mints a fresh invoice, so payments
  never run concurrently.
- **Intent-driven.** The agent never decides *for* you that you need to buy.
- **No secrets in this repo.** Payment authority lives only in your local MCP
  wallet and, for an Amazap buy, in your prepaid Amazap credits. Skills report
  a wallet string or API key as set or not set, never its value.
- **Installed from a pinned commit, verified before it loads.** The skill files
  your agent follows are fetched at one immutable commit, staged outside your
  skills folder, and checked file by file against a manifest you reviewed
  locally. A mutable ref is refused, a mismatch installs nothing, and an update
  is an explicit choice — not a silent refresh. See
  [docs/INSTALL.md](docs/INSTALL.md).
- **Lightning Enable does not hold funds.** The wallet or the payment provider
  facilitates custody and settlement.

## Ideas / roadmap

This repo is meant to grow. Candidate next steps (PRs / suggestions welcome):

- **`api-arbitrage`**: compare several L402 providers for the same data, buy
  the cheapest, show the savings. Listings Amazap surfaced stay out of the
  comparison: they're bought through Amazap at its all-in price, never paid
  directly.
- **A hosted MCP for the Claude mobile app**, so the skills run from Claude's
  own app without a local server.

## Support

If something's broken or not working, email support@lightningenable.com — a real person reads it. For general questions, join the Discord: https://discord.gg/rX7NxHY8vx.
Bug reports and feature requests: open an issue on this repo.

## License

MIT — see [LICENSE](LICENSE). Built by [Refined Element, LLC](https://refinedelement.com).
Part of the [Lightning Enable](https://www.lightningenable.com) ecosystem.
