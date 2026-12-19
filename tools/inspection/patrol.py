"""Issue and reconcile file reviews for tracked paths."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from tempfile import mkdtemp

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = HERE / "runs"


def inventory(paths):
    files = subprocess.check_output(["git", "--literal-pathspecs", "ls-files", "-z", "--", *paths], cwd=ROOT)
    items = {}
    for name in sorted(set(files.decode().split("\0")) - {""}):
        source = ROOT / name
        if source.is_symlink() or not source.resolve().is_relative_to(ROOT):
            raise ValueError(name)
        items[name] = hashlib.sha256(source.read_bytes()).hexdigest()
    return items


def issue(paths):
    items = inventory(paths)
    if not items:
        raise SystemExit("No tracked files in scope.")
    RUNS.mkdir(exist_ok=True)
    run = Path(mkdtemp(dir=RUNS))
    (run / "inventory.json").write_text(json.dumps(dict(paths=paths, items=items), indent=2), encoding="utf8")
    for offset in range(0, len(items), 20):
        batch = list(items)[offset:offset + 20]
        task = run / f"{offset:05}.md"
        text = ("# File review\n\nReview the following files without editing them or delegating. "
                "Identify the consumer, purpose, duplication and risk of removal. Cite exact labels. "
                f"Write {task.with_suffix('.jsonl').relative_to(ROOT).as_posix()} with one JSON object "
                "per file. Use nonempty string fields path, observation, judgment, owner_decision. "
                "Use pending for decisions that require the owner.\n\n")
        task.write_text(text + "".join(f"- {name}\n" for name in batch), encoding="utf8")
        print(task.relative_to(ROOT).as_posix())


def collect(name):
    run = Path(name).resolve()
    if run.parent != RUNS:
        raise ValueError("Select a generated run directory.")
    data = json.loads((run / "inventory.json").read_text(encoding="utf8"))
    if data["items"] != inventory(data["paths"]):
        raise SystemExit("Scope changed. Issue a new review.")
    replies = {}
    for offset in range(0, len(data["items"]), 20):
        expected = set(list(data["items"])[offset:offset + 20])
        for line in (run / f"{offset:05}.jsonl").read_text(encoding="utf8").splitlines():
            row = json.loads(line)
            for field in ("path", "observation", "judgment", "owner_decision"):
                if not isinstance(row.get(field), str) or not row[field].strip():
                    raise ValueError(field)
            expected.remove(row["path"])
            replies[row["path"]] = row
        if expected:
            raise ValueError(sorted(expected))
    print(json.dumps(replies, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    modes = parser.add_subparsers(required=True)
    modes.add_parser("issue").add_argument("paths", nargs="+")
    modes.add_parser("collect").add_argument("run")
    options = parser.parse_args()
    issue(options.paths) if hasattr(options, "paths") else collect(options.run)
