"""Fails the build if anything personal slips into the public repo."""
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FORBIDDEN = [
    r"/Users/[a-z]",          # absolute home paths
    r"C:\\\\Users\\\\[A-Za-z]",
    r"\bAmerica/New_York\b",
    r"\bjaynerger\b",
    r"\bFordham\b",
    r"agentic-research-assistant",
    r"spaceage",
    r"\bnotion\.com/p/[0-9a-f]{20,}",
]
# The author credit is allowed here and nowhere else.
CREDIT = [r"\bJay Nerger\b", r"\bTK7\b"]
CREDIT_FILES = {"LICENSE", "README.md", "CHANGELOG.md"}
LINK_OK = re.compile(r"github\.com/TK7/midgard-memory")


def files():
    for p in REPO.rglob("*"):
        if p.is_file() and ".git" not in p.parts and "__pycache__" not in p.parts and p.name != "test_sanitized.py":
            yield p


def test_no_personal_values():
    problems = []
    for p in files():
        text = p.read_text(encoding="utf-8", errors="ignore")
        for pat in FORBIDDEN:
            if re.search(pat, text):
                problems.append(f"{p.relative_to(REPO)}: {pat}")
        if p.name not in CREDIT_FILES:
            stripped = LINK_OK.sub("", text)
            for pat in CREDIT:
                if re.search(pat, stripped):
                    problems.append(f"{p.relative_to(REPO)}: {pat}")
            if re.search(r"\bJay\b", stripped):
                problems.append(f"{p.relative_to(REPO)}: Jay")
    assert problems == []


def test_template_vault_is_empty_of_memory():
    vault = REPO / "vault"
    assert not list((vault / "Daily").glob("*/*.md"))
    assert not list((vault / "Reviews").glob("*.md"))
    assert not [p for p in (vault / "Projects").iterdir() if p.is_dir()]
    reg = (vault / "Projects" / "_registry.md").read_text()
    assert not re.search(r"^\|\s*[a-z0-9.-]+/[^|]+\|", reg.split("| --- | --- |")[1], re.M)
