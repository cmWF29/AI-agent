"""Inventory Han characters in present UTF-8 Git sources, without exporting text.

Run from the checkout root. Paths are repository-relative. A category suggests
who should review a file, never whether a particular string is safe to change.
"""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import subprocess


# Keep the range consistent with the initial migration inventory. Han characters
# are shared by several languages and do not establish the language of a string.
HAN = re.compile(r"[\u4e00-\u9fff]")


def category(path):
    if "/data/projects/" in path or "/data/tickets/" in path:
        return "project-data"
    if "deploy" in path or path.startswith(".github/"):
        return "deployment-and-ci"
    if "question-bank" in path or path.endswith("/design-questions.yaml"):
        return "question-banks"
    if "metrics" in path or "baseline" in path or path.startswith((
            "docs/reports/", "docs/acceptance/", "docs/demand-mutants/",
            "tools/inspection/reviews/")) or path.endswith((
                "demand-counts.md", "ui-inventory.json", "governance-review.json")):
        return "metrics-evidence-and-baselines"
    if "/demands/" in path or path.startswith("requirements/") or (
            "demand" in path and path.endswith((".yaml", ".yml"))):
        return "requirements-and-demand-data"
    if (path.startswith(("ai_new/modules/agent_test/", "scripts/eval/"))
            or Path(path).name.startswith("test_")):
        return "tests-and-fixtures"
    if path.startswith("tools/"):
        return "tooling"
    if "/data/console/" in path:
        return "console"
    if "/data/" in path:
        return "runtime-config-prompts-and-messages"
    if path.startswith("docs/") or path.endswith(".md"):
        return "documentation"
    return "source"


def inventory(root):
    root = root.resolve()
    paths = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=root,
    ).decode("utf-8").split("\0")
    files = []
    categories = defaultdict(list)
    skipped = defaultdict(list)
    scanned = 0
    for path in sorted(set(paths) - {""}):
        file = root / path
        if file.is_symlink() or not file.resolve().is_relative_to(root):
            skipped["link"].append(path)
            continue
        if not file.is_file():
            skipped["absent-or-not-file"].append(path)
            continue
        data = file.read_bytes()
        try:
            content = data.decode("utf-8")
        except UnicodeDecodeError:
            skipped["non-utf8"].append(path)
            continue
        scanned += 1
        count = len(HAN.findall(content))
        if count:
            files.append([path, count, hashlib.sha256(data).hexdigest()])
            categories[category(path)].append(path)
    return dict(scanned=scanned, files=files, categories=categories, skipped=skipped)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Save JSON to a local report path")
    args = parser.parse_args()
    report = json.dumps(inventory(Path(__file__).resolve().parents[2]), indent=2)
    if args.output:
        args.output.write_text(report + "\n", encoding="utf-8")
    else:
        print(report)


if __name__ == "__main__":
    main()
