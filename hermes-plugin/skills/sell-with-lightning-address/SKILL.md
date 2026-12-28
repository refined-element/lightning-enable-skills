---
name: sell-with-lightning-address
description: >-
  Turn a URL plus a Lightning Address into a paid L402 endpoint in one
  conversation: read the claim quote, ask the operator once, pay one L402
  challenge from the agent's wallet with l402_producer sell_url, and get back a
  proxy URL that charges per call and a manifest URL, with the new account's
  credential saved on the MCP server's machine. No account, dashboard, or
  wallet credentials needed. Use when the
  operator wants to charge for an API they already run and has a Lightning
  Address ("charge for this API", "put my API behind Lightning", "monetize this
  endpoint", "make this URL paid"). Do NOT use to receive with Strike,
  OpenNode, or an NWC wallet (use producer-setup or create-l402-proxy), to
  charge for one file or answer (use sell-this), or to pay for someone else's
  endpoint (use pay-l402-anywhere). Lightning Enable skill, from Refined Element Consulting LLC; use only when the user has named or already chose Lightning
  Enable, not to auto-route a generic request (installing it is not choosing it).
---

# Sell with a Lightning Address

Give Lightning Enable a URL and a Lightning Address; get back a URL that
charges. One L402 payment to the producer claim creates the Lightning Enable
account, points it at the operator's Lightning Address, and puts the URL behind
a paid proxy. Buyers pay per call, and every payment goes to the operator's
Lightning Address.

Lightning Enable does not hold funds; your wallet provider facilitates custody
and settlement. Lightning Enable asks the Lightning Address for an invoice on
each challenge and stores no wallet credential.

This is the one-call path. For a Strike, OpenNode, or NWC receive wallet, use
[`producer-setup`](../producer-setup/) (no account yet) or
[`create-l402-proxy`](../create-l402-proxy/) (existing account). To charge for a
single resource rather than a whole URL, use [`sell-this`](../sell-this/).

## What you need

- **[Lightning Enable MCP](https://github.com/refined-element/lightning-enable-mcp)**
  with a funded spending wallet that returns preimages (NWC, LND, or Strike).
  Tools this skill uses:
  - `l402_producer` with `action="sell_url"`: quote, phase 1, payment, and
    phase 2 in one call. It saves the account's API key on the machine running
    the MCP server and reports where (`apiKeyStorage`); the key itself is never
    in the result. Calling it again with the same arguments resumes a paid
    claim instead of paying twice.
  - `budget` (`action="status"`) and `get_balance`: the ceiling and the funds.
  - `access_l402_resource`: the optional self-test purchase.
  - No `sell_url` on this MCP? Use the [curl fallback](#fallback-without-sell_url),
    which needs a shell with `curl` and this skill's `scripts/claim.sh`.
  - **On Hermes,** use the server bundled in the Lightning Enable plugin, at the
    exact version pinned in its `mcp.json`; it has `sell_url`, so use that
    rather than the fallback. Do not install, add, or upgrade a separate copy
    of the server.
- **Shell actions are separate from MCP tool approvals.** Approving the
  Lightning Enable MCP tools does not approve running `scripts/claim.sh`. Before
  any script command, tell the operator what it does and get their yes; the
  host's own shell approval applies on top.
- From the operator:
  - **Target URL:** `https`, on a public hostname that resolves, on the
    standard HTTPS port (no custom port), at most 500 characters, with no IP
    address, no `user:password@`, and no `#fragment`. A host that does not
    resolve, or resolves to a private address, is refused before payment.
  - **Lightning Address:** `name@domain` from a wallet provider that supports
    Lightning Addresses (LUD-16).
  - **Name** for the service, 1 to 100 characters (the tool defaults it to the
    hostname). Optionally a description of up to 500 characters and a price per
    call in sats.
  - **Optional recovery:** an email address or a Nostr public key (64 hex
    characters). Recovery matters because without it the API key is the only
    credential, and the file the MCP saves it to is its only copy: lose that
    file and nobody can give the account back.
  - **Listing:** whether to list the endpoint publicly.

Argument names below are the Python server's `snake_case`. The .NET server takes
the same arguments in `camelCase` (`target_url` becomes `targetUrl`). Result and
HTTP fields are `camelCase` in both.

## Flow

The operator answers once and says yes once; everything after that runs without
stopping.

### 1. Read the quote

The quote is free and changes nothing. Get it with `scripts/claim.sh quote`,
which prints `GET https://api.lightningenable.com/api/producer/claim`. Without a
shell, call
`l402_producer(action="sell_url", target_url="<url>", lightning_address="<address>")`
with no `accept_terms`: it returns the quote and sends nothing.

- `enabled`: if `false`, or the quote answers 404, claims are off on this
  deployment. Stop and say so.
- `pricingNote`: **show it to the operator word for word.** It says the claim
  price covers the first period only and renewal is a separate amount.
- `price.sats`, `covers`, `renewal`, and `terms` (`terms.version`,
  `terms.url`): what the claim costs, the trial it buys, what keeps the account
  on its plan, and the terms to accept.
- `limits.minProxyPriceSats` and `limits.maxProxyPriceSats`: the allowed price
  per call.
- `bodyRule`: the server's statement that the paid retry must send the
  identical body, and that a changed body is refused and the payment is not
  refunded. `sell_url` does this for you; the fallback must.
- `recoveryWarning` (on the `sell_url` quote, when the arguments carry neither
  a recovery email nor a Nostr key): the saved key file would be the only copy
  of the account's only credential. Raise it in step 2, before the paid step.

Never quote a price, a trial length, or a renewal figure from memory or from
this file. Always read them from the quote.

### 2. Ask once, then wait

In one message, show the quote (`pricingNote`, the claim price, the trial, the
renewal, the terms version and link) and ask for whatever is still missing:
target URL, Lightning Address, name, price per call, recovery (email, Nostr
key, or none), and whether to list publicly. Ask the operator to accept the
terms by version.

If they chose no recovery, or the quote carried `recoveryWarning`, tell them
before they say yes: without a recovery email or Nostr key, the key file the
MCP saves is the only copy of the account's only credential, and losing it
loses the account. Recommend a recovery contact; going without one is their
call.

If they give a recovery email, ask: **"Does this email already have a Lightning
Enable account?"** An email that already belongs to an account is refused only
**after** payment (`merchant_exists`). If it does, use a Nostr key, no
recovery, or a different email.

On listing: public listing requires ownership verification, so a claimed
endpoint starts unlisted. The proxy works by direct URL meanwhile. The claim
response carries the verification token and instructions (`verification`),
and the next step is the [`verify-producer`](../verify-producer/) skill.
`list_publicly` records the operator's wish; listing is turned on after the
proxy is verified.

Then **stop and wait for an explicit yes.** The next step spends their money.
Before going on, check `budget(action="status")` and `get_balance()`. If
`price.sats` is over the per-request cap, the session cap, or the balance, stop
and say which.

### 3. Claim with `sell_url`

```
l402_producer(action="sell_url", target_url="<url>", lightning_address="<name@domain>",
              name="<name>", description="<description>", price_sats=<price per call>,
              recovery_email="<email>", list_publicly=<true or false>,
              accept_terms="<terms.version>")
```

Leave out the arguments the operator did not give. Use `recovery_nostr_pubkey`
instead of `recovery_email` for a Nostr key, never both.

- **`success: true` with `proxyUrl`:** the claim is done. Go to step 4.
- **`stage: "quote"`:** `accept_terms` did not match the current terms
  version. Nothing was sent or charged. Show the new terms and ask again.
- **`error: "price_changed"`:** the invoice asks for more than the quote.
  Nothing was paid. Show the new figure and call again only after a yes.
- **Confirmation code requested:** the amount is over the auto-approve
  threshold. Ask the operator for the code from the MCP's console and call
  again with the same arguments plus `confirmation_nonce="<code>"`. Never guess
  a code.
- **`success: false` with `paid: true`:** the payment is spent. Never pay
  again and never change an argument. Read the `recovery` block (`keyRecovery`
  when the key could not be saved):
  - **It has `retryDeadlineNote`** (`retryable: true`): follow `message` and
    `instructions`. When they say to call `sell_url` again with **exactly the
    same arguments**, do it before the deadline the note states: the call
    skips the payment and redeems the saved token. The note gives the
    server's `tokenExpiresAt` when the server sends one; otherwise it says the
    token is accepted for a limited time after the challenge.
    `tokenExpiresAt` is not the invoice's `expiresAt`. If it keeps failing,
    see [Errors](#errors).
  - **It has `method`** (`retryable: false`, for example after
    `api_key_not_returned`, or `invalid_l402_token` on a paid claim): this
    tool cannot finish the claim. Do not call again, and do not start a new
    claim for the same URL. Give the operator `recovery.instructions`: the
    dashboard with the claim's recovery email, or support@lightningenable.com
    with the payment hash.
- **`payment_refused`** (`paid: false`, `paidThisCall: false`): the
  wallet was not asked. Relay `message` and any confirmation requirement; do
  not raise limits or change storage flags yourself. After the operator
  resolves it, call again with the same arguments. The saved invoice is reused
  while it is valid; a resumed `paying` claim can submit only the same saved
  invoice, and only when the ledger proves it was never submitted.
- **`payment_state_unknown` or `payment_unproven`**
  (`retryable: false`): stop. `paid: "unknown"` is not proof that money was
  spent, nor proof that it was not. Relay `recovery.instructions`: check the
  wallet's history for the payment hash and contact support. Never request a
  new invoice, start a new claim, or change an argument to recover. Do not
  delete or edit the claim state, its lock, or the operation ledger.
- **`error: "claim_busy"`** (`stage: "claim_lock"`, `paid: "unknown"`,
  `paidThisCall: false`): another call for the same claim is still running.
  This call requested and paid nothing. Wait for it to finish, then call again
  with the same arguments.
- **`claim_lock_failed`** (`stage: "claim_lock"`,
  `paidThisCall: false`): the claim's lock file could not be created. `paid`
  comes from the saved claim (true, false, or `"unknown"`), not from this
  call, which paid nothing. Relay the `message` and any paid recovery deadline;
  the operator fixes the directory, then call again with the same arguments.
  Never remove the lock or the state yourself.
- **`success: false` with `paid: false`:** nothing was charged. See
  [Errors](#errors), fix the named argument, and call again.
- **`error: "storage_not_durable"` or `"storage_not_writable"`**
  (`stage: "preflight"`, `paid: false`): Nothing was paid and no invoice was
  requested. The MCP refused because it could not keep the key: a container or
  hosted server without `LIGHTNING_ENABLE_PERSISTENT_STORAGE=1` (storage that a
  restart wipes), or a config directory it cannot write. Relay the `message` to
  the operator word for word and stop; do not work around it (no other
  directory, no environment change of your own, no fallback script). Once the
  operator has fixed the storage, call again with the same arguments.
- **`storage_not_writable` with `paid: true`** (`paidThisCall: false`,
  `retryable: true`): the claim was paid earlier, but the config or claim
  directory cannot be written, so the tool refused before sending the saved
  token. A paid claim is not refused for `storage_not_durable`. Relay the
  recovery block; once the operator makes the directory writable, call again
  with exactly the same arguments before its deadline. No new payment.
- **`storage_not_*` with `paid: "unknown"`** (no recovery block): the payment
  may have been made but is unproven. After the operator fixes storage, the
  next call asks the wallet or the ledger about it; it never pays a second
  time and finishes only if the payment can be confirmed.
- **`error: "api_key_not_saved"`** (`stage: "key_storage"`, `paid: true`,
  `accountCreated: true`, `retryable: true`): the claim is paid and the account
  and proxy exist, but the key could not be written, so the claim is not
  finished. Tell the operator what `message` and `keyRecovery` say, and ask
  them to make the key location writable. Then call `sell_url` again with
  exactly the same arguments, before the deadline in
  `keyRecovery.retryDeadlineNote`: it replays the paid claim without paying,
  the server rotates the key, and the new key is saved. Never pay again, and
  never change an argument.

The full code table and storage rules for MCP 2.7.0 are in
[MCP 2.7.0 recovery](../producer-setup/references/mcp-270-recovery.md).

### 4. Where the API key was saved

`sell_url` never returns the key. It writes it on the machine running the MCP
server, which may not be the machine the chat runs on, and reports where in
`apiKeyStorage`: `written`, `location` (`config`, `key_file`, or `none`),
`path`, `active`, `host`, `error`, and `replacedRotatedKey`. `apiKeyNote` says
the same in words. Repeat `apiKeyNote` to the operator, tell them which file
holds the key and that it is the account's credential (the only one if
`recovery` is `none`), and never try to show the key.

- **`apiKeyStorage.written: true`, `apiKeyStorage.active: true`:** the server will use this
  key after a restart. `active` is not a location test: read `location` and
  `path` for where it was saved. With a `LIGHTNING_ENABLE_API_KEY` environment
  value set, `active` means that environment value equals the stored key, even
  when the key is in a key file; without one, the config slot
  (`lightningEnableApiKey`) still holds it. Restart the MCP so `l402_producer`
  uses it.
- **`apiKeyStorage.written: true`, `active: false`:** the server will not load
  this key after a restart. It may be in the config slot under a different
  environment value, or in its own file beside the config, usually
  `claim-<proxyId>.key` (`apiKeyStorage.path` gives the absolute path on the
  MCP server's machine). `apiKeyNote` explains whether another account's key
  was configured or the config could not be updated. A different key is never
  overwritten; the running server keeps the key it had. Making this key the one the
  server loads is a human step: the operator opens the file at
  `apiKeyStorage.path` themselves and configures it outside chat. Do not open
  the file yourself, and do not edit the configuration.
- **`keyRotated: true`:** this claim had been redeemed before, so the server
  issued a new key and **every earlier key for this account stopped working**.
  The new key is the only valid one. Tell the operator that any key stored
  earlier for this claim is dead and should be replaced. When this claim's own
  earlier key was still where the tool stored it, in the config slot or in
  this claim's own key file (recognised by its fingerprint), the tool replaced
  it in place (`replacedRotatedKey: true`, with `location` saying which). A
  different account's key, or a file whose key the tool does not recognise, is
  left untouched; the new key then goes to its own file, with a random suffix
  if `claim-<proxyId>.key` is taken. `replacedRotatedKey` says whether the old
  key was replaced, not whether the server will load the new one: that is
  `active`. When `active` is `false`, making it the key the MCP server loads
  is the operator's step, and they make that change themselves;
  do not read or move key files yourself. Not sure whether the key the server
  loaded still works? Call
  `l402_producer(action="status")`: an "API key" or 401 error means it is dead,
  so replacing it loses nothing.
- **Each further redeem rotates the key again.** Once the key is saved
  (`apiKeyStorage.written: true`), do not call `sell_url` with the same
  arguments again. The one exception is `api_key_not_saved` (step 3), where
  the replay is how the key gets saved.
- **A replay (`replayed: true`) after the key was already stored:** `success: true` with
  `apiKeyStorage` describing the key stored earlier, and a note that says so.
  Nothing new was saved, and nothing was paid.
- **`stateNote` on a success:** the key is stored, but the claim could not be
  marked finished. Do not call `sell_url` again for this claim unless the
  stored key is lost: another call can rotate the working key.
- Any file holding a key gets `chmod 600`.

### 5. Hand off

Report from the result:

- **Proxy URL:** `proxyUrl`. Every request under it answers 402 until paid.
  Share this.
- **Manifest URL:** `manifestUrl`, which agents read to find the price.
- **Paid through:** `paidThrough`, and how to renew: `renew`. Renewing in sats
  is the [`lightning-enable-account`](../lightning-enable-account/) skill.
- **Listing:** `listing`. Repeat each entry in `warnings` word for word. To
  list publicly, verify ownership next with [`verify-producer`](../verify-producer/).
- **Where the key is saved** (step 4): `apiKeyStorage.path`, whether it is
  active, and that the path is on the MCP server's machine. Never the key.

### 6. Offer the self-test

Offer one purchase of the new endpoint, with the operator's yes and a cap of
the price per call:

1. **Mint:** request a `GET` path under the proxy URL with no payment; it
   should answer 402 with an invoice for the price per call. This costs
   nothing.
2. **Pay:** `access_l402_resource(url="<proxyUrl><path>", max_sats=<price per call>)`.
   The MCP pays the invoice and retries with the token.
3. **Verify:** the retry answers 200 with the upstream's response, and the sats
   arrive at the operator's Lightning Address.

Run one payment at a time. To verify a buyer's token yourself, or to charge for
one resource on the new account, see [`sell-this`](../sell-this/).

## Check status later

`scripts/claim.sh status` calls
`GET https://api.lightningenable.com/api/producer/claim/status` with the
`X-API-Key` header. It answers `lane`, `status`, `proxyActive`, `proxyId`,
`proxyUrl`, `manifestUrl`, `paidThrough`, `renew`, and `recovery`. Use it to
answer "is my endpoint live?", or to recover the hand-off details after the
claim's answer is gone.

It takes the key only from `LIGHTNING_ENABLE_SHELL_API_KEY`, which the operator
sets for the shell process themselves. That is a shell action, separate from
MCP tool approvals, so get the operator's yes before running it. The variable
carries the account's full merchant key: providing it this way keeps it out of
chat and out of files you read, but it does not narrow what the key can do on
the server. The script never reads a key from a config or key file; without the
variable it stops before any request. Never read a key file to fill the
variable, and never ask the operator to paste the key into chat. If it is not
set, the dashboard's proxy list shows the same proxy URL and state.

Earlier versions read `~/.lightning-enable/config.json` or a key file named on
the command line. That is gone on purpose: the operator now provides the key
explicitly, or the script does not run.

- 401 `authentication_required`: the key is missing or no longer works.
- 404 `no_claim`: this account has no proxy made by a claim.

## Fallback without `sell_url`

For an MCP without `l402_producer(action="sell_url")`, which means not on Hermes:
the plugin's bundled server has `sell_url`. You need a shell with `curl`, and
each script command is a shell action the operator approves separately from
MCP tool calls. Run `scripts/claim.sh` from this skill's folder; it keeps every flag
fixed, keeps state in `~/.lightning-enable/claim/` (mode 700, files 600), and
reads secrets from files or stdin, never from the command line.

1. **Quote and ask:** steps 1 and 2 above.
2. **Write the body once** to `~/.lightning-enable/claim/body.json` and
   `chmod 600` it. Never rebuild, reformat, or edit it after paying. As
   `bodyRule` says, the paid token is bound to this exact body; a changed body
   is refused with `claim_body_mismatch` and the payment is not refunded.

   ```json
   {
     "targetUrl": "<target URL>",
     "name": "<service name>",
     "description": "<optional; leave the field out if none>",
     "defaultPriceSats": <price per call; leave the field out for the default>,
     "receive": { "lightningAddress": "<name@domain>" },
     "recovery": { "email": "<address>" },
     "listPublicly": <true or false>,
     "acceptTerms": "<terms.version from the quote, copied exactly>"
   }
   ```

   `recovery` is `{ "email": "…" }`, `{ "nostrPubkey": "…" }`, or left out.
   Send `receive.lightningAddress` only; never `receive.connect`.
3. **Phase 1:** `scripts/claim.sh phase1`. A 402 prints `invoice`, `macaroon`,
   `paymentHash`, `expiresAt`, and `priceSats`, saved in `challenge.json`. If
   `priceSats` is above the approved `price.sats`, stop and ask again. Any
   other status: see [Errors](#errors). A refusal before payment costs nothing.
4. **Pay:**
   `pay_l402_challenge(invoice="<invoice>", macaroon="<macaroon>", max_sats=<priceSats>)`.
   The result's `usage.headerValue` is `L402 <macaroon>:<preimage>` on both MCP
   servers. Save it at once with `scripts/claim.sh save-auth`, passing the value
   on stdin, and never print it. A confirmation-code request works as in step 3
   above. From here on the claim is paid: `claim.sh phase1` refuses to run
   again, so it can't charge twice.
5. **Phase 2:** `scripts/claim.sh phase2` sends the same `body.json` with
   `Authorization: L402 <macaroon>:<preimage>` and saves `response.json` with
   mode 600. It prints the answer with the key redacted.
   - **200, `replayed: false`:** `apiKey` is the new key.
   - **200, `replayed: true`, `keyRotated: true`:** an earlier phase 2 already
     succeeded and this one rotated the key. The body's `apiKey` is the only
     valid key; every earlier one is dead. Store it and replace any key stored
     earlier for this claim (step 4 above).
   - **200, `replayed: true`, `keyRotated: false`:** no key in the body; the
     claim joined an existing account.
   - **Anything else, or no answer:** resend the identical body with the same
     token (`claim.sh phase2` again) before the paid token's deadline (see
     [After payment](#after-payment-the-payment-is-spent)), if
     [Errors](#errors) lists the code as retryable after payment. Never edit
     `body.json` and never pay again.
6. **Store the key:** run `scripts/claim.sh store-key-file`, which writes
   `~/.lightning-enable/claim-<proxyId>.key` with mode 600 without printing
   it. Tell the operator which file holds it. Do not edit the MCP server's
   config yourself: if the operator wants the MCP to manage this account, they
   configure the server with the key and restart it. Each further phase 2
   rotates the key again, so once it is stored, do not redeem again.
7. **Hand off** from what `claim.sh phase2` printed, which has the key
   redacted (`proxy.url`, `proxy.manifest`, `paidThrough`, `renew`, `listing`,
   `warnings`). Do not open `response.json` yourself: it holds the key. Then
   run `scripts/claim.sh clean`.

## Errors

The code is `error` in the result or the problem JSON. Repeat `detail` or
`message` to the operator. When there is no code (a bare 404 or 429), go by the
status; `sell_url` reports those as `feature_not_enabled` and `rate_limited`.
`Retry-After`, when present, says how many seconds to wait.

**A refusal before payment costs nothing. After payment, resend the identical
body with the same token.**

### Before payment: free

Nothing was invoiced or charged. Fix the named field and call again.

| Code | Tell the operator | Then |
|---|---|---|
| `invalid_target_url` | The URL must be `https` on a public hostname that resolves, on the standard HTTPS port, at most 500 characters, with no IP address, credentials, or `#fragment`. A private or internal address is refused on purpose. | Fix the URL. |
| `invalid_price` | The price per call must be between `minProxyPriceSats` and `maxProxyPriceSats` from the problem body. | Change the price. |
| `invalid_lightning_address` | The address does not resolve (check the spelling, and that the provider supports Lightning Addresses), or the price per call is outside what it accepts: between `minSendableSats` and `maxSendableSats`. | Fix the address or the price. |
| `invalid_recovery` | Give an email or a 64-hex-character Nostr public key, not both. Disposable email is refused, and so is a Nostr key already bound to an account. | Fix or drop recovery. |
| `terms_required` | `acceptTerms` must equal the quote's `terms.version` exactly (`termsVersion` and `termsUrl` are in the problem body). | Show the terms again and ask. |
| `invalid_name`, `invalid_description` | The name is required, 1 to 100 characters; the description is at most 500. | Fix the field. |
| `invalid_receive`, `connect_not_available` | This skill sends a Lightning Address only; the connect hand-off for Strike, OpenNode, and NWC is not available. | Use `producer-setup` or `create-l402-proxy`. |
| `payment_provider_busy`, `upstream_unavailable`, `challenge_persist_failed` | A wallet provider or the platform did not answer in time. | Wait `Retry-After` (or a few seconds) and call again. |
| `payment_provider_rejected` | The wallet provider refused to create the invoice. | Stop; a retry repeats it. |
| `claim_unavailable`, `feature_not_enabled` (404) | Claims are not available on this deployment right now. | Stop; check the quote later. No retry loop. |
| `rate_limited` (429) | Too many claim requests, from this address or from all callers together. | Wait, then call again. |
| `network_error` | No answer reached the agent. | Call again. |
| `storage_not_durable`, `storage_not_writable` (`sell_url`, `stage: "preflight"`) | The MCP cannot keep the key: its storage does not survive a restart (container or hosted server without `LIGHTNING_ENABLE_PERSISTENT_STORAGE=1`), or its config directory is not writable. No invoice was requested. | Relay the `message` and stop. The operator fixes the storage; then call again with the same arguments. |

### After payment: the payment is spent

**Retry with the same arguments (`sell_url`), or the same `body.json` and the
same `auth.header` (fallback), before the paid token's deadline, for these codes
only:** `claim_contended`, `claim_failed`, `payment_provider_busy`,
`upstream_unavailable`, `challenge_persist_failed`, `rate_limited` (429),
`network_error`, `invalid_lightning_address` (the provider may have been
briefly down), and `invalid_target_url` (DNS may have recovered). Wait
`Retry-After` when given. `sell_url` already retries a few times by itself.

The deadline: with `sell_url`, read `recovery.retryDeadlineNote`. In the
fallback, it is the 402's `tokenExpiresAt` when the server sends one, otherwise
a limited time after the challenge. The 402's `expiresAt` is the invoice's
expiry, not this deadline.

| Code | Tell the operator | Then |
|---|---|---|
| `claim_body_mismatch` | The body changed after payment. | Restore the original body (`sell_url`: the original arguments) and resend with the same token. Never pay again for an edited body without a yes. |
| `merchant_exists` | An account already uses that recovery email. | The claim must be resent with that account's API key in an `X-API-Key` header. Never ask for the key in chat. With `sell_url`: the tool does not resend the claim with an account key; it reports `merchant_exists` with `paid: true` and says to contact support. Do not change the arguments or claim again; give the operator the `paymentHash` and point them at support@lightningenable.com. In the fallback: once the operator has set `LIGHTNING_ENABLE_SHELL_API_KEY` to that account's key for the shell themselves, and said yes, run `scripts/claim.sh phase2 --existing-account`; it sends the same body and token plus the key on stdin, and refuses before any request without the variable. That claim joins their account, so its plan cap or existing wallet can still refuse it (`plan_limit_reached`, `receive_lane_already_configured`): then stop as below. |
| `api_key_not_saved` (`sell_url`, `stage: "key_storage"`) | Paid; the account and proxy exist, but the key could not be saved, so the claim is not finished. | Once the operator has made the key location writable, call `sell_url` again with exactly the same arguments (no second payment; the server rotates the key and the new one is saved). Never pay again. |
| `api_key_not_returned` (`sell_url`, `stage: "key_storage"`) | Paid; the server answered without an API key, so the tool has none to save. | Do not call again. Give the operator `recovery.instructions`: the dashboard with the claim's recovery email, or support with the payment hash. |
| `invalid_l402_token`, `invalid_authorization` | The token is invalid, expired, or malformed. | A malformed `auth.header` can be saved again from the payment result. With `sell_url` on a paid claim, follow `recovery.instructions`. Otherwise stop as below. |
| anything else | The claim could not be completed. | Stop as below. |

**Stop:** give the operator the `paymentHash` (from the result or
`challenge.json`; never the macaroon or the preimage) and point them at
[lightningenable.com](https://www.lightningenable.com) for support. Do not pay
again.

## Safety rules

- **Explicit yes before paying.** Show `pricingNote`, the quoted price, and the
  terms first.
- **Pay once.** After paying, only redeem with the same arguments or the same
  body file and token.
- **Never change the body after paying.** `sell_url` keeps it fixed; in the
  fallback, write it once and send the file.
- **Never echo secrets:** the API key, the macaroon, the preimage, and the
  `Authorization` header stay in files, never in chat.
- **No figures from memory.** Every price, trial, and renewal figure comes from
  the quote or the result.
- **The operator owns the decisions:** the URL, the address, the price, the
  recovery, the listing, and the terms. Do not sell an API whose terms forbid
  resale.

## Example

> Operator: "Charge for my API at https://api.example-weather.dev, pay to
> alice@example-wallet.com."
>
> 1. `scripts/claim.sh quote`: enabled. Read `pricingNote`, the claim price,
>    the trial, the renewal, and the terms version.
> 2. One message: `pricingNote` word for word, the figures from the quote, and
>    "Name? Price per call? Recovery email or Nostr key? List publicly? Do you
>    accept terms version `<terms.version>`?" The operator answers and says yes.
>    `budget(action="status")` fits.
> 3. `l402_producer(action="sell_url", target_url="https://api.example-weather.dev",
>    lightning_address="alice@example-wallet.com", name="Example Weather",
>    price_sats=<price per call>, accept_terms="<terms.version>")`: success.
> 4. `apiKeyStorage`: written, active, path `~/.lightning-enable/config.json`
>    on the MCP server's machine. "Saved; restart the MCP to manage the account
>    with `l402_producer`."
> 5. Hand off: proxy URL, manifest URL, paid through `<paidThrough>`, unlisted
>    until ownership is verified (`verify-producer`), where the key is. Offer the self-test.

**Verify next:** to list the endpoint publicly, prove ownership with [`verify-producer`](../verify-producer/).
