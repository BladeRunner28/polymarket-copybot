#!/usr/bin/env python3
"""
Deterministic signature of the APPROVAL-QUEUE set, for gating a cron job.

WHY: the user wants approval requests "as they come up" AND a 09:00/20:00 digest. A job that simply
runs often would notify on every tick whether or not anything changed. This prints ONLY the approval
queue, in a stable order, with no timestamps and no volatile fields -- so a cron `monitor` can skip the
LLM run entirely while the set is unchanged and wake it the moment a NEW approval item appears.

WHAT "IN THE QUEUE" MEANS (corrected 2026-12-01): a card carrying `awaiting-approval` or `lane-a` is a
DECLARATION by the worker, not a decision by the operator. The operator's decision lives in
data/approvals.json (the store the page reads and the decide route writes). The first version of this
gate printed the tag set alone, so a card whose ask had already been approved on the page still printed
as if it were waiting -- measured 2026-12-01: 36 tagged cards, 33 of them ALREADY DECIDED (approved
between 2026-11-12 and 2026-11-29, per `apr-<card id>` items in the store), 3 closed and store-excluded,
0 pending. Every digest since 2026-11-12 that quoted "N cards tagged awaiting-approval" as a pending
queue was over-reading the tag. The store is the authority; the tag is an assertion to be resolved.

SINCE 2026-11-11 the cron alert keys on scripts/cron-gates/approval-store-signature.py instead. This
gate stays useful because roadmap tags are what WORKERS read (and what this digest quotes), so it must
not restate a decided ask as undecided.

Output contract: one line per item, `<STATE> | <id> | <title>`, stable order; empty string when the
queue is empty. States:
  PENDING                tagged and no decision in the store (the safe direction)
  PENDING-NO-ITEM        tagged, store has no item for it AND does not list it as closed
  PENDING (store:<id>)   a pending ask in the store with NO roadmap card -- an inbox `recommend.py`
                         item. Added 2026-12-04: the card-only population printed 0 while ten such
                         asks were waiting on the page, so the digest and /approvals could disagree.
  APPROVED:<YYYY-MM-DD>  decided approved on the approvals page (application is the operator's step)
  PICK-MISSING:<YYYY-MM-DD>  approved, but the ask declares options and NO option was chosen --
                         "yes" to a question with no answer. Measured 2026-12-06: two live items had
                         been in this state since 11-29 and 12-03 while printing as APPROVED, and the
                         store is sticky, so they were dead-ended. Not decided; keeps paging.
  PICK-INVALID:<YYYY-MM-DD>  approved with a recorded choice that is not among the declared options
                         (hand-edited or rotted store) -- also not decided.
  DECLINED               decided declined, but the card still advertises the ask -- a real mismatch
  CLOSED-STORE-EXCLUDED  store excluded/retired it with a reason (card closed, tag left behind)
  AMBIGUOUS:<n>          more than one store item matches the card id; refuse to guess
A summary goes to stderr, so stdout stays byte-stable for change detection.
"""
import json
import os
import sys

def _find_repo_root(start: str) -> str:
    """Walk up until data/roadmap.json exists.

    The script lives in scripts/cron-gates/, so counting dirname() levels is fragile — the first
    version counted two and resolved to scripts/, where roadmap.json does not exist and the gate
    reported SIGNATURE-ERROR on a perfectly good repo. Search for the marker instead.
    """
    p = os.path.abspath(start)
    for _ in range(8):
        if os.path.isfile(os.path.join(p, "data", "roadmap.json")):
            return p
        parent = os.path.dirname(p)
        if parent == p:
            break
        p = parent
    return os.path.dirname(os.path.dirname(os.path.abspath(start)))


ROOT = _find_repo_root(os.path.dirname(os.path.abspath(__file__)))
# 2026-12-06: overridable so the cross-implementation test (tests/approvals-choice.test.ts) can run
# THIS gate over a fixture pair and compare its verdicts with src/lib/approvals-choice.ts. Two
# implementations of one rule are only safe if a test pins them to each other; before this the gate
# could only be exercised against the live store.
CARD = os.environ.get("APPROVAL_QUEUE_CARD") or os.path.join(ROOT, "data", "roadmap.json")
STORE = os.environ.get("APPROVAL_QUEUE_STORE") or os.path.join(ROOT, "data", "approvals.json")

# Truncated ids exist in the store (e.g. apr-profit-mainpath-short-tenor-cl for ...-clip), so a prefix
# match is needed; the floor keeps it from matching unrelated cards.
MIN_PREFIX = 18


def _norm(s: str) -> str:
    s = str(s or "")
    return s[4:] if s.startswith("apr-") else s


def _item_matches_card(iid: str, cid: str) -> bool:
    """The SAME rule resolve() matches on, exposed so the store-only pass cannot disagree with it."""
    if iid == "apr-" + cid:
        return True
    nid = _norm(iid)
    k = min(len(cid), len(nid))
    return k >= MIN_PREFIX and nid[:k] == cid[:k]


def _options(item):
    """Declared options as [(key, label), ...] — the SAME normalisation as normalizeOptions() in
    src/lib/approvals-choice.ts (bare string, "key|label", or {key,label}; dedupe on key; drop junk).
    """
    raw = item.get("options")
    if not isinstance(raw, list):
        return []
    out, seen = [], set()
    for e in raw:
        key = label = ""
        if isinstance(e, str):
            s = e.strip()
            if not s:
                continue
            k, _sep, lab = s.partition("|")
            key, label = k.strip(), lab.strip()
        elif isinstance(e, dict):
            key = str(e.get("key") or "").strip()
            label = str(e.get("label") or "").strip()
        else:
            continue
        if not key or key in seen:
            continue
        seen.add(key)
        out.append((key, label or key))
    return out


def _pick_state(item):
    """None when the item is not a pick; otherwise open | missing | decided | invalid."""
    opts = _options(item)
    if len(opts) < 2:
        return None
    st = str(item.get("status") or "pending")
    if st == "declined":
        return None
    if st != "approved":
        return "open"
    choice = item.get("choice")
    choice = choice.strip() if isinstance(choice, str) else ""
    if not choice:
        return "missing"
    if choice not in {k for k, _ in opts}:
        return "invalid"
    return "decided"


def resolve(cid: str, items, closed):
    """Return (state, note) for one card id. Pure: no IO, so the self-test can pin every branch."""
    hits = []
    for i in items or []:
        iid = str(i.get("id") or "")
        if not iid:
            continue
        if iid == "apr-" + cid:
            hits.append(i)
            continue
        nid = _norm(iid)
        k = min(len(cid), len(nid))
        if k >= MIN_PREFIX and nid[:k] == cid[:k]:
            hits.append(i)
    distinct = {str(i.get("id")): i for i in hits}
    if len(distinct) > 1:
        return "AMBIGUOUS:%d" % len(distinct), ",".join(sorted(distinct))
    if distinct:
        i = list(distinct.values())[0]
        st = str(i.get("status") or "pending")
        if st == "approved":
            # A pick approved with no chosen option is NOT a decision. It printed as APPROVED
            # until 2026-12-06, which is how two asks stayed unanswered while the gate said done.
            pick = _pick_state(i)
            day = str(i.get("decidedAt") or "")[:10]
            if pick == "missing":
                return "PICK-MISSING:%s" % day, str(i.get("id"))
            if pick == "invalid":
                return "PICK-INVALID:%s" % day, str(i.get("id"))
            return "APPROVED:%s" % day, str(i.get("id"))
        if st == "declined":
            return "DECLINED", str(i.get("id"))
        return "PENDING", str(i.get("id"))
    for c in closed or []:
        if str(c.get("card") or "") == cid or str(_norm(c.get("id") or "")) == cid:
            why = str(c.get("reason") or c.get("why") or "")[:60]
            return "CLOSED-STORE-EXCLUDED", why
    return "PENDING-NO-ITEM", ""


def collect(roadmap: dict, store: dict):
    items = (store or {}).get("items") or []
    closed = list((store or {}).get("excluded") or []) + list((store or {}).get("retired") or [])
    out = []
    consumed = set()
    for c in (roadmap or {}).get("cards", []):
        tags = [str(t) for t in (c.get("tags") or [])]
        # 2026-10-27 (user-approved): key on `lane-a` as well, because the tag-only rule made a Lane A
        # proposal invisible when it was tagged `lane-a`/`proposed` but not `awaiting-approval` --
        # standard-band-size-shadow sat in that state. A Lane A item cannot hide from the operator again.
        # `no-resurface` outranks visibility: sizing-rails-dead-and-inverse was explicitly told not to
        # be re-surfaced. It stays on the board but never pings again.
        if "no-resurface" in tags:
            continue
        if "awaiting-approval" not in tags and not ("lane-a" in tags and str(c.get("column")) != "Done"):
            continue
        cid = str(c.get("id", ""))
        state, note = resolve(cid, items, closed)
        out.append((state, cid, str(c.get("title", ""))[:110], note))
        for sid in str(note or "").split(","):
            if sid.strip():
                consumed.add(sid.strip())

    # 2026-12-04 (Lane B, measured): the population was ROADMAP CARDS ONLY, so an ask raised through
    # scripts/recommend.py -- id `apr-rec-<hash>`, no card -- never printed. At 09:00 that morning the
    # store held 10 pending asks raised 06:55-07:46, the gate printed 0 PENDING, and a digest built
    # from it would have said "No approvals needed" while /approvals listed ten. Store-only PENDING
    # items are rows now, keyed `store:<id>` so they can never be mistaken for a roadmap card.
    # Decided store-only items stay off the list (they need nothing from the operator), and an item
    # any card already owns is skipped -- including cards filtered out by no-resurface/column.
    cards = [str(c.get("id", "")) for c in (roadmap or {}).get("cards", [])]
    for i in items or []:
        st = str(i.get("status") or "pending")
        if st != "pending":
            # 2026-12-06: a store-only item that was APPROVED as a pick with no chosen option is
            # NOT decided -- it is the dead end this gate exists to surface, and the store is sticky,
            # so nothing else will ever raise it again. Everything else decided stays off the list.
            pick = _pick_state(i)
            if pick in ("missing", "invalid"):
                iid = str(i.get("id") or "")
                if not iid or iid in consumed or any(_item_matches_card(iid, cid) for cid in cards if cid):
                    continue
                out.append((
                    "PICK-%s:%s" % ("MISSING" if pick == "missing" else "INVALID",
                                    str(i.get("decidedAt") or "")[:10]),
                    "store:" + iid,
                    str(i.get("title") or "")[:110],
                    str(i.get("source") or ""),
                ))
            continue
        iid = str(i.get("id") or "")
        if not iid or iid in consumed or any(_item_matches_card(iid, cid) for cid in cards if cid):
            continue
        out.append(("PENDING", "store:" + iid, str(i.get("title") or "")[:110],
                    str(i.get("source") or "")))
    return out


def main() -> int:
    try:
        with open(CARD) as f:
            d = json.load(f)
    except Exception as e:  # never print a half-truth: a broken read is its own signal
        print("SIGNATURE-ERROR: cannot read roadmap.json: %s" % e)
        return 0

    # A missing/unreadable decision store is NOT "nothing decided". Degrade to the loud token so the
    # gate can never again assert a decided set it did not read.
    try:
        with open(STORE) as f:
            store = json.load(f)
    except Exception as e:
        print("DECISION-STORE-UNAVAILABLE | data/approvals.json | %s" % e)
        return 0

    rows = collect(d, store)
    if not rows:
        print("")
        print("approval-queue: 0 items", file=sys.stderr)
        return 0

    for state, cid, title, note in sorted(rows, key=lambda r: (r[1], r[0])):
        print("%s | %s | %s" % (state, cid, title))

    counts = {}
    for state, _cid, _t, _n in rows:
        key = state.split(":")[0]
        counts[key] = counts.get(key, 0) + 1
    print("approval-queue: %d items | %s" % (
        len(rows), " ".join("%s=%d" % kv for kv in sorted(counts.items()))), file=sys.stderr)
    return 0


# ---------------------------------------------------------------- self-test
def _selftest() -> int:
    items = [
        {"id": "apr-card-approved", "status": "approved", "decidedAt": "2026-11-16T10:00:00.000Z"},
        {"id": "apr-card-truncated-long-ident", "status": "approved", "decidedAt": "2026-11-12T10:00:00Z"},
        {"id": "apr-card-declined", "status": "declined", "decidedAt": "2026-11-20T10:00:00Z"},
        {"id": "apr-card-pending", "status": "pending"},
        {"id": "apr-ambig-card-long-identifier", "status": "approved", "decidedAt": "2026-11-12T10:00:00Z"},
        {"id": "apr-ambig-card-long-identifier-plus", "status": "pending"},
    ]
    closed = [{"card": "card-closed", "reason": "tag:done"}]
    arms = [
        ("approved card resolves APPROVED with its date",
         resolve("card-approved", items, closed)[0] == "APPROVED:2026-11-16", None),
        ("truncated store id still resolves (prefix rule)",
         resolve("card-truncated-long-identifier", items, closed)[0] == "APPROVED:2026-11-12", None),
        ("declined card is NOT reported pending",
         resolve("card-declined", items, closed)[0] == "DECLINED", None),
        ("pending item stays PENDING",
         resolve("card-pending", items, closed)[0] == "PENDING", None),
        ("untagged-in-store card with no item is PENDING-NO-ITEM, never decided",
         resolve("card-unknown", items, closed)[0] == "PENDING-NO-ITEM", None),
        ("store-excluded card reads CLOSED-STORE-EXCLUDED",
         resolve("card-closed", items, closed)[0] == "CLOSED-STORE-EXCLUDED", None),
        ("two matching items refuse to guess",
         resolve("ambig-card-long-identifier-plus", items, closed)[0].startswith("AMBIGUOUS"), None),
    ]
    # 2026-12-04 (Lane B): the measured failure -- a pending inbox ask with no roadmap card.
    store2 = {"items": [
        {"id": "apr-card-pending", "status": "pending"},
        {"id": "apr-rec-0123456789ab", "status": "pending", "title": "REBUILD the thing"},
        {"id": "apr-rec-decided00000", "status": "approved", "decidedAt": "2026-12-04T10:00:00Z"},
    ], "excluded": [], "retired": []}
    road2 = {"cards": [{"id": "card-pending", "title": "a card", "tags": ["awaiting-approval"],
                        "column": "Backlog"}]}
    rows2 = collect(road2, store2)
    rows3 = collect({"cards": []}, store2)
    # One store-only APPROVED pick with no choice, plus the same id asserted by a card: the store
    # pass must surface the first and leave the second to the card pass.
    store4 = {"items": [
        {"id": "apr-rec-picknostore", "status": "approved", "decidedAt": "2026-12-03T10:00:00Z",
         "title": "PICK one", "options": ["a|one", "b|two"]},
        {"id": "apr-pickcard", "status": "approved", "decidedAt": "2026-12-03T10:00:00Z",
         "title": "PICK two", "options": ["a|one", "b|two"]},
    ], "excluded": [], "retired": []}
    road4 = {"cards": [{"id": "pickcard", "title": "card", "tags": ["awaiting-approval"],
                        "column": "Backlog"}]}
    rows4 = collect(road4, store4)
    arms.extend([
        ("a pending inbox ask with no card is a ROW (the 2026-12-04 measured failure)",
         any(r[1] == "store:apr-rec-0123456789ab" and r[0] == "PENDING" for r in rows2), None),
        ("...and it appears exactly once, not once per card",
         sum(1 for r in rows2 if r[1] == "store:apr-rec-0123456789ab") == 1, None),
        ("a decided store-only item is NOT raised again",
         not any("decided00000" in r[1] for r in rows3), None),
        ("…unless it was approved as a pick with no choice: then it IS raised (store:<id>)",
         any(r[1] == "store:apr-rec-picknostore" and r[0].startswith("PICK-MISSING") for r in rows4),
         None),
        ("…and it is NOT double-listed once a card owns the same id", 
         sum(1 for r in rows4 if r[1].endswith("picknostore")) == 1, None),
        ("a card-owned pending item is not duplicated by the store pass",
         sum(1 for r in rows2 if r[0] == "PENDING") == 2, None),
    ])
    # 2026-12-06 pick arms: the two live rows copied from data/approvals.json, plus the controls
    # that keep the rule from over-reaching (a pending pick is open; a one-option item is no pick).
    pick_items = [
        {"id": "apr-repo-growth-budget-vs-irreducible-tape", "status": "approved",
         "decidedAt": "2026-11-29T19:22:35.657Z", "choice": None,
         "options": [{"key": "a1", "label": "raise the budget"}, {"key": "a2", "label": "cut cadence"},
                     {"key": "a3", "label": "leave it"}]},
        {"id": "apr-rec-3484cc78bf32", "status": "approved",
         "decidedAt": "2026-12-03T15:34:06.198Z", "choice": None,
         "options": ["a|untrack and rotate the kalshi tapes", "b|accept the overage"]},
        {"id": "apr-pick-answered", "status": "approved", "decidedAt": "2026-12-03T10:00:00Z",
         "choice": "b", "options": ["a|one", "b|two"]},
        {"id": "apr-pick-open", "status": "pending", "options": ["a|one", "b|two"]},
        {"id": "apr-single-option", "status": "approved", "decidedAt": "2026-12-03T10:00:00Z",
         "options": ["a|only"]},
        {"id": "apr-pick-rot", "status": "approved", "decidedAt": "2026-12-03T10:00:00Z",
         "choice": "zz", "options": ["a|one", "b|two"]},
    ]
    arms.extend([
        ("a pick approved with NO chosen option is PICK-MISSING, not APPROVED",
         resolve("repo-growth-budget-vs-irreducible-tape", pick_items, closed)[0]
         == "PICK-MISSING:2026-11-29", None),
        ("…same for the inbox pick (the 12-03 one)", 
         resolve("rec-3484cc78bf32", pick_items, closed)[0] == "PICK-MISSING:2026-12-03", None),
        ("a pick WITH a declared choice still reads APPROVED",
         resolve("pick-answered", pick_items, closed)[0] == "APPROVED:2026-12-03", None),
        ("a pending pick is PENDING, not missing (nothing is wrong before the click)",
         resolve("pick-open", pick_items, closed)[0] == "PENDING", None),
        ("one option is a proposal, not a pick — unchanged behaviour",
         resolve("single-option", pick_items, closed)[0] == "APPROVED:2026-12-03", None),
        ("a choice outside the declared options is PICK-INVALID, never decoded",
         resolve("pick-rot", pick_items, closed)[0] == "PICK-INVALID:2026-12-03", None),
    ])

    fails = 0
    for label, ok, _ in arms:
        print("  [%s] %s" % ("PASS" if ok else "FAIL", label))
        fails += 0 if ok else 1
    # mutation arm: a gate that ignored the store would report the approved card as PENDING
    mutated = resolve("card-approved", [], [])[0]
    ok = mutated != "APPROVED:2026-11-16"
    print("  [%s] (mutation) dropping the store changes the verdict for an approved card" % ("PASS" if ok else "FAIL"))
    fails += 0 if ok else 1
    print("selftest: %d arms, %d failed" % (len(arms) + 1, fails))
    return 1 if fails else 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(_selftest())
    sys.exit(main())
