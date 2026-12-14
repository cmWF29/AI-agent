# Multi-server deployment with one public entry and private executors

Use this guide to choose where clients connect, place executors, handle dynamic addresses and restrict node ports. It also maps those decisions to repository fields. The operations console shows node roles, exposure and health while keeping private addresses out of the read-only view.

For application setup, see the [installation guide](install_skill.md). See the [architecture contract](ARCHITECTURE.md) for module boundaries and the [design philosophy](DESIGN-PHILOSOPHY.md) for how to assess a design decision. The examples below use illustrative addresses and placeholders. They are deployment templates, with outstanding verification listed in section 10.

## 1. Constraints

- A simple static forwarding rule for a public `IP:port` has one destination. Distributing traffic for that same endpoint across machines requires a routing or balancing layer.
- Multiple nodes can share one public entry. Keep executors on the private network. Only the control plane needs public reachability.
- The console holds state. Login sessions, drafts and work in progress depend on sessions and leases. Keep a client on the same entry backend. Round-robin routing without affinity can break that state. See section 4.

## 2. Recommended topology

- The **entry node** uses `role: entry` and `public_exposed: true`. It is the sole public entry point. It handles HTTPS, TLS termination, login and reverse proxying, potentially through a front proxy. Clients connect only through this entry.
- **Executors** use `role: executor` and `public_exposed: false`. Give them private connectivity and keep their listeners off the public network. The control plane dispatches work through a private API, SSH forwarding or WireGuard. Executor status and artifacts flow back to the control-plane records.
- The **operations view** shows the role, exposure and health of each node. Only `endpoint_masked` reaches the read-only view. Private IPs, ports and socket paths stay on the control plane.

### Network diagram

```text
                       Public network
  Browser --------------------------------+
                                          | HTTPS 443, TLS and login
                                          v
                              +-------------------------+
                              | Entry node              | public_exposed=true
                              | Control plane and proxy | Sole public entry
                              +-----------+-------------+
                           Private API / SSH / WireGuard
                 +------------------------+--------------------+
                 v                        v                    v
         +---------------+       +---------------+     +---------------+
         | Executor      |       | Executor      |     | Executor      | Private only
         | public=false  |       | public=false  |     | public=false  |
         +---------------+       +---------------+     +---------------+
  Executors can initiate registration outbound. The entry need not dial in.
```

### Connection directions

```mermaid
flowchart TB
  Client[Browser] -->|HTTPS 443| LB[Nginx or HAProxy - TLS termination and login]
  LB --> Entry[Public entry node - control plane]
  Entry -->|Private API / SSH / WireGuard| Ex1[Private executor]
  Entry -->|Private API / SSH / WireGuard| Ex2[Private executor]
  Ex1 -.->|Outbound registration| Entry
  Ex2 -.->|Outbound registration| Entry
```

## 3. Connect executors

| Channel | Direction | When to use it | Configuration |
| --- | --- | --- | --- |
| Private API | Entry → executor | Nodes share a VPC or LAN | Allow only the entry's private address through the executor port. |
| SSH tunnel | Entry → executor via forwarding | No direct layer-2 connectivity and only a jump host is available | Create a forward per node and close it when finished. |
| WireGuard | Entry ↔ executor | Encrypted links between data centers or subnets | Assign static tunnel addresses and bind node ports to the tunnel interface. |
| Outbound registration | Executor → entry | Executor behind NAT with no inbound route | Let the executor open the connection. The entry need not initiate one. |

The control plane owns assignments, leases, fencing and migration records. Executors neither contact each other directly nor reveal their addresses to clients.

## 4. Options when several machines must serve public traffic

The standard topology needs only one entry. Use these options when several machines really must serve public clients.

### A. Separate public IP addresses

Assign each machine a public IP, create separate DNS records and terminate TLS on each host. Routing is simple and entries have independent state. Each additional entry requires another public IP and adds cost.

### B. Destination NAT on separate ports

Use the public port to choose a backend on a shared public IP.

```text
<public-ip>:8443 -> <machine-1>:8787
<public-ip>:8444 -> <machine-2>:8787
```

Each standard port, `80` or `443`, maps to one machine under static forwarding. Use higher ports for other services or route by hostname or path as in option C. Clients must specify the port. Certificates generally identify hostnames. Separate ports do not create separate domain names.

### C. Route by hostname or path through Nginx or HAProxy

Terminate TLS at the front proxy. Select entry backends using the hostname (`server_name`) or path (`location`).

**Require session affinity.** Keep a client on its original backend throughout login and work in progress.

- In open-source Nginx, use a consistent hash on the session cookie, for example `hash $cookie_hive_token consistent;`. Use a `map` with a source-address fallback when the cookie is absent, as in section 7. For an address-only policy, `ip_hash;` is a separate alternative. Nginx Plus also supports `sticky cookie`.
- In HAProxy, use `cookie <name> insert indirect nocache` and assign each backend a `cookie` value.
- Separate hostnames may target different backends. When routing by path, check application and frontend route prefixes for conflicts. Preserve SSE streaming and forward WebSocket Upgrade headers.

| Option | Public IPs | Affinity | Suitable for |
| --- | --- | --- | --- |
| A. Independent IPs | One per machine | Independent entry per address | A few backends where IP costs are acceptable |
| B. Port-based DNAT | One shared address | Each port selects a fixed backend | Temporary exposure or internal use |
| C. Front proxy | One shared address | Session affinity required across entry backends | Multiple entry hostnames or paths |

## 5. Dynamic addresses and NAT

When a node has no stable public address, prefer a connection from the node back to the control plane. The following options have different inbound requirements.

- **Dynamic DNS and port forwarding.** The router or gateway maps a port to a private node. DDNS follows changes to the public IP. This suits a home or office entry where inbound forwarding is possible. Update the mapping when nodes change.
- **frp.** An executor or entry behind NAT connects outbound to a publicly reachable `frps` server. The proxy forwards traffic back to the private node.
- **Cloudflare Tunnel.** Run `cloudflared` on the node to connect outbound to the Cloudflare edge without opening inbound ports. Point DNS at the tunnel and terminate client TLS at the edge. Isolate tunnel addresses and credentials by profile and keep them out of frontend data.

## 6. Registration and port allowlists

- Prefer outbound connections from executors to the cloud control plane for registration, heartbeat and lease requests. A control-plane connection back to an executor is a private alternative when both share a network or a tunnel.
- Restrict the executor listener to the entry's egress IP, an approved private subnet or a tunnel address. Avoid a public `0.0.0.0` listener. Use the registered address only for control-plane scheduling.
- Expose only the proxy ports (`80` and `443`) on the public entry. Limit SSH and other management access to approved sources or a bastion host.

## 7. Minimal Nginx example

Place the maps, upstream and server blocks in the `http` context of `nginx.conf`. This proxy terminates TLS, forwards session information and supports streaming and upgrades. A single backend requires no balancing. For multiple entries, check affinity throughout login as discussed in section 10.

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

map $cookie_hive_token $entry_key {
    default $cookie_hive_token;
    ''      $remote_addr;
}

upstream ai_new_entry {
    # Replace the example private addresses with the entry backends.
    hash $entry_key consistent;
    server 10.0.0.11:8787;
    # server 10.0.0.12:8787;
}

server {
    listen 80;
    server_name ai.example.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    server_name ai.example.com;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;
    ssl_protocols       TLSv1.2 TLSv1.3;

    location / {
        proxy_pass http://ai_new_entry;
        proxy_http_version 1.1;

        # Preserve the original host, protocol and forwarding information.
        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        # Forward WebSocket upgrades and keep SSE streaming unbuffered.
        proxy_set_header Upgrade           $http_upgrade;
        proxy_set_header Connection        $connection_upgrade;
        proxy_read_timeout 300s;
        proxy_buffering off;
    }
}
```

The first `map` defines `$connection_upgrade`. The second selects the session cookie or the source address. The HTTP login guard uses the connection peer. Do not assume forwarded headers change its accounting.

## 8. Tunnel templates

Choose one channel that fits the deployment network when the control plane needs to reach a node or an entry needs public access. Outbound registration remains the default in section 6. **These templates have not been tested end to end across real networks.** Verify registration, heartbeat and lease migration through the selected channel before production use.

### 8.1 Site-to-site WireGuard

| Setting | Guidance |
| --- | --- |
| Network | Data centers or subnets where both ends can send UDP. Use private addresses over layer 3 and bind node ports to the tunnel interface. |
| Port and prefix | UDP `51820` is configurable. In the sample `10.20.0.0/24` network, the control plane uses `10.20.0.1` and executors use `10.20.0.2` and `10.20.0.3`. The example application prefix is `http://10.20.0.x:8787`. |
| TLS termination | WireGuard encrypts the tunnel. Terminate application HTTPS at the entry or front proxy and retain the application certificate. |
| Authentication | Pre-register peer public keys and optionally a preshared key. The control-plane application still verifies login sessions and node push tokens. |
| Affinity | Apply section 4C to multiple public entries over the tunnel. A single entry requires no balancing. |

Example control-plane `/etc/wireguard/wg0.conf`

```ini
[Interface]
Address = 10.20.0.1/24
ListenPort = 51820
# Keep the private key on this host. Register public keys with each peer.
PrivateKey = <control-plane-private-key>

[Peer]
# Executor A
PublicKey = <node-a-public-key>
AllowedIPs = 10.20.0.2/32
Endpoint = <node-a-public-host>:51820
PersistentKeepalive = 25

[Peer]
# Executor B
PublicKey = <node-b-public-key>
AllowedIPs = 10.20.0.3/32
Endpoint = <node-b-public-host>:51820
PersistentKeepalive = 25
```

On executor A, set the `[Interface]` address in `wg0.conf` to `10.20.0.2/24` and supply its own local private key. Configure its peer with the control-plane public key and `Endpoint = <cp-public-host>:51820`. Register an `endpoint` such as `http://10.20.0.2:8790` using the private tunnel address. Keep the public address out of that field.

### 8.2 Outbound frp connection

| Setting | Guidance |
| --- | --- |
| Network | A node behind NAT without an inbound route connects to a public `frps`. The control plane reaches the node through the proxy. |
| Port and prefix | The server listens on `7000` (`bind_port` in the original outline). Restrict the dashboard on `7500` to private or allowlisted access. Map `remote_port = 8791` to `127.0.0.1:8790`. The example prefix is `frp://node-a.example:8791`. |
| TLS termination | Use TLS between `frpc` and `frps`. The original outline called this `tls_only = true`. Application TLS still terminates at the entry. Restrict public access on `frps` to `7000` and necessary proxy ports. |
| Authentication | Provision the same `auth.token` on `frps` and its clients. Use `nodes.node_token` separately at the application layer. Isolate proxies by user or group. |
| Affinity | A TCP proxy port selects a fixed backend. Keep cookie affinity when exposing multiple console entries. |

Example public server `frps.toml`

```toml
bindAddr = "0.0.0.0"
bindPort = 7000
auth.method = "token"
auth.token = "<shared-token-provisioned-outside-git>"
transport.tls.force = true
# Keep the dashboard private or restrict its sources.
webServer.addr = "127.0.0.1"
webServer.port = 7500
```

Example node client `frpc.toml`

```toml
serverAddr = "frps.example.com"
serverPort = 7000
auth.method = "token"
auth.token = "<shared-token-provisioned-outside-git>"
transport.tls.enable = true

[[proxies]]
name = "node-a-agent"
type = "tcp"
localIP = "127.0.0.1"
localPort = 8790
remotePort = 8791
```

The earlier client sketch used `transport.tls.only = true`. Verify the server and client TLS options against the deployed frp release before using this template.

### 8.3 Outbound Cloudflare Tunnel

| Setting | Guidance |
| --- | --- |
| Network | `cloudflared` connects outbound to the Cloudflare edge without opening inbound ports on the entry or node. Point the hostname CNAME to the tunnel. |
| Port and prefix | Map `https://ai.example.com` to the local service at `127.0.0.1:8787`. |
| TLS termination | The edge terminates client TLS. The tunnel encrypts the edge-to-`cloudflared` leg. The example uses HTTP on loopback. For encrypted origin connections, configure HTTPS with an Origin Certificate. |
| Authentication | Optionally apply email or OIDC rules in Cloudflare Access. The application still checks login sessions and node tokens. Keep tunnel credentials separate by profile and outside the frontend. |
| Affinity | Use session-cookie affinity at the edge for multiple stateful console backends. |

Example `~/.cloudflared/config.yml`

```yaml
tunnel: "<tunnel-uuid>"
credentials-file: "/home/node/.cloudflared/<tunnel-uuid>.json"
ingress:
  - hostname: ai.example.com
    service: http://127.0.0.1:8787
  - service: http_status:404
```

Replace the tunnel name, route DNS to the tunnel and start it.

```bash
cloudflared tunnel route dns "<tunnel-name>" ai.example.com
cloudflared tunnel run "<tunnel-name>"
```

Use Cloudflare Tunnel primarily for public entry access. Keep execution endpoints private as in section 2.

### 8.4 Channel comparison

| Channel | Direction | Initiator | Encryption | Suitable network | Still untested |
| --- | --- | --- | --- | --- | --- |
| WireGuard | Site ↔ site | Either side | Tunnel and application | Layer-3 connectivity between data centers | Cross-site handshake and private port binding |
| frp | Node → frps → control plane | Outbound node client | frpc ↔ frps tunnel | A node behind NAT | Proxy callback and token isolation |
| Cloudflare Tunnel | Entry → Cloudflare edge | Outbound `cloudflared` | Edge TLS and tunnel | Public access without inbound listeners | Tunnel ingress and Access policies |

## 9. Repository contracts

| Deployment concern | Contract and implementation |
| --- | --- |
| Node ownership | The node row's `role` is `entry` or `executor`. The default is `executor`. |
| Public exposure | Set `public_exposed` to `false` for a private executor and `true` for the public entry. Configure this flag explicitly for an entry. |
| Private addresses | The read-only view removes `endpoint`. `endpoint_masked` keeps the scheme where available and masks host, port and socket path. |
| Registration | `nodes.register` handles regular registration. For outbound push, use `nodes.push_register` and `nodes.push_heartbeat` at `POST /api/rpc/nodes/push_register` and `POST /api/rpc/nodes/push_heartbeat`. These routes bypass the human session check. Set `nodes.node_token` before exposure because an empty secret disables the node-token check. Entry-initiated connections are a private fallback. |
| Default credentials | With `server.auth.enabled` on, an empty password hash or the default username and default password together trigger a startup warning and a console banner. Change default credentials before production. |
| Password changes | When authentication is enabled, an existing session is required. The old digest must be nonempty and match the configured digest. An empty configured digest cannot initialize an account anonymously. |
| HTTP entry | Use GET only for allowlisted reads and POST for writes. Public routes have an explicit allowlist. Bodies larger than `server.max_body_bytes` yield HTTP 413. The server rejects chunked request bodies. |
| Failed logins | With `server.auth.login_guard` enabled, count `ip:<peer>` and `pair:<peer>\|<user>`. At `max_failures`, block even a correct password for `lock_seconds`. The `agent/auth/login-throttle.json` ledger uses compare-and-swap (CAS). A failed ledger update returns 503 and denies access. |

Inspect [node roles and masking](../ai_new/modules/agent/nodes/private/_pure.py), the [node API](../ai_new/modules/agent/nodes/data/api.yaml), [push registration](../ai_new/modules/agent/nodes/__init__.py), [authentication](../ai_new/modules/agent/auth/__init__.py), [configuration defaults](../ai_new/modules/agent_common/config/data/config.default.yaml) and the [HTTP server](../ai_new/modules/agent_common/http/private/_server.py). The [operations console](../ai_new/modules/agent/web/data/console/) displays node type, masked endpoint, exposure and read-only cloud channel information.

## 10. Outstanding verification and limits

- **Real networks.** No end-to-end test has established that the section 8 templates work between data centers, behind NAT or through the Cloudflare edge. Exercise registration, heartbeat and lease migration over the selected channel before deployment.
- **Multiple entries.** The [login page](../ai_new/modules/agent/web/data/console/login.html) sets `hive_token`. Keep the Nginx map in sync if the cookie name changes. The source-address fallback and a newly issued session cookie can hash to different servers. Verify continuity across login and use persistent proxy affinity or shared session state if necessary. A cookie hash alone cannot guarantee the original backend.
- **Node coordination.** Registration, leases and migration records use `store.cas` to compare the expected value under a cross-process file lock. The files remain local to one host. Multiple VPS instances must share one authoritative ledger through storage that preserves the required locking and replacement semantics, or use a remote coordinator. Verify those semantics before relying on NFS or an object-store mount. Independent local files cannot coordinate the fleet.
- **Login throttling.** Each entry sees only its own failures with a local `agent/auth/login-throttle.json` ledger. Use shared storage with suitable concurrency guarantees or a remote coordinator for global protection against credential stuffing.
- **Execution isolation.** With `bwrap` selected, the [shell runner](../ai_new/modules/agent_common/exec/private/_runner.py) creates a mount namespace per invocation, binding ticket work to its own directory and shared layers. The described Linux profile has no seccomp or cgroup resource limits and keeps `--share-net`. The original deployment review covered only path isolation on Windows. The runner now also has a `winjob` option gated by a Job Object probe. [`scripts/node_worker.py`](../scripts/node_worker.py) is a scripted simulation of cross-host coordination. It does not execute real tasks.
