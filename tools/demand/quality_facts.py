"""Recompute narrow quality facts from the live owner and unittest entry point.

A derived fact can fill a missing question. It cannot supply the original reason,
change a review, establish runtime results or grant independent acceptance.
"""
import ast
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re

import yaml


class ReviewLoader(yaml.SafeLoader):
    """Do not let duplicate IDs, questions or answer keys silently replace a gap."""

    def construct_mapping(self, node, deep=False):
        result = super().construct_mapping(node, deep)
        if len(result) != len(node.value):
            raise ValueError("duplicate review key")
        return result


def declarations(root, files):
    for path in sorted(files):
        if not (path.startswith("requirements/") and path.endswith(".yaml")):
            continue
        row = yaml.load((root / path).read_text(encoding="utf-8-sig"), Loader=ReviewLoader)
        if (not isinstance(row, dict) or set(row) != {"id", "what", "how", "expect", "on_failure"}
                or not all(isinstance(row[k], str) and row[k].strip()
                           for k in ("id", "what", "expect", "on_failure"))
                or not isinstance(row["how"], list) or not row["how"]):
            raise ValueError(f"{path}: supply id, what, how (nonempty list), expect and on_failure")
        expected = Path(path).relative_to("requirements").with_suffix("").as_posix().replace("/", ".")
        if row["id"] != expected or expected.split(".")[0] not in ("tests", "gates", "system"):
            raise ValueError(f"{path}: use the requirement ID {expected} under tests, gates or system")
        yield path, row


def claims(row):
    for item in row["how"]:
        if isinstance(item, str) and item.strip() and ":" not in item:
            yield item
            continue
        if (not isinstance(item, dict) or not isinstance(item.get("file"), str)
                or not item["file"].strip() or ":" in item["file"] or set(item) - {"file", "tests", "gate"}
                or "gate" in item and item["gate"] is not True
                or not isinstance(item.get("tests", []), list)
                or not (item.get("tests") or item.get("gate"))):
            raise ValueError(f"{row['id']}: point to a file and its exact tests or gate: {item!r}")
        path = item["file"]
        yield path
        if item.get("gate"):
            yield "gate:" + path
        for selector in item.get("tests", []):
            if not isinstance(selector, str) or not selector.strip():
                raise ValueError(f"{path}: empty test selector")
            yield f"test:{path}::{selector}"


# Re-audit each inference if the question or parser changes. These are the
# question versions used by pairing.pairs and the LF-normalized adapter source.
VERSIONS = {"Q.life.owner": "480a77de18f4a5af", "Q.bound.input": "1b79dad8a88b5702"}
RUNNER = "tools/demand/quality.py"
RUNNER_SHA = "e2b2c14e7ac0d7839934c0f19c944dba6d1df5be76852bde678dd92119ea43df"


def _version(q):
    body = json.dumps(q, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256(body.encode()).hexdigest()[:16]


def _put(rec, qid, value, anchor, **evidence):
    # A reviewer may have left an explicit gap. Never hide or rewrite it.
    if rec.get("gaps") or qid in rec.get("answers", {}):
        return
    rec.setdefault("answers", {})[qid] = {
        "value": value, "verified_by": anchor, "origin": "computed",
        "question_version": VERSIONS[qid], "source_sha256": rec["source"]["sha256"],
        **evidence,
    }


def _owners(root, records):
    files = [p.relative_to(root).as_posix() for p in (root / "requirements").rglob("*.yaml")]
    index = defaultdict(list)
    for path, row in declarations(root, files):
        for name in claims(row):
            index[name].append((path, row))
    for key, rec in records.items():
        source = rec["source"]
        file = source["file"]
        if len(index[key]) != 1 or index[key] != index[file]:
            continue
        path, owner = index[key][0]
        role = rec.get("registry", {}).get("owner")
        contact = (f"registry role {role} and module {owner['id']}" if role
                   else f"module {owner['id']} (no personal contact inferred)")
        if source["symbol"].startswith("jobs.") and file.startswith(".github/workflows/"):
            channel = "the reviewer of the corresponding GitHub Actions job"
        elif source["python_args"] or source.get("command"):
            channel = "the operator inspecting the runner result"
        else:
            channel = "the invoking check's maintainer"
        _put(rec, "Q.life.owner",
             f"Route a failure of {key} to {contact}. The first observer is normally {channel}. "
             f"{owner['on_failure']}",
             f"quote:{path}::{file}", declaration=path, selector=source["symbol"],
             registry_owner=role)


def _methods(path):
    text = path.read_text(encoding="utf-8-sig")
    lines = text.splitlines()
    for cls in ast.parse(text).body:
        if not isinstance(cls, ast.ClassDef) or cls.decorator_list:
            continue
        for method in cls.body:
            if (not isinstance(method, ast.FunctionDef) or method.decorator_list
                    or ast.unparse(method.args) != "self"):
                continue
            body = "\n".join(lines[method.lineno - 1:method.end_lineno])
            yield cls.name + "." + method.name, sha256(body.encode()).hexdigest()


def _inputs(root, records):
    path = root / RUNNER
    if not path.is_file():
        return
    runner = path.read_text(encoding="utf-8-sig")
    fragment = runner[runner.rfind('if __name__ == "__main__":'):]
    if sha256(fragment.encode()).hexdigest() != RUNNER_SHA:
        return
    methods = {}
    for rec in records.values():
        source = rec["source"]
        file, selector = source["file"], source["symbol"]
        if (source["python_args"] != ["-m", "tools.demand.quality", file, selector]
                or source["cwd"] != "." or not re.fullmatch(r"\w+\.test\w*", selector)
                or Path(file).suffix != ".py" or not (root / file).resolve().is_relative_to(root.resolve())):
            continue
        if file not in methods:
            methods[file] = dict(_methods(root / file))
        if methods[file].get(selector) != source["sha256"]:
            continue
        _put(rec, "Q.bound.input",
             f"The unittest adapter requires two positional arguments for this method, file {file} "
             f"and selector {selector}. The file must exist, resolve inside the working directory "
             r"and end in .py. The selector must match \w+\.test\w* with no explicit length limit. "
             "Missing or extra positional arguments and invalid paths or selector syntax trigger "
             "argparse error 2. Valid syntax alone does not guarantee that unittest can load the "
             "target. The method accepts only self.",
             f'quote:{RUNNER}::parser.error("expected a repository Python file and a Class.test_method selector")',
             runner_sha256=RUNNER_SHA, selector=selector)


def attach(root, records, bank):
    """Run only reviewed rules. A changed question stays open until re-evaluated."""
    for qid, rule in (("Q.life.owner", _owners), ("Q.bound.input", _inputs)):
        matches = [q for q in bank if q["id"] == qid]
        if len(matches) == 1 and _version(matches[0]) == VERSIONS[qid]:
            rule(root, records)
