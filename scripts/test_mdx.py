#!/usr/bin/env python3
"""Unit tests for scripts/check-mdx.py."""

from __future__ import annotations

import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parent / "check-mdx.py"
SPEC = importlib.util.spec_from_file_location("check_mdx", MODULE_PATH)
assert SPEC and SPEC.loader
MDX_CHECK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MDX_CHECK)


class MdxGuardTests(unittest.TestCase):
    def test_valid_mdx_and_jsx_pass(self) -> None:
        sample = """---
title: "Sample Model"
description: "File size limit <= 30 MB"
---

<Update label="December 23, 2026" tags={["Video"]} rss={{ title: "Kling 4.5" }}>
  <a id="kling-4-5"></a>
  <Panel>
    Use `ascii/52000 + non_ascii/22000 <= 1` and `<=30 MB`.<br />
    <>Fragment text</>
  </Panel>
</Update>
"""
        self.assertEqual(MDX_CHECK.inspect_mdx_content("en/sample.mdx", sample), [])

    def test_blocks_bare_lte_variants(self) -> None:
        cases = [
            "| `image_with_roles` | array | no | Up to 2 frame entries (`first_frame` required when present, `last_frame` optional; `.jpg`/`.jpeg`/`.png`, <=30 MB) |",
            "Maximum file size <= 30 MB.",
            "Enforce limit <=1 per call.",
        ]
        for line in cases:
            hits = MDX_CHECK.inspect_mdx_content("en/test.mdx", line)
            self.assertEqual(len(hits), 1, f"expected 1 finding for {line!r}, got {hits}")
            self.assertIn("bare '<=", hits[0])

    def test_blocks_other_invalid_bare_lt_sequences(self) -> None:
        cases = [
            ("Must be <30 MB.", "<30 MB."),
            ("Latency <100ms in warm region.", "<100ms"),
            ("<!-- html comment -->", "<!-- htm"),
            ("Arrow <- points left", "<- point"),
            ("Invalid closing </=bad tag", "</=bad t"),
            (r"Even backslashes \\<=30 MB", "<=30 MB"),
        ]
        for line, expected_fragment in cases:
            hits = MDX_CHECK.inspect_mdx_content("en/test.mdx", line)
            self.assertEqual(len(hits), 1, f"expected 1 finding for {line!r}, got {hits}")
            self.assertIn(expected_fragment, hits[0])

    def test_allows_code_spans_unmatched_double_backticks_fences_escapes_and_whitespace(self) -> None:
        sample = """---
description: "limit <= 30 MB"
---

Single inline code: `ascii/52000 + non_ascii/22000 <= 1` and `<=30 MB`.
Multi-backtick inline code: ``use `x` <= 1``.
Replace `` with value. Remove `<>` and `<=30`.
Odd escape: \\<=30 MB and spacing: a < b.

```bash
curl -sS https://api.omnimux.ai/v1/videos # size <=30 MB
```

  ~~~markdown
  indented fence <=30 MB and <!-- comment -->
  ~~~
"""
        self.assertEqual(MDX_CHECK.inspect_mdx_content("en/safe.mdx", sample), [])

    def test_staged_mode_checks_index_and_ignores_untracked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            subprocess.run(["git", "init"], cwd=repo, check=True, stdout=subprocess.DEVNULL)

            untracked = repo / "untracked.mdx"
            untracked.write_text("Limit <=30 MB.\n", encoding="utf-8")
            self.assertEqual(MDX_CHECK.scan_repo(repo, staged=True), [])

            target = repo / "guide.mdx"
            target.write_text("Limit <=30 MB.\n", encoding="utf-8")
            subprocess.run(["git", "add", "guide.mdx"], cwd=repo, check=True)
            findings = MDX_CHECK.scan_repo(repo, staged=True)
            self.assertEqual(len(findings), 1)
            self.assertIn("guide.mdx:1:", findings[0])

            target.write_text("Limit up to 30 MB.\n", encoding="utf-8")
            subprocess.run(["git", "add", "guide.mdx"], cwd=repo, check=True)
            self.assertEqual(MDX_CHECK.scan_repo(repo, staged=True), [])


if __name__ == "__main__":
    unittest.main()
