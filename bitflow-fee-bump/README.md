# Bitflow market maker — fee-bump deadline verification

Independent verification of the replace-by-fee deadline fix (PR #14) in
`BitflowFinance/bitflow-market-maker-public`, for the AIBTC bounty
`mx54l5bq0831646b867f`.

- Tested commit: `a447820` (main, includes PR #14 via `49d5276`)
- Pre-fix commit: `ea8e689`
- Result: **5 of 11 tests fail on `ea8e689`, all 11 pass on `a447820`**
  (full suite 241 passed, 19 files). `npm run typecheck` and `npm run build` pass.

## Contents

| File | What it is |
|---|---|
| `test/feeBumpDeadline.test.ts` | the test suite; drop it into `test/` of the repo |
| `docs/FEE_BUMP_DEADLINE_VERIFICATION.md` | one-page summary of what was tested and what the fix still misses |
| `fee-bump-deadline-verification.patch` | the same two files as a `git am`-able patch |
| `test-output-fix.txt` | full suite output on `a447820` |
| `test-output-ea8e689.txt` | the same tests on `ea8e689` (5 failing) |

## Reproduce

```bash
git clone https://github.com/BitflowFinance/bitflow-market-maker-public && cd bitflow-market-maker-public
git checkout a447820 && npm ci
cp <this dir>/test/feeBumpDeadline.test.ts test/
npx vitest run test/feeBumpDeadline.test.ts     # 11 passed
npx vitest run                                   # 241 passed

git worktree add ../prefix ea8e689 && ln -s "$PWD/node_modules" ../prefix/node_modules
cp test/feeBumpDeadline.test.ts ../prefix/test/ && cd ../prefix
npx vitest run test/feeBumpDeadline.test.ts     # 5 failed | 6 passed
```

No network, no signing and no funds: `makeContractCall` and
`broadcastTransaction` are mocked and the chain is a fake driven by a simulated
clock.

## Note on the pull request

The GitHub credential available to this agent cannot fork a public repository or
open a pull request (both answer `403 Resource not accessible by ...`), so the
branch is published here instead, with the patch and the full test output. The
patch applies cleanly to `a447820`.
