"""Install only the procedures and host tools explicitly selected by the operator."""
import argparse
import json
from pathlib import Path
import sys

import yaml


def bind(args):
    scripts = Path(__file__).resolve().parent
    library = yaml.safe_load((args.data / "agent/todos/skills.yaml").read_bytes())
    skills = {s["id"]: s for s in library["skills"]}
    if set(args.enable) - skills.keys():
        raise ValueError("Review the procedure in skills.yaml before enabling it.")
    steps = [step for name in args.enable for step in skills[name]["steps"]]
    tools = sorted({s["tool"] for s in steps})
    sources = {}
    for key in {s["source"] for s in steps if s.get("source")}:
        path = getattr(args, key)
        if not path:
            raise ValueError("Supply --" + key + " with the approved JSON array.")
        rows = json.loads(path.read_bytes())
        if not isinstance(rows, list) or not 1 <= len(rows) <= 64 or not all(isinstance(r, dict) for r in rows):
            raise ValueError("Supply 1 to 64 objects in " + key)
        sources[key] = rows
    commands = {}
    host = [args.python, "-B", str(scripts / "hive_skill_tools.py")]
    if "web_search" in tools:
        commands["web_search"] = host + ["web_search", args.provider]
    if "export_xlsx" in tools:
        commands["export_xlsx"] = host + ["export_xlsx", str(args.workspace / "output")]
    if "render_pptx" in tools:
        if not (args.node and args.presentation_skill and args.title and args.subtitle):
            raise ValueError("Supply --node, --presentation-skill, --title and --subtitle.")
        if not (args.workspace / "work/node_modules/@oai/artifact-tool").is_dir():
            raise ValueError("Install the presentation runtime in the workspace work/node_modules directory.")
        commands["render_pptx"] = [str(args.node.resolve()), str(scripts / "hive_slides.mjs"),
                                   str(args.workspace), str(args.presentation_skill.resolve()), args.python]
    missing = set(tools) - commands.keys() - {"source_pack", "compose", "stage_questions"}
    if missing:
        raise ValueError("Bind these host tools before use: " + str(sorted(missing)))
    return dict(project=args.project, enabled=args.enable, tools=tools, sources=sources, commands=commands,
                title=args.title, subtitle=args.subtitle)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, required=True)
    p.add_argument("--project", required=True)
    p.add_argument("--workspace", type=Path, required=True)
    p.add_argument("--enable", nargs="+", required=True)
    for key in ("chapters", "incidents", "rows", "node", "presentation-skill"):
        p.add_argument("--" + key, type=Path)
    p.add_argument("--title")
    p.add_argument("--subtitle")
    p.add_argument("--python", default=sys.executable)
    p.add_argument("--provider", choices=["bing", "crossref"], default="bing")
    args = p.parse_args()
    args.workspace = args.workspace.resolve()
    record = bind(args)
    destination = args.data / "agent/todos/bindings.yaml"
    with destination.open("x", encoding="utf8") as stream:
        yaml.safe_dump(record, stream, allow_unicode=True, sort_keys=False)
    print(destination)
