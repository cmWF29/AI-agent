# Hive

A personal workspace for model-driven work. Start with [requirements](requirements/README.md).

## Run

Use Python 3.13 or later. Install dependencies with `python -m pip install -r scripts/requirements.txt`. Set `AI_NEW_DATA` to a private directory outside this checkout. For GPT-OSS run `python -c "import tiktoken; tiktoken.get_encoding('o200k_base')"` once as the Hive service user to populate the offline vocabulary cache. Set `TIKTOKEN_CACHE_DIR` to a persistent directory for installation and startup if temporary files are cleared. When the vocabulary is absent Hive budgets UTF-8 bytes conservatively. On first setup copy each data directory under `ai_new/modules/{agent,agent_common}` to `AI_NEW_DATA/<group>/<module>`, omitting the `data` segment. Include the vector seeds in `agent/logs`. Configure `agent_common/config/config.yaml` from `config.default.yaml`. Keep credentials outside Git. Start with `python -B agent_start.py`.

When upgrading, replace the deployed demand definitions as a set. Overlaying individual files leaves retired YAML files discoverable. Update the shipped API declarations, prompts, console and configuration defaults together. Preserve credentials, ticket records, user files and learned data.

## Check

Run `python -B test_start.py` for the [acceptance manifest](ai_new/modules/agent_test/data/checks.yaml) or `python -B test_start.py --only ticket-path` for an offline ticket run with synthetic model and embedding replies. Add `--smoke` to check the console and bootstrap requests across a service restart. Add `--browser` with Playwright and Chromium installed to check phone and desktop layouts, causal links, model diagnostics and a lost message acknowledgement using temporary test data.

## Use a PC for inference

Install `lfm2.5:8b` and `qwen3-embedding:0.6b` in Ollama. The [PC profile](ai_new/modules/agent_common/config/data/pc-model.yaml) supplies model names for startup and the relay. Merge it into the remote configuration. Use the same profile locally with the chat URL set to `http://127.0.0.1:11435/v1`. Restart Hive after changes. The [model settings](ai_new/modules/agent_common/config/data/config.default.yaml) request a separate thinking channel for LFM.

On Windows run `scripts/resident.ps1` at sign-in with `-Ollama` pointing to ollama.exe, `-Models` pointing to the model store and `-Python` pointing to the Hive Python interpreter. Port 11435 serves two concurrent 16K slots with Q8 KV cache. Port 11434 serves embeddings. The 8 GB PC profile assigns 12 embedding layers to the GPU. Omit this setting for automatic placement.

Run `python -B scripts/pc_model.py USER@HOST` on the PC with a trusted SSH host key and key-based login. The Windows task HivePCModel starts the relay on sign-in. The PC must stay awake. The remote console selects the PC profile when available. Files and shell operations stay on the ticket server. Existing tickets retain their profile name. Rebinding a profile changes the model used for future requests without rewriting earlier turns.
