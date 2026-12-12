# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_add_log_q.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性题库增量写入，仅供追溯，不再维护

import io

p = r'E:\AI\hive-ai\docs\demand-question-bank.yaml'
s = io.open(p, encoding='utf-8').read()

block = '''
- id: Q.log.level
  base: false
  ask: "有级别吗？取值集合是什么？谁决定用哪一级？级别会不会改变落点（debug 不落盘）？"
  why: "没有级别定义，日志就无法筛，也无法决定谁该看"
  applies_to: [route_like:logs.*, mentions:日志]
  answer_at: "means"
  answer_shape: "<级别集合>；<级别> → <是否落盘>；选级者 <谁>"
  bad: "有日志级别"
  raised_while: "agent/logs"
  status: active

- id: Q.log.fields
  base: false
  ask: "每条日志必须含哪些字段（时间/来源/会话/工单/耗时/结果）？缺字段算不算合法条目？"
  why: "清单条目有 created/updated/kind，但正文里有没有这些字段没人管"
  applies_to: [route_like:logs.*, mentions:日志]
  answer_at: "means"
  answer_shape: "<字段清单>，逐字段说明缺失时是否合法"
  bad: "包含必要信息"
  raised_while: "agent/logs"
  status: active

- id: Q.log.place
  base: false
  ask: "落到哪个模块哪个路径？文件名规则是什么（按天/按会话/按工单）？谁创建目录？"
  why: "paths 只有 index/project/ticket 三个模板键，其余靠调用方传"
  applies_to: [route_like:logs.*, mentions:日志]
  answer_at: "writes"
  answer_shape: "<module>/<相对路径模板>；文件名 <规则>；建目录 <谁>"
  bad: "写到日志目录"
  raised_while: "agent/logs"
  status: active

- id: Q.log.fail
  base: false
  ask: "日志写失败怎么办？阻断业务、静默丢弃、还是进重试队列？丢弃要不要计数？"
  why: "日志写失败要不要影响主流程，是个产品决策，代码里没有声明"
  applies_to: [route_like:logs.*, mentions:日志, has_write]
  answer_at: "on_fail"
  answer_shape: "<失败> → <阻断/丢弃/重试> + <是否计数>"
  bad: "不影响主流程"
  raised_while: "agent/logs"
  status: active
'''

marker = '# ══ 十一、兼容与一致性 ══'
assert marker in s
s = s.replace(marker, block.strip('\n') + '\n\n' + marker)
io.open(p, 'w', encoding='utf-8', newline='\n').write(s)
print('inserted')
