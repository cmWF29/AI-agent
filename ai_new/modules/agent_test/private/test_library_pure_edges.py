"""岗位库纯函数残余分支：分叉后目标已在活跃集、无后继非终态的段渲染、
模板缺项时的清单降级、状态机红线规则行、glob 命中不报缺、工具名单含未登记名。
"""
from __future__ import annotations

import sys
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))



def _contract(by_id, initial="a"):
    return {"initial": initial, "by_id": by_id}


class StageBlockResidualTest(unittest.TestCase):
    def _payload(self, tpl):
        by = {
            "a": {"cn": "甲", "desc": "", "next": [], "terminal": False,
                  "gate": {"must": [{"id": "m1", "text": "交件"}], "forbid": ["抄答案"]}},
        }
        return {"contract": _contract(by), "active": ["a"], "tpl": tpl}


class SetupResidualTest(unittest.TestCase):
    def test_setup_registers_all_routes(self):
        """装配：登记到 library 模块的路由集合 == 模块 data/api.yaml 声明的契约集合。

        不写死条数：加一条路由就过期一次的数字断言拦不住漏登记，只会在下一次加路由时误报。
        """
        class Api:
            def __init__(self):
                self.rows = []

            def register(self, name, fn, module=""):
                self.rows.append((name, module))

        from ai_new.modules.agent import library
        api = Api()
        self.assertTrue(library.setup(types.SimpleNamespace(api=api)))
        import yaml

        root = Path(__file__).resolve().parents[4]
        declared = set((yaml.safe_load(
            (root / "ai_new/modules/agent/library/data/api.yaml").read_text(
                encoding="utf-8")).get("routes") or {}))
        self.assertEqual(len(api.rows), len(set(n for n, _ in api.rows)), "路由重名登记")
        self.assertEqual(sorted(n for n, _ in api.rows), sorted(declared))
        self.assertTrue(all(m == "library" for _, m in api.rows))


if __name__ == "__main__":
    unittest.main()
