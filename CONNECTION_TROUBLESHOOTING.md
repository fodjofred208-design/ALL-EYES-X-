# ALL EYES X — connection and console troubleshooting

Use only on systems you are authorized to administer. Local lab checks do not prove the Windows server, firewall, tailnet or remote clients are correctly configured.

## Changes and limits

- Initial registration no longer waits for external public-IP and geolocation lookups. Those lookups still run in the background and their results are sent in a heartbeat. Local system information and hardware collection can still take time. These lookups contact external services as before.
- Agent URLs ending in a slash are handled, invalid URLs and HTTP failures are reported more clearly, and the downloadable agent matches the client. Existing agents must be updated and restarted.
- Flask and the client launch with unbuffered output. The launcher starts separate processes whose output goes to separate files, so their banners do not all appear in the launcher window. The server banner no longer prints a hard-coded IP or development credentials.
- Vite interactive-terminal clearing is explicitly enabled. Redirected log files are not interactive terminals and do not clear in the same way.
- WebSocket errors were not muted. ECONNABORTED can have several causes, including disconnects, restarts, proxy, backend or network issues. Both WebSocket and polling worked through Vite in an isolated lab, but the Windows error was not reproduced there.

## Windows server

Back up the existing installation and database before updating. From the project root, install dependencies using the project README, then run in PowerShell:

```powershell
.\start_all.ps1
```

Use `-NoClient` to skip the local agent, or `-NoCaddy` if Caddy is unavailable. The launcher skips a port already listening without verifying the owner. Identify stale processes before stopping them. Follow output and errors in separate terminals:

```powershell
Get-Content .\logs\flask.out.log -Wait
Get-Content .\logs\flask.err.log -Wait
Get-Content .\logs\vite.out.log -Wait
Get-Content .\logs\vite.err.log -Wait
Get-Content .\logs\client.out.log -Wait
Get-Content .\logs\client.err.log -Wait
```

Alternatively run `.\.venv\Scripts\python.exe -u server\app.py` and `npm run dev` in separate interactive terminals at the project root. Logs can contain sensitive information; redact them before sharing.

## Distinguish addresses

On the server try `http://127.0.0.1:8080` (if Caddy is running) or `http://127.0.0.1:5173` (if Vite is running). On another device, 127.0.0.1 means that device, not the server. On the server:

```powershell
Test-NetConnection 127.0.0.1 -Port 5000
Test-NetConnection 127.0.0.1 -Port 5173
Test-NetConnection 127.0.0.1 -Port 8080
Get-NetTCPConnection -State Listen | Where-Object LocalPort -in 5000,5173,8080 | Select-Object LocalAddress,LocalPort,OwningProcess
tailscale ip -4
tailscale status
tailscale serve status
tailscale funnel status
```

From an authorized Windows peer on the same tailnet, substitute the actual server IP for the placeholder:

```powershell
Test-NetConnection <SERVER_TAILSCALE_IP> -Port 5000
Test-NetConnection <SERVER_TAILSCALE_IP> -Port 5173
```

For a same-LAN test, use the server's LAN address instead. Serve HTTPS and a direct IP:port use different routes: a working link does not prove a direct port is reachable. Check bind address, Windows Firewall profile/rules and tailnet access policy; restrict any necessary access to authorized devices. A listening port does not prove the correct application owns it.

Tailscale Funnel can expose a service publicly, unlike normal tailnet-only Serve. Do not expose Flask or Vite publicly or enable Funnel for this system: agent endpoints lack strong agent authentication and the platform is not hardened for public access.

## Client connection

Update the agent on each authorized client and start it visibly:

```powershell
python -u .\client\client.py http://<SERVER_TAILSCALE_IP>:5000
```

For a client on the server use `http://127.0.0.1:5000`. A verified Tailscale Serve HTTPS base URL may also be used where accessible; verify certificate, route and access policy. Direct HTTP is unencrypted at the application layer; use it only on an appropriately protected and restricted network. The command-line URL wins over `ALL_EYES_SERVER`, which wins over the built-in default.

If the agent does not print `Connecting`, inspect local OS/hardware discovery. If it reports `Connection failed`, test host and port from that exact machine and inspect firewall and tailnet policy. If it reports an HTTP or non-JSON response, verify that it reached the intended Flask server rather than a different service or login page. If it registers and then goes offline, inspect heartbeat, backend and network logs; inventory collection can still block the main loop and needs profiling on the affected machine.

## Information needed for further diagnosis

Provide the exact non-secret address that fails and whether you opened it on the server, a LAN client or a tailnet client; include the time, redacted matching Vite/Flask/client logs, and relevant port test results. Do not share passwords, secret keys, recovery phrases or private device information. Repeat the checks on the actual Windows machine before concluding that the issue is resolved.
