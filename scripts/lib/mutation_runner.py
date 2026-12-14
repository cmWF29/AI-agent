"""Collect unittest facts in the isolated mutation process."""
import ast
import json
import sys
import traceback
import unittest
from pathlib import Path


class Result(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.passed = []
        self.events = []

    def startTest(self, test):
        super().startTest(test)
        self.ids.append(test.id())

    def addSuccess(self, test):
        self.passed.append(test.id())

    def capture(self, test, err):
        kind, exc, tb = err
        frames = []
        for frame in traceback.extract_tb(tb):
            path = Path(frame.filename).resolve()
            if path.is_relative_to(Path(unittest.__file__).parent):
                continue
            frames.append({'file': str(path.relative_to(Path.cwd())) if
                           path.is_relative_to(Path.cwd()) else str(path),
                           'line': frame.lineno, 'func': frame.name, 'source': frame.line})
        self.events.append({'id': test.id(), 'frames': frames,
                            'assertion': issubclass(kind, AssertionError),
                            'exception': f'{kind.__name__}: {exc}'})

    def addFailure(self, test, err):
        self.capture(test, err)
        super().addFailure(test, err)

    def addError(self, test, err):
        self.capture(test, err)
        super().addError(test, err)


def collect(identity):
    sys.path.insert(0, str(Path.cwd()))
    module, cls, method = identity.split('.')
    source = Path(module + '.py').read_text(encoding='utf-8')
    tree = ast.parse(source)
    assertions = []

    def scan(node):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            return
        if isinstance(node, ast.Assert) or (
                isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr.startswith(('assert', 'fail'))):
            assertions.append({'line': node.lineno, 'end': node.end_lineno,
                               'source': ast.get_source_segment(source, node)})
        for child in ast.iter_child_nodes(node):
            scan(child)

    for klass in tree.body:
        if isinstance(klass, ast.ClassDef) and klass.name == cls:
            for fn in klass.body:
                if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) and fn.name == method:
                    for stmt in fn.body:
                        scan(stmt)
    # Import directly so loader synthesis of _FailedTest cannot masquerade as the requested case.
    __import__(module)
    suite = unittest.defaultTestLoader.loadTestsFromName(identity)
    result = Result()
    suite.run(result)
    return int(not result.wasSuccessful()), {
        'ids': result.ids, 'passed': result.passed, 'ran': result.testsRun,
        'skips': len(result.skipped) + len(result.expectedFailures),
        'failures': result.events, 'assertions': assertions}


if __name__ == '__main__':
    test_id, dest = sys.argv[1:]
    try:
        status, data = collect(test_id)
    except (ImportError, SyntaxError) as exc:
        status = 2
        data = {'error': 'syntax-error' if isinstance(exc, SyntaxError) else 'import-error',
                'detail': str(exc)}
    Path(dest).write_text(json.dumps(data, ensure_ascii=False), encoding='utf8')
    sys.exit(status)
