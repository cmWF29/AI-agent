"""Compare declared responsibilities with live repository sources, without running them."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import subprocess

import yaml

if __package__:
    from . import patrol
else:
    import patrol

import hierarchy
import quality
from pairing import sha

declarations = quality.facts.declarations
claims = quality.facts.claims


def sources(root):
    proc = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                          cwd=root, capture_output=True)
    if proc.returncode:
        raise ValueError("Run ownership patrol in a Git checkout: " + proc.stderr.decode(errors="replace"))
    return {p for p in proc.stdout.decode().split("\0") if p and (root / p).is_file()}


def differences(live, owners):
    for key in sorted(live | owners.keys()):
        matches = owners.get(key, [])
        if key not in live or len(matches) != 1:
            issue = "stale" if key not in live else "duplicate" if matches else "unowned"
            yield {"id": key, "evidence": {"problem": issue, "declarations": matches,
                                         "source": key.split("::")[0].split(":")[-1]}}


def inventory(root):
    files = sources(root)
    tree, paths = hierarchy.load(root / Path(quality.DEMANDS).parent)
    index = root / "requirements/product"
    records, errors = quality.discover(root)
    live = files | set(records)
    owners = defaultdict(list)
    descriptions = {}
    for path, row in declarations(root, files):
        did = row["id"]
        if did in descriptions or did in live:
            raise ValueError(f"{path}: duplicate requirement id {did}")
        descriptions[did] = dict(row, declaration=path)
        owners[path].append(did)
        for key in claims(row):
            owners[key].append(did)
    for key, path in paths.items():
        did = "product:" + key
        rel = path.relative_to(root).as_posix()
        live.add(did)
        owners[rel].append(did)
        owners[did].append(did)
        descriptions[did] = dict(tree["nodes"][key], declaration=rel)
    targets = list(differences(live, owners))
    for page in hierarchy.sync(tree, paths, index, False):
        rel = page.relative_to(root).as_posix()
        targets.append(dict(id="index:" + rel, evidence=dict(source=rel, problem="stale product navigation",
                            repair="Check parent_id and run python -B tools/demand/hierarchy.py --write")))
    for error in sorted(set(errors)):
        targets.append(dict(id="discovery:" + sha(error), evidence=dict(problem=error)))
    counts = Counter(key.partition(":")[0] for key in records)
    coverage = dict(files=len(files), product=len(paths), tests=counts["test"], gates=counts["gate"],
                    declarations=len(descriptions) - len(paths), population=sha(sorted(live)),
                    bindings=sha(sorted(owners.items())))
    return dict(scope="Every Git source present, including new non-ignored files, product declarations, "
                      "test selectors and gate entries. Review each discrepancy. Registration grants no acceptance.",
                coverage=coverage, gaps=errors, targets=targets), owners, descriptions, records


def collect(root):
    data, *_ = inventory(root)
    print("Requirement coverage", json.dumps(data["coverage"]))
    for target in data["targets"][:10]:
        print(target["id"], target["evidence"])
    return data


def instances(report):
    yield from report["candidates"]
    for row in report["runtime_iterations"]:
        yield dict(row, id=f"iteration:{row['parent']}::{sha(row)}", family="runtime-iteration")


def show(root, key):
    data, owners, descriptions, records = inventory(root)
    key = key.replace("\\", "/")
    observation = None
    if key.startswith(("candidate:", "iteration:")):
        import dynamic
        report = dynamic.scan(root)
        observation = next((r for r in instances(report) if r["id"] == key), None)
        if observation is None or observation["parent"] not in records:
            print("Missing instance or parent. Refresh --scan dynamic and inspect the replacement.")
            return 1
        key = observation["parent"]
        observation = dict(observation, mode="static", sha256=report["files"][observation["file"]])
    if key not in owners and key not in descriptions and "product:" + key in descriptions:
        key = "product:" + key
    matches = owners.get(key, [key] if key in descriptions else [])
    issues = [r for r in data["targets"] if r["id"] == key]
    if len(matches) != 1 or issues:
        print(f"Resolve ownership of {key} before editing. Run --scan ownership.", issues)
        return 1
    row = descriptions[matches[0]]
    result = {k: v for k, v in row.items() if k != "how"}
    result["target"] = key
    if observation:
        result["instance"] = observation
    if key in records:
        rec = records[key]
        result["how"] = rec["source"]
        result["observed_predicate"] = rec["expect"]["promise"]
        if "registry" in rec:
            result["registry"] = rec["registry"]
        result["review"] = ["python", "-B", "scripts/gate_demand_qa.py", "--quality", "--explain", key]
    elif matches[0].startswith("product:"):
        source = yaml.safe_load((root / row["declaration"]).read_bytes())
        what, how = source.get("what") or {}, source.get("how") or {}
        if isinstance(what, dict) and isinstance(how, dict):
            result["what"] = what.get("promise") or what.get("claim") or row["title"]
            result["how"] = how.get("do") or source.get("do") or row["declaration"]
            result["expect"] = how.get("expect") or source.get("expect") or what.get("observable", [])
            result["on_failure"] = what.get("errors") or "Review the source declaration and its failure answers."
        checks = yaml.safe_load((root / quality.CHECKS).read_bytes())["checks"]
        result["manifest_checks"] = [c["id"] for c in checks if c.get("covers_all") or any(
            row["id"] in (claim.get("demands") or []) for claim in [c, *(c.get("cases") or [])])]
    elif key in descriptions and "how" in row:
        result["how"] = row["how"]
    else:
        result["how"] = key
        result["checks"] = [k for k, r in records.items() if r["source"]["file"] == key]
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0
