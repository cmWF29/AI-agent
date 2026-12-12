# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_clean_refs.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性测试/死代码清理，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""把已删测试模块名从脚本名单里摘掉。"""
import io
import re

DEL = {'test_archive_edges', 'test_archive_engine', 'test_artifacts_pure_edges', 'test_boot_edges',
       'test_boot_graph_edges', 'test_cloud_guard', 'test_cloud_pure_edges', 'test_cloud_seal',
       'test_decompose_pure', 'test_demand_engine', 'test_e2e_session_append', 'test_exec_runner',
       'test_graph_patterns', 'test_hooks_edges', 'test_host_probe', 'test_isolation_tiers',
       'test_knowledge_pure', 'test_lock_edges', 'test_react_mechanisms', 'test_react_pure',
       'test_role_state', 'test_sessions_pure_edges', 'test_store_isolate', 'test_stub_faults',
       'test_stub_proto', 'test_timer_edges', 'test_tools_pure_edges', 'test_transport',
       'test_wire_stats'}

for p in (r'E:\AI\hive-ai\scripts\gate_skips.py', r'E:\AI\hive-ai\scripts\run_tests.py'):
    s = io.open(p, encoding='utf-8').read()
    n = 0
    for d in sorted(DEL):
        pat = '"%s",\\s*' % d
        s2 = re.sub(pat, '', s)
        if s2 != s:
            n += 1
            s = s2
    io.open(p, 'w', encoding='utf-8').write(s)
    print('%s 摘掉 %d 个名字' % (p.split('\\')[-1], n))
