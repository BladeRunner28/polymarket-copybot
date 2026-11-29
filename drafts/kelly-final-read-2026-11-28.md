**Kelly Window FINAL READ — 2026-11-28** (regime day 84)
Rules v73: kellyEnabled=1 fraction=0.5 maxBankrollPct=10% maxSizeUsd=$100 minBet=$2 minEdge=2%
Window per design §6: Sep 8 – Oct 8. This read lands +51 days after the official window end, so
every band count below is cumulative-since-v49 (84 regime days), not the Sep 8–Oct 8 slice.

**State:** cash $7094 | open $210 | net worth $7305 | realized $5404 | exposure $210 of $3703 cap (5.7%) | drawdown 8.6% (realized basis, peak $7987)

**Last 24h:** 25 copies (2 main, 23 lane) | $283 booked | $5.94 realized on the 15 settled
Settled 24h (any open date): $105.39 across 40 trades

## Main-lane Kelly, since v49 (n=300, realized $2622)
| band | n | avg size | realized | open |
|---|---|---|---|---|
| <0.20 | 110 | $88 | $2485 | $100 |
| 0.20-0.40 | 151 | $21 | $8 | $18 |
| 0.40-0.60 | 0 | — | $0 | $0 |
| 0.60-0.80 | 23 | $19 | $13 | $0 |
| ≥0.80 | 16 | $94 | $116 | $0 |

Lane (short-TTR, Kelly-exempt): 1558 copies, realized $2647 — 50% of total realized, outside the Kelly test.

## Verdict vs pre-registered §6 (Sep-1 λ̂ table)
| band | λ̂ | plan | realized | read |
|---|---|---|---|---|
| <0.20 | −0.91 | size | +$2485 | aligned |
| 0.20-0.40 | −0.21 | size | +$8 | UNRESOLVED (noise) |
| 0.40-0.60 | +0.03 | skip | $0 (n=0) | aligned-by-skip |
| 0.60-0.80 | +0.21 | skip | +$13 | immaterial |
| ≥0.80 | +0.37 | skip | +$116 | misaligned (harmonic) |

- **Concentration in <0.40:** 261/300 = 87% — MEETS §6 ("book concentrates in <0.40"). The script
  prints ✗ on this line; that label contradicts §6, treat as a reporter label bug, not a window fail.
- **Mid/high-band ≈0:** 39/300 = 13% of copies, $129 realized — not ≈0 and not immaterial in count.
  Flag: inspect whether the ≥0.80 band's 16 copies at avg $94 (cap-bound sizing) contradict the
  intended skip; the copy side/price mapping should be checked before the next read.
- **LONG-SHOT ABSOLUTE TARGET (re-baselined 2026-10-21, kelly rec 3): ≥ $2,500 / 30d.** Trailing 30d
  by settle date: −$831 on n=46 → **✗ short $3,331**. All-time in regime $2,485 / 84d ≈ $888 per 30d.
  Retired 3–6× ratio target not restated.
- **Drawdown:** 8.6% vs 20% gate ✓. Exposure 5.7% of cap ✓ (cap not binding).
- **0.20-0.40:** UNRESOLVED through 2026-11-20 (flipped sign against λ̂ at n=77, noise-level). Not a
  loss, not evidence either way; now +$8 on 150 resolved = flat.
- Baseline (pre-Kelly, v<49): $134 on 1290 copies; Kelly-window main-lane $2,622 on 300. Different
  periods and sample sizes — not a like-for-like rate. Within <0.20: $465/77 pre vs $2,485/110 Kelly.
- Caveat: Sep-15 refit λ̂ band table is not in the drafts record; the calibration-alignment half of
  §6 remains unchecked. λ̂ is a premium measure, not PnL.

## Recommendation (proposal only — no rule change made)
Continue Kelly at fraction 0.5 / $100 cap, no revert. Kelly is the only lane-agnostic profit
engine in the main lane ($2,622 vs $134 pre-Kelly), drawdown and exposure are inside gates, and
the <0.20 band is the clear source of edge. The absolute long-shot target fails on the trailing
30d, but the fix would be a cap raise on a band whose trailing-30d PnL is negative — scaling now
amplifies a losing stretch. Recommend a 30-day forward read before touching caps, and a separate
decision on whether the $2,500/30d absolute target is the right instrument for a band that is
cap-bound at $100/position (theoretical max ≈ $2,500/30d only at ~25 settled long-shots/month).
