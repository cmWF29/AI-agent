# 0003 Windows 本机常驻方式：计划任务 + 单实例守护 + 仓库外日志/数据

## 上下文

本机（`DESKTOP-1Q8AEGO`）要把 `agent_start.py` 常驻在 8787，要求开机自启、崩溃自愈、日志可追、
重复启动不会起第二个进程抢端口。现场约束：

- 当前会话**不是管理员**，`Register-ScheduledTask -RunLevel Highest` 被系统拒绝（拒绝访问）。
- 仓库根目录被架构门禁 `test_root_holds_only_two_entrypoints` 钉死：多一个 `logs/` 目录就红。
- 运行时数据（工单/会话/幂等台账）如果落在仓库内 `data/`，测试暂存会把上一轮的历史带进来。

## 决定

1. **Windows 计划任务 + 外层守护脚本**（`%USERPROFILE%\.ai_new\start_hive.ps1`），
   触发器 `AtLogOn`（当前用户），`RunLevel Limited`，`MultipleInstances=IgnoreNew`。
2. 守护脚本自己做三件事：命名互斥量 `Global\HiveAI-Supervisor` 保证单守护；
   启动前探测 8787 已监听则直接退出（幂等）；子进程退出后按 2→60s 指数退避重启，连续健康 60s 后退避归零。
3. **日志与数据放到仓库外**：日志 `E:\AI\hive-ai-logs\`（每次拉起一个
   `agent-<日期>-<时分秒>-out.log` / `-err.log`，按天分组、可实时 tail）；
   运行时数据根 `AI_NEW_DATA=E:\AI\hive-ai-data`。仓库里不留运行痕迹。
4. 脚本文件以 **UTF-8 带 BOM** 保存：计划任务用 `powershell.exe`(5.1)，无 BOM 的中文注释会被按
   ANSI 解析成乱码，进而把 `Join-Path` 之类的表达式解析坏（已实测踩到）。

## 后果

- 开机自启依赖"用户登录"而不是"系统启动"：没有登录就没有服务。对本机自用（桌面机、单人）成立；
  要真正开机即起，需要管理员把任务改成 `RunLevel Highest` + `AtStartup`，届时按同一脚本切换即可。
- 日志按"每次拉起"分文件而不是"每次启动服务"分文件：崩溃循环会留下多个小文件，但时间戳天然可排序，
  比单文件追加更好定位是哪一次崩溃。
- 数据根在 `E:\AI\hive-ai-data`：换机/重装只需搬这一个目录；仓库克隆后开箱即跑，不会带着别人的工单。

## 被否方案

- **nssm/winsw 注册成 Windows 服务**：服务安装需要管理员，当前会话拿不到；且服务账户与桌面会话的
  用户目录隔离，读 `E:\AI` 要额外配 ACL。
- **在仓库里放 `logs/`**：直接触发架构门禁红，属于"为了让门禁闭嘴去改结构"。
- **用 `cmd /c ... >>` 做重定向**：命令行里带引号与中文路径时，`Start-Process -ArgumentList` 的
  参数拼装不可靠（实测进程起来立刻退出、日志文件都没生成），改用 `-RedirectStandardOutput` 后稳定。