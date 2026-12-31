# Hive

A personal workspace for model-driven work. Start with [requirements](requirements/README.md).

## First run on a personal computer

The default PC profile uses Windows, a CUDA-capable Ollama bundle containing
`llama-server.exe`, and Python 3.13 with SQLite extension loading.
With Ollama running, install the Python dependencies and the two models
in [the PC profile](ai_new/modules/agent_common/config/data/pc-model.yaml).
Download [Qwen3-14B-UD-IQ3_XXS.gguf](https://huggingface.co/unsloth/Qwen3-14B-GGUF/blob/main/Qwen3-14B-UD-IQ3_XXS.gguf)
to your Downloads directory. The chat model uses a local tag. Import this exact
file so the resident loads the intended quantization.

```powershell
python -m pip install -r scripts/requirements.txt
$weights = "$HOME\Downloads\Qwen3-14B-UD-IQ3_XXS.gguf"
if ((Get-FileHash -LiteralPath $weights).Hash -ne '346f4dcf6bd85dfc6145eeb0da8efdfacae879cb9b0c8fe5cad85e0ae0ae80ce') {
    throw 'Check the downloaded Qwen3 file.'
}
$recipe = New-TemporaryFile
try {
    'FROM "' + $weights + '"' | Set-Content -LiteralPath $recipe.FullName -Encoding UTF8
    ollama create qwen3:14b-iq3 -f $recipe.FullName
    if ($LASTEXITCODE) { throw 'Ollama import failed.' }
} finally { Remove-Item -LiteralPath $recipe.FullName }
ollama pull qwen3-embedding:0.6b
python -B scripts/local.py --init-only
```

Exit the desktop Ollama service and start [the managed resident](#use-a-pc-for-inference)
in a separate PowerShell session. Replace the two installation paths with the
ones used above. The resident must stay running. It also provisions the pinned
Qwen3 reranker from the Hugging Face cache or downloads it on first use.

```powershell
.\scripts\resident.ps1 -Ollama (Get-Command ollama.exe).Source -Models "$HOME\.ollama\models" -LocalData "$HOME\.hive-local"
```

Run `python -B scripts/local.py` from the checkout.
Open http://127.0.0.1:8787 on the same computer. This loopback-only setup has no login.
Initial provisioning stages the shared
Checklist library and both vector indexes in the user's `.hive-local` directory.
Later launches reuse the directory. Changes to the embedding model digest or
embedding endpoint require fresh embeddings. Changing only the chat model leaves
the vector indexes intact.
Private ticket Memory starts empty. Use `--data PATH` to choose another root.
Use `--init-only` to provision without starting a service. Provisioning never overwrites an existing root.

For optional Windows image generation, add `--images PATH` on first launch. Supply the directory
containing the renderer and model files named in [installation.image](ai_new/modules/agent_common/demand_engine/data/demands/ticket-models.yaml).
The launcher binds the command to this checkout, creates a private service key and starts
the renderer with Hive. The models and renderer binaries are external dependencies.
Subsequent launches omit `--images`. Without it on first launch, image methods remain readable
and the renderer tool is absent.

## Inspect a tool decision

Open a practice in the console to compare the model request with the receipts.
Hive searches automatically only when a user message or new Todo arrives,
including each Checklist step. The query uses the authored input fields.
Results and corrections return to that Todo without another automatic search.
It keeps its entry Memory and appends each batch of calls and results in order.
When space runs short, older batches remain readable in Archive.
Automatic tool matches show a name and brief purpose. The main model can
load parameters by name with `means` or search by capability. A search
loads the returned tools' entry forms on the next decision of that Todo.
A Checklist Note offers a choice to inspect or
run a method, and the model can ignore it. Follow the
[request trace](requirements/README.md#trace-a-model-request) to check which
forms reached the model, which calls it submitted and what actually ran.

## Use a company model gateway

Hive runs without Codex. The personal setup uses Ollama for embeddings
and the local rank server for selection even when another service handles a ticket.
Memory indexes earlier authored passages and public receipt evidence directly.
Start the PC resident above.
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
```

Hive appends `/chat/completions` to the base URL. The gateway must support streamed
Chat Completions and function calls. Set `api_key` to the bearer token if required.
A browser chat page, an agent task API or a Responses-only endpoint needs an adapter.
Every Todo decision uses native tool calls or a text reply when allowed.
JSON Schema describes the tool parameters. Hive validates the submitted batch
before dispatch.

Start Hive with `python -B scripts/local.py` or restart the node. Select **company** in
the ticket composer. **Settings → Profile → New profile** adds another model on a deployed
service. Save, edit its model and restart. The console keeps addresses and tokens on the host.
The local service check does not send a request to a company endpoint.

## Managed deployments

Use Python 3.13 or later. Install dependencies with `python -m pip install -r scripts/requirements.txt`. Set `AI_NEW_DATA` to a private directory outside this checkout. For GPT-OSS run `python -c "import tiktoken; tiktoken.get_encoding('o200k_base')"` once as the Hive service user to populate the offline vocabulary cache. Set `TIKTOKEN_CACHE_DIR` to a persistent directory for installation and startup if temporary files are cleared. When the vocabulary is absent Hive budgets UTF-8 bytes conservatively. On first setup copy each data directory under `ai_new/modules/{agent,agent_common}` to `AI_NEW_DATA/<group>/<module>`, omitting the `data` segment. Include the vector seeds in `agent/logs`. Configure `agent_common/config/config.yaml` from `config.default.yaml`. Keep credentials outside Git. Start with `python -B agent_start.py`.

When upgrading, update the checkout and restart Hive. Startup copies release-owned module data (demands, API declarations, console assets and configuration defaults) into `AI_NEW_DATA` before loading policy. Keep `.hive-release.json` with the data root when backing up or moving it. Its digests let unmodified mutable YAML follow the release while preserving local edits. Existing vector indexes, ticket records, user files and credentials remain untouched.

Startup compares each shared Checklist ID with the previous release. New IDs are installed. Unmodified seeds follow release edits and removals. Local methods, edits and deletions survive upgrades, even when a later release reintroduces a deleted ID. Without a recorded baseline, Hive preserves existing methods and installs missing seeds.

## Publish one Windows console through a VPS

Keep Hive, Ollama and private data on the PC. Use the VPS for the HTTPS
reverse proxy and SSH listener only. Start with a provisioned private data root
and an existing non-default Hive account. Set the effective server host to
127.0.0.1, enable `server.auth.enabled`, disable local TLS and leave
`server.token` empty. Both local and remote browsers sign in to the same Hive.
Keep the login guard enabled. Check [attachment access](requirements/README.md#check-attachment-access)
under the service account before and after deployment.

Use the same data directory and Python environment for both commands. Start
the console first so it can sync the release. Run the relay in a second process.

```powershell
.\scripts\windows_node.ps1 -LocalData 'D:\Hive\data' -Python 'C:\Python313\python.exe'
& 'C:\Python313\python.exe' -B .\scripts\web_relay.py hive@vps.example.org --local-data 'D:\Hive\data' -i 'D:\Hive\private\relay_key'
```

Use `-Config` and `--config` respectively for the same optional local overlay.
Local startup clears inherited remote store and node settings. Remote worker
mode requires an explicit `-StoreUrl`. For Task Scheduler use absolute paths,
the checkout as working directory, hidden PowerShell and `pythonw.exe` for
the relay. Set both tasks to prevent parallel starts and restart on failure.

Verify the VPS host key independently and enroll it in the Windows account's
known hosts before launch. Use a dedicated SSH account and key. The client
ignores SSH config files. Pass the actual host and optional `--ssh-port`.
Set [GatewayPorts](https://man.openbsd.org/sshd_config.5#GatewayPorts) to
`no` on the VPS. Limit the account to remote forwarding on the configured
loopback port. Verify the listener there and proxy HTTPS to its HTTP backend
with the original Host header, including any nonstandard port. Keep storage
RPC private. Check that anonymous access to `/manage.html` redirects to
`/login.html` on both origins. Sign in and verify the same project on both.

The [platform demand](ai_new/modules/agent_common/demand_engine/data/demands/platform-contract.yaml)
sets the VPS port in `web_relay.forwarded` and the login probe interval in
`web_relay.probe_seconds`. The SSH connection uses `pc.relay` for timeouts,
keepalives and backoff. Transport failures retry. An unexpected page redirect
or anonymous API response stops forwarding. These checks run periodically.
Stop the relay before changing the listener or credentials, and never reuse its
local port for an open console. Stop the scheduled relay task or press Ctrl+C
in a foreground run to close its SSH client. Check the offline contract with
`python -B test_start.py --only web-relay`.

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

Use one Ollama server per PC. The Windows resident starts Ollama for embedding
and inventory. For the native model in the PC profile it runs the installed
GGUF once through the bundled llama-server and a loopback chat adapter.
Use a bundle that supports `--fit`, `--fit-ctx`, `--fit-target` and `--ubatch-size`.
The managed Qwen3-14B slot also requires `--rope-scaling yarn`, `--rope-scale`
and `--yarn-orig-ctx`. [Check the fixed windows after upgrade](requirements/README.md#check-fixed-model-windows-after-upgrade).
The default uses a Q4 KV cache for the native decoder and resident CPU embeddings.
The [platform contract](ai_new/modules/agent_common/demand_engine/data/demands/platform-contract.yaml)
sets the GPU memory margin, physical microbatch and independent native and
embedding concurrency. The decoder uses continuous batching, reserves the full
context for each native slot and can place layers in host memory when the GPU
cannot hold the model and cache. Check each slot's `n_ctx` on the decoder's
loopback `GET /slots` endpoint.
The native channel constrains tool arguments during sampling. Other models
continue to use Ollama. The relay forwards to these same listeners. If a desktop
service owns Ollama, stop that service before starting the resident. A duplicate
launch fails without terminating the existing service. Select the installed
GPU backend directory in the PC profile. Keep all local ports distinct.

The resident starts the bundled llama-server for ranking first. Its default
profile reserves CUDA memory for the full ranker and uses a quantized KV cache.
After fitting the native decoder, the resident warms the configured embedding
model in Ollama. It checks the digest, context and `size_vram` in `GET /api/ps`.
The supplied PC reserves GPU memory for the decoder and ranker. Change
`todos.embedding_gpu_layers` to a positive count only where GPU capacity
also covers embeddings. Startup rejects silent CPU fallback in this mode.
Set `todos.embedding_keep_alive` to a positive interval to release an idle
embedding runner. Under `settings.pc.resident`,
`embedding_window` and `embedding_batch_tokens` size this service independently
of the generation window. An explicit `todos.embedding_context_length` takes
precedence. Hive splits oversized embedding input without truncation. Explicit zero
`todos.embedding_gpu_layers` opts into CPU embeddings. Unload-on-use
(`todos.embedding_keep_alive: 0`) skips preloading. Restart the resident and
node together after changing embedding settings. On Windows, WDDM
can evict the other process's CUDA allocations. Tune the `settings.pc.resident.fit_target_mib`
margin against concurrent throughput, PCIe traffic and dedicated and shared memory.
Choose `settings.reranker.gpu_layers: 0` in the platform contract to run
ranking on the CPU, or use a positive layer count for partial offload.
With GPU ranking selected, the bundled CUDA backend and CUDA0 must be available.
Use the ranker's own KV precision. The native decoder and the reranker
can require different cache formats. Before changing the bundled runner,
ranker, or launch options, [verify the returned scores](requirements/README.md#check-ranker-compatibility).
Apply ranking configuration changes to both the resident and the Hive node.
The repository, immutable revision, filename, SHA-256 and listener settings
live in the [platform contract](ai_new/modules/agent_common/demand_engine/data/demands/platform-contract.yaml).
The launcher checks the standard Hugging Face Hub snapshot and blob cache under
the Windows service account. Set `HF_HUB_CACHE` to reuse another cache.
Set `HF_HUB_OFFLINE=1` to require an existing file. A digest mismatch stops
startup. Check the named file and restore the pinned weights before restarting.
The resident probes each listener and stops its own children together on a failure.
Restart the same resident after correcting the problem.

The ranking endpoint stays on the PC. Forwarding the Hive web console leaves
ranking local. The separate inference relay below does not forward ranking.
On a relay-only worker explicitly choose **Settings → Recall selector → chat**
for Tools, Notes and Memory. Ranked project Knowledge requires the local route.

On Windows run `scripts/resident.ps1` at sign-in with `-Ollama` pointing to ollama.exe, `-Models` pointing to the model store, `-Python` pointing to the Hive Python interpreter and `-LocalData` set to the same private data directory as the Windows node. Restart resident generation, the relay and Hive after updating the profile. See [inference](ai_new/modules/agent_common/demand_engine/data/demands/todo-infer.yaml), [routes](ai_new/modules/agent_common/demand_engine/data/demands/ticket-models.yaml) and [index reuse](ai_new/modules/agent_common/demand_engine/data/demands/todo-tools.yaml).

Run `python -B scripts/pc_model.py USER@HOST` on the PC with a trusted SSH host key and key-based login. The Windows task HivePCModel starts the relay on sign-in. The PC must stay awake. The remote console selects the PC profile when available. Files and program execution stay on the ticket server. Existing tickets retain their profile name. Rebinding a profile changes the model used for future requests without rewriting earlier turns.
