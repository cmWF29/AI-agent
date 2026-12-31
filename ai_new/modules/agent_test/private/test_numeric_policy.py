"""Verify demand-backed numeric inputs across the console, drivers and backend."""
import ast
from html.parser import HTMLParser
from pathlib import Path
import re
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tree_sitter import Language, Parser
import tree_sitter_javascript
import yaml

import hive_policy

ROOT = Path(__file__).resolve().parents[4]
DEMANDS = ROOT / "ai_new/modules/agent_common/demand_engine/data/demands"
JS = Language(tree_sitter_javascript.language())
SETTING = re.compile(r"maxsize|timeout|delay|retries|retry|attempts?|interval|deadline|batch|workers|threshold|"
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
        if isinstance(parent, ast.Call) and isinstance(parent.func, ast.Name) and parent.func.id in ("round", "int", "divmod"):
            return True
    if value in (60, 59, 99, 100, 1000, 1024, 1_000_000) and isinstance(parent, ast.BinOp):
        return bool(re.search(r"second|minute|retry_after|time|idle_minutes|_ms|perf_counter|sys.maxsize|elapsed|clock|schema_padding_percent|memory_mb|monotonic|_ms|inference", line))
    return False


def _setting_field(name, zero):
    # Zero also initializes observed counters. Match complete policy fields
    # and setting suffixes before treating a zero as a configuration default.
    if not zero:
        return bool(SETTING.search(name))
    return any(match.end() == len(name) or name[match.end():] in ("_count", "_size", "Size", "Count")
               or match.group().endswith("_") for match in SETTING.finditer(name))


def _duration(node):
    """Identify rounded millisecond differences used in nonnegative timing records."""
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "round" and node.args:
        node = node.args[0]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
        return any(isinstance(scale, ast.Constant) and scale.value == 1000
                   and isinstance(delta, ast.BinOp) and isinstance(delta.op, ast.Sub)
                   for scale, delta in ((node.left, node.right), (node.right, node.left)))
    return False


def _setting_sink(node, parents):
    """Follow a bound or fallback through numeric conversions to its destination."""
    zero = node.value == 0
    timing = False

    def field(expr):
        if isinstance(expr, ast.Subscript):
            expr = expr.slice
        name = expr if isinstance(expr, str) else expr.value if isinstance(expr, ast.Constant) else ast.unparse(expr)
        if not isinstance(name, str):
            return False
        return _setting_field(name.removesuffix("_ms") if timing else name, zero)

    while (parent := parents.get(node)) is not None:
        if isinstance(parent, ast.Call):
            if isinstance(parent.func, ast.Attribute) and parent.func.attr in ("get", "setdefault"):
                if len(parent.args) != 2 or node is not parent.args[1]:
                    return False
                if field(parent.args[0]):
                    return True
            elif not isinstance(parent.func, ast.Name) or parent.func.id not in ("min", "max", "int", "float"):
                return False
            elif parent.func.id in ("int", "float") and node is not parent.args[0]:
                return False
            elif zero and parent.func.id == "max" and any(map(_duration, parent.args)):
                timing = True
        elif isinstance(parent, ast.keyword):
            return field(parent.arg or "")
        elif isinstance(parent, ast.Dict):
            return any(value is node and key is not None and field(key)
                       for key, value in zip(parent.keys, parent.values))
        elif isinstance(parent, (ast.Assign, ast.AnnAssign, ast.NamedExpr)):
            targets = parent.targets if isinstance(parent, ast.Assign) else [parent.target]
            return any(map(field, targets))
        elif isinstance(parent, ast.IfExp) and node is parent.test:
            return False
        elif not isinstance(parent, (ast.UnaryOp, ast.IfExp, ast.BoolOp)):
            return False
        node = parent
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
        if isinstance(parent, (ast.Call, ast.BoolOp, ast.IfExp)) and _setting_sink(node, parents):
            yield node.lineno, line
            continue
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
            if not value and target == "attempt":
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


def _js_setting_sink(node):
    zero = node.text == b"0"
    while (parent := node.parent) is not None:
        if parent.type == "arguments":
            call = parent.parent
            if call.type != "call_expression" or call.child_by_field_name("function").text not in (
                    b"Math.min", b"Math.max", b"Number"):
                return False
            node = call
            continue
        if parent.type in ("variable_declarator", "assignment_expression", "assignment_pattern", "pair"):
            return _setting_field(parent.named_children[0].text.decode().rstrip("'\"]"), zero)
        if parent.type == "ternary_expression" and node != parent.child_by_field_name("condition"):
            node = parent
            continue
        if parent.type == "binary_expression" and parent.child_by_field_name("operator").text in (b"||", b"??"):
            node = parent
            continue
        return False
    return False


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
            if not _js_setting_sink(node) and not re.search(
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


class ReaderPolicy(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        from ai_new.modules.agent.todos.private import _execute
        cls.execute = _execute

    async def test_read_limit_uses_the_declared_minimum(self):
        name = "ticket_read_doc"
        spec = yaml.safe_load((ROOT / "ai_new/modules/agent/tickets/data/builtins.yaml").read_bytes())[name]
        limit = next(param for param in spec["params"] if param["name"] == "limit")
        self.assertEqual(limit["minimum"], 1)
        session = {"catalog": {name: spec}}
        frame = {"available": [name]}
        for minimum, capacity, supplied, expected in ((1, 4, {}, 1), (3, 4, {}, 3),
                                                      (3, 64, {}, 6), (3, 64, {"limit": 5}, 5)):
            with self.subTest(minimum=minimum, capacity=capacity, supplied=supplied):
                limit["minimum"] = minimum
                args = dict(action="read", path="sample.txt", **supplied)
                item = dict(name=name, arguments=dict(args))
                ctx = SimpleNamespace(cfg=dict(llm=dict(context_length=capacity)))
                with patch.object(self.execute.contract, "run", return_value={"ok": True}) as run:
                    await self.execute.invoke(ctx, {}, frame, session, item, "1/0")
                run.assert_awaited_once_with("todo-operation", dict(name=name, args=dict(args, limit=expected), session=session))
                self.assertEqual(item["arguments"], args)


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

    def test_setting_fallbacks_and_bounds(self):
        for ext, bad, valid in (
            ("py", ("limit = cfg.get('limit', 0)", "n = opts.setdefault('timeout_seconds', 0)",
                    "workers = value or 0", "workers = 1 if override else value",
                    "n = opts.get('replace_attempts', 0)", "workers = max(2, int(count))",
                    "workers = config if ready else 2", "workers = int(raw or 0)",
                    "opts = {'workers': count or 0}", "pool = dict(workers=2 if test else value)",
                    "workers = max(1, len(items))", "pool = dict(max_workers=min(len(items), 1))",
                    "cfg['limit'] = max(0, value)", "settings.timeout = float(config.get('duration', 0))",
                    "out = {'retries': min(value, 1)}", "workers: int = int(max(1, len(items)))",
                    "timeout_ms = max(0, round(1000 * (end-start)))"),
             ("offset = row.get('index', 0)", "limit = cfg.get('limit', policy.read.limit)",
              "workers = values[0] if config else values[1]", "workers = int(raw, 2)",
              "workers = custom if count > 0 else policy.pool.size", "available = count or 0",
              "workers = max(policy.pool.minimum, sizes[1])", "workers = min(len(rows[0]), slots)",
              "workers = cfg.get(0, policy.pool.size)", "cursor = max(0, end - size)",
              "elapsed_ms = max(0, round(1000 * (end-start)))")),
            ("js", ("const workers = Math.max(1, entries.length)", "config.limit = Math.min(size, 1)",
                    "const workers = settings.workers ?? 0", "const options = {retries: 0}",
                    "const workers = custom ? value : 1", "const replace_attempts = override || 0"),
             ("const workers = Math.max(settings.minimum, sizes[1])", "const offset = Math.max(0, i - size)")),
        ):
            for sample in (*bad, *valid):
                with self.subTest(ext=ext, sample=sample):
                    issues = list(audit(Path(f"new.{ext}"), sample))
                    self.assertEqual([line for line, _ in issues], [1] if sample in bad else [], issues)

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
                if path.name == "checklists.yaml" and "path" in keys:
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
        declared = yaml.safe_load((DEMANDS / "platform-contract.yaml").read_bytes())["settings"]["recall"]
        for key in ("automatic_tools", "automatic_notes", "automatic_memory"):
            self.assertEqual(getattr(demand.recall, key), declared[key])
        for route in ("local", "relay"):
            cfg = _loader.resolve({}, {"pc_route": route}, profile)
            self.assertEqual(cfg["todos"]["recall_selector"], {
                "enabled": True, "profile": "pc", "think": False, "backend": demand.reranker.backend,
            })
            self.assertEqual(cfg["todos"].get("reranker_url"),
                             f"http://127.0.0.1:{demand.pc.ports.reranker}{demand.reranker_model.path}"
                             if route == "local" else None)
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
            settings["recall"].update(page_chars=713, checklists=5, candidates=37, query_chars=617)
            settings["console"].update(poll_ms=803, file_page_items=19)
            settings["tickets"].update(title_chars=41, note_chars=43, history_note_chars=47)
            settings["defaults"]["runtime"]["session_workers"] = 11
            settings["pc"]["llm"]["profiles"]["pc"]["num_batch"] = 219
            settings["model_windows"]["native"]["qwen3:14b-iq3"].update(
                context_length=65536, yarn_original_context=16384)
            settings["model_windows"]["deepseek"]["deepseek-flash"].update(
                context_length=432100, max_output_tokens=123400)
            settings["pc"]["resident"].update(fit_target_mib=273, ubatch_size=112)
            settings["pc"]["todos"]["embedding_gpu_layers"] = 7
            config = directory.parent.parent / "config"
            config.mkdir()
            (config / "pc-model.yaml").write_bytes((ROOT / "ai_new/modules/agent_common/config/data/pc-model.yaml").read_bytes())
            for row in (platform, fork):
                (directory / (row["id"] + ".yaml")).write_text(yaml.safe_dump(row), encoding="utf8")
            controls = yaml.safe_load((DEMANDS / "settings-control.yaml").read_bytes())
            spec = controls["controls"]
            spec["ranges"]["reserve_test"] = [3, 4096]
            spec["policy"]["Inference"]["context.output_reserve"] = "reserve_test"
            (directory / "settings-control.yaml").write_text(yaml.safe_dump(controls), encoding="utf8")
            code = """
import json
from hive_policy import policy, console_settings, tool_parameters, DEEPSEEK_MESSAGES
from scripts.pc_model import SETTINGS
from ai_new.modules.agent.todos.private import _contract, _fork
from ai_new.modules.agent_common.config.private import _loader
from ai_new.modules.agent.tickets.private import _pure
from ai_new.modules.agent_common.exec.private import _runner
from pathlib import Path
import yaml
config = Path('ai_new/modules/agent_common/config/data')
base = yaml.safe_load((config/'config.default.yaml').read_bytes())
pc = yaml.safe_load((config/'pc-model.yaml').read_bytes())
remote = dict(base_url=DEEPSEEK_MESSAGES, model='deepseek-flash', context_length=8192)
cfg = _loader.resolve(base, {'pc_route':'local','llm':dict(profiles=dict(remote=remote))}, pc)
from ai_new.modules.agent_common import llm
from types import SimpleNamespace
import json as codec
clock = SimpleNamespace(monotonic=lambda:dict(ts=0))
ctx = SimpleNamespace(cfg=cfg, clock=clock, codec=codec)
budget = llm._measure(ctx, dict(payload=dict(model=remote['model'])), dict(llm_profile='remote'))
fields = yaml.safe_load(Path('ai_new/modules/agent_common/tools/data/builtins.yaml').read_bytes())
arg = next(p for p in tool_parameters(fields['exec']['params']) if p['name']=='timeout')
note = yaml.safe_load(Path('ai_new/modules/agent/tickets/data/builtins.yaml').read_bytes())['ticket_note']
help_text = next(p['desc'] for p in tool_parameters(note['params']) if p['name']=='text')
web = console_settings(policy)
print(json.dumps([web['file_page_items'],
                  web['until_return'], web['sample_decisions'], web['idle_minutes'], web['poll_ms'],
                  web['title_chars'], web['note_chars'], _fork.idle_seconds(), _contract.output_reserve(65536),
                  cfg['runtime']['session_workers'], cfg['llm']['num_batch'], arg['desc'],
                  _runner.policy.command.timeout_seconds, _pure.policy.tickets.title_chars,
                  policy.recall.candidates, policy.recall.checklists, policy.recall.query_chars,
                  SETTINGS["resident"]["fit_target_mib"], SETTINGS["resident"]["ubatch_size"],
                  cfg["todos"]["embedding_gpu_layers"], help_text,
                  _contract.output_reserve(8), _contract.output_reserve(0),
                  cfg["llm"]["context_length"], SETTINGS["warmup"]["options"]["num_ctx"],
                  budget["capacity"], budget["max_output_tokens"]]))
"""
            reply = subprocess.run([sys.executable, "-B", "-c", code], cwd=ROOT, capture_output=True,
                                   text=True, env=dict(os.environ, AI_NEW_DATA=temp, PYTHONUTF8="1"),
                                   timeout=hive_policy.policy.acceptance.startup_seconds)
            self.assertEqual(reply.returncode, 0, reply.stderr)
            notes = yaml.safe_load((ROOT/"ai_new/modules/agent/tickets/data/builtins.yaml").read_bytes())
            template = next(p["desc"] for p in notes["ticket_note"]["params"] if p["name"] == "text")
            tools = yaml.safe_load((ROOT/"ai_new/modules/agent_common/tools/data/builtins.yaml").read_bytes())
            timeout = next(p["desc"] for p in tools["exec"]["params"] if p["name"] == "timeout")
            self.assertIn("{command.timeout_seconds}", timeout)
            self.assertEqual(json.loads(reply.stdout), [19, False, 13, 7, 803, 41, 43, 420, 337, 11, 219,
                                                       timeout.replace("{command.timeout_seconds}", "67"),
                                                       67, 41, 37, 5, 617, 273, 112, 7,
                                                       template.replace("{tickets.history_note_chars}",
                                                                        str(settings["tickets"]["history_note_chars"])), 3, 0,
                                                       65536, 65536, 432100, 123400])
            for group, field in (("tickets", "title_chars"), ("tickets", "note_chars"),
                                 ("tickets", "history_note_chars"),
                                 ("storage", "log_gzip_min_bytes"), ("storage", "log_gzip_level"),
                                 ("console", "file_page_items"), ("recall", "candidates"), ("recall", "query_chars")):
                value = settings[group].pop(field)
                (directory / "platform-contract.yaml").write_text(yaml.safe_dump(platform), encoding="utf8")
                with self.assertRaisesRegex(ValueError, field):
                    hive_policy.load_policy(directory)
                settings[group][field] = value
            level = settings["storage"]["log_gzip_level"]
            settings["storage"]["log_gzip_level"] = 10
            (directory / "platform-contract.yaml").write_text(yaml.safe_dump(platform), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "log_gzip_level"):
                hive_policy.load_policy(directory)
            settings["storage"]["log_gzip_level"] = level
            (directory / "platform-contract.yaml").write_text(yaml.safe_dump(platform), encoding="utf8")
            for bad in (0, True, "60", -3):
                fork["settings"]["idle_minutes"] = bad
                (directory / "ticket-fork.yaml").write_text(yaml.safe_dump(fork), encoding="utf8")
                with self.assertRaisesRegex(ValueError, "idle_minutes"):
                    hive_policy.load_policy(directory)
