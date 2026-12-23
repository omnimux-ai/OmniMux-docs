#!/usr/bin/env python3
"""MDX prose syntax guard for OmniMux-docs.

Detects unescaped '<' sequences in MDX prose (outside YAML frontmatter, fenced
code blocks, and inline code spans) that break Mintlify/MDX JSX parsing, such
as bare '<=30 MB', '<100ms', '<!-- comments -->', or invalid closing tags.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

FENCE_OPEN_RE = re.compile(r"^\s*(`{3,}|~{3,})")
TAG_NAME_START_RE = re.compile(r"[A-Za-z_$]")


def _git(root: Path, args: list[str]) -> str:
    proc = subprocess.run(
        ["git", "--no-optional-locks", *args],
        cwd=str(root),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=True,
    )
    return proc.stdout


def strip_inline_code(line: str) -> str:
    """Strip single-line CommonMark 6.1 backtick code spans into spaces.

    An unmatched backtick run is emitted verbatim so literal empty double
    backticks never pair with a later code span on the same line.
    """
    out: list[str] = []
    i = 0
    n = len(line)
    while i < n:
        if line[i] != "`":
            out.append(line[i])
            i += 1
            continue
        j = i
        while j < n and line[j] == "`":
            j += 1
        ticks = j - i
        search_pos = j
        found = -1
        needle = "`" * ticks
        while True:
            idx = line.find(needle, search_pos)
            if idx == -1:
                break
            after = idx + ticks
            if (idx == 0 or line[idx - 1] != "`") and (after == n or line[after] != "`"):
                found = idx
                break
            search_pos = idx + 1
        if found != -1:
            end = found + ticks
            out.append(" " * (end - i))
            i = end
        else:
            out.append(line[i:j])
            i = j
    return "".join(out)


def inspect_mdx_content(rel_path: str, text: str) -> list[str]:
    """Return human-readable MDX JSX parse-hazard findings for one file."""
    findings: list[str] = []
    in_frontmatter = False
    fence_char: str | None = None
    fence_len = 0

    for lineno, line in enumerate(text.splitlines(), start=1):
        if lineno == 1 and line.strip() == "---":
            in_frontmatter = True
            continue
        if in_frontmatter:
            if line.strip() == "---":
                in_frontmatter = False
            continue

        m_fence = FENCE_OPEN_RE.match(line)
        if m_fence:
            ch = m_fence.group(1)[0]
            ln = len(m_fence.group(1))
            if fence_char is None:
                fence_char = ch
                fence_len = ln
                continue
            if ch == fence_char and ln >= fence_len and re.match(
                rf"^\s*{re.escape(ch)}{{{fence_len},}}\s*$", line
            ):
                fence_char = None
                fence_len = 0
                continue
        if fence_char is not None:
            continue

        cleaned = strip_inline_code(line)
        for match in re.finditer(r"<", cleaned):
            pos = match.start()
            bs = 0
            k = pos - 1
            while k >= 0 and cleaned[k] == "\\":
                bs += 1
                k -= 1
            if bs % 2 == 1:
                continue

            nxt = cleaned[pos + 1] if pos + 1 < len(cleaned) else ""
            if nxt == "" or nxt.isspace() or nxt == ">":
                continue
            if nxt == "/":
                after_slash = cleaned[pos + 2] if pos + 2 < len(cleaned) else ""
                if after_slash == ">" or TAG_NAME_START_RE.match(after_slash):
                    continue
                snippet = cleaned[pos : pos + 8].strip()
                findings.append(
                    f"{rel_path}:{lineno}: bare '{snippet}' in MDX prose breaks Mintlify/MDX parsing; "
                    "wrap in backticks, escape as '\\<', or rephrase in prose"
                )
                continue
            if TAG_NAME_START_RE.match(nxt):
                continue

            snippet = cleaned[pos : pos + 8].strip()
            findings.append(
                f"{rel_path}:{lineno}: bare '{snippet}' in MDX prose breaks Mintlify/MDX parsing; "
                "wrap in backticks, escape as '\\<', or rephrase in prose"
            )

    return findings


def scan_repo(root: Path, *, staged: bool = False) -> list[str]:
    if staged:
        names_raw = _git(
            root,
            ["diff", "--cached", "--diff-filter=ACMR", "--name-only", "-z", "--", "*.mdx"],
        )
    else:
        names_raw = _git(root, ["ls-files", "-z", "--", "*.mdx"])
    files = [f for f in names_raw.split("\0") if f]

    findings: list[str] = []
    for rel_path in files:
        if staged:
            proc = subprocess.run(
                ["git", "--no-optional-locks", "cat-file", "blob", f":{rel_path}"],
                cwd=str(root),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            if proc.returncode != 0:
                continue
            raw = proc.stdout
        else:
            full = root / rel_path
            if not full.is_file() or full.is_symlink():
                continue
            raw = full.read_bytes()

        text = raw.decode("utf-8", errors="replace")
        findings.extend(inspect_mdx_content(rel_path, text))

    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check MDX prose for bare '<' / '<=' parse hazards.")
    parser.add_argument("--staged", action="store_true", help="Scan staged MDX entries in the Git index")
    parser.add_argument("--root", default=None, help="Repository root directory")
    parser.add_argument("paths", nargs="*", help="Optional explicit MDX file paths to inspect")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve() if args.root else Path(__file__).resolve().parents[1]
    if args.paths:
        findings: list[str] = []
        for raw_path in args.paths:
            p = Path(raw_path)
            if not p.is_absolute():
                p = (Path.cwd() / p).resolve()
            try:
                rel = p.relative_to(root).as_posix()
            except ValueError:
                rel = raw_path
            text = p.read_text(encoding="utf-8", errors="replace")
            findings.extend(inspect_mdx_content(rel, text))
        mode = "paths"
    else:
        findings = scan_repo(root, staged=args.staged)
        mode = "staged" if args.staged else "tracked"

    if findings:
        print("check-mdx: FAIL", file=sys.stderr)
        for item in findings:
            print(f"  - {item}", file=sys.stderr)
        return 1

    print(f"check-mdx: OK ({mode})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
