# MCP 2.7.0: credential storage and paid recovery

This note covers `create_lightning_enable_account` and
`l402_producer(action="sell_url")` in Lightning Enable MCP **2.7.0**, release
commit `4a597bc4fb2c8fd1766ca2299db71c070f2a6f4f`. The server's
`CHANGELOG.md` section `[2.7.0]` and `shared/credential-boundary.json` are the
authoritative contract; if this note and they disagree, they win. MCP 2.7.1
(release commit `b52aed6`) left `shared/credential-boundary.json` unchanged;
it only changed confirmation wording and added `confirmationReason`, so this
note applies to 2.7.1 as well.

## What changed for the agent

- **No key in any result.** Neither tool returns the merchant API key on any
  path: success, replay, already claimed or activated, or any error. The
  `apiKey` field was removed from every result. The key is saved on the machine running the MCP
  server, and the result reports where in
  `apiKeyStorage { written, location, path, active, host, error }`
  (`sell_url` adds `replacedRotatedKey`). `apiKeyNote` says the same in words.
- **No secret requested in chat.** The tools never ask a person to paste a
  wallet connection string or key. Wallet setup goes through
  `setup_wallet(action="connect")`, or the person sets the value in the
  server's configuration themselves.
- **What this is and is not.** This is transcript/data-minimization hardening:
  the key stays out of the conversation, the tool results, and the server's
  own logs on these paths. It is not a sandbox and does not narrow what the
  key can do: host file access can still read credentials. An agent must not
  open the key file, but an agent with file access on the MCP host is able to.
- Lightning Enable does not hold funds; the wallet facilitates custody and
  settlement.

## Reading `apiKeyStorage`

- `written: true` only after the file was written owner-only and read back.
- `location` is `config` (the `lightningEnableApiKey` slot of
  `~/.lightning-enable/config.json`), `key_file` (its own owner-only file
  beside the config: `account-<merchantId>.key` or `claim-<proxyId>.key`, with
  a random suffix when that name already holds a different key), or `none`.
- `path` is absolute **on the MCP server's machine** (`host: "mcp_server"`),
  which may not be the machine the chat runs on. `null` when nothing was
  written.
- `active` says whether the server will use this key after a restart. It is
  not a location test. With `LIGHTNING_ENABLE_API_KEY` set, it is true only
  when that environment value equals the stored key, wherever the key was
  stored. Without it, it is true only for the config slot while that slot
  still holds the key.
- A different key is never overwritten. A rotated `sell_url` key replaces
  this claim's own earlier key where it was stored, in the config slot or in
  this claim's own key file, only while that place still holds the old key
  (recognised by its fingerprint); `replacedRotatedKey` is then true.
  `replacedRotatedKey` is not `active`. If `active` is `false`, making the new
  key active is a human step outside chat. Do not read, move, or edit key or
  config files yourself.

## Result codes new or changed since 2.6.x

| Code | Paid? | What to do |
|---|---|---|
| `storage_not_durable`, `storage_not_writable` with `stage: "preflight"`, `paid: false` | No; nothing invoiced | Relay `message`. The operator fixes storage; then call again. Never change environment flags yourself. |
| `storage_not_writable` with `paid: true` | Yes, earlier | The saved paid state could not be finished because its directory is not writable; the token was not sent. Once writable, call again with the same arguments, promptly. No new payment. |
| `storage_not_*` with `paid: "unknown"` | Unproven | No recovery block. After storage is fixed, the next call checks the wallet or operation ledger; it never pays a second time and finishes only if the payment can be confirmed. |
| `payment_refused` | No | The wallet was not asked (`paidThisCall: false`). Relay the reason; do not raise limits yourself. A later call reuses the same saved invoice while it is valid. |
| `payment_state_unknown`, `payment_unproven` | Unknown | Final. `paid: "unknown"` is not proof that money was spent, nor proof that it was not. Check the wallet history for the payment hash and contact support. Never request a new invoice or change arguments to recover. |
| `api_key_not_saved` | Yes | `sell_url`: retryable with the same arguments before `keyRecovery.retryDeadlineNote`'s deadline; the replay stores the rotated key. Signup: final, dashboard recovery (sign in with the signup email, Settings, regenerate the key). |
| `api_key_not_returned` | Yes | Final. The server answered without a key. Follow `recovery.instructions` (dashboard or support with the payment hash). Do not call again. |
| `claim_busy`, `signup_busy` | Not by this call | Another call holds the lock. `paidThisCall: false`. Wait, then call again with the same arguments. |
| `claim_lock_failed`, `signup_lock_failed` | From the saved state | The lock file could not be created. Relay it; the operator fixes the directory. Never remove locks or state yourself. |
| `already_activated` | Not by this call | The signup finished earlier. Storage is reported only when the recorded key is still at its path; otherwise follow the dashboard recovery, not another signup. |

## Never pay again

No recovery path in 2.7.0 says to pay again, and neither should the agent.

- Retry only with exactly the same arguments, and only when `retryable: true`.
- The retry deadline is `recovery.retryDeadlineNote` (or
  `keyRecovery.retryDeadlineNote`). It names the server's `tokenExpiresAt`
  when the server sent one; otherwise it says "only for a limited time after
  the challenge". The invoice's `expiresAt` is never the token deadline.
- A signup or claim whose payment may be in flight never gets a new invoice.
  At most the same saved invoice is submitted again, and only when the
  operation ledger proves it was never handed to the wallet and the invoice is
  unexpired.
- Do not delete or edit the signup or claim state, the lock files, or the
  operation ledger. Removing them removes the protection against double
  payment.
- For a final answer (`retryable: false`, a `recovery.method`), give the human
  `message`, `warning`, and `recovery.instructions`, and stop.

## Containers and hosted servers

The Docker image sets `LIGHTNING_ENABLE_CONTAINER=1`. In a container, or with
`LIGHTNING_ENABLE_HOSTED=1`, both tools refuse **before** any invoice or
payment unless `LIGHTNING_ENABLE_PERSISTENT_STORAGE=1` is set. That variable
declares storage that survives restarts; it does not create it. For
`docker run`, mount a volume at `/home/mcpuser/.lightning-enable` and set the
variable. A saved paid state is not refused for durability, only when its
directory cannot be written.
