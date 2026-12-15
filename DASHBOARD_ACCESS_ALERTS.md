# Dashboard login access alerts

The server records a `DASHBOARD ACCESS` warning when the login page is requested/rendered and when a login is attempted, succeeds, fails or is blocked. These are **observations, not proof of an intruder**: legitimate people, monitoring tools and bots can trigger them. Visits from the same source are deduplicated for 30 seconds and limited to 60 per minute; login attempts are not deduplicated. In development mode, the React login page sends a small event to Flask because Vite serves the page. If JavaScript is blocked, this frontend event cannot run. Direct Flask `/login` requests are also recorded.

The alert contains the network peer, a separately labelled forwarded-IP candidate (if any), the selected source and how it was derived, and a browser User-Agent. **Browser MAC address and computer name are unavailable**, so the log says so. Browsers do not expose those values to a website. IP, forwarded headers and User-Agent are not verified identities and may be masked, shared, relayed or spoofed. Login credentials are not included in the new alert. Existing authentication logs may contain the submitted username.

## Where to see alerts

When starting with `start_all.ps1`, Python logging is normally redirected to `logs\flask.err.log`; follow it in a separate PowerShell window:

```powershell
Get-Content .\logs\flask.err.log -Wait
```

When starting Flask in an interactive terminal, warnings appear in that terminal. This implementation logs to the server terminal/file; it **does not create a Windows desktop popup**. Existing login success/failure dashboard notifications remain separate. Logs contain IPs and browser details, so limit access, apply an appropriate retention policy, and redact before sharing. Visit logging is rate-limited and is not a complete security audit trail.

## Source IP and proxies

By default the alert trusts only the actual network peer. With Caddy or Tailscale this is commonly a loopback/proxy address, **not the visitor's address**. A forwarded value is shown separately as `forwarded_ip_unverified` and is not used for location lookup by default. Never interpret it as proven identity.

The optional `AEX_ALERT_TRUSTED_PROXIES` environment variable accepts comma-separated **exact IP addresses**, not CIDR ranges. Only configure it after verifying the real proxy chain, confirming that the trusted proxy sanitizes forwarding headers, and restricting direct Flask access so untrusted clients cannot bypass or impersonate the proxy. For example, if a qualified administrator verifies that the only direct proxy is loopback:

```powershell
$env:AEX_ALERT_TRUSTED_PROXIES = '127.0.0.1,::1'
```

Set it in the same terminal before launching Flask. The selected address is the nearest valid `X-Forwarded-For` hop and is labelled `proxy-reported (verify)`; additional Tailscale/Caddy hops may mean it still identifies another proxy rather than the visitor. Validate the result on the actual network. This setting changes the new alert's attribution only; it does **not** fix the existing authentication code's separate trust of forwarded headers for lockout/auditing. Do not expose the application publicly while agent/socket authentication and proxy-trust gaps remain.

## Approximate location and privacy

The user selected an external lookup. For a globally routable selected IP, the server may send that IP to `https://ipapi.co/` in a background HTTPS request and later log a separate `DASHBOARD GEO` line. Private, Tailscale, loopback, reserved and unknown addresses are not looked up. The result is only approximate (often an ISP or VPN location), can be wrong or unavailable, and is not a physical-device locator. Requests are bounded and rate-limited (at most 10 new IP lookups per minute and one per IP per hour per process); failures do not block login. Untrusted forwarded values are not used for lookup. This exposes selected public IPs to the provider and is subject to its service and privacy terms.

To disable external lookups before starting Flask:

```powershell
$env:AEX_LOGIN_GEOLOOKUP = '0'
```

Rebuild the frontend with `npm run build` before using stable mode, and restart the server after updating its source. This feature does not add operating-system notifications, identify every human, secure the dashboard, or guarantee that a remote network IP/location can be determined.

## Authenticated page navigation

Dashboard navigation is logged as `DASHBOARD NAVIGATION` on the Flask terminal (or, when started via the project script, follow `Get-Content .\logs\flask.err.log -Wait`). It contains the signed-in account, allowlisted page name, direct peer IP, and `viewer_device: not verified`. Behind Caddy the peer is normally the proxy, not the browser. These are best-effort browser-reported events, not tamper-proof access records: a browser can suppress or forge its own reports. Selecting an agent in the dashboard does not establish that agent as the viewer. No navigation message is sent to the notification bell, because the existing notification socket is globally broadcast.

## Agent routes and Windows inventory

With no URL configuration, the agent tries loopback, `https://all-eyes-x-server.bittern-adelie.ts.net`, then `http://100.70.239.62:5000`. Verify these addresses and ports against your own Caddy, firewall and Tailscale setup; they are not detected or configured automatically. An explicit command-line URL or `ALL_EYES_SERVER` remains the only candidate by default. To specify ordered alternatives in PowerShell, for example:

```powershell
$env:ALL_EYES_SERVERS = 'https://your-server.example,http://100.x.y.z:5000'
python .\client\client.py
```

A command-line URL takes priority and the list supplies its alternates. If both environment variables are set without a command-line URL, `ALL_EYES_SERVERS` takes priority. Probes use the application endpoint; ping is informational and is not required. Network labels are hints, not proof of LAN, VPN or physical location. HTTP is unencrypted by the application; use it only on a trusted, protected network. Certificate validation errors stop automatic fallback rather than silently downgrade TLS. Once connected, automatic switching requires the same backend process ID; this is a consistency check, **not authentication**. Restart the agent after verifying the server if the backend process has restarted and the alternate is refused. A server that does not provide the identity endpoint cannot support this automatic failover.

Fixed Windows hardware inventory queries use PowerShell CIM instead of requiring `wmic`; managed inventory aliases use CIM or registry queries. PowerShell, CIM and appropriate access rights must be available; Windows behavior should be verified on the actual machine. Custom shell commands entered by an operator are not rewritten.
