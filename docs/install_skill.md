# Install and verify Hive on a clean machine

Interface labels in this guide are translated. The linked view specifications show the wording used by the running console.

Use this guide to install dependencies, configure an instance, start it, run acceptance checks and diagnose failures. The [README](../README.md) maps the project. See the [design philosophy](DESIGN-PHILOSOPHY.md) and [architecture contract](ARCHITECTURE.md) for design decisions and module boundaries.

## 1. Prerequisites

| Item | Requirement | Notes |
| --- | --- | --- |
| Operating system | Linux, macOS or Windows | Linux is recommended for production. Examples use Bash. On Windows, adapt shell syntax and use `\` where necessary. |
| Python | Use the version in [`.python-version`](../.python-version), currently 3.13. | Check with `python3 --version`. The earlier guide listed 3.10+ and reported testing on 3.12. Commands below use `python3`. On Windows, `py -3.13` selects that interpreter. |
| Network | Access to the configured LLM endpoint for chat | Speech recognition runs locally and offline. |
| Microphone | Only for voice input in the browser | Skip this if speech recognition is disabled. |

### 1.1 Python packages

The basic backend needs PyYAML in addition to the standard library.

```bash
python3 -m pip install pyyaml
```

For the repository checks and the cloud module's encryption support, install the [CI dependencies](../scripts/requirements.txt) from the repository root after cloning. They include PyYAML, `cryptography`, `coverage` and `playwright`.

```bash
python3 -m pip install -r scripts/requirements.txt
```

The optional `vosk` package enables local automatic speech recognition (ASR). The application starts without it. With a model present, selecting `Voice` without the package yields `engine_unavailable`. See section 6 for the model and other errors.

```bash
python3 -m pip install vosk  # Optional speech recognition
```

## 2. Get the code

Use an HTTPS clone URL if SSH is unavailable. Replace the placeholder with the repository URL.

```bash
git clone "<repository-url>" ai_new_repo
cd ai_new_repo
```

Run commands from the directory containing these entries.

```text
agent_start.py          Application entry point
test_start.py           Acceptance runner
ai_new/modules/         agent_common for shared capabilities
                        agent for business capabilities
                        agent_test for independent review
```

## 3. Configure the instance

Create `ai_new/modules/agent_common/config/data/config.yaml` for local overrides if needed. Git ignores this file. The [loader](../ai_new/modules/agent_common/config/private/_loader.py) deep-merges it over [`config.default.yaml`](../ai_new/modules/agent_common/config/data/config.default.yaml) in the same directory. Specify only the fields you want to change. Use a separate, seeded data root for experiments and keep live data and credentials outside the checkout. A named `config.get` lookup can return secrets. Keep its output out of reports.

### 3.1 Minimal local development configuration

For an isolated loopback instance without authentication, use this example in the active `config.yaml`. Replace the model placeholders with your gateway settings.

```yaml
server:
  host: 127.0.0.1
  port: 8787
  auth:
    enabled: false  # Loopback development only. See section 3.3 before exposure.
llm:
  base_url: "https://<model-gateway>/v1"
  api_key: "<api-key>"
  model: "<model-name>"
  timeout: 120
  temperature: 0.3
```

The console and local read endpoints can work without a configured model. Chat needs a working `llm.base_url`, a model and any credentials the gateway requires.

### 3.2 Environment overrides

| Variable | Effect | Configuration |
| --- | --- | --- |
| `AI_NEW_PORT` | Overrides the listening port in the file | `server.port` |
| `AI_NEW_LLM_BASE_URL` | Overrides the model endpoint, including for a local stub | `llm.base_url` |
| `AI_NEW_DATA` | Redirects module data to an external root | Defaults to each module's `data/` directory when unset |

**Do not point `AI_NEW_DATA` at an empty directory.** Requirements, seed data and prompts ship in module data directories. An unseeded root can yield an empty requirement list or `no_demand`. For a clean local checkout, leave it unset unless you have staged the data. For isolation, migration or deployment, copy each clean module's `data/` contents into `<root>/<group>/<module>/`. For example, the configuration files go directly in `<root>/agent_common/config/`. Preserve that structure for all modules.

### 3.3 Enable login before network exposure

A non-loopback bind with `server.auth.enabled: false` fails at startup. Enable authentication and supply a username and a password digest. The application expects the lowercase hexadecimal SHA-256 digest of the UTF-8 bytes of `salt + ":" + password`.

Generate a fresh random salt and digest locally. Enter the intended password at the prompt and protect the output.

```bash
python3 - <<'PY'
import getpass, hashlib, secrets
pwd = getpass.getpass("Password: ")
salt = secrets.token_hex(16)
print("salt:", salt)
print("password_hash:", hashlib.sha256((salt + ":" + pwd).encode("utf-8")).hexdigest())
PY
```

Copy the values to the active `config.yaml`. This example uses port 8788 on all interfaces. Keep `127.0.0.1` when only a local proxy needs access.

```yaml
server:
  host: 0.0.0.0
  port: 8788
  auth:
    enabled: true
    username: "<login-name>"
    salt: "<generated-salt>"
    password_hash: "<generated-hash>"
    ttl: 86400
```

After signing in, open [`My account`](../ai_new/modules/agent_common/demand_engine/data/demands/view-user.yaml) and choose `Change password`. The earlier top-bar label was `Password`. This form changes the current password. It does not manage roles or permissions.

## 4. Start the application

```bash
python3 agent_start.py
```

With the default settings, open [the console](http://127.0.0.1:8787/). Adjust the URL for your configured host, port and TLS settings. When authentication is required, an invalid session redirects to `login.html`.

- `GET /api/health/live` is the public liveness probe. Expect `{"ok": true, ...}`.
- `GET /api/modules` lists the loaded modules. Supply authentication when required.

To leave the process running in the background on Linux, use a suitable local log location.

```bash
setsid nohup python3 agent_start.py > run.log 2>&1 < /dev/null &
```

After changing transport deployment settings, rebuild the generated bindings. The compiler reads source and deployment settings before assembly, writes the bindings and leaves running processes alone.

```bash
python3 agent_start.py --compile-transport
```

## 5. Run acceptance checks

```bash
# Run all enabled checks.
python3 test_start.py

# Select a single check by manifest ID.
python3 test_start.py --only structure
python3 test_start.py --only demands

# Also launch a temporary application instance.
python3 test_start.py --smoke
```

Use the [acceptance manifest](../ai_new/modules/agent_test/data/checks.yaml) for current IDs and scope. The original six groups were `structure`, `assembly`, `language`, `transport`, `behaviour` and `demands`. The [runner](../test_start.py) now uses enabled manifest entries. Require the selected checks to pass. Run smoke checks in isolation. They launch the application, inspect startup, modules, requirements, hook subscriptions, the console and the operations log, then stop it.

The earlier clean-checkout baseline reported two fixture failures in [`test_core.py`](../ai_new/modules/agent_test/private/test_core.py).

- `test_project_purge_cascades_children`
- `test_ticket_artifact_project_follows_ticket`

That run could not locate the expected ticket and artifact files in temporary data. Its pass criterion allowed only those two failures and required every other case, including requirement contracts, architecture checks and view bindings, to pass. Investigate any current failure against the active checkout. The old run grants no standing exemption.

## 6. Optional local speech recognition

The [ticket thread](../ai_new/modules/agent_common/demand_engine/data/demands/view-ticket-thread.yaml) and [secretary view](../ai_new/modules/agent_common/demand_engine/data/demands/view-secretary.yaml) both declare `Voice`. In a supported conversation input, select it to start recording and press again to stop. The transcript fills the input for review and editing. Send it manually.

### 6.1 Install the engine

If `python3 -m pip` reports `No module named pip`, install pip first. On Debian or Ubuntu, use the system package below with the appropriate privileges. Other distributions have equivalent packages.

```bash
apt-get install -y python3-pip
python3 -m pip install vosk
```

### 6.2 Install the small Chinese model

Keep model packages out of Git. The previously tested [`vosk-model-small-cn-0.22`](https://alphacephei.com/vosk/models/vosk-model-small-cn-0.22.zip) is about 42 MB and uses 16 kHz audio. It runs offline on the CPU with the Vosk wheel and requires no ffmpeg.

Extract the inner `vosk-model-small-cn-0.22/` directory's contents into the active ASR module's `models/cn/`. The default path is

```text
ai_new/modules/agent/asr/data/models/cn/
```

Place `am/`, `conf/`, `graph/`, `ivector/` and the other model files directly there so Vosk's `Model` can read them. Avoid an extra nested model directory. The browser resamples audio to 16 kHz mono PCM WAV before upload. The backend accepts uncompressed PCM WAV.

### 6.3 Missing components and model errors

[The engine](../ai_new/modules/agent/asr/private/_engine.py) loads on demand. These structured errors appear in the UI and do not block application startup.

| HTTP status | Code | Cause |
| --- | --- | --- |
| 503 | `model_missing` | The model directory is absent or empty. This check runs first. |
| 503 | `engine_unavailable` | The Vosk package is unavailable. |
| 503 | `model_load_failed` | The model is damaged or could not load. |

## 7. Troubleshooting

| Symptom | What to check |
| --- | --- |
| `no_demand` or an empty requirement list | Check the `AI_NEW_DATA` layout. For a clean local run, unset it to use the bundled data. |
| Port already in use | Change `server.port` or `AI_NEW_PORT`. Leave ports used by supervised processes alone. |
| HTTP 401 or a redirect to login | Sign in again if the token or session is invalid. Only an isolated loopback instance may disable `server.auth.enabled` for debugging. |
| No reply or a model error | Check `llm.base_url`, `llm.api_key`, `llm.model` and gateway connectivity. The earlier guide called HTTP chat `llm.mode=api`. The [current adapter](../ai_new/modules/agent_common/llm/__init__.py) sends HTTP requests directly. |
| Speech engine unavailable | Follow section 6 to install Vosk and populate `models/cn/`. Use the error code to identify the missing component. |
| Empty transcript | Silence or too little audio can yield `empty_transcript`. Record a clear sample again. |
| Assembly fails at startup | Read the stderr traceback and run `python3 test_start.py --only structure` to identify module or route-registration issues. |

## 8. VPS deployment checklist

1. Place the code in the target directory, for example `/opt/ai_new`. Install PyYAML with `python3 -m pip install pyyaml` and any required optional packages.
2. Follow section 3.3 and the [deployment topology](deploy-topology.md). Set the host, service port, authentication and LLM settings. Use `server.host=0.0.0.0` only when the service needs to listen on all interfaces. Restrict access to the intended entry point.
3. For speech input, stage the model in `agent/asr/data/models/cn/` or its external-root equivalent.
4. Start the service in the background and check `GET /api/health/live`.
5. Open the console, create a ticket and send a message. Confirm that the session, artifacts and knowledge records persist.

## 9. Quick reference

| Task | Entry point |
| --- | --- |
| Start | `python3 agent_start.py` |
| Run acceptance checks | `python3 test_start.py [--only <id>] [--smoke]` |
| Check liveness | `GET /api/health/live` without authentication |
| Run a callable requirement | `POST /api/rpc/demand_engine/run` with `{"id": "<requirement-id>", "input": {...}}` |
| Find requirement definitions | [Requirement directory](../ai_new/modules/agent_common/demand_engine/data/demands/) — `*.yaml` |
| Inspect acceptance scope | [`checks.yaml`](../ai_new/modules/agent_test/data/checks.yaml) |
| Inspect the capability route matrix | [`capability-routes.yaml`](../ai_new/modules/agent_common/api/data/capability-routes.yaml) |
