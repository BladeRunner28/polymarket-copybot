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
MAX_TOKENS = 2500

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


TASKS = [
    ("t1_extract_json", T1_PROMPT, None, lambda t, m: grade_t1(t)),
    ("t2_tool_call", T2_PROMPT, T2_TOOLS, lambda t, m: grade_t2(m)),
    ("t3_fix_function", T3_PROMPT, None, lambda t, m: grade_t3(t)),
    ("t4_fee_arithmetic", T4_PROMPT, None, lambda t, m: grade_t4(t)),
    ("t5_band_mean", T5_PROMPT, None, lambda t, m: grade_t5(t)),
]


def run(keys):
    rows = []
    for label, model, effort in ARMS:
        for name, prompt, tools, grader in TASKS:
            text, usage, dt, err, _ch, msg = call(model, effort, [{"role": "user", "content": prompt}],
                                                 tools=tools, keys=keys)
            ok, note = (False, err) if err else grader(text, msg)
            rows.append({"arm": label, "model": model, "effort": effort, "task": name, "pass": ok,
                         "note": note, "prompt_tokens": usage.get("prompt_tokens"),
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
                                       "pin": 0, "pout": 0, "sec": 0.0})
        a["n"] += 1
        a["pass"] += int(r["pass"])
        a["pin"] += r["prompt_tokens"] or 0
        a["pout"] += r["completion_tokens"] or 0
        a["sec"] += r["seconds"] or 0.0
    for _arm, a in out.items():
        pin, pout = ROUTES[a["model"]]["price"]
        a["cost_usd"] = round(a["pin"] / 1e6 * pin + a["pout"] / 1e6 * pout, 6)
        a["success"] = f"{a['pass']}/{a['n']}"
        a["cost_per_task_usd"] = round(a["cost_usd"] / a["n"], 6)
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
    print("MODEL-LADDER A/B — 5 exact-answer tasks per arm; bar: success >= incumbent AND cost <= incumbent")
    rows = run(keys)
    summary = summarise(rows)
    print("\nSUMMARY")
    for arm, a in summary.items():
        print(f"  {arm:34s} {a['model']:18s} effort={(a['effort'] or '-'):6s} success={a['success']} "
              f"tok={a['pin']}/{a['pout']} cost=${a['cost_usd']:.5f} wall={a['sec']:.1f}s")
    art = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "bar": "challenger replaces an incumbent iff success >= incumbent AND cost <= incumbent",
           "tasks": [t[0] for t in TASKS],
           "prices_per_1m": {m: ROUTES[m]["price"] for m in ROUTES},
           "rows": rows, "summary": summary}
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    json.dump(art, open(args.out, "w"), indent=1)
    print("\nwrote", args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
