# Hive

A personal workspace for model-driven work. Start with [requirements](requirements/README.md).

## First run on a personal computer

Use a clean Git clone, Python 3.13 with SQLite extension loading, and a running local Ollama service.
Install the Python dependencies and the two models in [the PC profile](ai_new/modules/agent_common/config/data/pc-model.yaml).

```sh
python -m pip install -r scripts/requirements.txt
ollama pull lfm2.5:8b
ollama pull qwen3-embedding:0.6b
python -B scripts/local.py
```

Open http://127.0.0.1:8787 on the same computer. This loopback-only setup has no login.
It uses one Ollama listener for chat and embeddings. The first launch stages the shared
tool labels, Checklist library and both vector indexes in the user's `.hive-local` directory.
Later launches reuse the directory. Model digest or endpoint changes require fresh embeddings.
Private ticket Memory starts empty. Use `--data PATH` to choose another root.
Use `--init-only` to provision without starting a service. Provisioning never overwrites an existing root.

For optional Windows image generation, add `--images PATH` on first launch. Supply the directory
containing the renderer and model files named in [installation.image](ai_new/modules/agent_common/demand_engine/data/demands/ticket-models.yaml).
The launcher binds the command to this checkout, creates a private service key and starts
the renderer with Hive. The models and renderer binaries are external dependencies.
Subsequent launches omit `--images`. Without it on first launch, image methods remain readable
and the renderer tool is absent.

## Use a company model gateway

Hive runs without Codex. The personal setup keeps Ollama for embeddings, local Note selection
and Memory summaries even when another service handles a ticket. Install the two models above.
For local token estimates on a machine with internet access, prefetch the vocabulary once
under the account running Hive. Without the cache Hive falls back to estimates.

```sh
python -c "import tiktoken; tiktoken.get_encoding('o200k_base')"
```

Run `python -B scripts/local.py --init-only` once on a new machine if you want to configure
a gateway before starting. In an existing installation, skip initialization. Merge the following
profile into `~/.hive-local/agent_common/config/config.yaml` or the equivalent file under
`--data`. Preserve the existing PC route and other profiles. Use the actual gateway model,
window size and service timeout. Keep credentials in the private deployment, outside Git.

```yaml
llm:
  profiles:
    company:
      base_url: https://gateway.example.invalid/v1
      api_key: ''
      model: company-model
      context_length: 16384
      timeout: 120
      input_estimator: o200k_base
      schema_first: false
      wire_schema: false
```

Hive appends `/chat/completions` to the base URL. The gateway must support streamed
Chat Completions and function calls. Set `api_key` to the bearer token if required.
A browser chat page, an agent task API or a Responses-only endpoint needs an adapter.
The two switches are independent. `schema_first` requests a structured decision on the first
attempt. `wire_schema` forwards the public JSON Schema in `response_format` on structured
requests, including corrections. Enable forwarding only if the gateway accepts Hive's
schema, including top-level alternatives. Otherwise Hive describes the decision in the
prompt and validates the result locally. A provider may reject an unsupported schema.

Start Hive with `python -B scripts/local.py` or restart the node. Select **company** in
the ticket composer. **Settings → Profile → New profile** adds another model on a deployed
service. Save, edit its model and restart. The console keeps addresses and tokens on the host.
The local service check does not send a request to a company endpoint.

## Managed deployments

Use Python 3.13 or later. Install dependencies with `python -m pip install -r scripts/requirements.txt`. Set `AI_NEW_DATA` to a private directory outside this checkout. For GPT-OSS run `python -c "import tiktoken; tiktoken.get_encoding('o200k_base')"` once as the Hive service user to populate the offline vocabulary cache. Set `TIKTOKEN_CACHE_DIR` to a persistent directory for installation and startup if temporary files are cleared. When the vocabulary is absent Hive budgets UTF-8 bytes conservatively. On first setup copy each data directory under `ai_new/modules/{agent,agent_common}` to `AI_NEW_DATA/<group>/<module>`, omitting the `data` segment. Include the vector seeds in `agent/logs`. Configure `agent_common/config/config.yaml` from `config.default.yaml`. Keep credentials outside Git. Start with `python -B agent_start.py`.

When upgrading, update the checkout and restart Hive. Startup copies release-owned module data (demands, API declarations, console assets and configuration defaults) into `AI_NEW_DATA` before loading policy. Keep `.hive-release.json` with the data root when backing up or moving it. Its digests let unmodified mutable YAML follow the release while preserving local edits. Existing vector indexes, ticket records, user files and credentials remain untouched.

Startup compares each shared Checklist ID with the previous release. New IDs are installed. Unmodified seeds follow release edits and removals. Local methods, edits and deletions survive upgrades, even when a later release reintroduces a deleted ID. Without a recorded baseline, Hive preserves existing methods and installs missing seeds.

## Run multiple nodes

Multiple Hive processes can serve one shared `AI_NEW_DATA` directory. Every process registers a node record under `agent/nodes/nodes`, publishes a heartbeat, and takes a per-ticket lease under `agent/nodes/leases` before running a ticket. Coordination uses the shared filesystem's cross-process locks and compare-and-swap writes; nodes need no inbound RPC to each other. The shared filesystem must support working POSIX or Windows file locks for every node (for example a local volume, NFSv4 or SMB).

Give each process a distinct name and port. On a shared host set all three values explicitly:

```bash
AI_NEW_DATA=/srv/hive-data AI_NEW_PORT=8788 AI_NEW_NODE_ID=node-8788 AI_NEW_NODE_NAME=edge-8788 \
  python -B agent_start.py
AI_NEW_DATA=/srv/hive-data AI_NEW_PORT=8789 AI_NEW_NODE_ID=node-8789 AI_NEW_NODE_NAME=edge-8789 \
  python -B agent_start.py
```

`AI_NEW_NODE_ID`, `AI_NEW_NODE_NAME` and `AI_NEW_NODE_ENDPOINT` override `nodes.id`, `nodes.name` and `nodes.endpoint`. Without them a process uses `node-<port>` and `http://<host>:<port>`. The Nodes dialog in the console lists membership and active leases and controls each node: **Bring online** admits new work, **Drain** refuses new leases while existing work keeps running, **Take offline** refuses new work and interrupts local runs so another node can recover them, and **Remove** deletes only a stopped, expired node. A node that loses its heartbeat or lease stops its local run; another online node resumes the durable journal. Runtime settings live in `agent_common/demand_engine/data/demands/platform-contract.yaml` under `settings.nodes`.

### Remote storage

When a worker has no shared filesystem, set `AI_NEW_STORE_URL` to the storage
node's HTTPS origin and provide the matching token outside Git. Windows
workers can start with `scripts/windows_node.ps1 -Config <node.yaml> -StoreUrl <origin>`.
The client verifies the server with system trust by default. For private TLS,
obtain the SHA-256 fingerprint of the DER server certificate over a separate
trusted channel. Set `AI_NEW_STORE_TLS_SHA256` or put the hex digest beside
the Windows configuration in `<node.yaml>.sha256`. Update it on certificate rotation.

Upgrade the storage nodes before restarting workers. Check membership and
lease ownership in Nodes. A local workspace belongs to the executing node.
Check a delivered file by downloading it from the other console.

## Check

Run `python -B test_start.py` for the [acceptance manifest](ai_new/modules/agent_test/data/checks.yaml) or `python -B test_start.py --only ticket-path` for an offline ticket run with synthetic model and embedding replies. Add `--smoke` to check the console and bootstrap requests across a service restart. Add `--browser` with Playwright and Chromium installed to check phone and desktop layouts, causal links, model diagnostics and a lost message acknowledgement using temporary test data.

## Use a PC for inference

Install the two Ollama models in the [PC profile](ai_new/modules/agent_common/config/data/pc-model.yaml). Deploy the same file to the config data directory on both machines. Set the top-level `pc_route: local` in the PC's private `config.yaml` and `pc_route: relay` on the remote server. Omit this field on installations without a PC profile. Remove copied PC values from the private configuration. Local mode binds the default and PC profiles together. Relay mode preserves the server's default provider.

Use one Ollama server per PC. Both the Windows node and the relay use
`pc.ports.ollama` for chat, model discovery and embeddings. Remove separate
`chat` and `embedding` ports and the old `pc_single_server` toggle when upgrading.
If a desktop service already manages Ollama, connect Hive to that instance and
skip the resident launcher. Stop old split services before switching to a managed
resident. A duplicate resident launch fails without terminating the existing service.

On Windows run `scripts/resident.ps1` at sign-in with `-Ollama` pointing to ollama.exe, `-Models` pointing to the model store and `-Python` pointing to the Hive Python interpreter. Restart resident generation, the relay and Hive after updating the profile. See [inference](ai_new/modules/agent_common/demand_engine/data/demands/todo-infer.yaml), [routes](ai_new/modules/agent_common/demand_engine/data/demands/ticket-models.yaml) and [index reuse](ai_new/modules/agent_common/demand_engine/data/demands/todo-tools.yaml).

Run `python -B scripts/pc_model.py USER@HOST` on the PC with a trusted SSH host key and key-based login. The Windows task HivePCModel starts the relay on sign-in. The PC must stay awake. The remote console selects the PC profile when available. Files and program execution stay on the ticket server. Existing tickets retain their profile name. Rebinding a profile changes the model used for future requests without rewriting earlier turns.
