# Repo audit — bottle-nex/highgarden — 2026-12-23

**Verdict: DROP for adoption (no licence, different venue, no measurable edge to port). One ⚪ concept note.**
Candidate from `copybot-edge-scan` 2026-12-23T20:45Z (1★, TypeScript, 60.6 MB compressed / 106 MB on disk, 603 files).

## What it is

A real product monorepo for **highgarden.trade** — a Solana prediction marketplace whose markets are
**mirrored from Polymarket** with liquidity prefilled so a market needs no maker:

- Rust: an Anchor program, **2,792 LOC** — `place_order, create_market, resolve_market, claim, close_position, close_used_nonce, initialize_config`
- TypeScript: **48,962 LOC** across `apps/{web, server, hedger, mirror, solana, contract}` + `packages/{polymarket-client, polymarket-contracts, database, types}`
- `apps/server`: a Bun service holding a persistent **Polymarket WSS** subscription, subscribing to a tokenId
  **only when a consumer asks and only once (refcount)**, fanning updates out over **Redis pub/sub**, plus an
  authenticated `user` channel for own orders/trades.
- `apps/hedger`: a cross-venue hedger (Polymarket + Solana clients, `db/{cursor,exposure,fill,hedge}`).
- Repo-level README is the **Turborepo + Prisma starter boilerplate** (unedited); the project's actual
  instructions live in `CLAUDE.md` ("use Bun, never Playwright") and `plan.md`.
- **No `LICENSE` file** (`license: null`) → all-rights-reserved, **copy nothing**.
- Activity is sparse: last commits 2026-11-03, 2026-07-08, 2026-06-05 — no test workflow; 13 test/spec-named
  files out of 603.

## Why it isn't a donor for us

1. **It is a competing venue, not a strategy.** Nothing in it claims an edge we could measure; its business is
   prefilled liquidity on Solana. Our lanes (C-200 copy-trading, ML measurement) have no use for the venue.
2. **The transferable engineering is already ours in simpler form.** The refcounted Polymarket WSS
   subscription + fan-out is a version of what `scripts/record-l2.ts` (and the L2 recorder) already does;
   our recorder is the instrument that produced the measured maker credit we run on.
3. **No licence** — read-only in every direction.
4. **No premise to test.** The hedger exists for their own flow; it is not a documented inequality and ships
   no numbers.

## Fit table

| Component | Verdict |
|---|---|
| Solana Anchor market program | ❌ not portable (wrong venue) |
| Polymarket WSS mirror + Redis fan-out (refcounted subs) | ⚪ concept only — we already record L2; their refcount is a nicety, not a gap |
| `apps/hedger` cross-venue hedge logic | ⚪ concept only — no documented edge, no numbers, no licence |
| `packages/polymarket-client`, `polymarket-contracts` | ❌ duplicates our own clients |

**No approval ask** (nothing adoptable). No roadmap card.

## Sources

- Clone `/tmp/audit_20261223/highgarden` (shallow, 2026-12-23); `plan.md` (WSS mirror design),
  `apps/contract/programs/contract/src/instructions/*`, `CLAUDE.md`, `git ls-files` LOC counts
- `gh api repos/bottle-nex/highgarden` → `license: null`, `size 60609` KB, homepage `https://highgarden.trade`
