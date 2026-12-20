# Hive

A personal workspace for model-driven work. Start with [requirements](requirements/README.md).

## Run

Use Python 3.13 or later. Install dependencies with `python -m pip install -r scripts/requirements.txt`. Set `AI_NEW_DATA` to a private directory outside this checkout. On first setup copy each data directory under `ai_new/modules/{agent,agent_common}` to `AI_NEW_DATA/<group>/<module>`, omitting the `data` segment. Include the vector seeds in `agent/logs`. Configure `agent_common/config/config.yaml` from `config.default.yaml`. Keep credentials outside Git. Start with `python -B agent_start.py`.

When upgrading, replace the deployed demand definitions as a set. Overlaying individual files leaves retired YAML files discoverable. Update the shipped API declarations, prompts, console and configuration defaults together. Preserve credentials, ticket records, user files and learned data.

## Check

Run `python -B test_start.py` for the [acceptance manifest](ai_new/modules/agent_test/data/checks.yaml) or `python -B test_start.py --only ticket-path` for an offline ticket run with synthetic model and embedding replies.

## Use a PC for inference

Run Ollama on the PC with qwen3.5:4b and qwen3-embedding:0.6b installed. Merge [the PC profile](ai_new/modules/agent_common/config/data/pc-model.yaml) into the remote configuration and restart Hive. Run `python -B scripts/pc_model.py USER@HOST` on the PC using a trusted SSH host key and key-based login. The Windows task HivePCModel starts the relay on sign-in. The PC must stay awake. The remote console selects the PC profile for new tickets when available. Existing tickets keep their model. Files and shell operations stay on the ticket server.
