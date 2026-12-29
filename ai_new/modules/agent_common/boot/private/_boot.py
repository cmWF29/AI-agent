"""Assemble the runtime from the module dependency graph and run startup demands."""
from __future__ import annotations

from contextlib import ExitStack
import importlib
import threading
import yaml
import os
import sys
import time
import traceback
from pathlib import Path


from ._context import Context
from ._graph import plan as _scan
from ._release import sync_root

MODULES_ROOT = Path(__file__).resolve().parents[3]   # ai_new/modules
ROOT_DIR = MODULES_ROOT.parents[1]                   # 项目根


def _profile(name="agent"):
    """装配用哪些模块组：读 data/profiles.yaml，不写在代码里。

    组只是目录，不是层级：`agent` 跑系统，`agent_test` 跑验收，同一个扫描器。
    """
    path = Path(__file__).resolve().parents[1] / "data" / "profiles.yaml"
    external = os.environ.get("AI_NEW_DATA")
    if external:
        path = Path(external) / "agent_common" / "boot" / "profiles.yaml"
    record = {}
    if path.is_file():
        record = yaml.safe_load(path.read_text(encoding="utf-8")).get("profiles") or {}
    return [MODULES_ROOT / group for group in (record.get(name) or ["agent_common", "agent"])]


def _start_demands():
    """启动期要跑的需求写在数据里；组合根只按名字触发，不内置任何业务链。"""
    path = Path(__file__).resolve().parents[1] / "data" / "profiles.yaml"
    external = os.environ.get("AI_NEW_DATA")
    if external:
        path = Path(external) / "agent_common" / "boot" / "profiles.yaml"
    record = {}
    if path.is_file():
        record = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return [str(x) for x in (record.get("start_demands") or []) if x]


def _demands_dir():
    """需求数据在 demand_engine 模块自己的 data 下；扫描器用它算需求接线图。"""
    base = MODULES_ROOT / "agent_common" / "demand_engine" / "data"
    external = os.environ.get("AI_NEW_DATA")
    return Path(external) / "agent_common" / "demand_engine" if external else base


def _plan(module_dirs=None):
    """扫描装配 DAG，返回计划（roots / order / edges / reasons / warnings / packages）。"""
    dirs = module_dirs or _profile()
    return _scan(dirs, data_dir=_demands_dir())

def _shutdown(ctx):
    """A partially assembled node must also release its listener and worker pools."""
    with ExitStack() as cleanup:
        api = getattr(ctx, "api", None)
        if hasattr(api, "shutdown"):
            cleanup.callback(api.shutdown)
        cluster = getattr(ctx, "cluster", None)
        if cluster is not None and cluster._started:
            cleanup.callback(cluster.shutdown)
        elif getattr(ctx, "runtime", None) is not None:
            cleanup.callback(ctx.runtime.shutdown)
        server = getattr(ctx, "http", None)
        if server is not None:
            cleanup.callback(server.server_close)
            thread = getattr(server, "_serving_thread", None)
            if thread is not None and thread.is_alive():
                cleanup.callback(server.shutdown)


def _build(ctx, module_dirs=None, start_phase=True):
    try:
        return _assemble(ctx, module_dirs, start_phase)
    except BaseException:
        try:
            _shutdown(ctx)
        except Exception:
            traceback.print_exc()
        raise


def _assemble(ctx, module_dirs=None, start_phase=True):
    """按扫描出来的顺序装配所有模块，返回已装配模块名列表。

    ``start_phase=False`` 只跑 setup 段：不起常驻服务、不拉后台线程/定时器/
    续跑需求，装配完即返回。烟测等"纯装配"场景用它，避免后台线程拖住进程退出。
    """
    result = _plan(module_dirs)
    if result["cycle"]:
        raise RuntimeError("模块装配依赖成环，无法排序: %s"
                           % " -> ".join(result["cycle"]))
    packages = result["packages"]
    loaded = []
    timings = []
    for name in result["order"]:
        started_at = time.perf_counter()
        module = importlib.import_module(packages[name])
        module.setup(ctx)
        ctx.loaded[name] = module
        loaded.append(name)
        timings.append({"module": name, "ms": round((time.perf_counter() - started_at) * 1000, 2)})

    if "api" in loaded:
        ctx.api.bind_contracts()
    if not start_phase:
        return loaded

    started = []
    for name in loaded:
        starter = getattr(ctx.loaded[name], "start", None)
        if callable(starter):
            starter(ctx)
            started.append(name)

    for demand in _start_demands():
        try:
            ctx.demand_engine.run_callable(demand, {})
        except Exception:  # noqa: BLE001 —— 启动期需求失败只记 stderr，不掀翻装配
            traceback.print_exc()
    return loaded


def main(argv=None):
    root = ROOT_DIR
    if argv:
        import argparse
        parser = argparse.ArgumentParser(allow_abbrev=False)
        parser.add_argument("--check-artifacts", action="store_true",
                            help="Check artifact access as the storage service account without starting or writing.")
        if parser.parse_args(argv).check_artifacts:
            from . import _preflight
            return _preflight.run(Context(root), MODULES_ROOT / "agent_common")
    external = os.environ.get("AI_NEW_DATA")
    if external:
        sync_root(Path(external), root)
    ctx = Context(root)
    try:
        _build(ctx)
        _await_serve(ctx)
        if getattr(ctx, "restarting", False):
            os.execv(sys.executable, [sys.executable, *sys.orig_argv[1:]])
        return 0
    except Exception:
        # 组合根不做"记录失败"这种业务，失败就原样打到 stderr 让进程退出码说话
        traceback.print_exc()
        return 1


def _await_serve(ctx):
    """常驻模式：装配完成后主线程驻留，直到收到终止信号。

    HTTP 服务跑在非 daemon 后台线程。若 main 直接返回，主线程结束会触发解释器
    关闭序列：atexit 先把各桥接线程池关闭，后台线程随后接到的请求再向已关闭的
    执行器提交任务，就抛 "cannot schedule new futures after interpreter
    shutdown"。主线程驻留才能让解释器保持存活；收到 SIGINT/SIGTERM 后再优雅
    关停服务。
    """
    server = getattr(ctx, "http", None)
    if server is None:
        return
    stopped = threading.Event()

    def _stop(signum, frame):  # noqa: ARG001 —— 信号处理器签名固定
        stopped.set()

    # 信号档位按 OS 收口到 plat：POSIX 注册 SIGINT/SIGTERM；Windows 只注册
    # SIGINT（SIGTERM 经 TerminateProcess 直达进程，不跑 Python 处理器）。
    def request_restart():
        ctx.restarting = True
        stopped.set()

    ctx.request_restart = request_restart
    try:
        ctx.install_stop_handler(_stop)
        stopped.wait()
    finally:
        _shutdown(ctx)
