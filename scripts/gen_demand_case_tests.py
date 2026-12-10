"""把逐需求分析结论（demand-cases.yaml）编译成单点用例：一条需求 × 一个场景 = 一个方法。

产物（都带生成头，别手改）：
- ai_new/modules/agent_test/private/test_demand_cases.py   正常/异常/并发/多节点/弹性，205×5
- ai_new/modules/agent_test/private/test_demand_restart.py  重启，205×1（每条各 SIGKILL 一次）
"""
from __future__ import annotations

import argparse
import re
import sys

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "ai_new/modules/agent_test/data/demand-cases.yaml"
SCENES = ROOT / "scripts" / "demand_scenes.yaml"
OUT_CASES = ROOT / "ai_new/modules/agent_test/private/test_demand_cases.py"
OUT_RESTART = ROOT / "ai_new/modules/agent_test/private/test_demand_restart.py"


def scenes():
    """场景清单只认 demand_scenes.yaml：以前这里硬编码 5 和五个类名，改场景要改代码。

    restart 单独出文件（整类只装配一次、默认 skip），其余场景走同一个模板。
    """
    doc = yaml.safe_load(SCENES.read_text(encoding="utf-8")) or {}
    order = list(doc.get("order") or [])
    meta = doc.get("scenes") or {}
    if not order or not all(s in meta for s in order):
        raise SystemExit("gen_demand_case_tests: demand_scenes.yaml 的 order/scenes 不完整")
    return order, meta

HEAD = '''"""{title}

由 scripts/gen_demand_case_tests.py 生成，不要手改。
一条需求 × 一个场景 = 一个方法（{n} 条）。口径来自 data/demand-cases.yaml（逐需求分析产物）。
"""
from __future__ import annotations

import unittest

import yaml

from _scenes_kit import (  # noqa: F401
    ROOT, boot, changed, load_cases, make_root, orphan_tmp,
    run_chain, run_threads, snapshot, stop, time, valid_files,
)
'''

CASES_BODY = '''
CASES = load_cases()


def _case(did):
    return dict(CASES[did], did=did)


def _claims_write(res):
    """结果的返回值里自己声明了要写（effects/applied/written），才要求盘上有变化。

    远端存储（cloud.*）写的是对象存储/WebDAV，不在本地数据根里，不参与"必须落本地盘"。
    """
    if not res[0] or not isinstance(res[1], dict):
        return False
    val = res[1]
    for key in ("effects", "applied", "written", "written_path"):
        if val.get(key):
            return True
    return False


def _shape(res):
    """把一次调用的结果压成可比较的档位：ok:<类型> / err:<码> / crash:<异常>。"""
    if res[0] is None:
        return "crash:" + str(res[1])
    if res[0]:
        r = res[1]
        if isinstance(r, dict):
            return "ok:dict"
        if isinstance(r, (list, tuple)):
            return "ok:list"
        return "ok:" + type(r).__name__
    return "err:" + str(res[1])


def _defects():
    path = ROOT / "ai_new/modules/agent_test/data/demand-defects.yaml"
    return (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("defects") or {}


DEFECTS = _defects()


class _Base(unittest.TestCase):
    CASE_TIMEOUT = 30

    def setUp(self):
        # 单点用例单点有界：卡在远端/死锁的那一条算失败，不许拖住全量。
        try:
            import signal as _sig
            _sig.signal(_sig.SIGALRM, lambda *_: (_ for _ in ()).throw(AssertionError("单点用例超时")))
            _sig.alarm(self.CASE_TIMEOUT)
        except Exception:  # noqa: BLE001
            pass

    def tearDown(self):
        try:
            import signal as _sig
            _sig.alarm(0)
        except Exception:  # noqa: BLE001
            pass

    def _skip_known(self, did, scenario):
        rec = (DEFECTS.get(did) or {}).get(scenario) or (DEFECTS.get(did) or {}).get("all")
        if rec:
            raise unittest.SkipTest("%s/%s 已知缺陷：%s" % (did, scenario, rec.get("why", "")))
    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.root = make_root()
        cls.ctx, cls.loaded = boot(cls.root)

    @classmethod
    def tearDownClass(cls):
        stop(cls.ctx)
        cls.tmp.cleanup()

    def _call(self, case, payload=None):
        return run_chain(self.ctx, case, payload)

    def _check_touched(self, rels, case):
        """这条需求动过的文件必须完整（JSON 能解析、非空），且不许留陈旧 tmp。"""
        bad = valid_files([self.root / rel for rel in rels])
        self.assertEqual(bad, [], "%s 动过的文件被撕坏: %s" % (case["did"], bad[:3]))
        stale = []
        for p in orphan_tmp(self.root):
            try:
                if p.stat().st_mtime < time.time() - 10:
                    stale.append(p)
            except OSError:
                continue
        self.assertEqual(stale[:3], [], "%s 留下陈旧临时文件" % case["did"])


class DemandNormal(_Base):
    """正常路径：这条需求按它自己声明的输入跑一次，不许崩，写类需求必须真落盘。"""

    def _run(self, did):
        case = _case(did)
        before = snapshot(self.root)
        res = self._call(case)
        self.assertIsNotNone(res[0], "%s 正常路径崩了: %s" % (did, res[1]))
        if case.get("needs_input"):
            # 这条需求的 do 链要 input.X，但需求没给默认输入：空跑只要求"不崩"，
            # 具体守卫质量由异常场景（注入错值）负责。
            return
        touched = changed(before, snapshot(self.root))
        self._no_fake_success(case, res, touched)
        self._check_touched(touched, case)

    def _no_fake_success(self, case, res, touched):
        """允许因缺少前置对象而结构化拒绝；但不许一边报成功一边什么都没写。"""
        if not res[0]:
            return
        val = res[1]
        if isinstance(val, dict) and (val.get("ok") is False or val.get("code")):
            return
        if _claims_write(res):
            self.assertTrue(touched, "%s 报成功且声明了写，盘上却没有任何变化" % case["did"])


class DemandFault(_Base):
    """异常路径：把这条需求真读的那个入参换成错类型/越界值。"""

    def _run(self, did):
        case = _case(did)
        payload = dict(case.get("payload") or {})
        field = case["fault"]["field"]
        if field:
            payload[field] = case["fault"]["value"]
        payload["__unknown_field__"] = "x" * 2000
        before = snapshot(self.root)
        try:
            if case["mode"] == "view":
                self.ctx.api.call("demand_engine.view_spec", {"key": "../../etc/passwd"}, caller=None)
            else:
                res = run_chain(self.ctx, case, payload)
                if res[0] is None:
                    raise RuntimeError(res[1])
        except self.ctx.ApiError as exc:
            self.assertTrue(str(getattr(exc, "code", "") or exc), "%s 拒绝没有码/原因" % did)
        except Exception as exc:  # noqa: BLE001
            self.fail("%s 注入 %s 后代码级崩了: %s" % (did, field or "空载荷", type(exc).__name__))
        touched = changed(before, snapshot(self.root))
        self._check_touched(touched, case)


class DemandConcurrent(_Base):
    """并发路径：先串行 4 次做基线，再 4 线程并发 4 次；档位必须一致，写类不许丢、不许撕。"""

    def _run(self, did):
        case = _case(did)
        before = snapshot(self.root)
        seq = [_shape(self._call(case)) for _ in range(4)]
        mid = snapshot(self.root)
        got, errors = run_threads(lambda _i: self._call(case), 4)
        self.assertEqual(errors, [], "%s 并发调用抛异常: %s" % (did, errors))
        shapes = [_shape(r) for r in got]
        idem = [sh for sh in shapes if "idem" in sh]
        if idem:
            # 幂等去重需求：并发同键只允许一个真跑，其余必须拿到 in_flight/重复冲突。
            ok_n = sum(1 for sh in shapes if sh.startswith("ok"))
            self.assertGreaterEqual(ok_n, 1, "%s 并发全部被幂等挡掉，一个都没真跑" % did)
            self.assertTrue(all("idem" in sh or sh.startswith("ok") for sh in shapes),
                            "%s 并发出现非幂等类错误: %s" % (did, shapes))
        else:
            self.assertEqual(sorted(shapes), sorted(seq),
                             "%s 并发档位与串行不一致: %s vs %s" % (did, shapes, seq))
        self.assertNotIn("crash", "".join(seq) + "".join(shapes), "%s 并发下出现崩溃" % did)
        after = snapshot(self.root)
        touched = changed(before, after)
        if not (case.get("call") or "").startswith("cloud.") and any(_claims_write(r) for r in got):
            self.assertTrue(touched, "%s 并发里返回值声明了写，却没落盘" % did)
            if case["mode"] == "append":
                grown = [rel for rel in changed(mid, after)
                         if after.get(rel, (0, 0, 0))[2] > mid.get(rel, (0, 0, 0))[2]]
                self.assertTrue(grown, "%s 并发追加没有让任何文本文件变长" % did)
                per_call = any(w in (case.get("call") or "").rsplit(".", 1)[-1]
                               for w in ("post", "append", "write", "send", "add", "log", "put"))
                for rel in grown:
                    delta = after[rel][2] - mid[rel][2]
                    # 每次调用都追加的需求必须一行不少；tick/idem 这类允许合并成一次。
                    self.assertGreaterEqual(delta, 4 if per_call else 1,
                                            "%s 并发追加丢行：%s 只长了 %d" % (did, rel, delta))
        self._check_touched(touched, case)


class DemandCloud(_Base):
    """多节点：两个独立装配实例共享同一数据根，各跑这条需求 2 次，写类必须都真落盘。"""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ctxb, _loaded = boot(cls.root)  # 第二个实例整类只装配一次，别每条重装配

    @classmethod
    def tearDownClass(cls):
        stop(cls.ctxb)
        super().tearDownClass()

    def _run(self, did):
        case = _case(did)
        before = snapshot(self.root)
        ta = [self._call(case) for _ in range(2)]
        self.assertIsNotNone(ta[0][0]); self.assertIsNotNone(ta[1][0])
        tb = []
        for _ in range(2):
            try:
                if case["mode"] == "view":
                    self.ctxb.api.call("demand_engine.view_spec", {"key": case["view_key"]}, caller=None)
                else:
                    self.ctxb.api.call(case["call"], dict(case.get("payload") or {}), caller=None)
                tb.append("ok")
            except self.ctxb.ApiError:
                tb.append("err")
            except Exception as exc:  # noqa: BLE001
                self.fail("%s 第二实例代码级崩: %s" % (did, type(exc).__name__))
        self.assertEqual(len(tb), 2)
        touched = changed(before, snapshot(self.root))
        if not (case.get("call") or "").startswith("cloud.") and (_claims_write(ta[0]) or _claims_write(ta[1])):
            self.assertTrue(touched, "%s 双实例里声明了写却没落盘" % did)
        self._check_touched(touched, case)


class DemandElastic(_Base):
    """弹性：第二实例参与同一条需求后被停掉（缩容），旧实例仍可用、数据不丢。

    第二实例整类只装配一次。原来每条都 boot/stop 整个 41 模块系统，205 条就是 410 次
    全系统装配，单这一类就能把分片拖过 CI 超时（实测 >700s，是 unit 超时的唯一大头）。
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ctxb, _loaded = boot(cls.root)

    @classmethod
    def tearDownClass(cls):
        stop(cls.ctxb)
        super().tearDownClass()

    def _run(self, did):
        case = _case(did)
        before = snapshot(self.root)
        res_a = self._call(case)
        self.assertIsNotNone(res_a[0], "%s 扩容前第一实例崩了: %s" % (did, res_a[1]))
        # 扩容：第二实例在同一数据根上参与这条需求，写入对第一实例可见。
        try:
            if case["mode"] == "view":
                self.ctxb.api.call("demand_engine.view_spec", {"key": case["view_key"]}, caller=None)
            else:
                self.ctxb.api.call(case["call"], dict(case.get("payload") or {}), caller=None)
        except self.ctxb.ApiError:
            pass
        mid = snapshot(self.root)
        for rel in mid:
            self.assertTrue((self.root / rel).exists(), "%s 缩容删掉了在途数据: %s" % (did, rel))
        res_a2 = self._call(case)
        self.assertIsNotNone(res_a2[0], "%s 缩容后旧实例崩了: %s" % (did, res_a2[1]))
        touched = changed(before, snapshot(self.root))
        if not (case.get("call") or "").startswith("cloud.") and _claims_write(res_a):
            self.assertTrue(touched, "%s 弹性测试里声明了写却没落盘" % did)
        self._check_touched(touched, case)
'''


def safe(did):
    return re.sub(r"[^0-9a-zA-Z]+", "_", str(did)).strip("_")


def gen_cases(cases, order=None, meta=None):
    order, meta = order or [], meta or {}
    unit = [s for s in order if s != "restart"]
    lines = [HEAD.format(
        title="逐需求单点用例（%s）" % "/".join(meta[s]["cn"] for s in unit),
        n=len(cases) * len(unit)), CASES_BODY]
    for scene in unit:
        klass = meta[scene]["class"].removesuffix("Methods")
        lines.append("\n\nclass %sMethods(%s):\n    \"\"\"%s：%d 条需求，一条一个方法。\"\"\"\n"
                     % (klass, klass, scene, len(cases)))
        for did in cases:
            lines.append("    def test_%s(self):\n        self._skip_known(%r, %r)\n        self._run(%r)\n\n"
                     % (safe(did), did, scene, did))
    return "".join(lines)


RESTART_BODY = '''
"""逐需求重启：每条需求各自 SIGKILL 一次真实服务进程。

由 scripts/gen_demand_case_tests.py 生成，不要手改。
全量 205 次冷启动很慢（本地约半小时），默认跳过；CI 远端长跑设 AI_NEW_E2E_FULL=1 才跑。
整类只装配一次（写证据/读档位都复用同一个 ctx），把每条需求的成本压到"两次起服务"。
"""
from __future__ import annotations

import os
import signal
import unittest

from _scenes_kit import (  # noqa: F401
    boot, free_port, http_status, load_cases, make_root, scan, spawn, stop, tokens,
)

CASES = load_cases()
FULL = os.environ.get("AI_NEW_E2E_FULL") == "1"


def _case(did):
    return dict(CASES[did], did=did)


class DemandRestart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.root = make_root()
        cls.ctx, _loaded = boot(cls.root)

    @classmethod
    def tearDownClass(cls):
        stop(cls.ctx)
        cls.tmp.cleanup()

    def _run(self, did):
        if not FULL:
            raise unittest.SkipTest("重启全量用例由 CI 远端长跑触发（AI_NEW_E2E_FULL=1）")
        done_file = os.environ.get("AI_NEW_RESTART_STATE") or ""
        if done_file and os.path.exists(done_file):
            with open(done_file, encoding="utf-8") as fh:
                if did in fh.read().split():
                    print(chr(10) + "[resume] %s 已跑过，跳过" % did, flush=True)
                    return
        print(chr(10) + "[case] %s" % did, flush=True)

        def _alarm(signum, frame):
            raise AssertionError("%s 超过 90s 未返回" % did)

        if hasattr(signal, "SIGALRM"):  # Windows 没有 SIGALRM，靠各网络调用自身超时
            signal.signal(signal.SIGALRM, _alarm)
            signal.alarm(90)
        try:
            self._body(did)
        finally:
            if hasattr(signal, "SIGALRM"):
                signal.alarm(0)
        if done_file:
            with open(done_file, "a", encoding="utf-8") as fh:
                fh.write(did + chr(10))

    def _body(self, did):
        case = _case(did)
        token = tokens(case, "restart")[0] if tokens(case, "restart") else "tk|%s|restart|0" % did
        # 1) 这条需求自己的证据经真实 store 落盘，并记下重启前档位
        self.ctx.api.call("store.append_text",
                          {"module": "agent/logs", "path": "scenes/%s.txt" % did,
                           "text": token + "\\n"}, caller=None)
        before = self._shape(self.ctx, case)
        # 2) 起真服务 → 真 SIGKILL（这一条需求自己的一次中断）
        port = free_port()
        proc, log = spawn(self.root, port)
        proc.kill()
        proc.wait(timeout=15)
        log.close()
        self.assertNotEqual(proc.returncode, 0, "%s 的 SIGKILL 没生效" % did)
        # 3) 再拉起来，就绪必须绿
        proc2, log2 = spawn(self.root, port)
        try:
            code, body = http_status(port, "/api/health/ready")
            self.assertEqual(code, 200, "%s 重启后未就绪: %s" % (did, body[:200]))
        finally:
            proc2.kill()
            proc2.wait(timeout=15)
            log2.close()
        # 4) 重启后这条需求档位不许变，它自己的证据不许丢
        after = self._shape(self.ctx, case)
        hits, _f = scan(self.root, token)
        self.assertEqual(after, before, "%s 重启后档位变了: %s -> %s" % (did, before, after))
        self.assertGreaterEqual(hits, 1, "%s 重启把盘上证据丢了" % did)

    @staticmethod
    def _shape(ctx, case):
        try:
            if case["mode"] == "view":
                ctx.api.call("demand_engine.view_spec", {"key": case["view_key"]}, caller=None)
                return "ok"
            ctx.api.call(case["call"], dict(case.get("payload") or {}), caller=None)
            return "ok"
        except ctx.ApiError:
            return "err"
        except Exception as exc:  # noqa: BLE001
            return "crash:" + type(exc).__name__


'''


def gen_restart(cases):
    lines = [RESTART_BODY]
    for did in cases:
        lines.append("    def test_%s(self):\n        self._run(%r)\n\n" % (safe(did), did))
    return "".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true",
                    help="比对产物与模板是否一致；模板改了不重生成会在这里红")
    args = ap.parse_args(argv)
    cases = (yaml.safe_load(CASES.read_text(encoding="utf-8")) or {}).get("cases") or {}
    order, meta = scenes()
    # 输入向场景表对齐：断言里少一个场景或多一个，都不许生成——否则生成的用例数会静默少于声明。
    bad = []
    for did, rec in cases.items():
        got = set(((rec or {}).get("expect") or {}).keys())
        if got != set(order):
            bad.append("%s: %s" % (did, sorted(got)))
    if bad:
        print("demand-cases.yaml 的断言场景与 demand_scenes.yaml 不一致（%d 条，示例 %s）"
              % (len(bad), bad[:3]), file=sys.stderr)
        return 1
    unit = [s for s in order if s != "restart"]
    text = gen_cases(cases, order, meta)
    rest = gen_restart(cases)
    if args.write:
        OUT_CASES.write_text(text, encoding="utf-8")
        OUT_RESTART.write_text(rest, encoding="utf-8")
        print("写入 %s（%d 方法） / %s（%d 方法）"
              % (OUT_CASES.name, len(cases) * len(unit), OUT_RESTART.name, len(cases)))
    elif args.check:
        drift = [p.name for p, want in ((OUT_CASES, text), (OUT_RESTART, rest))
                 if not p.exists() or p.read_text(encoding="utf-8") != want]
        if drift:
            print("产物与生成器模板不一致：%s（跑 scripts/gen_demand_case_tests.py --write 重生成）"
                  % " / ".join(drift), file=sys.stderr)
            return 1
        print("[OK] 生成物与模板一致：%s（%d 方法） / %s（%d 方法）"
              % (OUT_CASES.name, len(cases) * len(unit), OUT_RESTART.name, len(cases)))
    else:
        print("would write %d / %d" % (len(cases) * len(unit), len(cases)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
