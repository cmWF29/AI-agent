# ADR 0003 — Supervise one Windows instance and keep logs and data outside the repository

**Adopted**

## Context

On `DESKTOP-1Q8AEGO`, `agent_start.py` had to stay available on port 8787, start automatically, recover from crashes and leave traceable logs. Repeated launches had to avoid starting a second process competing for the port.

- The session lacked administrator rights. Windows denied `Register-ScheduledTask -RunLevel Highest` with `Access denied`.
- Adding a root-level `logs/` directory would fail `test_root_holds_only_two_entrypoints`. See the [architecture contract](../ARCHITECTURE.md).
- Keeping live tickets, sessions and idempotency ledgers in the checkout's module `data/` directories would copy history from previous runs into staged tests.

## Decision

1. Use Windows Task Scheduler to run the supervisor at `%USERPROFILE%\.ai_new\start_hive.ps1`. Set `AtLogOn` for the current user, `RunLevel Limited` and `MultipleInstances=IgnoreNew`.
2. Use the named mutex `Global\HiveAI-Supervisor` to allow one supervisor. Before launching the child, exit if port 8787 already has a listener. After the child exits, restart with exponential backoff from 2 to 60 seconds. Reset the backoff after 60 seconds of continuous healthy operation.
3. Keep logs in `E:\AI\hive-ai-logs\`. Each launch produces `agent-<date>-<hhmmss>-out.log` and `agent-<date>-<hhmmss>-err.log`. Group logs by day and allow live tailing. Set `AI_NEW_DATA=E:\AI\hive-ai-data` for runtime data. Keep the checkout free of runtime artifacts.
4. Save the script as **UTF-8 with a BOM**. The task used `powershell.exe` 5.1. In testing, it interpreted Chinese comments in a file without a BOM as ANSI. The resulting corruption broke parsing of expressions such as `Join-Path`.

## Consequences

The service starts when the user signs in. With nobody signed in, it stays down. This was acceptable for a single-user desktop. To start at boot, an administrator can keep the script and change the task to `RunLevel Highest` and `AtStartup`.

Each child launch gets a separate pair of logs. A crash loop creates many small files, but timestamps keep them sortable and make individual crashes easier to isolate than a single append-only log.

Moving or reinstalling the machine requires transferring just `E:\AI\hive-ai-data` for runtime state. A fresh clone can run without inheriting someone else's tickets.

## Rejected alternatives

- **Install a Windows service with nssm or winsw.** The session lacked the necessary administrator rights. A service account has a separate user profile and would need additional ACLs to read `E:\AI`.
- **Put `logs/` in the checkout.** This would violate the repository layout enforced by the architecture gate.
- **Redirect output with `cmd /c ... >>`.** With quotes and Chinese paths, `Start-Process -ArgumentList` assembled arguments unreliably. In testing, the process exited immediately without creating a log. `-RedirectStandardOutput` worked reliably.
