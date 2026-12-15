# Agent functions and verification

Use the agent only on devices and networks you are authorized to administer. Update both the server and agent together and restart them. The downloadable agent at `/client.py` is kept in sync with `client/client.py`. Do not copy passwords, browser credentials or secrets into the inventory.

## Device details

After registration, hardware and software inventory are collected in a background worker and submitted to the server. The Device Detail page refreshes every five seconds, while full hardware and software collection normally repeats every five and ten minutes respectively. Collection or upload errors appear in the agent console and are retried after 30 seconds. Unavailable values remain N/A: Windows CIM availability, permissions, drivers and the machine itself determine what can be reported.

## Screen and mouse

On an authorized Windows desktop, install the optional screen/input packages into the Python environment running the agent:

```powershell
python -m pip install mss pillow numpy pyautogui
```

A desktop session and appropriate permissions are required; locked, headless or protected desktops may not be capturable or controllable. Check the agent's capability message and screenshot errors. Connect through Touch Control, choose Take Control, and verify the remote user receives the notice; queueing a notice does not prove it was displayed. Mouse coordinates are mapped to the actual displayed capture size. Keyboard input is not implemented by this mouse/touch path.

The balanced profile targets 50 FPS, and high targets 60 FPS; these are not guarantees. The console reports **acknowledged changed frames**, not a fabricated capture rate. Static screens intentionally send only periodic full frames and therefore report low FPS. CPU, resolution, encoding, network round trips and server/browser load affect real rates. Full frames are currently used so the touch viewer and HTTP fallback do not mistake image fragments for whole screens. Measure performance on the real machines.

## Terminal and scans

Terminal commands use the existing managed-command allowlist. Nmap scans are queued from Security or Analysis → Port Analysis to a selected agent, restricted to private/Tailscale targets, and require Nmap on that agent's PATH (some scan modes also need OS privileges). Commands and scans run in a background queue so a long operation does not by itself pause the heartbeat; their results are sent from the main thread. Pending work and results are in memory and can be lost if the agent exits before sending them.

## File sharing limitation

The current P2P Share page uploads files to the server and lets authenticated dashboard users download them. The chosen target is only a label; the agent does not receive the file automatically, and this is not peer-to-peer or end-to-end encrypted. HTTPS protects transport only when configured correctly. Agent delivery requires a separately designed authenticated transfer protocol and acknowledgement; it is not claimed here.

## Security boundary

The current agent HTTP endpoints and some Socket.IO events lack device authentication; see `SECURITY_REVIEW.md`. Restrict the server, Caddy and agent-facing ports to explicitly trusted devices and users, and do not expose them publicly. Network restrictions are not a replacement for device authentication.
