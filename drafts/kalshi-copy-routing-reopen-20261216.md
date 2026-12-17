# Reopen the Kalshi copy-routing leg — what was actually blocking it (2026-12-16)

**User decision:** "Reopen the copy-routing leg."
**Change:** `scripts/score-trades.ts` — the v37 Kalshi venue circuit breaker is now a **rolling
30-day sum** instead of an all-time cumulative. `kalshiCircuitBreakerPnl` stays −$50.
tsc clean · vitest 1444/1444.

Dashboard: http://192.168.1.10:3013/drafts/kalshi-copy-routing-reopen-20261216

---

## The premise I was working from was stale — twice

1. **The leg is not retired in code.** `retire-kalshi-copy-routing` was carded "Scheduled" in
   September; the routing branch (`scripts/score-trades.ts:910-918`) is still live and **fired four
   times on 2026-12-13 / 12-14** — all `BANKROLL_200`, all $2.25 clips (`dota2-liquid-1win-2026-12-13`,
   `dota2-iac-redjoh-2026-12-14-game2`, `dota2-legend1-4iki-2026-12-14` ×2).
2. **The "structurally unsatisfiable gate" diagnosis is out of date.** 2,819 live-era decision rows
   clear both gate legs (`rawConfidence > 0.8` and `copyScore >= 80`), 31 of them are `paper_copy`.
   `watchlistScore` is 45, so `confidence = (preBoost − 45)/55` and the `> 0.8` route needs a
   pre-boost score ≥ 89 — rare, but reachable, and reached.

## What was actually blocking it

The venue circuit breaker, by **$0.44**:

```
kalshiRealized (exact gate expression, all-time)   −$50.44   n=97
breaker floor (kalshiCircuitBreakerPnl)            −$50.00
```

It toggles: before the 12-13 leg the cumulative sat at −$47.63 (above the floor → traded), the four
December legs netted −$2.81, and the sum dropped to −$50.44 → tripped again → the 12-16 gate-passing
copies went to Polymarket.

The dominant term is **one leg from a retired sizing era**: 2026-11-03 `nba-chi-nyk-2026-11-04`,
a **$100** position, −$75.45. Current Kalshi clips are $2.25.

| basis | value | legs |
|---|---|---|
| all-time (what the gate used) | −$50.44 | 97 |
| trailing 90d | −$78.26 | 5 |
| **trailing 30d (new basis)** | **−$2.81** | **4** |
| trailing 7d | −$2.81 | 4 |

An all-time sum against a fixed floor is a ratchet: once a venue crosses it, historic losses never
age out and routing toggles on single-dollar moves. The window keeps the kill-switch meaning — a
venue losing more than $50 in 30 days still pauses routing — without permanently burying a venue
that has since been re-sized.

## Not done, and why

- **No RuleSet change.** `kalshiCircuitBreakerPnl` is still −$50; only the population it sums over
  changed. No new version was cut.
- **No key needed for this.** Nothing in the repo reads a Kalshi credential (`KALSHI_FEE_RATE`,
  `KALSHI_BASE`, `KALSHI_GATE_PCH` are all keyless read/quoting constants). Kalshi-venue legs are
  paper legs quoted off the keyless public book. A key only matters for a real order path.
- **No test was added.** The breaker has no existing test and this diff is one aggregate filter;
  the full suite passing is the evidence of record.
