# Hive

A personal workspace for model-driven work. Start with [requirements](requirements/README.md).

## Run

Use Python 3.13 or later. Install dependencies with `python -m pip install -r scripts/requirements.txt`. Set `AI_NEW_DATA` to a private directory outside this checkout. For GPT-OSS run `python -c "import tiktoken; tiktoken.get_encoding('o200k_base')"` once as the Hive service user to populate the offline vocabulary cache. Set `TIKTOKEN_CACHE_DIR` to a persistent directory for installation and startup if temporary files are cleared. When the vocabulary is absent Hive budgets UTF-8 bytes conservatively. On first setup copy each data directory under `ai_new/modules/{agent,agent_common}` to `AI_NEW_DATA/<group>/<module>`, omitting the `data` segment. Include the vector seeds in `agent/logs`. Configure `agent_common/config/config.yaml` from `config.default.yaml`. Keep credentials outside Git. Start with `python -B agent_start.py`.

When upgrading, replace the deployed demand definitions as a set. Overlaying individual files leaves retired YAML files discoverable. Update the shipped API declarations, prompts, console and configuration defaults together. Preserve credentials, ticket records, user files and learned data.

## Check

Run `python -B test_start.py` for the [acceptance manifest](ai_new/modules/agent_test/data/checks.yaml) or `python -B test_start.py --only ticket-path` for an offline ticket run with synthetic model and embedding replies. Add `--smoke` to check the console and bootstrap requests across a service restart. Add `--browser` with Playwright and Chromium installed to check phone and desktop layouts, causal links, model diagnostics and a lost message acknowledgement using temporary test data.

## Use a PC for inference

Install the two Ollama models in the [PC profile](ai_new/modules/agent_common/config/data/pc-model.yaml). Deploy the same file to the config data directory on both machines. Set the top-level `pc_route: local` in the PC's private `config.yaml` and `pc_route: relay` on the remote server. Omit this field on installations without a PC profile. Remove copied PC values from the private configuration. Local mode binds the default and PC profiles together. Relay mode preserves the server's default provider.

On Windows run `scripts/resident.ps1` at sign-in with `-Ollama` pointing to ollama.exe, `-Models` pointing to the model store and `-Python` pointing to the Hive Python interpreter. Restart resident generation, the relay and Hive after updating the profile. See [inference](ai_new/modules/agent_common/demand_engine/data/demands/todo-infer.yaml), [routes](ai_new/modules/agent_common/demand_engine/data/demands/ticket-models.yaml) and [index reuse](ai_new/modules/agent_common/demand_engine/data/demands/todo-tools.yaml).

Run `python -B scripts/pc_model.py USER@HOST` on the PC with a trusted SSH host key and key-based login. The Windows task HivePCModel starts the relay on sign-in. The PC must stay awake. The remote console selects the PC profile when available. Files and program execution stay on the ticket server. Existing tickets retain their profile name. Rebinding a profile changes the model used for future requests without rewriting earlier turns.
