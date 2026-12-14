# Hive clarification pilot

## Local Qwen trial

Choose either local mode or the cloud `--run` option. Local mode sends the packet to the selected loopback port on 127.0.0.1 and requests the fixed model `qwen2.5:7b-instruct-q4_K_M`. Connection errors stop the trial. The script does not download models or retry in the cloud. Use a local service you control.

Start Ollama in the foreground in one terminal. Stop it with Ctrl+C when finished.

~~~powershell
$env:OLLAMA_MODELS='D:\AI\models'
$env:OLLAMA_HOST='127.0.0.1:11439'
$env:OLLAMA_NO_CLOUD='1'
$env:OLLAMA_FLASH_ATTENTION='1'
$env:OLLAMA_KV_CACHE_TYPE='q8_0'
ollama serve
~~~

In another terminal, run the following command from the repository root.

~~~powershell
py -3.13 -B tools/demand/semantic_dispatch.py api-notify Q.act.post --qwen 11439
~~~

The trial saves the raw local response in `local.json`. The replay option accepts Codex events only. Qwen receives a constrained schema with the current identifiers and allowed source lines. An allowed quote can still be irrelevant. Use these drafts to raise questions and leave acceptance to independent review.

Generation is limited to 800 tokens within a 16,384-token context. Handle company material only in authorized environments. Keep raw tickets, prompts and model output out of personal environments.

## Codex CLI with ChatGPT login

Run Python 3.13 from the repository root. Each demand and question pair starts an ephemeral Codex CLI session with low reasoning effort. Install a CLI that supports `--ignore-user-config` and `--output-schema`. The pilot requires ChatGPT login and has no API-key fallback. It uses the CLI default model unless `--model` selects an available account model.

Preview the packet before sending it. The cloud request includes the promise, inherited text, applicable decision records and the selected question. Plan usage rules still apply. The call limit bounds pairs in the batch. It imposes no token, reconnect or billing cap.

~~~powershell
$env:PYTHONUTF8='1'
py -3.13 -B tools/demand/semantic_dispatch.py api-notify Q.act.post
py -3.13 -B tools/demand/semantic_dispatch.py api-notify Q.act.post --run
py -3.13 -B tools/demand/semantic_dispatch.py --batch E:\AI\semantic-inbox\pilot.txt --max-calls 2 --run
py -3.13 -B tools/demand/semantic_dispatch.py api-notify Q.act.post --replay E:\AI\semantic-inbox\trial-3l_5u7q7
py -3.13 -B tools/demand/test_semantic_dispatch.py
~~~

The first Python command previews the packet. A batch file has one demand ID and question ID per line, separated by whitespace. The script checks every pair before dispatch. Duplicate pairs, oversized batches and questions outside the applicable set in `input_packet` are rejected. Each demand must have a separate `what` block with uniquely locatable evidence. The normal pairing rules still apply.

Execution is sequential, one question at a time. A failed trial is not automatically retried. After an interruption, resubmit only the remaining pairs. Repeated submissions can consume additional quota.

## Read a trial

Each execution creates a trial folder under `E:\AI\semantic-inbox` for this checkout.

| File | Evidence |
| --- | --- |
| `prompt.txt` | Exact worker input. Replay checks it against the previous trial byte for byte. |
| `events.jsonl`, `diagnostics.txt` | CLI events and diagnostics. Offline replay reads events from the original trial. |
| `status.json` | Input hash, usage, proposal, source location and QA exit code, when available. |
| `gate.txt` | QA on the existing YAML. The draft has not been applied and a failing gate remains visible. |

`issued` means unfinished. `invalid` records an unsuccessful trial. `awaiting_review` means that the proposal needs independent review. A completed dispatch exits with 0 when it produces review material. Exit 2 signals failed dispatch or invalid evidence. A successful preview also exits with 0.

The implementer must read the promise and source independently and test the counterexample before deciding on a change. A matching quote only locates text. Neither model output nor replay grants signing or acceptance authority. Never execute model text as a command.

The script does not edit requirements, mark work done, launch agents with write access or schedule background work. The automatic verification step runs read-only QA.
