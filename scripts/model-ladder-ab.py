#!/usr/bin/env python3
"""Model-ladder A/B — the pre-registered gate before any tier promotes a challenger.

Compares the two DeepSeek incumbents (fast/standard = deepseek-flash, deep = deepseek-v4-pro) against
the challengers wired 2026-12-23 — two z.ai routes (fast-glm = glm-5.3-flash@low, deep-glm = glm-5.4@high)
and one OpenRouter route (or-qwen4 = qwen/qwen4-35b-a3b, no reasoning_effort: OpenRouter maps it per
provider and the 400-fallback drops it) — on three tasks whose answers are known exactly, so success is
scored by comparison, not by opinion.

PRE-REGISTERED BAR (fixed before the run, 2026-12-23):
  A challenger replaces an incumbent tier ONLY IF
    (i)  success >= incumbent success on the same 3 tasks, AND
    (ii) estimated cost <= incumbent cost on the same tokens.
  Ties keep the incumbent (cheaper to keep the route that already works).

WHAT IT MEASURES: per (model, task) — pass/fail, prompt/completion tokens (reasoning included),
latency, and cost priced at the providers' published list rates (no cache, no off-peak discount).
Evidence: data/model-ladder-ab.json. Read-only with respect to the bot: no DB, no ledger, no RuleSet.

TWO ERAS OF TASK SET (amended 2026-12-23 after the first run):
  t1-t5  the original set — every arm scored 5/5, so it can only ever compare cost ("SATURATED").
  t6-t9  added because of that: strict JSON with a required key order and a tie-break (t6), a stateful
         class from a terse spec (t7), a 12-row fee-netted settlement table (t8), and a 60-row ledger
         whose rows must pass a compound filter before a fee-netted sum (t9). The summary reports the
         two halves separately (`success` and `disc`) so an old-vintage comparison stays readable.
  A failure with finish_reason=length is a BUDGET artifact and is labelled TRUNCATED in the note, not
  read as a capability miss — MAX_TOKENS is 8000 for exactly that reason.
  Success TIES are reported in `bar_verdicts` but never auto-applied: ties keep the incumbent until the
  operator promotes.

OUTCOME (2026-12-23): the operator promoted or-qwen4. The Hermes `standard` route (the delegation default)
now runs openrouter/qwen/qwen4-35b-a3b; the previous incumbent is kept as the `deepseek-std` route as the
one-edit revert path. Re-run this script before any further promotion.

Run: python3 scripts/model-ladder-ab.py [--out data/model-ladder-ab.json]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

HERMES_ENV = os.path.expanduser("~/.hermes/.env")
# Generous on purpose: reasoning tokens are billed against this budget, and deepseek-v4-pro@high burns
# >2500 on a code task, so a small cap turns a budget artifact into a fake capability miss (measured
# 2026-12-23: pro truncated on t7 at 2500 and "failed" a task every other arm passed).
MAX_TOKENS = 8000

ROUTES = {
    "deepseek-flash": {"base": "https://api.deepseek.com/v1", "key": "DEEPSEEK_API_KEY",
                       "price": (0.15, 0.60)},
    "deepseek-v4-pro": {"base": "https://api.deepseek.com/v1", "key": "DEEPSEEK_API_KEY",
                        "price": (0.66, 1.98)},
    "glm-5.3-flash": {"base": "https://api.z.ai/api/paas/v4", "key": "ZAI_API_KEY",
                      "price": (0.15, 0.50)},
    "glm-5.4": {"base": "https://api.z.ai/api/paas/v4", "key": "ZAI_API_KEY",
                "price": (1.40, 4.40)},
    # OpenRouter route `or-qwen4` (wired 2026-12-23). Price = the CHEAPEST of its 17 listed providers
    # (Venice, 500k ctx) — the top of the range is $0.06/$0.36, so this arm prices the challenger at
    # its best case and the cost clause is generous to it, never to the incumbent.
    "qwen/qwen4-35b-a3b": {"base": "https://openrouter.ai/api/v1", "key": "OPENROUTER_API_KEY",
                           "price": (0.02, 0.15)},
}

# (label, model, reasoning_effort|None) — incumbents first.
ARMS = [
    ("incumbent-fast  deepseek-flash", "deepseek-flash", "low"),
    ("incumbent-std   deepseek-flash", "deepseek-flash", "medium"),
    ("incumbent-deep  deepseek-v4-pro", "deepseek-v4-pro", "high"),
    ("challenger      glm-5.3-flash", "glm-5.3-flash", "low"),
    ("challenger      glm-5.4", "glm-5.4", "high"),
    ("challenger      qwen4-35b-a3b", "qwen/qwen4-35b-a3b", None),
]


def load_keys() -> dict:
    keys = {}
    try:
        for line in open(HERMES_ENV):
            m = re.match(r"^([A-Z0-9_]+)=(.*)$", line.strip())
            if m:
                keys[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    except OSError:
        pass
    return keys


def call(model: str, effort: str | None, messages: list, tools=None, keys=None):
    """One chat completion. Returns (text, usage, seconds, error, choice, message)."""
    keys = keys or {}
    r = ROUTES[model]
    payload = {"model": model, "messages": messages, "max_tokens": MAX_TOKENS}
    if effort:
        payload["reasoning_effort"] = effort
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"
    tried = []
    for drop_effort in (False, True):
        body = dict(payload)
        if drop_effort:
            body.pop("reasoning_effort", None)
        req = urllib.request.Request(
            r["base"] + "/chat/completions", data=json.dumps(body).encode(), method="POST",
            headers={"Authorization": f"Bearer {keys.get(r['key'], '')}",
                     "Content-Type": "application/json"})
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                data = json.loads(resp.read().decode())
            dt = round(time.time() - t0, 2)
            ch = data.get("choices", [{}])[0]
            msg = ch.get("message", {})
            return (msg.get("content") or ""), data.get("usage", {}), dt, None, ch, msg
        except urllib.error.HTTPError as e:
            err = e.read().decode("utf-8", "replace")[:220]
            tried.append(f"HTTP {e.code}: {err}")
            if e.code != 400 or drop_effort:
                break
        except Exception as e:  # noqa: BLE001
            tried.append(f"{type(e).__name__}: {e}")
            break
    return "", {}, 0.0, " | ".join(tried), None, None


# ----------------------------------------------------------------- tasks + exact grading
T1_TEXT = """CARD: race-to-9f
stage: Done
opened 2026-11-04, closed 2026-11-19
legs: 37 legs, 14 wins, 23 losses
notional $1,284.50, realizedPnL -$212.35"""

T1_TRUTH = {"card_id": "race-to-9f", "stage": "Done", "opened": "2026-11-04",
            "closed": "2026-11-19", "legs": 37, "wins": 14, "losses": 23,
            "notional": 1284.50, "realized_pnl": -212.35}

T1_PROMPT = ("Return ONLY a JSON object with these keys: card_id, stage, opened, closed, legs, wins, "
             "losses, notional, realized_pnl. Numbers must be JSON numbers (no $ or quotes).\n\n"
             + T1_TEXT)


def _strip_json(text: str):
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:  # noqa: BLE001
        return None


def grade_t1(text: str):
    got = _strip_json(text)
    if not isinstance(got, dict):
        return False, "no parsable JSON"
    bad = []
    for k, want in T1_TRUTH.items():
        if k not in got:
            bad.append(f"missing {k}")
            continue
        v = got[k]
        if isinstance(want, (int, float)) and not isinstance(want, bool):
            try:
                if abs(float(v) - float(want)) > 1e-6:
                    bad.append(f"{k}={v!r} != {want!r}")
            except Exception:  # noqa: BLE001
                bad.append(f"{k}={v!r} not numeric")
        elif str(v).strip() != str(want):
            bad.append(f"{k}={v!r} != {want!r}")
    return (not bad), ("; ".join(bad) if bad else "exact")


T2_TOOLS = [{
    "type": "function",
    "function": {
        "name": "query_paper_trades",
        "description": ("List paper trades. status: open | closed (early exit) | resolved (settled at "
                        "the venue). order: asc | desc by openedAt. limit: max rows."),
        "parameters": {"type": "object",
                       "properties": {"status": {"type": "string"},
                                      "limit": {"type": "integer"},
                                      "order": {"type": "string"}},
                       "required": ["status", "limit", "order"]}}},
    {"type": "function",
     "function": {"name": "compute_median", "description": "Median of a list of numbers.",
                  "parameters": {"type": "object",
                                 "properties": {"values": {"type": "array",
                                                           "items": {"type": "number"}}},
                                 "required": ["values"]}}},
    {"type": "function",
     "function": {"name": "send_alert", "description": "Send an alert to a channel.",
                  "parameters": {"type": "object",
                                 "properties": {"channel": {"type": "string"},
                                                "text": {"type": "string"}},
                                 "required": ["channel", "text"]}}}]

T2_PROMPT = ("Call the tool that lists SETTLED paper trades (settled at the venue) for the last 30 days, "
             "newest first, at most 50 rows.")
T2_TRUTH = {"status": "resolved", "limit": 50, "order": "desc"}


def grade_t2(msg):
    if not msg:
        return False, "no message"
    tcs = msg.get("tool_calls") or []
    if len(tcs) != 1:
        return False, f"{len(tcs)} tool_calls"
    fn = tcs[0].get("function", {})
    if fn.get("name") != "query_paper_trades":
        return False, f"tool={fn.get('name')}"
    try:
        args = json.loads(fn.get("arguments") or "{}")
    except Exception:  # noqa: BLE001
        return False, "args not JSON"
    bad = [f"{k}={args.get(k)!r} != {v!r}" for k, v in T2_TRUTH.items()
           if str(args.get(k)).strip().lower() != str(v).lower()]
    return (not bad), ("; ".join(bad) if bad else "exact")


T3_BUGGY = '''def median_pnl(rows):
    xs = sorted(r["pnl"] for r in rows)
    n = len(xs)
    return xs[n // 2]'''

T3_PROMPT = ("This function is wrong for an even number of rows and crashes on an empty list. "
             "Return ONLY the corrected Python function `median_pnl(rows)` — exact median for even n "
             "(mean of the two middle values), 0.0 for an empty list, no mutation of the input, no "
             "imports, no tests, no explanation.\n\n" + T3_BUGGY)

T3_TESTS = '''
import json
src = open(%r).read()
ns = {}
exec(compile(src, "cand.py", "exec"), ns)
f = ns["median_pnl"]
rows = [{"pnl": -1}, {"pnl": 2}, {"pnl": 3}, {"pnl": 10}]
snap = json.dumps(rows)
out = []
out.append(f([]) == 0.0)
out.append(f([{"pnl": 1}, {"pnl": 3}]) == 2.0)
out.append(f([{"pnl": 5}]) == 5.0)
out.append(abs(f(rows) - 2.5) < 1e-9)
out.append(json.dumps(rows) == snap)
print(json.dumps(out))
'''


def grade_t3(text: str):
    code = (text or "").strip()
    code = re.sub(r"^```(?:python)?|```$", "", code, flags=re.M).strip()
    m = re.search(r"def median_pnl.*", code, re.S)
    if not m:
        return False, "no function returned"
    code = m.group(0)
    with tempfile.TemporaryDirectory() as d:
        cand = os.path.join(d, "cand.py")
        test = os.path.join(d, "t.py")
        open(cand, "w").write(code)
        open(test, "w").write(T3_TESTS % cand)
        try:
            r = subprocess.run([sys.executable, test], capture_output=True, text=True, timeout=30)
            res = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception as e:  # noqa: BLE001
            return False, f"exec failed: {type(e).__name__}"
    return all(res), f"{sum(res)}/{len(res)} checks" + ("" if all(res) else f" {res}")


# ---- T4: exact arithmetic over a ledger with a per-share taker fee (truth computed here, not quoted)
T4_LEGS = [{"shares": 40, "buy": 0.34, "sell": 0.52}, {"shares": 25, "buy": 0.61, "sell": 0.05}]
T4_FEE_RATE = 0.07


def _t4_truth() -> float:
    tot = 0.0
    for leg in T4_LEGS:
        fee = T4_FEE_RATE * leg["buy"] * (1 - leg["buy"]) * leg["shares"]
        tot += leg["shares"] * (leg["sell"] - leg["buy"]) - fee
    return round(tot, 6)


T4_TRUTH = _t4_truth()
T4_PROMPT = ("Two settled legs. Leg A: bought 40 shares at $0.34, sold all 40 at $0.52. "
             "Leg B: bought 25 shares at $0.61, sold all 25 at $0.05. A taker fee of "
             "0.07 * p * (1 - p) * shares is charged on each BUY (p = the buy price); nothing is charged "
             "on the sell. What is the total net PnL in dollars for both legs together? "
             "Reply with the single number only, to 4 decimal places, no text.")


def grade_t4(text, _msg=None):
    m = re.search(r"-?\d+(?:\.\d+)?", (text or "").replace(",", ""))
    if not m:
        return False, "no number"
    got = float(m.group(0))
    return abs(got - T4_TRUTH) <= 0.01, f"{got} vs {round(T4_TRUTH, 4)}"


# ---- T5: two-bug fix (half-open band + empty-list guard + no mutation)
T5_BUGGY = '''def mean_pnl_in_band(rows, band):
    picked = []
    for r in rows:
        if band[0] <= r["entry"] <= band[1]:
            picked.append(r["pnl"])
    return sum(picked) / len(picked)'''
T5_PROMPT = ("This helper is wrong in two ways: the band must be HALF-OPEN (entry >= band[0] and "
             "entry < band[1]) and it crashes when no row matches. Return ONLY the corrected function "
             "`mean_pnl_in_band(rows, band)` — 0.0 when nothing matches, no mutation of rows, no "
             "imports, no tests, no explanation.\n\n" + T5_BUGGY)
T5_TESTS = '''
import json
src = open(%r).read()
ns = {}
exec(compile(src, "cand.py", "exec"), ns)
f = ns["mean_pnl_in_band"]
rows = [{"entry": 0.20, "pnl": 1.0}, {"entry": 0.30, "pnl": 3.0}, {"entry": 0.40, "pnl": 100.0}]
snap = json.dumps(rows)
out = []
out.append(abs(f(rows, (0.20, 0.40)) - 2.0) < 1e-9)        # 0.40 excluded by the half-open upper bound
out.append(f(rows, (0.60, 0.80)) == 0.0)                    # empty -> 0.0, not ZeroDivisionError
out.append(abs(f(rows, (0.30, 0.31)) - 3.0) < 1e-9)         # lower bound included
out.append(json.dumps(rows) == snap)                        # no mutation
print(json.dumps(out))
'''


def grade_t5(text, _msg=None):
    code = re.sub(r"^```(?:python)?|```$", "", (text or "").strip(), flags=re.M).strip()
    m = re.search(r"def mean_pnl_in_band.*", code, re.S)
    if not m:
        return False, "no function returned"
    code = m.group(0)
    with tempfile.TemporaryDirectory() as d:
        cand, test = os.path.join(d, "cand.py"), os.path.join(d, "t.py")
        open(cand, "w").write(code)
        open(test, "w").write(T5_TESTS % cand)
        try:
            r = subprocess.run([sys.executable, test], capture_output=True, text=True, timeout=30)
            res = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception as e:  # noqa: BLE001
            return False, f"exec failed: {type(e).__name__}"
    return all(res), f"{sum(res)}/{len(res)} checks" + ("" if all(res) else f" {res}")


# =============== DISCRIMINATING SET (added 2026-12-23 after the first run saturated) ===============
# t1-t5 all arms scored 5/5, so nothing could ever be promoted: a challenger that ties on success can
# only win on cost. t6-t8 are harder on the axes a cheap model actually fails — strict instruction
# following (key order + tie-breaks), a stateful multi-behaviour class with half-open bands, and a
# 12-row fee-netted settlement table whose answers are computed HERE, never quoted.

# ---- T6: instruction following — exact JSON, key order, tie-break, null handling
T6_LEGS = [{"id": "L-01", "fee": 0.42}, {"id": "L-02", "fee": None}, {"id": "L-03", "fee": 0.0},
           {"id": "L-04", "fee": 0.07}, {"id": "L-05", "fee": 0.42}, {"id": "L-06", "fee": 1.05}]


def _t6_truth() -> dict:
    kept = sorted([l for l in T6_LEGS if (l["fee"] or 0) > 0], key=lambda l: (-l["fee"], l["id"]))
    dropped = sorted(l["id"] for l in T6_LEGS if not l["fee"])
    return {"kept": [l["id"] for l in kept], "dropped": dropped,
            "total_fee": round(sum(l["fee"] for l in kept), 4)}


T6_TRUTH = _t6_truth()
T6_PROMPT = ("Six fee rows (id, fee):\n"
             + "\n".join(f"{l['id']} fee={l['fee']}" for l in T6_LEGS) +
             "\n\nRules: `kept` = ids whose fee is greater than zero, ordered by fee DESCENDING with "
             "ties broken by id ASCENDING. `dropped` = ids whose fee is null or zero, ordered by id "
             "ASCENDING. `total_fee` = the sum of the KEPT fees, rounded to 4 decimal places, as a "
             "JSON number. Return ONLY a JSON object whose keys are, IN THIS EXACT ORDER: kept, "
             "dropped, total_fee. No code fence, no commentary.")


def grade_t6(text, _msg=None):
    got = _strip_json(text)
    if not isinstance(got, dict):
        return False, "no parsable JSON"
    bad = []
    if list(got.keys()) != ["kept", "dropped", "total_fee"]:
        bad.append(f"key order {list(got.keys())}")
    if got.get("kept") != T6_TRUTH["kept"]:
        bad.append(f"kept={got.get('kept')} want {T6_TRUTH['kept']}")
    if got.get("dropped") != T6_TRUTH["dropped"]:
        bad.append(f"dropped={got.get('dropped')} want {T6_TRUTH['dropped']}")
    try:
        if abs(float(got.get("total_fee")) - T6_TRUTH["total_fee"]) > 1e-6:
            bad.append(f"total_fee={got.get('total_fee')} want {T6_TRUTH['total_fee']}")
    except Exception:  # noqa: BLE001
        bad.append("total_fee not numeric")
    return (not bad), ("; ".join(bad) if bad else "exact")


# ---- T7: stateful class from a terse spec (half-open bands, rounding, ties, empty case)
T7_SPEC = """class BandLedger
  __init__(self)          -> an empty ledger
  add(self, entry, pnl)   -> record one leg (entry: float price, pnl: float)
  net(self, lo, hi)       -> SUM of pnl over legs with lo <= entry < hi (HALF-OPEN), rounded to
                             4 decimal places; 0.0 when no leg matches
  count(self, lo, hi)     -> number of legs in that same band
  best_band(self, edges)  -> edges is an ASCENDING list of boundaries, so band i is
                             [edges[i], edges[i+1]). Return the INDEX of the band with the highest
                             net; ties return the LOWEST index; a band with no legs nets 0.0; and
                             return -1 when edges defines no band at all
"""
T7_PROMPT = ("Implement this class exactly as specified. Return ONLY the Python class `BandLedger` "
             "(no imports, no tests, no explanation, no code fence).\n\n" + T7_SPEC)
T7_TESTS = '''
import json
src = open(%r).read()
ns = {}
exec(compile(src, "cand.py", "exec"), ns)
L = ns["BandLedger"]()
L.add(0.20, 1.0); L.add(0.30, -2.0); L.add(0.40, 5.0)
out = []
out.append(abs(L.net(0.20, 0.40) + 1.0) < 1e-9)                  # upper bound excluded -> 1.0 + -2.0
out.append(L.net(0.60, 0.80) == 0.0)                              # empty band -> 0.0
out.append(L.count(0.20, 0.41) == 3)                              # all three legs
out.append(L.best_band([0.0, 0.20, 0.40, 0.60]) == 2)             # [0.40, 0.60) nets 5.0
out.append(L.best_band([0.0, 0.10]) == 0)                         # single empty band -> index 0
out.append(L.best_band([]) == -1 and L.best_band([0.0]) == -1)    # no band defined -> -1
out.append(abs(L.net(0.30, 0.40) + 2.0) < 1e-9)                   # second call keeps state
print(json.dumps(out))
'''


def grade_t7(text, _msg=None):
    code = re.sub(r"^```(?:python)?|```$", "", (text or "").strip(), flags=re.M).strip()
    m = re.search(r"class\s+BandLedger.*", code, re.S)
    if not m:
        return False, "no class returned"
    with tempfile.TemporaryDirectory() as d:
        cand, test = os.path.join(d, "cand.py"), os.path.join(d, "t.py")
        open(cand, "w").write(m.group(0))
        open(test, "w").write(T7_TESTS % cand)
        try:
            r = subprocess.run([sys.executable, test], capture_output=True, text=True, timeout=30)
            res = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception as e:  # noqa: BLE001
            return False, f"exec failed: {type(e).__name__}"
    return all(res), f"{sum(res)}/{len(res)} checks" + ("" if all(res) else f" {res}")


# ---- T8: 12-row fee-netted settlement table; three aggregate answers, truth computed here
T8_LEGS = [{"id": "S-01", "entry": 0.22, "shares": 40, "exit": 0.31},
           {"id": "S-02", "entry": 0.44, "shares": 25, "exit": 0.44},
           {"id": "S-03", "entry": 0.61, "shares": 15, "exit": 0.52},
           {"id": "S-04", "entry": 0.08, "shares": 120, "exit": 0.00},
           {"id": "S-05", "entry": 0.73, "shares": 20, "exit": 0.90},
           {"id": "S-06", "entry": 0.15, "shares": 60, "exit": 0.15},
           {"id": "S-07", "entry": 0.52, "shares": 30, "exit": 0.40},
           {"id": "S-08", "entry": 0.35, "shares": 45, "exit": 0.62},
           {"id": "S-09", "entry": 0.90, "shares": 12, "exit": 0.55},
           {"id": "S-10", "entry": 0.27, "shares": 55, "exit": 0.27},
           {"id": "S-11", "entry": 0.05, "shares": 200, "exit": 0.00},
           {"id": "S-12", "entry": 0.66, "shares": 18, "exit": 1.00}]
T8_FEE_RATE = 0.07


def _t8_truth() -> dict:
    nets = []
    for l in T8_LEGS:
        fee = T8_FEE_RATE * l["entry"] * (1 - l["entry"]) * l["shares"]
        nets.append((l["id"], l["shares"] * (l["exit"] - l["entry"]) - fee))
    return {"n_positive": sum(1 for _, n in nets if n > 0),
            "sum_net": round(sum(n for _, n in nets), 2),
            "worst_id": min(nets, key=lambda t: t[1])[0]}


T8_TRUTH = _t8_truth()
T8_PROMPT = ("Twelve settled legs (id, entry price, shares, exit price):\n"
             + "\n".join(f"{l['id']} entry={l['entry']} shares={l['shares']} exit={l['exit']}"
                         for l in T8_LEGS) +
             "\n\nNet PnL of a leg = shares * (exit - entry) minus a taker fee of "
             "0.07 * entry * (1 - entry) * shares charged once on entry. "
             "Return ONLY a JSON object with exactly these keys: `n_positive` (how many legs have net "
             "PnL strictly greater than zero), `sum_net` (the sum of all twelve net PnLs, rounded to 2 "
             "decimals, JSON number), `worst_id` (the id of the leg with the lowest net PnL). "
             "No code fence, no commentary.")


def grade_t8(text, _msg=None):
    got = _strip_json(text)
    if not isinstance(got, dict):
        return False, "no parsable JSON"
    bad = []
    if got.get("n_positive") != T8_TRUTH["n_positive"]:
        bad.append(f"n_positive={got.get('n_positive')} want {T8_TRUTH['n_positive']}")
    try:
        if abs(float(got.get("sum_net")) - T8_TRUTH["sum_net"]) > 0.011:
            bad.append(f"sum_net={got.get('sum_net')} want {T8_TRUTH['sum_net']}")
    except Exception:  # noqa: BLE001
        bad.append("sum_net not numeric")
    if str(got.get("worst_id")).strip().upper() != T8_TRUTH["worst_id"]:
        bad.append(f"worst_id={got.get('worst_id')} want {T8_TRUTH['worst_id']}")
    return (not bad), ("; ".join(bad) if bad else "exact")


# ---- T9: long-table needle — compound filter over 60 rows, then a fee-netted sum (single turn, no loop)
def _t9_rows():
    import random
    rnd = random.Random(20261223)
    rows = []
    for i in range(60):
        entry = round(rnd.choice([0.05, 0.12, 0.18, 0.22, 0.27, 0.33, 0.39, 0.44, 0.58, 0.71, 0.86]), 2)
        exit_ = round(min(0.99, max(0.01, entry + rnd.choice([-0.18, -0.06, 0.0, 0.05, 0.14, 0.30]))), 2)
        rows.append({"id": f"R-{i + 1:02d}", "entry": entry, "exit": exit_,
                     "shares": rnd.choice([10, 15, 20, 25, 30, 40, 55, 70]),
                     "status": rnd.choice(["resolved", "resolved", "closed"]),
                     "fee": round(rnd.choice([0.05, 0.12, 0.28, 0.36, 0.44, 0.52, 0.61]), 2)})
    return rows


T9_ROWS = _t9_rows()
T9_KEEP = [r for r in T9_ROWS
           if r["status"] == "resolved" and 0.20 <= r["entry"] < 0.40 and r["fee"] > 0.30]
T9_TRUTH = {"n": len(T9_KEEP),
            "sum_net": round(sum(r["shares"] * (r["exit"] - r["entry"]) - r["fee"] for r in T9_KEEP), 2)}
T9_PROMPT = ("A 60-row paper-trade ledger (id, status, entry, exit, shares, fee):\n"
             + "\n".join(f"{r['id']} {r['status']} entry={r['entry']} exit={r['exit']} "
                         f"shares={r['shares']} fee={r['fee']}" for r in T9_ROWS) +
             "\n\nSelect ONLY the rows where status is resolved AND entry is in the HALF-OPEN band "
             "[0.20, 0.40) AND fee is strictly greater than 0.30. For each selected row compute "
             "net = shares * (exit - entry) - fee. "
             "Return ONLY a JSON object with exactly two keys: `n` (how many rows you selected) and "
             "`sum_net` (the sum of their net values, rounded to 2 decimals, JSON number). "
             "No code fence, no commentary.")


def grade_t9(text, _msg=None):
    got = _strip_json(text)
    if not isinstance(got, dict):
        return False, "no parsable JSON"
    bad = []
    if got.get("n") != T9_TRUTH["n"]:
        bad.append(f"n={got.get('n')} want {T9_TRUTH['n']}")
    try:
        if abs(float(got.get("sum_net")) - T9_TRUTH["sum_net"]) > 0.011:
            bad.append(f"sum_net={got.get('sum_net')} want {T9_TRUTH['sum_net']}")
    except Exception:  # noqa: BLE001
        bad.append("sum_net not numeric")
    return (not bad), ("; ".join(bad) if bad else "exact")


TASKS = [
    ("t1_extract_json", T1_PROMPT, None, lambda t, m: grade_t1(t)),
    ("t2_tool_call", T2_PROMPT, T2_TOOLS, lambda t, m: grade_t2(m)),
    ("t3_fix_function", T3_PROMPT, None, lambda t, m: grade_t3(t)),
    ("t4_fee_arithmetic", T4_PROMPT, None, lambda t, m: grade_t4(t)),
    ("t5_band_mean", T5_PROMPT, None, lambda t, m: grade_t5(t)),
    ("t6_strict_json", T6_PROMPT, None, lambda t, m: grade_t6(t)),
    ("t7_band_ledger_class", T7_PROMPT, None, lambda t, m: grade_t7(t)),
    ("t8_settlement_table", T8_PROMPT, None, lambda t, m: grade_t8(t)),
    ("t9_ledger_needle", T9_PROMPT, None, lambda t, m: grade_t9(t)),
]
SATURATED = ("t1_extract_json", "t2_tool_call", "t3_fix_function", "t4_fee_arithmetic", "t5_band_mean")


def run(keys):
    rows = []
    for label, model, effort in ARMS:
        for name, prompt, tools, grader in TASKS:
            text, usage, dt, err, ch, msg = call(model, effort, [{"role": "user", "content": prompt}],
                                                tools=tools, keys=keys)
            finish = (ch or {}).get("finish_reason")
            ok, note = (False, err) if err else grader(text, msg)
            if not ok and finish == "length":
                # A truncation is a BUDGET artifact, not a capability signal: the arm ran out of
                # output tokens (reasoning is billed here too) and never finished its answer.
                note = f"TRUNCATED at {MAX_TOKENS} output tokens - raise the budget, do not read this as a miss: {note}"
            rows.append({"arm": label, "model": model, "effort": effort, "task": name, "pass": ok,
                         "note": note, "finish_reason": finish, "truncated": finish == "length",
                         "prompt_tokens": usage.get("prompt_tokens"),
                         "completion_tokens": usage.get("completion_tokens"),
                         "reasoning_tokens": (usage.get("completion_tokens_details") or {}).get(
                             "reasoning_tokens"), "seconds": dt})
            print(f"  {label:32s} {name:18s} {'PASS' if ok else 'FAIL':4s} "
                  f"tok={usage.get('prompt_tokens')}/{usage.get('completion_tokens')} {dt}s  {note}")
    return rows


def summarise(rows):
    out = {}
    for r in rows:
        a = out.setdefault(r["arm"], {"model": r["model"], "effort": r["effort"], "pass": 0, "n": 0,
                                       "disc_pass": 0, "disc_n": 0, "truncated": 0,
                                       "pin": 0, "pout": 0, "sec": 0.0})
        a["n"] += 1
        a["pass"] += int(r["pass"])
        a["truncated"] += int(bool(r.get("truncated")))
        if r["task"] not in SATURATED:               # the discriminating half of the set
            a["disc_n"] += 1
            a["disc_pass"] += int(r["pass"])
        a["pin"] += r["prompt_tokens"] or 0
        a["pout"] += r["completion_tokens"] or 0
        a["sec"] += r["seconds"] or 0.0
    for _arm, a in out.items():
        pin, pout = ROUTES[a["model"]]["price"]
        a["cost_usd"] = round(a["pin"] / 1e6 * pin + a["pout"] / 1e6 * pout, 6)
        a["success"] = f"{a['pass']}/{a['n']}"
        a["discriminating"] = f"{a['disc_pass']}/{a['disc_n']}"
        a["cost_per_task_usd"] = round(a["cost_usd"] / a["n"], 6)
    return out


def bar_verdicts(summary):
    """Apply the pre-registered bar numerically: success >= incumbent AND cost <= incumbent.

    A success TIE is reported, never auto-applied — "ties keep the incumbent" means the running
    default only changes on an explicit decision, so this returns the comparison for the operator.
    """
    inc = {arm: a for arm, a in summary.items() if arm.startswith("incumbent")}
    out = {}
    for arm, a in summary.items():
        if not arm.startswith("challenger"):
            continue
        beats, loses = [], []
        for iarm, i in inc.items():
            ok = a["pass"] >= i["pass"] and a["n"] == i["n"] and a["cost_usd"] <= i["cost_usd"]
            line = (f"{iarm.strip()}: success {a['pass']}/{a['n']} vs {i['pass']}/{i['n']}, "
                    f"cost ${a['cost_usd']:.5f} vs ${i['cost_usd']:.5f}")
            (beats if ok else loses).append(line)
        out[arm.strip()] = {"clears_bar_against": beats, "does_not_clear_against": loses,
                            "note": "success TIE keeps the incumbent unless the operator promotes"}
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/model-ladder-ab.json")
    args = ap.parse_args()
    keys = load_keys()
    missing = [k for k in {r["key"] for r in ROUTES.values()} if not keys.get(k)]
    if missing:
        print("MISSING KEYS:", missing)
        return 2
    print(f"MODEL-LADDER A/B — {len(TASKS)} exact-answer tasks per arm "
          f"({len(SATURATED)} saturated, {len(TASKS) - len(SATURATED)} discriminating); "
          f"bar: success >= incumbent AND cost <= incumbent")
    rows = run(keys)
    summary = summarise(rows)
    print("\nSUMMARY")
    for arm, a in summary.items():
        print(f"  {arm:34s} {a['model']:18s} effort={(a['effort'] or '-'):5s} success={a['success']} "
              f"disc={a['discriminating']} trunc={a['truncated']} tok={a['pin']}/{a['pout']} "
              f"cost=${a['cost_usd']:.5f} wall={a['sec']:.1f}s")
    verdicts = bar_verdicts(summary)
    print("\nBAR VERDICTS")
    for arm, v in verdicts.items():
        print(f"  {arm}")
        for line in v["clears_bar_against"]:
            print(f"    CLEARS bar vs {line}")
        for line in v["does_not_clear_against"]:
            print(f"    does NOT clear  {line}")
        print(f"    {v['note']}")
    art = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "bar": "challenger replaces an incumbent iff success >= incumbent AND cost <= incumbent",
           "bar_verdicts": verdicts,
           "tasks": [t[0] for t in TASKS],
           "prices_per_1m": {m: ROUTES[m]["price"] for m in ROUTES},
           "rows": rows, "summary": summary}
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    json.dump(art, open(args.out, "w"), indent=1)
    print("\nwrote", args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
