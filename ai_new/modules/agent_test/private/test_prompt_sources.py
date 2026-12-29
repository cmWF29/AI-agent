"""Enforce provenance without interpreting the model's choices or runtime evidence."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import yaml

from _prompt_fixture import MODULES
from _text_gate import SourceGraph, bindings, sources, surfaces, template_errors


class ModelText(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = SourceGraph(sources(MODULES.parents[1]), surfaces(MODULES))

    def test_production_text(self):
        self.assertTrue(self.graph.handlers, "No tool handlers discovered")
        self.assertTrue(self.graph.routes, "No demand routes discovered")
        self.assertEqual({name for name in self.graph.routes
                          if not self.graph.tool_routes.get(name, set()) - {None}}, set())
        issues = sorted(set(self.graph.check()))
        self.assertFalse(issues, "\n".join(issues))

    def test_template_contracts(self):
        issues = sorted(set(bindings(self.graph, MODULES)))
        self.assertFalse(issues, "\n".join(issues))

    def test_selector_variables_are_checked_at_each_substitution(self):
        prompts = MODULES / "agent/todos/data/prompts.yaml"
        read = Path.read_bytes
        data = yaml.safe_load(read(prompts))
        keys = ("selector", "selector_operations", "selector_notes", "selector_memory", "selector_source", "selector_source_id",
                "selector_range", "selector_range_id", "selector_merge",
                "selector_direct", "selector_delegated", "selector_repeat", "selector_protocol",
                "selector_rejected", "selector_interrupted", "rejected_tools", "selector_argument",
                "selector_failure", "selector_unknown", "selector_memory_record")
        for key in keys:
            data["recall"][key] += " $typo"
        changed = yaml.safe_dump(data).encode()
        with patch.object(Path, "read_bytes", lambda path: changed if path == prompts else read(path)):
            issues = "\n".join(bindings(self.graph, MODULES))
        for key in keys:
            self.assertIn("recall." + key + " ", issues)

    def test_new_paths(self):
        cases = (
            "payload = {'content': 'Retry'}",
            "payload = dict(description='New label')",
            "payload = dict(description='\\u4e2d')",
            "def fmt(x): return x\ncontent = fmt('Choose one first')",
            "content = t.text('library', 'abc', var='You must act')",
            "holder = {'phrase': 'An instruction'}\ncontent = holder['phrase']",
            "key = 'content'\npayload[key] = 'Inline guidance'",
            "key = 'prompt'\npayload = {key: 'Inline guidance'}",
            "first = 'content'\nkey = first\npayload[key] = 'Alias leak'",
            "def new(v='Fallback'): return dict(content=v)",
            "x = Namespace(msg='Hidden label')\ncontent = x.msg",
            "part = 'Wait here'\nmessage = {'content': part}",
            "labels = ['Retry']\ncontent = labels[0]",
            "def new(index): return dict(content=f'Practice {index}')",
            "def new():\n lines = []\n lines.extend(['Recall guidance'])\n return '\\n'.join(lines)",
            "def new():\n entries = []\n entries.append('Recall guidance')\n return '\\n'.join(entries)",
            "def new():\n text = []\n text.append('Archive results')\n return text",
            "def new(record): return clip('Receipts: ' + record['input'], limit)\ncontent=new(data)",
            "def new(record): return f'Look up {record}'",
            "def run(): raise ValueError('Bad field')\nctx.tools.install('x', action=run)",
            "def run(): return dict(error='Bad field')\nctx.tools.install('x', action=run)",
            "def run(): raise RuntimeError('Tool failed')\nctx.api.register('x.run', run)",
        )
        for source in cases:
            with self.subTest(source=source):
                graph = SourceGraph([(Path("new/path/plugin.py"), source)], {"x.run"})
                self.assertTrue(list(graph.check()), source)

    def test_message_field_bindings(self):
        path = Path("new/handler.py")
        cases = (
            "def build():\n    phrase, color = VALUE, 'Other data'\n    return {'content': phrase}",
            "source = ('Other data', [VALUE, 0])\n_, [phrase, count] = source\ncontent = phrase",
            "def split(): return 'Other data', VALUE\n_, prompt = split()",
            "first, *rest, line = ('Other data', 0, VALUE)\ncontent = line",
            "first, *words = ('Other data', VALUE, 'Other data')\ncontent = words[0]",
            "record = {}\nrecord['content'], tag = [VALUE, 'Other data']",
            "msg = dict([('content', VALUE), ('meta', 'Other data')])",
            "tag = 'prompt'\npair = (tag, VALUE)\nrows = (pair,)\nmsg = dict(rows)",
            "msg = dict(('description', VALUE) for row in records)",
            "msg = {}\nmsg.update([['content', VALUE]])",
            "msg = {}\nmsg.update([('payload', VALUE)])\ncontent = msg['payload']",
            "for tag, entry in [('Other data', VALUE)]:\n    content = entry",
            "rows = [('Other data', VALUE)]\nfor tag, entry in rows:\n    content = entry",
            "rows = [('x', user['input']), *[('y', VALUE)]]\nfor tag, entry in rows:\n    content = entry",
            "rows = [('x', user['input'])] + [('y', VALUE)]\nfor tag, entry in rows:\n    content = entry",
            "rows = [('x', user['input']), make_pair(VALUE)]\nfor tag, entry in rows:\n    content = entry",
            "rows = [('x', user['input'])]\nrows.append(('y', VALUE))\nfor k, v in rows:\n    content = v",
            "for tag, data in {VALUE: 'Other data'}.items():\n    content = tag",
            "data = dict(zip([VALUE], ['Other data']))\nfor k, v in data.items():\n    content = k",
            "data = dict(zip(['Other data'], [VALUE]))\nfor k, v in data.items():\n    content = v",
            "data = {VALUE: 'Other data'} if ready else records\nfor k, v in data.items():\n    content = k",
            "data = dict([(VALUE, 'Other data')] + records)\nfor k, v in data.items():\n    content = k",
            "data = records | {VALUE: 'Other data'}\nfor k, v in data.items():\n    content = k",
            "names = ['meta', 'content']\ndata = dict(zip(names, ['Other data', VALUE]))",
            "rows = [('meta', 'Other data'), *[('content', VALUE)]]\ndata = dict(rows)",
            "data = dict([('payload', VALUE)])\ncontent = data['payload']",
            "msg = {}\nmsg.setdefault('content', VALUE)",
            "msg = {}\nkey = 'description'\nmsg.setdefault(key, VALUE)",
            "data = {}\ndata.setdefault('payload', VALUE)\ncontent = data.get('payload')",
        )
        for sample in cases:
            for value in ("'Review this change'", "'Retry'", "user['input']", "receipt.get('text')",
                          "module_text('agent/tickets', 'result')"):
                with self.subTest(sample=sample, value=value):
                    source = sample.replace("VALUE", value)
                    issues = list(SourceGraph([(path, source)]).check())
                    if value.startswith("'"):
                        line = sample[:sample.index("VALUE")].count("\n") + 1
                        self.assertEqual(len(issues), 1, issues)
                        self.assertTrue(issues[0].startswith(f"{path}:{line}: "), issues)
                        self.assertTrue(issues[0].endswith(value), issues)
                    else:
                        self.assertEqual(issues, [])

    def test_nested_declaration_discovery(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "demands"
            folder.mkdir()
            (root / "builtins.yaml").write_text("entry: {demand: z}", encoding="utf8")
            (folder / "a.yaml").write_text("how: {do: [{call: x.run}]}", encoding="utf8")
            (folder / "z.yaml").write_text(
                "how: {do: [{call: demand_engine.run, with: {id: {lit: a}}}]}", encoding="utf8")
            routes = surfaces(root)
        self.assertIn("x.run", routes)
        source = "def run(): raise ValueError('Tool failed')\nroutes=[('x.run', run)]"
        self.assertTrue(list(SourceGraph([(Path("new.py"), source)], routes).check()))

    def test_receipt_and_memory_mutations(self):
        cases = (
            ("def rows(): yield 'Do not rely on that receipt'\n"
             "text('memory', 'summary', rows=', '.join(rows()))", "Do not rely on that receipt"),
            ("def rows(): yield from ('Old result',)\n"
             "text('memory', 'summary', rows=', '.join(r for r in rows()))", "Old result"),
            ("def run(): return dict(result, extra='Could not save activity')\n"
             "ctx.tools.install('x', action=run)", "Could not save activity"),
            ("def run():\n extra = {}\n extra['key'] = [{'nested': 'Hidden receipt text'}]\n"
             " return dict(result, **extra)\nctx.tools.install('x', action=run)", "Hidden receipt text"),
            ("def run():\n row = {}\n row.update(other='Hidden hint')\n"
             " return {**row}\nctx.tools.install('x', action=run)", "Hidden hint"),
            ("rows = [{'phrase': 'Read this first'}]\n"
             "content = ''.join(row['phrase'] for row in rows)", "Read this first"),
            ("result = 'Succeeded' if event else 'Aborted'\n"
             "contract.text('x', 'state', status=result)", "Aborted"),
            ("def outcome(ok): return 'Succeeded' if ok else 'Aborted'\n"
             "contract.text('x', 'state', status=outcome(event))", "Succeeded"),
            ("text('x', 'state', status=record.get('status', 'unknown'))", "unknown"),
        )
        for source, phrase in cases:
            with self.subTest(source=source):
                graph = SourceGraph([(Path("new/plugin.py"), source)])
                self.assertIn(phrase, "\n".join(graph.check()))

    def test_cross_module_values_and_scripts(self):
        files = [
            (Path("new/catalog.py"), "tag='New tag'\ndef wrap(v): return v"),
            (Path("new/run.py"), "from .catalog import tag, wrap\n"
                                 "content = wrap('Bad prompt') + tag\npath = 'scripts/tool.py'"),
            (Path("scripts/tool.py"), "print('Model sees this',file=sys.stderr)"),
        ]
        issues = "\n".join(SourceGraph(files).check())
        for text in ("New tag", "Bad prompt", "Model sees this"):
            self.assertIn(text, issues)

    def test_protocol_and_dynamic_evidence(self):
        source = """
logger.warning('Internal log message')
def diagnostic(): raise ValueError('Internal status only')
def error_pair(): return 'traversal', module_text('x', 'bad_path')
def run():
    issue = error_pair()
    return dict(code=issue[0], error=issue[1], role='tool', name='reader',
                result=[dict(type='text', text=data)])
ctx.tools.install('x', action=run)
def new(payload):
    return dict(role='user', content=payload['content'], code='invalid_argument',
                label=contract.text('section', 'key', user=payload['text']))
"""
        self.assertEqual(list(SourceGraph([(Path("new.py"), source)]).check()), [])

    def test_template_mutations(self):
        for text in ("", "Missing $other", "$", None):
            self.assertTrue(list(template_errors("test", text, {"field"})))
        self.assertFalse(list(template_errors("test", "$field", {"field"})))
        for text in ("contract.text('absent', 'key')", "contract.text('recall', 'missing')",
                     "contract.annotated('recall','memory_step', set(), wrong=runtime)",
                     "module_text(owner, 'key')"):
            with self.subTest(call=text):
                graph = SourceGraph([(Path("new.py"), text)])
                self.assertTrue(list(bindings(graph, MODULES)))
