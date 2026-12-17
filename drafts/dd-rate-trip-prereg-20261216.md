# Pre-registration — drawdown-RATE trip (vs our level cap) + scanner placeholder guard

**Status: PROPOSED, not applied. Nothing in any RuleSet, gate or scanner changed.**
**Raised off** `drafts/asset-audit-kalshi-trading-bot-20261216.md` (the `RiskGuard` design, read-only).
**Date:** 2026-12-16 · **Lane:** A (touches admission/risk) — measurement first, per standing rule.

Dashboard: http://192.168.1.10:3013/drafts/dd-rate-trip-prereg-20261216

---

## 1. Drawdown-RATE trip

**What we have.** A realized-drawdown **level** cap: 20% of the lane's principal (`DD realized 11.1%
vs cap 20` at the 12-16 tuning review). A level cap cannot distinguish a slow bleed from a cliff.

**What the reference does.** `MohfezRahman/kalshi-trading-bot :: RiskGuard` trips on **rate**: total
portfolio value falls >15% inside one hour → cancel every open order and market-exit every position.
It gates its "ghost trigger" so it can only fire on a live WebSocket, never on a REST fallback.

**Hypothesis.** A rate trip fires rarely and, when it fires, the legs it would have stopped are
net-negative from that point on — i.e. it is not just a level cap arriving sooner.

**Decision rule (must hold, all three, or this is not pursued):**
1. **It can be priced.** In our own book history the trip fires at least **N ≥ 10** times. Below that
   the sample cannot distinguish the trip from luck and the item is DROPPED, not re-scoped.
2. **It improves.** Net-of-fee PnL over the affected windows beats the status quo (the level cap
   alone) by more than the trip's own measurement noise — one-sided, same bootstrap procedure as the
   other lane reads.
3. **It does not fire during normal weather.** Over the whole history the false-fire rate is
   reported explicitly: every fire whose following window would have been profitable is a cost, and
   it is counted, not hidden.

**What would refute it:** fewer than 10 fires (cannot be priced); or the counterfactual windows after
a fire are profitable on net (the trip costs money); or the estimated effect's CI includes zero.

**Not proposed here:** any specific threshold, window, or flatten-vs-halt action. Those are chosen
only after (1) passes.

## 2. Scanner placeholder-key guard

A scanner that holds a template-shaped API key should say **UNAVAILABLE**, not fail or silently
return zero rows — the same contract our X/Reddit sources already implement by hand. Candidate:
assert at collector start that every credential is non-empty and does not match a known template
value; otherwise emit the typed UNAVAILABLE status.

**Decision rule:** ship only if at least one live collector currently passes through a
template-shaped value without saying so. **Refute:** every credential surface already fails loud (in
which case the guard is dead code and gets dropped).

---

**Nothing here is applied, queued as a live rule, or priced.** Step 1 is a read-only measurement of
our own book; if it fails rule (1) the item dies here.
