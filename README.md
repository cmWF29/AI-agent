# Hive

A personal workspace for model-driven work. Start with [requirements](requirements/README.md).

## Run

Use Python 3.13 or later. Install dependencies with `python -m pip install -r scripts/requirements.txt`. Set `AI_NEW_DATA` to a private directory outside this checkout. For GPT-OSS run `python -c "import tiktoken; tiktoken.get_encoding('o200k_base')"` once as the Hive service user to populate the offline vocabulary cache. Set `TIKTOKEN_CACHE_DIR` to a persistent directory for installation and startup if temporary files are cleared. When the vocabulary is absent Hive budgets UTF-8 bytes conservatively. On first setup copy each data directory under `ai_new/modules/{agent,agent_common}` to `AI_NEW_DATA/<group>/<module>`, omitting the `data` segment. Include the vector seeds in `agent/logs`. Configure `agent_common/config/config.yaml` from `config.default.yaml`. Keep credentials outside Git. Start with `python -B agent_start.py`.

When upgrading, replace the deployed demand definitions as a set. Overlaying individual files leaves retired YAML files discoverable. Update the shipped API declarations, prompts, console and configuration defaults together. Preserve credentials, ticket records, user files and learned data.

## Check

Run `python -B test_start.py` for the [acceptance manifest](ai_new/modules/agent_test/data/checks.yaml) or `python -B test_start.py --only ticket-path` for an offline ticket run with synthetic model and embedding replies. Add `--smoke` to check the console and bootstrap requests across a service restart. Add `--browser` with Playwright and Chromium installed to check phone and desktop layouts, causal links, model diagnostics and a lost message acknowledgement using temporary test data.

## Use a PC for inference

Run Ollama on the PC with gpt-oss:20b and qwen3-embedding:0.6b installed. Keep the default loopback service on 11434 for embeddings. On the 8 GB PC the PC profile sets todos.embedding_gpu_layers to 12 to leave GPU memory for concurrent generation. Omit it for automatic placement. On Windows start scripts/resident.ps1 at sign-in with -Ollama pointing to ollama.exe and -Models pointing to the installed model store. The dedicated chat process uses 11435 with two concurrent 16K slots and Q8 KV cache. Set the local PC chat base URL to http://127.0.0.1:11435/v1. The remote relay routes chat and embeddings to their respective ports. Merge [the PC profile](ai_new/modules/agent_common/config/data/pc-model.yaml) into the remote configuration and restart Hive. Run `python -B scripts/pc_model.py USER@HOST` on the PC using a trusted SSH host key and key-based login. The Windows task HivePCModel starts the relay on sign-in. The PC must stay awake. The remote console selects the PC profile for new tickets when available. Existing tickets keep their model. Files and shell operations stay on the ticket server.
