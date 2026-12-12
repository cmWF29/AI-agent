# 需求条数的三种口径

同一个仓库里"有多少条需求"出现过三个数，各自对的是不同的问题。谁都不是错的，
但它们不能互相冒充，页面上也不能只报一个数。

| 口径 | 数的是 | 回答的问题 | 出处 |
| --- | --- | --- | --- |
| 页面（manifest 合计） | `demand_engine/data/demands/*.yaml` 全部条目 | 磁盘上声明了多少条需求（含已退役、已禁用） | 需求页计数行「合计 N 条」 |
| 在役可调 | `enabled: true` 且 `callable: true` 且挂了实现链 | 现在真正能被调用、能跑通的有几条 | `scripts/gate_demand_qa.py --impl` |
| 磁盘验证份数 | 带 `verify` 块、可被核对的契约文件份数 | 有多少条需求留下了可执行的验收清单 | `gate_demand_qa` / 磁盘扫描 |

## 三条硬约定

1. **页面必须分档显示**：`在役 X / 退役 Y / 禁用 Z（合计 N 条）`，且
   `X + Y + Z = N`。manifest 每条需求带 `status`，顶层带 `counts`。
2. **门禁只数在役**：`--impl` 的分子分母都只含在役可调需求；退役/禁用不进分母，
   否则"退役一条"会让通过率下降，等于惩罚正常的生命周期管理。
3. **磁盘只数文件**：文件数不因某条需求被禁用而变化，它是"契约覆盖面"而不是"在役数量"。

## 怎么核对

```powershell
# 页面三档（真实服务，需 token）
curl -k -H "X-Auth-Token: <token>" -d "{}" https://127.0.0.1:8788/api/rpc/demand_engine/run -d "id=demands-manifest"

# 门禁口径
python scripts/gate_demand_qa.py --impl

# 磁盘份数
python scripts/gate_demand_qa.py --clarify --clarify-dir E:\AI\spec-out\_mech
```