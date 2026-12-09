"""每条需求的场景级回归：坏输入、并发一致、重启一致。

为什么这三条要按需求逐条跑，而不是抽样几条：
需求是"这个点上必须发生什么"的承诺，承诺在坏路上塌了，正常路的绿就是假的。
但 205 条需求 × 6 个场景，不可能每条都手写一套；能通用的就通用到底——

- 坏输入：同一条需求喂垃圾字段、错类型，引擎只许两种反应：结构化拒绝，或者照常跑完。
  绝不许冒出 TypeError / KeyError 这种"代码自己都没想清楚"的异常。
- 并发一致：同一需求并发跑四份，四份的调用序列必须一模一样。
  查的不是吞吐，是"有没有藏在模块级/类级的可变状态"。
- 重启一致：同一个事件先让引擎 A 跑一遍，再用全新引擎 B 跑一遍，调用序列必须相同。
  查的是"行为有没有依赖进程内残留状态"。

这三条都按需求 id 逐条断言（subTest），失败时能直接点出是哪条需求。
"""
import sys
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from test_demands import (  # noqa: E402
    _Api, _Ctx, _Storage, _cases, all_expected, load_all,
)
from ai_new.modules.agent_common.demand_engine.private import _engine  # noqa: E402


def _bad_input(rec):
    """按需求自己的 given.input 造坏输入：原有键改成怪类型，再塞未知键。"""
    given = (rec.get("expect") or {}).get("given") or {}
    src = dict(given.get("input") or {})
    weird = {}
    for idx, key in enumerate(list(src.keys())):
        weird[key] = ["wrong-type", None, {"nested": True}][idx % 3]
    weird["__unknown_field__"] = "x" * 300
    return weird


def _bad_event(rec):
    given = (rec.get("expect") or {}).get("given") or {}
    src = dict(given.get("event") or {})
    weird = {}
    for idx, key in enumerate(list(src.keys())):
        weird[key] = [None, ["wrong-type"], 0][idx % 3]
    weird["__unknown_field__"] = {"deep": [1, 2, 3]}
    return weird


def _fire(rec, api=None):
    """按需求类型真投一次；返回 (fired_routes, results)。"""
    api = api or _Api(all_expected())
    ctx = _Ctx(api, _Storage())
    engine = _engine.Engine(ctx)
    given = (rec.get("expect") or {}).get("given") or {}
    if rec.get("callable"):
        engine.run_callable(rec.get("id"), given.get("input") or {})
        results = []
    else:
        results = engine.dispatch(given.get("on"), given.get("event") or {})
    return [c["route"] for c in api.calls], results


class FaultTest(unittest.TestCase):
    def test_every_demand_survives_bad_input(self):
        """每条需求都喂一遍坏输入：结构化拒绝可以，代码级异常不行。"""
        for rec in load_all():
            with self.subTest(demand=rec["id"]):
                bad = _bad_input(rec) if rec.get("callable") else _bad_event(rec)
                try:
                    if rec.get("callable"):
                        _engine.Engine(_Ctx(_Api(all_expected()), _Storage())).run_callable(
                            rec.get("id"), bad)
                    else:
                        given = (rec.get("expect") or {}).get("given") or {}
                        _engine.Engine(_Ctx(_Api(all_expected()), _Storage())).dispatch(
                            given.get("on"), bad)
                except _Ctx.ApiError:
                    pass  # 结构化拒绝：合法反应
                except Exception as exc:  # noqa: BLE001
                    self.fail("%s 遇到坏输入抛出代码级异常 %s: %s"
                              % (rec["id"], type(exc).__name__, exc))


class ConcurrentTest(unittest.TestCase):
    def test_every_demand_is_deterministic_under_parallel_runs(self):
        """同一需求并发跑四份：四份调用序列必须一致（不许有共享可变状态）。"""
        for rec in load_all():
            with self.subTest(demand=rec["id"]):
                seen = []
                errors = []

                def run():
                    try:
                        seen.append(_fire(rec)[0])
                    except Exception as exc:  # noqa: BLE001
                        errors.append("%s: %s" % (type(exc).__name__, exc))

                threads = [threading.Thread(target=run) for _ in range(4)]
                for t in threads:
                    t.start()
                for t in threads:
                    t.join()
                self.assertEqual(errors, [], "%s 并发执行出错: %s" % (rec["id"], errors))
                self.assertEqual(len(seen), 4, "%s 并发只有 %d 份跑完" % (rec["id"], len(seen)))
                self.assertTrue(all(s == seen[0] for s in seen),
                                "%s 并发四份结果不一致: %s" % (rec["id"], seen))


class RestartTest(unittest.TestCase):
    def test_every_demand_behaves_identically_after_engine_rebuild(self):
        """全新引擎重跑同一事件：调用序列必须一致（行为不许依赖进程内残留）。"""
        for rec in load_all():
            with self.subTest(demand=rec["id"]):
                first = _fire(rec)[0]
                second = _fire(rec)[0]
                self.assertEqual(first, second,
                                 "%s 重建引擎后行为变了：%s vs %s" % (rec["id"], first, second))


class DeclarationTest(unittest.TestCase):
    def test_cases_are_readable_for_every_demand(self):
        """每条需求至少有一组 given/calls 可执行：没有可执行声明的需求等于没承诺。"""
        empty = [rec["id"] for rec in load_all() if not any(True for _ in _cases(rec))]
        self.assertEqual(empty, [], "这些需求没有可执行的 expect 组: %s" % empty)


if __name__ == "__main__":
    unittest.main()
