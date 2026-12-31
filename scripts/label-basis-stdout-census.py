#!/usr/bin/env python3
"""LABEL-BASIS CENSUS: does every arm that PRINTS a probability metric name its BASIS?

Card `label-integrity-stdout-basis`. Three bases, one printed figure each:
  OUTCOME  did the token we hold resolve as the winner (venue settlement / archive label)
  EXIT     did OUR leg make money (realizedPnl > 0) -- depends on the exit policy under test
  MARK     a live mark / curPrice read, never a resolution
An arm that prints "win rate 0.484" without saying which of the three it is reproduces the
2026-10-26 defect measured in scripts/label-basis-audit.py: on the SAME legs, switching the
basis moves win rate 0.484 -> 0.626, price-arm AUC 0.6508 -> 0.7427 and Brier 0.2373 -> 0.2067.

READ-ONLY: no DB, no network. It reads the printed line, not the number.
  --self-test  proves the detector can go RED (a gate that cannot fail is not a gate)
Exit 1 while ANY file in scope prints a metric arm without a basis token.

POPULATION (2026-11-26, Lane B): the GATED population is the union of the hand list CENSUS and
everything discovery() finds in scripts/, scripts/cron-scripts/, scripts/cron-gates/, src/lib/,
src/app/. Before this change discovery was advisory: the run printed "8 files / 15 arm lines
outside this census" and still said RESULT: PASS, so a new script could print an unnamed figure
and the gate would stay green. Two recall/precision defects were measured at the same time and
fixed: the detector could not see the form the profit-* scripts actually print (`hit {x:.1f}%`,
`hit%` headers -> 26 files / 79 arm lines scored as ZERO), and it counted breakeven/hurdle
arithmetic ("breakeven hit rate = mean price") and the SQL table named `hit` as if they were
label arms. A declaration banner (`print("[basis EXIT: ...]")`) now names every arm BELOW it in
the same file, and the declared family is checked against the label derivation found in the code
(a banner that says EXIT over a file that labels on the venue winner is reported as a MISMATCH).

BLIND CLASS CLOSED (2026-11-27, Lane B, card label-basis-census-blind-join): 18 files were named
BLIND because the detector read ONE PHYSICAL LINE, and a `.py` print split as
`print(f"  hit rate ...: " f"{x:.1f}%")` puts the word and its value on different lines. Python is
now joined on tokenize's LOGICAL statements (NL vs NEWLINE), which is exact; the depth-counter
joiner is kept above only as the record of a measured rejection. `.ts/.js/.sh` are NOT statement-
joined EXCEPT for an emit CALL whose brackets span lines (2026-12-19, ITEM 103: the word sat on the
continuation line, so the whole file was invisible); the rest of a continued line is still BLIND.
And every line that carries a
metric word and is NOT an arm now prints the RULE that excluded it (no rendered value, breakeven
arithmetic, SQL table `hit`, slug/path, bar constant), so removing a file from BLIND can never be a
silent edit. BLIND is a FAILURE, not a footnote: printing the list under RESULT: PASS is exactly how
18 files sat unexplained.

2026-12-19 (Lane B, ITEM 103): a .ts/.js/.sh emit CALL that spans physical lines was invisible to
both passes (the metric word on line 2, the console.log on line 1): join_emits() joins it into its
start line; a metric word that lives ONLY inside a SLUG or a PATH is not a metric word; the prose
phrase "hit hard page cap" is not an arm. Measured: population 122 -> 128 files, arms 355 -> 371,
all 371 named, 0 unnamed.

2026-12-25 (Lane B, ITEM 114, card label-basis-banner-family-unverifiable): NAMING RULE TIGHTENED.
An arm is now NAMED only if its own printed statement carries a basis token, OR a file banner names
it AND derive() CONFIRMS that declared family against the label derivation the code computes.
Before: 161 arms named by their own token, 247 by banner/proximity, 0 unnamed; 54 arms in 17 files
sat under a banner derive() could not confirm (fams == []) and 33 of them (13 files) carried no own
token -- 31 named only by the unconfirmed banner, 2 only by a neighbour's token within 12 lines.
All 33 got their own inline token read off the code (parenthetical, never the [basis X: ...] form,
which is a BANNER). After: 194 own-token + 220 banner-confirmed, 0 UNNAMED, 0 MISMATCH,
population 146 files / 414 arms.
"""
import io
import os
import re
import sys
import tokenize

VALUE = re.compile(r":\s*[^}]*[fdeg]\s*\}|%[-+ 0-9.]*[fd]|fmt\(")
# 2026-11-26 (Lane B): VALUE above only recognises a FORMAT SPEC on the same line, so six of the
# 29 hand-listed files scored 0 arms while printing win rates -- either the value sits on the next
# line of an implicitly-concatenated f-string (profit-exits.py:395) or it is a dict lookup inside
# the braces (`win_rate[...]={manifest['win_rate']}`). A line that interpolates anything renders
# a number; that is the property this census needs, not a particular format spec.
RENDERS = re.compile(r"\{[^}]*\}|%\s*[-+ 0-9.]*[dfs]|fmt\(")
# 2026-11-27 (Lane B): a string literal followed by a COMMA is a call passing further arguments,
# i.e. a rendered value in the form .ts actually uses. A lone label string is not.
RENDERS_ARG = re.compile(r"""["'`]\s*,""")
TOKEN_RE = re.compile(r"basis|outcome|(?:^|[^a-z])exit(?:$|[^a-z])|(?:^|[^a-z])mark(?:$|[^a-z])", re.I)
# 2026-11-06 (self-audit, Lane B): the original pattern missed the form our cron status
# blocks actually use -- `win=46%` / `win=  49%` (copybot-kalshi-shadow.sh), `win%`-only.
# A census whose detector cannot see the printed form reports a clean screen, not a clean
# corpus: the delivered Kalshi block carried 3 such arms and scored 0 lines.
# 2026-12-12 (Lane B, ITEM 89): the ML research scripts print an out-of-sample AUC as
# `OOS {f4(auc)}` with no `AUC` word on the line, so the arm was INVISIBLE -- measured on the
# tree at 2026-12-12T02:1xZ: 4 such lines in 1 file (scripts/fill-toxicity-read.py L726/730/797
# and the section-4 split rows), 3 of them unnamed and one printing an EXIT-basis AUC.
# 2026-12-18 (Lane B, ITEM 100): profit-20261214.py renders its hit rate INSIDE a file-local
# format helper (`fmt_ex()` returns `... hit={hit:5.1f}% ...`), so the print statement that calls
# it carries no metric word and the file scored ZERO arms. Recall: a print() calling a local
# helper whose RETURN line renders a metric word is an arm. Measured: 1 file gains arms.
# 2026-12-17 (Lane B, ITEM 99): profit-maker-credit.py prints its hit rate as `hitR={x:>4.1f}%`
# (share of legs L['pnl']>0), a shape neither METRIC nor HITARM matched, so the file scored
# ZERO arms and a zero-arm file read PASS. Measured: 1 metric word-line, 0 arms.
METRIC = re.compile(r"win[ _-]?rate|winrate|win%|\bwin(?:%?\[[A-Za-z_]+\]|%)?\s*=|AUC|Brier|brier|hit rate|hit%|(?<![A-Za-z0-9_])hitR\s*=|(?<![A-Za-z0-9_])OOS\s*(?:AUC\s*)?\{|(?<![A-Za-z0-9_])wins?\s+\{|(?<![A-Za-z0-9_])winning legs\s+\{")
EMIT = re.compile("print[(]|console[.]log|console[.]warn|console[.]error")

# 2026-11-26 (Lane B): the profit-* family prints its win rate as `hit {s['hit']:.1f}%` and its
# tables as `{'hit%':>6}` headers -- neither form carried the METRIC pattern above, so 26 files
# / 79 arm lines were invisible to the detector that calls itself a census.
HITARM = re.compile(r"\bhit\b|\bwins?\b\s*[:=]\s*\{", re.I)
# A table HEADER is an arm too: `{'hit%':>6}` names the column the rows below fill.
HEADER_HIT = re.compile(r"'hit ?%'|\"hit ?%\"|'hit':|'wins':", re.I)
# Precision: `hit` as a SQLite table name, as a timing word, as prose, is not an arm.
NOT_ARM = re.compile(r"FROM\s+hit\b|hit\s+table|hit-px\s*==|100%-hit|\bhit\s+(?:the|in|by|rate of|table)"
                    # 2026-12-10 (Lane B): three prose shapes that read as arms only once discovery
                    # starts joining .py statements -- "cap hit" / "hit its deadline" / a date list
                    # assigned to a variable literally named win.
                    r"|\bcap hit\b|\bhit\s+(?:its|a|an|on|that|hard)\b|\bwin\s*=\s*\[?\s*[\"\']", re.I)
# Precision: a printed BAR (threshold constant) is not a measured arm -- ml1-bar-restatement
# prints "AUC >= ${BAR.margin}" as a definition and would otherwise read as three unnamed arms.
NOT_ARM2 = re.compile(r"\bBAR\.|BAR_SLACK|\bin-force bar\b|absolute bar|slack check|beats_bar_", re.I)
# Precision: a breakeven/hurdle STATEMENT is arithmetic on a price, not a label read.
BREAKEVEN_ARITH = re.compile(
    r"(?:break[- ]?even|breakeven|hurdle)\s+(?:entry\s+)?(?:hit\s+rate|hit\b)|"
    r"breakeven entry|break[- ]?even hit|bnr\s*=", re.I)
# 2026-12-18 (Lane B, ITEM 101): a breakeven headline that ALSO prints the observed rate is an
# ARM -- profit-exit-counterfactual.py L441 prints "break-even hit rate on this cohort = mean price
# 82.1%; actual 66.2%" (the actual = the venue-winner share) and BREAKEVEN_ARITH excluded the WHOLE
# statement, so the file scored ZERO arms and the printed hit rate read unnamed. Only the literal
# word `actual` next to a rendered value re-qualifies a breakeven statement: allowing `realised` /
# `observed` would also pull in profit-velocity.py L1446, whose hit rate is already censused.
ACTUAL_RATE = re.compile(r"(?<![A-Za-z0-9_])actual\b[^\n]{0,24}?(?:\{|\d+(?:\.\d+)?\s*%)", re.I)


def be_only(s):
    """A statement whose ONLY rate claim is breakeven arithmetic (not an arm)."""
    return bool(BREAKEVEN_ARITH.search(s)) and not bool(ACTUAL_RATE.search(s))

# 2026-12-31 (Lane B): a LOCAL MAPPING named `hit` is not a win rate. The regenerated daily profit
# script reads its approvals inbox into `hit = next((r for r in inbox if key in r["id"]), None)`
# and prints `hit.get("state")` / `hit.get("title")`; HITARM's bare `\bhit\b` scored those two
# prose lines as UNNAMED arms, so the gate read FAIL (2 of 443 arms) while the file printed no
# unattributed rate at all (scripts/profit-20261231.py L371/L373). Excluded ONLY when EVERY
# occurrence of the word in the statement is a mapping lookup: a rendered rate that happens to be
# read from a mapping (`print("hit %.1f%%" % hit.get("rate"))`) keeps its arm, because the printed
# TEXT still says hit, and a bare numeric `hit` variable is untouched.
HIT_LOOKUP = re.compile(r"(?<![A-Za-z0-9_])hit\s*(?:\.\s*get\s*\(|\[\s*[\"\'][A-Za-z_][A-Za-z0-9_]*[\"\']\s*\])")


def hit_only_lookup(s):
    """A statement whose only `hit` word is a mapping lookup (`hit.get(...)` / `hit["k"]`)."""
    return bool(HIT_LOOKUP.search(s)) and not re.search(
        r"(?<![A-Za-z0-9_])hit(?![A-Za-z0-9_])", HIT_LOOKUP.sub(" ", s), re.I)
# An explicit declaration banner: names the basis for every arm below it in the same file.
# 2026-11-27 (Lane B, card label-basis-census-blind-join): deciding BLIND needs to see a metric
# WORD, not a substring of a slug or a filename. `band_winrate` is a variable and
# `data/gate-winrate-basis.json` is a path: neither prints a win rate. Arm COUNTING keeps the
# looser METRIC/HITARM above so no arm changes population on a detector tweak.
METRIC_STRICT = re.compile(
    r"(?<![A-Za-z0-9_])win[ _-]?rate(?![A-Za-z0-9_])"
    r"|(?<![A-Za-z0-9_])win%(?![A-Za-z0-9_])"
    r"|(?<![A-Za-z0-9_])win(?:%?\[[A-Za-z_]+\]|%)?\s*="
    r"|(?<![A-Za-z0-9])AUC(?![A-Za-z0-9])"
    r"|(?<![A-Za-z0-9])[Bb]rier(?![A-Za-z0-9_])"
    r"|(?<![A-Za-z0-9_])hit rate(?![A-Za-z0-9_])"
    r"|(?<![A-Za-z0-9_])hit%(?![A-Za-z0-9_])"
    r"|(?<![A-Za-z0-9_])hitR\s*="
    r"|(?<![A-Za-z0-9_])OOS\s*(?:AUC\s*)?\{"
    r"|(?<![A-Za-z0-9_])wins?\s+\{"
    r"|(?<![A-Za-z0-9_])winning legs\s+\{")
HITARM_STRICT = re.compile(r"(?<![A-Za-z0-9_])(?:hit|hits|wins?)(?![A-Za-z0-9_])", re.I)
PATHLIKE = re.compile(r"[A-Za-z0-9_./-]*(?:winrate|win-rate|win_rate)[A-Za-z0-9_./-]*"
                      r"\.(?:json|jsonl|ts|js|py|sh|csv|md)\b", re.I)
# A hyphen/underscore SLUG is a NAME, not a metric mention: `band_winrate`,
# `gate-winrate-basis-read`, `win-rate-by-price`. Prose writes "win rate" with a space; a bare
# `winrate` / `win rate` / `hit%` is a metric. This is what separates L229 of
# gate-winrate-basis-read.ts (a path it wrote) from an arm.
SLUG = re.compile(
    r"(?<![A-Za-z0-9_])(?:[A-Za-z0-9]+[-_]){1,}(?:win[-_]?rate|winrate)(?:[-_][A-Za-z0-9]+)*"
    r"|(?<![A-Za-z0-9_])(?:win[-_]?rate|winrate)(?:[-_][A-Za-z0-9]+)+(?![A-Za-z0-9_])")


def looks_continued(s):
    """A physical line that cannot have ENDED its statement (unjoined .ts/.js/.sh only).

    It chooses a REASON; it never joins anything (the depth joiner was rejected on measurement).
    A trailing `;` CLOSES a JS statement, so the closed forms are NO-RENDERED-VALUE, not blind.
    """
    t = s.rstrip()
    return t.endswith((",", "(", "[", "{", "+", "`", "&&", "||", "?"))


def has_metric_word(s):
    """Does this text print a metric WORD once names/paths are removed?"""
    return bool(METRIC_STRICT.search(SLUG.sub(" ", PATHLIKE.sub(" ", s)))
                or HITARM_STRICT.search(SLUG.sub(" ", PATHLIKE.sub(" ", s))))


DECL = re.compile(r"\[\s*basis\s+(EXIT|OUTCOME|MARK)\b", re.I)
# The label derivation the code actually uses, so a declaration can be checked, not just read.
DERIV = {
    # 2026-12-10 (Lane B): a DICT KEY named `won` says nothing about how the flag was derived --
    # `{"won": won, "cost": c, "pnl": ...}` is a row assembly, and it read as EXIT, which turned a
    # correctly-declared OUTCOME banner into a MISMATCH. EXIT now requires the flag to be CONSTRUCTED
    # from a PnL comparison; OUTCOME accepts a flag constructed from the resolve value.
    "EXIT": re.compile(r"realizedPnl[^\n]{0,24}>\s*0|\[\"pnl\"\][^\n]{0,12}>\s*0|roi_net\s*>\s*0|"
                       r"implied_exit\(|[\"\']won[\"\']\s*[:=][^\n]{0,20}\bpnl\b\s*[<>]|"
                       r"\[[\"']pnl[\"']\][^\n]{0,12}>\s*0|"
                       r"pnl_at\([^\n]{0,30}>\s*0|true_pnl\([^\n]{0,30}>\s*0", re.I),  # 2026-12-18: counterfactual-PnL signs
    "OUTCOME": re.compile(r"y_side_win|finalOutcome|didOutcomeWin|tokens\[\]\.winner|"
                          r"\[\"winner\"\]|winning_outcome_label|\.upper\(\)\s*==\s*win|"
                          r"resn\[[^\]]*\]\s*==|\by_win\b|_payout\b|"
                          r"\.get\(\s*[\"']winner[\"']\s*\)", re.I),
}

# Files whose basis text is documented here. This list is DESCRIPTIVE, not the population:
# the gate covers the union of this list and discovery(), so a file added to scripts/ cannot
# score zero by simply being absent from this dict.
CENSUS = {
 "scripts/analyze-calibration.py": "exit+outcome (both printed)",
 "scripts/profit-ceiling.py": "EXIT+OUTCOME (both printed in S7; 2026-12-04)",
 "scripts/analyze-band-exit-exemption.ts": "outcome (settlementSource per row)",
 "scripts/analyze-score-separation.py": "EXIT (closed+resolved, realizedPnl>0)",
 "scripts/analyze-change2-gates.py": "EXIT (closed+resolved, pnl>0)",
 "scripts/drift-band-winrate-read.py": "OUTCOME (resolved token value)",
 "scripts/entry-floor-replay.py": "EXIT (replay pnl>0)",
 "scripts/fit-price-edge.py": "EXIT (y_win = pnl>0)",
 "scripts/jev-arm-read.py": "OUTCOME (resolved value vs entry)",
 "scripts/kalshi-lane-status.py": "OUTCOME (window direction)",
 "scripts/measure-category-fit-basis.py": "EXIT (pnl>0 on closed+resolved)",
 "scripts/ml-near-certainty-read.py": "EXIT (roi_net>0)",
 "scripts/ml-online.py": "OUTCOME (y_side_win)",
 "scripts/ml-learning-curve.py": "EXIT (y_net_entry = pnl_net_entry>0; label-supply block also reads y_side_win)",
 "scripts/c200-lever-scan.py": "EXIT (win = realizedPnl>0, C-200 filled closed|resolved)",
 "scripts/skip-lever-scan.py": "OUTCOME (venue winner flag, hold-to-settlement refusals)",
 "scripts/ml-prepare.py": "OUTCOME (y_side_win)",
 "scripts/ml-train.py": "OUTCOME (y_side_win)",
 "scripts/ml-train-market.py": "EXIT (roi_net>0)",
 "scripts/ml1-bar-restatement.ts": "EXIT (pnl_net_entry>0)",
 "scripts/pilot-score-separation.py": "OUTCOME (finalOutcome vs outcome)",
 "scripts/pilot-score-separation-papers.py": "EXIT (realizedPnl>0, stated in header)",
 "scripts/profit-exits.py": "EXIT (realizedPnl>0)",
 "scripts/profit-velocity.py": "EXIT (realizedPnl>0)",
 "scripts/rag-vs-price-baseline.py": "EXIT, resolvedAt-only subset (caveat printed)",
 "scripts/skip-edge-probe.py": "OUTCOME proxy for skips, EXIT for copies",
 "scripts/wallet-concentration-test.py": "EXIT (pnl>0, printed as leg won)",
 "scripts/wallet-depth-floor-test.py": "EXIT (pnl>0, printed as leg won)",
 "scripts/wallet-selection-test.py": "EXIT (y_win and net>0)",
 "scripts/wallet-selection-score-information.py": "EXIT (states basis at L291)",
 "scripts/build-decision-dataset.py": "EXIT (y_win = pnl>0)",
 "scripts/archive-wallet-persistence-bandneutral.py": "OUTCOME (archive outcome_label)",
 "scripts/label-basis-audit.py": "all three, side by side (this is the oracle)",
}

# 2026-12-26 (Lane B, backlog worker ITEM 115): the ZERO-ARM disclosure below has been re-nominated
# by every run since ITEM 97 without a per-file verdict, so "12 of 148 files measured zero times"
# read the same on day 1 and day 30. Every zero-arm file was read line by line on 2026-12-26 and
# given a verdict here; a zero-arm file that is NOT in this map prints UNREVIEWED, so a new one
# cannot hide behind the list. This is a disclosure, not a failure condition: a file whose only
# metric word sits in prose is honest, and the arm scan is the gate.
ZERO_ARM_VERDICT = {
    "scripts/analyze-band-exit-exemption.ts":
        "PROSE: 0 metric word-lines; prints per-row settlementSource + dollar sums, no rate",
    "scripts/archive-wallet-overlap.py":
        "SQL IDENTIFIER: the only word-line is the duckdb table named `hit` (L36 build time)",
    "scripts/archive-wallet-persistence-bandneutral.py":
        "JSON PAYLOAD: band_table win_rate inside json.dumps; basis printed at L54 (OUTCOME olab==wlab)",
    "scripts/archive-wallet-persistence.py":
        "JSON PAYLOAD: overall_winrate/excess inside json.dumps; basis printed in the pre-dump banner",
    "scripts/kalshi-1c-queue-estimate.py":
        "PROSE: 'when hit' in a question heading (L469); prints depth shares, no win rate",
    "scripts/kalshi-contract-equivalence.py":
        "PROSE: 'top hit' in a matcher heading (L1134); no rate printed",
    "scripts/label-basis-stdout-census.py":
        "SELF: this instrument's own banner line (L1144)",
    "scripts/page-budget-read.ts":
        "PROSE: 'hit hard page cap' inside a paging table row (L198); prints counts, no rate",
    "scripts/pma-refresh-baseline.py":
        "PROSE: names the PMA analysis it shells out to (L49); prints ROWS/TRADES only",
    "scripts/profit-cheap-clock-tenor.py":
        "BREAKEVEN ARITHMETIC: prints 'break-even hit = mean px' (L262) beside PnL $, no observed rate",
    "scripts/profit-fee-booking-preflight.py":
        "PROSE: says the series' win rate stays byte-identical (L356); prints fee $ tables",
    "scripts/winrate-companion-census.py":
        "SELF: instrument headings + its own PASS line (L183/L194); prints no rate",
}

DISCOVERY_DIRS = ("scripts", "scripts/cron-scripts", "scripts/cron-gates", "src/lib", "src/app")
DISCOVERY_EXTS = (".py", ".ts", ".sh", ".js")


def depth_delta(s):
    """Bracket depth change of one physical line, ignoring quoted text."""
    d, q = 0, None
    for ch in s:
        if q:
            if ch == q:
                q = None
            continue
        if ch in ("'", '"', "`"):
            q = ch
        elif ch in "([{":
            d += 1
        elif ch in ")]}":
            d -= 1
    return d


# 2026-12-19 (Lane B, ITEM 103): a .ts/.js/.sh EMIT call that SPANS PHYSICAL LINES was
# INVISIBLE to both passes. `console.log(` opens the call on line 1; the metric WORD and the
# rendered value land on lines 2..n. EMIT is on line 1 only and the word is on line 2 only, so
# classify() scored ZERO arms and discover() found no word either -- the file did not even enter
# the population (measured on the tree today: 122 -> 135 files once joined, 13 files were
# silently outside the gate; 24 arms, 11 of them UNNAMED). This joins an emit statement whose
# brackets close into its START line: physical line numbers are preserved (continuation lines
# become empty strings), so every line number the report prints still points at the real source
# line. A statement that never closes is LEFT ALONE -- the existing BLIND rule still fails it.
def join_emits(lines, skip=None):
    """Join a bracket-spanning emit statement into its first physical line (numbering kept)."""
    skip = skip or set()
    out = list(lines)
    i = 0
    while i < len(lines):
        l = lines[i]
        if (i + 1) not in skip and EMIT.search(l.strip()) and depth_delta(l) > 0:
            buf = [l]
            depth = depth_delta(l)
            j = i + 1
            while j < len(lines) and depth > 0:
                if (j + 1) in skip:
                    buf.append("")
                else:
                    buf.append(lines[j])
                    depth += depth_delta(lines[j])
                j += 1
            if depth <= 0:
                out[i] = " ".join(x.strip() for x in buf if x.strip())
                for k in range(i + 1, j):
                    out[k] = ""
                i = j
                continue
        i += 1
    return out


def logical(lines, skip=None):
    """(first physical line, joined text) -- an implicit concatenation as ONE printed arm.

    MEASURED AND REJECTED as the default, 2026-11-26 (Lane B). It does raise recall (170 -> 210
    arms, 61 -> 99 files) but it mis-joins regions the depth counter cannot see (brackets inside
    comments and unbalanced quotes), which both invented rows and HID ones -- 18 files still
    scored zero arms and profit-velocity.py, which has 2 arms unjoined, came out empty. A recall
    change whose failures are opaque is worse than a named blind spot: the census now REPORTS the
    files it cannot see (BLIND) rather than merging lines until the count looks better. Kept for
    the next pass to fix properly (join on tokenize's LOGICAL-line information, not on a regex).
    """
    skip = skip or set()
    out, buf, first, depth = [], [], None, 0
    for i, l in enumerate(lines, 1):
        if i in skip:
            continue
        if first is None:
            if not l.strip():
                continue
            first = i
        buf.append(l)
        depth += depth_delta(l)
        cont = l.rstrip().endswith(("\\", ",", "(", "[", "{", "+", "and", "or"))
        if depth <= 0 and not cont:
            out.append((first, " ".join(x.strip() for x in buf)))
            buf, first, depth = [], None, 0
    if buf:
        out.append((first, " ".join(x.strip() for x in buf)))
    return out


def logical_py(lines, skip=None):
    """(first physical line, joined text, last physical line) per LOGICAL statement.

    2026-11-27 (Lane B): the depth-counter joiner above was REJECTED on measurement because it
    GUESSES where a statement ends (brackets inside comments, unbalanced quotes) and both invented
    and hid rows. tokenize does not guess -- it emits NL for a line that continues inside brackets
    and NEWLINE only when the statement is complete -- so a multi-line print joins exactly and
    nothing else can merge. A statement whose tokens are all STRING (a module docstring, which may
    well QUOTE a print call) is skipped: text in a docstring never runs.
    Python only; .ts/.js/.sh are deliberately NOT joined (see audit()).
    """
    out = []
    ign = {tokenize.INDENT, tokenize.DEDENT, tokenize.NL, tokenize.NEWLINE, tokenize.COMMENT,
           tokenize.ENCODING, tokenize.ENDMARKER}
    start, kinds, names = None, set(), set()
    try:
        toks = list(tokenize.generate_tokens(io.StringIO("\n".join(lines)).readline))
    except (tokenize.TokenError, IndentationError):
        return out
    for t in toks:
        if t.type in (tokenize.NEWLINE, tokenize.ENDMARKER):
            if start is not None and kinds - {tokenize.STRING}:
                txt = " ".join(lines[r - 1].strip() for r in range(start[0], t.start[0] + 1)
                                if 0 < r <= len(lines))
                out.append((start[0], txt, t.start[0], names))
            start, kinds, names = None, set(), set()
            continue
        if t.type in ign:
            continue
        if start is None:
            start = t.start
        kinds.add(t.type)
        if t.type == tokenize.NAME:
            names.add(t.string)
    return out


def string_lines(lines):
    """Line numbers inside a MULTI-LINE string literal.

    2026-11-26 (found in this instrument's own first draft, Lane B): a banner inserted into a
    module docstring reads exactly like a declaration and credits every arm below it, while it
    never prints. A declaration has to be executable to name anything.
    """
    out = set()
    try:
        toks = tokenize.generate_tokens(io.StringIO("\n".join(lines)).readline)
        for t in toks:
            if t.type == tokenize.STRING and t.start[0] != t.end[0]:
                out.update(range(t.start[0], t.end[0] + 1))
    except (tokenize.TokenError, IndentationError):
        return set()
    return out


# 2026-11-30 (Lane B, self-audit): a metric statement that BUILDS a line printed later.
# scripts/analyze-calibration.py renders every win% into `out_lines` / `lines` / `hlines` and
# prints the buffer with "\n".join(...) -- so classify() saw no print and scored the hand-listed
# file 0 arms (measured: 5 rendered win% lines unmeasured). Only STRING-line shapes count: a dict
# or a row of numbers appended to a buffer is data, not a printed metric.
SHAPE = re.compile(r"(?:=\s*\[\s*|\.\s*(?:append|extend)\(\s*)f?[\"']")
BUILD = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=|\s*([A-Za-z_][A-Za-z0-9_]*)\s*\.\s*(?:append|extend)\(")


# 2026-12-16 (Lane B, ITEM 97): a report that prints its metric table through a file-local
# helper -- `table(["lane", "legs", "hit%", ...], rows)`, where `table` calls print -- emits no
# `print` NAME in the call statement, so classify() scored the file ZERO arms and a zero-arm file
# read PASS. Measured on scripts/profit-truth-basis.py: 7 metric word-lines, 0 arms, six hit%
# tables invisible. Two shapes are now separated: a CALL to a locally defined printing helper
# carrying a COLUMN LAYOUT (>=3 quoted labels in a list/tuple) is an arm; a single descriptive
# string passed to a printing test helper (`arm("hit% header arm is counted", cond)`) is NOT --
# without LAYOUT the census counted its own five self-test arms as printed metrics.
LAYOUT = re.compile(r"\[\s*(?:[rbf]{0,2}[\"'][^\"']*[\"']\s*,\s*){2,}[rbf]{0,2}[\"']")
DEFUN = re.compile(r"^(\s*)def\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(")


def printing_helpers(lines):
    """Names of functions defined in THIS file whose own indented body calls print().

    An imported name is not proven to print; a local def is proven only by a print NAME token
    inside its body.
    """
    out, cur, ind = set(), None, 0
    skip = string_lines(lines)
    for i, l in enumerate(lines, 1):
        if i in skip:
            continue
        m = DEFUN.match(l)
        if m:
            cur, ind = m.group(2), len(m.group(1))
            continue
        if cur is None:
            continue
        if l.strip() and not l.lstrip().startswith("#") and (len(l) - len(l.lstrip())) <= ind:
            cur = None
            continue
        if re.search(r"(?<![A-Za-z0-9_])print\s*\(", l):
            out.add(cur)
    return out


# 2026-12-18 (Lane B): a FORMAT helper's return line must name the metric with its LABEL, not
# carry a bare local variable called `hit` (`return f"tag:{hit[0]}"` in approvals-intake.py is a
# tag string, and profit-cheap-ask.py's fmt_arm renders `{hit:6.1f}` under a header printed
# elsewhere -- neither is a printed metric arm).
FMTROW = re.compile(r"(?<![A-Za-z0-9_])(?:hit|win)\s*[:=]\s*[\{%.]|(?<![A-Za-z0-9_])hitR\s*="
                    r"|win\s*rate|hit\s*rate|hit%|win%")


def formatting_helpers(lines):
    """Local functions that RETURN a formatted string carrying a metric word.

    2026-12-18 (Lane B): scripts/profit-20261214.py prints every outcome-basis row as
    `print(f"  {bl}  {fmt_ex(excess_ci(s))}")`, where `hit=` is rendered inside fmt_ex()'s own
    return f-string. The print statement carries no metric word of its own, so the file scored
    ZERO arms and a zero-arm file read PASS -- the same class ITEM 97 closed for table().
    Only a RETURN line that renders a value ([f]string field, %-format, fmt()) counts; a helper
    returning prose or a bare number is not an arm.
    """
    out, cur, ind, hit = set(), None, 0, False
    skip = string_lines(lines)
    for i, l in enumerate(lines, 1):
        if i in skip:
            continue
        m = DEFUN.match(l)
        if m:
            if cur and hit:
                out.add(cur)
            cur, ind, hit = m.group(2), len(m.group(1)), False
            continue
        if cur is None:
            continue
        if l.strip() and not l.lstrip().startswith("#") and (len(l) - len(l.lstrip())) <= ind:
            if hit:
                out.add(cur)
            cur = None
            continue
        if (re.search(r"\breturn\b", l) and (METRIC.search(l) or FMTROW.search(l))
                and (RENDERS.search(l) or VALUE.search(l))
                and not (NOT_ARM.search(l) or NOT_ARM2.search(l) or be_only(l)
                         or hit_only_lookup(l))):
            hit = True
    if cur and hit:
        out.add(cur)
    return out


# 2026-12-19 (Lane B, ITEM 102): scripts/profit-outcome-basis-remark.py builds its section-2
# column header into a VARIABLE (`hdr = (f"\n  {'lane':13}...{'labHit':>7}...{'tokHit':>7}...")`)
# and prints it as `print(hdr)`, while its row prints carry only dict lookups
# (`d['hit_lab']:7.1f`) -- no statement in the file carries a metric WORD beside a rendered value,
# so it scored ZERO arms and a zero-arm file read PASS. Recall: an assignment whose string renders
# >=3 quoted column labels and >=1 hit/win metric label is a header layout; the `print(<var>)`
# statement that prints it is the table-header arm (the same arm HEADER_HIT counts when the
# layout is printed inline).
LABELQ = re.compile(r"\{\s*['\"]([^'\"]{1,24})['\"]\s*:")
METRIC_LABEL = re.compile(r"(?i)(?:^hits?%?$|hit$|hit%|hit rate|^wins?%?$|win%|win rate|^auc$|auc$|brier)")
HDR_ASSIGN = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*\(?\s*[rbfu]{0,2}[\"']")


def header_layout_vars(lines, skip=None):
    """Names of variables holding a printed COLUMN-HEADER layout that names a hit/win metric."""
    out = set()
    for _i, s, _e, _n in logical_py(lines, skip):
        m = HDR_ASSIGN.match(s)
        if not m:
            continue
        labels = LABELQ.findall(s)
        if len(labels) >= 3 and any(METRIC_LABEL.search(x.strip()) for x in labels):
            out.add(m.group(1))
    return out


def classify(lines, skip=None, join=False, fams=None):
    """Arms in one file: (line, text, named?) for every printed probability metric.

    2026-12-25 (Lane B, card label-basis-banner-family-unverifiable): NAMED now means the arm's
    own printed statement carries a basis token, OR a file banner names it and derive() CONFIRMS
    that declared family against the label derivation the code actually computes. Proximity to a
    neighbouring token line (i - last <= 12) and a banner whose family derive() cannot confirm
    both name nothing any more: 33 arms in 13 files were named by those two routes.
    """
    if fams is None:
        fams = derive(lines)
    metric, last, banner = [], -1000, None
    seq = logical_py(lines, skip) if join else [(i, l, i, None) for i, l in enumerate(lines, 1)
                                                if i not in (skip or set())]
    printed = set()
    if join:
        for (_i, _s, _e, _n) in seq:
            if _n and "print" in _n:
                printed |= set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", _s))
    helpers = printing_helpers(lines) if join else set()
    fmthelp = formatting_helpers(lines) if join else set()
    hvars = header_layout_vars(lines, skip) if join else set()
    for i, l, _end, names in seq:
        s = l.strip()
        if not s or s[0] in ("#", "*"):
            continue
        # A joined .py statement emits only when `print` is a real NAME token: a triple-quoted
        # string that happens to CONTAIN the text of a print call is not one (2026-11-27).
        emits = ("print" in names) if names is not None else bool(EMIT.search(s))
        # 2026-12-16 (Lane B, ITEM 97): a call to a local printing helper with a column layout.
        if not emits and helpers and names is not None and LAYOUT.search(s):
            for h in helpers:
                if h in names and re.search(r"(?<![A-Za-z0-9_])%s\s*\(" % re.escape(h), s):
                    emits = True
                    break
        if not emits and join and names is not None and SHAPE.search(s):
            b = BUILD.search(s)
            built = (b.group(1) or b.group(2)) if b else None
            emits = bool(built and built in printed)
        if emits:
            d = DECL.search(s)
            if d and ("print" in names if names is not None else True):
                banner = d.group(1).upper()
                last = i
        if emits and TOKEN_RE.search(s):
            last = i
        if not emits:
            continue
        # 2026-12-18 (Lane B): an emit that CALLS a local format helper which itself renders the
        # metric word (`hit=` lives inside fmt_ex's return f-string, not on the emitting line).
        if fmthelp and any(re.search(r"(?<![A-Za-z0-9_])%s\s*\(" % re.escape(h), s)
                           for h in fmthelp):
            if NOT_ARM.search(s) or NOT_ARM2.search(s) or be_only(s):
                continue
            named = bool(TOKEN_RE.search(s)) or (banner is not None and banner in fams)
            metric.append((i, s, named))
            continue
        header = HEADER_HIT.search(s)
        if not header and hvars and names is not None and any(
                re.search(r"(?<![A-Za-z0-9_])print\s*\(\s*%s\s*\)" % re.escape(v), s)
                for v in hvars):
            header = True
        if not header and not (VALUE.search(s) or RENDERS.search(s)
                               or (RENDERS_ARG.search(s) and has_metric_word(s))):
            continue
        if NOT_ARM.search(s) or NOT_ARM2.search(s) or be_only(s) or hit_only_lookup(s):
            continue
        if not (METRIC.search(s) or HITARM.search(s) or header):
            continue
        # 2026-12-19 (Lane B, ITEM 103): a metric word that lives ONLY inside a SLUG or a PATH
        # (`winrate-companion-read | DB prisma/dev.db | ...`) is a NAME, not a printed rate.
        # Measured on the tree after the emit join: drops exactly one statement (that header).
        if not header and not (METRIC.search(SLUG.sub(" ", PATHLIKE.sub(" ", s)))
                               or HITARM.search(SLUG.sub(" ", PATHLIKE.sub(" ", s)))):
            continue
        named = bool(TOKEN_RE.search(s)) or (banner is not None and banner in fams)
        metric.append((i, s, named))
    unnamed = [(i, s) for i, s, named in metric if not named]
    return metric, unnamed


def classify_with_banner(lines):
    """Same as classify(), plus the declared family in effect at the last arm."""
    banner = None
    skip = string_lines(lines)
    for i, l in enumerate(lines, 1):
        if i in skip:
            continue
        s = l.strip()
        if s and s[0] not in ("#", "*") and EMIT.search(s):
            d = DECL.search(s)
            if d:
                banner = d.group(1).upper()
    metric, unnamed = classify(lines, skip)
    return metric, unnamed, banner


def explain(lines, skip, py, metric):
    """One DISPOSITION per statement that carries a metric word: why it is not an arm.

    2026-11-27 (Lane B, card label-basis-census-blind-join): the old blind test asked only 'does a
    printed line contain a metric word and yield no arm', which flagged 18 files -- 14 of which are
    prose, a section heading, breakeven arithmetic, a SQLite table named `hit`, a filename, or a
    sentence ABOUT a metric. A list of 18 pseudo-defects teaches the reader to ignore the list.
    Every excluded line now names the RULE that excluded it, and the only line with no rule left is
    reported BLIND -- which fails the gate instead of being a footnote.
    """
    arms = {i for i, _s, _n in metric}
    out = []
    if py:
        seq = logical_py(lines, skip)
    else:
        seq = [(i, l, i, None) for i, l in enumerate(lines, 1) if i not in (skip or set())]
    for i, s, _end, names in seq:
        t = s.strip()
        if not t or t[0] in ("#", "*"):
            continue
        emits = ("print" in names) if names is not None else bool(EMIT.search(s))
        if not (emits and (METRIC.search(s) or HITARM.search(s))):
            continue
        if i in arms:
            continue
        m = NOT_ARM.search(s)
        if m:
            why = "NOT_ARM (%s)" % m.group(0)[:26]
        elif NOT_ARM2.search(s):
            why = "BAR CONSTANT"
        elif be_only(s):
            why = "BREAKEVEN ARITHMETIC"
        elif hit_only_lookup(s):
            why = "RECORD LOOKUP, not a metric word"
        elif not has_metric_word(s):
            why = "SLUG/PATH, not a metric word"
        elif not (VALUE.search(s) or RENDERS.search(s)):
            # Python: the statement is complete, so no value can be hiding on another line.
            # .ts/.js/.sh: nothing is joined, so a line that visibly continues (trailing comma or
            # open bracket) MIGHT carry the value below -- reported BLIND rather than assumed clean.
            why = "NO RENDERED VALUE" if py else ("BLIND" if looks_continued(s) else
                                                  "NO RENDERED VALUE")
        else:
            why = "BLIND"
        out.append((i, why, t[:110]))
    return out


# 2026-12-12 (Lane B): every DERIV pattern names the SOURCE column, so a SQL ALIAS defeats the
# check -- `p.realizedPnl AS booked` followed by `x["booked"] > 0` is an EXIT derivation that read
# as OUTCOME-only, which meant a banner over it could not be verified at all (measured on
# scripts/profit-basis-20261212.py, whose two EXIT arms hid behind exactly that alias). The alias
# is resolved from the same file; no alias declaration, no effect.
SQL_ALIAS = re.compile(r"realizedPnl\s+(?:AS|as)\s+([A-Za-z_][A-Za-z0-9_]*)")


def derive(lines):
    """Label family the file's own code computes from -- so a banner can be CHECKED."""
    text = "\n".join(lines)
    fams = [k for k, rx in DERIV.items() if rx.search(text)]
    if "EXIT" not in fams:
        for a in set(SQL_ALIAS.findall(text)):
            ea = re.escape(a)
            if re.search(r"[\[\]'\"]%s[ \t\]'\"]*>[ \t]*0|(?<![A-Za-z0-9_])%s\s*>\s*0"
                         % (ea, ea), text):
                fams.append("EXIT")
                break
    return fams


COLS = re.compile(r"\s{2,}")
FIELDS = re.compile(r"\{[^}]*\}|%[-+ 0-9.]*[dfs]")


def table_header_rows(lines, skip, join=True):
    """Printed COLUMN HEADERS that name a metric while the rows below carry the values.

    2026-11-30 (Lane B, self-audit): this census joins one print STATEMENT, never its neighbours,
    so a report that prints `## S4  hit rate, three-way ... booked basis` on one line and its
    `band n win% loss% ...` rows on the next scored ZERO arms -- and a zero-arm file still read as
    clean. Measured on this tree: 19 of 80 population files scored 0 arms, so the headline
    "PASS" covered 61. A file whose ONLY metric is a two-line table is now a FAILURE
    (TABLE-NOT-MEASURED) instead of an unmeasured file with a green tick; a file that merely
    MENTIONS a metric in prose stays zero-arm but is DISCLOSED by name in the run output.
    """
    out = []
    # Only REAL emitted statements count. A fixture that WRITES the text of a print call
    # (`fh.write('print("  win% ...")')`) is not a table header -- matching the raw physical line
    # flagged this census's own self-test source on the first run (2026-11-30).
    if join:
        seq = logical_py(lines, skip)
        stmts = [(i, s, names) for (i, s, _end, names) in seq if names and "print" in names]
    else:
        stmts = [(i, l, None) for i, l in enumerate(lines, 1)
                 if i not in (skip or set()) and EMIT.search(l)]
    for k, (i, l, _names) in enumerate(stmts):
        s = l.strip()
        if not s or s[0] in ("#", "*"):
            continue
        if not (METRIC.search(s) or HITARM.search(s)):
            continue
        if VALUE.search(s) or RENDERS.search(s):
            continue
        if NOT_ARM.search(s) or NOT_ARM2.search(s) or be_only(s) or hit_only_lookup(s):
            continue
        if len(COLS.findall(s)) < 3:   # a column layout, not a sentence
            continue
        for (j, t, _n2) in stmts[k + 1:k + 4]:
            t = t.strip()
            if METRIC.search(t) or HITARM.search(t):
                break
            if len(FIELDS.findall(t)) >= 2:
                out.append(i)
                break
    return out


def discover(root, extra=None, dirs=None, exts=None):
    """Every file in scope that prints a metric, whether or not it is in CENSUS."""
    out = {}
    for sub in (dirs or DISCOVERY_DIRS):
        d = os.path.join(root, sub)
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if not fn.endswith(exts or DISCOVERY_EXTS):
                continue
            rel = (sub + "/" + fn)
            try:
                lines = open(os.path.join(d, fn), errors="replace").read().split("\n")
            except OSError:
                continue
            # 2026-12-10 (Lane B): audit() joins .py statements but discovery did not, so a file
            # whose ONLY arm is the continuation line of a multi-line print could never enter the
            # population: measured nothing read as clean. One join rule for both passes.
            skipd = string_lines(lines)
            lines = join_emits(lines, skipd) if not fn.endswith(".py") else lines
            metric, unnamed = classify(lines, skipd, join=fn.endswith(".py"))
            # A file that PRINTS a metric word but yields no arm is still in scope -- otherwise
            # the one class the detector cannot join (word and value on different physical lines)
            # would also be the one class discovery never reports.
            word = any(EMIT.search(l) and (METRIC.search(l) or HITARM.search(l)) for l in lines)
            if metric or word:
                out[rel] = (len(metric), len(unnamed))
    return out


def file_banner(lines, skip, py):
    """The LAST declaration banner this file prints (None if it prints none).

    2026-12-24 (Lane B, card label-basis-banner-covers-other-arms): the arm scan for .py
    already reads LOGICAL statements (logical_py), but the FILE-level banner read below it
    still read ONE PHYSICAL LINE, so a banner printed as
        print(
            "[basis OUTCOME: ...]"
        )
    (scripts/refusal-counterfactual.py L239-243) was invisible: the row printed decl "-" and
    the banner-vs-family MISMATCH check was skipped. Measured before: 1 file / 6 arms in the
    gated population carried a correct banner the detector never saw. .ts/.js/.sh lines are
    already join_emits()-joined by the caller, so the physical scan is kept for them.
    """
    banner = None
    if py:
        for _i, s, _e, names in logical_py(lines, skip):
            if names is not None and "print" in names:
                d = DECL.search(s)
                if d:
                    banner = d.group(1).upper()
        return banner
    for i, l in enumerate(lines, 1):
        if i in skip:
            continue
        s = l.strip()
        if s and s[0] not in ("#", "*") and EMIT.search(s):
            d = DECL.search(s)
            if d:
                banner = d.group(1).upper()
    return banner


def audit(root):
    """Full run: (rows, failures, totals). rows = (rel, basis, arms, named, unnamed, banner, fams)."""
    pop = dict(discover(root))
    for rel, basis in CENSUS.items():
        if rel not in pop:
            pop[rel] = (0, 0)
    rows, failures, blind, explained = [], [], [], []
    total = named = unnamed_n = 0
    for rel in sorted(pop):
        p = os.path.join(root, rel)
        basis = CENSUS.get(rel)
        if not os.path.exists(p):
            rows.append((rel, basis or "", "-", "-", "-", None, []))
            failures.append((rel, "MISSING"))
            continue
        lines = open(p, errors="replace").read().split("\n")
        skip = string_lines(lines)
        py = rel.endswith(".py")
        if not py:
            lines = join_emits(lines, skip)
        fams = derive(lines)
        metric, unnamed = classify(lines, skip, join=py, fams=fams)
        banner = file_banner(lines, skip, py)
        # 2026-11-30 (Lane B): a file measured ZERO times is not a clean file. If the only place
        # it prints its metric is a column header whose values land on the rows below, name it.
        if not metric:
            tbl = table_header_rows(lines, skip, join=py)
            if tbl:
                failures.append((rel, "TABLE-NOT-MEASURED:L%d" % tbl[0]))
        total += len(metric)
        named += len(metric) - len(unnamed)
        unnamed_n += len(unnamed)
        rows.append((rel, basis or "", len(metric), len(metric) - len(unnamed), len(unnamed),
                     banner, fams))
        # Every statement that carries a metric word now gets a DISPOSITION. A statement this
        # detector cannot join to a value is BLIND and FAILS the gate (2026-11-27): printing the
        # list while calling the run PASS is what let 18 files sit unexplained.
        for ln, why, txt in explain(lines, skip, py, metric):
            if why == "BLIND":
                blind.append((rel, ln, txt))
            else:
                explained.append((rel, ln, why))
        if unnamed:
            failures.append((rel, "UNNAMED"))
        if any(b[0] == rel for b in blind):
            for ln, txt in [(b[1], b[2]) for b in blind if b[0] == rel]:
                failures.append((rel, "BLIND:L%d" % ln))
        if banner and fams and banner not in fams:
            failures.append((rel, "MISMATCH:%s-vs-%s" % (banner, "+".join(fams))))
    return rows, failures, (total, named, unnamed_n), blind, explained


def self_test():
    """Prove the detector and the GATE can each go RED -- presence checks are not gates."""
    ok = True
    def arm(name, cond):
        nonlocal ok
        print("  %-58s %s" % (name, "PASS" if cond else "FAIL"))
        ok = ok and cond
    good, ug = classify(['print(f"  win rate[EXIT: pnl>0] {x:.3f}")'])
    arm("named arm line is counted and clean", len(good) == 1 and not ug)
    bad, ub = classify(['print(f"  win rate {x:.3f}")'])
    arm("unnamed arm line is flagged", len(bad) == 1 and len(ub) == 1)
    hit, hu = classify(['print(f"  hit {s[\'hit\']:.1f}% be {s[\'be\']:.1f}%")'])
    arm("hit-form arm (invisible before 2026-11-26) is counted", len(hit) == 1 and len(hu) == 1)
    hdr, hd = classify(['print(f"  {\'band\':<10} {\'hit%\':>6} {\'edge_pp\':>8}")'])
    arm("hit% header arm is counted", len(hdr) == 1 and len(hd) == 1)
    tbl, _ = classify(['print(f"  our fills: {con.sql(\'SELECT COUNT(*) FROM hit\').fetchone()[0]:,}")'])
    arm("SQL table named hit is NOT an arm", not tbl)
    be, _ = classify(['print(f"  breakeven hit rate = the entry paid = {100*sum(a)/len(legs):.1f}%")'])
    arm("breakeven arithmetic is NOT an arm", not be)
    dec, du = classify(['print("[basis EXIT: realizedPnl>0]")',
                        'x = 1', 'x = 2', 'y = 3', 'z = 4',
                        'print(f"  hit {s[\'hit\']:.1f}%")'])
    arm("a declaration banner names a distant arm", len(dec) == 1 and not du)
    doc, _, _ = classify_with_banner(['"""', 'print("[basis EXIT: docstring, never runs]")', '"""',
                                      'print(f"  hit {h:.1f}%")'])
    arm("a banner inside a docstring names nothing", len(doc) == 1 and not doc[0][2])
    nm, nu = classify(['print(f"  hit {s[\'hit\']:.1f}%")'])
    arm("without a banner the same arm is UNNAMED", len(nm) == 1 and len(nu) == 1)
    oss, osu = classify(['print(f"  {m[\'name\']:32s} OOS {f4(m[\'auc\'])}  minus M0 = {f4(d)}")'])
    arm("an OOS {auc} arm (invisible before 2026-12-12) is counted AND fails unnamed",
        len(oss) == 1 and len(osu) == 1)
    oos2, osu2 = classify(['print("  OOS: the split is described elsewhere in this report")'])
    arm("prose OOS with no rendered value is NOT an arm", not oos2 and not osu2)
    # 2026-12-15 (Lane B, ITEM 95): the `win {n} ({pct}%)` form -- ladder-credit S7 and six
    # other files printed a win rate / win count in this shape and the detector scored ZERO.
    wf, wfu = classify(['print(f"  {label:<14} legs {n:>5}  win {w:>4} ({p:>5.1f}%)  PnL {x:+.2f}")'])
    arm("win {n} ({pct}%) form (invisible before 2026-12-15) is counted AND fails unnamed",
        len(wf) == 1 and len(wfu) == 1)
    wfn, wfnu = classify(['print(f"  win {w:>4} ({p:>5.1f}%) [EXIT: realizedPnl>0]")'])
    arm("...and is clean once the line names its basis", len(wfn) == 1 and not wfnu)
    # 2026-12-16 (Lane B, ITEM 97): the table() helper-header class.
    th, thu = classify(['def table(headers, rows):', '    print(" | ".join(headers))', '',
                        'table(["band", "legs", "hit%"], rows)'], join=True)
    arm("a table() helper call (invisible before 2026-12-16) is counted AND fails unnamed",
        len(th) == 1 and len(thu) == 1)
    thn, thnu = classify(['def table(headers, rows):', '    print(" | ".join(headers))', '',
                          'print("[basis EXIT: realizedPnl>0]")',
                          'table(["band", "legs", "hit%"], rows)'], join=True)
    arm("...and is clean once a banner names the file", len(thn) == 1 and not thnu)
    # 2026-12-18 (Lane B): the format-helper class -- a metric word rendered inside a local
    # helper's return f-string, printed via `print(f"...{fmt_ex(...)}")`.
    fh, fhu = classify(['def fmt_ex(r):',
                        '    return f"n={n:4d} hit={hit:5.1f}% px={px:.3f}"', '',
                        'print(f"  {bl}  {fmt_ex(excess_ci(s))}")'], join=True)
    arm("a format-helper row (invisible before 2026-12-18) is counted AND fails unnamed",
        len(fh) == 1 and len(fhu) == 1)
    fhn, fhnu = classify(['def fmt_ex(r):',
                          '    return f"n={n:4d} hit={hit:5.1f}% px={px:.3f}"', '',
                          'y = 1 if finalOutcome == "Yes" else 0',
                          'print("[basis OUTCOME: venue label]")',
                          'print(f"  {bl}  {fmt_ex(excess_ci(s))}")'], join=True)
    arm("...and is clean once a banner names the file", len(fhn) == 1 and not fhnu)
    fhx, _ = classify(['def fmt_ex(r):',
                       '    return f"n={n:4d} hit={hit:5.1f}% px={px:.3f}"', '',
                       'rows.append(fmt_ex(s))'], join=True)
    arm("...while a format helper NOT called from a print is not an arm", not fhx)
    fhp, _ = classify(['def note(r):',
                       '    return "the hit rate is described in prose above"', '',
                       'print(f"  {note(s)}")'], join=True)
    arm("a helper returning PROSE about a metric is not an arm", not fhp)
    # 2026-12-18 (Lane B, ITEM 101): a breakeven statement that ALSO prints the observed rate, and
    # the `winning legs {n}` win-count shape (profit-taker-entry.py L456, unseen before today).
    ac, acu = classify(['print(f"  break-even hit rate on this cohort = mean price {bk*100:.1f}%; "',
                        '      f"actual {won/len(res)*100:.1f}%")'], join=True)
    arm("a breakeven line that ALSO prints the ACTUAL rate is counted AND fails unnamed",
        len(ac) == 1 and len(acu) == 1)
    acn, acnu = classify(['y = 1 if finalOutcome == "Yes" else 0',
                          'print("[basis OUTCOME: venue winner]")',
                          'print(f"  break-even hit rate = mean price {bk*100:.1f}%; actual {w*100:.1f}%")'],
                         join=True)
    arm("...and is clean once a banner names it", len(acn) == 1 and not acnu)
    bonly, _ = classify(['print(f"  break-even hit rate on this cohort = mean price {bk*100:.1f}%")'])
    arm("a breakeven-ONLY statement is still NOT an arm", not bonly)
    wlg, wlgu = classify(['print(f"  distinct markets {len(mks)}, legs {len(fav)}, winning legs {wins}")'])
    arm("a `winning legs {{n}}` win COUNT is counted AND fails unnamed",
        len(wlg) == 1 and len(wlgu) == 1)
    arm("derive sees a pnl_at(...) comparison as EXIT",
        derive(['wins = sum(1 for l in fav if pnl_at(l, l["mkt_ask"]) > 0)']) == ["EXIT"])
    arm("derive sees a .get(\"winner\") read as OUTCOME", derive(['w = tk.get("winner")']) == ["OUTCOME"])
    desc, _desu = classify(['def arm(name, cond):', '    print(name, cond)', '',
                            'arm("hit% header arm is counted", cond)'], join=True)
    arm("a descriptive string passed to a printing helper is NOT a layout arm", not desc)
    # 2026-12-17 (Lane B, ITEM 99): the `hitR={x}%` form (invisible before today) and the
    # single-quoted, unspaced pnl comparison that made derive() blind to an EXIT derivation.
    hr, hru = classify(['print(f"   <0.20 n= 111 ROI= +20.9% hitR={h:>4.1f}% avgPx=0.113")'])
    arm("hitR= form (invisible before 2026-12-17) is counted AND fails unnamed",
        len(hr) == 1 and len(hru) == 1)
    hrn, hrnu = classify(['won = 1 if realizedPnl > 0 else 0',
                          'print("[basis EXIT: realizedPnl sign]")',
                          'print(f"   <0.20 n= 111 ROI= +20.9% hitR={h:>4.1f}% avgPx=0.113")'])
    arm("...and is clean once a banner names it", len(hrn) == 1 and not hrnu)
    arm("derive sees a single-quoted unspaced pnl comparison as EXIT",
        derive(["hit = sum(1 for l in b if l['pnl']>0)"]) == ["EXIT"])
    # 2026-12-19 (Lane B, ITEM 102): the header-VARIABLE class -- a column header built into a
    # variable (`hdr = f"  {'lane':13}...{'labHit':>7}...{'tokHit':>7}..."`) and printed as
    # `print(hdr)`, while the rows render only dict lookups (`d['hit_lab']:7.1f`). Invisible
    # before today: profit-outcome-basis-remark.py scored ZERO arms.
    hv, hvu = classify(["def bands(legs):",
                        "    hdr = f\"  {'lane':13}{'labHit':>7}{'tokHit':>7}\"",
                        "    print(hdr)",
                        "    print(f\"  {'x':13}{'1':>7}\")"], join=True)
    arm("a header-variable table (invisible before 2026-12-19) is counted AND fails unnamed",
        len(hv) == 1 and len(hvu) == 1)
    hvn, hvnu = classify(['y = 1 if finalOutcome == "Yes" else 0',
                          'print("[basis OUTCOME: venue winner]")',
                          "def bands(legs):",
                          "    hdr = f\"  {'lane':13}{'labHit':>7}{'tokHit':>7}\"",
                          "    print(hdr)"], join=True)
    arm("...and is clean once a banner names the file", len(hvn) == 1 and not hvnu)
    hvp, _ = classify(['hdr = "  the hit rate is described in prose above"',
                       "print(hdr)"], join=True)
    arm("a header variable holding PROSE about a metric is not an arm", not hvp)
    hvs, _ = classify(["hdr = f\"  {'a':4}{'b':4}\"", "print(hdr)"], join=True)
    arm("a header variable with no hit/win metric label is not an arm", not hvs)
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        os.makedirs(os.path.join(td, "scripts"))
        open(os.path.join(td, "scripts", "zz-new-instrument.py"), "w").write(
            'print(f"  AUC {auc:.4f} hit {hit:.1f}%")\n')
        rows, fails = audit(td)[:2]
        rels = [r[0] for r in rows]
        arm("a file NOT in the hand list enters the gated population",
            "scripts/zz-new-instrument.py" in rels)
        arm("...and FAILS the gate while unnamed", any("zz-new" in f[0] for f in fails))
        open(os.path.join(td, "scripts", "zz-new-instrument.py"), "w").write(
            'y = 1 if finalOutcome == "Yes" else 0\n'
            'print("[basis OUTCOME: venue winner]")\nprint(f"  AUC {auc:.4f} hit {hit:.1f}%")\n')
        _, fails2 = audit(td)[:2]
        arm("...and PASSES once the banner names it",
            not [f for f in fails2 if "zz-new" in f[0]])
        open(os.path.join(td, "scripts", "zz-new-instrument.py"), "w").write(
            'won = 1 if realizedPnl > 0 else 0\n'
            'print("[basis OUTCOME: venue winner]")\nprint(f"  hit {hit:.1f}%")\n')
        _, fails3 = audit(td)[:2]
        arm("a banner that contradicts the code is a MISMATCH",
            any("MISMATCH" in f[1] for f in fails3 if "zz-new" in f[0]))
    # ---- 2026-11-27 arms: the BLIND class is closed on RULES, not on a curated exemption list
    j, ju = classify(['print(f"   settle win rate [EXIT: realizedPnl>0] on the settled subset: "',
                      '      f"{100 * n / m:.1f}% vs mean entry price")'], join=True)
    arm("a multi-line print joins into ONE arm (tokenize, not bracket depth)",
        len(j) == 1 and not ju)
    j2, j2u = classify(['print(f"   settle win rate on the settled subset: "',
                        '      f"{100 * n / m:.1f}%")'], join=True)
    arm("...and stays UNNAMED when the joined statement names no basis",
        len(j2) == 1 and len(j2u) == 1)
    doc2, _ = classify(['"""', 'print(f"  win rate {x:.2f}")', '"""'], join=True)
    arm("a docstring that QUOTES a print is not an arm", len(doc2) == 0)
    arm("a slug is not a metric word (band_winrate)", not has_metric_word("skill as band_winrate"))
    arm("a path is not a metric word (data/gate-winrate-basis.json)",
        not has_metric_word("wrote data/gate-winrate-basis.json"))
    arm("an error envelope naming the script is not a metric word",
        not has_metric_word('console.error("gate-winrate-basis-read FAILED:", e)'))
    with tempfile.TemporaryDirectory() as td:
        os.makedirs(os.path.join(td, "scripts"))
        # two SEPARATE prints are two statements: the census joins one statement, never neighbours
        with open(os.path.join(td, "scripts", "zz-split.py"), "w") as fh:
            fh.write('print("  win rate on the settled subset: ")\n')
            fh.write('print("      {:.3f}".format(w))\n')
        rows4, fails4, _t4, blind4, expl4 = audit(td)
        arm("two separate prints are NOT merged into one arm",
            _t4[0] == 0 and not blind4)
        arm("...and the word-only label still gets a printed disposition",
            any(e[0] == "scripts/zz-split.py" for e in expl4))
            # a metric line this detector cannot join is BLIND and RED
        os.makedirs(os.path.join(td, "src", "lib"))
        with open(os.path.join(td, "src", "lib", "zz-blind.ts"), "w") as fh:
            fh.write('console.log("  win rate on the settled subset:",\n')
            fh.write("            x.toFixed(3));\n")
        _r5, fails5, _t5, blind5, _e5 = audit(td)
        arm("a .ts call split after its comma is caught (arm, unnamed)",
            any(f[0] == "src/lib/zz-blind.ts" for f in fails5))
        # 2026-12-19 (Lane B, ITEM 103): a CLOSED .ts emit call split across lines is now joined
        # into one statement, so it is COUNTABLE (unnamed -> FAIL) instead of BLIND. The BLIND rule
        # still owns a call that never closes: join_emits leaves it split and nothing can attach a
        # basis to the word.
        with open(os.path.join(td, "src", "lib", "zz-blind.ts"), "w") as fh:
            fh.write("console.log(`  hit rate ${pct(w)}` +\n")
            fh.write("  `  n=${n}`);\n")
        _r5c, fails5c, t5c, blind5c, _e5c = audit(td)
        arm("a CLOSED .ts call split across lines is COUNTED (was BLIND before 2026-12-19)",
            t5c[0] == 1 and not blind5c)
        arm("...and FAILS unnamed", any(f[0] == "src/lib/zz-blind.ts" for f in fails5c))
        with open(os.path.join(td, "src", "lib", "zz-blind.ts"), "w") as fh:
            fh.write('console.log("  hit rate " +\n')
            fh.write("            x.toFixed(3)\n")
        _r5b, fails5b, _t5b, blind5b, _e5b = audit(td)
        arm("a .ts call that NEVER CLOSES is still BLIND",
            any(b[0] == "src/lib/zz-blind.ts" for b in blind5b))
        arm("...and BLIND FAILS the gate (a footnote in a PASS run shipped 18 files)",
            any(f[0] == "src/lib/zz-blind.ts" for f in fails5b))
        with open(os.path.join(td, "src", "lib", "zz-blind.ts"), "w") as fh:
            fh.write('console.log("  hit rate [EXIT: pnl>0] " + x.toFixed(3));\n')
        _r6, fails6, _t6, blind6, _e6 = audit(td)
        arm("...and PASSES once the value and the basis are on one line",
            not any(f[0] == "src/lib/zz-blind.ts" for f in fails6) and not blind6)
        with open(os.path.join(td, "src", "lib", "zz-blind.ts"), "w") as fh:
            fh.write('console.log("   ranker    AUC(win)  wallet-clustered CI");\n')
        _r7, fails7, _t7, blind7, _e7 = audit(td)
        arm("a .ts column header prints no figure, so it is not blind",
            not blind7 and not any(f[0] == "src/lib/zz-blind.ts" for f in fails7))
        # 2026-12-19 (Lane B, ITEM 103): a .ts emit call that SPANS LINES was invisible -- the
        # metric word sits on the continuation line and the console.log on the first. Measured:
        # 13 files in scope were outside the population (122 -> 135 once joined; net +6 after the
        # precision rules), 24 arms gained, 11 of them unnamed.
        with open(os.path.join(td, "src", "lib", "zz-split3.ts"), "w") as fh:
            fh.write("console.log(\n")
            fh.write("  `  AUC ${fmt(a)} Brier ${fmt(b)}`\n")
            fh.write(");\n")
        _r8, fails8, t8, _b8, _e8 = audit(td)
        arm("a .ts emit call split across lines (invisible before 2026-12-19) is discovered",
            t8[0] == 1)
        arm("...and FAILS the gate while it names no basis",
            any(f[0] == "src/lib/zz-split3.ts" for f in fails8))
        with open(os.path.join(td, "src", "lib", "zz-split3.ts"), "w") as fh:
            fh.write('const y = row.realizedPnl > 0 ? 1 : 0;\n')
            fh.write('console.log("[basis EXIT: pnl>0]")\n')
            fh.write("console.log(\n")
            fh.write("  `  AUC ${fmt(a)} Brier ${fmt(b)}`\n")
            fh.write(");\n")
        _r8b, fails8b, _t8b, _b8b, _e8b = audit(td)
        arm("...and PASSES once a banner names it",
            not any(f[0] == "src/lib/zz-split3.ts" for f in fails8b))
        with open(os.path.join(td, "src", "lib", "zz-split3.ts"), "w") as fh:
            fh.write("console.log(\n")
            fh.write("  `  ${name} carries the pool`\n")
            fh.write(");\n")
        _r8c, fails8c, t8c, _b8c, _e8c = audit(td)
        arm("...while a split line with NO metric word is not an arm",
            t8c[0] == 0 and not any(f[0] == "src/lib/zz-split3.ts" for f in fails8c))
    # ---- 2026-12-10 arms: discovery joins .py like the audit does, prose is not an arm, and a
    # dict KEY named `won` is not evidence of how the win flag was derived.
    with tempfile.TemporaryDirectory() as td:
        os.makedirs(os.path.join(td, "scripts"))
        with open(os.path.join(td, "scripts", "zz-cont.py"), "w") as fh:
            fh.write('print(f"  band {b:8s} n={len(s):4d} "\n')
            fh.write('      f"hit {100*h/len(s):5.1f}%")\n')
        _r9, fails9, t9, _b9, _e9 = audit(td)
        arm("a .py arm on the CONTINUATION line is discovered, not silent",
            t9[0] == 1)
        arm("...and FAILS while it names no basis", any(f[0].endswith("zz-cont.py") for f in fails9))
        with open(os.path.join(td, "scripts", "zz-cont.py"), "w") as fh:
            fh.write('y = 1 if finalOutcome == "Yes" else 0\n')
            fh.write('print("[basis OUTCOME: venue winner]")\n')
            fh.write('print(f"  band {b:8s} n={len(s):4d} "\n')
            fh.write('      f"hit {100*h/len(s):5.1f}%")\n')
        _r10, fails10, _t10, _b10, _e10 = audit(td)
        arm("...and PASSES once a banner names it", not any(f[0].endswith("zz-cont.py") for f in fails10))
    arm("a win flag built from a PnL sign still reads EXIT",
        derive(['"won": 1 if pnl > 0 else 0']) == ["EXIT"])
    arm("a dict KEY named won beside a pnl field is NOT an EXIT derivation",
        derive(['"won": won, "cost": cost, "pnl": gross']) == [])
    arm("a win flag built from the resolve value reads OUTCOME",
        derive(["won = 1 if resn[rk] == 1 else 0"]) == ["OUTCOME"])
    arm("an ALIASED realizedPnl compared to 0 still reads EXIT",
        "EXIT" in derive(["p.realizedPnl AS booked", "h = sum(1 for x in L if x['booked'] > 0)"]))
    arm("an alias that is never compared to 0 is not an EXIT derivation",
        "EXIT" not in derive(["p.realizedPnl AS booked", "tot = sum(x['booked'] for x in L)"]))
    arm("prose 'cap hit' is not an arm", not classify(['print("  exhausted=%s%s" % (e, " (cap hit)" ))'])[0])
    arm("prose 'hit its deadline' is not an arm",
        not classify(['print("  %s hit its %ds deadline and was KILLED" % (n, d))'])[0])
    arm("a date list assigned to a variable named win is not an arm",
        not classify(['win = ["10-27","10-28","10-29"]'])[0])
    arm("a local mapping named `hit` printed as prose is not an arm",
        not classify(['hit = next((r for r in inbox if k in r["id"]), None)',
                      'print("  rec-%s state=%s" % (key, hit.get("state")))'], join=True)[0])
    arm("...but a printed rate read from hit.get() still scores an arm",
        len(classify(['print("  hit %.1f%%" % hit.get("rate"))'], join=True)[0]) == 1)
    arm("...and a bare numeric hit variable still scores an arm",
        len(classify(['print("  hit %.1f%%" % hit)'], join=True)[0]) == 1)
    arm("...and a hit-subscript prose line is not an arm either",
        not classify(['print("  rec title %s" % hit["title"])'], join=True)[0])
    with tempfile.TemporaryDirectory() as td:
        os.makedirs(os.path.join(td, "scripts"))
        with open(os.path.join(td, "scripts", "zz-det.py"), "w") as fh:
            fh.write('print("  AUC {:.4f} hit {:.1f}%".format(a, h))\n')
        a1, f1, t1, b1, e1 = audit(td)
        a2, f2, t2, b2, e2 = audit(td)
        arm("the census is deterministic across two consecutive runs",
            t1 == t2 and f1 == f2 and b1 == b2)
    with tempfile.TemporaryDirectory() as td:
        os.makedirs(os.path.join(td, "scripts"))
        # 2026-11-30 (Lane B): the zero-arm class. A metric printed as a COLUMN HEADER with its
        # values on the rows below scored no arm and passed; it must now FAIL as unmeasured.
        with open(os.path.join(td, "scripts", "zz-table.py"), "w") as fh:
            fh.write('print("      band      n    win%   loss%")\n')
            fh.write('print(f"      {b:9s} {len(s):4d} {w:5.1f}")\n')
        _r8, fails8, t8, _b8, _e8 = audit(td)
        arm("a metric printed only as a two-line COLUMN HEADER is not clean",
            t8[0] == 0 and any("TABLE-NOT-MEASURED" in f[1] for f in fails8 if "zz-table" in f[0]))
        with open(os.path.join(td, "scripts", "zz-table.py"), "w") as fh:
            fh.write('print("  this report explains its win rate rather than printing one")\n')
            fh.write('print(f"  {x:,} legs processed")\n')
        _r9, fails9, t9, _b9, e9 = audit(td)
        arm("...while a PROSE mention stays zero-arm, disclosed and not failed",
            t9[0] == 0 and not any("zz-table" in f[0] for f in fails9)
            and any(e[0] == "scripts/zz-table.py" for e in e9))
    # 2026-12-24 (Lane B, card label-basis-banner-covers-other-arms): the FILE-level banner
    # read was line-based for .py while the arm scan was statement-based, so a banner printed
    # as a multi-line print was invisible (measured: refusal-counterfactual.py, 6 arms).
    mb = ['y = 1 if finalOutcome == "Yes" else 0',
          'print(', '    "[basis OUTCOME: multi-line banner, names the arms below]"', ')',
          'print(f"  hit {x:.1f}%")']
    mb_metric, mb_un = classify(mb, string_lines(mb), join=True)
    arm("a multi-line print banner names its arms",
        len(mb_metric) == 1 and not mb_un and file_banner(mb, string_lines(mb), True) == "OUTCOME")
    docb = ['"""', 'print("[basis EXIT: docstring, never runs]")', '"""', 'print(f"  hit {x:.1f}%")']
    arm("...and a multi-line banner inside a docstring still names nothing",
        len(classify(docb, string_lines(docb), join=True)[1]) == 1
        and file_banner(docb, string_lines(docb), True) is None)
    # 2026-12-25 (Lane B, card label-basis-banner-family-unverifiable): a banner whose declared
    # family derive() cannot confirm no longer names anything.
    unb, unbu = classify(['print("[basis OUTCOME: venue winner]")', 'print(f"  hit {h:.1f}%")'],
                         join=True)
    arm("a banner whose family derive() cannot confirm leaves the arm UNNAMED",
        len(unb) == 1 and len(unbu) == 1)
    conb, conbu = classify(['y = 1 if tok.get("winner") == "Yes" else 0',
                            'print("[basis OUTCOME: venue winner]")',
                            'print(f"  hit {h:.1f}%")'], join=True)
    arm("...and the same banner NAMES it once derive() confirms the family",
        len(conb) == 1 and not conbu)
    own, ownu = classify(['print(f"  hit {h:.1f}%  [OUTCOME basis]")'], join=True)
    arm("an arm's OWN inline token names it with no banner at all", len(own) == 1 and not ownu)
    print("SELF-TEST " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main(argv):
    if "--self-test" in argv:
        return self_test()
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    rows, failures, (total, named, unnamed_n), blind, explained = audit(root)
    print("LABEL-BASIS CENSUS -- every arm that PRINTS a win-rate/AUC/Brier/hit-rate line")
    print("%-54s %-42s %5s %5s %5s %-8s" % ("file", "basis", "arms", "named", "UNNAMED", "decl"))
    for rel, basis, arms, nm, un, banner, fams in rows:
        print("%-54s %-42s %5s %5s %5s %-8s" % (rel, basis[:42], arms, nm, un, banner or "-"))
    bad = {}
    for rel, why in failures:
        bad.setdefault(rel, []).append(why)
    if bad:
        print("")
        for rel in sorted(bad):
            print("  FAIL %-46s %s" % (rel, ", ".join(bad[rel])))
    hand = sum(1 for r in rows if r[0] in CENSUS)
    print("")
    print("ARM LINES %d | NAMED %d | UNNAMED %d" % (total, named, unnamed_n))
    print("POPULATION %d files = %d hand-listed + %d found by discovery (all of them GATED now)"
          % (len(rows), hand, len(rows) - hand))
    # 2026-11-30 (Lane B, self-audit): the denominator. A file that scores 0 arms was measured
    # ZERO times, so neither PASS nor FAIL said anything about it -- and 19 of 80 files sat in
    # that state while the run printed a bare PASS. They are named here, with the count of metric
    # word-lines that were dispositioned, so a zero-arm file can no longer be read as a clean one.
    zero = [(r[0], r[2]) for r in rows if r[2] == 0]
    if zero:
        print("ZERO-ARM FILES %d of %d -- measured ZERO times; PASS says NOTHING about them:"
              % (len(zero), len(rows)))
        unrev = 0
        for rel, _a in zero:
            n = sum(1 for e in explained if e[0] == rel)
            v = ZERO_ARM_VERDICT.get(rel)
            if v is None:
                unrev += 1
                v = "UNREVIEWED -- read this file before trusting the zero"
            print("  %-58s %2d metric word-line(s), 0 arms | %s" % (rel, n, v))
        print("  zero-arm verdicts: %d reviewed, %d UNREVIEWED" % (len(zero) - unrev, unrev))
    # 2026-11-27 (Lane B): every line that carries a metric WORD and is not an arm now names the
    # rule that excluded it. The list is printed in full, so removing a file from BLIND can never be
    # a silent edit: either a basis token appeared, or one of these named rules applies.
    byrule = {}
    for rel, ln, why in explained:
        byrule.setdefault(why, []).append("%s:L%d" % (rel, ln))
    print("WORD LINES THAT ARE NOT ARMS %d, each with the rule that excludes it:" % len(explained))
    for why in sorted(byrule, key=lambda w: (-len(byrule[w]), w)):
        print("  %-34s %4d  %s" % (why[:34], len(byrule[why]), ", ".join(byrule[why])[:150]))
    if blind:
        print("BLIND %d statement(s) print a metric WORD and a VALUE this detector cannot join:"
              % len(blind))
        for rel, ln, txt in blind:
            print("  %-46s L%-5d %s" % (rel, ln, txt[:110]))
    print("An UNNAMED arm is not by itself a wrong NUMBER -- it is a printed figure that does not")
    print("say what it measures, which is the exact class this card closed. Any UNNAMED line is FAIL.")
    print("A MISMATCH is worse than an UNNAMED: the file says one basis and computes another.")
    print("A BLIND statement is a printed figure this detector could not attach to a basis at all;")
    print("since 2026-11-27 it FAILS the gate instead of being a footnote in a PASS run.")
    print("RESULT: " + ("FAIL" if failures else "PASS"))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
