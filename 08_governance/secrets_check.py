"""Stage 08, part 3: find secrets before they reach Git. Fill the TODOs in order.

Check:  pytest 08_governance -x
Run:    python 08_governance/secrets_check.py     (from the repo root; exit code 1 if it finds something)

A secret in Git is there for good: anyone who ever cloned the repo has it, and deleting the file later does
not remove it from history. The only real fix is to change the secret. So catch it before the commit.
Real tools do this with hundreds of rules (gitleaks, detect-secrets); this is the idea in a few lines.
"""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]

# Rule name -> regular expression. The three rules:
#   "aws_access_key"      an AWS key id: the letters AKIA followed by 16 capitals or digits
#   "private_key"         the line that starts a private key: five dashes, BEGIN, an optional "RSA " or "EC ",
#                         then PRIVATE KEY, five dashes
#   "password_assignment" the word password, passwd, secret or token (any case), then = or :, then a quoted
#                         value of at least 6 characters, written like NAME = "value", NAME: "value"
PATTERNS: dict[str, str] = {
    "aws_access_key": r"AKIA[0-9A-Z]{16}",
    "private_key": r"-----BEGIN (RSA |EC )?PRIVATE KEY-----",
    "password_assignment": r"(?i)(password|passwd|secret|token)\s*[=:]\s*[\"'][^\"']{6,}[\"']",
}


def scan(text: str, patterns: dict[str, str] | None = None) -> list[str]:
    """The names of the rules that match somewhere in `text`, in the order of the dict.

    Use re.search(pattern, text). A rule is reported once, however many times it matches.
    `patterns` defaults to PATTERNS.
    """
    patterns = PATTERNS if patterns is None else patterns
    return [name for name, pattern in patterns.items() if re.search(pattern, text)]


# Given: scan every file Git knows about (tracked, or new and not ignored). Returns {file: [rule names]}.
def scan_repo(root: Path = ROOT) -> dict[str, list[str]]:
    files = subprocess.run(
        ["git", "-C", str(root), "ls-files", "--cached", "--others", "--exclude-standard"],
        capture_output=True, text=True, check=True,
    ).stdout.splitlines()
    found = {}
    for name in files:
        path = root / name
        if not path.is_file():
            continue
        try:
            hits = scan(path.read_text())
        except UnicodeDecodeError:  # a binary file
            continue
        if hits:
            found[name] = hits
    return found


def main() -> None:
    found = scan_repo()
    for name, rules in found.items():
        print(f"{name}: {', '.join(rules)}")
    print("secrets found" if found else "no secrets found")
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
