// Independent verification of the replace-by-fee deadline fix (PR #14).
//
// Every scenario drives the *real* submitWithConfirmation -> sign -> broadcast
// path for one of the four call shapes the kit sends (add-liquidity, swap, a
// small withdrawal, a large withdrawal) against a simulated chain clock, with
// signing and broadcasting mocked. Nothing is broadcast and no network is used.
//
// The property under test: every signature must carry
//   deadline = floor(sign time / 1000) + CONFIG.TX_DEADLINE_SECONDS
// and nothing else about the call may move between the original and its bumps
// (nonce, amount, slippage bounds, post-conditions, fee cap).
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import * as v6 from '@stacks/transactions';
import * as v7 from 'stacks-tx-v7';
import { CONFIG } from '../src/config';
import { buildAddLiquidityCall, buildWithdrawLiquidityCall, broadcastLiquidity, poolRef } from '../src/liquidity';
import { buildSwapCall } from '../src/swap';
import { signAndBroadcast, submitWithConfirmation } from '../src/wallet';

interface CapturedSign {
  atMs: number;
  args: unknown[];
  nonce: number;
  fee: bigint;
  postConditions: string;
  postConditionMode: string;
}

const ser = (value: unknown): string =>
  JSON.stringify(value, (_k, v) => (typeof v === 'bigint' ? v.toString() : v));

const signs: CapturedSign[] = [];
let txCounter = 0;
// txid -> the deadline (seconds) the signature carried, so the simulated chain
// can reject a call whose deadline has already passed.
const deadlineOf = new Map<string, number>();

const deadlineFrom = (args: unknown[]): number | undefined => {
  const text = ser(args[args.length - 1]);
  const m = /"type":10,"value":\{"type":1,"value":"(\d+)"/.exec(text);
  return m ? Number(m[1]) : undefined;
};

let lastSign: CapturedSign | null = null;

let latestTx = '';
const mintTxId = (): string => {
  const txid = (++txCounter).toString(16).padStart(64, '0');
  latestTx = txid;
  const deadline = lastSign ? deadlineFrom(lastSign.args) : undefined;
  if (deadline !== undefined) deadlineOf.set(txid, deadline);
  return txid;
};

const capture = (opts: {
  functionArgs: unknown[];
  nonce?: number;
  fee?: bigint;
  postConditions?: unknown;
  postConditionMode?: unknown;
}): Record<string, never> => {
  const sign: CapturedSign = {
    atMs: Date.now(),
    args: opts.functionArgs,
    nonce: Number(opts.nonce),
    fee: BigInt(opts.fee ?? 0),
    postConditions: ser(opts.postConditions ?? []),
    postConditionMode: String(opts.postConditionMode ?? ''),
  };
  signs.push(sign);
  lastSign = sign;
  return {};
};

vi.mock('stacks-tx-v7', async () => {
  const actual = await vi.importActual<typeof import('stacks-tx-v7')>('stacks-tx-v7');
  return {
    ...actual,
    makeContractCall: async (opts: never) => capture(opts),
    broadcastTransaction: async () => ({ txid: mintTxId() }),
  };
});

vi.mock('@stacks/transactions', async () => {
  const actual = await vi.importActual<typeof import('@stacks/transactions')>('@stacks/transactions');
  return {
    ...actual,
    makeContractCall: async (opts: never) => capture(opts),
    broadcastTransaction: async () => ({ txid: mintTxId() }),
  };
});

// The chain: status polls answer from `chain.status`, or "pending" by default.
// With `chain.enforceDeadline` a call whose deadline is behind chain time is
// mined as an abort, which is what the routers do (ERR_DEADLINE_PASSED, u5009).
const chain = {
  status: new Map<string, string>(),
  fail: false,
  enforceDeadline: false,
  skewS: 0,
};
const POLL_STEP_MS = 61_000;

vi.mock('../src/stacks', async () => {
  const actual = await vi.importActual<Record<string, unknown>>('../src/stacks');
  return {
    ...actual,
    fetchJson: async (url: string) => {
      // The chain's own clock is read at the moment of the read, before the
      // simulated poll interval moves the wall clock on.
      const chainNow = Math.floor(Date.now() / 1000) + chain.skewS;
      vi.setSystemTime(Date.now() + POLL_STEP_MS);
      if (chain.fail) throw new Error('ECONNRESET');
      const id = /0x([0-9a-f]{64})/.exec(url)?.[1] ?? '';
      // A superseded tx is dropped by replace-by-fee, not mined.
      if (id !== latestTx) return { tx_status: 'dropped_replace_by_fee' };
      const forced = chain.status.get(id);
      if (forced) return { tx_status: forced };
      if (chain.enforceDeadline) {
        const deadline = deadlineOf.get(id);
        if (deadline !== undefined && deadline < chainNow) return { tx_status: 'abort_by_response' };
      }
      return { tx_status: 'pending' };
    },
  };
});

const POOL = 'SM1FKXGNZJWSTWDWXQZJNF7B5TV5ZB235JTCXYXKD.dlmm-pool-sbtc-usdcx-v-1-bps-10';
const SIGNER = 'SP15VM42Q85WEKQFW9NQDKKCFNJF2NG2VBTPR6CBR';
const T0 = Date.UTC(2026, 10, 19, 12, 0, 0);
const NONCE = 7;
const saved = { ...CONFIG };

const expectedDeadline = (signAtMs: number): number =>
  Math.floor(signAtMs / 1000) + CONFIG.TX_DEADLINE_SECONDS;

const pool = () => poolRef(POOL, CONFIG.BASE_TOKEN_CONTRACT, CONFIG.QUOTE_TOKEN_CONTRACT);

const addCall = () =>
  buildAddLiquidityCall(
    pool(),
    [
      { binId: 500, offset: 0, xAmount: BigInt(100_000), yAmount: BigInt(50_000), minDlp: BigInt(1), maxXFee: BigInt(0), maxYFee: BigInt(0) },
    ],
    SIGNER,
    {
      activeBinTolerance: { maxDeviation: 2, expectedSignedBinId: 0 },
      deadline: Math.floor(T0 / 1000) + CONFIG.TX_DEADLINE_SECONDS,
    },
  );

const swapCall = () =>
  buildSwapCall(
    {
      poolContract: POOL,
      xToken: CONFIG.BASE_TOKEN_CONTRACT,
      yToken: CONFIG.QUOTE_TOKEN_CONTRACT,
      amountIn: BigInt(1_000_000),
      minReceived: BigInt(900_000),
      xForY: true,
      maxSteps: 10,
      deadline: Math.floor(T0 / 1000) + CONFIG.TX_DEADLINE_SECONDS,
    },
    SIGNER,
  );

const withdrawCall = (bins: number, amountPerBin: bigint) =>
  buildWithdrawLiquidityCall(
    pool(),
    Array.from({ length: bins }, (_, i) => ({
      binId: 500 + i,
      amount: amountPerBin,
      minX: amountPerBin / BigInt(2),
      minY: amountPerBin / BigInt(2),
    })),
    SIGNER,
    { deadline: Math.floor(T0 / 1000) + CONFIG.TX_DEADLINE_SECONDS },
  );

// The deadline is the trailing (optional uint) of every call shape. Read it by
// position so this file also runs against the pre-fix tree, which has no
// deadlineArgIndex marker.
const deadlineIndex = (call: { functionArgs: unknown[] }): number => call.functionArgs.length - 1;

const withoutDeadline = (args: unknown[], idx: number): string =>
  ser(args.filter((_, i) => i !== idx));

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] });
  vi.setSystemTime(T0);
  signs.length = 0;
  lastSign = null;
  latestTx = '';
  deadlineOf.clear();
  chain.status.clear();
  chain.fail = false;
  chain.enforceDeadline = false;
  chain.skewS = 0;
  Object.assign(CONFIG, {
    SIGNER_KEY: 'stubbed-signing',
    TX_DEADLINE_SECONDS: 120,
    TX_CONFIRMATION_TIMEOUT_MS: 120_000,
    TX_POLL_INTERVAL_MS: 1,
    TX_MAX_FEE_BUMPS: 3,
    TX_FEE_BUMP_MULTIPLIER: 1.5,
    MAX_TX_FEE_USTX: 150_000,
  });
});

afterEach(() => {
  vi.useRealTimers();
  Object.assign(CONFIG, saved);
});

// Shared assertions: original + three bumps, a fresh deadline on every
// signature, and nothing else about the call moving.
const expectOriginalPlusThreeBumps = (
  call: { functionArgs: unknown[]; postConditions: unknown[] },
  res: { ok: boolean; status: string; fee: bigint; bumps: number },
  cv: typeof v6 | typeof v7,
): void => {
  const idx = deadlineIndex(call);
  expect(res).toMatchObject({ ok: false, status: 'timeout', bumps: 3, fee: BigInt(150_000) });
  expect(signs).toHaveLength(4);
  expect(signs.map((s) => s.fee)).toEqual([50_000n, 75_000n, 112_500n, 150_000n]);
  for (const s of signs) {
    expect(s.args[idx]).toEqual(cv.someCV(cv.uintCV(expectedDeadline(s.atMs))));
    // Deadline strictly in the future at the moment of signing.
    expect(expectedDeadline(s.atMs)).toBeGreaterThan(Math.floor(s.atMs / 1000));
    // Nonce, amounts, slippage bounds, post-conditions and mode never move.
    expect(s.nonce).toBe(NONCE);
    expect(withoutDeadline(s.args, idx)).toBe(withoutDeadline(call.functionArgs, idx));
    expect(s.postConditions).toBe(ser(call.postConditions));
  }
  // A superseded signature's deadline is behind the next signature's, which is
  // the whole point: the old code re-sent a deadline fixed at prepare time.
  for (let i = 1; i < signs.length; i++) {
    expect(expectedDeadline(signs[i].atMs)).toBeGreaterThan(expectedDeadline(signs[i - 1].atMs));
  }
};

describe('add-liquidity', () => {
  it('signs a fresh deadline on the original and all three fee bumps', async () => {
    const call = addCall();
    const res = await submitWithConfirmation(
      (fee) => broadcastLiquidity(call, { address: SIGNER, nonce: NONCE, fee }),
      BigInt(50_000),
      'add-liquidity',
    );
    expectOriginalPlusThreeBumps(call, res, v7);
  });
});

describe('swap', () => {
  it('signs a fresh deadline on the original and all three fee bumps', async () => {
    const call = swapCall();
    const res = await submitWithConfirmation(
      (fee) => signAndBroadcast(call, { address: SIGNER, nonce: NONCE, fee }),
      BigInt(50_000),
      'swap',
    );
    expectOriginalPlusThreeBumps(call, res, v6);
  });
});

describe('withdrawals', () => {
  it('a small withdrawal (one bin) signs a fresh deadline on every bump', async () => {
    const call = withdrawCall(1, BigInt(1_000));
    const res = await submitWithConfirmation(
      (fee) => broadcastLiquidity(call, { address: SIGNER, nonce: NONCE, fee }),
      BigInt(50_000),
      'withdraw-small',
    );
    expectOriginalPlusThreeBumps(call, res, v7);
  });

  it('a large withdrawal (40 bins) signs a fresh deadline on every bump', async () => {
    const call = withdrawCall(40, BigInt(250_000_000));
    const res = await submitWithConfirmation(
      (fee) => broadcastLiquidity(call, { address: SIGNER, nonce: NONCE, fee }),
      BigInt(50_000),
      'withdraw-large',
    );
    expectOriginalPlusThreeBumps(call, res, v7);
    // The bin list itself is intact: 40 positions, and the deadline is still the
    // trailing argument (a multi-bin withdrawal does not shift it).
    const list = ser(signs[0].args[0]);
    expect((list.match(/"bin-id"/g) ?? []).length).toBe(40);
    expect(deadlineIndex(call)).toBe(call.functionArgs.length - 1);
  });
});

describe('terminal outcomes', () => {
  it('the original confirming while a bump is in flight yields one success', async () => {
    const call = swapCall();
    let attempt = 0;
    let firstTxId = '';
    const res = await submitWithConfirmation(
      async (fee) => {
        attempt += 1;
        if (attempt === 2) {
          // The original landed in the gap, so the resubmit hits a used nonce.
          chain.status.set(firstTxId.replace(/^0x/, ''), 'success');
          throw new Error('nonce already used');
        }
        firstTxId = await signAndBroadcast(call, { address: SIGNER, nonce: NONCE, fee });
        return firstTxId;
      },
      BigInt(50_000),
      'swap-rbf-race',
    );
    expect(res).toMatchObject({ ok: true, status: 'success', bumps: 1 });
    expect(res.txId).toBe(firstTxId);
    // One signature (the resubmit threw before signing) and no attempt after the
    // terminal outcome.
    expect(signs).toHaveLength(1);
  });

  it('a status lookup failure is treated as pending and still yields one outcome', async () => {
    chain.fail = true;
    const call = swapCall();
    const res = await submitWithConfirmation(
      (fee) => signAndBroadcast(call, { address: SIGNER, nonce: NONCE, fee }),
      BigInt(50_000),
      'swap-rpc-down',
    );
    expect(res).toMatchObject({ ok: false, status: 'timeout', bumps: 3 });
    expect(signs).toHaveLength(4);
  });

  it('cap exhaustion stops at the cap without a duplicate outcome', async () => {
    Object.assign(CONFIG, { MAX_TX_FEE_USTX: 60_000 });
    const call = swapCall();
    const res = await submitWithConfirmation(
      (fee) => signAndBroadcast(call, { address: SIGNER, nonce: NONCE, fee }),
      BigInt(50_000),
      'swap-cap',
    );
    expect(res).toMatchObject({ ok: false, status: 'timeout_max_fee', fee: BigInt(60_000), bumps: 1 });
    expect(signs.map((s) => s.fee)).toEqual([50_000n, 60_000n]);
  });

  it('a base fee above the cap is clamped on the first broadcast', async () => {
    Object.assign(CONFIG, { MAX_TX_FEE_USTX: 60_000 });
    const call = swapCall();
    const res = await submitWithConfirmation(
      (fee) => signAndBroadcast(call, { address: SIGNER, nonce: NONCE, fee }),
      BigInt(999_999),
      'swap-clamp',
    );
    expect(signs[0].fee).toBe(60_000n);
    expect(res.fee).toBe(60_000n);
  });
});

describe('the deadline window versus the confirmation window', () => {
  it('a tx mined just after the confirmation window is already past its deadline', async () => {
    // The kit waits TX_CONFIRMATION_TIMEOUT_MS for a tx and then re-sends it. If
    // that wait is at least the deadline TTL, a tx that lands in the gap is mined
    // as ERR_DEADLINE_PASSED while the bump supersedes it: the fee is spent on an
    // abort. This is the residual the per-sign re-stamp does not remove.
    expect(CONFIG.TX_DEADLINE_SECONDS * 1000).toBeLessThanOrEqual(CONFIG.TX_CONFIRMATION_TIMEOUT_MS);
    chain.enforceDeadline = true;
    const call = swapCall();
    const res = await submitWithConfirmation(
      (fee) => signAndBroadcast(call, { address: SIGNER, nonce: NONCE, fee }),
      BigInt(50_000),
      'swap-slow-chain',
    );
    // The original is mined (late) as an abort rather than pending.
    expect(res.status).toBe('abort_by_response');
    expect(res.ok).toBe(false);
  });
});

describe('clock skew between wall time and chain time', () => {
  it('a chain clock ahead of the host rejects every signature: the fix cannot compensate', async () => {
    // The kit stamps deadline = local wall clock + TTL. A host clock behind the
    // chain by more than the TTL produces a deadline that has already passed, so
    // the original and every bump are mined as ERR_DEADLINE_PASSED.
    chain.enforceDeadline = true;
    chain.skewS = CONFIG.TX_DEADLINE_SECONDS + 30;
    const call = swapCall();
    const res = await submitWithConfirmation(
      (fee) => signAndBroadcast(call, { address: SIGNER, nonce: NONCE, fee }),
      BigInt(50_000),
      'swap-skewed-clock',
    );
    expect(res).toMatchObject({ ok: false, status: 'abort_by_response', bumps: 0 });
    // The signature is still "fresh" by wall clock; only the chain disagrees.
    expect(deadlineFrom(signs[0].args)).toBe(expectedDeadline(signs[0].atMs));
    expect(signs).toHaveLength(1);
  });

  it('a chain clock behind the host is harmless', async () => {
    chain.enforceDeadline = true;
    chain.skewS = -CONFIG.TX_DEADLINE_SECONDS;
    const call = swapCall();
    const res = await submitWithConfirmation(
      (fee) => signAndBroadcast(call, { address: SIGNER, nonce: NONCE, fee }),
      BigInt(50_000),
      'swap-lagging-chain',
    );
    expect(res).toMatchObject({ ok: false, status: 'timeout', bumps: 3 });
    expect(signs).toHaveLength(4);
  });
});
