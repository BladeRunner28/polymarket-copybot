# Asset audit — `orcalayer/polymarket-updown-participants` (2026-12-18)

**Verdict: ⚪ ADOPT THE FINDING, not the feed — a small, honest, CC-BY-4.0 research release whose every
number reproduces, about a market family we have already measured and do not trade.** Two things are
worth carrying: the **persistence design** (rank first half, measure second half) and the **wallet-type
taxonomy** it classifies on. Nothing to install; no addresses in it by design.

Dashboard: http://192.168.1.10:3013/drafts/asset-audit-polymarket-updown-participants-20261218

---

## Anatomy

| Fact | Value |
|---|---|
| Licence | **CC BY 4.0** — text, data and code; credit "OrcaLayer Research" with a link |
| Provenance | created 2026-12-18T07:00:57Z, **one commit**, pushed 13 s later |
| Size | 8 files, ~34 KB: `README.md` 5.7 KB, `scripts/updown_participants.py` **68 LOC** (stdlib only), `data/participants_days_30.json` 10.3 KB, two 200-byte persistence CSVs |
| Tests / CI | none — a research artifact, not a library |
| Distribution | the blog post + a **paywalled vendor API** (`orcalayer.com/api/public/v1/...`, Premium key) |

## What the claim is

12 crypto Up/Down series (BTC 5m–daily, ETH/SOL/XRP) over the 30 days to 2026-12-15, $546M of volume
(both sides of each trade), wallets split four ways, P&L after fees:

| Group | Wallets | Volume share | P&L after fees | In profit |
|---|---|---|---|---|
| Market makers | 491 | 41.5% | +$1.16M | 66% |
| Directional bots | 967 | 18.6% | +$193k | 46% |
| Smart Money (their label) | 3,499 | 4.6% | +$375k | 58% |
| Everyone else | 48,826 | 35.3% | −$5.49M | 22% |

**Persistence** (wallets with ≥50 rounds, ranked on Nov 16–30 only, measured Dec 1–15): the top 100
earners' Nov→Dec P&L is market makers +$565k → **+$372k**, directional bots +$244k → **+$20k**,
not-classified-as-bots +$223k → **−$112k**. The whole 50+-round population: 7,363 of 10,085 traded
again, 32.4% in profit, **−$487,915** in December. The top 10% by P&L per dollar traded:
**−$101,827** in December. Their own sentence is the finding — *"the market makers stayed ahead, but
they trade both sides of most rounds, so there is no side to follow. The rest of the list did not
hold."*

## Verified today (this audit)

- **Every headline number matches the JSON to the dollar.** Read the snapshot back: 491 / 967 / 3,499 /
  48,826 wallets; 41.5 / 18.6 / 4.6 / 35.3% shares (each series Σ share = 0.9999–1.0001); P&L
  +$1,156,387 / +$193,042 / +$375,263 / −$5,487,135.
- **The zero-sum identity is exact, not asserted:** the four groups sum to **−$3,762,442**, which is
  their stated taker-fee total. Per-series volume reconciles to the series total to the cent
  (Σ per-type volume − series volume ≤ $0.01 in all 12 series). `pnl_per_volume` is exactly
  `pnl_usd / volume_usd` for all 52 type-rows (0 mismatches).
- **Their script reproduces the article.** `python3 scripts/updown_participants.py --snapshot` (no key)
  prints the table, the per-series split and the same conclusion ("'Everyone else' lost money in 11 of
  12 series; market makers made money in 9").
- **Fee level reconciles with our own fee model, given maker-side fills.** Their fees are 0.69% of
  volume. Our model (`rate·p(1−p)`, rate 0.07, crypto) on our own sampled btc-15m asks (median
  `p(1−p)` = 0.1924) implies 1.35% of two-sided volume if every dollar were taker-paid — their 0.69% is
  51% of that, consistent with their own note that makers pay no rebate/fee and market makers are
  41.5% of volume. No contradiction; worth stating because the naive read is "their fees are too low".

## Fit against our book — we already measured this family's answer

- **We do not trade it.** One lifetime leg in the whole book is a crypto up/down market
  (`btc-updown-1d-…`, resolved −$9.97). The 7d C-200 flow is esports-dominated.
- **We already measured the same conclusion independently.** Card `btc-noncopy-lanes-read` (Done):
  all **1,469 of 1,469 btc-updown decisions are skips**, and the counterfactual held to the venue's own
  resolution gives win 45.9%, **mean edge −0.0522/$1, clustered CI [−0.0939, −0.0096]** — excluding
  zero on the loss side. Their "everyone else" is −2.84¢ per dollar. Same sign, same order.
- **Our copied-wallet list is the cohort they say does not persist.** Over filled+settled legs
  (467 legs, 47 wallets): **45 of 47 wallets are one-sided** (directional-like; 311 legs, −$640.34,
  −$2.06/leg) and only **2** are two-sided in the same market (156 legs, −$265.78, −$1.70/leg). If
  their taxonomy holds, we are copying the group whose edge decays within two weeks — consistent with
  the C-200 lifetime filled book being negative.

## What is worth taking

1. **The persistence test as a design, not a number** — rank a wallet population on one window, measure
   the same wallets on the next, and report the re-trade rate beside the P&L. Cheap, uses only our own
   ledger, and directly answerable about our wallet list. Candidate for a pre-registered read; not
   proposed as a rule change here.
2. **The four-way classification** (bot vs maker vs smart-money vs other; and inside bots, two-sided
   in ≥60% of rounds = market maker). We currently have no behavioural tag on the wallets we copy.

## NOT portable / not adopted

- **The API feed** — Premium key, aggregates only, and about a family we skip by rule.
- **The taxonomy as a gate** — it is their label ("Smart Money" is an OrcaLayer product), not something
  we can recompute keyless; adopting it as an admission signal would import a vendor's opinion.
- **Their wallet lists** — deliberately absent ("no wallet addresses, by design"). So it cannot be a
  copy source even if we wanted one.

## Honest caveats

- Single window, single snapshot day (last day partial), no CI and no test suite; the two persistence
  CSVs are 200 bytes and cannot be re-derived from the repo — **the persistence claim restarts at the
  blog post**, we can only check its internal sums. The top-100 table does sum correctly
  (55+21+24 = 100 wallets; Nov = $1,032k, Dec = +$280k).
- Their method concedes a known gap: P&L matches Polymarket's records "except for shares a wallet got
  by splitting $1 into one Up and one Down share" — the same split/merge subtlety that made our own
  complete-set scans print fake edges until we checked basket structure.
- We verified the data and the script; we did not and cannot verify their trade tape or their
  classification (no fills, no addresses).
