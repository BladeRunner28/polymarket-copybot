# Modelled-fee venue capture — the 761 proxy-rate slugs, asked of the venue (2026-12-30)

**Card:** `paper-ledger-fee-fidelity` (open line 2026-12-27: "the venue-rate capture for the 718 modelled
slugs — capture-fee-schedules.ts has no C-200 slug mode"). **Lane B, measurement only.** Nothing restamped,
no rule, size, gate, threshold, ledger row or training-export input touched.

## Basis (printed with every figure)

- **population:** `PaperTrade isDemo=0, feeBasis='proxy'` (the legs whose fee rate is the slug-keyword
  proxy, not a published venue rate). Delta measured on the **deduped settled book** (status closed/resolved,
  dedupe = first leg per bot|wallet|market|outcome).
- **level:** one deduped leg (slug-level agreement printed beside it).
- **clock:** `openedAt` for legs; `fetchedAt` for venue reads (2026-12-30T15:04Z, keyless gamma
  `/markets/slug/<slug>`).
- **fee law:** `fee = cost * rate * (1 - p)` (`src/lib/fee.ts`).

## What was captured

`scripts/modelled-fee-venue-capture.py` (11 self-test arms) → `data/modelled-fee-truth.jsonl`
(761 rows, append-only, resumable) + `data/modelled-fee-truth-report.json`.

- 761 modelled slugs in the book today (grew from the 718 the 12-27 sample named); 750 answered 200,
  11 × 404 (market gone — recorded as **unknown, never as a zero rate**).
- Output path is **guarded**: writing to `data/fee-schedules.jsonl` is refused — a re-capture of the
  11-20 file would restamp ~4,389 historical (slug, rate) pairs at today's tiers (hazard noted 12-28).

## Result (settled modelled book, 812 legs / 734 slugged + 7 blank-slug legs, booked fee $377.74, both lanes)

| arm | value |
|---|---|
| venue answers (settled slugs) | 722 with a published rate · 2 answered 200 with **no** feeSchedule (unknown) · 10 × 404 · 0 fetch errors |
| slug agreement | **703/722 = 97.4%** equal to the stamped modelled rate; 19 disagree |
| leg agreement | 766 equal / 23 disagree |
| fee delta at venue truth | **−$24.44** on 23 legs = **−6.47%** of the $377.74 booked modelled fee |
| concentration | median leg −$0.42 · ex-top-10 **−$22.17** · top-10 legs carry 85.4% of \|delta\| |
| C-200 only | 644 legs / 624 slugs, 624 answered, 9 disagree, **−$17.87** of $316.67 booked modelled fee |
| STANDARD only | 168 legs / 155 slugs, 143 answered, 14 disagree, −$6.58 of $61.07 |

**Direction of the disagreements** (stamped → venue, era cut 2026-11-20T23:59Z):

- `0.07→0.01` (crypto_fees_v2) **post-cut 10 legs −$17.58** ← the whole class; `pre-cut` 3 legs −$2.10
- `0.04→0.05` (politics_elections_fees) post-cut 1 leg **−$2.81** (proxy under-charged); pre-cut 1 leg +$0.03
- `0.05→0.01` pre-cut 5 legs −$1.39; post-cut 1 leg −$0.15
- `0.04→0.01` pre-cut 2 legs −$0.44

Biggest slugs: `will-bitcoin-reach-65k-in-november-2026-from-november-18` −$11.64 (2 legs),
`will-josh-shapiro-win-the-2028-democratic-presidential-nomination-977` −$2.81, `will-bitcoin-dip-to-40k-december-7-13-2026` −$2.17.

**Era caveat:** gamma publishes TODAY's schedule. A pre-cut leg's stamp may be era-correct even where today's
published rate differs (that question is the pending rec-03400ce513b2); the pre-cut disagreement is $3.90 of
the $24.44 and is reported separately, never folded in.

## Prospective exposure (is this still happening?)

Settled legs opened in the last 14 days (clock 2026-12-30): 147 proxy-stamped → 146 stamped 0.05 against
venue `sports_fees_v3` 0.05 (**agree**), 1 stamped 0.07 against `crypto_fees_v2` 0.01. So the live stream is
~99% correct and the proxy errs only on the rare crypto leg (~1 per 14 days, ~$0.15–0.5 per leg).

## Verdict

**No change proposed.** The corrected sum is $24.44 lifetime across the whole modelled book (ex-top-10 $22.17),
below the $25 materiality bar this card's own 12-28 predecessor set, and the forward exposure is ~1 leg per
14 days. Re-open condition: if the crypto share of the proxy-stamped stream exceeds 5% of legs, or the
cumulative delta passes $25, propose the Lane A proxy-rate change (crypto 0.07 → 0.01 post-2026-11-20)
and the re-stamp of the disagreeing legs.

## Reality checks / footnotes

- 3 slugs answered 200 with **no** feeSchedule at all (2 closed, 1 open) — counted as unknown, not zero.
- 11 slugs 404: deleted/renamed markets. Unknown, not zero.
- **ATTN found inside the pass:** 7 deduped settled modelled legs (fee $1.75) carry an **empty marketId**
  and empty outcome (40 raw rows: 38 STANDARD + 2 C-200, opened 2026-07-16T15:22Z .. 2026-07-31T05:04Z,
  $10.22 raw fee) — they can never be joined to a venue schedule or any slug-keyed read. Carded as
  `empty-marketid-legs-joinblind` (Lane B, Backlog).
- Nothing applied: no ledger row, no rule, no size, no gate, no training-export input.

## Artifacts

- `scripts/modelled-fee-venue-capture.py` — `--selftest` (11/11), `--report-only`, `--refetch-errors`, `--json`
- `data/modelled-fee-truth.jsonl` (761 rows) · `data/modelled-fee-truth-report.json`
- Rollback: delete the two artifacts and the script; nothing else reads them.
