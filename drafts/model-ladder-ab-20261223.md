# Model-ladder A/B — z.ai challengers vs the DeepSeek incumbents (2026-12-23)

**Verdict: the two z.ai arms are WIRED and the pre-registered bar is met on cost at equal success — but all
five tasks sat at ceiling (5/5 everywhere), so this run proves the plumbing and prices, not capability.
Nothing is promoted: the ladder default is still `standard` and `escalate_on_model_failure_to` is still
`deep`.**

Dashboard: http://192.168.1.10:3013/drafts/model-ladder-ab-20261223

---

## What was changed

Delegation ladder (`~/.hermes/config.yaml`, `delegation.backends.model_map.options`) gained two challenger
options, leaving the three DeepSeek tiers untouched:

| option | provider | model | reasoning_effort | $/1M in · cached · out |
|---|---|---|---|---|
| `fast` (unchanged) | deepseek | deepseek-flash | low | 0.15 · 0.003–0.006 · 0.60 |
| `standard` (unchanged, DEFAULT) | deepseek | deepseek-flash | medium | 0.15 · 0.003–0.006 · 0.60 |
| `deep` (unchanged) | deepseek | deepseek-v4-pro | high | 0.66 · — · 1.98 |
| **`fast-glm` (new)** | zai | glm-5.3-flash | **low** | 0.15 · 0.03 · 0.50 |
| **`deep-glm` (new)** | zai | glm-5.4 | **high** | 1.40 · 0.26 · 4.40 |

- Edited by a **surgical text insert** into the options list with a timestamped backup
  (`config.yaml.bak-20261223-032412`) — `hermes config set` cannot express a list of objects and the
  interactive `hermes delegation config` is not scriptable. YAML reloaded and checked: 5 options, default
  and escalation unchanged, all other top-level keys preserved.
- **`reasoning_effort` is `low`/`high`, never `medium`** on this provider: z.ai returns **HTTP 400, code
  1210** for `medium` and `minimal` (*"This model always engages in thinking and cannot be disabled;
  please use low, high, or max"*). Copying the `standard` tier's settings onto z.ai would fail every call.
- Aliases staged for ad-hoc use: `glm53f` → `zai/glm-5.3-flash`, `glm54` → `zai/glm-5.4`.
- **The options are inert in the running session** until the delegation tools rebuild: `/delegation
  model_map --now`, or `/new`.

## Live provider probe (same session, before the A/B)

- `GET /models` → 200, 13 advertised ids: `glm-4.5 … glm-5.3, glm-5.3-flash, glm-5.3-flashx,
  glm-5.3-flashx-legal, glm-5.4` (so the family did move past 5.2 — the correction that started this).
- Tool calling verified: `tools` + `tool_choice: auto` → proper `tool_calls` with JSON arguments.
- Every GLM-5.3/5.4 model **always thinks**: `max_tokens: 16` was consumed entirely by `reasoning_tokens`,
  returning EMPTY content with `finish_reason: length`. Budget must be generous (script uses 2,500).

## The A/B (`scripts/model-ladder-ab.py` → `data/model-ladder-ab.json`)

Five tasks with **exact** answers, graded by comparison (not judgment): JSON extraction from a card
(9 fields, numeric types), a tool-call selection with exact arguments (settled → `status=resolved`,
limit 50, desc), a one-bug function fix (even-n median + empty guard + no mutation), a two-leg fee
arithmetic question (taker fee `0.07·p·(1−p)·shares` on entry only; truth computed in-script =
**−7.8446**), and a two-bug band-mean fix (half-open band + empty guard).

**Pre-registered bar (written into the script before the run):** a challenger replaces an incumbent iff
success ≥ incumbent **and** cost ≤ incumbent; ties keep the incumbent.

| arm | effort | success | tokens in/out | cost (5 tasks) | wall |
|---|---|---|---|---|---|
| deepseek-flash (fast) | low | 5/5 | 1,080 / 843 | $0.00067 | 8.9 s |
| deepseek-flash (standard) | medium | 5/5 | 1,080 / 992 | $0.00076 | 8.2 s |
| deepseek-v4-pro (deep) | high | 5/5 | 1,355 / 1,924 | **$0.00470** | 32.7 s |
| **glm-5.3-flash** | low | 5/5 | 860 / 433 | **$0.00034** | 11.8 s |
| **glm-5.4** | high | 5/5 | 860 / 647 | **$0.00405** | 16.8 s |

Reading it honestly:

- **Cost favours the challengers on identical work**: `glm-5.3-flash` came in at **$0.00034 vs
  $0.00076** for deepseek-flash (2.2× cheaper) and `glm-5.4` at **$0.00405 vs $0.00470** for v4-pro. Part
  of that is tokenizer (860 prompt tokens vs 1,080 for the same text) and part is shorter completions.
- **Success does not discriminate**: 5/5 for every arm, so the capability clause of the bar is vacuous
  here. A ceiling test cannot promote anything; it only shows nothing is broken.
- Wall time: the z.ai arms were slower than deepseek-flash (11.8 s vs 8.2 s) and faster than v4-pro.

## What this does and does not license

- ✅ **Licensed:** the `fast-glm` / `deep-glm` routes work end-to-end (auth, tool calling, grading), cost
  is competitive, and 25 calls of ordinary work passed — so running real work through them is safe.
- ❌ **Not licensed:** changing `standard` or `deep`. Capability parity on *hard* agentic loops is
  unmeasured (vendor benches say GLM-5.3/5.4 ≈ or > DeepSeek on Terminal-Bench, but our own suite was at
  ceiling). Promotion needs a task set where the incumbents actually fail, or real work scored by outcome.
- Next step when wanted: point one real job at a challenger (a cron digest, or one asset-audit subagent)
  and compare outcome + cost, then re-decide.

## Honest caveats

- Prices are the providers' published list rates, no cache and no off-peak discount; the cost column is
  therefore a shape, not a bill.
- 5 tasks is a floor, not an evaluation suite. It was chosen to be cheap and exactly gradable.
- `reasoning_effort` on the DeepSeek arms is what our config already carries; z.ai rejects `medium`, so
  the two providers are not effort-matched at the `standard` tier (deliberate — the challenger arm mirrors
  what the provider accepts).
- Nothing here touched the bot: no DB, no RuleSet, no ledger. Files: `scripts/model-ladder-ab.py`,
  `data/model-ladder-ab.json`, plus the config edit and its backup.
