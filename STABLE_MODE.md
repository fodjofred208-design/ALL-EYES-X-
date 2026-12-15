# ALL EYES X stable-use mode

This is an opt-in alternative to the existing development mode, not a promise of a bug-free or production-hardened service. It preserves React, Flask, Socket.IO, SQLite, the client agent, Caddy and Tailscale. Use only on authorized systems.

## How it works

Stable path: browser → Tailscale Serve, if configured → Caddy :8080 → Flask :5000 → built React dashboard / API / Socket.IO. The Python agent continues using its configured URL. Vite is not started by the stable launcher and is not in the Caddy stable request path. This eliminates Vite proxy errors on this path, not network interruptions or failures in other components. Existing development mode and `caddy/caddyfile` are unchanged; the new separate `caddy/caddyfile.stable` is used only in stable mode.

## Setup on the Windows server

1. Back up the installation and live SQLite data safely before updating; do not overwrite `server/aeyes_data.db` with the ZIP copy. Keep your own Caddyfile and secrets. Install Node.js, the documented Python dependencies and Caddy as described in the README.
2. Open PowerShell in the updated project root. Build the dashboard (this replaces generated files under `dist`; back up custom changes there first):

```powershell
npm ci
npm run build
```

3. Identify and stop the **existing ALL EYES X** backend and Caddy processes cleanly. Stable mode refuses to start if ports 5000 or 8080 are already occupied rather than silently using an unknown process or old Caddy configuration. Do not stop unrelated processes. Check ownership with:

```powershell
Get-NetTCPConnection -State Listen | Where-Object LocalPort -in 5000,8080 | Select-Object LocalAddress,LocalPort,OwningProcess
```

4. Start stable mode:

```powershell
.\start_all.ps1 -Stable
```

Use `-NoClient` if this server should not run a local client. `-Stable -NoCaddy` runs Flask and the built UI directly on port 5000 without Caddy; do not expose that port publicly. The script checks that `dist/index.html` and its referenced JS/CSS files exist, but cannot determine whether the build matches the latest source; rebuild after frontend changes. Port checks cannot detect every startup or application failure: inspect the logs.

5. On the server open `http://127.0.0.1:8080`. If Tailscale Serve is already configured to forward HTTPS to that Caddy port, verify it with `tailscale serve status` and use the verified tailnet URL. `-Stable -Serve` also requests a Serve configuration change; use it only if authorized and after reviewing the existing configuration. It may fail if permissions or HTTPS settings are missing. Do not assume the existing address, DNS, certificate or policy works until checked on the actual server.

6. Development mode is unchanged: use `.\start_all.ps1` without `-Stable`; it starts Vite. Do not run two instances on the same ports. Stable mode does not terminate a previously running Vite; close it manually if you no longer need it. Direct access to port 5173 is not the stable path.

## Logs, safety and known limits

- View `logs\flask.out.log`, `logs\flask.err.log`, `logs\caddy.out.log`, `logs\caddy.err.log`, and, if used, client logs. Add `-Wait` to `Get-Content` for a live view.
- On a browser refresh the current React application resets its in-memory authentication state and may show the login screen again even when the Flask session remains valid. This pre-existing behaviour was observed during browser testing and has not been changed in this update.
- Do not publish this deployment to the public internet. Tailscale Funnel is publicly reachable and is different from tailnet-only Serve. The agent and some socket endpoints lack strong agent authentication/authorization; set unique administrator credentials and secret key, restrict access with firewall and tailnet policy, and disable unintended Funnel exposure. Stable mode does not fix these security gaps.
- Built React JavaScript remains a large bundle; Vite warns it is over its default chunk size threshold. Stable mode does not fix all frontend performance issues. Inventory and other agent tasks can still delay heartbeats because work in the main loop is sequential.
- An isolated Linux lab ran a 76-case HTTP integration matrix against real Caddy and Flask, 28 frontend tests, 10 Python tests, and separate polling, WebSocket and backend-restart reconnection checks. These checks do not cover every feature, Windows process management, real clients, Tailscale, public exposure or long-term load. The Windows PowerShell launcher has not been executed on an actual Windows machine in this environment.

## Re-running the isolated integration matrix

The opt-in `tests/stable_mode_matrix.py` is destructive to its test database: it creates a test agent. Start a disposable local copy with a disposable DB, built frontend and stable Caddy first; set `AEX_STABLE_TEST_BASE` to its loopback URL plus disposable `AEX_TEST_USER` and `AEX_TEST_PASS`. Never point tests at a real system. Run `python tests/stable_mode_matrix.py` in that environment.
