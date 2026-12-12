#!/usr/bin/env python3
"""三件套演练矩阵：弹缩 / 下电 / 备份还原，共 15 格，每格都打真实接口、留证据。

跑法（Windows 侧驱动，控制面在 VPS）：

    set AI_NEW_TOKEN=<控制面会话令牌>
    set AI_NEW_NODE_TOKEN=<节点共享密钥>
    set SSL_CERT_FILE=<VPS 证书>
    python scripts/drill_matrix.py --base https://104.168.148.112:8788 \
        --ssh root@104.168.148.112 --out-dir E:\\AI\\batches

每格输出 {cell, name, ok, detail, evidence}；不 ok 的格不会中断后面（要一次看全），
进程退出码非 0 表示至少一格失败。

设计取舍见 docs/adr/0004-cross-node-drill.md：控制面必须在有公网地址的一端，
执行节点只做出站注册/心跳，所以本脚本在 Windows 侧跑，靠 ssh 驱动 VPS 侧动作。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shlex
import shutil
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]

# 业务写入口只能经需求编排进：platform:http 直调 nodes.* 会被准入表拒成
# no_effect_context（HTTP 面只放 http-*/view 前缀与 platform-routes 登记项）。
# 演练要打真接口，就走编排入口，不绕鉴权、不改服务端。
DEMANDS = {
    "nodes.acquire": "nodes-acquire",
    "nodes.renew": "nodes-renew",
    "nodes.release": "nodes-release",
    "nodes.reassign": "nodes-reassign",
    "nodes.fence_check": "nodes-fence-check",
}


class Rpc:
    """控制面客户端：会话令牌走 X-Auth-Token，节点侧动作走 push 通道的共享密钥。"""

    def __init__(self, base: str, token: str, node_token: str, insecure: bool = False):
        self.base = base.rstrip("/")
        self.token = token
        self.node_token = node_token
        self.ctx = ssl.create_default_context()
        if insecure:
            self.ctx = ssl._create_unverified_context()  # noqa: S323 —— 只给自签名的本机演练

    def call(self, route: str, payload: dict, node_channel: bool = False, timeout: float = 25.0):
        path = "/api/rpc/" + route.replace(".", "/")
        body = dict(payload or {})
        if node_channel:
            # 节点通道的身份在请求体里（nodes 模块按 Q.auth 常量时间比对 body.node_token），
            # 只带 X-Node-Token 头会被判成无令牌。
            body.setdefault("node_token", self.node_token)
        req = urllib.request.Request(
            self.base + path, data=yaml.safe_dump(body, allow_unicode=True).encode(),
            method="POST", headers={"Content-Type": "application/yaml"})
        if node_channel:
            req.add_header("X-Node-Token", self.node_token)
        else:
            req.add_header("X-Auth-Token", self.token)
        try:
            with urllib.request.urlopen(req, context=self.ctx, timeout=timeout) as resp:
                body = yaml.safe_load(resp.read().decode("utf-8")) or {}
                return resp.status, body
        except urllib.error.HTTPError as exc:
            try:
                body = yaml.safe_load(exc.read().decode("utf-8")) or {}
            except Exception:  # noqa: BLE001
                body = {}
            return exc.code, body

    def result(self, route: str, payload: dict, **kw):
        status, body = self.call(route, payload, **kw)
        if status != 200 or body.get("ok") is False:
            raise RuntimeError("%s 失败: status=%s body=%s" % (route, status, body))
        return body.get("result") if isinstance(body.get("result"), dict) else body

    def get(self, path: str, timeout: float = 10.0) -> int:
        req = urllib.request.Request(self.base + path)
        try:
            with urllib.request.urlopen(req, context=self.ctx, timeout=timeout) as resp:
                return resp.status
        except urllib.error.HTTPError as exc:
            return exc.code
        except Exception:  # noqa: BLE001
            return 0


def biz(drill, route: str, payload: dict) -> dict:
    """走需求编排调业务写路由，返回模块自己的结果字典。

    直调 ``nodes.acquire`` 这类写路由在 HTTP 面是 ``no_effect_context`` 400；
    编排入口返回 ``{demand, result, calls, outputs}``，这里的 ``result`` 才是模块回包。
    """
    demand = DEMANDS.get(route)
    if not demand:
        return drill.rpc.result(route, payload)
    outer = drill.rpc.result("demand_engine.run", {"id": demand, "input": payload})
    inner = outer.get("result")
    return inner if isinstance(inner, dict) else outer


def biz_soft(drill, route: str, payload: dict) -> dict:
    """同 ``biz``，但业务拒绝（如旧令牌 token_mismatch）当结果返回，不抛异常。

    演练里有几格要的就是"被拒"这个结论，编排层会把它抬成 502/业务失败。
    """
    demand = DEMANDS.get(route)
    if not demand:
        status, body = drill.rpc.call(route, payload)
    else:
        status, body = drill.rpc.call("demand_engine.run", {"id": demand, "input": payload})
    outer = body.get("result") if isinstance(body.get("result"), dict) else None
    inner = outer.get("result") if isinstance(outer, dict) else None
    if isinstance(inner, dict):
        return inner
    return {"ok": bool(body.get("ok")) and status == 200,
            "code": body.get("code") or body.get("error"), "status": status}


class NodeProc:
    """本机执行节点进程：起停都是真进程，硬杀用 kill() 打 TerminateProcess。"""

    def __init__(self, python: str, repo: Path, base: str, node: str, port: int,
                 workdir: Path, interval: float = 2.0, ttl: float = 20.0, role="executor"):
        self.python, self.repo, self.base, self.node = python, repo, base, node
        self.port, self.workdir, self.interval, self.ttl, self.role = port, workdir, interval, ttl, role
        self.proc: subprocess.Popen | None = None
        self.log = workdir.parent / ("node-%s.log" % node)

    def start(self):
        self.workdir.mkdir(parents=True, exist_ok=True)
        self.log.parent.mkdir(parents=True, exist_ok=True)
        out = open(self.log, "ab")
        self.proc = subprocess.Popen(
            [self.python, str(self.repo / "scripts" / "node_agent.py"),
             "--base", self.base, "--node", self.node, "--host", "127.0.0.1",
             "--port", str(self.port), "--workdir", str(self.workdir),
             "--interval", str(self.interval), "--ttl", str(self.ttl),
             "--role", self.role],
            cwd=str(self.repo), stdout=out, stderr=subprocess.STDOUT,
            env=dict(os.environ))
        return self

    def kill(self):
        if self.proc and self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait(timeout=20)

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=10)


def _ssh(target: str, command: str, timeout: int = 120) -> tuple[int, str]:
    proc = subprocess.run(
        ["ssh", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=no", target, command],
        capture_output=True, text=True, timeout=timeout)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def _wait(pred, timeout: float, step: float = 1.0) -> tuple[bool, float]:
    started = time.time()
    while time.time() - started < timeout:
        if pred():
            return True, round(time.time() - started, 1)
        time.sleep(step)
    return False, round(time.time() - started, 1)


def _kill_stale_ports(ports) -> list[int]:
    """按监听端口清掉上一轮遗留的演练节点进程。

    中断的演练会留下还活着的心跳进程（端口还在听），下一轮"停心跳判丢"就永远等不到
    lost；这里按端口找 PID 强杀，让每轮从干净状态开始。
    """
    if os.name != "nt":
        return []
    want = {str(p) for p in ports}
    try:
        out = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True,
                             text=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    pids = set()
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 5 and parts[3] == "LISTENING" and parts[1].rsplit(":", 1)[-1] in want:
            if parts[4].isdigit():
                pids.add(parts[4])
    for pid in pids:
        subprocess.run(["taskkill", "/F", "/PID", pid], capture_output=True, timeout=30)
    return sorted(int(x) for x in pids)


def _sha_tree(root: Path) -> dict[str, str]:
    out = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            out[str(path.relative_to(root)).replace("\\", "/")] = hashlib.sha256(path.read_bytes()).hexdigest()
    return out


class Drill:
    def __init__(self, args):
        self.args = args
        self.rpc = Rpc(args.base, os.environ.get("AI_NEW_TOKEN", ""),
                       os.environ.get("AI_NEW_NODE_TOKEN", ""), insecure=args.insecure)
        self.cells: list[dict] = []
        self.python = args.python
        self.repo = Path(args.repo)
        # 每轮演练用独立项目名：同一项目重复申领会 lease_held，重跑会互相踩。
        self.tag = time.strftime('%m%d-%H%M%S')

    def p(self, name: str) -> str:
        """演练项目名：带本轮时间戳，重跑不撞 lease_held。"""
        return "%s-%s" % (name, self.tag)

    # ---- 记录 ----
    def cell(self, family: str, name: str, ok: bool, detail: str, **evidence):
        row = {"family": family, "cell": name, "ok": bool(ok),
               "detail": detail, "evidence": evidence, "at": time.strftime("%Y-%m-%d %H:%M:%S")}
        self.cells.append(row)
        print(("[PASS] " if ok else "[FAIL] ") + family + " / " + name + " — " + detail)
        return ok

    def nodes(self) -> dict[str, dict]:
        res = self.rpc.result("nodes.nodes_view", {})
        return {n["id"]: n for n in (res.get("nodes") or [])}

    def node_start(self, node: str, port: int, role="executor") -> NodeProc:
        proc = NodeProc(self.python, self.repo, self.args.base, node, port,
                        Path(self.args.workdir) / node, role=role)
        return proc.start()

    # ---- A：弹性扩缩 ----
    def family_scale(self):
        stale = _kill_stale_ports(range(8791, 8796))
        if stale:
            print("[init] 清掉遗留演练节点进程：%s" % stale)
            time.sleep(2)
        base_nodes = set(self.nodes())
        # A1 扩容：新节点出站注册，台账里 alive 且容量非 0
        extra = self.node_start("win-02", 8791)
        ok, dt = _wait(lambda: self.nodes().get("win-02", {}).get("status") == "alive", 40)
        info = self.nodes().get("win-02", {})
        self.cell("scale", "扩容：win-02 出站注册并上报容量", ok and info.get("status") == "alive",
                  "%.1fs 后出现在台账，status=%s" % (dt, info.get("status")),
                  node="win-02", registered_in=dt, status=info.get("status"),
                  capacity=info.get("capacity"), public_exposed=info.get("public_exposed"))
        # A2 优雅缩容：停心跳 → TTL 后判丢，持有的项目迁走
        lease = biz(self, "nodes.acquire", {"project": self.p("drill-scale"), "node": "win-02", "ttl": 8})
        token = (lease.get("lease") or {}).get("token", "")
        extra.stop()
        ok, dt = _wait(lambda: self.nodes().get("win-02", {}).get("status") == "lost", 60, 2)
        moved = biz(self, "nodes.reassign", {"project": self.p("drill-scale"), "candidate": "win-01",
                                             "reason": "drill: 优雅缩容后迁移"})
        new_lease = moved.get("lease") or {}
        old_probe = biz_soft(self, "nodes.fence_check",
                        {"project": self.p("drill-scale"), "token": token,
                         "epoch": new_lease.get("epoch", 1)})
        self.cell("scale", "缩容：节点停心跳后判丢并迁移项目", ok and bool(new_lease.get("node")),
                  "%.1fs 判 lost，项目迁到 %s" % (dt, new_lease.get("node")),
                  lost_after=dt, old_token=token[:8], new_node=new_lease.get("node"),
                  old_token_rejected=old_probe.get("ok"))
        # A3 硬杀：SIGKILL 心跳进程，租约仍在 → 到期后必须判丢；旧 fencing 令牌必须被拒
        killer = self.node_start("win-03", 8792)
        _wait(lambda: self.nodes().get("win-03", {}).get("status") == "alive", 40)
        lease2 = biz(self, "nodes.acquire", {"project": self.p("drill-kill"), "node": "win-03", "ttl": 8})
        tok2 = (lease2.get("lease") or {}).get("token", "")
        killer.kill()
        ok, dt = _wait(lambda: self.nodes().get("win-03", {}).get("status") == "lost", 60, 2)
        fenced = biz_soft(self, "nodes.fence_check", {"project": self.p("drill-kill"), "token": tok2,
                                                 "epoch": (lease2.get("lease") or {}).get("epoch", 1)})
        self.cell("scale", "硬杀：kill -9 后判丢，旧令牌被 fencing 拒", ok and not fenced.get("ok"),
                  "%.1fs 判 lost；旧令牌 fence_check ok=%s" % (dt, fenced.get("ok")),
                  lost_after=dt, fence_ok=fenced.get("ok"), fence_code=fenced.get("code"))
        # A4 抖弹：30s 内 5 轮起停，台账不允许出现重复 id
        for i in range(5):
            p = self.node_start("win-04", 8793)
            _wait(lambda: self.nodes().get("win-04", {}).get("status") == "alive", 20)
            p.stop()
            _wait(lambda: self.nodes().get("win-04", {}).get("status") != "alive", 20)
        res = self.rpc.result("nodes.nodes_view", {})
        ids = [n["id"] for n in res.get("nodes") or []]
        self.cell("scale", "抖弹：5 轮起停后无重复节点行", len(ids) == len(set(ids)),
                  "台账节点数=%d，去重后=%d" % (len(ids), len(set(ids))),
                  node_ids=ids, baseline=sorted(base_nodes))
        # A5 高并发：200 条心跳 + 10 个项目抢锁，同一个项目只能有一个持有者
        def beat(_):
            status, body = self.rpc.call("nodes.push_heartbeat",
                                         {"node": "win-01", "load": {"jobs": 0}}, node_channel=True)
            return status == 200 and body.get("ok") is not False

        with ThreadPoolExecutor(max_workers=32) as pool:
            beats = list(pool.map(beat, range(200)))
        projects = [self.p("drill-conc-%d" % i) for i in range(10)]

        def grab(project):
            return biz(self, "nodes.acquire", {"project": project, "node": "win-01", "ttl": 30})

        with ThreadPoolExecutor(max_workers=10) as pool:
            leases = list(pool.map(grab, projects))
        holders = {}
        for project, lease in zip(projects, leases):
            holders.setdefault(project, set()).add((lease.get("lease") or {}).get("token"))
        single = all(len(v) == 1 for v in holders.values())
        self.cell("scale", "高并发：200 心跳 + 10 项目抢锁，单持有者",
                  all(beats) and single,
                  "心跳成功 %d/200；每个项目令牌唯一=%s" % (sum(beats), single),
                  heartbeat_ok=sum(beats), projects=len(projects), single_holder=single)

    # ---- B：下电与恢复 ----
    def family_power(self):
        if not self.args.ssh:
            self.cell("power", "下电：缺少 --ssh，整族跳过", False, "未提供 VPS ssh 目标")
            return
        # B1 硬断电：KILL 主进程 → systemd 拉回 → 台账可读（不是半截 JSON）
        rc, _ = _ssh(self.args.ssh, "systemctl kill -s KILL hive-ai")
        ok, dt = _wait(lambda: self.rpc.get("/api/auth/status") == 200, 90, 2)
        try:
            nodes = self.nodes()
            readable = True
        except Exception:  # noqa: BLE001
            nodes, readable = {}, False
        self.cell("power", "硬断电：KILL 主进程后自愈且台账可读", ok and readable,
                  "%.1fs 恢复 200，台账 %d 个节点" % (dt, len(nodes)),
                  recover_after=dt, nodes=len(nodes), kill_rc=rc)
        # B2 重放幂等：同一项目重复 acquire 10 次，令牌与 epoch 不变
        first = biz(self, "nodes.acquire", {"project": self.p("drill-replay"), "node": "win-01", "ttl": 60})
        tokens = set()
        for _ in range(10):
            cur = biz(self, "nodes.acquire", {"project": self.p("drill-replay"), "node": "win-01", "ttl": 60})
            tokens.add(((cur.get("lease") or {}).get("token"), (cur.get("lease") or {}).get("epoch")))
        self.cell("power", "重放：重复 acquire 10 次令牌不变", len(tokens) == 1,
                  "不同令牌组合数=%d" % len(tokens),
                  token=(first.get("lease") or {}).get("token", "")[:8], combos=len(tokens))
        # B3 端口占用：已在跑的 8788 上再起一个实例，必须明确报错退出而不是抢端口。
        # 注意别用管道取尾部：``| tail`` 会把退出码换成 tail 的 0，等于没验退出码。
        rc, out = _ssh(self.args.ssh,
                       "cd /opt/ai_new && AI_NEW_PORT=8788 AI_NEW_DATA=/opt/ai_new-data "
                       "timeout 25 /opt/python313/bin/python3 -u -X utf8 agent_start.py "
                       "> /tmp/dup-instance.log 2>&1; echo EXIT=$?; tail -3 /tmp/dup-instance.log")
        tail = out.strip()
        exit_line = [x for x in tail.splitlines() if x.startswith("EXIT=")]
        real_rc = int(exit_line[0].split("=", 1)[1]) if exit_line else -1
        says_occupied = ("Address already in use" in tail) or ("占用" in tail)
        self.cell("power", "端口占用：重复实例给出明确错误",
                  real_rc != 0 and says_occupied,
                  "退出码=%s 报端口占用=%s" % (real_rc, says_occupied),
                  exit_code=real_rc, output=tail[-300:])
        # B4 双端各断一次：节点硬杀 + 服务硬杀，两侧都能自己回来
        node = self.node_start("win-05", 8794)
        _wait(lambda: self.nodes().get("win-05", {}).get("status") == "alive", 40)
        node.kill()
        _ssh(self.args.ssh, "systemctl kill -s KILL hive-ai")
        ok_svc, dt_svc = _wait(lambda: self.rpc.get("/api/auth/status") == 200, 90, 2)
        ok_node, dt_node = _wait(lambda: self.nodes().get("win-05", {}).get("status") == "lost", 90, 3)
        self.cell("power", "双端各断一次：服务与节点都自己恢复", ok_svc and ok_node,
                  "服务 %.1fs 回 200；节点 %.1fs 判 lost（不再冒充 alive）" % (dt_svc, dt_node),
                  service_after=dt_svc, node_lost_after=dt_node)
        # B5 快照缺失：verify_snapshot 没有对外 HTTP 入口（不在 platform-routes 准入表，
        # 也没有铺需求编排），按进程内调用验纯函数行为：缺摘要要指名，不能崩。
        probe = ("import json,sys;sys.path.insert(0,'/opt/ai_new');"
                 "from ai_new.modules.agent.nodes.private import _pure;"
                 "print(json.dumps(_pure.verify_manifest({'project':'drill-missing','entries':"
                 "[{'rel':'tickets/api.yaml'}]},{})))")
        rc, out = _ssh(self.args.ssh, "/opt/python313/bin/python3 -c %s" % shlex.quote(probe))
        try:
            res = json.loads(out.strip().splitlines()[-1])
        except (ValueError, IndexError):
            res = {}
        missing = res.get("missing") or []
        self.cell("power", "快照缺失：verify_snapshot 指名缺失文件",
                  rc == 0 and missing == ["tickets/api.yaml"],
                  "rc=%s missing=%s" % (rc, missing), rc=rc, missing=missing,
                  in_process=True, why="HTTP 面无该路由，按进程内调用验纯函数")

    def _fetch_snapshot_from_vps(self, project: str, snap: Path) -> bool:
        """把 VPS 数据根里的项目记录打包拉回本地，解成快照目录。"""
        remote_root = "/opt/ai_new-data/agent/tickets/projects"
        tar_name = "/tmp/drill-src-%d.tar.gz" % int(time.time())
        rc, out = _ssh(self.args.ssh,
                       "test -d %s/%s && tar czf %s -C %s %s && echo FILES=$(find %s/%s -type f | wc -l)"
                       % (remote_root, project, tar_name, remote_root, project,
                          remote_root, project), timeout=300)
        if rc != 0:
            self.cell("backup", "快照：VPS 侧取源失败", False,
                      "rc=%s %s" % (rc, out.strip()[-200:]))
            return False
        local_tar = Path(self.args.workdir) / "src-snapshot.tar.gz"
        cp = subprocess.run(["scp", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=no",
                             "%s:%s" % (self.args.ssh, tar_name), str(local_tar)],
                            capture_output=True, timeout=600)
        if cp.returncode != 0:
            self.cell("backup", "快照：跨端下载失败", False,
                      "scp rc=%s" % cp.returncode)
            return False
        unpack = Path(self.args.workdir) / "src-unpack"
        shutil.rmtree(unpack, ignore_errors=True)
        unpack.mkdir(parents=True, exist_ok=True)
        subprocess.run(["tar", "xzf", str(local_tar), "-C", str(unpack)], timeout=600)
        if not (unpack / project).is_dir():
            self.cell("backup", "快照：解包后缺项目目录", False, "缺 %s" % (unpack / project))
            return False
        shutil.copytree(unpack / project, snap)
        return True

    # ---- C：备份与还原 ----
    def family_backup(self):
        # 源目录优先本地数据根；本地没有该项目（本机是空台账/只跑节点）时，
        # 从 VPS 数据根拉真实项目记录下来——备份还原验的是"真数据能被搬回来"，
        # 不是造一份假目录。
        src = Path(self.args.data_root) / "agent" / "tickets"
        project = "agent-self"
        snap = Path(self.args.workdir) / "snap-backup"
        dest = Path(self.args.workdir) / "restore-backup"
        for path in (snap, dest):
            shutil.rmtree(path, ignore_errors=True)
        local_src = src / "projects" / project
        if not local_src.is_dir():
            if not self.args.ssh:
                self.cell("backup", "快照：源目录不存在", False,
                          "缺 %s 且未给 --ssh 可跨端拉取" % local_src)
                return
            fetched = self._fetch_snapshot_from_vps(project, snap)
            if not fetched:
                return
        else:
            # C1 快照：目录复制 + sha256 清单
            shutil.copytree(local_src, snap)
        digests = _sha_tree(snap)
        self.cell("backup", "快照：复制 + sha256 清单", bool(digests),
                  "%d 个文件，清单已生成" % len(digests), files=len(digests),
                  sample=list(digests)[:3], source=str(local_src if local_src.is_dir() else "vps"))
        # C2 还原：restore_node_snapshot 还原后逐文件摘要全等
        rc = subprocess.run([self.python, str(self.repo / "scripts" / "restore_node_snapshot.py"),
                             "--snapshot-dir", str(snap), "--project", project,
                             "--dest", str(dest)], capture_output=True, text=True)
        restored = _sha_tree(dest / project)
        self.cell("backup", "还原：逐文件 sha256 全等", rc.returncode == 0 and restored == digests,
                  "还原 %d 个文件，摘要一致=%s" % (len(restored), restored == digests),
                  same=restored == digests, files=len(restored), rc=rc.returncode)
        # C3 二次还原幂等：再还原一遍，摘要与文件集合不变
        before = _sha_tree(dest / project)
        subprocess.run([self.python, str(self.repo / "scripts" / "restore_node_snapshot.py"),
                        "--snapshot-dir", str(snap), "--project", project,
                        "--dest", str(dest)], capture_output=True, text=True)
        after = _sha_tree(dest / project)
        self.cell("backup", "二次还原：幂等（摘要不变）", before == after,
                  "%d 个文件，两轮摘要一致=%s" % (len(after), before == after),
                  same=before == after)
        # C4 备份期间写入：写一个文件再还原，快照内容不被写穿
        probe = dest / project / "drill-write-probe.txt"
        probe.write_text("drill", encoding="utf-8")
        subprocess.run([self.python, str(self.repo / "scripts" / "restore_node_snapshot.py"),
                        "--snapshot-dir", str(snap), "--project", project,
                        "--dest", str(dest)], capture_output=True, text=True)
        after2 = _sha_tree(dest / project)
        intact = after2 == digests
        self.cell("backup", "备份期间写入：还原结果仍与快照全等", intact,
                  "还原后仍全等=%s（探针文件被覆盖或忽略）" % intact, same=intact)
        # C5 跨端还原：快照打包送到 VPS，在 Linux 上还原并核对文件数
        if not self.args.ssh:
            self.cell("backup", "跨端还原：缺少 --ssh", False, "未提供 VPS ssh 目标")
            return
        remote_tar = "/tmp/drill-snap-%d.tar.gz" % int(time.time())
        subprocess.run(["scp", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=no",
                        "-r", str(snap), "%s:/tmp/" % self.args.ssh], capture_output=True, timeout=300)
        rc, out = _ssh(self.args.ssh,
                       "cd /tmp && tar czf %s snap-backup && "
                       "/opt/python313/bin/python3 /opt/ai_new/scripts/restore_node_snapshot.py "
                       "--snapshot-dir /tmp/snap-backup --project %s --dest /tmp/drill-restore "
                       "2>&1 | tail -2 && find /tmp/drill-restore/%s -type f | wc -l" %
                       (remote_tar, project, project), timeout=300)
        count = out.strip().splitlines()[-1] if out.strip() else "0"
        ok = rc == 0 and count.strip().isdigit() and int(count) == len(digests)
        self.cell("backup", "跨端还原：Linux 上还原文件数与快照一致", ok,
                  "远端还原 %s 个文件（本地 %d）" % (count.strip(), len(digests)),
                  remote_files=count.strip(), local_files=len(digests), rc=rc,
                  remote_tail=out.strip()[-200:])

    def run(self):
        only = set(self.args.only.split(",")) if self.args.only else {"scale", "power", "backup"}
        if "scale" in only:
            self.family_scale()
        if "power" in only:
            self.family_power()
        if "backup" in only:
            self.family_backup()
        return self.report()

    def report(self):
        out_dir = Path(self.args.out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        payload = {"generated_at": stamp, "base": self.args.base,
                   "green": sum(1 for c in self.cells if c["ok"]), "total": len(self.cells),
                   "cells": self.cells}
        json_path = out_dir / ("drill-%s.json" % stamp)
        json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        md = ["# 三件套演练报告 %s" % stamp, "",
              "控制面：`%s`　格数：%d　通过：%d" % (self.args.base, len(self.cells),
                                                payload["green"]), ""]
        for family, title in (("scale", "弹缩"), ("power", "下电"), ("backup", "备份还原")):
            rows = [c for c in self.cells if c["family"] == family]
            if not rows:
                continue
            md += ["## %s（%d 格）" % (title, len(rows)), "",
                   "| 格 | 结果 | 证据 |", "| --- | --- | --- |"]
            for c in rows:
                md.append("| %s | %s | %s |" % (c["cell"], "通过" if c["ok"] else "**失败**",
                                                c["detail"].replace("|", "/")))
            md.append("")
        md_path = out_dir / ("drill-%s.md" % stamp)
        md_path.write_text("\n".join(md), encoding="utf-8")
        print("\n报告：%s\n      %s" % (json_path, md_path))
        return 0 if payload["green"] == len(self.cells) else 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="https://104.168.148.112:8788")
    ap.add_argument("--ssh", default="", help="如 root@104.168.148.112；下电/跨端格需要")
    ap.add_argument("--repo", default=str(ROOT))
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--workdir", default=str(Path(os.environ.get("TEMP", "/tmp")) / "hive-drill"))
    ap.add_argument("--data-root", default="E:\\AI\\hive-ai-data")
    ap.add_argument("--out-dir", default="E:\\AI\\batches")
    ap.add_argument("--only", default="", help="scale,power,backup 子集")
    ap.add_argument("--insecure", action="store_true", help="自签证书时跳过校验（优先用 SSL_CERT_FILE）")
    args = ap.parse_args(argv)
    return Drill(args).run()


if __name__ == "__main__":
    sys.exit(main())