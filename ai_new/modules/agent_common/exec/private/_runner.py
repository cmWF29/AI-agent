"""进程执行：起进程、喂输入、收输出，超时与打断都能停。

异步核心走 ``asyncio.create_subprocess_exec``：stdout/stderr 由协程逐行泵出，
等待子进程期间挂起事件循环而不占线程；另留同步壳桥接到进程级事件循环，
供同步内部调用与兼容路径使用。
"""
from __future__ import annotations

import asyncio
import os
import posixpath
import shutil
import time
from pathlib import Path

from ai_new.modules.agent_common.plat.private import _winjob

# stdout / stderr 各自的累积上限（字符）。一条对大目录的宽匹配 grep 能吐出成百上千行
# 超长记录，全量攒在内存里会把小内存主机直接顶到 OOM；超限部分丢弃并如实回带 truncated。
DEFAULT_OUT_CHARS = 524288


async def _read_text(stream, chunk=65536):
    """把一条输出流读成一串文本块：自实现按块读 + 行切分，不借 ``readline``。

    asyncio 管道默认单行上限 64KB：``readline`` 碰到更长的行会抛 ValueError，并把缓冲里
    已读到的约 128KB 直接丢掉，泵协程再静默退出——子进程输出既丢数据又没人读管道。
    这里按块读（有数据就返回，不等填满），在块内自己找换行：正常行到换行即交出，
    迟迟不换行的超长行按块交出，内存里最多攒一个块。
    """
    pending = b""
    while True:
        raw = await stream.read(chunk)
        if not raw:
            if pending:
                yield _norm_text(pending)
            return
        data = pending + raw
        start = 0
        while True:
            idx = data.find(b"\n", start)
            if idx < 0:
                break
            yield _norm_text(data[start:idx + 1])
            start = idx + 1
        pending = data[start:]
        if len(pending) >= chunk:
            deliver, pending = _holdback(pending)
            if deliver:
                yield _norm_text(deliver)


def _holdback(buf):
    """超长行按块交出时，末尾未成形的 UTF-8 字符与可能被切断的 CR 留到下一块。

    返回（本次可交出的字节, 留待下一块的字节）；流结束时的残留由调用方整体交出。
    只看末尾至多 3 字节：从后往前找多字节序列的首字节，按它声明的长度判断成形与否。
    """
    for back, byte in enumerate(reversed(buf[-3:]), start=1):
        if byte < 0x80:
            break                     # ASCII：其后没有未成形的字符
        if byte >= 0xC0:
            need = 2 if byte < 0xE0 else 3 if byte < 0xF0 else 4
            if back < need:
                return buf[:-back], buf[-back:]     # 续字节还没到齐
            break                     # 这个序列已完整
    cut = len(buf)
    if cut > 0 and buf[cut - 1:cut] == b"\r":
        cut -= 1                      # CR 后面可能紧跟 LF，等下一块再判定
    return buf[:cut], buf[cut:]


def _norm_text(raw):
    """Windows 管道默认把 "\n" 翻成 "\r\n"；统一回 LF，双端输出同形。"""
    return raw.decode("utf-8", "replace").replace("\r\n", "\n")


def _virtual_path(raw, label):
    """规范 bwrap 命名空间内的虚拟路径，拒绝 ``..``/空字节/相对路径。

    bwrap 的 ``--chdir`` 和 ``--bind`` 目的地都是命名空间内路径，不能拿真实宿主
    路径的字符串前缀直接判断；否则 ``/workspace/../etc`` 能绕过“落在挂载点内”
    的检查。这里先按 POSIX 段归一，再做包含判断。
    """
    value = str(raw or "")
    if "\x00" in value:
        return "", "%s 含空字节" % label
    if not value.startswith("/"):
        return "", "%s 必须是绝对路径" % label
    parts = [p for p in value.split("/") if p not in ("", ".")]
    if any(p == ".." for p in parts):
        return "", "%s 含越界片段" % label
    norm = posixpath.normpath(value)
    if norm == "/" or not norm.startswith("/"):
        return "", "%s 归一后不是有效路径" % label
    return norm, None


def _bwrap_command(payload, cwd):
    """把一次 shell 调用包进 bwrap mount namespace；只认显式 sandbox 描述。

    - 项目根以 ``/workspace`` 为唯一可写挂载点进入新根，宿主其余路径不可见；
    - 系统工具链只读挂载，/tmp 与 /dev 每次执行新建；
    - 描述不完整或 bwrap 起不来时 fail-closed，不静默退回普通 cwd。
    """
    sandbox = payload.get("sandbox") or {}
    if sandbox.get("engine") != "bwrap":
        return [], None
    bwrap = shutil.which("bwrap")
    if not bwrap:
        return [], "bwrap 不在 PATH，强档隔离不可用"
    root = str(sandbox.get("root") or "")
    mount_raw = str(sandbox.get("mount") or "")
    inner_raw = str(sandbox.get("cwd") or "")
    if not root or not mount_raw or not inner_raw:
        return [], "sandbox 描述缺少 root/mount/cwd"
    if not os.path.isabs(root) or root == "/":
        return [], "sandbox root 必须是非根绝对路径"
    mount, err = _virtual_path(mount_raw, "mount")
    if err:
        return [], "sandbox " + err
    inner, err = _virtual_path(inner_raw, "cwd")
    if err:
        return [], "sandbox " + err
    if inner != mount and not inner.startswith(mount.rstrip("/") + "/"):
        return [], "sandbox cwd 必须落在项目根挂载点内"
    try:
        Path(root).mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return [], "项目根不可创建: %s" % exc
    binds = sandbox.get("binds") or [{"src": root, "dst": mount}]
    prepared = []
    root_real = Path(root).resolve(strict=False)
    for bind in binds:
        src = str(bind.get("src") or "")
        dst_raw = str(bind.get("dst") or "")
        if not src or not dst_raw or not os.path.isabs(src):
            return [], "sandbox bind 描述不完整"
        dst, err = _virtual_path(dst_raw, "bind 目的地")
        if err:
            return [], "sandbox " + err
        if dst != mount and not dst.startswith(mount.rstrip("/") + "/"):
            return [], "sandbox bind 目的地越出挂载点"
        try:
            src_real = Path(src).resolve(strict=False)
        except OSError as exc:
            return [], "sandbox bind 源不可用: %s" % exc
        try:
            src_real.relative_to(root_real)
        except ValueError:
            return [], "sandbox bind 源越出项目根"
        try:
            Path(src).mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            return [], "sandbox bind 源不可用: %s" % exc
        prepared.append((str(src_real), dst))
    args = [bwrap, "--unshare-all", "--share-net", "--die-with-parent",
            "--new-session"]
    parents = {mount}
    for _, dst in prepared:
        parts = dst.strip("/").split("/")
        for i in range(1, len(parts)):
            parents.add("/" + "/".join(parts[:i]))
    for parent in sorted(parents, key=len):
        args += ["--dir", parent]
    for src, dst in prepared:
        args += ["--bind", src, dst]
    args += ["--chdir", inner, "--tmpfs", "/tmp", "--dev", "/dev"]
    for path in ("/usr", "/bin", "/sbin", "/lib", "/lib64", "/etc"):
        if Path(path).exists():
            args += ["--ro-bind", path, path]
    args += ["--", "/usr/bin/env", "-i",
             "PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
             "HOME=" + mount, "TMPDIR=/tmp"]
    for key in ("LANG", "LC_ALL", "TZ"):
        value = os.environ.get(key)
        if value:
            args += ["%s=%s" % (key, value)]
    return args, None


async def _arun(ctx, payload):
    payload = payload or {}
    argv = [str(a) for a in (payload.get("argv") or []) if str(a) != ""]
    if not argv:
        return {"ok": False, "code": "no_argv", "error": "没有可执行的命令"}
    sandbox = payload.get("sandbox") or {}
    if sandbox.get("engine") == "bwrap" and os.name == "nt":
        return {"ok": False, "code": "sandbox_unavailable",
                "error": "bwrap 仅支持 Linux，Windows 强档隔离走 winjob"}
    if sandbox.get("engine") != "bwrap" and shutil.which(argv[0]) is None:
        return {"ok": False, "code": "command_not_found", "error": "找不到命令: %s" % argv[0]}

    limit = float(payload.get("timeout") or 300)
    cancel = payload.get("cancel") or {}
    stream_key = payload.get("stream_key") or ""
    runtime = getattr(ctx, "runtime", None)
    stdin_text = str(payload.get("stdin") or "")
    cwd = str(payload.get("cwd") or "")
    if cwd and payload.get("ensure_cwd"):
        # 只由已校验过的工作区调用方传入；进程执行层只补目录，不做路径策略。
        try:
            Path(cwd).mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            return {"ok": False, "code": "cwd_unavailable", "error": str(exc)}

    prefix, sandbox_error = _bwrap_command(payload, cwd)
    if sandbox_error:
        return {"ok": False, "code": "sandbox_unavailable", "error": sandbox_error}
    command = prefix + argv

    job = None
    if sandbox.get("engine") == "winjob":
        if not _winjob.ready():
            return {"ok": False, "code": "sandbox_unavailable",
                    "error": "Windows Job Object 探针未通过"}
        limits = sandbox.get("limits") or {}
        try:
            job = _winjob.Job(
                memory_mb=limits.get("memory_mb"),
                active_processes=limits.get("active_processes"))
        except _winjob.JobError as exc:
            return {"ok": False, "code": "sandbox_unavailable", "error": str(exc)}

    try:
        proc = await asyncio.create_subprocess_exec(
            *command,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=(cwd or None),
        )
    except OSError as exc:
        if job is not None:
            job.close()
        return {"ok": False, "code": "spawn_failed", "error": str(exc)}

    if job is not None and not job.assign(proc.pid):
        proc.kill()
        await proc.wait()
        job.close()
        return {"ok": False, "code": "sandbox_assign_failed",
                "error": "进程未能加入 Job Object"}

    async def feed():
        """喂 stdin 是旁路任务：子进程不读 stdin 时，drain 会一直阻塞。

        旧实现在这里 await，超时看护还没起来就先卡死；现在喂与读并发，
        看护按秒计，超时直接 kill，由 cancel 收掉这个写任务（R-10）。
        """
        try:
            if stdin_text:
                proc.stdin.write(stdin_text.encode("utf-8", "replace"))
                await proc.stdin.drain()
            proc.stdin.close()
        except (OSError, BrokenPipeError):
            pass

    feed_task = asyncio.ensure_future(feed())

    # 输出累积上限与 timeout 同一口径：调用方可显式传 max_out_chars（字符），不传取模块常量；
    # 0 或负数表示不限。上限只管“留多少”，不管“读多少”：超限后仍把管道读空。
    cap_raw = payload.get("max_out_chars")
    cap = int(DEFAULT_OUT_CHARS if cap_raw is None else cap_raw)
    buf = {"out": [], "err": []}
    kept = {"out": 0, "err": 0}
    dropped = {"out": 0, "err": 0}

    def keep(key, line):
        """按上限留存一行；返回是否完整留存。超限部分只计数，不再进内存。"""
        if cap <= 0:
            room = len(line)
        elif kept[key] < cap:
            room = cap - kept[key]
        else:
            dropped[key] += len(line)
            return False
        buf[key].append(line[:room])
        kept[key] += min(len(line), room)
        dropped[key] += max(0, len(line) - room)
        return len(line) <= room

    async def pump(stream, key):
        try:
            # 行由 _read_text 切好：到换行即交出，流式增量看得见；超长行按块交出
            async for line in _read_text(stream):
                whole = keep(key, line)
                # 正文逐行吐进运行期草稿；stderr 不算答复，不进缓冲
                if key == "out" and whole and stream_key and runtime is not None:
                    # 流式草稿是旁路：写失败不能拖垮正文收全，否则进程输出后半段直接丢
                    try:
                        runtime.stream_put(stream_key, line)
                    except Exception:  # noqa: BLE001
                        pass
        except Exception:  # noqa: BLE001 — 进程被 kill 时泵协程收尾即可
            pass

    pump_task = asyncio.gather(pump(proc.stdout, "out"), pump(proc.stderr, "err"))

    start = time.time()
    killed = None
    while proc.returncode is None:
        if time.time() - start > limit:
            killed = "timeout"
            proc.kill()
            break
        if cancel and runtime is not None:
            if runtime.cancelled(cancel.get("key") or cancel.get("id"), cancel.get("since")):
                killed = "cancelled"
                proc.kill()
                break
        try:
            await asyncio.wait_for(proc.wait(), timeout=0.1)
        except asyncio.TimeoutError:
            pass
    # 泵协程自己吞掉阅读异常（见 pump），这里不会再有可捕获的 Exception 逃逸。
    await pump_task
    if not feed_task.done():
        feed_task.cancel()
    try:
        await feed_task
    except (asyncio.CancelledError, Exception):  # noqa: BLE001 —— 取消/管道断开都只收尾
        pass

    out = "".join(buf["out"])
    err = "".join(buf["err"])
    code = proc.returncode
    ok = (code == 0 and killed is None)
    result = {"ok": ok, "code": code, "out": out, "err": err,
              "seconds": round(time.time() - start, 2)}
    if dropped["out"] or dropped["err"]:
        # 如实回带：调用方据此知道回执不全，完整输出只能换个更窄的命令重取。
        result["truncated"] = True
        result["dropped_chars"] = {"out": dropped["out"], "err": dropped["err"]}
    if killed:
        result["killed"] = killed
    if not ok:
        cap = int(ctx.api.call("config.get", {"key": "exec.error_chars"},
                               caller=None).get("value") or 0)
        result["error"] = (err or out or "进程退出码 %s" % code).strip()[:cap]
    if job is not None:
        job.close()
    return result


def run(ctx, payload):
    """同步壳：桥接异步核心到进程级事件循环，供同步内部调用与兼容路径使用。"""
    loop = ctx.api._ensure_loop()
    return asyncio.run_coroutine_threadsafe(_arun(ctx, payload), loop).result()
