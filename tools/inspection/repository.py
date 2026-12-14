"""Inventory the workspace per path without following links. Keep reviews local."""

from collections import defaultdict
from hashlib import sha256
import csv
import json
import os
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
ROOT = REPO.parent
RUNS = HERE / "runs/repository"
HAN = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")
EXTERNAL = {"crewai", "tools", "certs", "hive-ai-data", "hive-ai-logs", "node-work"}
TEXT = {
    ".py",
    ".js",
    ".html",
    ".css",
    ".json",
    ".yaml",
    ".yml",
    ".tsv",
    ".txt",
    ".md",
    ".toml",
    ".sh",
    ".ps1",
    ".ini",
    ".service",
    ".jsonl",
    ".csv",
    ".bat",
    ".cfg",
    ".rst",
    ".svg",
    ".lock",
}


def git(*args):
    return set(
        subprocess.check_output(["git", "-C", REPO, "ls-files", "-z", *args]).decode().split("\0")[:-1]
    )


def entries(folder):
    with os.scandir(folder) as scan:
        for e in sorted(scan, key=lambda item: item.name):
            info = e.stat(follow_symlinks=False)
            special = e.is_symlink() or bool(getattr(info, "st_file_attributes", 0) & 1024)
            if e.is_dir(follow_symlinks=False) and not special:
                yield from entries(Path(e.path))
            else:
                yield Path(e.path), info.st_size, special


def inspect():
    tracked = git()
    untracked = git("--others", "--exclude-standard")
    rows, hashes, bodies = [], defaultdict(list), defaultdict(list)
    for path, size, linked in entries(ROOT):
        parts = path.relative_to(ROOT).parts
        name = "/".join(parts)
        local = parts[0] == REPO.name
        rel = "/".join(parts[1:]) if local else ""
        vcs = ".git" in parts
        if local and rel.startswith("tools/inspection/runs/repository/"):
            continue
        group = "repository" if local and not vcs else "workspace"
        state = (
            "git-admin"
            if vcs
            else "outside"
            if not local
            else "tracked"
            if rel in tracked
            else "untracked"
            if rel in untracked
            else "ignored"
        )
        mode = "metadata"
        digest = body = han = ""
        sensitive = (
            parts[0] in EXTERNAL
            or vcs
            or linked
            or re.search(
                r"(^|/)(\.env[^/]*|config\.yaml|secret(?!ary)[^/]*|credentials?[^/]*)$|\.(pem|crt|key|log)$",
                name,
                re.I,
            )
            or state == "ignored"
            and "/data/" in name
        )
        if linked:
            mode = "link"
        elif not sensitive and size < 32_000_000:
            data = path.read_bytes()
            mode = "hash"
            digest = sha256(data).hexdigest()
            if path.suffix.lower() in TEXT or path.name in {".gitignore", ".gitattributes", ".gitkeep"}:
                try:
                    text = data.decode("utf-8-sig")
                except UnicodeDecodeError:
                    mode = "non-utf8"
                else:
                    mode = "text"
                    han = len(HAN.findall(text))
                    if path.suffix == ".py":
                        body = sha256(text.replace("\r\n", "\n").strip().encode()).hexdigest()
        row = dict(
            id=sha256(name.encode()).hexdigest()[:20],
            path=name,
            bytes=size,
            git=state,
            group=group,
            scan=mode,
            han=han,
            sha256=digest,
            body=body,
        )
        if digest and size:
            hashes[digest].append(row)
        if body and size:
            bodies[body].append(row)
        rows.append(row)
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Path ID collision")
    for row in rows:
        for key, index, dst in [("sha256", hashes, "same_bytes"), ("body", bodies, "same_python_body")]:
            match = index.get(row[key], [])
            row[dst] = len(match) - 1 if match else 0
            if len(match) > 1:
                other = match[0] if match[0] != row else match[1]
                row[dst + "_example"] = other["path"]
    return rows


RUBRIC = """# File necessity review / {group}

Snapshot {snapshot}. Work only on the {count} rows in your part of the single workspace patrol.
Read {base}/files.jsonl as data. Use English for all artifacts. Reply to the coordinator in Chinese.
All paths are relative to E:/AI. Never execute inspected files, alter source, move, remove or publish
anything. Do not follow links or read sensitive contents, logs, credentials, runtime payloads or Git internals.
Use path and metadata only for protected files and dependencies. Keep this assignment local. Do not delegate.
Review each path. Use a temporary in-memory program for the full population. Directly trace disputed cases
to actual consumers or evidence of divergence. Keep route discovery, runtime loading and conventions in mind.
For each file identify its owner or lifecycle, purpose, evidence for retention and effect of removal. A lack of
static references cannot prove dead code. Distinguish a path duplicate from a byte match and a normalized
Python match. Distinguish generated data, archival evidence, distribution dependencies and active inputs.
For policies and philosophy, identify competing statements and a single canonical destination with Markdown
links. Flag uncertain cases for review. Treat everything under a separate dependency checkout, .git and live
state as protected. Do not propose editing third-party or historical originals as translations.

Write only {base}/replies.jsonl and {base}/review.md. Use one JSON object per ID with id, role, action
(keep, protect, archive-candidate, consolidate, regenerate, review), evidence, consequence and method
(rule or direct). Use specific evidence and consequences for the file, including relative paths, stems or matching
source files. All fields must be nonempty strings. In review.md summarize the decision rules, direct readings,
important exceptions and unresolved scope. Report the limits of automation. Never infer permission to delete.
"""


def issue():
    rows = inspect()
    blob = json.dumps(rows, ensure_ascii=True, sort_keys=True)
    snapshot = sha256((RUBRIC + blob).encode()).hexdigest()[:16]
    base = RUNS / snapshot
    for group in ("repository", "workspace"):
        items = [r for r in rows if r["group"] == group]
        folder = base / group
        folder.mkdir(parents=True, exist_ok=True)
        bundle = "".join(json.dumps(r, ensure_ascii=True) + "\n" for r in items)
        order = RUBRIC.format(
            base=folder.relative_to(REPO).as_posix(), snapshot=snapshot, group=group, count=len(items)
        )
        for file, content in [("files.jsonl", bundle), ("inspect.md", order)]:
            dest = folder / file
            if dest.exists() and dest.read_text(encoding="utf8") != content:
                raise ValueError(f"Changed input {dest}")
            dest.write_text(content, encoding="utf8", newline="\n")
        print(group, len(items), folder.relative_to(REPO).as_posix() + "/inspect.md")


def verify(snapshot):
    if not re.fullmatch("[0-9a-f]{16}", snapshot):
        raise ValueError("Expected a snapshot ID")
    base = RUNS / snapshot
    records = []
    for group in ("repository", "workspace"):
        folder = base / group
        records.extend(
            json.loads(l) for l in (folder / "files.jsonl").read_text(encoding="utf8").splitlines()
        )
    records.sort(key=lambda row: row["path"].split("/"))
    if (
        sha256((RUBRIC + json.dumps(records, ensure_ascii=True, sort_keys=True)).encode()).hexdigest()[
            :16
        ]
        != snapshot
    ):
        raise ValueError("Inventory mismatch")
    by_id = {r["id"]: r for r in records}
    for group in ("repository", "workspace"):
        folder = base / group
        for line in (folder / "replies.jsonl").read_text(encoding="utf-8-sig").splitlines():
            item = json.loads(line)
            if item["id"] not in by_id:
                raise ValueError(f"Unknown or repeated ID {item['id']} in {group}")
            row = by_id.pop(item["id"])
            if (
                row["group"] != group
                or item["method"] not in ("direct", "rule")
                or item["action"]
                not in ("keep", "protect", "archive-candidate", "consolidate", "regenerate", "review")
            ):
                raise ValueError(item["id"])
            for k in ("method", "role", "action", "evidence", "consequence"):
                if not isinstance(item[k], str) or not item[k].strip():
                    raise ValueError((item["id"], k))
                row[k] = item[k]
    if by_id:
        raise ValueError(f"{len(by_id)} replies missing")
    fresh = {r["path"]: r for r in inspect()}
    for row in records:
        curr = fresh.pop(row["path"], None)
        row["current_han"] = curr["han"] if curr else ""
        row["current_sha256"] = curr["sha256"] if curr else ""
        if not curr:
            row["recheck"] = "missing"
        elif row["bytes"] != curr["bytes"]:
            row["recheck"] = "changed"
        elif row["sha256"] and curr["sha256"]:
            row["recheck"] = "same" if row["sha256"] == curr["sha256"] else "changed"
        elif row["scan"] != curr["scan"]:
            row["recheck"] = "scan mode changed"
        else:
            row["recheck"] = "metadata only"
    with (base / "review.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "path",
                "action",
                "role",
                "evidence",
                "consequence",
                "method",
                "git",
                "bytes",
                "scan",
                "han",
                "same_bytes",
                "same_bytes_example",
                "same_python_body",
                "same_python_body_example",
                "sha256",
                "recheck",
                "current_han",
                "current_sha256",
                "id",
            ],
            extrasaction="ignore",
        )
        writer.writeheader()
        for row in records:
            writer.writerow(
                {
                    k: ("'" + v if isinstance(v, str) and v.startswith(("=", "@", "-", "+")) else v)
                    for k, v in row.items()
                }
            )
    (base / "additions.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in fresh.values()), encoding="utf8"
    )
    print(len(records), "unique replies", len(fresh), "new paths since capture")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        issue()
    elif len(sys.argv) == 3 and sys.argv[1] == "--verify":
        verify(sys.argv[2])
    else:
        sys.exit("Use repository.py [--verify SNAPSHOT]")
