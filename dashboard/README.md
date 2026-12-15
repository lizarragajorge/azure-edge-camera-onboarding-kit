# Interactive Zero-Touch Provisioning Lab & Live Dashboard

An interactive **Device Twin Workbench & Hands-On Lab** (`dashboard/index.html`) paired with a zero-dependency local Azure CLI live bridge (`dashboard/server.py` on `127.0.0.1:8787`).

![Interactive Device Twin Workbench](../docs/screenshots/01-device-twin-workbench.png)

## What You Can Do

- **Drop into 4 Interactive Device Twins:** Click directly on the **USB Staging Kit** (`CIDATA` + optional `SITECONFIG`), **Edge Gateway Twin** (`edge-gw-01` with live LEDs, TPM 2.0, and `journalctl` output), **Local IP Camera Twin** (`cam-site-01` configured post-cloud on private LAN), or **Azure Cloud Twin** (`DPS`, `IoT Hub`, `Azure Arc`, and optional `AIO Media + Blob + Event Hubs`).
- **Walk Through Zero-Touch Provisioning End-to-End:** Step from a blank `amd64` gateway → secret-free Ubuntu 24.04 Golden USB (pre-baked dormant `azcmagent`) → outbound `:443` Wi-Fi → hardware **TPM 2.0 → Azure DPS → ephemeral Entra token handoff (`ConnectAzureArc`)** → post-cloud camera configuration.
- **Simulate Real Field Failures:** Test **Simulate Expired VPN Cert** (automatic rotation over `:443` without a site visit) and **Simulate Power Cut** (idempotent `.bootstrap-complete` recovery).
- **Run Live Azure Verification:** Trigger real outbound TCP 443 TLS probes (`/api/egress-check`), live private Edge VM pod logs (`/api/logs`), and live DPS TCP 443 heartbeats (`/api/test-dps`) directly against your Azure sandbox.

![Local IP Camera Twin](../docs/screenshots/02-camera-twin.png)

## Run with Live Azure Feed (Localhost Only)

```bash
az login
RESOURCE_GROUP=rg-edge-camera-demo python3 dashboard/server.py
```

Then open **http://127.0.0.1:8787** in your browser.

- **Security:** `server.py` binds strictly to `127.0.0.1` (never exposed to the network) and invokes your local `az` CLI session server-side — no Azure tokens or keys are ever sent to the browser.
- **Standalone / Offline Mode:** Open `dashboard/index.html` directly in any browser without running `server.py`. The entire Device Twin Workbench and **Do It Yourself Guide** work offline in Snapshot Mode and automatically connect to `127.0.0.1:8787` when `server.py` is running.
