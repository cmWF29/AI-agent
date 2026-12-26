"""工作区路径解析与越界校验（只读能力，不写盘）。

模块之间不 import：本文件只做纯路径推导，输入由调用方显式给出。

- 输入：``project``（项目 id）、``ticket``（事项 id，可空）、``root``（项目自定义
  绝对根路径，可空）。
- 输出：工作区根 / documents / tickets/<id> / logs / artifacts 解析后的绝对目录，
  以及当前 OS 可达的隔离档位 ``capability`` 报告。

越界规则：候选目录先 ``realpath``（解析符号链接与 ``..``），再与根 ``realpath`` 比
包含关系；落在根之外即判 ``escape``。做不到的档位在 capability 里显式标
``supported / verified = false``，不许静默降级成"已支持"。
"""
from __future__ import annotations

from hive_policy import module_text, policy

import os
import sys

# 平台开关只在这里断言一次：用例改这个常量，不改全局 os.name。
PLATFORM = "nt" if os.name == "nt" else "posix"
import shutil
import subprocess
from pathlib import Path

from ai_new.modules.agent_common import plat


# 各层目录归属的模块：数据归谁，路径就从谁的模块数据目录推导。
_OWNERS = {
    "documents": "agent/artifacts",
    "tickets": "agent/tickets",
    "logs": "agent/logs",
    "artifacts": "agent/artifacts",
}


def _real(path):
    return Path(path).resolve(strict=False)


def _is_within(root_real, target_real):
    """target_real 是否落在 root_real 之内（含相等）。"""
    try:
        target_real.relative_to(root_real)
    except ValueError:
        return False
    return True


def _seg(value):
    """路径段归一：拒绝 ``..`` 等越界片段；非法段返回空串。"""
    seg = str(value or "").strip().replace("\\", "/")
    if not seg or seg == "." or seg == "..":
        return ""
    if ".." in seg.split("/"):
        return ""
    return seg


def _bwrap_ready():
    """强档是否真的能起：不只查 bwrap 在不在，还跑一次最小 namespace 探针。

    只在首次解析时探测，结果进程内缓存；探测失败一律降为路径档，不冒充支持。
    """
    global _BWRAP_STATE
    if _BWRAP_STATE is not None:
        return _BWRAP_STATE
    _BWRAP_STATE = False
    if PLATFORM != "posix":
        return False
    bwrap = shutil.which("bwrap")
    if not bwrap:
        return False
    probe = [bwrap, "--unshare-all", "--share-net", "--die-with-parent",
             "--new-session"]
    for path in ("/usr", "/bin", "/lib", "/lib64", "/etc"):
        if Path(path).exists():
            probe += ["--ro-bind", path, path]
    probe += ["--", "/bin/sh", "-c", "exit 0"]
    try:
        _BWRAP_STATE = subprocess.run(
            probe, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=policy.command.probe_seconds).returncode == 0
    except (OSError, subprocess.SubprocessError):
        _BWRAP_STATE = False
    return _BWRAP_STATE


_BWRAP_STATE = None


def _cap_posix():
    bwrap = shutil.which("bwrap")
    ready = _bwrap_ready()
    return {
        "os": "posix",
        "strong": {
            "tier": "bwrap-mount-namespace",
            "supported": bool(bwrap),
            "verified": bool(ready),
            "mechanisms": [module_text("agent_common/store", "mechanism_bwrap"),
                           module_text("agent_common/store", "mechanism_namespace"),
                           module_text("agent_common/store", "mechanism_mount"),
                           module_text("agent_common/store", "mechanism_toolchain")],
            "note": (module_text("agent_common/store", "bwrap_ready")
                     if ready else
                     module_text("agent_common/store", "bwrap_failed")),
        },
        "weak": {
            "tier": "independent-uid-and-directory-permissions",
            "supported": True,
            "verified": False,
            "mechanisms": [module_text("agent_common/store", "mechanism_uid"),
                           module_text("agent_common/store", "mechanism_permissions")],
            "note": module_text("agent_common/store", "independent_uid"),
        },
    }


def _cap_nt():
    job = plat.probe_job()
    return {
        "os": "nt",
        "strong": {
            "tier": "job-object-process-tree",
            "supported": True,
            "verified": bool(job.get("verified")),
            "mechanisms": [module_text("agent_common/store", "mechanism_job"),
                           module_text("agent_common/store", "mechanism_job_limits"),
                           module_text("agent_common/store", "mechanism_job_cleanup"),
                           module_text("agent_common/store", "mechanism_boundary")],
            "note": (module_text("agent_common/store", "job_ready")
                     if job.get("verified") else
                     module_text("agent_common/store", "job_failed")),
        },
        "weak": {
            "tier": "directory-acl-and-path-boundary",
            "supported": True,
            "verified": True,
            "mechanisms": [module_text("agent_common/store", "mechanism_acl"),
                           module_text("agent_common/store", "mechanism_realpath"),
                           module_text("agent_common/store", "mechanism_cwd")],
            "note": module_text("agent_common/store", "path_boundary"),
        },
    }


def capabilities():
    """当前 OS 的隔离档位报告；跨平台分支只在这里。"""
    return _cap_nt() if PLATFORM == "nt" else _cap_posix()


def _legacy_dirs(dir_of, pid, tid):
    """未配置自定义根：各层仍落在归属模块自己的 data 目录（存量行为，不迁移）。"""
    dirs = {
        "documents": dir_of(_OWNERS["documents"]) / "projects" / pid / "documents",
        "logs": dir_of(_OWNERS["logs"]) / "projects" / pid,
        "artifacts": dir_of(_OWNERS["artifacts"]) / "projects" / pid,
    }
    tickets_base = dir_of(_OWNERS["tickets"]) / "projects" / pid / "tickets"
    dirs["tickets"] = tickets_base / tid if tid else tickets_base
    return dirs


def _configured_dirs(root_real, pid, tid):
    """配置了自定义根：项目工作区整体收在根之下，固定分层子目录。"""
    dirs = {
        "documents": root_real / "documents",
        "logs": root_real / "logs",
        "artifacts": root_real / "artifacts",
    }
    dirs["tickets"] = root_real / "tickets" / tid if tid else root_real / "tickets"
    return dirs


def _cwd_info(raw, root_real, dirs, tid):
    """解析显式 cwd 并给出边界事实；策略由调用方（tools）决定，这里只算不判。

    返回 cwd 的 realpath、是否默认、是否在允许层、是否落在别的 ticket 目录。
    对 ``tid`` 会话，允许范围是本 ticket 目录 + 项目公共层；无 ticket 时允许项目根内。
    """
    raw = str(raw or "")
    base = root_real
    if not raw:
        # ticket sessions also default cwd to repo root: developer sees source first, enters ticket dir as needed.
        return {"cwd": str(root_real), "cwd_default": True, "cwd_allowed": True,
                "cwd_ticket": False, "cwd_shared": False,
                "cwd_other_ticket": False}
    # 执行层看到的是虚拟根 /workspace；模型显式传 cwd 时通常也写 /workspace。
    # 这里先把虚拟根折回宿主项目根，否则 /workspace 会被当成项目外路径拒绝。
    if raw == "/workspace" or raw.startswith("/workspace/"):
        raw = str(root_real / raw[len("/workspace/"):]) if raw != "/workspace" else str(root_real)
    p = Path(raw)
    if not p.is_absolute():
        p = base / p
    cand = _real(p)
    shared = [_real(dirs[k]) for k in ("documents", "logs", "artifacts")]
    ticket_dir = _real(dirs["tickets"]) if tid else None
    tickets_base = root_real / "tickets"
    other = bool(tid and ticket_dir and _is_within(tickets_base, cand)
                 and not _is_within(ticket_dir, cand))
    if tid:
        # 仓库根可进；本 ticket 与公共层可进；别的 ticket 目录不进。
        allowed = _is_within(root_real, cand) and not other
    else:
        allowed = _is_within(root_real, cand)
    return {"cwd": str(cand), "cwd_default": False, "cwd_allowed": allowed,
            "cwd_ticket": bool(ticket_dir and _is_within(ticket_dir, cand)),
            "cwd_shared": any(_is_within(s, cand) for s in shared),
            "cwd_other_ticket": other}


def _windows_job_memory_mb():
    default = policy.command.job_memory_mb
    try:
        amount = int(os.environ.get("AI_NEW_WINJOB_MEMORY_MB", default))
    except ValueError:
        return default
    return amount if 0 < amount <= sys.maxsize // (1024 * 1024) else default


def _sandbox_info(root_real, dirs, tid, cwd):
    """给执行层的强档描述：Linux=bwrap mount，Windows=Job Object。

    ticket 会话只挂本 ticket 目录 + 三个公共层，项目根不整体暴露；无 ticket 的
    项目会话才把整个项目根挂到 /workspace。这样 mount namespace 内也看不到别的
    ticket 目录，不是只靠 cwd 字符串拦。
    """
    if PLATFORM == "nt":
        if not plat.job_ready():
            return {"engine": "path"}
        return {"engine": "winjob", "root": str(root_real), "cwd": str(cwd),
                "mount": str(root_real),
                "limits": {"active_processes": policy.command.isolated_processes, "memory_mb": _windows_job_memory_mb()}}
    if not _bwrap_ready():
        return {"engine": "path"}
    try:
        rel = Path(cwd).relative_to(root_real)
    except ValueError:
        return {"engine": "path"}
    rel_posix = rel.as_posix()
    target = "/workspace" if rel_posix in ("", ".") else "/workspace/" + rel_posix
    binds = []
    if tid:
        # 仓库根整体可见，开发者才能改源码；tickets/ 先被空目录遮住，
        # then mount the current ticket back; other ticket dirs stay absent from the namespace.
        empty = root_real / ".sandbox" / "empty-ticket"
        binds.append({"src": str(root_real), "dst": "/workspace"})
        binds.append({"src": str(empty), "dst": "/workspace/tickets"})
        binds.append({"src": dirs["tickets"], "dst": "/workspace/tickets/%s" % tid})
    else:
        binds.append({"src": str(root_real), "dst": "/workspace"})
    return {"engine": "bwrap", "root": str(root_real),
            "mount": "/workspace", "cwd": target, "binds": binds}


def resolve_workspace(payload, dir_of=None):
    """解析项目工作区目录（含 ticket 子目录）并做越界校验。

    ``dir_of`` 注入模块数据目录推导（同模块私有直调）；缺省用 store 自己的推导。
    返回形状：``{ok, mode, project, ticket, root, dirs, capability}``，失败时带
    ``code / status / error``。
    """
    payload = payload or {}
    cap = capabilities()
    pid = _seg(payload.get("project"))
    tid = _seg(payload.get("ticket"))
    if not pid:
        return {"ok": False, "code": "missing_project", "status": 400,
                "error": module_text("agent_common/store", "missing_project"), "capability": cap}

    if dir_of is None:
        from . import _panel
        dir_of = _panel._dir_of

    root_raw = str(payload.get("root") or "").strip()
    if root_raw:
        root_path = Path(root_raw)
        # 文件系统根会被当成“项目根 + 固定子目录”，cwd 永远进不了真实仓库，
        # 且 bwrap 也拒绝 root=/；在落档前就拒，避免建出“看着配了、实际跑不了”的项目。
        if root_path == root_path.parent:
            return {"ok": False, "code": "root_unsafe", "status": 400,
                    "error": module_text("agent_common/store", "unsafe_root"), "capability": cap}
        if not root_path.is_absolute():
            return {"ok": False, "code": "root_not_absolute", "status": 400,
                    "error": module_text("agent_common/store", "root_relative"), "capability": cap}
        root_real = _real(root_path)
        dirs = _configured_dirs(root_real, pid, tid)
        for name, candidate in dirs.items():
            if not _is_within(root_real, _real(candidate)):
                return {"ok": False, "code": "escape", "status": 400,
                        "error": module_text("agent_common/store", "workspace_escape", name=name), "capability": cap}
        out = {"ok": True, "mode": "root", "project": pid, "ticket": tid,
               "root": str(root_real),
               "dirs": {k: str(v) for k, v in dirs.items()},
               "capability": cap}
        out.update(_cwd_info(payload.get("cwd"), root_real, dirs, tid))
        out["sandbox"] = _sandbox_info(root_real, dirs, tid, out["cwd"])
        return out

    dirs = _legacy_dirs(dir_of, pid, tid)
    out = {"ok": True, "mode": "legacy", "project": pid, "ticket": tid,
           "root": None, "dirs": {k: str(v) for k, v in dirs.items()},
           "sandbox": {"engine": "path"}, "capability": cap}
    if tid:
        folder = dirs["tickets"].absolute() / "workspace"
        if folder.resolve() != folder:
            return dict(ok=False, code="escape", error=module_text("agent_common/store", "workspace_link"))
        requested = Path(payload.get("cwd") or ".")
        cwd = (folder / requested).resolve()
        out.update(cwd=str(cwd), cwd_allowed=_is_within(folder, cwd))
    return out
