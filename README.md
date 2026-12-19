# Hive

A personal workspace for model-driven work. Start with [requirements](requirements/README.md), [design](docs/DESIGN-PHILOSOPHY.md) and [runtime boundaries](docs/ARCHITECTURE.md).

## Run

Use Python 3.13 or later. Install dependencies with `python -m pip install -r scripts/requirements.txt`. Set `AI_NEW_DATA` to a private directory outside this checkout. On first setup copy each module's data directory to the same group and module under that directory, omitting the data segment. Configure `agent_common/config/config.yaml` from `config.default.yaml`. Keep credentials outside Git. Start with `python -B agent_start.py`.

## Use a PC for inference

Run Ollama on the PC with qwen3.5:4b and qwen3-embedding:0.6b installed. Merge [the PC profile](ai_new/modules/agent_common/config/data/pc-model.yaml) into the remote configuration and restart Hive. Run `python -B scripts/pc_model.py USER@HOST` on the PC using a trusted SSH host key and key-based login. The Windows task HivePCModel starts the relay on sign-in. The PC must stay awake. The remote console selects the PC profile for new tickets when available. Existing tickets keep their model. Files and shell operations stay on the ticket server.

## Modules

Group | Source directories
--- | ---
**agent** | artifacts asr auth channel cloud decompose health knowledge library logs nodes projects sandbox secretary sessions tickets timer todos web
**agent_common** | api archive boot clock codec config demand_engine exec graph hooks host http llm memory net ops plat react runtime scope store tools trace
