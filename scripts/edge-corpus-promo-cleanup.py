#!/usr/bin/env python3
"""LANE B CLEANUP -- promo-farm rows already sitting in data/edge-research-corpus.jsonl.

Card: edge-corpus-promo-row-cleanup (found while shipping rec-75c080bcfbe1, commit 835b6560).
The 2026-12-23 scan provenance filter rejects the sslip.io promo farm going forward, but 8 rows
scanned 2026-12-21..12-23 are already in the corpus and their URLs are in the seen index. This
script re-checks each of those 8 repos with the SAME provenance_check() the scanner uses, and only
if the filter rejects a repo does it (a) drop that row from the corpus (the full row is preserved
in data/edge-corpus-promo-dropped.jsonl) and (b) remove its seen key so re-seen suppression is not
the only thing keeping it out -- the filter itself is. Rejected verdicts are written into
seen['provenance']['verdicts'] so a future scan rejects them at 0 API calls.

Default is a DRY READ (network only, no writes). --apply performs the corpus/seen edit.
Rollback: git checkout data/edge-research-corpus.jsonl data/edge-research-seen.json
(the dropped rows are also kept verbatim in data/edge-corpus-promo-dropped.jsonl).

Level = one corpus row. Clock = corpus scanned_at (UTC). Population = rows in
data/edge-research-corpus.jsonl whose url/title/snippet names a promo host (is_promo_host).
"""
from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
DATA = os.path.join(ROOT, "data")
CORPUS = os.path.join(DATA, "edge-research-corpus.jsonl")
SEEN = os.path.join(DATA, "edge-research-seen.json")
DROPPED = os.path.join(DATA, "edge-corpus-promo-dropped.jsonl")


def load_scan():
    p = os.path.join(HERE, "pm-edge-scan.py")
    spec = importlib.util.spec_from_file_location("pm_edge_scan", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def promo_rows(rows, scan):
    out = []
    for r in rows:
        blob = " ".join(str(r.get(k) or "") for k in ("url", "title", "snippet"))
        hosts = []
        for tok in blob.replace("(", " ").replace(")", " ").replace("·", " ").split():
            t = tok.strip(".,;")
            if "://" in t:
                h = scan.url_host(t)
                if h and scan.is_promo_host(h):
                    hosts.append(h)
        if hosts:
            out.append((r, sorted(set(hosts))))
    return out


def full_name_of(url):
    u = (url or "").strip().rstrip("/")
    if "github.com/" not in u:
        return ""
    parts = u.split("github.com/", 1)[1].split("/")
    return "/".join(parts[:2]) if len(parts) >= 2 else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="edit corpus + seen (default: dry read)")
    args = ap.parse_args()

    scan = load_scan()
    rows = [json.loads(l) for l in open(CORPUS) if l.strip()]
    seen_state = json.load(open(SEEN))
    prov = seen_state.setdefault("provenance", {})
    cands = promo_rows(rows, scan)
    now = dt.datetime.now(dt.timezone.utc)
    print("EDGE-CORPUS PROMO CLEANUP  %s UTC" % now.strftime("%Y-%m-%d %H:%M"))
    print("  population: %d corpus rows, clock = scanned_at UTC, level = one corpus row" % len(rows))
    print("  promo-host rows found: %d" % len(cands))

    rejected, kept, calls_tot = [], [], 0
    for r, hosts in cands:
        full = full_name_of(r.get("url"))
        body, err = scan.http("https://api.github.com/repos/%s" % full, timeout=20)
        calls_tot += 1
        if body is None:
            meta = {}
            note = "repo metadata unavailable (%s)" % err
        else:
            try:
                meta = json.loads(body) or {}
            except Exception:
                meta = {}
            note = ""
        rec = {
            "full_name": full,
            "homepage": meta.get("homepage") or "",  # never invented: 404 repos keep it blank
            "owner": {"login": ((meta.get("owner") or {}).get("login") or full.split("/")[0])},
            "default_branch": meta.get("default_branch") or "main",
        }
        keep, why, calls, verified = scan.provenance_check(rec, prov, fetch=scan.http, now=now)
        calls_tot += calls
        stamp = (r.get("scanned_at") or "")[:16]
        print("  %-38s %s  scanned=%s  %s%s" % (
            full, "KEEP" if keep else "REJECT", stamp,
            ("why: " + why) if why else "clean by filter",
            ("  [" + note + "]") if note else ""))
        if keep:
            kept.append((r, full, why or "clean"))
        else:
            rejected.append((r, full, why))
            # same schema the scanner writes (pm-edge-scan.py L497): a future scan then rejects
            # this repo at 0 API calls even though its seen key is removed
            prov.setdefault("verdicts", {})[full] = {
                "at": now.timestamp(), "keep": False, "why": why}

    print("  filter verdict: rejected %d / kept %d (API calls this run: %d)"
          % (len(rejected), len(kept), calls_tot))
    if kept:
        for r, full, why in kept:
            print("    KEPT, stays in corpus and needs a re-audit: %s  (%s)" % (full, why))
    if not args.apply:
        print("  DRY READ: nothing written. Re-run with --apply to drop the rejected rows.")
        return 0

    drop_urls = {r.get("url") for r, _f, _w in rejected}
    annotate = {r.get("url"): why for r, _f, why in kept}
    if drop_urls or annotate:
        kept_rows = []
        for r in rows:
            if r.get("url") in drop_urls:
                continue
            if r.get("url") in annotate:
                r = dict(r)
                r["provenance_check"] = {"verdict": "unverified", "why": annotate[r.get("url")],
                                         "checked_at": now.isoformat()}
            kept_rows.append(r)
        with open(CORPUS, "w") as f:
            for r in kept_rows:
                f.write(json.dumps(r) + "\n")  # default ensure_ascii, same as the scanner's writer
        with open(DROPPED, "a") as f:
            for r, full, why in rejected:
                rec = dict(r)
                rec["promo_dropped_at"] = now.isoformat()
                rec["promo_reason"] = why
                f.write(json.dumps(rec) + "\n")
        removed = 0
        for r, full, why in rejected:
            k = scan.key_of(r)
            if k in seen_state.get("seen", {}):
                del seen_state["seen"][k]
                removed += 1
        with open(SEEN, "w") as fh:  # same writer shape as pm-edge-scan.save_seen (indent=0)
            json.dump(seen_state, fh, indent=0)
        print("  APPLIED: corpus %d -> %d rows (-%d, %d annotated unverified); seen keys removed %d; "
              "dropped rows kept verbatim in %s"
              % (len(rows), len(kept_rows), len(drop_urls), len(annotate), removed,
                 os.path.relpath(DROPPED, ROOT)))
    else:
        print("  APPLIED (no-op): nothing rejected, corpus untouched.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
