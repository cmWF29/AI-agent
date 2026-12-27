"""Verify demand-backed numeric inputs across the console, drivers and backend."""
import ast
from html.parser import HTMLParser
from pathlib import Path
import re
import unittest

from tree_sitter import Language, Parser
import tree_sitter_javascript
import yaml

import hive_policy

ROOT = Path(__file__).resolve().parents[4]
DEMANDS = ROOT / "ai_new/modules/agent_common/demand_engine/data/demands"
JS = Language(tree_sitter_javascript.language())
SETTING = re.compile(r"maxsize|timeout|delay|retries|retry|attempt|interval|deadline|batch|workers|threshold|"
                     r"quota|ttl|budget|poll|reserve|page_size|sample|limit|cache_size|top_k|max_|min_|_ms\b|_seconds\b|"
                     r"rounds\b|decisions\b|steps\b|capacity\b|_chars\b|_bytes\b|_size\b", re.I)
NUM = (int, float)


def _structural(value, parent, line):
    """Account for wire codes, representation arithmetic and structural offsets."""
    if 100 <= value <= 599 and re.search(r"\b(?:status|_bad|_err|send_error|_json_error|send_response|ApiError)\b", line):
        return True
    if isinstance(parent, ast.Slice):
        if parent.upper is None or isinstance(parent.upper, ast.UnaryOp):
            return True
        return (value == 2 and ("[1:2]" in line or "tuple(info)" in line or "_active.get()" in line)
                or value == 10 and '.replace("-", "")' in line
                or value == 16 and '"codec.digest"' in line)
    if isinstance(parent, ast.Subscript) and value in (2, 3, 4, 5, 7, 10, 16):
        return True
    if value in (2, 3, 4, 5, 7, 8, 9, 10, 16, 24, 32, 64):
        if isinstance(parent, ast.IfExp) and value == 2:
            return True
        if isinstance(parent, ast.Compare) and re.search(r"\b(?:len|latest|start|count)\b", line):
            return True
        if isinstance(parent, ast.BinOp) and value in (2, 3, 4):
            return True
        if isinstance(parent, ast.Call) and re.search(r"\b(?:round|int|divmod)\(", line):
            return True
    if value in (60, 59, 99, 100, 1000, 1024, 1_000_000) and isinstance(parent, ast.BinOp):
        return bool(re.search(r"second|minute|retry_after|time|idle_minutes|_ms|perf_counter|sys.maxsize|elapsed|clock|schema_padding_percent|memory_mb|monotonic|_ms|inference", line))
    return False


def python_issues(source, path):
    tree = ast.parse(source)
    lines = source.splitlines()
    parents = {child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}
    test = "agent_test" in path.parts
    for node in ast.walk(tree):
        if not isinstance(node, ast.Constant):
            continue
        parent = parents.get(node)
        line = lines[node.lineno - 1].strip()
        if type(node.value) not in NUM:
            if isinstance(node.value, str) and re.fullmatch(r"\d+(?:\.\d+)?", node.value) and SETTING.search(line) and not test:
                yield node.lineno, line
            continue
        value = node.value
        if test:
            if value and isinstance(parent, ast.Call) and isinstance(parent.func, ast.Attribute) and parent.func.attr in (
                    "wait", "join", "wait_for_timeout", "set_default_timeout", "sleep"):
                yield node.lineno, line
                continue
            if value and re.search(r"\b(?:set_default_timeout|join|wait|result|to_contain_text|urlopen|subprocess.run)\(", line):
                if isinstance(parent, ast.keyword) and parent.arg == "timeout" or isinstance(parent, ast.Call) and "timeout" in line:
                    yield node.lineno, line
            continue
        if isinstance(parent, ast.UnaryOp):
            parent = parents[parent]
        if isinstance(parent, ast.keyword) and SETTING.search(parent.arg or ""):
            yield node.lineno, line
            continue
        if isinstance(parent, ast.Compare) and SETTING.search(ast.unparse(parent.left)) and value > 1:
            yield node.lineno, line
            continue
        if isinstance(parent, ast.Call) and isinstance(parent.func, ast.Name) and parent.func.id == "range" and parent.args[-1] is node:
            if path.name == "_docpath.py" and "_WIN_RESERVED" in line and value == 10:
                continue
            yield node.lineno, line
            continue
        if isinstance(parent, ast.Dict):
            key = next((k for k, v in zip(parent.keys, parent.values) if v is node), None)
            if isinstance(key, ast.Constant) and SETTING.search(str(key.value)) and (value or key.value != "retry_after"):
                yield node.lineno, line
                continue
        if value in (0, 1):
            target = ""
            if isinstance(parent, (ast.Assign, ast.AnnAssign)):
                target = line.partition("=")[0].strip()
            if isinstance(parent, ast.arguments):
                target = line.partition("(")[-1]
            if isinstance(parent, ast.BoolOp) and isinstance(parent.op, ast.Or):
                target = ast.unparse(parent.values[0])
            if isinstance(parent, ast.Call) and isinstance(parent.func, ast.Attribute) and parent.func.attr in ("get", "setdefault"):
                target = ast.unparse(parent.args[0]) if parent.args and value else ""
            if not value and target in ("attempt", "ttl", "p.get('ttl')", "cfgv.get('ttl')"):
                continue
            if SETTING.search(target) or re.search(r"\b(?:Timer|sleep)\(\s*1\b", line):
                yield node.lineno, line
            continue
        if isinstance(parent, ast.keyword) and parent.arg == "status":
            continue
        if _structural(value, parent, line):
            continue
        if path.name == "agent_start.py" and ("MIN_PYTHON" in line or line == "return 2"):
            continue
        if path.name == "_clock.py" and ("/" in line or "timedelta(hours=" in line):
            continue
        if path.name in {"_winjob.py", "_appcontainer.py", "_runner.py"} and ("0x" in line or "code == 9009" in line):
            continue
        if path.name == "_server.py" and re.fullmatch(r"return [2345]\d\d", line):
            continue
        if value in (80, 443, 65535) and re.search(r"\bport|\bports|https", line):
            continue
        if value == 2 and "white, grey, black" in line:
            continue
        if value == 64 and 'print("=" *' in line:
            continue
        if isinstance(parent, ast.BinOp) and "default_flow_style" in line:
            continue
        if value == 2 and "length //=" in line:
            continue
        if value == 9 and "_JOB_OBJECT_EXTENDED_LIMIT_INFORMATION" in line:
            continue
        if value == 65535 and "int(match[1])" in line:
            continue
        if value == 2 and "[-3:]" in line:
            continue
        yield node.lineno, line


def javascript_issues(source):
    root = Parser(JS).parse(source.encode()).root_node
    if root.has_error:
        yield 1, "JavaScript parse failed"
        return
    stack = [root]
    while stack:
        node = stack.pop()
        stack.extend(node.named_children)
        if node.type not in ("number", "string", "true", "false"):
            continue
        parent = node.parent
        text = node.text.decode()
        expression = parent.text.decode()
        if node.type in ("true", "false"):
            if re.search(r"(?:automatic|forkAuto).*\.checked\s*=", expression):
                yield node.start_point.row + 1, expression
            continue
        if node.type == "string":
            if not re.fullmatch(r"""['"]\d+(?:\.\d+)?['"]""", text):
                if re.search(r"""\b(?:max(?:length)?|value|rows)\s*=\s*["']\d+["']""", text):
                    yield node.start_point.row + 1, text
                continue
            if not re.search(r"\.value\b|timeout|limit|count", expression, re.I):
                continue
        elif text in ("0", "1"):
            if not (text == "1" and SETTING.search(expression.partition("=")[0].partition(":")[0]) and parent.type in
                    ("variable_declarator", "assignment_expression", "pair", "assignment_pattern")) and not re.search(
                    r"\.value\s*=|\b\w*(?:delay|interval|timeout|threshold|limit|Size|forkCount)\s*[:=]", expression, re.I) and not (
                    parent.type == "arguments" and parent.parent.text.startswith((b"setTimeout", b"setInterval"))):
                continue
        elif parent.type == "arguments" and parent.parent.type == "call_expression" and (
                (text == "2" and parent.parent.child_by_field_name("function").text == b"JSON.stringify")
                or (text in ("2", "8", "16") and parent.parent.child_by_field_name("function").text.endswith(
                    (b".toFixed", b".padStart", b".toString")))
                or (text == "5" and parent.parent.text == b"s.slice(5)")):
            continue
        elif text in ("100", "1000", "1024") and parent.type == "binary_expression" and re.search(r"[*/%]", expression):
            continue
        elif expression in ("response.status===401", "o.system_split?2:1", "i%2", "36-6*(lane%6)", "6*(lane%6)", "lane%6", "x+3", "end-3"):
            continue
        elif text == "2" and "offsetHeight/2" in expression:
            continue
        yield node.start_point.row + 1, expression[:150]


class Markup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.issues = []

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key in ("value", "max", "maxlength", "rows", "data-count", "data-timeout") and value and re.fullmatch(r"[-+.\d]+", value):
                self.issues.append((self.getpos()[0], self.get_starttag_text()))
            if key.startswith("on") and value:
                self.issues.extend(javascript_issues(value))

    def handle_data(self, data):
        if re.search(r"\b\d+ (?:seconds|minutes|hours|decisions)\b", data):
            self.issues.append((self.getpos()[0], data))


def audit(path, text):
    if path.suffix == ".py":
        yield from python_issues(text, path)
    elif path.suffix in (".js", ".mjs", ".cjs"):
        yield from javascript_issues(text)
    elif path.suffix == ".html":
        page = Markup()
        page.feed(text)
        yield from page.issues
        for script in re.findall("<script[^>]*>(.*?)</script>", text, re.S | re.I):
            yield from javascript_issues(script)
    elif path.suffix in (".ps1", ".css", ".sh"):
        for i, line in enumerate(text.splitlines(), 1):
            if re.search(r"(?:-Seconds|-Milliseconds|timeout|sleep)\s+\d|@(?:media|container)[^{}]*?(?:min|max)-(?:width|height):\s*\d+px|(?:transition|animation):[^;}]*\d+(?:ms|s)\b", line, re.I):
                yield i, line[:160]


def sources():
    ignored = {".git", ".venv", "node_modules", "__pycache__", ".codex-attachments"}
    for p in ROOT.rglob("*"):
        if ignored.intersection(p.relative_to(ROOT).parts) or p.suffix not in {".py", ".js", ".mjs", ".cjs", ".html", ".ps1", ".css", ".sh"}:
            continue
        if p.parent.name == "assets" and p.name in ("markdown-it.min.js", "js-yaml.min.js"):
            continue
        yield p


class NumericPolicy(unittest.TestCase):
    def test_executable_policy(self):
        errors = []
        for path in sources():
            for line, value in audit(path, path.read_text("utf-8-sig")):
                errors.append(f"{path.relative_to(ROOT)}:{line}  {value}")
        self.assertFalse(errors, "Use demand YAML instead of a local setting. Check the real consumer and rendered help.\n" + "\n".join(errors))

    def test_hardcoded_settings_fail_even_in_new_files(self):
        samples = {
            "new.py": ["@lru_cache(maxsize=1)\ndef fetch(key): pass","timer = Timer(1800, expire)", "def read(timeout=1): pass",
                       "capacity = config.get('window', 8192)", "batch = 1", "rounds = 1", "config = {'steps': 1}", "steps = rows[:80]", "pick = matches[:3]",
                       "for i in range(3): pass", "if len(rounds) > 2: stop()",
                       "retry_max = 0", "wait = 0.25", "x = dict(max_workers=1)",
                       "timeout = int('90')", "limit = cfg.get('limit') or 1"],
            "ui.js": ["count.value=1", 'document.getElementById("forkCount").value="1"',
                      "setTimeout(tick, 750)", "const pageSize = 1", "const rounds = 1", "const decisions = 1", "automatic.checked=false",
                      "const block = data.slice(0, 3000)", "const cfg = {timeout: 1}"],
            "panel.html": ['<input value="6" type="number">', '<textarea maxlength="42"></textarea>',
                           '<script>const ttl=7000</script>', 'Continue within 30 minutes.'],
            "dynamic.css": ["@media (max-width: 999px) {}", "@container(max-width:460px) {}"],
            "driver.ps1": ["Start-Sleep -Seconds 60"],
        }
        for name, lines in samples.items():
            for source in lines:
                with self.subTest(name=name, source=source):
                    self.assertTrue(list(audit(Path(name), source)), source)

    def test_no_local_copies_in_data_files(self):
        def numeric(data, keys=()):
            if isinstance(data, dict):
                for key, value in data.items():
                    yield from numeric(value, (*keys, key))
            elif isinstance(data, list):
                for index, value in enumerate(data):
                    yield from numeric(value, (*keys, index))
            elif type(data) in NUM or (isinstance(data, str) and re.fullmatch(r"-?\d+(\.\d+)?", data)):
                if keys and keys[-1] in ("minimum", "minLength", "minItems") and data in (0, 1):
                    return
                yield keys

        for path in (ROOT / "ai_new/modules").rglob("*.yaml"):
            if DEMANDS in path.parents or "agent_test" in path.parts:
                continue
            source = path.read_text("utf8")
            for keys in numeric(yaml.safe_load(source)):
                if path.name == "internal-calls-baseline.yaml" and keys in (("callers",), ("edges",)):
                    continue
                if path.name == "label-tree.yaml" and "path" in keys:
                    continue
                self.fail(f"Move numeric setting {path.relative_to(ROOT)} {keys} to demand YAML.")
            if path.name in ("prompts.yaml", "builtins.yaml", "execution.yaml"):
                self.assertNotRegex(source, r"(?i)\bdefaults? (?:to )?\d+")

    def test_source_references_resolve(self):
        public = hive_policy.console_settings(hive_policy.policy)
        for path in sources():
            source = path.read_text("utf-8-sig")
            if path.suffix == ".py" and re.search(r"from hive_policy import [^\n]*\bpolicy\b", source):
                for node in ast.walk(ast.parse(source)):
                    if isinstance(node, ast.Attribute):
                        name = ast.unparse(node)
                        if name.startswith("policy."):
                            field = hive_policy.policy
                            for key in name.split(".")[1:]:
                                self.assertTrue(hasattr(field, key), f"{path}:{node.lineno} missing {name}")
                                field = getattr(field, key)
            if path.suffix in (".js", ".mjs", ".cjs"):
                for key in re.findall(r"\bhiveSettings\.(\w+)", source):
                    self.assertIn(key, public, f"Missing public setting {key} in {path}")

    def test_managed_recall_selector_uses_the_pc_profile_and_shared_shortlist(self):
        from ai_new.modules.agent_common.config.private import _loader
        config = ROOT / "ai_new/modules/agent_common/config/data"
        profile = yaml.safe_load((config / "pc-model.yaml").read_bytes())
        demand = hive_policy.policy
        self.assertNotIn("recall_selector", _loader.resolve({}, {}, profile)["todos"])
        self.assertEqual(demand.recall.candidates, 10)
        for route in ("local", "relay"):
            cfg = _loader.resolve({}, {"pc_route": route}, profile)
            self.assertEqual(cfg["todos"]["recall_selector"], {
                "enabled": True, "profile": "pc", "think": False,
            })
            self.assertIs(cfg["llm"]["ollama_reasoning_effort"][profile["llm"]["profiles"]["pc"]["model"]],
                          profile["llm"]["profiles"]["pc"]["think"])
            missing = dict(profile["todos"])
            options = missing.pop("recall_selector")
            for invalid in (missing, dict(missing, note_rerank=options), dict(profile["todos"], note_rerank=options)):
                with self.assertRaisesRegex(ValueError, "recall_selector.*pc-model.yaml"):
                    _loader.resolve({}, {"pc_route": route}, dict(profile, todos=invalid))
        options = profile["todos"]["recall_selector"]
        options.update(enabled=False, think=True)
        cfg = _loader.resolve({}, {"pc_route": "local"}, profile)
        self.assertFalse(cfg["todos"]["recall_selector"]["enabled"])
        self.assertTrue(cfg["todos"]["recall_selector"]["think"])
        for name, value in (("profile", "remote"), ("enabled", "false"), ("think", "true"),
                            ("selected", demand.recall.checklists), ("candidates", 0)):
            original = dict(options)
            options[name] = value
            with self.assertRaisesRegex(ValueError, "recall_selector"):
                _loader.resolve({}, {"pc_route": "relay"}, profile)
            options.clear()
            options.update(original)

    def test_reload_from_changed_demand_without_code_edits(self):
        import os
        import subprocess
        import sys
        import tempfile
        import json

        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp) / "agent_common/demand_engine/demands"
            directory.mkdir(parents=True)
            platform = yaml.safe_load((DEMANDS / "platform-contract.yaml").read_bytes())
            fork = yaml.safe_load((DEMANDS / "ticket-fork.yaml").read_bytes())
            fork["settings"].update(until_return=False, sample_decisions=13, idle_minutes=7)
            settings = platform["settings"]
            settings["context"].update(output_reserve=337)
            settings["command"].update(timeout_seconds=67)
            settings["recall"].update(page_chars=713, checklists=5, candidates=37)
            settings["console"].update(poll_ms=803, file_page_items=19)
            settings["tickets"].update(title_chars=41, note_responses=True)
            settings["defaults"]["runtime"]["session_workers"] = 11
            settings["pc"]["llm"]["profiles"]["pc"]["num_batch"] = 219
            for row in (platform, fork):
                (directory / (row["id"] + ".yaml")).write_text(yaml.safe_dump(row), encoding="utf8")
            code = """
import json
from hive_policy import policy, console_settings, tool_parameters
from ai_new.modules.agent.todos.private import _contract, _fork
from ai_new.modules.agent_common.config.private import _loader
from ai_new.modules.agent.tickets.private import _pure
from ai_new.modules.agent_common.exec.private import _runner
from pathlib import Path
import yaml
config = Path('ai_new/modules/agent_common/config/data')
base = yaml.safe_load((config/'config.default.yaml').read_bytes())
pc = yaml.safe_load((config/'pc-model.yaml').read_bytes())
cfg = _loader.resolve(base, {'pc_route':'local'}, pc)
fields = yaml.safe_load(Path('ai_new/modules/agent_common/tools/data/builtins.yaml').read_bytes())
arg = next(p for p in tool_parameters(fields['exec']['params']) if p['name']=='timeout')
web = console_settings(policy)
print(json.dumps([web['note_responses'],_pure.canonical_options({})['note_responses'],
                  _pure.canonical_options({'note_responses':False})['note_responses'],web['file_page_items'],
                  web['until_return'], web['sample_decisions'], web['idle_minutes'], web['poll_ms'],
                  web['title_chars'], _fork.idle_seconds(), _contract.output_reserve(65536),
                  cfg['runtime']['session_workers'], cfg['llm']['num_batch'], arg['desc'],
                  _runner.policy.command.timeout_seconds, _pure.policy.tickets.title_chars,
                  policy.recall.candidates, policy.recall.checklists]))
"""
            reply = subprocess.run([sys.executable, "-B", "-c", code], cwd=ROOT, capture_output=True,
                                   text=True, env=dict(os.environ, AI_NEW_DATA=temp, PYTHONUTF8="1"),
                                   timeout=hive_policy.policy.acceptance.startup_seconds)
            self.assertEqual(reply.returncode, 0, reply.stderr)
            self.assertEqual(json.loads(reply.stdout), [True, True, False, 19, False, 13, 7, 803, 41, 420, 337, 11, 219,
                                                       "Timeout in seconds. Defaults to 67.", 67, 41, 37, 5])
            for group, field in (("tickets", "note_responses"), ("console", "file_page_items"), ("recall", "candidates")):
                value = settings[group].pop(field)
                (directory / "platform-contract.yaml").write_text(yaml.safe_dump(platform), encoding="utf8")
                with self.assertRaisesRegex(ValueError, field):
                    hive_policy.load_policy(directory)
                settings[group][field] = value
            (directory / "platform-contract.yaml").write_text(yaml.safe_dump(platform), encoding="utf8")
            for bad in (0, True, "60", -3):
                fork["settings"]["idle_minutes"] = bad
                (directory / "ticket-fork.yaml").write_text(yaml.safe_dump(fork), encoding="utf8")
                with self.assertRaisesRegex(ValueError, "idle_minutes"):
                    hive_policy.load_policy(directory)
