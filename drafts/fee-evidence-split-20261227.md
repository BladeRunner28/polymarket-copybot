# Fee evidence split — is the C-200 fee an OBSERVED venue rate or a MODELLED proxy?

Run: backlog worker, 2026-12-27 20:xx CST. Item: approved inbox rec `rec-30732f35195a`
(approved 2026-12-27T06:29:28Z, lane R, read-only). Instrument: `scripts/fee-evidence-split.py`
(`--selftest` 9/9, `--sample N`, `--json`). Artifact: `data/fee-evidence-split.json`.

## Premise corrected first

The rec asked to ADD a fee-evidence bit (`feeEvidence = venue | model`) per leg and backfill
existing rows as `model`. **The bit already exists**: `PaperTrade.feeBasis` carries exactly that
distinction (`venue` = the rate came from the venue's published `feeSchedule.rate`;
`proxy[:category]` = the slug-keyword proxy in `src/lib/scoring/price-edge.ts`; `unfilled` = no
fill, no fee), stamped since the 2026-12-06 fee booking. Nothing was added, nothing backfilled.
What no instrument printed was the **split** — every headline C-200 fee number is one blended
figure over two populations whose bases are not the same claim.

## Measured (prisma/dev.db mode=ro; level = one deduped leg; clock = openedAt; population =
isDemo=0 closed+resolved, dedupe = first leg per (bot,wallet,market,outcome))

### A. C-200 (BANKROLL_200) 2,992 settled legs, opened 2026-07-15 .. 2026-12-27 (UTC)

| basis | legs | %legs | notional | gross | fee $ | fee/notional | net | net ROI | fee share | median net | ex-top-10 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| OBSERVED (venue) | 2,194 | 73.3% | 24,674.07 | +5,723.31 | 938.75 | 3.80% | +4,784.56 | +19.4% | 75.0% | -0.44 | -1,962.56 |
| MODELLED (proxy) | 627 | 21.0% | 8,061.68 | -144.23 | 313.56 | 3.89% | -457.79 | -5.7% | 25.0% | -0.36 | -1,315.84 |
| unfilled (no fee) | 171 | 5.7% | 1,670.17 | 0.00 | 0.00 | 0.00% | 0.00 | 0.0% | 0.0% | 0.00 | 0.00 |

Both populations are concentration-dominated (median net is negative, ex-top-10 negative) — the
positive OBSERVED aggregate is not an edge, it is the v49-67 era's tails.

### A2. By rule-set era (era = DecisionJournal.ruleSetVersion)

| era | OBSERVED | MODELLED | unfilled | legs |
|---|---|---|---|---|
| <v49 | 672 | 1 | 0 | 673 |
| v49-67 | 1,186 | 0 | 0 | 1,186 |
| v68-80 | 336 | 584 | 151 | 1,071 |
| v81+ | 0 | 42 | 20 | 62 |

**The current live flow is 100% modelled**: every C-200 leg booked since v81 (42 legs, $225.77
notional, $8.29 fee) carries a keyword-proxy rate; the venue capture never covered those slugs.

### C. C-200 fill-confirmed only (fillStatus='filled'), 549 legs

| basis | legs | %legs | notional | gross | fee $ | fee/notional | net | net ROI | fee share |
|---|---|---|---|---|---|---|---|---|---|
| OBSERVED | 284 | 51.7% | 4,382.42 | -916.16 | 184.22 | 4.20% | -1,100.38 | -25.1% | 67.9% |
| MODELLED | 265 | 48.3% | 2,602.49 | -115.00 | 87.11 | 3.35% | -202.11 | -7.8% | 32.1% |

### B. STANDARD (context), 3,900 legs: OBSERVED 3,732 (95.7%, fee $949.96, 2.10% of notional),
MODELLED 168 (4.3%, fee $61.07, 3.34%).

### D. Basis integrity
- 144 of 5,926 venue-stamped legs (98 slugs) are NOT in the committed 4,318-slug capture:
  all rate 0.0, fee $0.00 → the OBSERVED claim cannot be re-verified from the artifact, but no
  fee dollar depends on it.
- 0 of 795 modelled legs could be upgraded from the committed capture today (the 11-20 capture
  covered the training export's markets, not the C-200 sports/dota2 slugs).

### E. Venue-truth sample on the MODELLED population (`--sample 100`, seeded, keyless gamma,
fetched 2026-12-28T02:11Z)
- 100 of 718 distinct modelled slugs requested, 100 answered, 0 errors.
- **97/100 slugs carry a venue rate EQUAL to the modelled rate.** feeType: sports_fees_v3 96,
  crypto_fees_v2 2, tech_fees 1, culture_fees 1.
- 3 disagreements, ALL over-charges by the proxy: btc-updown-1d-1796490000 modelled 0.07 venue
  0.01 (crypto_fees_v2, -$0.42); will-the-odyssey… modelled 0.05 venue 0.01 (culture_fees,
  -$0.31); will-ethereum-dip-to-1500-by-december-31-2026-865-787 modelled 0.07 venue 0.01
  (crypto_fees_v2, -$0.33).
- Re-priced at venue truth the 109 sampled legs' booked fee $48.38 would be **-2.19%** (a
  conservative over-charge, not an under-charge).

## Verdict
Nothing applied, no rule/size/threshold/gate/settlement/fee-input touched. The C-200 fee is
3.80% of notional on observed rates vs 3.89% on modelled — the blend does not move the number
much, but a quarter of C-200 fee dollars (and 100% of the live v81+ era) rest on a rate the
venue never confirmed. Measured where it could be checked: the proxy agrees 97/100 and errs
conservatively when it does not. Next step if wanted: capture venue truth for the 718 modelled
slugs (same instrument, `--from-export` has no C-200 slug mode today) then re-stamp via the
existing backfill — that is a ledger write and its own step.
