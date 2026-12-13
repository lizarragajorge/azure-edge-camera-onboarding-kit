# Live Architecture & Onboarding Status Dashboard

An interactive, single-page UI that maps the **Primary (Azure Arc + Azure IoT Operations + Media Connector)** and **Fallback (IoT Hub + DPS over TCP 443)** architecture, tracks **where you are in the 5-stage onboarding journey**, and streams **live Azure resource health, Media Connector pod logs, and on-demand TCP 443 DPS heartbeat tests**.

## Run with Live Azure Feed (Localhost Only)

```bash
az login
RESOURCE_GROUP=rg-edge-camera-demo python3 dashboard/server.py
```

Then open **http://127.0.0.1:8787** in your browser.

- **Security:** `server.py` binds strictly to `127.0.0.1` (never exposed to the network) and invokes your local `az` CLI session server-side — no Azure tokens or keys are ever sent to the browser.
- **Standalone / Offline Mode:** You can also open `dashboard/index.html` directly in any browser without running `server.py`. It displays the interactive architecture map, roadmap, and copyable next-step commands in Snapshot Mode, and automatically switches to **Live Azure Feed** whenever `server.py` is running on `127.0.0.1:8787`.
