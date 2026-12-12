"""todo-write / todo-context 真实缺口回归：ops 顺序应用、index 寻址、done 布尔、
effects 写会话档、会话存在性前置校验、context 全量不截断。

不 mock 纯函数（路由层用假 ctx），覆盖正常 / 异常 / 越界跳过 / 空 ops 等分支。
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent import todos  # noqa: E402
from ai_new.modules.agent.todos.private import _pure  # noqa: E402


def _ctx(calls=None):
    ctx = mock.Mock()
    ctx.tools.has.return_value = True
    table = {
        "store.read": {"value": {"todo_tool_desc": "d", "todowrite_tip": "tip"}},
        "sessions.record_path": {"path": "agent/logs/s/demo.yaml"},
    }
    if calls is not None:
        table.update(calls)

    def _call(name, payload=None, caller=None):
        if name == "config.get":
            key = (payload or {}).get("key")
            if key == "todos.max_items":
                return {"value": 40}
            if key == "logs.paths":
                return {"value": {}}
            return {"value": None}
        if name in table:
            return table[name]
        raise KeyError(name)

    ctx.api.call.side_effect = _call
    return ctx


class ApplyOpsPureTest(unittest.TestCase):
    def _run(self, todos_, args, limit=40):
        return _pure.apply_ops({"todos": todos_, "limit": limit, "args": args, "tpl": {}})

    def test_ops_batch_applied_in_order(self):
        out = self._run(
            [{"id": "t1", "text": "甲", "status": "pending"}],
            {"ops": [
                {"action": "add", "text": "乙"},
                {"action": "update", "index": 0, "status": "done"},
                {"action": "remove", "index": 1},
            ]})
        self.assertTrue(out["ok"])
        self.assertEqual(out["action"], "ops")
        self.assertEqual(out["applied"], 3)
        self.assertEqual([x["text"] for x in out["todos"]], ["甲"])
        self.assertEqual(out["todos"][0]["status"], "done")
        self.assertTrue(out["todos"][0]["done"])
        self.assertEqual(out["skipped"], [])

    def test_ops_index_out_of_range_skipped_and_continue(self):
        out = self._run(
            [{"id": "t1", "text": "甲", "status": "pending"}],
            {"ops": [
                {"action": "update", "index": 99, "text": "改不到"},
                {"action": "add", "text": "丙"},
            ]})
        self.assertTrue(out["ok"])
        self.assertEqual([x["text"] for x in out["todos"]], ["甲", "丙"])
        self.assertEqual(len(out["skipped"]), 1)
        self.assertEqual(out["skipped"][0]["reason"], "out_of_range")
        self.assertEqual(out["skipped"][0]["index"], 99)

    def test_ops_id_missing_skipped_and_continue(self):
        out = self._run(
            [{"id": "t1", "text": "甲", "status": "pending"}],
            {"ops": [
                {"action": "remove", "id": "nope"},
                {"action": "add", "text": "丁"},
            ]})
        self.assertTrue(out["ok"])
        self.assertEqual([x["text"] for x in out["todos"]], ["甲", "丁"])
        self.assertEqual(out["skipped"][0]["reason"], "not_found")

    def test_ops_empty_is_no_change(self):
        out = self._run([{"id": "t1", "text": "甲", "status": "pending"}],
                        {"ops": []})
        # 空 ops 走默认 list 语义：无变更、不报错
        self.assertTrue(out["ok"])
        self.assertFalse(out["changed"])
        self.assertEqual(out["todos"][0]["id"], "t1")

    def test_done_boolean_default_and_explicit(self):
        added = self._run([], {"action": "add", "text": "甲"})
        self.assertFalse(added["todos"][0]["done"])
        done = self._run([], {"action": "add", "text": "乙", "done": True})
        self.assertEqual(done["todos"][0]["status"], "done")
        self.assertTrue(done["todos"][0]["done"])
        un_done = self._run(
            [{"id": "t1", "text": "甲", "status": "done"}],
            {"action": "update", "id": "t1", "done": False})
        self.assertEqual(un_done["todos"][0]["status"], "pending")
        self.assertFalse(un_done["todos"][0]["done"])

    def test_single_update_index_and_out_of_range(self):
        ok = self._run([{"id": "t1", "text": "甲", "status": "pending"}],
                       {"action": "update", "index": 0, "status": "done"})
        self.assertEqual(ok["todos"][0]["status"], "done")
        skipped = self._run([{"id": "t1", "text": "甲", "status": "pending"}],
                            {"action": "update", "index": 99, "text": "x"})
        self.assertTrue(skipped["ok"])
        self.assertFalse(skipped["changed"])
        self.assertEqual(skipped["skipped"][0]["reason"], "out_of_range")
        missing = self._run([{"id": "t1", "text": "甲", "status": "pending"}],
                            {"action": "update", "id": "nope"})
        self.assertFalse(missing["ok"])
        self.assertEqual(missing["code"], "not_found")
        self.assertEqual(missing["status"], 404)
        no_target = self._run([{"id": "t1", "text": "甲"}], {"action": "update"})
        self.assertEqual(no_target["code"], "bad_op")
        self.assertEqual(no_target["status"], 400)

    def test_single_remove_index_and_missing(self):
        ok = self._run([{"id": "t1", "text": "甲"}, {"id": "t2", "text": "乙"}],
                       {"action": "remove", "index": 0})
        self.assertEqual([x["id"] for x in ok["todos"]], ["t2"])
        skipped = self._run([{"id": "t1", "text": "甲"}],
                            {"action": "remove", "index": 7})
        self.assertTrue(skipped["ok"])
        self.assertEqual(len(skipped["todos"]), 1)
        missing = self._run([{"id": "t1", "text": "甲"}],
                            {"action": "remove", "id": "nope"})
        self.assertEqual(missing["code"], "not_found")
        self.assertEqual(missing["status"], 404)

    def test_unknown_action_is_bad_op_400(self):
        out = self._run([], {"action": "explode"})
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "bad_op")
        self.assertEqual(out["status"], 400)

    def test_norm_none_unlimited_but_zero_hard_cap(self):
        rows = [{"text": "t%d" % i} for i in range(3)]
        self.assertEqual(len(_pure._norm(rows, None)), 3)
        self.assertEqual(len(_pure._norm(rows, 0)), 0)

    def test_context_returns_all_items_without_limit(self):
        rows = [{"id": "t%d" % i, "text": "待办%d" % i, "status": "pending"}
                for i in range(41)]
        out = _pure.context({"todos": rows, "tpl": {}})
        self.assertEqual(out["counts"]["total"], 41)
        self.assertEqual(out["open"], 41)  # 公共契约：open/done 为整数计数（P3 锁定）
        self.assertEqual(out["done"], 0)
        self.assertIn("待办40", out["message"]["content"])


class RouteApplyTest(unittest.TestCase):
    def test_changed_add_emits_session_patch_and_effects(self):
        ctx = _ctx()
        out = todos._route_apply(ctx, {
            "todos": [{"id": "t1", "text": "甲", "status": "pending"}],
            "args": {"action": "add", "text": "乙"}})
        self.assertTrue(out["ok"])
        self.assertIn("session_patch", out)
        self.assertEqual(len(out["session_patch"]["todos"]), 2)
        self.assertEqual(len(out["effects"]), 1)
        eff = out["effects"][0]
        self.assertEqual(eff["kind"], "write")
        self.assertEqual(eff["module"], "agent/logs")
        self.assertEqual(eff["via"], "session_patch")
        self.assertEqual(eff["patch"]["todos"], out["todos"])
        self.assertEqual(out["tip"], "tip")

    def test_list_change_has_no_patch_or_effects(self):
        ctx = _ctx()
        out = todos._route_apply(ctx, {
            "todos": [{"id": "t1", "text": "甲", "status": "done"}],
            "args": {"action": "list"}})
        self.assertTrue(out["ok"])
        self.assertNotIn("session_patch", out)
        self.assertNotIn("effects", out)

    def test_missing_session_returns_not_found_404(self):
        ctx = _ctx({"store.read": {"value": None}})
        out = todos._route_apply(ctx, {
            "args": {"session": "missing-x", "action": "list"}})
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "not_found")
        self.assertEqual(out["status"], 404)
        self.assertNotIn("session_patch", out)

    def test_existing_session_proceeds(self):
        ctx = _ctx({"store.read": {"value": {"todos": []}}})
        out = todos._route_apply(ctx, {
            "args": {"session": "demo", "action": "list"},
            "todos": []})
        self.assertTrue(out["ok"])
        names = [c.args[0] for c in ctx.api.call.call_args_list]
        self.assertIn("sessions.record_path", names)

    def test_context_route_does_not_read_config_limit(self):
        ctx = _ctx()
        with mock.patch.object(todos._pure, "context", return_value={"message": None}) as c:
            out = todos._route_context(ctx, {"todos": []})
        self.assertEqual(out, {"message": None})
        c.assert_called_once()
        self.assertNotIn("limit", c.call_args.args[0])
        names = [c.args[0] for c in ctx.api.call.call_args_list]
        self.assertNotIn("config.get", names)


class ConcurrencyAndRecoveryTest(unittest.TestCase):
    def test_batch_ops_threads_no_crosstalk(self):
        """纯函数批量应用无共享可变状态：16 线程并发各自独立 payload 不串表。"""
        import threading
        base = [{"id": "t1", "text": "甲", "status": "pending"}]
        results = []
        lock = threading.Lock()

        def worker(i):
            payload = {"todos": [dict(x) for x in base], "limit": 40, "tpl": {},
                       "args": {"ops": [
                           {"action": "add", "text": "w%d" % i},
                           {"action": "update", "index": 0, "status": "done"}]}}
            out = _pure.apply_ops(payload)
            with lock:
                results.append((i, out))

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(16)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(len(results), 16)
        for i, out in results:
            self.assertTrue(out["ok"])
            self.assertEqual(out["todos"][0]["status"], "done")
            self.assertTrue(out["todos"][0]["done"])
            self.assertEqual(out["todos"][1]["text"], "w%d" % i)

    def test_missing_session_short_circuits_without_apply(self):
        """中断/异常恢复：会话档缺失时 404 且不调用 apply_ops，杜绝静默建空表。"""
        ctx = _ctx({"store.read": {"value": None}})
        with mock.patch.object(todos._pure, "apply_ops") as apply_mock:
            out = todos._route_apply(
                ctx, {"args": {"session": "gone", "action": "add", "text": "z"}})
        self.assertEqual(out["code"], "not_found")
        self.assertEqual(out["status"], 404)
        apply_mock.assert_not_called()

    def test_recovery_after_missing_session_then_valid_call(self):
        """恢复路径：首次缺失 404，会话档恢复存在后同一动作可正常应用。"""
        ctx = _ctx({"store.read": {"value": None}})
        first = todos._route_apply(ctx, {"args": {"session": "s", "action": "list"}})
        self.assertEqual(first["code"], "not_found")
        ctx.api.call.side_effect = None
        table = {
            "config.get": {"value": 40},
            "store.read": {"value": {"todo_tool_desc": "d", "todowrite_tip": "tip"}},
            "sessions.record_path": {"path": "agent/logs/s/demo.yaml"},
        }

        def _call(name, payload=None, caller=None):
            if name == "config.get":
                return {"value": 40}
            return table.get(name, {"value": None})

        ctx.api.call.side_effect = _call
        second = todos._route_apply(
            ctx, {"args": {"session": "s", "action": "list"}, "todos": []})
        self.assertTrue(second["ok"])


if __name__ == "__main__":
    unittest.main()
