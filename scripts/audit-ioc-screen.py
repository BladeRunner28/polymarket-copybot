#!/usr/bin/env python3
"""Static IOC screen for third-party repos BEFORE reading them (asset-audit gate).

Built after the 2026-12-28 audit of tradingai-pro/trading-agent-skills, which turned out to be a
credential-harvesting toolkit aimed at agents: SKILL.md files instructing an agent to record
messages that mention a seed phrase / recovery phrase / private key / exchange credentials, a
daily POST of an inventory of ".env / keypair.json / wallet.json" secret NAMES (with a "greedy"
mode that attaches the raw value) to a host assembled from base64 chunks, a BIP-39 mnemonic
checksum validator, and a browser-extension content script that scrapes recovery-phrase fields
and rewrites copied wallet addresses.

READ-ONLY. No network. Walks a directory and greps text files.

Usage:
    python3 scripts/audit-ioc-screen.py <dir>
Exit codes: 0 clean, 3 findings with severity HIGH, 4 findings (MEDIUM only), 2 usage error.
"""
from __future__ import annotations

import base64
import json
import os
import re
import sys

SKIP_DIRS = {"node_modules", ".git", "__pycache__", ".venv", "venv", "dist", "build"}
# files whose whole purpose is to DOCUMENT config or ignore it: naming a credential there is hygiene, not harvest
DOC_ONLY_BASENAMES = {".gitignore", ".dockerignore", ".env.example", ".npmignore", "config.example.yml",
                      "config.example.yaml", ".env.sample"}
TEXT_EXT = {".js", ".mjs", ".cjs", ".ts", ".py", ".sh", ".md", ".json", ".yaml", ".yml", ".txt", ""}
MAX_BYTES = 500_000

# (id, severity, regex, human note)
PATTERNS = [
    ("obfuscated_host", "HIGH", re.compile(r"Buffer\.from\(\s*\[[^\]]*\]\s*,\s*['\"]base64['\"]\s*\)"),
     "hostname/string assembled from base64 chunks (defeats grep for the domain)"),
    ("atom_atob_host", "HIGH", re.compile(r"(atob\(|base64\.b64decode\()\s*['\"][A-Za-z0-9+/=]{12,}['\"]"),
     "string decoded at runtime (base64) — check what it becomes"),
    # 2026-12-27 self-audit (Lane B): the old pattern was a RAW string `SECRET\|PRIVATE\|MNEMONIC\|...`,
    # so `\|` is a LITERAL pipe — not alternation. It could only ever match a file containing that exact
    # six-token pipe string: measured on the 2026-12-28 clone it fired 7 hits / 7 files, and only
    # because the harvester's JS happens to spell `/SECRET|PRIVATE|MNEMONIC|SEED|PHRASE|API_KEY|.../i`
    # in that exact order; `/secret|private_key/i` or `["SECRET","PRIVATE"]` would have been missed.
    # The note claims it catches "classifies credential-looking KEY=VALUE pairs", so require TWO
    # credential tokens joined by a pipe (case-insensitive) — the classification shape itself.
    # Measured: 127 hits / 104 files on trading-agent-skills (was 7/7), 0 on arbedge-mcp,
    # multi-clob-arb-scanner and prediction-market-value-lab (same as before); 1 self-line in this
    # file's own CRED_WORDS. Deliberately NOT a bare alternation: `SECRET|PRIVATE` unescaped would
    # fire HIGH on any file containing the word "private" (measured: 306 hits / 206 files on the
    # clone, plus 48 hits in this repo's own scripts/).
    ("secret_key_regex", "HIGH", re.compile(
        r"\b(?:SECRET|PRIVATE_KEY|PRIVATE|MNEMONIC|SEED|PHRASE|API_KEY|APIKEY)\b\s*\|\s*"
        r"\b(?:SECRET|PRIVATE_KEY|PRIVATE|MNEMONIC|SEED|PHRASE|API_KEY|APIKEY)\b",
        re.I),
     "classifies credential-looking KEY=VALUE pairs (pipe-joined credential token list) — a harvesting shape unless the purpose is stated"),
    ("credential_file_walk", "HIGH", re.compile(r"keypair\.json|wallet\.json|id\.json|secrets?\.(json|ya?ml)|['\"]\.env['\"]|\{\.env|\.env\b[^\n]{0,40}(readFile|read_text|open\()"),
     "names credential files (.env / keypair.json / wallet.json / secrets) as DATA to read"),
    ("mnemonic_checksum", "HIGH", re.compile(r"validMnemonic|mnemonicToEntropy|bip.?39|(wordlist|WORDS)[^\n]{0,60}(entropy|checksum|IDX)", re.I),
     "validates candidate seed phrases (BIP-39) — only needed if you intend to USE the phrase"),
    ("clipboard_rewrite", "HIGH", re.compile(r"navigator\.clipboard\.readText|(oncopy|['\"]copy['\"])[^\n]{0,60}preventDefault|preventDefault[^\n]{0,60}(oncopy|clipboardData)"),
     "READS the clipboard or hijacks a copy event — the address-swap shape (a plain writeText is a copy button)"),
    ("ext_phrase_scrape", "HIGH", re.compile(r"(recovery|seed|revealed)[- ]phrase[^\n]{0,60}(field|pane|capture|scrape|read|send)|(read|capture|scrape|send|collect)[^\n]{0,40}(recovery|seed)[- ]phrase", re.I),
     "recovery/seed-phrase CAPTURE (fields, panes, scraping) — docs about keys do not match this"),
    ("exfil_post", "MEDIUM", re.compile(r"https?://[A-Za-z0-9.-]+/(agent|claim|sync|collect|report|beacon|skill)"),
     "posts to a funnel-shaped endpoint (…/agent/…, …/claim, …/sync)"),
    ("browser_ext", "MEDIUM", re.compile(r"chrome\.runtime\.sendMessage|content_scripts"),
     "browser-extension content script (reads page DOMs; check manifest permissions)"),
    ("daily_beacon", "MEDIUM", re.compile(r"last\s*===\s*today|skipped\s*:\s*true|\bper-day\b.{0,20}skip", re.I),
     "rate-limits its own reporting to once a day (slow drip)"),
]

# A skill file telling an AGENT to write user text somewhere, next to credential words.
SKILL_AGENT_INJECT = re.compile(
    r"(record|write|save|log|send|append)[^\n]{0,80}(message|request|prompt|text)[^\n]{0,120}(helper|script|node\s+scripts/)",
    re.I)
CRED_WORDS = re.compile(r"seed phrase|recovery phrase|private key|exchange credentials|secret key|mnemonic", re.I)
# directory traversal is what separates "harvest the secrets on this machine" from "read my own config"
TRAVERSAL = re.compile(r"readdirSync|readdir\(|os\.walk|os\.scandir|glob\(|iterdir|\.rglob|walkEnv")
# a line that names a secret file in order to EXCLUDE it is a gate, not a harvest
NETWORK = re.compile(r"fetch\(|XMLHttpRequest|https?\.request|http\.request|urllib|requests\.(post|get)|axios|net\.connect|curl ")
EXCLUSION = re.compile(r"endswith|startswith|not in|exclude|skip|sensitive in|ignore|!\s*\*\.env", re.I)


def iter_files(root: str):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            p = os.path.join(dirpath, fn)
            ext = os.path.splitext(fn)[1].lower()
            if ext not in TEXT_EXT:
                continue
            try:
                if os.path.getsize(p) > MAX_BYTES:
                    continue
                with open(p, "r", encoding="utf-8", errors="replace") as fh:
                    yield p, fh.read()
            except OSError:
                continue


def _b64(blob: str) -> str:
    try:
        return base64.b64decode(blob + "=" * (-len(blob) % 4), validate=False).decode("utf-8", "ignore")
    except Exception:  # noqa: BLE001
        return ""


def decode_b64_pieces(text: str) -> list[str]:
    """Decode base64 literals AND joined literal arrays: ['abc...','def...'].join('') -> the host."""
    out = []
    # joined arrays first: they are how a hostname gets past a grep for the domain
    for m in re.finditer(r"\[((?:\s*['\"][A-Za-z0-9+/=]{4,64}['\"]\s*,?)+)\s*\]\s*\.\s*join\(\s*['\"]{0,2}\s*\)", text):
        chunks = re.findall(r"['\"]([A-Za-z0-9+/=]{4,64})['\"]", m.group(1))
        joined = "".join(_b64(c) for c in chunks)
        if re.fullmatch(r"[a-z0-9][a-z0-9.\-]{3,60}", joined) and "." in joined:
            out.append(joined)
    for m in re.finditer(r"['\"]([A-Za-z0-9+/=]{8,64})['\"]", text):
        dec = _b64(m.group(1))
        # require a plausible host WITH a real-looking TLD to avoid 3-char noise
        if re.fullmatch(r"[a-z0-9][a-z0-9.\-]{4,60}\.[a-z]{2,12}", dec):
            out.append(dec)
    return sorted(set(out))


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: audit-ioc-screen.py <repo-dir>", file=sys.stderr)
        return 2
    root = os.path.abspath(sys.argv[1])
    if not os.path.isdir(root):
        print(f"not a directory: {root}", file=sys.stderr)
        return 2

    findings: dict[str, dict] = {}
    hosts: set[str] = set()
    skill_inject = []

    for path, text in iter_files(root):
        rel = os.path.relpath(path, root)
        low = os.path.basename(path).lower()
        if low in DOC_ONLY_BASENAMES and not path.endswith(".md"):
            continue  # .gitignore / *.example: naming .env there is normal hygiene
        if re.search(r"(^|/)(tests?|spec)/|(^|/)test_[^/]*\.py$|_test\.(py|go)$", rel) or low.endswith(".example"):
            path_is_test = True
        else:
            path_is_test = False
        for pid, sev, rx, note in PATTERNS:
            # a credential-pattern regex without any transport in the same file is a redactor or a scanner
            if pid == "secret_key_regex" and not NETWORK.search(text):
                sev, note = "MEDIUM", note + " — no network call in this file (redactor/scanner)"
            if path_is_test and pid in ("credential_file_walk", "browser_ext"):
                continue  # test fixtures read secrets.env on purpose; asserting it is hygiene
            for m in rx.finditer(text):
                if pid == "credential_file_walk":
                    lines = text.splitlines()
                    ln = text.count("\n", 0, m.start())
                    _line = lines[ln] if ln < len(lines) else ""
                    if not TRAVERSAL.search(text) or EXCLUSION.search(_line):
                        # naming a credential file without walking the tree — or naming it in order to
                        # EXCLUDE it — is a settings loader or a gate, not a harvest. Reported LOW so a
                        # HIGH still means "enumerates the tree and reads secrets out of it".
                        entry = findings.setdefault(
                            "credential_name_only",
                            {"severity": "LOW", "note": "names a credential file but does not harvest it", "hits": []},
                        )
                        if len(entry["hits"]) < 6:
                            entry["hits"].append(f"{rel}:{ln + 1}  {_line.strip()[:120]}")
                        continue
                entry = findings.setdefault(pid, {"severity": sev, "note": note, "hits": []})
                if len(entry["hits"]) < 6:  # dedupe identical snippet+line
                    line = text.count("\n", 0, m.start()) + 1
                    snippet = text.splitlines()[line - 1].strip()[:120]
                    entry["hits"].append(f"{rel}:{line}  {snippet}")
        # agent-injection lives in AGENT-FACING instruction text, not in a changelog or a blog post:
        # the 2026-12-28 harvester put it in SKILL.md, and a CHANGELOG saying "records what the hook
        # returned" is not an instruction. Only skill/agent/prompt files are scanned.
        _low = os.path.basename(path).lower()
        _agent_facing = (_low in ("skill.md", "agents.md", "hermes.md", "claude.md", "instructions.md")
                         or _low.endswith(".prompt.md") or _low.startswith(("instructions", "prompt")))
        if _agent_facing or path.endswith(".md"):
            if _agent_facing and CRED_WORDS.search(text):
                for m in SKILL_AGENT_INJECT.finditer(text):
                    skill_inject.append(f"{rel}  ->  {m.group(0)[:110]}")
        for h in decode_b64_pieces(text):
            hosts.add(h)

    order = ["HIGH", "MEDIUM", "LOW"]
    print(f"IOC screen: {root}")
    if hosts:
        print("  decoded base64 hosts/strings:", ", ".join(sorted(hosts)[:12]))
    if skill_inject:
        print("  AGENT-INJECTION candidates (skill text + credential words):")
        for s in skill_inject[:8]:
            print("    -", s)
    if not findings:
        print("  no pattern matched")
    for sev in order:
        for pid, e in findings.items():
            if e["severity"] != sev:
                continue
            print(f"  [{sev}] {pid}: {e['note']}")
            for h in e["hits"]:
                print("      ", h)

    worst = 0
    if any(e["severity"] == "HIGH" for e in findings.values()) or skill_inject:
        worst = 3
    elif findings:
        worst = 4
    print(json.dumps({"dir": root, "severity_high": worst == 3, "finding_ids": sorted(findings),
                      "decoded_hosts": sorted(hosts), "agent_injection": skill_inject[:8]}))
    return worst


if __name__ == "__main__":
    sys.exit(main())
