# Targeted code review: remaining risks

This review covers the agent routes and Windows inventory, dashboard navigation, authentication boundaries and Socket.IO paths; it is not a complete security audit or a test of a deployed Windows/Tailscale system.

## High priority: agent identity and Socket.IO isolation

The current HTTP agent protocol does not authenticate agents. For example, `/api/register`, `/api/heartbeat`, and `/api/command/result` accept requests without proving the sender owns the device identity. A party with network access and a device ID may impersonate that device, receive its pending tasks, or forge results. The backend process ID in `/api/agent/server-info` is public and is only a failover consistency hint, not a credential.

Socket.IO connections are accepted without a dashboard session; notifications and command results are broadcast to connected sockets. Socket agent registration and heartbeat likewise do not authenticate the device. Do not assume a login screen protects these channels or that a Tailscale Funnel is private. Until a separately designed and tested agent enrollment/authentication and socket authorization mechanism is deployed, restrict all application ports and proxies to explicitly trusted, authorized machines and users using network ACLs/firewall rules. Do not expose these endpoints publicly. Network restrictions reduce exposure but do not solve impersonation by an allowed host. Retrofitting authentication requires coordination with existing agents and socket consumers to avoid disconnecting them; it has not been silently enabled in this review.

## Other limitations

- Windows inventory parsing and route-selection fixes have regression tests using mocked CIM output, but need validation on the actual Windows host. Inventory sources may be unavailable or require permissions.
- The Windows storage collector assigns physical disk model information heuristically to logical volumes; on multiple disks this can misidentify a volume's physical disk. Do not rely on this association as verified hardware mapping until it is replaced with actual Windows disk/partition associations and tested.
- Dashboard navigation events are client-reported and may be omitted or forged by a signed-in user. A proxy may appear as the direct peer; the viewer's enrolled device is not verified.
- The browser's authentication state is currently in memory, so refreshing can return the UI to login even when a server session exists.
- Stable-mode and route tests performed in isolation do not validate the production Caddy configuration, certificate, firewall, Tailscale ACLs, or hardware.
