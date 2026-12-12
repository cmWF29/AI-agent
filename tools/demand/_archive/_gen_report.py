# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_gen_report.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

import importlib.util, collections, pathlib, datetime

root = pathlib.Path(r"E:\AI\hive-ai")
s = importlib.util.spec_from_file_location("g", str(root / "scripts/gate_demand_spec.py"))
m = importlib.util.module_from_spec(s)
s.loader.exec_module(m)

rep = m.scan(root)
tiers = collections.Counter(r["tier"] for r in rep)
dims = [
    ("What：描述只复述标题", "复述"),
    ("What：口径无量化（无数字/阈值/单位）", "量化"),
    ("What：标题承诺的动作多于 do 步骤", "段动作"),
    ("How：写需求未声明落盘边界", "落盘边界"),
    ("How：写需求未声明幂等键", "幂等"),
    ("How：声明了 effects 但无 touch", "touch"),
    ("Normal：promise 不是可判定陈述", "可断言"),
    ("Normal：无输入样本（given.input 空）", "输入样本"),
    ("Exception：无任何失败语义", "失败语义"),
    ("L3：未声明并发口径", "并发口径"),
    ("L3：未声明四类用例", "四类用例"),
    ("L1：取数失败行为未声明", "取数失败"),
    ("L1：未声明数据源", "数据源"),
    ("L1：未声明空态", "空态"),
]
rows = []
for label, key in dims:
    hit = [r["id"] for r in rep if any(key in g for g in r["gaps"])]
    rows.append((label, len(hit), hit))

lines = []
lines.append("# 需求粒度审视（2026-12-10）")
lines.append("")
lines.append("按 `docs/demand-spec.md` 的四面契约（What / How / Normal / Exception）对全量 %d 条需求做机器审视；" % len(rep))
lines.append("检验器 `scripts/gate_demand_spec.py`，可 `--self-test` 自检反例、`--strict` 全量判红。")
lines.append("")
lines.append("## 结论")
lines.append("")
lines.append("- 契约完整的需求：**%d / %d**。除 1 条样板外，没有一条需求同时回答了\"是什么、怎么做、正常怎么算成功、异常各自归谁\"。" % (sum(1 for r in rep if r["has_spec"] and not r["gaps"]), len(rep)))
lines.append("- 已带 `spec` 块：%d（样板 `archive-gc`，见文末）。门禁以棘轮方式上线：带 spec 即判红，存量分批补齐后切 `--strict`。" % sum(1 for r in rep if r["has_spec"]))
lines.append("- 分级：L1（视图/纯读）%d 条，L2（单写）%d 条，L3（编排/异步/多写）%d 条。" % (tiers["L1"], tiers["L2"], tiers["L3"]))
lines.append("- 最普遍的四个空洞：失败语义未声明、口径无量化、成功判据不可断言、无输入样本。这四项恰好是\"写得像需求、判不了对错\"的根源。")
lines.append("")
lines.append("## 缺口分布")
lines.append("")
lines.append("| 面 | 缺口 | 命中数 | 举例 |")
lines.append("| --- | --- | --- | --- |")
for label, n, hit in rows:
    face, gap = label.split("：")
    lines.append("| %s | %s | %d | %s |" % (face, gap, n, "、".join(hit[:5]) or "—"))
lines.append("")
lines.append("| 缺口条数 | 需求数 |")
lines.append("| --- | --- |")
for k, v in sorted(collections.Counter(len(r["gaps"]) for r in rep).items()):
    lines.append("| %d | %d |" % (k, v))
lines.append("")
lines.append("## 全量明细")
lines.append("")
lines.append("`spec` 列表示是否已按新规范写契约；入口/口径/终态/异常四列是存量可读性判定（✓ 有、× 无、— 不适用）。")
lines.append("")
lines.append(m.render_report(rep))
lines.append("")
lines.append("## 补齐批次")
lines.append("")
l3 = [r["id"] for r in rep if r["tier"] == "L3"]
l2 = [r["id"] for r in rep if r["tier"] == "L2"]
lines.append("按失败后果排序，不按条数排序：")
lines.append("")
lines.append("1. **P0 · L3 %d 条**（会写盘、会派发、会异步交接）：%s" % (len(l3), "、".join(l3)))
lines.append("2. **P1 · L2 %d 条**（单次写）：storage / idem / 四类失败必须写全，可复用同一套模板。" % len(l2))
lines.append("3. **P2 · L1 %d 条**（视图/纯读）：只回答三件事——数据源、空态、取数失败时用户看到什么。" % tiers["L1"])
lines.append("")
lines.append("每批完成即跑 `python scripts/gate_demand_spec.py --strict`；三批清零后把 l0_static 里的 `demand_spec` 切成 `--strict`。")
lines.append("")
lines.append("## 已完成样板：archive-gc")
lines.append("")
lines.append("按新模板改写后的形态写在 `docs/demand-spec.example.yaml`（与本条需求的 `spec` 块一致），以下四处是实改而非补注释：")
lines.append("")
lines.append("1. `title` 从四段压到三段（\"登记索引\"并入 compress），与 `do` 对齐——原先把索引登记藏在能力里，需求看着像四步实际三步。")
lines.append("2. `what.criteria` 把\"冷\"钉到 `archive.categories.<category>` + `grace_seconds` + `min_file_bytes`，并注明判据函数；不再是一句\"按配置判冷热\"。")
lines.append("3. `exception` 七行覆盖索引损坏/伴生流缺失/索引缺失/回读不一致/写盘 OSError/并发重入/进程中断，每行给了 owner、behavior、可观测与终态。")
lines.append("4. `storage`/`idem`/`concurrency`/`cases` 写清落点、重放键（abs_path+checksum）、锁粒度与四类用例。")
lines.append("")
lines.append("## 附：本次同时确认的三个实现事实")
lines.append("")
lines.append("1. `archive-gc` 没有任何视图/定时器/事件触发，只能手工调 `demand_engine.run`；它的 id 在全仓只出现在注释与文档索引里——标题承诺四段，`do` 只有三段（\"登记索引\"藏在 compress 内部）。")
lines.append("2. `archive.enabled: true` 写在配置里，全仓没有一行代码读这个键：开关是死的。")
lines.append("3. `demand_engine.resolve` 任一数据源失败即整页 `data_fail` 502，而 124 条 L1 需求没有一条声明过这个行为，也没有一条声明过自己期望的降级形态。")
lines.append("")

out = root / "docs/reports/demand-spec-review-2026-12-10.md"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text("\n".join(lines), encoding="utf-8")
print("written", out, len(lines))
