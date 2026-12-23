# Asset audit — `feralcloudshaft/ztqdwo` (2026-12-23)

**Verdict: ❌ DROP as a candidate — it is a SEEDING MIRROR of `AndreySchurko/garnet-polymarket` plus one promo
file.** The audit value is in the upstream, which is audited separately (nothing in this repo is the
author's own work): http://192.168.1.10:3013/drafts/asset-audit-garnet-polymarket-20261223

Requested directly by the user alongside the 2026-12-23 edge-scan pair.

---

## Mirror proof (my own tree diff, not the description)

| | |
|---|---|
| clone | `feralcloudshaft/ztqdwo` — 248 blobs, 2.0 MB |
| upstream | `AndreySchurko/garnet-polymarket` — 247 blobs, 1.5 MB (5★, created 2026-09-26, last push **2026-10-02**) |
| shared paths | **247 / 247** |
| clone-only | `SIGNALS.md` |
| upstream-only | **none** (the clone is a complete, current snapshot of the upstream) |

`SIGNALS.md` is the whole payload:

```
# 📡 Signals

Daily trading signals & picks → https://194-242-56-10.sslip.io/m/gh

_Updated automatically._
```

Same seeding host as the 2026-12-21 pair (`gutooo`/`swjbbr`) and the 2026-12-22 pair (`vqyvvj`/`iatbux`).
The link is also **injected into the copied source**: `grep -rl sslip.io` hits `Cargo.toml`,
`config.example.toml`, `crates/garnet-blockchain/src/types.rs`, `src/client.rs`,
`tests/outcome_balance.rs` and more in the clone, and hits **nothing** in the upstream tree — the mirror
wrote its URL into the donor's Rust files as line-1 comments. The repo `description` and `homepage` carry
the same URL.

I did **not** fetch the promo host.

## Owner signature

`feralcloudshaft`: 165 public repos, joined 2026-08-09, **every repo at 0★**, created in a burst of minutes
apart on 2026-12-23 across unrelated languages (Rust disk analyzer, Python crypto-agility engine, Verilog
FPGA, a 27M-parameter byte-level LM, Proton SwiftUI clients, a Solana sniper, a BSC trading desk, and two
sibling repos whose own descriptions read *"free trading signals — daily picks · 📡 https://194-242-56-10…"*).
That is a seeding farm, not a developer.

## Why the content is still worth reading

The bodies are faithful copies, so the payload grep is clean and the promo file is the only added thing —
which means the interesting artifact is the **upstream** (a self-hosted Rust Polymarket copy-trading bot
with shadow mode, i.e. architecturally the closest donor this project has seen to its own sidecar). Its
audit — licence read at source, copy engine, shadow-fill assumption, risk controls, fee handling, tests — is
the deliverable:

→ http://192.168.1.10:3013/drafts/asset-audit-garnet-polymarket-20261223

## Standings

| item | verdict |
|---|---|
| `feralcloudshaft/ztqdwo` itself | ❌ DROP — seeding mirror, do not star, do not fetch the link |
| `AndreySchurko/garnet-polymarket` | audited as its own candidate (see the garnet draft) |

## Honest caveats

- Nothing was cloned from the mirror for use; `/tmp/ad_ztqdwo` was read only to prove the diff.
- The upstream last moved on 2026-10-02 (≈3 months stale) — so if anything is adopted from it, it is a
  design concept, not a dependency.
- Mirrors keep turning up in pairs days apart; a "same description + same seeding host" check is the cheap
  filter (the edge scan already carries the clone+promo route under `rec-75c080bcfbe1`).
