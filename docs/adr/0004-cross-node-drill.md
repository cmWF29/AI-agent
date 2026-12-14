# ADR 0004 — Place the two-node drill and authenticate the node channel

**Adopted** on 2026-12-12.

The Windows ↔ VPS drill extends the coverage of `scripts/node_drill_net.py`. Loopback results alone could not establish cross-host behavior.

## Decision

1. **Run the control plane on the VPS and the executor on Windows.** The executor initiates every connection. The VPS had public IP `104.168.148.112`, while Windows sat behind NAT with no reachable address for callbacks. The drill therefore used a real control plane on VPS port 8788. The Windows executor used [node_agent.py](../../scripts/node_agent.py) to register and send heartbeats outbound.
2. **Separate the cross-host drill from the loopback drill.** The decision called for a new `scripts/node_drill_cross.py` and retained [node_drill_net.py](../../scripts/node_drill_net.py) for the 26 loopback assertions covering the algorithms. The latter binds an in-process control plane stub to `127.0.0.1` and launches workers as local subprocesses. Supporting remote process startup, retrieving logs and state across hosts, and handling NAT would have required a near rewrite. Using the real service also gave stronger evidence by testing actual leases and fencing in place of stub fields.
3. **Expose only the node push routes to clients without user sessions.** The HTTP session gate exempts `nodes.push_register` and `nodes.push_heartbeat`. The node module authenticates them with the shared secret `nodes.node_token`. A node has no human session credentials and could never register behind a session gate on an authenticated deployment. Other node writes (`register`, `heartbeat`, `acquire`, `reassign`) stay behind that gate. See [test_nodes_push_public.py](../../ai_new/modules/agent_test/private/test_nodes_push_public.py).
4. **Set node TLS trust through `SSL_CERT_FILE`.** The VPS certificate's subject alternative names (SANs) included `IP:104.168.148.112`. Windows could verify the connection by trusting that same certificate. The node client needs no `--insecure` switch.

## Rejected alternatives

- **Add `--remote` to `node_drill_net.py` and launch the remote worker over SSH.** Windows lacked sshd and the VPS could not connect back through NAT.
- **Give each node `server.token` as a session credential.** This would distribute administrator access to the least protected hosts. It also conflicts with `Q.auth.who` in `nodes-push-register`, which specifies a constant-time comparison of the shared token.
- **Turn off `auth.enabled` to let push requests through.** This would disable production authentication for the sake of a drill.

## Consequences

Configure `nodes.node_token` on both ends. The [token check](../../ai_new/modules/agent/nodes/private/_pure.py) allows requests when the expected secret is empty, consistent with open development mode. Deployment scripts must explicitly set the secret.

Open the cross-host drill port temporarily on the VPS only. Close it when the drill ends so it adds no permanent exposure.

## Current checkout

The planned `scripts/node_drill_cross.py` is absent from this checkout. [drill_matrix.py](../../scripts/drill_matrix.py) contains cross-host scenarios documented in [ADR 0006](0006-drill-findings.md). Its own `--insecure` option belongs to the drill client. The node client still uses certificate verification.
