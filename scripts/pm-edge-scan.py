#!/usr/bin/env python3
"""
pm-edge-scan.py — continual external research scanner for CopyBot's edge question.

WHY
  Our own book is a ~5.9-filled-legs/day dataset. Confirming even the +3.5pp edge the lane needs
  takes ~1,523 legs = ~8.5 months of our own trading (see drafts/profitability-2mo-research-*).
  So our internal data cannot converge fast enough on its own: some of the answer has to come from
  outside — practitioners who have already solved, or already failed at, the same problem. This
  scanner is that channel, and it is meant to run on a schedule rather than be asked for once.

WHAT IT DOES
  Pulls a set of external sources, filters to items plausibly relevant to finding a LARGE-expectancy
  edge in prediction markets, dedupes against everything already seen, appends new items to a corpus,
  and prints ONLY what is new. State lives in data/edge-research-seen.json so re-runs are quiet.

  Because our maths says a marginal edge is unmeasurable in the time available, relevance is
  weighted toward mechanisms that produce LARGE effects (market making / liquidity rewards,
  cross-venue arbitrage, favourite-longshot mispricing, resolution-source latency) and away from
  generic "I built a bot" posts.

SOURCE HEALTH IS PART OF THE OUTPUT
  Every source reports OK / EMPTY / FAILED with a reason. Before 2026-12-13 the claim that "a dead
  source is never silently dropped" was false in the only mode the cron uses: --quiet returned 0
  bytes whenever there were no NEW items, so a run where all six sources failed was byte-identical
  to a quiet week. Now a total outage prints a line and exits 1, and a source that was OK on the
  previous run and is not now prints a line once (a persistently blocked source, e.g. reddit, does
  not page every 4 hours). Reddit is currently 403/404/429 from this host on both its .json API
  and its .rss feeds; pullpush.io is the best-effort substitute and is flaky by nature (small pages
  succeed, large ones time out), so it is capped and allowed to fail without killing the run.

EXIT CODES
  0  ran; new items may or may not exist
  1  hard failure (could not write state at all, or every source failed = nothing was scanned)

USAGE
  python3 scripts/pm-edge-scan.py              # scan, print new items
  python3 scripts/pm-edge-scan.py --all        # print everything found, not just new
  python3 scripts/pm-edge-scan.py --json       # machine-readable summary
  python3 scripts/pm-edge-scan.py --days 7     # recency window (default 14)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
SEEN = os.path.join(DATA, "edge-research-seen.json")
CORPUS = os.path.join(DATA, "edge-research-corpus.jsonl")
HEALTH = os.path.join(DATA, "edge-research-health.json")
UA = {"User-Agent": "copybot-edge-scan/1.0 (research; contact via repo)"}

# Query surface. Kept as data so the set is auditable rather than buried in code.
GITHUB_QUERIES = [
    "polymarket market maker",
    "polymarket arbitrage",
    "kalshi polymarket arbitrage",
    "prediction market market making bot",
    "polymarket copy trading",
    "prediction market calibration trading",
]
HF_QUERIES = ["polymarket", "prediction market", "kalshi", "market making"]
ARXIV_QUERIES = [
    'all:"prediction market" AND all:arbitrage',
    'all:"prediction market" AND all:calibration',
    'all:"market making" AND all:prediction',
    'all:polymarket',
    'all:kalshi',
]
HN_QUERIES = ["polymarket", "prediction market arbitrage", "kalshi"]
REDDIT_QUERIES = ["polymarket market making", "polymarket arbitrage", "kalshi arbitrage"]

# High-value mechanism vocabulary. An item scoring 0 here is dropped regardless of source, because
# "someone built a bot" is not information we can act on and would drown the signal.
STRONG = {
    "market mak": 5, "liquidity reward": 5, "liquidity mining": 4, "rebate": 3,
    "arbitrage": 5, "arb ": 2, "spread capture": 4, "adverse selection": 4,
    "favourite-longshot": 5, "favorite-longshot": 5, "longshot": 4, "favourite bias": 4,
    "calibration": 3, "mispricing": 4, "overround": 3, "inventory": 2,
    "copy trad": 3, "lead-lag": 5, "latency": 2, "slippage": 2,
    "backtest": 2, "sharpe": 2, "kelly": 2, "resolution": 2, "settlement": 2,
}
WEAK = {"bot": 1, "strategy": 1, "trading": 1, "api": 1, "dataset": 1, "model": 1}
NEGATIVE = {"hack": -4, "exploit": -2, "airdrop": -3, "giveaway": -5, "referral": -3,
            "promo": -3, "scam": -1, "course": -3, "subscribe": -2}


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def relevance(text: str) -> int:
    t = (text or "").lower()
    s = 0
    for k, w in STRONG.items():
        if k in t:
            s += w
    for k, w in WEAK.items():
        if k in t:
            s += w
    for k, w in NEGATIVE.items():
        if k in t:
            s += w
    return s


def http(url: str, timeout: int = 20, tries: int = 2, headers: dict | None = None) -> tuple[bytes | None, str]:
    """Returns (body, error). Never raises — a source failure is data, not an exception."""
    h = dict(UA)
    if headers:
        h.update(headers)
    last = ""
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=h)
            with urllib.request.urlopen(req, timeout=timeout) as fh:
                return fh.read(), ""
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
            if e.code in (403, 404, 429):
                # Host-level blocks do not improve on retry; fail fast and report it.
                return None, last
        except Exception as e:
            last = f"{type(e).__name__}: {str(e)[:60]}"
        if i < tries - 1:
            time.sleep(1.5 * (i + 1))
    return None, last


def add(items: list, source: str, title: str, url: str, when: datetime | None,
        text: str = "", meta: str = "") -> None:
    score = relevance(f"{title} {text} {meta}")
    if score <= 0:
        return
    items.append({
        "source": source, "title": (title or "").strip()[:300], "url": url,
        "when": when.isoformat() if when else None, "score": score,
        "meta": (meta or "")[:200], "snippet": re.sub(r"\s+", " ", (text or ""))[:400],
    })


_STUFF_RE = re.compile(r"(.{10,60}?)(?:\s*\1){2,}", re.I)
_PAYWALL_RE = re.compile(
    r"\b(http\s*402|on-?chain|bep20|erc-?20|usdt|usdc|invoice|subscription|"
    r"paid\s+api|premium\s+api|api\s*key\s+required|checkout)\b", re.I)


def classify_repo(r: dict) -> tuple:
    """Return (keep, tag, why) for a GitHub search hit.

    Filters repos with no code and labels pay-to-access feeds. Deliberately does NOT
    use stars: the best candidate audited so far (kel-reid/Kalshi-Trading-Bot) had 0
    stars, so popularity is not a quality signal here.

    Nothing is filtered silently - see the status suffix in src_github.
    """
    desc = (r.get("description") or "")
    if _STUFF_RE.search(desc):
        return False, "", "keyword-stuffed description (SEO spam)"
    if r.get("language") is None:
        # GitHub found no primary language => assets/docs only. Catches the
        # '3.5 MB of FontAwesome fonts + PNG screenshots, zero code files' case.
        return False, "", "no primary language (no code, assets/docs only)"
    if _PAYWALL_RE.search(desc):
        return True, "PAYWALL", "pay-to-access feed - validate before spending a deep dive"
    return True, "", ""


# --- provenance rejection (rec-75c080bcfbe1, approved 2026-12-21T21:59:07Z) --------------------
# Promo farms clone a real trading-bot repo, prepend one URL line to every file, add SIGNALS.md, and
# point the repo homepage at the same host. MEASURED LIVE 2026-12-24T02:1xZ over this scanner's own
# six queries (53 candidates): 5 carried homepage=https://194-242-56-10.sslip.io/m/gh, and two
# opened trees (groundmasterwhisper/kdtyhx 20 entries, rhythmanbusnips/humzat 90 entries) carry the
# promo line on the FIRST line of .env.example / .gitignore / LICENSE plus an 85-byte SIGNALS.md
# whose whole body is the URL. The same farm already put 8 rows into data/edge-research-corpus.jsonl
# (2026-12-21..12-23). Three conditions, cheapest first; a rejection is PRINTED and counted, never
# silent. A check that cannot run (API error, per-run budget) keeps the repo and is counted as
# unverified rather than silently passing as clean.
PROMO_HOST_SUFFIX_RE = re.compile(r"(^|\.)(sslip\.io|nip\.io|xip\.io|localtest\.me)$", re.I)
_IPV4_RE = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")
_URL_RE = re.compile(r"https?://[^\s)\]>\"'`]+", re.I)
PROMO_FILE_NAMES = {"signals.md", "signal.md", "promo.md"}
# Shared page hosts are one host per OWNER by construction (alice.github.io/repo-a, /repo-b), so
# they can never be evidence of a promo cluster. Measured on the 2026-12-24T02:2xZ scan: 8 of 53
# candidates had a *.github.io homepage and ONE legit repo (TheWingTheWong/dutchbook) was rejected
# by the cluster rule before this exclusion existed.
SHARED_PAGE_HOSTS = ("github.io", "gitlab.io", "pages.dev", "netlify.app", "vercel.app",
                     "readthedocs.io", "github.com")
PROVENANCE_BUDGET_PER_RUN = 12          # repo checks per scan (<=2 GitHub core calls each)
OWNER_CACHE_TTL_S = 7 * 86400


def url_host(u: str) -> str:
    m = re.match(r"^[a-z][a-z0-9+.-]*://([^/:?#]+)", (u or "").strip(), re.I)
    return (m.group(1) if m else "").rstrip(".").lower()


def is_shared_page_host(host: str) -> bool:
    h = (host or "").strip().rstrip(".").lower()
    return any(h == s or h.endswith("." + s) for s in SHARED_PAGE_HOSTS)


def is_promo_host(host: str) -> bool:
    h = (host or "").strip().rstrip(".").lower()
    if not h:
        return False
    return bool(_IPV4_RE.match(h) or PROMO_HOST_SUFFIX_RE.search(h))


def promo_url_in_text(text: str) -> str:
    for m in _URL_RE.finditer(text or ""):
        if is_promo_host(url_host(m.group(0))):
            return m.group(0)[:100]
    return ""


def is_promo_file_body(text: str) -> bool:
    """A file whose entire non-empty body is one URL (the SIGNALS.md shape: 85-88 bytes)."""
    lines = [ln.strip().lstrip("#/<!-").strip() for ln in (text or "").strip().splitlines() if ln.strip()]
    return len(lines) == 1 and bool(re.fullmatch(r"https?://\S+", lines[0]))


def promo_header_hit(text: str) -> str:
    """The farm prepends its URL as a comment header: measured on the first line of every file.
    Only the first 3 non-empty lines count, so a bare-IP example deep in a README is not a hit."""
    seen = 0
    for ln in (text or "").splitlines():
        if not ln.strip():
            continue
        seen += 1
        hit = promo_url_in_text(ln)
        if hit:
            return hit
        if seen >= 3:
            break
    return ""


def tree_fingerprint(tree: list) -> tuple:
    """(fingerprint, n_paths) over BLOB PATHS, not shas: the farm rewrites every file (the prepended
    line changes every blob sha) while the path set is the source repo's plus its promo file.
    Root-level blobs <=200 bytes and promo-named files are excluded -- that is the promo file."""
    promo = set()
    for e in tree:
        if e.get("type") != "blob":
            continue
        p = e.get("path", "")
        if "/" not in p and (p.lower() in PROMO_FILE_NAMES or (e.get("size") or 0) <= 200):
            promo.add(p)
    paths = sorted(e["path"] for e in tree if e.get("type") == "blob" and e.get("path") not in promo)
    return hashlib.sha1("\n".join(paths).encode()).hexdigest()[:16], len(paths)


def provenance_check(r: dict, prov: dict, fetch=None, now: datetime | None = None) -> tuple:
    """(keep, why, api_calls, verified) for a GitHub hit that passed classify_repo.

    Conditions (rec-75c080bcfbe1): (c) the repo's own homepage host is a promo host, or the owner's
    public repos share that homepage host; (b) a file body carries a promo URL as a header line or
    IS nothing but the URL; (a) the tree is another recorded repo's tree plus promo files.
    prov holds the caches (verdicts / owners / trees) and is persisted in the seen-state file.
    """
    fetch = fetch or http
    now_s = (now or now_utc()).timestamp()
    calls = 0
    full = (r.get("full_name") or "").strip()
    home = (r.get("homepage") or "").strip()
    h = url_host(home)
    if h and is_promo_host(h):
        return False, f"repo homepage is a promo host ({h})", calls, True
    verdicts = prov.setdefault("verdicts", {})
    prior = verdicts.get(full)
    if prior and (now_s - float(prior.get("at") or 0)) < OWNER_CACHE_TTL_S:
        if prior.get("keep") is False:
            return False, str(prior.get("why") or "provenance reject (cached)"), calls, True
        return True, "", calls, True
    owner = ((r.get("owner") or {}).get("login") or full.split("/")[0]).strip()
    owners = prov.setdefault("owners", {})
    oc = owners.get(owner)
    if not oc or (now_s - float(oc.get("at") or 0)) >= OWNER_CACHE_TTL_S:
        body, err = fetch(f"https://api.github.com/users/{owner}/repos?per_page=100&sort=updated", timeout=20)
        calls += 1
        hosts: dict = {}
        n = 0
        if body is not None:
            try:
                repos = json.loads(body)
            except Exception:
                repos = None
            if isinstance(repos, list):
                n = len(repos)
                for rr in repos:
                    hh = url_host(rr.get("homepage") or "")
                    if hh:
                        hosts[hh] = hosts.get(hh, 0) + 1
            else:
                err = "bad json from owner repos"
        owners[owner] = {"at": now_s, "hosts": hosts, "n": n, "err": err}
        oc = owners[owner]
    hosts = (oc or {}).get("hosts") or {}
    if h and not is_shared_page_host(h) and hosts.get(h, 0) >= 2:
        return False, f"owner {owner} has {hosts[h]} public repos sharing homepage host {h}", calls, True
    promo_hosts = sorted((k, v) for k, v in hosts.items() if is_promo_host(k))
    if promo_hosts:
        return False, f"owner {owner} has {promo_hosts[0][1]} public repos pointing at promo host {promo_hosts[0][0]}", calls, True
    br = r.get("default_branch") or "main"
    tb, terr = fetch(f"https://api.github.com/repos/{full}/git/trees/{br}?recursive=1", timeout=25)
    calls += 1
    tree = None
    if tb is not None:
        try:
            tree = (json.loads(tb) or {}).get("tree")
        except Exception:
            tree = None
    if not tree:
        return True, f"provenance unverified ({terr or 'no tree'})", calls, False
    # (b) promo URL in a file body -- raw.githubusercontent.com, not counted against the API quota
    names = [e["path"] for e in tree if e.get("type") == "blob" and "/" not in e["path"]]
    pref = [n for n in names if n.lower() in ("readme.md", "readme", ".gitignore", ".env.example", "license")
            or n.lower() in PROMO_FILE_NAMES]
    probe = (pref + [n for n in names if n not in pref])[:4]
    for p in probe:
        rb, _rerr = fetch(f"https://raw.githubusercontent.com/{full}/HEAD/{p}", timeout=15)
        if rb is None:
            continue
        txt = rb[:4000].decode("utf-8", "replace")
        if is_promo_file_body(txt):
            return False, f"{p} is a promo file (its whole body is one URL: {promo_url_in_text(txt)})", calls, True
        hit = promo_header_hit(txt)
        if hit:
            return False, f"promo URL prepended in {p} header ({hit})", calls, True
    # (a) tree identity -- the source repo's path set plus its promo file
    fp, npaths = tree_fingerprint(tree)
    trees = prov.setdefault("trees", {})
    other = trees.get(fp)
    if other and other != full and npaths >= 3:
        return False, f"tree is {other}'s tree plus promo files ({npaths} paths)", calls, True
    trees[fp] = full
    return True, "", calls, True


def self_test() -> int:
    """Stubbed-fetch arms for the provenance filter. No network, no state writes."""
    fails: list = []

    def chk(name: str, cond: bool) -> None:
        if not cond:
            fails.append(name)
        print(("PASS " if cond else "FAIL ") + name)

    chk("sslip host is promo", is_promo_host("194-242-56-10.sslip.io"))
    chk("bare IPv4 host is promo", is_promo_host("10.1.2.3"))
    chk("normal hosts are not promo", not is_promo_host("github.com") and not is_promo_host("dradis.live"))
    chk("url_host parses", url_host("https://194-242-56-10.sslip.io/m/gh") == "194-242-56-10.sslip.io")
    chk("header promo hit", bool(promo_header_hit("# \U0001f4e1 Signals \u2192 https://194-242-56-10.sslip.io/m/gh\n# ---")))
    chk("deep link is not a header hit", not promo_header_hit("one\ntwo\nthree\nhttp://10.0.0.1/x\n"))
    chk("promo file body", is_promo_file_body("https://194-242-56-10.sslip.io/m/gh\n"))
    chk("licence body is not a promo file", not is_promo_file_body("MIT License\n\nPermission is hereby granted"))
    t1 = [{"path": "SIGNALS.md", "type": "blob", "size": 85}, {"path": "tiny.txt", "type": "blob", "size": 20},
          {"path": "a.py", "type": "blob", "size": 900}, {"path": "src/b.py", "type": "blob", "size": 900}]
    t2 = [{"path": "a.py", "type": "blob", "size": 950}, {"path": "src/b.py", "type": "blob", "size": 950}]
    chk("promo file ignored in fingerprint", tree_fingerprint(t1)[0] == tree_fingerprint(t2)[0])
    chk("different path sets differ", tree_fingerprint(t1)[0] != tree_fingerprint([
        {"path": "a.py", "type": "blob", "size": 900}, {"path": "src/c.py", "type": "blob", "size": 900}])[0])

    def mk(paths, raw=None, owner_repos=None, fail=None):
        tree_body = json.dumps({"tree": [{"path": p, "type": "blob",
                                          "size": 50 if p.lower().endswith(".md") else 900} for p in paths]}).encode()

        def fetch(url, timeout=20):  # noqa: ANN001
            if fail and fail in url:
                return None, "HTTP 500"
            if "/git/trees/" in url:
                return tree_body, ""
            if "/users/" in url:
                return json.dumps(owner_repos or []).encode(), ""
            if "raw.githubusercontent.com" in url:
                p = url.split("/HEAD/", 1)[-1]
                if raw and p in raw:
                    return raw[p], ""
                return None, "HTTP 404"
            return None, "HTTP 404"

        return fetch

    base = {"full_name": "x/clean", "homepage": "", "owner": {"login": "x"}, "default_branch": "main"}
    prov = {}
    keep, why, _c, verified = provenance_check(
        base, prov, fetch=mk(["README.md", "a.py", "src/b.py", "src/c.py"], raw={"README.md": b"# bot\nworks\n"}))
    chk("clean repo kept", keep and verified)
    chk("shared page host is not a cluster signal",
        is_shared_page_host("alice.github.io") and is_shared_page_host("proj.pages.dev")
        and not is_shared_page_host("shop.example"))
    keep, why, _c, verified = provenance_check(
        dict(base, full_name="p/pages", homepage="https://alice.github.io/repo-a"),
        {}, fetch=mk(["README.md", "a.py"], owner_repos=[{"homepage": "https://alice.github.io/repo-a"},
                                                         {"homepage": "https://alice.github.io/repo-b"}]))
    chk("github.io owner kept", keep and verified)

    pr = dict(base, full_name="y/promo", homepage="https://194-242-56-10.sslip.io/m/gh")
    keep, why, calls, _v = provenance_check(pr, {}, fetch=mk(["README.md", "a.py"]))
    chk("promo homepage rejected without a call", (not keep) and calls == 0 and "homepage" in why)

    keep, why, _c, _v = provenance_check(
        dict(base, full_name="z/hdr"), {}, fetch=mk(["README.md", "a.py"],
                                                    raw={"README.md": b"# Signals \u2192 https://194-242-56-10.sslip.io/m/gh\n# bot\n"}))
    chk("prepended header rejected", (not keep) and "header" in why)

    keep, why, _c, _v = provenance_check(
        dict(base, full_name="z/sig"), {}, fetch=mk(["SIGNALS.md", "README.md", "a.py"],
                                                    raw={"SIGNALS.md": b"https://194-242-56-10.sslip.io/m/gh\n"}))
    chk("SIGNALS.md promo file rejected", (not keep) and "promo file" in why)

    keep, why, _c, _v = provenance_check(
        dict(base, full_name="z/owner", homepage="https://shop.example"),
        {}, fetch=mk(["README.md", "a.py"], owner_repos=[{"homepage": "https://shop.example"},
                                                         {"homepage": "https://shop.example"}]))
    chk("owner sharing one homepage host rejected", (not keep) and "sharing homepage host" in why)

    keep, why, _c, _v = provenance_check(
        dict(base, full_name="z/owner2"), {},
        fetch=mk(["README.md", "a.py"], owner_repos=[{"homepage": "https://194-242-56-10.sslip.io/m/gh"}]))
    chk("owner pointing at a promo host rejected", (not keep) and "promo host" in why)

    keep, why, _c, verified = provenance_check(
        dict(base, full_name="z/fail"), {}, fetch=mk(["README.md", "a.py"], fail="/git/trees/"))
    chk("tree fetch failure keeps and marks unverified", keep and not verified)

    prov = {}
    keep, _w, _c, _v = provenance_check(dict(base, full_name="src/repo"), prov,
                                        fetch=mk(["README.md", "a.py", "src/b.py", "lib/d/e.py"],
                                                 raw={"README.md": b"# bot\n"}))
    chk("first repo recorded", keep)
    keep, why, _c, _v = provenance_check(dict(base, full_name="clone/repo2"), prov,
                                         fetch=mk(["SIGNALS.md", "README.md", "a.py", "src/b.py", "lib/d/e.py"],
                                                  raw={"README.md": b"# bot\n"}))
    chk("same tree plus promo file rejected", (not keep) and "tree is src/repo" in why)

    print("SELF-TEST " + ("PASS" if not fails else "FAIL (" + ", ".join(fails) + ")"))
    return 0 if not fails else 1


def src_github(cutoff: datetime, seen_keys: set | None = None, prov: dict | None = None) -> tuple[list, str]:
    out: list = []
    errs: list = []
    dropped: list = []
    budget = {"left": PROVENANCE_BUDGET_PER_RUN}
    unverified = 0
    for q in GITHUB_QUERIES:
        url = ("https://api.github.com/search/repositories?q=" + urllib.parse.quote(q)
               + "&sort=updated&order=desc&per_page=10")
        body, err = http(url, timeout=25)
        if err or body is None:
            errs.append(f"{q}: {err or 'no body'}")
            continue
        try:
            j = json.loads(body)
        except Exception as e:
            errs.append(f"{q}: bad json {type(e).__name__}")
            continue
        for r in j.get("items", []):
            upd = r.get("pushed_at") or r.get("updated_at")
            when = None
            if upd:
                try:
                    when = datetime.fromisoformat(upd.replace("Z", "+00:00"))
                except Exception:
                    pass
            if when and when < cutoff:
                continue
            keep, tag, why = classify_repo(r)
            if not keep:
                dropped.append(f"{r.get('full_name')}: {why}")
                continue
            # Provenance (rec-75c080bcfbe1): only for hits that passed the filter and are NOT
            # already in the seen index (a seen repo was screened on an earlier run), and within a
            # per-run API budget. Rejections land in `dropped` so they stay visible.
            gkey = re.sub(r"[?#].*$", "", (r.get("html_url") or "").rstrip("/")).lower()
            if prov is not None and not (seen_keys and gkey in seen_keys):
                if budget["left"] <= 0:
                    unverified += 1
                else:
                    pkeep, pwhy, pcalls, pver = provenance_check(r, prov)
                    budget["left"] -= pcalls
                    if not pkeep:
                        prov.setdefault("verdicts", {})[r.get("full_name", "")] = {
                            "at": now_utc().timestamp(), "keep": False, "why": pwhy}
                        dropped.append(f"{r.get('full_name')}: provenance: {pwhy}")
                        continue
                    if pver:
                        prov.setdefault("verdicts", {})[r.get("full_name", "")] = {
                            "at": now_utc().timestamp(), "keep": True, "why": ""}
                    else:
                        unverified += 1
            extra = f"stars={r.get('stargazers_count')} lang={r.get('language')}"
            if tag:
                extra = f"[{tag}] " + extra
            add(out, "github", r.get("full_name", ""), r.get("html_url", ""), when,
                r.get("description") or "", extra)
    status = "OK" if out else ("FAILED " + "; ".join(errs[:3]) if errs else "EMPTY")
    # Filtering must be VISIBLE: a silent filter looks like a quiet week and hides candidate loss.
    # A provenance check that could not run (API error / per-run budget) is counted, not assumed clean.
    if dropped or unverified:
        status += f"(-{len(dropped)} filtered"
        if unverified:
            status += f", {unverified} unverified"
        status += ")"
        for d in dropped[:5]:
            print(f"[edge-scan] github filter: {d}", file=sys.stderr)
    return out, status


def src_huggingface(cutoff: datetime) -> tuple[list, str]:
    out: list = []
    errs = []
    for q in HF_QUERIES:
        for kind in ("models", "datasets"):
            url = f"https://huggingface.co/api/{kind}?search={urllib.parse.quote(q)}&limit=10&sort=lastModified&direction=-1"
            body, err = http(url, timeout=20)
            if err or body is None:
                errs.append(f"{kind}/{q}: {err or 'no body'}")
                continue
            try:
                arr = json.loads(body)
            except Exception:
                continue
            if not isinstance(arr, list):
                continue
            for r in arr:
                rid = r.get("id") or r.get("modelId") or ""
                lm = r.get("lastModified") or ""
                when = None
                if lm:
                    try:
                        when = datetime.fromisoformat(lm.replace("Z", "+00:00"))
                    except Exception:
                        pass
                if when and when < cutoff:
                    continue
                link = f"https://huggingface.co/{'datasets/' if kind == 'datasets' else ''}{rid}"
                add(out, f"hf-{kind}", rid, link, when, "", f"downloads={r.get('downloads')}")
    status = "OK" if out else ("FAILED " + "; ".join(errs[:2]) if errs else "EMPTY")
    return out, status


def src_arxiv(cutoff: datetime) -> tuple[list, str]:
    out: list = []
    errs = []
    for q in ARXIV_QUERIES:
        url = ("http://export.arxiv.org/api/query?search_query=" + urllib.parse.quote(q)
               + "&sortBy=submittedDate&sortOrder=descending&max_results=8")
        body, err = http(url, timeout=25)
        if err or body is None:
            errs.append(f"{q[:28]}: {err or 'no body'}")
            continue
        try:
            root = ET.fromstring(body)
        except Exception as e:
            errs.append(f"xml {type(e).__name__}")
            continue
        ns = {"a": "http://www.w3.org/2005/Atom"}
        for e in root.findall("a:entry", ns):
            title = (e.findtext("a:title", "", ns) or "").strip()
            link = e.findtext("a:id", "", ns) or ""
            pub = e.findtext("a:published", "", ns)
            summ = e.findtext("a:summary", "", ns) or ""
            when = None
            if pub:
                try:
                    when = datetime.fromisoformat(pub.replace("Z", "+00:00"))
                except Exception:
                    pass
            if when and when < cutoff:
                continue
            add(out, "arxiv", title, link, when, summ)
    status = "OK" if out else ("FAILED " + "; ".join(errs[:2]) if errs else "EMPTY")
    return out, status


def src_hn(cutoff: datetime) -> tuple[list, str]:
    out: list = []
    errs = []
    for q in HN_QUERIES:
        url = ("https://hn.algolia.com/api/v1/search?query=" + urllib.parse.quote(q)
               + "&tags=story&hitsPerPage=15")
        body, err = http(url, timeout=20)
        if err or body is None:
            errs.append(f"{q}: {err or 'no body'}")
            continue
        try:
            j = json.loads(body)
        except Exception:
            continue
        for h in j.get("hits", []):
            ts = h.get("created_at_i")
            when = datetime.fromtimestamp(ts, tz=timezone.utc) if ts else None
            if when and when < cutoff:
                continue
            title = h.get("title") or ""
            link = h.get("url") or f"https://news.ycombinator.com/item?id={h.get('objectID')}"
            add(out, "hn", title, link, when, "", f"points={h.get('points')} comments={h.get('num_comments')}")
    status = "OK" if out else ("FAILED " + "; ".join(errs[:2]) if errs else "EMPTY")
    return out, status


def src_reddit(cutoff: datetime) -> tuple[list, str]:
    """
    Reddit is host-blocked here: www.reddit.com returns 403 on .json and 404/429 on .rss.
    pullpush.io is the archive substitute. It is slow and irregular, so pages are capped small and
    a timeout is reported rather than retried forever. NO OAuth token is configured; if the operator
    ever supplies one this function should be replaced by the official API, which is the only
    reliable path.
    """
    out: list = []
    errs = []
    # pullpush is slow and irregular: one query per run, capped small, one attempt. Rotating means a
    # bad window costs one query rather than a 3x timeout stall in the middle of a cron tick.
    q = REDDIT_QUERIES[int(time.time() // 3600) % len(REDDIT_QUERIES)]
    for q in [q]:
        url = ("https://api.pullpush.io/reddit/search/submission/?q=" + urllib.parse.quote(q)
               + "&size=10&sort=desc")
        body, err = http(url, timeout=25, tries=1)
        if err or body is None:
            errs.append(f"{q[:24]}: {err or 'no body'}")
            continue
        try:
            rows = json.loads(body).get("data", [])
        except Exception as e:
            errs.append(f"json {type(e).__name__}")
            continue
        for r in rows:
            ts = r.get("created_utc")
            when = datetime.fromtimestamp(ts, tz=timezone.utc) if ts else None
            if when and when < cutoff:
                continue
            permalink = "https://reddit.com" + (r.get("permalink") or "")
            add(out, "reddit", r.get("title") or "", permalink, when,
                r.get("selftext") or "", f"r/{r.get('subreddit')} score={r.get('score')}")
    if not out and errs:
        return [], "FAILED " + "; ".join(errs[:2])
    if not out:
        return [], "EMPTY (host-blocked; pullpush returned nothing usable)"
    return out, "OK via pullpush (www.reddit.com is 403 from this host)"


# X / Twitter via the xurl CLI (installed 2026-12-03, v1.3.4, /opt/homebrew/bin/xurl).
# COST: X has NO free tier in 2026. Reads are metered at $0.005 per post, +$0.010 per author
# profile since 2026-11-22. New accounts get one-time credits ($20 on first purchase + up to $50
# matching first auto-recharge, expiring 90 days). So this source is deliberately TINY: one query
# per run, 10 posts, no author expansion. At a 4h cadence that is ~60 post reads/day = ~$0.30/day
# = ~$9/month, which the free credits cover for months. Do NOT raise max_results without the
# operator approving the spend.
X_QUERIES = ["polymarket market making", "polymarket arbitrage", "kalshi arbitrage"]


def src_x(cutoff: datetime) -> tuple[list, str]:
    xurl = "/opt/homebrew/bin/xurl"
    if not os.path.exists(xurl):
        return [], "UNAVAILABLE (xurl not installed)"
    # "Not configured" must read as UNAVAILABLE, never FAILED: a permanent FAILED on a source that
    # simply has no credentials looks identical to a broken source and gets ignored within a week.
    try:
        chk = subprocess.run([xurl, "auth", "apps", "list"], capture_output=True, text=True, timeout=20)
        listing = (chk.stdout or "") + (chk.stderr or "")
        if chk.returncode != 0:
            return [], f"UNAVAILABLE (auth probe rc={chk.returncode})"
        if "no apps registered" in listing.lower():
            return [], "UNAVAILABLE (no X app registered - needs client-id/secret)"
    except Exception as e:
        return [], f"UNAVAILABLE (auth probe {type(e).__name__})"

    q = X_QUERIES[int(time.time() // 3600) % len(X_QUERIES)]
    url = ("/2/tweets/search/recent?query=" + urllib.parse.quote(q + " -is:retweet lang:en")
           + "&max_results=10&tweet.fields=created_at,public_metrics")
    try:
        r = subprocess.run([xurl, "--auth", "app", url], capture_output=True, text=True, timeout=40)
    except Exception as e:
        return [], f"FAILED (xurl call {type(e).__name__})"
    if r.returncode != 0:
        detail = (r.stderr or r.stdout).strip()
        if "auth" in detail.lower() or "credential" in detail.lower() or "401" in detail:
            return [], f"UNAVAILABLE (auth: {detail[:90]})"
        return [], f"FAILED (xurl rc={r.returncode}: {detail[:100]})"
    try:
        j = json.loads(r.stdout)
    except Exception:
        return [], "FAILED (xurl returned non-JSON)"
    if "errors" in j and "data" not in j:
        return [], f"FAILED ({str(j['errors'])[:100]})"

    out: list = []
    for t in j.get("data", []):
        ca = t.get("created_at") or ""
        when = None
        if ca:
            try:
                when = datetime.fromisoformat(ca.replace("Z", "+00:00"))
            except Exception:
                pass
        if when and when < cutoff:
            continue
        m = t.get("public_metrics") or {}
        add(out, "x", (t.get("text") or "")[:180],
            f"https://x.com/i/web/status/{t.get('id')}", when, t.get("text") or "",
            f"likes={m.get('like_count')} rt={m.get('retweet_count')}")
    if not out:
        return [], "EMPTY (no matching posts in window)"
    return out, "OK via xurl (metered: $0.005/post read)"


def load_seen() -> dict:
    if os.path.exists(SEEN):
        try:
            with open(SEEN) as fh:
                return json.load(fh)
        except Exception:
            pass
    return {"seen": {}, "runs": 0}


def save_seen(state: dict) -> None:
    os.makedirs(DATA, exist_ok=True)
    tmp = SEEN + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(state, fh, indent=0)
    os.replace(tmp, SEEN)


def load_prev_health() -> dict:
    """Previous run's per-source status, for OK -> not-OK transition detection.

    A parse failure returns {} which makes every currently-bad source look 'newly bad', i.e. it
    fails loud rather than swallowing the fact that the baseline is unknown.
    """
    try:
        with open(HEALTH) as fh:
            return (json.load(fh) or {}).get("sources") or {}
    except Exception:
        return {}


def source_warning(health: dict, prev: dict) -> str:
    """Does this run's source health justify breaking --quiet's silence?

    Silence is the cron contract, so this fires only on (a) every source bad = nothing was scanned
    at all, or (b) a source that was OK last run and is not now. A persistently host-blocked source
    that was already bad last run stays quiet instead of paging every 4 hours.
    """
    if not health:
        return ""
    bad = {k: str(v.get("status", "")) for k, v in health.items()
           if not str(v.get("status", "")).startswith("OK")}
    n_ok = len(health) - len(bad)
    newly_bad = sorted(k for k in bad
                       if str((prev.get(k) or {}).get("status", "")).startswith("OK"))
    if n_ok and not newly_bad:
        return ""
    who = "; ".join(f"{k}={bad[k][:44]}" for k in sorted(bad))
    tag = "ALL SOURCES DOWN" if not n_ok else f"SOURCE DEGRADED ({','.join(newly_bad)})"
    return f"edge scan {tag}: {n_ok}/{len(health)} OK — {who}"


def key_of(it: dict) -> str:
    return re.sub(r"[?#].*$", "", (it.get("url") or "").rstrip("/")).lower() or (it.get("title") or "").lower()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=14)
    ap.add_argument("--self-test", action="store_true",
                    help="run the provenance-filter stubbed-fetch arms; no network, no writes")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--min-score", type=int, default=3)
    ap.add_argument("--quiet", action="store_true",
                    help="print NOTHING when there is no new item — the cron watchdog pattern")
    args = ap.parse_args()
    if args.self_test:
        return self_test()

    cutoff = now_utc() - timedelta(days=args.days)
    prev_health = load_prev_health()
    state = load_seen()
    seen = state.get("seen", {})
    prov = state.setdefault("provenance", {})
    seen_keys = set(seen.keys())

    sources = [("github", lambda c: src_github(c, seen_keys, prov)), ("huggingface", src_huggingface),
               ("arxiv", src_arxiv), ("hn", src_hn), ("reddit", src_reddit), ("x", src_x)]
    found: list = []
    health: dict = {}
    for name, fn in sources:
        t0 = time.time()
        try:
            items, status = fn(cutoff)
        except Exception as e:  # a source must never kill the scan
            items, status = [], f"FAILED (uncaught {type(e).__name__}: {e})"
        health[name] = {"status": status, "items": len(items), "seconds": round(time.time() - t0, 1)}
        found.extend(items)

    # dedupe within this run, then against history
    uniq: dict[str, dict] = {}
    for it in found:
        if it["score"] < args.min_score:
            continue
        k = key_of(it)
        if k not in uniq or it["score"] > uniq[k]["score"]:
            uniq[k] = it

    fresh = {k: v for k, v in uniq.items() if k not in seen}
    fresh_sorted = sorted(fresh.values(), key=lambda x: (-x["score"], x["when"] or ""))

    # persist
    os.makedirs(DATA, exist_ok=True)
    with open(CORPUS, "a") as fh:
        for it in fresh_sorted:
            fh.write(json.dumps({"scanned_at": now_utc().isoformat(), **it}) + "\n")
    stamp = now_utc().isoformat()
    for k, it in fresh.items():
        seen[k] = {"first_seen": stamp, "score": it["score"], "source": it["source"]}
    # keep the seen index bounded: it only needs to cover what the sources can still return
    if len(seen) > 40000:
        keep = sorted(seen.items(), key=lambda kv: kv[1].get("first_seen", ""), reverse=True)[:30000]
        seen = dict(keep)
    state["seen"] = seen
    state["runs"] = state.get("runs", 0) + 1
    state["last_run"] = stamp
    state["health"] = health
    save_seen(state)
    with open(HEALTH, "w") as fh:
        json.dump({"at": stamp, "window_days": args.days, "sources": health,
                   "total_after_filter": len(uniq), "new": len(fresh_sorted)}, fh, indent=2)

    if args.json:
        print(json.dumps({"at": stamp, "health": health, "new": len(fresh_sorted),
                          "items": fresh_sorted[:40]}, indent=2))
        return 0

    # Watchdog contract: on a quiet run with no news, emit ZERO bytes so the scheduler sends
    # nothing at all. Anything printed here becomes a Discord message, so silence is the feature —
    # unless the silence is caused by the sources failing, which is not a quiet week.
    warn = source_warning(health, prev_health)
    if args.quiet and not fresh_sorted and not args.all:
        if warn:
            print(warn)
            return 1 if not any(str(v.get("status", "")).startswith("OK") for v in health.values()) else 0
        return 0

    # human digest
    shown = uniq.values() if args.all else fresh_sorted
    print(f"edge scan {stamp[:16]}Z  window={args.days}d  candidates={len(uniq)}  NEW={len(fresh_sorted)}")
    print("sources: " + " | ".join(f"{k}={v['status'][:34]}" for k, v in health.items()))
    if warn:
        print(warn)
    if not fresh_sorted and not args.all:
        print("\nnothing new — no candidate survived the filter that was not already in the corpus.")
        return 0
    print()
    for it in list(shown)[:40]:
        when = (it["when"] or "")[:10]
        print(f"[{it['score']:2d}] {it['source']:7s} {when}  {it['title'][:96]}")
        print(f"        {it['url']}")
        if it.get("meta"):
            print(f"        {it['meta']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
