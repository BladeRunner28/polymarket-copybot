# Asset audit — bxcandrew/arbedge-mcp — 2026-12-28

**Verdict: DROP the tool (a hosted-API funnel with a 624-line client), KEEP nothing to build — but record two
things it got right and one it got wrong about venue fees.** MIT + real `LICENSE`, 11 files, 1 commit (created
2026-12-26T14:40:37Z, pushed 4 s later), 0★, homepage `getarbedge.com`, `smithery.yaml`. User-supplied link.

## What it is

"MCP server, CLI & Python SDK" for **Kalshi ↔ Polymarket US (CFTC-regulated)** and global prediction-market
spreads. `src/arbedge_mcp/` — `server.py` 177 (MCP tool defs), `client.py` 159 (httpx client to
`https://getarbedge.com`), `fees.py` 120 (the only local computation), `cli.py` 105, `tests/test_sdk.py` 45.

**My run:** `/opt/homebrew/bin/python3.14` venv + `pytest httpx` → **2 tests pass**. On this machine's default
Python 3.9 the import fails (`@dataclass(frozen=True, slots=True)` needs 3.10+; `pyproject` declares
`requires-python >=3.10`) — a version floor, not a defect.

Tools: `scan_us_regulated_spreads` (claims 1,000+ CFTC-regulated Kalshi↔Polymarket US pairs — NFL/NBA/NHL/CFB/
EPL/player props/weather), `scan_global_spreads` (claims 2,800+ pairs), `calculate_arb_fees` (**local**),
`get_live_opportunities`, `get_whale_trades`, `verify_rule_snapshot`.

**Everything except the fee calculator is a GET to their server** (free preview: top 25 US pairs, top 5 global;
`X-API-Key` from `getarbedge.com/account` unlocks more). `verify_rule_snapshot(sha256)` is a **lookup** —
`GET /api/v1/opportunities/rule-snapshots/{sha256}` — not local hashing or local comparison; nothing in the repo
hashes a venue's rules text (`grep -rn 'sha256|hashlib' src` → only that one endpoint). Live check: the endpoint
answers and validates (`…/rule-snapshots/abc` → HTTP 400 `Invalid SHA-256 digest; expected 64 hexadecimal characters`).

## Its local fee math — real, and worth the read

`fees.py`: `kalshi_fee = rate * contracts * p * (1-p)` with **taker 0.07, maker 0.0175**, **rounded UP to the
cent** (`_round_up_cent` = `ceil(x*100)/100`), and `polymarket_us_fee = rate * C * p * (1-p) * (1 - rebate_pct)`
with tiers `api_std (0.0695, rebate 0)`, `api_promo (0.0695, rebate 0.70)`, `retail (0.11, 0)`. The parabolic law
is the one `src/lib/fee.ts` uses, so it is the same family as ours.

**I checked the Polymarket US tiers against the venue's own documentation** (`https://docs.polymarket.us/fees`,
fetched today):

- "All API traders — **0.0695**" taker coefficient; retail by 30-day volume: **Tier 1 (<$10k) 0.11**, Tier 2
  0.10, Tier 3 0.09, Tier 4 (≥$250k) 0.0695; new accounts Days 1–7 at 0.0695. ✅ matches its tiers.
- **70% API taker rebate** from 12:01 AM ET Nov 21 2026, running through Dec 31 2026; maker rebates tiered up to
  ~15% of the standard fee; combo fills earn no maker rebate. ✅ matches its `api_promo` rebate model.
- ⚠️ **Rounding convention is wrong in the tool.** The venue says: *"All fees and rebates are rounded to the
  nearest $0.01 using **banker's rounding (round half to even)**"*, and when one aggressive order fills across
  several resting orders the total never exceeds the banker's-rounded cumulative fee. `fees.py` applies
  `math.ceil` (round **up**) to *both* venues — that is Kalshi's convention, not Polymarket US's.
- ⚠️ **Kalshi maker 0.0175 is unverified** — I could not reach Kalshi's fee page at the two doc paths I tried
  (404); the taker 0.07 is the number we already model. Flagging as a claim, not a fact.
- We do not trade on Polymarket US (our fee ledger is Polymarket global), so **no change to `fee.ts`** — but the
  venue's published US schedule above is now on record if that venue is ever in scope.

## Why it is still a DROP

- The three interesting data products (1,000+ US pairs, 2,800+ global pairs, whale flow, rule snapshots) are
  **computed and served by `getarbedge.com`** — the repo cannot produce them; the client is `httpx` + a key.
- Our own measurements stand: the genuinely riskless books are empty (Polymarket min `ask(YES)+ask(NO)` 1.0010,
  Kalshi 1.0005, ladder 0.9990 gross, fee-aware logic-arb probe 0 of 576 markets / 1,760 books ≥1% net).
- The "SHA-256 rule verification" is a hash **lookup** on their server — the sealing happens there, so it cannot
  be audited, and it is not the check itself (four donors in five days matched pairs whose propositions differ).
- `getarbedge.com` registration/login funnel, a Smithery manifest, and 4-second-commit provenance: the same shape
  as the last three hosted donors.

## Fit table

| Donor component | Ours | Verdict |
|---|---|---|
| `calculate_arb_fees` (Kalshi taker/maker + Polymarket US tiers, local) | `src/lib/fee.ts` (taker law; no maker rate, no rounding, no US tiers) | ⚪ same family; the US tier table + banker's rounding are recorded, **no code taken** |
| `verify_rule_snapshot` | `cross-venue-matching-guards` | ❌ hash lookup on a vendor box; sealing must be local to mean anything |
| `scan_us_regulated_spreads`, `scan_global_spreads`, `get_whale_trades`, `get_live_opportunities` | our keyless probes (Gamma, CLOB, Kalshi v2) + wallet scoring | ❌ vendor-computed, key-gated above the preview |
| MCP/CLI/`smithery.yaml` packaging | 6 MCP servers already registered | ❌ surface, not signal |

**No approval ask.** Batch entry on `research-asset-audit-pipeline`; the fee-schedule reference also appended to
`bt-fee-maker-calibration` (it owns fee model + maker/taker calibration).

## Sources

- Clone `/tmp/audit_20261228/arbedge-mcp` (1 commit, 11 files); `fees.py` read in full; `server.py` tool defs;
  `client.py:1-60` (host, key, signup); `pyproject.toml` (`requires-python >=3.10`)
- Tests: `/tmp/venv-arb314` (py3.14 + pytest 8.4 + httpx 0.28) → `pytest tests -q` → 2 passed
- Venue docs: `https://docs.polymarket.us/fees` (taker tiers, 70% rebate, banker's rounding quotes)
- Live: `GET https://getarbedge.com/api/v1/opportunities/rule-snapshots/abc` → HTTP 400 digest validation
- IOC screen: `python3 scripts/audit-ioc-screen.py /tmp/audit_20261228/arbedge-mcp` → **clean (exit 0)**
