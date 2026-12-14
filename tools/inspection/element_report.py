"""Build a portable visual index for one verified offline inspection."""
from base64 import b64encode
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys


def rows(path):
    with path.open(encoding="utf-8-sig") as f:
        return [json.loads(line) for line in f]


def encode(data):
    return b64encode(data).decode("ascii")


def pack(data):
    return encode(gzip.compress(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode(), mtime=0))


def build(folder):
    meta = json.loads((folder / "coverage.json").read_bytes())
    images = json.loads((folder / "screenshots.json").read_bytes())
    frames, records, seen = [], [], set()
    for device, group in meta["groups"].items():
        path = folder / device
        if sha256((path / "findings.jsonl").read_bytes()).hexdigest() != group["findings_sha256"]:
            raise ValueError(f"Modified inventory in {path}")
        findings = rows(path / "findings.jsonl")
        replies = rows(path / "replies.jsonl") if group["dispatch"] else []
        answers = {row["id"]: row for row in replies}
        assigned = {row["id"] for row in findings if row["dispatch"]}
        if len(answers) != len(replies) or assigned != answers.keys() or len(replies) != group["dispatch"]:
            raise ValueError(f"Check reply coverage in {path}")
        for state in group["states"]:
            shot = (path / state["screenshot"]).read_bytes()
            if sha256(shot).hexdigest() != images[device + "/" + state["screenshot"]]:
                raise ValueError(f"Changed screenshot {state['screenshot']}")
            items = findings[state["first"]-1:state["last"]]
            pairs = []
            for i, row in enumerate(items, 1):
                key = row["id"]
                if key in seen or row["index"] != i or row["screenshot"] != state["screenshot"]:
                    raise ValueError(f"Check frame membership for {key}")
                seen.add(key)
                reply = answers.get(key)
                if reply and reply["snapshot"] != meta["snapshot"]:
                    raise ValueError(f"Stale reply for {key}")
                label = row.get("text") or next((row["attrs"][k] for k in
                    ("aria-label", "placeholder", "title", "id", "data-clk", "part", "class") if row["attrs"].get(k)), "")
                records.append([len(frames), i, key, row["tag"], label, row["reason"],
                                reply["status"] if reply else "withdrawn", reply["method"] if reply else "",
                                row.get("offset"), row["shadow"], row["action"]])
                pairs.append((row, reply))
            frames.append(dict(device=device, view=state["view"], state=state["state"], viewport=state["viewport"],
                               first=state["first"], png=encode(shot), payload=pack(pairs)))
    if len(seen) != meta["total"] or len(records) != meta["total"]:
        raise ValueError("Frame totals do not match the inspection")
    data = dict(frames=frames, index=pack(records), snapshot=meta["snapshot"], limits=meta["limitations"]+meta["gaps"])
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    bundle = json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace("<", r"\u003c")
    out = folder / "index.html"
    out.write_text(template.replace("/*DATA*/", bundle), encoding="utf-8")
    print(f"{out} ({len(frames)} frames, {len(records)} elements)")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
