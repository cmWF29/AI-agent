# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\probe_crewai.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：仅供追溯，不再维护

import os, re, json, subprocess, sys

ROOT = r"E:\AI\crewai"
SRC = os.path.join(ROOT, "lib", "crewai", "src", "crewai")
out = []
def w(*a):
    out.append(" ".join(str(x) for x in a))

w("=== top-level lib ===")
w(", ".join(sorted(os.listdir(os.path.join(ROOT, "lib")))))
w("\n=== crewai pkg dirs ===")
for d in sorted(os.listdir(SRC)):
    p = os.path.join(SRC, d)
    if os.path.isdir(p):
        files = [f for f in os.listdir(p) if f.endswith(".py")]
        w(d, "|", len(files), "py |", ", ".join(files[:12]))

w("\n=== py size ===")
tot = 0; n = 0
for base, _dirs, files in os.walk(os.path.join(ROOT, "lib")):
    for f in files:
        if f.endswith(".py"):
            n += 1
            tot += os.path.getsize(os.path.join(base, f))
w("lib py files:", n, "bytes:", tot, "=", round(tot/1024/1024, 2), "MB")

w("\n=== crewai-tools ===")
TOOLS = os.path.join(ROOT, "lib", "crewai-tools", "src")
for base, dirs, files in os.walk(TOOLS):
    rel = base.replace(TOOLS, "").strip("\\")
    if rel.count("\\") <= 1:
        w(rel or ".", "|", len([f for f in files if f.endswith('.py')]), "py")

KEYWORDS = ["mcp", "MCPServer", "opentelemetry", "otel", "trace", "checkpoint", "Event", "telemetry", "a2a", "skills", "memory"]
w("\n=== keyword hits in lib/crewai/src (file count) ===")
hits = {k: [] for k in KEYWORDS}
for base, _d, files in os.walk(os.path.join(ROOT, "lib")):
    if "tests" in base:
        continue
    for f in files:
        if not f.endswith(".py"):
            continue
        p = os.path.join(base, f)
        try:
            t = open(p, encoding="utf-8", errors="ignore").read()
        except Exception:
            continue
        rel = os.path.relpath(p, ROOT)
        for k in KEYWORDS:
            if k.lower() in t.lower():
                hits[k].append(rel)
for k in KEYWORDS:
    w(k, ":", len(hits[k]), "files |", ", ".join(hits[k][:6]))

w("\n=== agent executors ===")
for base, _d, files in os.walk(os.path.join(SRC, "agents")):
    for f in files:
        if f.endswith(".py"):
            w(os.path.relpath(os.path.join(base, f), SRC))

def show(rel, pattern, limit=40):
    p = os.path.join(SRC, rel)
    if not os.path.isfile(p):
        w("!! missing", rel); return
    w("\n--- ", rel, "---")
    lines = open(p, encoding="utf-8", errors="ignore").read().splitlines()
    shown = 0
    for i, line in enumerate(lines, 1):
        if re.search(pattern, line):
            w(i, ":", line.strip()[:160])
            shown += 1
            if shown >= limit: break

show("agents/agent_builder/base_agent.py", r"^\s*(max_iter|max_rpm|max_execution_time|allow_delegation|reasoning|tools|verbose|function_calling_llm|respect_context_window)\s*:", 20)
show("agents/agent_builder/base_agent_executor.py", r"(max_iter|_invoke|def |handle_)", 30)
show("crew.py", r"(class Crew|def kickoff|process|hierarchical|def _)", 30)
show("flow/flow.py", r"(class Flow|def kickoff|@start|@listen|@router|persist|state)", 30)
show("task.py", r"(^\s*(description|expected_output|agent|context|async_execution|output_json|output_pydantic|guardrail|tools)\s*:|def )", 25)
show("tools/tool_usage.py", r"(class |def run|args_schema|result_as_answer|max_usage|cache_function)", 25)
show("utilities/agent_utils.py", r"(class AgentTools|def |convert_tools)", 25)
show("telemetry/telemetry.py", r"(opentelemetry|otel|def |class )", 25)
show("utilities/events/event_listener.py", r"(class |def |BaseEventListener)", 25)
show("events/event_bus.py", r"(class |def |emit)", 25)
show("memory/memory.py", r"(class |def |storage|scope)", 25)
show("knowledge/knowledge.py", r"(class |def |source)", 20)

open(r"E:\AI\_crewai_probe.txt", "w", encoding="utf-8").write("\n".join(out))
print("written", len(out), "lines")
