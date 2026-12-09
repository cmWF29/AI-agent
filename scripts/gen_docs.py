#!/usr/bin/env python3
"""源码文档幂等生成器：每个源码文件一份 `docs/code/<镜像路径>.md`，拆到函数/类级别。

口径：
  - 每次全仓扫描现算，不读缓存、不维护人工清单；
  - 机读头登记：源码路径、内容哈希、符号清单、更新时间、生成方式；门禁靠头扫；
  - 文档按文件拆细、单篇从简，不复制源码全文；
  - 幂等：哈希不变时保留原更新时间，重复跑不产生 diff、不重排符号。

用法：
  python3 scripts/gen_docs.py            # 生成/刷新 docs/code
  python3 scripts/gen_docs.py --check     # 只比对不写盘，有漂移非零退出（CI 用）
  python3 scripts/gen_docs.py <路径前缀>  # 限定生成范围
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]

# 运行期由模块自己重写的产物（日志索引、拓扑编译结果）不是源码：
# 内容随时变，不能纳入源码哈希，也不能要求每次运行都补文档。
RUNTIME_GENERATED = {
    "ai_new/modules/agent/logs/data/index.yaml",
    "ai_new/modules/agent_common/api/data/gen/bindings.yaml",
    "ai_new/modules/agent/logs/data/hook-queue.yaml",
}
sys.path.insert(0, str(ROOT / "scripts" / "lib"))

from scan import js_scan, python_scan  # noqa: E402

DOCS_ROOT = ROOT / "docs" / "code"
GENERATOR = "gen_docs.py v1"


def _is_relative_to(path: Path, root: Path) -> bool:
    """Py3.8 兼容：Path.is_relative_to 到 3.9 才有，gen_docs 在 3.8 也要能跑。"""
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _py_symbols(src: str) -> list[dict]:
    try:
        info = python_scan.parse_python(Path("<src>"), src)
    except SyntaxError:
        return []
    return info["defs"]


def _js_symbols(src: str) -> list[dict]:
    return js_scan.parse_js(Path("<src>"), src)["defs"]


def _yaml_keys(rec: dict) -> list[str]:
    return [str(k) for k in (rec.keys() if isinstance(rec, dict) else [])]


def _safe_yaml(src: str) -> tuple[dict, str | None]:
    """解析 yaml；失败返回 ({}, 错误信息)，不让门禁崩溃在并发改动的文件上。"""
    try:
        return yaml.safe_load(src) or {}, None
    except yaml.YAMLError as e:
        return {}, str(e)


def _tracked(root: Path) -> set[str] | None:
    """只把已入库文件当文档源：projects/logs/tickets 等运行期落盘 yaml 不进文档镜像。
    非 git 环境（发布包/归档）返回 None，退化为全扫。"""
    try:
        raw = subprocess.check_output(["git", "-C", str(root), "ls-files", "-z"],
                                      stderr=subprocess.DEVNULL)
    except (OSError, subprocess.CalledProcessError):
        return None
    return {x.replace("\\", "/") for x in raw.decode("utf-8", "surrogateescape").split("\0") if x}


def _collect_sources(root: Path, scope: str | None) -> list[tuple[str, str, str]]:
    """返回 [(rel, kind, src)]。kind: py / js / yaml。"""
    out: list[tuple[str, str, str]] = []
    tracked = _tracked(root)

    def keep(rel: str) -> bool:
        # 运行期由模块自己重写的产物（日志索引、拓扑编译结果）不是源码：
        # 内容随时变，不能纳入源码哈希，也不能要求每次运行都补文档。
        if rel in RUNTIME_GENERATED:
            return False
        return not scope or rel.startswith(scope)

    for p in python_scan.collect_python_files(root):
        rel = p.relative_to(root).as_posix()
        if keep(rel):
            out.append((rel, "py", p.read_text(encoding="utf-8")))
    for p in js_scan.collect_js_files(root):
        rel = p.relative_to(root).as_posix()
        if keep(rel):
            out.append((rel, "js", p.read_text(encoding="utf-8")))

    import os
    modules = root / "ai_new" / "modules"
    # 运行期快照/落盘子目录（幂等台账、归档快照、产物、语音样本）不纳入文档源；
    # 模块 data 下的静态配置（api/messages/roles/seed/flows/tools 等）仍纳入。
    RUNTIME_DIRS = {"idem", "exports", "public", "files", "dirs", "prompts",
                    "sessions", "trace", "tickets", "projects", "channels",
                    "_archive_orphans"}
    if modules.is_dir():
        for dirpath, dirnames, filenames in os.walk(modules):
            here = Path(dirpath).relative_to(modules).parts
            # 只在模块自己的 data 目录下裁运行期子目录；模块目录本身叫 tickets/trace/sessions
            # 也照常扫描（否则会把整个模块的契约文档当孤儿）。
            if here and here[-1] == "data":
                dirnames[:] = [d for d in dirnames if d not in RUNTIME_DIRS]
            if "data" not in here:
                continue
            for fn in filenames:
                if fn.endswith((".yaml", ".yml")):
                    p = Path(dirpath) / fn
                    rel = p.relative_to(root).as_posix()
                    if not keep(rel):
                        continue
                    # 运行期数据目录会不断新增/清理记录，不能要求每次落盘都补文档
                    if tracked is not None and rel not in tracked:
                        continue
                    out.append((rel, "yaml", p.read_text(encoding="utf-8")))

    scripts = root / "scripts"
    if scripts.is_dir():
        for p in sorted(scripts.glob("*.py")):
            rel = p.relative_to(root).as_posix()
            if keep(rel):
                out.append((rel, "py", p.read_text(encoding="utf-8")))
    return sorted(out)


def _summary(docstring: str | None) -> str:
    if not docstring:
        return "（无 docstring）"
    return docstring.strip().splitlines()[0].strip()


def design_doc_rel(rel: str) -> str | None:
    """源码 → 对应设计文档（docs/design/<group>-<module>.md）。

    镜像文档只当索引用；设计与不变量写在设计文档里，生成器不覆盖它。
    """
    parts = rel.split("/")
    if len(parts) >= 4 and parts[0] == "ai_new" and parts[1] == "modules":
        return "docs/design/%s-%s.md" % (parts[2], parts[3])
    if rel.startswith("scripts/"):
        return "docs/design/tooling.md"
    return None


TASK_ROUTING = [
    ("改一条业务行为 / 加一条需求", "docs/design/demand_engine.md", "demand_engine/data/demands/*.yaml", "需求树只有 call/send/when/foreach；不要加语法"),
    ("改状态机 / 冻结 / 流转", "docs/design/tickets.md", "agent/tickets/__init__.py", "状态枚举与迁移只在状态机表里加，不在路由里 if/else"),
    ("改落盘 / 存储 / 锁", "docs/design/store.md", "agent_common/store/private/", "写盘一律经 runtime.apply effect；store 只做原语"),
    ("改执行 / 会话跑批", "docs/design/react.md、docs/design/sessions.md", "agent_common/react/、agent/sessions/", "上下文与预算在 react 侧收敛；会话产物在 sessions 侧"),
    ("改效果清单 / 回滚语义", "docs/design/runtime.md", "agent_common/runtime/private/_core.py", "atomic 失败即停；settle 必须是 effect 串末条"),
    ("换模型供应商 / 调重试与解码", "docs/design/agent_common-llm.md", "agent_common/llm/", "重试与超时只在这一层定；上层不许再叠"),
    ("跑命令 / 改执行器", "docs/design/agent_common-exec.md", "agent_common/exec/private/_runner.py", "argv 直传，禁 shell；超时看护先于喂数据"),
    ("加工具 / 改工具白名单", "docs/design/agent_common-tools.md", "agent_common/tools/__init__.py", "工具描述是元数据；repo_read 只参数级白名单"),
    ("云备份 / 同步 / 凭据档案", "docs/design/agent-cloud.md", "agent/cloud/", "ssh 参数拒元字符；Digest nc 必须递增"),
    ("定时任务 / 补跑", "docs/design/agent-timer.md", "agent/timer/__init__.py", "claim→执行→settle→推进，失败不推进 next_at"),
    ("排查线上故障", "docs/INDEX.md 故障段 → 对应模块设计文档", "docs/deploy-topology.md", "先看失败语义，再按行号打开源码，不通读"),
]


def _module_key(rel: str) -> str | None:
    parts = rel.split("/")
    if len(parts) >= 4 and parts[0] == "ai_new" and parts[1] == "modules":
        return "%s/%s" % (parts[2], parts[3])
    return None


def render_index(root: Path, sources: list) -> str:
    """AI 阅读路由：任务 → 设计文档 → 入口文件 → 关键约束。

    生成而不是手写：模块清单会变，手写的索引必然过期；设计文档本身是手写的，不在此覆盖。
    """
    groups: dict[str, dict] = {}
    for rel, _kind, _src in sources:
        key = _module_key(rel)
        if not key:
            continue
        g = groups.setdefault(key, {"files": 0, "entry": "", "design": "docs/design/%s.md" % key.replace("/", "-")})
        g["files"] += 1
        name = rel.split("/")[-1]
        if name == "__init__.py":
            g["entry"] = rel
        elif not g["entry"] or name.startswith("_") and not g["entry"]:
            g["entry"] = rel if not g["entry"] else g["entry"]
    lines = [
        "# 索引：AI 先读这里",
        "",
        "> 由 `scripts/gen_docs.py` 生成（模块清单随代码变）；设计文档为手写，不覆盖。",
        "> 读法：本页路由 → 模块设计文档（设计意图/不变量/失败语义/改动路径）→",
        "> `docs/code/*.md` 按行号定位符号 → 只打开你要改的那几行源码。",
        "> 直接通读源码是最后手段：镜像文档已给每个符号的行号，通读等于重复付费。",
        "",
        "## 任务路由",
        "",
        "| 你要做什么 | 先读 | 入口 | 硬约束 |",
        "| --- | --- | --- | --- |",
    ]
    for task, doc, entry, rule in TASK_ROUTING:
        lines.append("| %s | %s | `%s` | %s |" % (task, doc, entry, rule))
    lines += ["", "## 模块表", "",
              "| 模块 | 文件 | 设计文档 | 入口 |", "| --- | --- | --- | --- |"]
    for key in sorted(groups):
        g = groups[key]
        design = g["design"]
        mark = design if (root / design).is_file() else "❌ 缺（按 docs/design/README.md 模板补）"
        lines.append("| `%s` | %d | %s | `%s` |" % (key, g["files"], mark, g["entry"]))
    lines += ["", "## 故障段", "",
              "- 服务起不来：`docs/design/store.md`（权限/数据根）→ `docs/design/api.md`（准入表缺失会 503）。",
              "- 消息丢了/重复：`docs/design/channel.md`（settle 位置）→ `docs/design/runtime.md`（atomic）。",
              "- 会话卡住/空转：`docs/design/react.md`（循环与预算）→ `docs/design/sessions.md`。",
              "- 工单不动：`docs/design/tickets.md`（冻结位与在途判定）。",
              ""]
    return "\n".join(lines)


def render_doc(rel: str, kind: str, src: str, prev: dict | None) -> str:
    """生成单篇文档。prev 为已有文档头（用于保留更新时间）。"""
    digest = _sha256(src.encode("utf-8"))
    updated = (prev or {}).get("updated_at") or _now_iso()

    if kind == "py":
        symbols = _py_symbols(src)
    elif kind == "js":
        symbols = _js_symbols(src)
    else:
        rec, _err = _safe_yaml(src)
        symbols = [{"name": k, "kind": "key", "docstring": None} for k in _yaml_keys(rec)]

    header = {
        "source": rel,
        "hash": digest,
        "symbols": [s["name"] for s in symbols],
        "generated": GENERATOR,
        "updated_at": updated,
    }
    head = yaml.safe_dump(header, allow_unicode=True, sort_keys=False).strip()

    design = design_doc_rel(rel)
    has_design = design and (Path(__file__).resolve().parents[1] / design).is_file()
    lines = [
        "---", head, "---", "",
        "# " + Path(rel).name, "",
        "> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。",
        "> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；",
        "> 不要整文件通读源码——本表每行都给了行号。",
    ]
    lines.append("> 设计文档：%s" % (design if has_design else
                                    "（%s 尚未写，按 docs/design/README.md 模板补）" % (design or "该模块")))
    lines += ["",
        "## 概览", "",
    ]
    if kind == "py":
        try:
            import ast
            tree = ast.parse(src)
            doc = ast.get_docstring(tree)
        except SyntaxError:
            doc = None
        lines += [_summary(doc), ""]
    elif kind == "yaml":
        lines += ["YAML 配置：按键/段登记摘要。", ""]
    else:
        lines += ["前端 JS 模块：按函数/常量登记摘要。", ""]

    lines.append("## 符号")
    for s in symbols:
        lines += [
            "",
            "### `%s`（%s）— 源码第 %s 行" % (s["name"], s["kind"], s.get("lineno") or "?"),
            "- 职责: %s" % _summary(s.get("docstring")),
            "- 位置: `%s:%s`" % (rel, s.get("lineno") or "?"),
        ]
    lines.append("")
    return "\n".join(lines)


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime())


def _doc_path(root: Path, rel: str) -> Path:
    return root / "docs" / "code" / (rel + ".md")


def parse_doc(text: str) -> dict | None:
    """解析文档机读头；无头或坏头返回 None。"""
    if not text.startswith("---"):
        return None
    parts = text.split("---", 2)
    try:
        return yaml.safe_load(parts[1]) or {}
    except yaml.YAMLError:
        return None


DOC_INDEX_REL = "ai_new/modules/agent_common/demand_engine/data/code-docs.json"


def _index_group(rel: str) -> str:
    """源码按模块归组：首屏架构页先看模块，再展开到文件。"""
    parts = rel.replace("\\", "/").split("/")
    if len(parts) >= 3 and parts[0] == "ai_new" and parts[1] == "modules":
        return parts[2]
    if parts[0] == "scripts":
        return "scripts"
    return "根目录"


def _index_entry(rel: str, kind: str, doc_rel: str, header: dict) -> dict:
    symbols = []
    for x in (header.get("symbols") or []):
        if isinstance(x, dict):
            symbols.append(str(x.get("name") or ""))
        elif x is not None:
            symbols.append(str(x))
    return {"source": rel.replace("\\", "/"), "doc": doc_rel.replace("\\", "/"),
            "kind": kind, "group": _index_group(rel), "hash": str(header.get("hash") or ""),
            "symbols": len([x for x in symbols if x]), "updated_at": str(header.get("updated_at") or "")}


def _write_index(root: Path, entries: list[dict], write: bool) -> str:
    """写机读索引；架构页只读它，不在请求时扫 500 份文档。"""
    path = root / DOC_INDEX_REL
    groups = []
    for name in sorted({e["group"] for e in entries}):
        rows = sorted([e for e in entries if e["group"] == name], key=lambda e: e["source"])
        groups.append({"label": name, "count": len(rows), "docs": rows})
    payload = {"generated": _now_iso(), "total": len(entries), "groups": groups}
    if write:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
        return ""
    if not path.is_file():
        return "索引缺失"
    try:
        old = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "索引不可读"
    if int(old.get("total") or 0) != len(entries):
        return "索引条数不一致：%s != %s" % (old.get("total"), len(entries))
    old_rows = {(g.get("label"), d.get("source")): d for g in (old.get("groups") or [])
                for d in (g.get("docs") or [])}
    for e in entries:
        row = old_rows.get((e["group"], e["source"]))
        if not row or row.get("doc") != e["doc"] or row.get("hash") != e["hash"]                 or int(row.get("symbols") or 0) != e["symbols"]:
            return "索引过期：%s" % e["source"]
    return ""



# ---- 文档事实：数字与清单从数据生成，文档只放占位（#34 #35 #36）----
_TOKEN_RE = re.compile(r"\{\{gen\.(\w+)\}\}")
_ROUTES_BEGIN = "<!-- gen:routes:begin -->"
_ROUTES_END = "<!-- gen:routes:end -->"
_DOCS = ("README.md", "ARCHITECTURE.md", "ROADMAP.md")


def _facts(root: Path) -> dict:
    """直接从需求与直调台账数出来：需求条数、注册路由数、api.yaml 份数、直调清单。"""
    dem = root / "ai_new/modules/agent_common/demand_engine/data/demands"
    ic = root / "ai_new/modules/agent_common/api/data/internal-calls.yaml"
    rec: dict = {}
    if ic.is_file():
        rec, _err = _safe_yaml(ic.read_text(encoding="utf-8"))
    items = []
    for c in (rec.get("calls") or []):
        if not isinstance(c, dict):
            continue
        caller = str(c.get("caller") or "")
        targets = [str(t) for t in (c.get("targets") or [])]
        items.append((caller, targets))
    return {
        "demands": len(list(dem.glob("*.yaml"))) if dem.is_dir() else 0,
        "routes": sum(len(t) for _c, t in items),
        "apis": len(list((root / "ai_new/modules").glob("**/data/api.yaml"))),
        "calls": len(items),
        "items": items,
    }


def _routes_block(facts: dict) -> str:
    head = ("生成结果（scripts/gen_docs.py 写出，改需求或台账后重跑即更新）："
            "需求 %d 条、api.yaml %d 份、跨模块直调 %d 条（%d 个调用方）。" % (
                facts["demands"], facts["apis"], facts["routes"], facts["calls"]))
    rows = ["- `%s` → %s（%d 条）" % (c, "、".join(ts) if ts else "—", len(ts))
            for c, ts in facts["items"]]
    return _ROUTES_BEGIN + "\n" + head + "\n" + "\n".join(rows) + "\n" + _ROUTES_END


def _sync_facts(root: Path, write: bool = True) -> list[str]:
    """把占位与清单块重算；返回与磁盘不一致的文档（write=False 时即 drift 清单）。"""
    facts = _facts(root)
    stale: list[str] = []
    for rel in _DOCS:
        path = root / rel
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        new = _TOKEN_RE.sub(lambda m: str(facts.get(m.group(1), m.group(0))), text)
        if _ROUTES_BEGIN in new:
            new = re.sub(re.escape(_ROUTES_BEGIN) + r"[\s\S]*?" + re.escape(_ROUTES_END),
                         lambda _m: _routes_block(facts), new)
        if new != text:
            stale.append(rel)
            if write:
                path.write_text(new, encoding="utf-8")
    return stale


def generate(root: Path | None = None, write: bool = True,
             scope: str | None = None) -> dict:
    """全量生成/比对。返回 {drift, missing, stale_hash, stale_symbols, orphans, stats}。"""
    root = root or ROOT
    sources = _collect_sources(root, scope)

    missing, stale_hash, stale_symbols, orphans = [], [], [], []
    parse_errors: list[tuple[str, str]] = []
    docs_seen: set[str] = set()
    index_entries: list[dict] = []

    for rel, kind, src in sources:
        path = _doc_path(root, rel)
        docs_seen.add(str(path))
        prev = parse_doc(path.read_text(encoding="utf-8")) if path.is_file() else None
        digest = _sha256(src.encode("utf-8"))

        if prev is None:
            missing.append(rel)
        else:
            if prev.get("hash") != digest:
                stale_hash.append(rel)
            if kind == "yaml":
                rec, err = _safe_yaml(src)
                if err:
                    parse_errors.append((rel, err))
                cur_syms = [{"name": k} for k in _yaml_keys(rec)]
            else:
                cur_syms = _py_symbols(src) if kind == "py" else _js_symbols(src)
            prev_syms = list(prev.get("symbols") or [])
            if set(s["name"] for s in cur_syms) != set(prev_syms):
                stale_symbols.append(rel)

        rendered = render_doc(rel, kind, src, prev)
        header = parse_doc(rendered) or {}
        index_entries.append(_index_entry(
            rel, kind, str(path.relative_to(root)) if _is_relative_to(path, root) else str(path), header))
        if write:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("w", encoding="utf-8", newline="\n") as fh:
                fh.write(rendered)

    # 孤儿文档：源码已删/改名，文档残留
    docs_root = root / "docs" / "code"
    if docs_root.is_dir():
        for path in docs_root.rglob("*.md"):
            if str(path) not in docs_seen:
                orphans.append(path.relative_to(docs_root).as_posix()[:-3])
                if write and not scope:
                    path.unlink()  # 生成模式清掉孤儿，否则 --write 后还得手删

    if write and not scope:
        idx = root / "docs" / "INDEX.md"
        idx.parent.mkdir(parents=True, exist_ok=True)
        idx.write_text(render_index(root, sources), encoding="utf-8", newline="\n")

    index_error = _write_index(root, index_entries, write and not scope)
    facts_stale = _sync_facts(root, write and not scope) if not scope else []

    stats = {"sources": len(sources), "missing": len(missing),
             "stale_hash": len(stale_hash), "stale_symbols": len(stale_symbols),
             "orphans": len(orphans), "parse_errors": len(parse_errors)}
    return {"missing": missing, "stale_hash": stale_hash, "stale_symbols": stale_symbols,
            "orphans": orphans, "parse_errors": parse_errors, "index_error": index_error,
            "facts_stale": facts_stale, "stats": stats}


def scan(root: Path | None = None) -> dict:
    """文档同步的唯一扫描口：结构化问题清单（C-01 把 gate_docsync 并进来）。

    只比对不写盘；返回 problems 列表供门禁/测试取证，退出码由调用方决定。
    """
    root = root or ROOT
    result = generate(root=root, write=False)
    problems = []
    for rel in result["missing"]:
        problems.append({"kind": "missing-doc", "file": rel,
                         "reason": "源码文件缺对应文档（docs/code 镜像未生成）"})
    for rel in result["stale_hash"]:
        problems.append({"kind": "stale-hash", "file": rel,
                         "reason": "源码内容哈希与文档头登记哈希不一致"})
    for rel in result["stale_symbols"]:
        problems.append({"kind": "stale-symbols", "file": rel,
                         "reason": "符号清单过期：新增/改名/删除函数未同步到文档头"})
    for rel in result["orphans"]:
        problems.append({"kind": "orphan-doc", "file": rel,
                         "reason": "孤儿文档：源码已删除或改名，旧文档残留"})
    for rel in result.get("facts_stale") or []:
        problems.append({"kind": "stale-facts", "file": rel,
                         "reason": "文档事实过期：数字/清单与需求、台账不一致"})
    for rel, err in result.get("parse_errors") or []:
        problems.append({"kind": "parse-error", "file": rel,
                         "reason": "源码解析失败，文档未纳入符号闭合: %s" % err})
    if result.get("index_error"):
        problems.append({"kind": "stale-index",
                         "file": "ai_new/modules/agent_common/demand_engine/data/code-docs.json",
                         "reason": "机读索引与 docs/code 不一致: %s" % result["index_error"]})
    return {"problems": problems, "stats": result["stats"]}


def main(argv: list[str] | None = None) -> int:
    argv = list(argv or sys.argv[1:])
    check = "--check" in argv
    scope = next((a for a in argv if not a.startswith("--")), None)

    if check:
        scoped = scan(ROOT)
        s = scoped["stats"]
        print("代码文档同步：源码 %d，缺文档 %d，哈希过期 %d，符号过期 %d，孤儿文档 %d"
              % (s["sources"], s["missing"], s["stale_hash"], s["stale_symbols"], s["orphans"]))
        if scoped["problems"]:
            print("\n代码-文档同步门禁未通过：")
            for pr in scoped["problems"]:
                print("  - %s — %s" % (pr["file"], pr["reason"]))
            return 1
        print("代码-文档同步门禁通过：文档与源码哈希、符号清单一致")
        return 0

    result = generate(write=True, scope=scope)
    s = result["stats"]
    print("代码文档同步：源码 %d，缺文档 %d，哈希过期 %d，符号过期 %d，孤儿文档 %d"
          % (s["sources"], s["missing"], s["stale_hash"], s["stale_symbols"], s["orphans"]))

    facts_stale = result.get("facts_stale") or []
    if facts_stale:
        print("文档事实过期（数字/清单与需求、台账不一致）：%s" % "、".join(facts_stale))
    bad = result["missing"] + result["stale_hash"] + result["stale_symbols"] + result["orphans"]
    bad = bad + facts_stale
    if result.get("index_error"):
        bad.append("code-docs.json")
        print("  - 机读索引: %s" % result["index_error"])
    if bad:
        print("\n代码-文档同步未通过：")
        for rel in result["missing"]:
            print("  - 缺文档: %s" % rel)
        for rel in result["stale_hash"]:
            print("  - 哈希过期（源码改动未同步文档）: %s" % rel)
        for rel in result["stale_symbols"]:
            print("  - 符号清单过期（新增/改名/删除函数未同步）: %s" % rel)
        for rel in result["orphans"]:
            print("  - 孤儿文档（源码已删/改名）: %s" % rel)
        return 1
    print("代码-文档同步通过：文档与源码哈希、符号清单一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())
