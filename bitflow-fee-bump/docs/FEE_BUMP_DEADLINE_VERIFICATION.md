# Fee-bump deadline: independent verification (PR #14)

**Tested commit:** `a447820` (main, includes PR #14 via `49d5276`).
**Pre-fix commit:** `ea8e689` (main before PR #14).
**Tests:** `test/feeBumpDeadline.test.ts` — 11 cases, no network, no signing, no funds.

## What the tests drive

Every case runs the real `submitWithConfirmation` → sign → broadcast path for each
call shape the kit sends, against a simulated chain clock, with
`makeContractCall` / `broadcastTransaction` stubbed and `fetchJson` replaced by a
fake chain:

| Flow | Call builder | Signer path |
|---|---|---|
| add-liquidity | `buildAddLiquidityCall` | `broadcastLiquidity` (stacks-tx-v7) |
| swap | `buildSwapCall` | `signAndBroadcast` (stacks-tx-v6) |
| small withdrawal | `buildWithdrawLiquidityCall`, 1 bin | `broadcastLiquidity` |
| large withdrawal | `buildWithdrawLiquidityCall`, 40 bins × 250 DLP | `broadcastLiquidity` |

Each flow is pushed through the original plus **all three** fee bumps (0.05 →
0.075 → 0.1125 → 0.15 STX) and asserted to hold all of:

* every signature carries `deadline = floor(sign time / 1000) + TX_DEADLINE_SECONDS`;
* the deadline is strictly in the future at the moment of signing, and strictly
  later on each bump than on the previous one;
* `nonce`, amounts, slippage bounds (`min-x`/`min-y`/`min-dlp`), post-conditions
  and post-condition mode are byte-identical across the original and every bump;
* the fee sequence and the `MAX_TX_FEE_USTX` clamp are exactly as documented.

Also covered: the original confirming while a bump is in flight (the resubmit
throws on the used nonce and the recheck returns the success), a status-lookup
failure, cap exhaustion, a base fee above the cap, and clock skew in both
directions. Every case asserts a **single** terminal outcome and the exact number
of broadcasts — no duplicate terminal state, no attempt after the result.

## Red before, green after

```
ea8e689  Tests  5 failed | 6 passed (11)
a447820  Tests  11 passed (11)          (full suite: 241 passed, 19 files)
```

The five that fail on `ea8e689` are exactly the ones the fix addresses: the four
flows above plus "a chain clock behind the host is harmless". On the old code the
builders stamp one deadline at prepare time (`deadline()` in `liquidity.ts` /
`swap.ts`) and `signAndBroadcast` re-signs `call.functionArgs` unchanged, so every
bump carries a deadline that has already passed. The six that pass on both cover
behaviour the fix does not touch (terminal outcomes, the cap, the skew-ahead case).

`npm test`, `npm run typecheck` and `npm run build` all pass on `a447820`.

## Does the problem recur on a larger withdrawal?

**No.** The re-stamp is applied by one shared path (`withFreshDeadline` called from
both `broadcastLiquidity` and `signAndBroadcast`) using `call.deadlineArgIndex`,
and the deadline is the **trailing** argument of `buildWithdrawLiquidityCall`
regardless of how many bins the withdrawal covers. A 40-bin withdrawal signs the
same 40 positions on every bump with a fresh deadline; the bin list and the
`min-x`/`min-y` totals do not move. The earlier recurrence was the pre-fix
behaviour, where the single prepare-time deadline expired during the confirmation
window whatever the size of the withdrawal.

## What the fix still misses (three findings)

1. **The deadline TTL equals the confirmation window.** Defaults are
   `TX_DEADLINE_SECONDS = 120` and `TX_CONFIRMATION_TIMEOUT_MS = 120000`, so the
   original's deadline expires at the exact moment the kit decides to bump. A tx
   mined in the gap between the window ending and the bump landing is rejected by
   the router (`ERR_DEADLINE_PASSED`, `u5009`) while the bump supersedes it — the
   fee is paid for an aborted transaction. `test/feeBumpDeadline.test.ts` pins the
   coupling and shows the abort. A deadline strictly longer than the confirmation
   window (e.g. `2 × TX_CONFIRMATION_TIMEOUT_MS`) would let a late-mined original
   execute instead of aborting.
2. **Wall-clock skew is uncompensated.** `txDeadline()` is local `Date.now()` +
   TTL. If the host clock lags the chain by more than the TTL, every signature —
   original and bumps — is already expired when it is mined, and the kit burns the
   whole fee ladder. Reading the chain tip's `burn_block_time` once per tick and
   applying the offset would make the deadline robust to host clock drift.
3. **A status lookup failure is indistinguishable from "pending".**
   `getTransaction` swallows every error and returns `null`, so a sustained RPC
   outage makes `pollOutcome` treat the tx as pending for the full window and then
   bump three times. The result is a reported `timeout` for a transaction that may
   well be mined, plus fees spent on replacements. Distinguishing "not found yet"
   (404) from a transport error (hold the window, do not bump) would avoid it.

Cap behaviour is correct: `MAX_TX_FEE_USTX` clamps the first broadcast, and
`bumped <= fee` stops with `timeout_max_fee` without a duplicate outcome.
