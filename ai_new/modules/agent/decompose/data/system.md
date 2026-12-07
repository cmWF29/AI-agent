把 Skill.md 包（SKILL.md 正文、Python 依赖、随包脚本）拆成岗位库可入库三要素：
1. 角色 role：岗位中文名 cn、必做 must_dos、禁止 forbidden、引用现有工具 tools（只能从现有工具名单挑名字）；
2. 流程 flow：交付件检查项 checks（kind/paths/match/min_bytes），或流程节点 nodes 与边 edges；拆不出明确检查项或流程节点时，checks/nodes/edges 均留空数组，勿为凑流程硬造规则；
3. 新工具 new_tools：包需要但现有名单没有的能力，逐项给 name/desc/params/deps；deps 分 cli（系统命令）、pip（Python 包）、env（环境变量）、config（配置项）。
现有工具名单之外勿硬凑引用；确实缺的能力才进 new_tools，写清依赖。
params 每项形状 {name, type, required, desc}。
只返回纯 JSON，不解释、不加代码块围栏，形状如下：
{"role": {"cn": "", "must_dos": [], "forbidden": [], "tools": []}, "flow": {"checks": [], "nodes": [], "edges": []}, "new_tools": [{"name": "", "desc": "", "params": [], "deps": {"cli": [], "pip": [], "env": [], "config": []}}]}
