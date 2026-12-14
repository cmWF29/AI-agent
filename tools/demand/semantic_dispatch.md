# Hive 语义澄清试点

## 本机 Qwen 试用

本地选项与云端 --run 互斥。只向 127.0.0.1 指定端口的 Ollama 发送输入，模型固定为 qwen2.5:7b-instruct-q4_K_M。连接失败直接报错，不下载、不转云端。请只使用自己控制的本地服务。示例第一窗口前台启动，结束后 Ctrl+C 停止。

~~~powershell
$env:OLLAMA_MODELS='D:\AI\models'
$env:OLLAMA_HOST='127.0.0.1:11439'
$env:OLLAMA_NO_CLOUD='1'
$env:OLLAMA_FLASH_ATTENTION='1'
$env:OLLAMA_KV_CACHE_TYPE='q8_0'
ollama serve
~~~

第二窗口在仓库根运行。

~~~powershell
py -3.13 -B tools/demand/semantic_dispatch.py api-notify Q.act.post --qwen 11439
~~~

本地原始响应保存在 local.json。--replay 仅适用于 Codex 事件。Qwen 请求按当前题号约束 ID，按候选行约束引文，不能据此证明选对了证据。现阶段只供起草问题，尤其不能据此自动关单。每次生成上限 800 token，上下文窗口 16384。公司材料仅在获准环境内处理，不要把原始工单、提示词或模型输出复制到私人环境。

## ChatGPT 登录的 Codex CLI

在 E:\AI\hive-ai 用 Python 3.13 运行。每一对需求和题号独立启动一次临时 Codex CLI，只通过 ChatGPT 登录，使用 low 推理强度。默认 CLI 模型，可用 --model 选择账户已开放的模型。本机需安装支持 --ignore-user-config 和 --output-schema 的 Codex CLI。没有配置 API 密钥回退。发送给云端的内容包含该需求承诺、继承文本、有效 ADR 正文和指定题面。预览先核对范围。云端用量按套餐规则计算，调用数上限不限制 token、内部重连或账户计费。

~~~powershell
$env:PYTHONUTF8='1'
py -3.13 -B tools/demand/semantic_dispatch.py api-notify Q.act.post
py -3.13 -B tools/demand/semantic_dispatch.py api-notify Q.act.post --run
py -3.13 -B tools/demand/semantic_dispatch.py --batch E:\AI\semantic-inbox\pilot.txt --max-calls 2 --run
py -3.13 -B tools/demand/semantic_dispatch.py api-notify Q.act.post --replay E:\AI\semantic-inbox\trial-3l_5u7q7
py -3.13 -B tools/demand/test_semantic_dispatch.py
~~~

第一行 Python 命令只预览。批次每行需求 ID、空格、题号，执行前校验全单，重复、超额或不在现有 input_packet 适用题集内则拒绝。当前只支持有独立 what 块且能唯一定位引用的需求。未改全配对规则。按顺序执行，每轮只发一题，不自动重试失败轮次。批次中断后用剩余清单重跑，重复提交会再次消耗额度。

每次执行在 E:\AI\semantic-inbox 新建 trial 目录。prompt.txt 为实际输入，events.jsonl 和 diagnostics.txt 为 CLI 事件和诊断，离线重放引用原目录。status.json 记录输入哈希、用量、建议、原文行号和门禁退出码。issued 表示尚未结束，invalid 表示无效，awaiting_review 表示待独立复核。退出 0 仅代表生成了待复核材料，2 表示派单失败或证据无效。原文匹配只证明可定位。gate.txt 是既有 YAML 的 QA，未将草稿回填后再跑。门禁红仍保留。任何模型文本均不得作为命令执行。

执行岗先独立读取承诺和源码，复核反例，再决定是否改代码。模型输出没有签名授权，回放也不能产生验收权。澄清脚本不改需求、不置 done、不自动派生有写权限的 Agent。脚本试点只自动执行只读 QA。没有设置后台计划。
