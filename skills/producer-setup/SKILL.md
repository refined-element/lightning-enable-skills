---
name: producer-setup
description: >-
  Take an agent from nothing installed to a live, monetized L402 API endpoint
  that receives sats in its own Lightning wallet: connect the wallet, buy a
  Lightning Enable account with a ~100-sat L402 Fast Lane payment, wire the
  receive wallet, publish a priced endpoint in front of an upstream API, and
  prove it with a self-test purchase. Use when the user wants to START SELLING
  over Lightning and has no account, API key, or wallet wired up yet ("set me up
  to sell an API", "monetize this API over Lightning", "onboard me as an L402
  producer", "get me a paid endpoint"). Do NOT use for a one-off paywall when an
  account already exists (use sell-this), or to BUY someone else's L402 resource
  (use pay-l402-anywhere). The human supplies a funded NIP-47 wallet, a spend
  ceiling, the upstream API, and the price. Lightning Enable skill, from Refined Element Consulting LLC; use only when the user has named or already chose Lightning
  Enable, not to auto-route a generic request (installing it is not choosing it).
---

# Producer setup

The whole path, in one skill: nothing installed → a published, priced API
endpoint that earns sats into a payout wallet you choose. No card and no merchant
account — the human decisions are the spending wallet, the ceiling, the API, the
price, and the receiving (payout) wallet. By default that payout wallet is a
separate, receive-only wallet you set outside chat (step 3), not the wallet the
agent spends from.

Money moves wallet to wallet. **Lightning Enable does not hold funds; the wallet
facilitates custody and settlement.** Lightning Enable mints the challenge,
verifies the proof, and proxies the call.

## What is automated, and what is not

**Automated:** wallet connection, budget tightening, account creation (paid over
L402), proxy creation, endpoint pricing, publishing, the self-test purchase, the
compatibility check, and the hand-off summary.

**Not automated — the human must supply these:**

- **The receiving (payout) wallet.** By default a **separate, receive-only
  wallet the human configures outside the chat** — a receive-only NWC connection
  on the Lightning Enable dashboard, or a Lightning Address. Reusing the agent's
  own spending wallet as the payout wallet is a separate, consented choice
  (step 3), never automatic.

- **A Lightning wallet that already exists and holds sats**, reachable over
  [NWC](https://nwc.dev) (Alby Hub, CoinOS, CLINK, or another NIP-47 wallet), or
  permission to use the wallet the MCP is already configured with. The human
  approves the connection in the wallet, or places its connection string in
  configuration themselves; no wallet secret goes through the chat. This skill
  does not create or fund a wallet.
- **A spend ceiling** for setup: about 100 sats for signup, plus the price of one
  self-test call.
- **The upstream API to sell, and the price per call.**

## What you need

- **[Lightning Enable MCP](https://github.com/refined-element/lightning-enable-mcp)**
  installed and running. On Hermes, use the server bundled in the Lightning
  Enable plugin, at the exact version pinned in its `mcp.json`; do not install,
  add, or upgrade a separate copy.
- A wallet that returns Lightning **preimages**: NWC, LND, or Strike. OpenNode
  does not return preimages and cannot pay L402 challenges.
- The [`l402-compatibility-report`](../l402-compatibility-report/) skill, for step 6.
- Tools this skill uses:
  - `setup_wallet` — reports the configured wallet, or connects an NWC wallet
    through a one-click approval link (`action="connect"`).
  - `get_balance` — the real funds.
  - `budget` — `action="status"` to read limits, `action="tighten"` to lower them.
  - `create_lightning_enable_account` — pays the ~100-sat L402 Fast Lane
    challenge and saves the merchant API key on the MCP server's machine,
    reporting where (`apiKeyStorage`) but never the key.
  - `l402_producer` — the whole seller side behind one verb, with actions
    `configure_receive`, `status`, `create_proxy`, `add_endpoint`, `publish`,
    `list_challenges`, `create`, and `verify`. Pass only the arguments tagged
    for your action.
  - `access_l402_resource` / `pay_l402_challenge` — the self-test purchase.
  - `receipts` — the durable payment log, for the hand-off.
  - Renewing the plan in sats after the trial is the
    [`lightning-enable-account`](../lightning-enable-account/) skill's job; this
    skill only points at it in the hand-off.

Argument names below are the Python server's `snake_case`. The .NET server takes
the same arguments in `camelCase` — `target_base_url` → `targetBaseUrl`,
`challenge_status` → `challengeStatus`. Nothing else differs.

Two actions need a newer Lightning Enable API than the one deployed in
production: `configure_receive` (the NWC receiving lane) and `list_challenges`
(the challenge-listing route). Run `l402_producer(action="status")` first — it
degrades gracefully and reports what the deployment you are pointed at supports.

## Flow

### 0. Preconditions and human checkpoints

Before spending anything, get three explicit answers. Ask for all three in one
message, then **stop and wait** — steps 1 and 2 both move money.

1. **Wallet.** "Do you have a funded Lightning wallet I can connect over NWC
   (I send you a link to approve in the wallet), or may I use the wallet this
   MCP is already connected to?" Never ask for a connection string in chat. If
   one lands there anyway, do not repeat it or pass it to a tool; tell the
   human it is in the transcript so they can revoke that connection in the
   wallet.
2. **Ceiling.** "What is the most I may spend to get you set up?" About 100 sats
   covers signup; add the price of one self-test call. Anything over roughly 200
   sats is generous.
3. **What to sell.** "Which API should I put behind the paywall, and what should
   one call cost?" You need a publicly reachable base URL, one path to price, and
   a price in sats.

Say plainly what happens next: the agent spends about 100 sats of the user's
money to create an account, and the account starts a 30-day trial with no card.

### 1. Install the MCP, connect the wallet, set the leash

**On Hermes,** the MCP is already there: the Lightning Enable plugin bundles
the server, pinned to an exact version in its `mcp.json`, and Hermes asks
before each of its tool calls. Do not install, add, or upgrade a separate copy
of the server, and ignore the server's own upgrade notice; new versions arrive
only through `hermes plugins update lightning-enable` after a reviewed pin
bump. If the plugin is not installed yet, the human runs
`hermes plugins install lightning-enable` and
`hermes plugins enable lightning-enable`.

**On other hosts,** if the MCP is not installed, the
[`agent-wallet-setup`](../agent-wallet-setup/) skill installs and registers it
for each host. The one-liners, for reference (see the
[quick start](https://github.com/refined-element/lightning-enable-mcp#quick-start)):

```
dotnet tool install -g LightningEnable.Mcp              # .NET (NuGet)
pip install lightning-enable-mcp                        # Python (PyPI)
docker pull refinedelement/lightning-enable-mcp:latest  # Docker
```

Then report the wallet. Call `setup_wallet` **with no arguments first**:

```
setup_wallet()
```

- **Success:** the wallet is configured. It reports the provider and where the
  configuration came from.
- **No wallet yet:** connect an NWC wallet with the one-click flow.
  `setup_wallet(action="connect")` returns an approval link, `approvalUrl` for
  Alby Hub (add `hub_url` for a self-hosted Hub) or `walletAuthUri` with
  `wallet="nwa"` for Alby Go and other Nostr Wallet Auth wallets. Give the human
  the link exactly as returned; it carries no secret. After they approve in the
  wallet, call `setup_wallet(action="status", wait_seconds=60)` until it reports
  `status: "connected"`, and read its `confirmWithUser` to the human. Restart
  the MCP when it says `restartRequired: true`. Every other answer (pending,
  expired, failed) is covered in
  [`agent-wallet-setup`](../agent-wallet-setup/), step 4.
- **A wallet without a connect link:** the human puts its connection string in
  configuration themselves, outside the chat: `NWC_CONNECTION_STRING` in the MCP
  server's environment (on Hermes, the Hermes `.env`) or
  `wallets.nwcConnectionString` in `~/.lightning-enable/config.json`, then
  restarts the MCP. Do not ask for the string, and do not pass it to a tool.
- **`connect` refuses and names an environment variable:** the environment
  already selects a wallet, and it wins over the config file. Ask the human to
  unset the variable and restart, or keep the wallet the environment selects.

Confirm the funds and set the leash:

```
get_balance()
budget(action="tighten", per_request=<ceiling>, per_session=<ceiling>)
```

`budget action="tighten"` only lowers the caps — it can never raise them above
the operator's own limits in `~/.lightning-enable/config.json`. State the result
back in plain terms: "you have about 5,000 sats; I am capped at 200 for this
setup."

**Stop here if the balance is below the ceiling.** A wallet that cannot pay the
signup challenge fails at step 2 with a less obvious error.

### 2. Create the Lightning Enable account (~100 sats over L402)

This is the Fast Lane on-ramp: pay a 100-sat L402 challenge, get an account with
a 30-day trial. No card, no checkout page.

```
create_lightning_enable_account(email="<the user's email>", max_sats=<ceiling>)
```

- **Success:** the result never contains the key. It saves the key on the
  machine running the MCP server, which may not be the machine the chat runs
  on, and reports where in `apiKeyStorage`: `written`, `location` (`config`,
  `key_file`, or `none`), `path`, `active`, `host`, and `error`. `apiKeyNote`
  says the same in words; repeat it to the human. Say "saved" and give the
  path, never the key.
  - **`apiKeyStorage.active: true`:** the server will use this stored key after
    a restart. `active` is not a location test: read `location` and `path` for
    where it was saved. A matching environment value equals the stored key
    even when it is in a key file. Without an environment override, the
    config slot (`lightningEnableApiKey`) must still hold that key.
  - **`active: false`:** the server will not load this key after a restart.
    It may be in the config slot under a different environment override, or
    in `account-<merchantId>.key` beside the config (`apiKeyStorage.path`
    gives the actual absolute path). `apiKeyNote` explains whether another
    account's key was configured or the config could not be updated. Making
    this key active is a human step: the human opens the file themselves
    and configures it outside chat. Do not open the file yourself, and do
    not edit the configuration. Until then, do not act on the wrong account.
- **Refused before payment:** `error: "storage_not_durable"` or
  `"storage_not_writable"`, with `stage: "preflight"` and `paid: false`.
  Nothing was paid and no invoice was requested. The MCP refused because it
  could not keep the key: a container or hosted server without
  `LIGHTNING_ENABLE_PERSISTENT_STORAGE=1` (storage a restart wipes), or a
  config directory it cannot write. Relay the `message` to the human word for
  word and stop; do not work around it (no other directory, no environment
  change of your own). Once the human has fixed the storage, call again.
- **Paid storage refusal:** `storage_not_writable` with `paid: true` means
  the saved paid signup cannot finish because the config or signup state
  directory is unwritable. The check happens before sending the saved token.
  A saved paid signup is not refused for `storage_not_durable`. Relay the
  recovery instructions, have the operator fix storage, then retry with the
  same arguments promptly; this paid retry requests no new invoice or payment.
- **`payment_refused`:** the wallet was not asked: `paid: false`,
  `paidThisCall: false`. Relay `message` and any confirmation requirement;
  do not raise limits or change storage flags yourself. After the operator
  resolves it, retry with the same email and arguments under the approved
  ceiling. A resumed `paying` state can submit only the same saved invoice,
  and only when the ledger proves it was not submitted and it is unexpired.
- **`payment_state_unknown` or `payment_unproven`:** stop automatic retries.
  `paid: "unknown"` is not proof that money was spent, nor proof of no debit;
  `paidThisCall` may be `"unknown"` on the call that asked the wallet, but is
  false on resumed calls. Relay `recovery.instructions`, check the wallet's
  history for the payment hash through an authorized read, and contact
  support when unresolved. Never request a new invoice or change the email
  to recover. Do not delete or edit signup state or the operation ledger.
  This is not a promise that retrying will finish for free without proof.
- **Paid, key not saved:** `error: "api_key_not_saved"`,
  `stage: "key_storage"`, `paid: true`, `accountCreated: true`,
  `retryable: false`. The account exists, but its key is not on disk. Give the
  human `recovery.instructions` and `recovery.dashboardUrl` from the `recovery`
  block (`method: "dashboard"`): they sign in to the dashboard with the signup
  email, open Settings, and regenerate the API key, then place it in their MCP
  configuration themselves. Do not run `create_lightning_enable_account` again:
  it cannot issue the key again, and with a different email it pays for a
  second account.
- **Paid, retry pending:** `paid: true` with `retryable: true` (for example
  `signup_incomplete` or `network_error` at `stage: "signup_retry"`). The fee
  is paid and the MCP kept a record of the payment. Call
  `create_lightning_enable_account` again with the **same email** before the
  deadline in `recovery.retryDeadlineNote`: it retries with the saved payment
  and pays nothing. The note states the server's deadline when the server
  sends one; otherwise it says the token is accepted for a limited time after
  the challenge.
- **Paid, final:** `paid: true` with `retryable: false`, such as
  `merchant_exists`, `api_key_not_returned`, or `invalid_l402_token`. Do not
  run the tool again and do not pay again. Give the human `message`,
  `warning`, and `recovery.instructions` (dashboard or support with the
  payment hash). A paid 2xx without a key is `api_key_not_returned`, not
  success: `phase: "paid"`, storage `written: false`, `location: "none"`.
- **`signup_busy`:** another call for the same email is still running.
  `paid: "unknown"`, `paidThisCall: false`; this call requested and paid
  nothing. Wait for that call before a same-arguments retry.
- **`signup_lock_failed`:** the lock could not be created. `paid` describes
  the saved state (true, false, or `"unknown"`), not a new debit;
  `paidThisCall: false`. Relay the error and any paid recovery deadline.
  The operator fixes storage before a same-arguments retry. Never remove
  the lock or state yourself; a stopped holder's lock expires after ten minutes.
- **`already_activated`:** the earlier signup is finished, and this call
  requested and paid nothing (`paidThisCall: false`). Storage is reported
  only if its recorded fingerprint still matches the file on disk. Without
  a matching stored key this is `success: false`, `retryable: false` with
  dashboard recovery; follow `recovery.instructions`, not another signup.
- `paidThisCall` says whether this call's own payment went through (`true`,
  `false`, or `"unknown"`); `paid` says whether the fee for this email is paid
  at all.
- **Confirmation gate:** if the payment is over the auto-approve threshold, or
  it is the first payment of the server session (the default
  `session.requireApprovalForFirstPayment: true` asks for a code whatever the
  amount), the MCP prints a confirmation code to its **console**, where the
  human can read it and you cannot. From MCP 2.7.1 the result's
  `confirmationReason` says which (`first_payment` or `above_threshold`). Ask
  the **human** for the code, then re-call the same tool with
  `confirmation_nonce="<code>"`. Never guess a code.
- **Restart:** the API-key-gated tools (`l402_producer`, `agent_services`) load
  their key at startup. Once the new key is the active one
  (`apiKeyStorage.active: true`, or the human has put it in place), tell the
  human to restart the MCP — in Claude Code or Claude Desktop, that means
  restarting the app.

For the release-pinned state machine, deadline rules, and storage semantics,
see [MCP 2.7.0 recovery](references/mcp-270-recovery.md). A paid retry
uses exactly the same arguments; `tokenExpiresAt` is not the invoice expiry.

After the restart, confirm the key is live:

```
l402_producer(action="status")
```

- **Success:** it reports the merchant (plan tier, subscription status,
  `l402Enabled`), the receiving wallet (`provider`, `configured`,
  `nwcConnectionString: "<set>"` or `"<unset>"`), the proxy count, the onboarding
  checklist, and the most recent challenges. Read it as the source of truth for
  every later step — `status` is read-only and spends nothing.
- **"API key required":** the restart has not happened yet, so the tool has no
  key. Ask the human to restart. Do **not** retry the signup: it brings
  back no key, and with a different email it pays a second time.
- **`status` shows a different merchant:** the key was saved with
  `active: false`, so the MCP still loads the other account's key. The human
  copies the key from the `account-<merchantId>.key` file at
  `apiKeyStorage.path` into their configuration themselves, then restarts.
- **`checklistError` or `challengesError` set:** the rest of the report is still
  good. A `challengesError` here usually means the deployment predates the
  challenge-listing route, which also rules out `list_challenges` in step 5.

`status` takes an optional `limit` (1-50) for how many recent challenges to
include.

### 3. Point the receiving wallet — receive-only by default

Payments for the new endpoint have to land somewhere. The receiving (payout)
wallet is, by default, a **separate, receive-only wallet the human configures
outside the chat** — not the wallet the agent spends from. Two routes set it up,
both keeping every secret out of the conversation:

- **A receive-only NWC connection on the dashboard.** The human opens the
  Lightning Enable dashboard — on the configured Lightning Enable host,
  `api.lightningenable.com` by default — and on the **Settings** page under
  **Payment Provider** chooses **Nostr Wallet Connect (your own wallet)**, enters
  a connection string minted **receive-only** (invoice permissions only) in a
  wallet app (CoinOS, Alby Hub, or CLINK), and saves it (see
  [Nostr Wallet Connect setup](https://docs.lightningenable.com/nwc-setup/account-setup)
  for the permissions it needs). A fresh receive-only connection keeps the
  spending wallet and the payout wallet separate.
- **A Lightning Address.** The
  [`sell-with-lightning-address`](../sell-with-lightning-address/) skill claims a
  proxy that pays out to a Lightning Address — public, receive-only, and never a
  wallet secret.

Then read it back with `l402_producer(action="status")` and check
`receive.configured`. Do not ask for a connection string in chat, and do not
pass one to a tool.

**Reusing the agent's spending wallet is a separate, consented choice.** The
no-argument configure_receive call does NOT merely set a payout address: it
reuses the agent's spending wallet and **sends its NWC connection string to the
Lightning Enable service** — the configured host (`api.lightningenable.com` by
default), at `PUT /api/merchant/nwc-connection` — where the string is **stored on
the merchant account**, server-side, and then set as the payout lane. That
connection string is a live wallet credential: it **lets the service transact on
that wallet**, and **the local MCP budget does not bound** what the service can
do with it (the MCP's caps live in the MCP, not in the string). So this is a
credential transfer, not a toggle.

Do it only with the human's **explicit, informed consent**, after you have named,
in plain words: the **recipient** (the Lightning Enable service on the configured
host), the **storage** (kept on the merchant account, server-side), and the
**authority** it grants (the service can make Lightning calls on that one wallet,
outside the MCP's budget). **Signing up or approving spending does not authorize**
reusing the spending wallet as the payout wallet — that is a new decision, and
the default stays a separate receive-only wallet. Never put the connection string
in chat; the no-argument call reuses only what the MCP already holds.

Only after that explicit yes:

```
l402_producer(action="configure_receive")
```

- **Success:** the response reads `provider: "nwc"`,
  `nwcConnectionString: "<set>"`, and `usedMcpWallet: true`. Report it that way —
  the string itself is never returned, and you must never print it.
- **The MCP's wallet is not NWC:** an LND, Strike, or OpenNode credential is not
  a connection string, so the tool refuses and names the wallet it found. Fall
  back to the receive-only dashboard connection or the Lightning Address above;
  do not ask for the string in chat and do not pass it to `configure_receive`.
- **Stored but not switched:** if the provider switch fails after the string is
  saved, the response says so and asks you to retry the same action. Retrying is
  safe.
- **Any other failure:** stop and fix it here. Without a receiving wallet, every
  challenge mint in step 5 fails, because there is no wallet to issue the
  invoice.

Lightning Enable mints invoices on that wallet and polls it for payment — no
webhook to configure, and it never holds the funds.

### 4. Create the proxy, price an endpoint, publish

```
l402_producer(action="create_proxy", name="<service name>",
              target_base_url="https://<upstream>",
              description="<what the API does>", default_price_sats=<price>)
```

- **Success:** returns `proxyId` and `publicBaseUrl`. Keep both — the next two
  calls need the id, and every request under that base URL now answers 402 until
  it is paid.
- **400 with an SSRF or private-address error:** the upstream resolves to
  localhost or a private IP. Lightning Enable refuses to proxy it — that block is
  deliberate, not a bug. Ask for a publicly reachable URL or a tunnel.
- **402 `plan_proxy_limit`:** the plan caps concurrent proxies (the Free Producer
  Sandbox allows 1). Reuse the existing proxy or add billing.

Price one route. `endpoint_id` is a short stable id, unique on the proxy; `path`
is the route on the upstream:

```
l402_producer(action="add_endpoint", proxy_id="<id>", endpoint_id="forecast",
              path="/forecast", http_method="GET", price_sats=<price>,
              summary="<what one call buys>")
```

- **Success:** returns the endpoint plus the absolute `url` a paying agent calls.
  Keep that URL for the self-test.
- **402 `plan_price_limit`:** the price is above the plan's per-challenge cap.
  Lower it, or add billing.
- **402 `plan_endpoint_limit`:** the account is at its endpoint cap. On the Free
  Producer Sandbox that is 3 distinct resource paths, counted for the life of the
  account.

Start with **one** priced route. More routes are one call each, and step 7 tells
the human how to add them.

Publish it:

```
l402_producer(action="publish", proxy_id="<id>",
              service_description="<one line for the registry>",
              categories=["<category>"])
```

`service_name` renames the listed service if you need a different name from the
proxy's.

- **Success:** returns `openapiUrl`
  (`/l402/proxy/{proxyId}/openapi.json` — OpenAPI 3.1, with an `x-payment`
  extension carrying the price and challenge shape on every operation) and
  `manifestUrl`
  (`/l402/proxy/{proxyId}/.well-known/l402-manifest.json`). **Capture both.** The
  OpenAPI document is what a buyer's own tooling reads; the manifest is what
  agents and the L402 registry read.
- **Rename failed:** nothing is published and nothing is changed. Fix the name
  and call again.

For a resource you are not proxying — a file, a report, a one-off answer — skip
the proxy entirely and use `l402_producer(action="create", …)` to mint a single
challenge and `l402_producer(action="verify", …)` to check the payer's token.
That flow is the [`sell-this`](../sell-this/) skill.

### 5. Self-test: buy your own endpoint

Read the OpenAPI document first, unpaid:

```
access_l402_resource(url="<OpenAPI URL>", max_sats=1)
```

Pass `max_sats=1` even though the read is free: the budget gate checks
`max_sats` before it fetches anything, and the default is 1000. It should return
200 with no payment, and price the route under `x-payment`. The
document is public — check that nothing sensitive leaked into the path, the
summary, or the service description.

Now buy one call, at the `url` that `add_endpoint` returned:

```
access_l402_resource(url="<endpoint url>", max_sats=<price + a few>)
```

- **Success:** 402 → the MCP pays the invoice → preimage → retry with
  `Authorization: L402 <macaroon>:<preimage>` → 200 with the upstream's response.
  The endpoint is live and it charges.
- **The wallet refuses the payment:** some wallets reject paying an invoice they
  issued themselves, which is exactly what a same-wallet self-test asks them to
  do. This is a wallet policy, not a broken endpoint. Ask the human to pay from a
  second wallet, or skip the purchase and verify the mint instead — the 402 you
  already received proves the challenge mints.
- **500 on the mint:** the receive wallet is not configured. Go back to step 3.
- **403 `l402_not_enabled`:** the plan or trial state does not allow L402. Check
  `l402_producer(action="status")`.

If you already hold the challenge — because you captured the 402 rather than
letting the MCP follow it — pay it with
`pay_l402_challenge(invoice="<bolt11>", macaroon="<macaroon>", max_sats=<cap>)`
instead.

Run one payment at a time. Each 402 mints a fresh invoice and macaroon; parallel
attempts cross invoices and fail.

Confirm the sale landed. The filter argument is `challenge_status`, not `status`
— `status` is already an action:

```
l402_producer(action="list_challenges", challenge_status="paid")
```

The paid challenge comes back with its resource, `amountSats`, `paidAt`, and
payment hash — never a macaroon or a preimage. A minted challenge is not a paid
one, so filter on `paid` rather than reading the first row you see. `limit` and
`offset` page the list.

If this action reports that the route is unavailable, the deployment predates the
challenge-listing route. Fall back to `l402_producer(action="status")`, which
carries the recent challenges too.

### 6. Verify your endpoint

Check the endpoint the way a buyer's agent meets it, with the Lightning Enable
L402 compatibility report,
[`l402-compatibility-report`](../l402-compatibility-report/). This step reads;
step 5's purchase is its paid evidence. If `l402-compatibility-report` is not
installed, paid delivery stays unverified and no classification is
available: say so, and give the human its GitHub URL,
https://github.com/refined-element/lightning-enable-skills/tree/587a7b7f5e867cde0bf3a0bc2a65bfbce48c42a0/skills/l402-compatibility-report.

- **Read-only check.** From that skill's folder, run it on the endpoint `url`
  from step 4, with the route's `http_method` from step 4 and the human's cap
  in sats: `python scripts/l402_check.py <url> --json --max-sats <cap> --output mode-a.json`
  (add `--method POST` for a `POST` route). Take the `classification` field
  from the JSON, never from the Markdown.
  `INCOMPATIBLE` comes with its fix: a private, loopback, link-local, or
  non-HTTPS URL, a `200` to an unpaid request, or a `400`, `415`, or `422` to
  a request with no body each has one. `CHALLENGE_COMPATIBLE` is the most the
  read-only check can return for a correct endpoint: say "challenge-compatible,
  fulfillment unverified", and do not report paid delivery as proven until
  the paid evidence below lifts it.
- **Pay once, never twice.** If the self-test (step 5) made no payment for
  this endpoint by any means (a testnet invoice doesn't count), run that
  skill's paid check once, with the human's yes; otherwise the cases below
  apply and the agent never pays again. The paid check needs a wallet that
  can pay this endpoint: if step 5 skipped the purchase because the wallet
  refused to pay its own invoice, do not attempt the paid check with the same
  wallet, and paid delivery stays unverified. If step 5 paid this exact URL
  with the same method through `access_l402_resource`, from either wallet,
  record that call as the evidence (steps 6 and 7 of
  `l402-compatibility-report`, with `--mode-a mode-a.json` and that call's
  token piped on stdin) instead of paying again. If that token is gone, paid
  delivery stays unverified; do not pay again. A self-test payment of a
  testnet invoice moved no real money for this endpoint, so it is neither
  reuse evidence nor the one paid check: once the endpoint quotes a mainnet
  invoice at the chosen price, run the paid check once, with the human's
  yes. A step 5 payment of this URL with a different method also counts as
  paid: paid delivery stays unverified; do not pay again. A payment through
  `pay_l402_challenge` counts as paid. The agent has no tool that fetches the
  resource with a token it already holds, and `access_l402_resource` would
  pay again, so in that run the result stays at `CHALLENGE_COMPATIBLE`, and
  the agent does not pay again. A self-test payment made by hand, outside
  both tools, also counts as paid: paid delivery stays unverified in that
  run, and the agent does not pay again. If the human wants the paid check
  later, they choose it in a later run, and the skill says plainly that it is
  a second payment for this endpoint. Without the token the paid check ends
  `INCONCLUSIVE`, so a paid check through the Python MCP server never proves
  paid delivery. The paid check runs on `GET` or `HEAD` only, so a `POST`
  route stays at `CHALLENGE_COMPATIBLE`.
- **Report the result.** `FULFILLMENT_VERIFIED` means the request, the 402,
  the payment, the authorized retry, and the expected 2xx all worked, with
  the preimage matched to the payment hash. Pass on the report's
  `paid_fulfillment.hash_source`: for an opaque token the preimage was matched
  against the wallet's recorded payment, not the invoice. The report's
  optional Amazap profile matters only for step 8 and never changes this
  result.

### 7. Hand off

Tell the human, in this order:

- **What to share:** the OpenAPI URL and the manifest URL.
- **How buyers find and pay you:** `publish` listed the endpoint in the
  Lightning Enable registry. A buyer's agent finds it with
  `discover_api(query="<words from the service description>")`, or reads the
  manifest URL directly with `discover_api(url="<manifest URL>")`, then pays
  each call from its own wallet over L402: `access_l402_resource`, the
  [`pay-l402-anywhere`](../pay-l402-anywhere/) skill, or any L402 client. No
  marketplace account or credits are involved, and every sat settles to the
  wallet from step 3. Each paid call shows up in
  `l402_producer(action="list_challenges", challenge_status="paid")`; the
  dashboard's Endpoints page shows challenges minted per endpoint, not
  payments.
- **What step 6 showed:** the report's classification, the payment hash, and
  the amount, never a credential. `FULFILLMENT_VERIFIED` is the complete
  result.
- **What to watch:** `l402_producer(action="list_challenges", challenge_status="paid")`
  for sales, `l402_producer(action="status")` for the account, and
  `receipts(source="durable")` for the wallet's own payment log.
- **How to add an endpoint:** one `l402_producer(action="add_endpoint", …)` call
  per route on the same proxy, each with its own `endpoint_id` and a
  `price_sats` equal to the proxy's `default_price_sats`.
- **How to change a price:** in the dashboard's proxy pricing, not the MCP. See
  the [proxy setup walkthrough](https://docs.lightningenable.com/products/agentic-commerce/proxy-setup-walkthrough).
  Re-running `add_endpoint` with the same `endpoint_id` is refused as a
  duplicate, and a route's `price_sats` only changes the advertised price: the
  charged price comes from `default_price_sats` or a pricing rule. Keep each
  route's `price_sats` equal to `default_price_sats` so the advertised and
  charged prices match. Challenges already minted keep the price they carry.
- **What the trial means:** the Fast Lane account runs a **30-day trial with no
  card**. Reminder emails arrive 7 days and 1 day before it ends. Add billing and
  the account stays on the paid plan; do nothing and it drops to the **Free
  Producer Sandbox** — a smaller free tier, not a shutdown, with a cap on
  endpoints, monthly challenges, and price per challenge. Endpoints already
  published keep serving within those caps.
- **How to renew in sats:** renew in sats with the
  [`lightning-enable-account`](../lightning-enable-account/) skill, which quotes
  first and sets `max_sats` to the quoted price. The account is never
  deactivated, so it can always renew; a lapsed account moves to the Free
  Producer Sandbox within a day.

State this as fact, not as a sales pitch, and do not quote plan prices from
memory — point at [lightningenable.com](https://www.lightningenable.com) instead.

### 8. Optional: list on Amazap

The setup is complete at step 7. [Amazap](https://amazap.com/sell), a
separate marketplace, can extend it with more distribution. Offer it once,
after the hand-off, as an option; no answer means no.

- **Ask first.** Ask whether the human wants an Amazap listing. No answer
  means no. Only after a yes, look for an existing row, imported from 402
  Index: match the full endpoint URL the row stores, not the host alone.
  Never draft a duplicate listing.
- **Gate.** Reuse the step 6 report; never pay again for a listing. Offer the
  listing as ready only when its `classification` is `FULFILLMENT_VERIFIED`
  and its `marketplace_profiles.amazap.status` is `READY`, and only once
  example parameters are known, replay behavior is understood, no error or
  output exposes a secret, and the human has chosen title, description,
  category, and price. Without that report, the listing is not ready.
- **Draft, never publish.** Only once the gate passes, call Amazap's
  read-only `list_my_endpoint` tool when the host lists it, or give the human
  https://amazap.com/sell. On `api.lightningenable.com` the human supplies
  the title, description, category, and example parameters by hand.
- **The human decides.** Show the seller price and Amazap's all-in price
  separately. Without the human's explicit approval, never submit the
  listing, accept seller terms, provide or infer a contact email, opt into
  announcements, publish a Nostr handle, change the endpoint's price, or
  claim a commercial relationship among any of Lightning Enable, Amazap, or
  Amboss. The human enters the contact email and submits. Submitting
  publishes the listing automatically once Amazap's checks pass. After any
  price change, re-run Amazap's checks.
- **Read back.** Never call the endpoint listed or live until you have read
  `GET https://amazap.com/api/products/<slug>` and checked `hidden`,
  `listingState`, and `healthStatus`; call it listed only with
  `hidden: false` and when the row's endpoint URL and seller price match this
  endpoint. Listed is not verified paid delivery.

Lightning Enable does not hold funds; the payment provider facilitates custody
and settlement. Full rules:
[Amazap marketplace: Seller handoff](https://github.com/refined-element/lightning-enable-skills/blob/587a7b7f5e867cde0bf3a0bc2a65bfbce48c42a0/references/amazap-marketplace.md#seller-handoff).

## What can go wrong

### How a producer error arrives

A failed `l402_producer` action returns `success: false` with the API's own
words: `error` (a stable slug or the prose), `message` / `detail` (what happened
this time), `errorType` (the RFC 9457 `type` URI, such as
`https://lightningenable.com/problems/l402_not_enabled`), `httpStatus`, and
`validationErrors` when a field failed validation. **Read the slug, then repeat
the message to the human.** Never invent a cause the body does not give you, and
never retry a call that failed on a cap.

| Symptom | Likely cause | Do this |
|---|---|---|
| `setup_wallet(action="status")` reports `failed` or `expired` | The wallet was unreachable after approval, or the approval came too late | Follow [`agent-wallet-setup`](../agent-wallet-setup/) step 4: retry `status` while `stillPending` is `true`, otherwise start again with `action="connect"`. Primal's NWC does not return preimages and cannot do L402. |
| `setup_wallet(action="connect")` refuses and names an environment variable | An environment variable already selects a wallet, so a saved connection would be ignored | Ask the human to unset that variable and restart, then connect again. |
| `l402_producer` missing, or it answers "API key required" | The MCP has not restarted, so the new API key is not loaded | Restart the MCP, then re-run `l402_producer(action="status")`. If the signup reported `active: false`, or the key lives in a key file (`account-<merchantId>.key` from a signup, `claim-<proxyId>.key` from a claim), the human first opens that file themselves and copies the value into `LIGHTNING_ENABLE_API_KEY` or `~/.lightning-enable/config.json`. Do not open the file yourself. Do not re-run signup: it returns no key, and with a different email it pays twice. |
| `configure_receive` refuses with a wallet name | The MCP's own wallet is LND, Strike, or OpenNode, which is not a connection string | The human sets an NWC receive wallet on the dashboard's Settings page (**Payment Provider**), outside the chat, then re-run `action="status"`. |
| `configure_receive` or `list_challenges` reports the route is unavailable | The deployment predates the NWC receiving lane and the challenge-listing route | Check `l402_producer(action="status")` for what the deployment supports; `status` also carries recent challenges. |
| 500 when a challenge mints, or `challenge_persist_failed` | No receiving wallet, or the mint could not be recorded | Set the receiving wallet (step 3 — receive-only by default; spending-wallet reuse only with explicit consent), then `action="status"`. A challenge that cannot be recorded is refused rather than served unrecorded. |
| 403 `l402_not_enabled` | Trial ended, the plan does not include L402, or the account is inactive | Check `l402_producer(action="status")` for the plan and subscription status. Adding billing restores the paid plan. |
| 409 `idempotency_key_reuse` | The same idempotency key came back with different challenge parameters | Do not retry with the same key. Change the resource or price, or let a fresh call mint a new challenge. |
| 400 on `create_proxy`, private address | The upstream resolves to localhost or a private IP | Deliberate SSRF block. Give a publicly reachable URL, or tunnel the upstream first. |
| 402 `plan_proxy_limit` / `plan_endpoint_limit` / `plan_price_limit` / `plan_volume_limit` | A plan cap: proxies, distinct endpoint paths, price per challenge, or monthly challenge volume | Reuse an existing proxy or route, lower the price, or add billing. Do not work around a cap. |
| `endpoint_retired` | An operator soft-retired that resource path | Use a different path, or ask an operator to clear the retirement. |
| `validationErrors` on a create call | A field failed validation — often a bad URL or a name that is too long | Fix the named field and call again. The body says which one. |
| The self-test payment is refused | The wallet will not pay its own invoice | Pay from a second wallet, or skip the purchase — the 402 already proves the mint. |
| A payment needs a confirmation code | The amount is over the auto-approve threshold, or it is the session's first payment (`confirmationReason` says which) | Ask the human to read the code from the MCP's console, then re-call with `confirmation_nonce`. |

## Safety rules

- **Get an explicit yes before spending.** State the total up front: about 100
  sats for signup, plus one self-test call.
- **Tighten the budget before you spend**, not after.
- **Never ask for a secret in chat.** Connect wallets with the approval link;
  any connection string or key is placed by the human in configuration or the
  dashboard, outside the chat. Never pass one to a tool.
- **Never echo secrets.** The NWC connection string, the merchant API key,
  macaroons, and preimages never appear in your output. Report `<set>` or
  `<not set>`.
- **One L402 payment at a time.** Finish a full 402 → pay → access cycle before
  starting another.
- **Never re-run signup to fix a missing tool.** It returns no key, and with a
  different email it pays a second time.
  Missing gated tools nearly always mean the MCP has not restarted.
- **The price is the human's call**, and so is the upstream. Do not publish an API
  whose terms forbid resale, and do not proxy an upstream that needs the human's
  private credentials without saying so.
- **Nothing sensitive in public fields.** Path patterns, descriptions, and the
  manifest are public.

## What this is NOT

- **Not a per-transaction fee.** Lightning Enable charges a flat subscription and
  never takes a cut of the sats. Every satoshi a buyer pays settles to the
  wallet you configured.
- **Not custody.** Lightning Enable does not hold funds; the wallet facilitates
  custody and settlement. No on-chain private keys leave the wallet. One
  exception is explicit: if you consent to reuse the agent's spending wallet as
  the payout wallet (step 3), its NWC connection string — a live wallet
  credential, though not an on-chain key — is sent to and stored by the Lightning
  Enable service, which can then transact on that wallet. The receive-only
  default keeps that credential with you.
- **Not demand.** Publishing an endpoint creates a way to get paid, not buyers.
  Do not promise revenue.
- **Not investment advice**, and not a way around an upstream API's terms.

## Example

> User: "Set me up to sell my weather API over Lightning — 10 sats a call, budget
> 200 sats for setup."
>
> 1. Ask for the wallet, the ceiling, and the base URL. The human approves the
>    MCP's existing CoinOS wallet and gives `https://api.example-weather.dev`.
> 2. `setup_wallet()` → connected. `get_balance()` → 4,800 sats.
>    `budget(action="tighten", per_request=200, per_session=200)`.
> 3. `create_lightning_enable_account(email="…", max_sats=200)` → paid 100 sats,
>    `apiKeyStorage` written and active, in `~/.lightning-enable/config.json`
>    on the MCP server's machine. "Saved. Restart the MCP, then I will keep
>    going."
> 4. `l402_producer(action="status")` → Individual trial, receive `<unset>`.
> 5. Set a receive-only payout wallet outside chat: the human adds a receive-only
>    NWC connection on the dashboard Settings page (or a Lightning Address).
>    `l402_producer(action="status")` → receive `<set>`. (Reusing the MCP's own
>    spending wallet via configure_receive would send its connection string to
>    the Lightning Enable service, so it happens only after an explicit yes.)
> 6. `l402_producer(action="create_proxy", name="Weather API",
>    target_base_url="https://api.example-weather.dev", default_price_sats=10)` →
>    `l402_producer(action="add_endpoint", proxy_id="weather-api",
>    endpoint_id="forecast", path="/forecast", price_sats=10)` →
>    `l402_producer(action="publish", proxy_id="weather-api")` → OpenAPI +
>    manifest URLs.
> 7. `access_l402_resource` on the endpoint URL → 402 → paid 10 sats → 200
>    forecast. `l402_producer(action="list_challenges", challenge_status="paid")`
>    shows the sale.
> 8. `python scripts/l402_check.py <endpoint url> --json --max-sats 20 --output mode-a.json`
>    → `CHALLENGE_COMPATIBLE`; recording item 7's self-test call as the
>    evidence turns it into `FULFILLMENT_VERIFIED`, with no second payment.
> 9. Hand off: "Live and charging 10 sats a call, listed in the Lightning
>    Enable registry, where agents find it with `discover_api` and pay from
>    their own wallets. The compatibility report reads `FULFILLMENT_VERIFIED`.
>    Share the OpenAPI URL. Spent 110 sats. Trial ends in 30 days; without
>    billing it drops to the Free Producer Sandbox."
