"""Build a local, static index of potential model inputs without importing Hive."""
import argparse
import ast
import hashlib
from html import escape
import json
from pathlib import Path
import re
import subprocess

import yaml


ROOT = Path(__file__).resolve().parents[2]
MODULES = ROOT / "ai_new/modules"
OUTPUT = ROOT / "tools/inspection/runs/model-context"
TICKET = "Direct tickets"
TEXT = "Ticket prompt text"
RECALL = "Memory and retrieval"
TOOLS = "Tool definitions and returns"
WIRE = "Provider and transport"
SESSION = "Other session paths"
METHODS = "Checklist library"
EXTERNAL = "Independent evaluation"
LEGACY = "Other templates"
DRIFT = "Data differences"
SECTIONS = (TEXT, TICKET, RECALL, TOOLS, WIRE, SESSION, METHODS, EXTERNAL, LEGACY, DRIFT)
SIGNALS = re.compile(
    r"prompt|messages?|tool|context|memory|llm|system|assistant|user|roles?|receipt|retriev|"
    r"checklist|embedding|schema|manual|feedback|inquiry|history|deliver|continuation|"
    r"handoff|replay|diagnostic|instruction|observation|summar|invocation|stage_transition",
    re.I,
)
NON_SOURCE = {"idem", "logs", "tickets", "projects", "sessions", "wire", "context", "vectors"}
CONTEXT_FIELDS = {
    "INPUT", "TOOLS", "PLANNING", "WORK", "RETURN", "SCORE_GUIDE", "_RESULT_USE",
    "PRAXIS", "RULES", "REVIEW", "HANDOFF", "USER_GUIDE", "DONE_REVIEW", "RETRY", "MEANS_EXAMPLE", "SHELL", "DONE", "ROLE", "ACTIONS", "PROVIDER_META", "PROVIDER_KINDS", "CONFIG_ACTIONS", "READ_ACTIONS",
    "_UNSUPPORTED", "_TOOL_FNS", "_CMD_NEED_HINT", "_ALWAYS_TOOLS", "NODE_ROLES", "WEAK", "STRONG",
    "MECHANISM_MATRIX", "ADVANCE_TOOLS", "EVIDENCE_ROLES", "FALLBACK_MARK", "REFERENCE_KINDS", "_SHELLS",
}


def text(path):
    return path.read_text(encoding="utf-8-sig")


def source_files():
    names = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=ROOT)
    for name in sorted(set(names.decode().split("\0"))):
        path = ROOT / name
        if path.is_symlink() or not path.is_file():
            continue
        if name in ("tools/demand/semantic_dispatch.py", "scripts/eval_compressor.py"):
            yield path, EXTERNAL
            continue
        if not name.startswith(("ai_new/modules/agent/", "ai_new/modules/agent_common/")):
            continue
        _, module, *tail = path.relative_to(MODULES).parts
        if not tail:
            continue
        if tail[0] == "data":
            if set(tail[1:-1]) & NON_SOURCE or path.name in {"config.yaml", "hook-queue.yaml"}:
                continue
            if module == "decompose" and path.name == "system.md":
                yield path, TOOLS
            elif (module == "decompose" and "samples" in tail and path.suffix == ".md"
                  or module == "knowledge" and path.name == "knowledge-writing-spec.md"):
                yield path, LEGACY
            elif "prompts" in tail and path.suffix == ".md":
                yield path, SESSION if path.name in {"compressor.md", "final-format.md"} else LEGACY
            elif path.name in {"session-tools.yaml", "tools.yaml"}:
                yield path, TOOLS
            elif path.name in {"actions.js", "boot.js"} and module == "web":
                yield path, SESSION
            elif path.name == "checklist-templates.yaml":
                yield path, METHODS
            elif path.name in {"api.yaml", "capability-routes.yaml"}:
                yield path, DRIFT
            elif path.name in {"questions.yaml", "bootstrap.yaml", "execution.yaml", "skills.yaml",
                               "retrieval-review.yaml"}:
                yield path, LEGACY
            elif path.name in {"messages.yaml", "roles.yaml", "flows.yaml", "seed.yaml"}:
                yield path, SESSION if module in {"library", "sessions", "react", "memory", "secretary"} else TOOLS
            elif "demands" in tail and path.suffix == ".yaml":
                yield path, SESSION
            continue
        if path.suffix != ".py":
            continue
        if module == "todos":
            if path.stem in ("_execute", "_format", "_frames", "_practice", "_context"):
                yield path, TICKET
            elif path.stem in ("_recall", "_label_tree", "_tool_labels"):
                yield path, RECALL
            else:
                yield path, LEGACY
        elif module in {"llm", "react", "net"}:
            yield path, WIRE
        elif module in {"sessions", "secretary", "memory", "library", "channel", "asr"}:
            yield path, SESSION
        else:
            yield path, TOOLS


def prompt_literals(node):
    for part in ast.walk(node):
        if isinstance(part, ast.JoinedStr):
            yield part.lineno, ast.unparse(part)
        elif isinstance(part, ast.Constant) and isinstance(part.value, str) and " " in part.value.strip():
            if isinstance(part.parent, (ast.JoinedStr, ast.Expr)):
                continue
            yield part.lineno, part.value


def python_entries(body, group):
    lines = body.splitlines()
    tree = ast.parse(body)
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            child.parent = parent
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in CONTEXT_FIELDS:
                    code = "\n".join(lines[node.lineno - 1:node.end_lineno])
                    if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                        code = node.value.value
                    yield TEXT if group in (TICKET, RECALL) else group, target.id, node.lineno, code
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        code = "\n".join(lines[node.lineno - 1:node.end_lineno])
        if group in {TICKET, RECALL}:
            literals = sorted(prompt_literals(node))
            if literals:
                yield TEXT, node.name, node.lineno, "\n\n".join(
                    f"L{line}  {value}" for line, value in literals)
        registrations = [
            n for n in ast.walk(node) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
            and n.func.attr in ("register", "register_demand") and "tools" in ast.unparse(n.func.value)]
        if registrations:
            yield TOOLS, node.name + " · registration", node.lineno, code
        elif group != TOOLS or SIGNALS.search(code) or re.search(r"\b(error|hint|failed|result|out|err)\b", code):
            yield group, node.name, node.lineno, code


def read_sources(data):
    for path, group in source_files():
        name = path.relative_to(ROOT).as_posix()
        body = text(path)
        if path.suffix == ".py":
            for section, title, line, code in python_entries(body, group):
                yield section, path.parent.name + "/" + path.stem + " · " + title, name, line, code
            continue
        parts = path.relative_to(MODULES).parts
        if data:
            live = data.joinpath(*parts[:2], *parts[3:])
            if not live.is_file() or not live.resolve().is_relative_to(data):
                yield DRIFT, path.name, name, 1, "No matching file inside the selected data root."
            elif text(live) != body:
                yield DRIFT, path.name, name, 1, "The installed text differs. Review the file before synchronizing."
        if group == DRIFT:
            continue
        if path.suffix == ".js":
            body = "\n".join(f"L{i}  {line}" for i, line in enumerate(body.splitlines(), 1)
                             if re.search(r"\.trim\(|text:|transcri|\bfields\[|box\.value", line))
        if "demands" in parts:
            steps = (yaml.safe_load(body) or {}).get("how", {})
            body = yaml.safe_dump(steps, sort_keys=False, allow_unicode=True)
            if not SIGNALS.search(body):
                continue
        yield group, parts[1] + "/" + path.name, name, 1, body
    if data:
        config = data / "agent_common/config/config.yaml"
        if config.is_file() and config.resolve().is_relative_to(data):
            installed = yaml.safe_load(text(config)) or {}
            for section, keys in (("llm", ("model", "context_length", "ollama_reasoning_effort")),
                                  ("todos", ("embedding_model", "embedding_context_length"))):
                values = installed.get(section) or {}
                settings = {k: values[k] for k in keys if isinstance(values.get(k), (int, str))}
                if settings:
                    yield WIRE, "Installed settings · " + section, config.relative_to(data).as_posix(), 1, (
                        yaml.safe_dump(settings, allow_unicode=True))
        for rel, field in (("agent/todos/tool-labels.yaml", "tools"),
                           ("agent_common/tools/project-commands.yaml", "commands")):
            path = data / rel
            if not path.is_file() or not path.resolve().is_relative_to(data):
                continue
            rows = yaml.safe_load(text(path)) or {}
            if field == "tools":
                for key, row in rows.get("tools", {}).items():
                    routes = {k: row.get(k) for k in ("labels", "path", "paths", "signature")}
                    yield TOOLS, "Saved label · " + key, rel, 1, yaml.safe_dump(routes, allow_unicode=True)
            else:
                for project, commands in rows.items():
                    for key, command in commands.items():
                        yield TOOLS, f"Project command · {project}/{key}", rel, 1, command.get("desc", "")
        source = data / "agent/todos/label-tree.yaml"
        if not source.is_file() or not source.resolve().is_relative_to(data):
            yield DRIFT, "Checklist store", "agent/todos/label-tree.yaml", 1, "No stored library at this root."
            return
        bank = yaml.safe_load(text(source)) or {}
        if "checklists" not in bank:
            yield DRIFT, "Checklist store", "agent/todos/label-tree.yaml", 1, "No current checklist mapping."
        for key, row in bank.get("checklists", {}).items():
            fields = {k: row.get(k) for k in ("path", "overview", "step", "tree")}
            if not fields["overview"]:
                yield DRIFT, key, "agent/todos/label-tree.yaml", 1, "No overview. Excluded from automatic Notes."
            yield METHODS, key, "agent/todos/label-tree.yaml", 1, yaml.safe_dump(
                fields, sort_keys=False, allow_unicode=True)


def render(entries):
    cards = []
    for group, title, name, line, body in entries:
        digest = hashlib.sha256(body.encode()).hexdigest()[:12]
        cards.append(f'<details data-group="{escape(group)}"><summary>{escape(title)}'
                     f'<small>{escape(name)} · L{line} · {digest}</small></summary>'
                     f'<pre>{escape(body)}</pre></details>')
    return PAGE.replace("@OPTIONS@", "".join(f"<option>{s}</option>" for s in SECTIONS)).replace(
        "@CARDS@", "\n".join(cards))


PAGE = """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>Hive · Model context</title>
<style>
body{margin:auto;padding:0 5vw 6em;max-width:1100px;color:#172640;background:#f5f7fa;font:16px/1.55 system-ui}
header{padding-top:2em}h1{font-size:2em;margin:0}p,small{color:#4c6073}nav{display:flex;gap:.6em;align-items:center;
position:sticky;top:0;background:#f5f7fa;padding:1em 0;flex-wrap:wrap}input,select{padding:.75em;border:1px solid #a5bac9;
border-radius:6px;font:inherit;max-width:100%}input{flex:1;min-width:10em}details{background:white;border:1px solid #dae2ec;
border-radius:9px;margin:.55em 0;overflow-wrap:anywhere}summary{cursor:pointer;padding:.85em;color:#124862;font-weight:600}
small{display:block;margin-left:1.4em;font-size:.78em;font-weight:400}pre{font:14px/1.65 ui-monospace,monospace;
white-space:pre-wrap;margin:0;padding:1em;border-top:1px solid #e2e8ef}details[open]{border-color:#42878b}
</style><header><h1>Hive · Model context</h1>
<p>Static source review. Start with the system prompt, work and return rules, Note review and request assembly. Expand each entry for its original text and source.
Each entry shows a potential input, a builder or a supporting function. Provider,
ticket permissions, live data and actual calls determine what reaches the model. Other templates include
historical definitions. Demand entries show their declared steps. Checklist entries show selected editable fields.
Saved routes and command descriptions are local data. Their availability depends on the active catalog.
Use a recorded request to establish actual delivery. Keep this file local.</p></header>
<nav><select aria-label="Group"><option>All sources</option>@OPTIONS@</select>
<input type="search" aria-label="Search" placeholder="Find text, function, path or ID"><output></output></nav>
<main>@CARDS@</main>
<script>
const sel=document.querySelector('select'),q=document.querySelector('input'),count=document.querySelector('output');
const rows=Array.from(document.querySelectorAll('details'),e=>[e,e.textContent.toLowerCase()]);
function filter(){let n=0;const term=q.value.toLowerCase().trim();for(const [e,text] of rows){
 e.hidden=!!((sel.selectedIndex && sel.value!==e.dataset.group)||!text.includes(term));if(!e.hidden)n++}
 count.textContent=n+' / '+rows.length}
sel.selectedIndex=1;sel.onchange=q.oninput=filter;filter();
</script></html>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, help="Explicit local data root. Includes saved method texts.")
    args = parser.parse_args()
    root = args.data.resolve(strict=True) if args.data else None
    entries = list(read_sources(root))
    order = ["PRAXIS", "SHELL", "DONE", "PLANNING", "INPUT", "TOOLS", "WORK", "RETURN", "RULES",
             "prepare", "controls", "HANDOFF", "REVIEW", "USER_GUIDE", "DONE_REVIEW", "RETRY", "SCORE_GUIDE", "search_guidance",
             "tool_matches", "result_guidance", "visible_guidance", "MEANS_EXAMPLE", "validate", "retry_format",
             "compact_notes", "input_text", "assemble", "result_header", "observation", "_RESULT_USE", "manual", "_notice", "_archive_note"]
    def priority(entry):
        name = entry[1].split(" · ")[-1]
        return SECTIONS.index(entry[0]), order.index(name) if name in order else len(order)
    entries.sort(key=priority)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    report = OUTPUT / "index.html"
    report.write_text(render(entries), encoding="utf-8")
    print(json.dumps({"report": str(report), "entries": len(entries),
                      "differences": sum(row[0] == DRIFT for row in entries)}))


if __name__ == "__main__":
    main()
