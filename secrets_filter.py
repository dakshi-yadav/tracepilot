"""Hide secrets in the clues before they are used anywhere else."""

import re

# Each pair is (what to look for, what to put in its place).
# This catches common shapes only. It can't promise to find every secret.
PATTERNS = [
    # A password inside a web address: https://user:pass@site.com
    (re.compile(r"(\w+://)[^\s/:@]+:[^\s/@]+@"), r"\1[hidden]@"),
    # Authorization: Bearer abc123
    (re.compile(r"\b(bearer|basic)\s+[\w.~+/=-]{8,}", re.IGNORECASE), r"\1 [hidden]"),
    # password=abc, api_key: abc, "token": "abc"
    (
        re.compile(
            r"""\b([\w-]*(?:password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key))"""
            r"""(["']?\s*[=:]\s*)(?:"[^"]*"|'[^']*'|[^\s,;&"']+)""",
            re.IGNORECASE,
        ),
        r"\1\2[hidden]",
    ),
    # Keys that start in a well-known way
    (re.compile(r"\b(?:sk-|tvly-|gh[pousr]_|github_pat_|AKIA)[\w-]{8,}"), "[hidden]"),
    # Email addresses
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[hidden email]"),
]


def hide_secrets(text):
    """Return the text with common secrets replaced."""
    for pattern, replacement in PATTERNS:
        text = pattern.sub(replacement, text)
    return text
