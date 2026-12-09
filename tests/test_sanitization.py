"""
tests/test_sanitization.py — Automated security & leak-guard checks.

Verifies that no hardcoded passwords/secrets, personal email addresses,
hardcoded Windows drive/profile paths, or PNG text metadata chunks exist
anywhere in the repository.
"""
import os
import re
import struct
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

_FORBIDDEN_PATTERNS = [
    ("hardcoded_drive_path", re.compile(r"(?<![A-Za-z])[A-Z]:\\\\")),
    ("user_profile_path", re.compile(r"C:\\Users\\[A-Za-z0-9._-]+", re.IGNORECASE)),
    ("personal_email", re.compile(r"[a-zA-Z0-9._%+-]+@(?!users\.noreply\.github\.com)[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")),
    ("hardcoded_pw_check", re.compile(r"\bpw\s*==\s*['\"][^'\"]+['\"]")),
    ("hardcoded_secret", re.compile(r"(?i)\b(?:api_key|secret_key|access_token)\s*=\s*['\"][^'\"]{8,}['\"]")),
]

_SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".ruff_cache", "build", "dist", "demo_data"}


class TestSanitization(unittest.TestCase):
    def test_no_sensitive_patterns_in_repo(self):
        violations = []
        for dirpath, dirnames, filenames in os.walk(REPO_ROOT):
            dirnames[:] = [d for d in dirnames if d not in _SKIP_DIRS]
            for fn in sorted(filenames):
                fp = Path(dirpath) / fn
                rel = fp.relative_to(REPO_ROOT)
                if fp.suffix.lower() in {".png", ".jpg", ".ico", ".pyc", ".xlsx", ".xls", ".pdf"}:
                    continue
                if rel.as_posix() == "tests/test_sanitization.py":
                    continue
                text = fp.read_text(encoding="utf-8", errors="replace")
                for line_no, line in enumerate(text.splitlines(), start=1):
                    for label, pat in _FORBIDDEN_PATTERNS:
                        if pat.search(line):
                            violations.append(f"{rel}:{line_no} [{label}]: {line.strip()[:120]}")
        self.assertEqual(violations, [], "Sensitive pattern detected:\n" + "\n".join(violations))

    def test_png_icons_have_no_text_metadata(self):
        icons_dir = REPO_ROOT / "assets" / "icons"
        self.assertTrue(icons_dir.exists())
        meta_hits = []
        for fp in sorted(icons_dir.glob("*.png")):
            data = fp.read_bytes()
            pos = 8
            while pos < len(data):
                length = struct.unpack(">I", data[pos : pos + 4])[0]
                ctype = data[pos + 4 : pos + 8].decode("latin1")
                if ctype in ("tEXt", "iTXt", "zTXt", "eXIf"):
                    meta_hits.append(f"{fp.name}:{ctype}")
                pos += 12 + length
        self.assertEqual(meta_hits, [], f"PNG metadata chunks found: {meta_hits}")


if __name__ == "__main__":
    unittest.main()
