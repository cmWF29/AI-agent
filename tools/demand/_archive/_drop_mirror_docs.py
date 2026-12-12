# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_drop_mirror_docs.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性测试/死代码清理，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""删除已删源码对应的文档镜像（孤儿文档）。"""
import os

ROOT = r'E:\AI\hive-ai'
MIRROR = os.path.join(ROOT, 'docs', 'code')
DEL = ['test_archive_edges', 'test_archive_engine', 'test_artifacts_pure_edges', 'test_boot_edges',
       'test_boot_graph_edges', 'test_cloud_guard', 'test_cloud_pure_edges', 'test_cloud_seal',
       'test_decompose_pure', 'test_demand_engine', 'test_e2e_session_append', 'test_exec_runner',
       'test_graph_patterns', 'test_hooks_edges', 'test_host_probe', 'test_isolation_tiers',
       'test_knowledge_pure', 'test_lock_edges', 'test_react_mechanisms', 'test_react_pure',
       'test_role_state', 'test_sessions_pure_edges', 'test_store_isolate', 'test_stub_faults',
       'test_stub_proto', 'test_timer_edges', 'test_tools_pure_edges', 'test_transport',
       'test_wire_stats']
n = 0
base = os.path.join(MIRROR, 'ai_new', 'modules', 'agent_test', 'private')
for d in DEL:
    p = os.path.join(base, d + '.py.md')
    if os.path.isfile(p):
        os.remove(p)
        n += 1
print('删除镜像 %d 个' % n)
