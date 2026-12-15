# Azure Edge Gateway & IP Camera Onboarding Kit

A reusable, zero-touch reference kit for onboarding **industrial x86 edge gateways** (Ubuntu Server 24.04 LTS over **outbound-only Wi-Fi**) and **local LAN IP cameras (ONVIF/RTSP)** to **Azure Arc + Azure IoT Operations** — complete with a lightweight **IoT Hub + DPS** fallback for constrained 8 GB hardware and a **100% synthetic pre-baked Azure sandbox**.

---

## Interactive Device Twin Lab (Hands-On Walkthrough)

![Interactive Zero-Touch Device Twin Workbench](./docs/screenshots/01-device-twin-workbench.png)

Open [`dashboard/index.html`](./dashboard/index.html) directly in a browser (or run `python3 dashboard/server.py` for a live localhost Azure CLI feed at `http://127.0.0.1:8787`) to drop into the **USB Staging Kit**, **Edge Gateway Twin**, **IP Camera Twin**, and **Azure Cloud Twin**, simulate **offline VPN cert expiry** and **cold power-cycles**, and copy every step from the built-in [**Do It Yourself Guide**](./docs/do-it-yourself-guide.md).

---

## Reference Architecture

![Industrial Edge Gateway & IP Camera Onboarding Architecture](./docs/diagrams/01-edge-camera-architecture.png)

- **Primary Path (Production Target):** Single-node K3s (`>= 1.33.6`) + **Azure Arc-enabled Kubernetes** + **Azure IoT Operations** + **Media Connector (`Microsoft.Media`)** pulling RTSP locally (`snapshot-to-mqtt`, `clip-to-fs`, `stream-to-rtsp`) and egressing strictly over outbound TLS 443.
- **Fallback Path (8 GB RAM or Arc Policy Hold):** Lightweight Ubuntu 24.04 agent enrolling via **Azure IoT Hub DPS** (TPM 2.0 / X.509) over outbound TCP 443 (HTTPS / MQTT over WebSockets) with zero Kubernetes overhead.

---

## Global 3rd-Party Kitting & Zero-Touch Provisioning

![Zero-Touch Provisioning & Global Staging Workflow](./docs/diagrams/02-zero-touch-provisioning-workflow.png)

Keep **per-site Wi-Fi credentials and Azure tokens completely outside the golden USB image** so central IT maintains one versioned Ubuntu 24.04 Autoinstall USB while 3rd-party staging partners kit and ship gateways globally.

---

## Pre-Baked Synthetic Sandbox vs. On-Site Hardware Validation

![Pre-Baked Azure Lab vs. On-Site Hardware Validation](./docs/diagrams/03-prebaked-sandbox-simulation.png)

Rehearse ~85% of the cloud onboarding and camera pipeline ahead of time using a **zero-PII synthetic H.264 RTSP camera pod** (`MediaMTX + FFmpeg testsrc2`) inside a locked-down Azure VNet (**no public VM IP, no open SSH, outbound NAT Gateway only, anonymous Blob access disabled**).

---

## Repository Layout

```text
azure-edge-camera-onboarding-kit/
├── autoinstall/
│   ├── autoinstall.yaml                 # Unattended Ubuntu Server 24.04 LTS template
│   ├── site-config.env.example          # Per-site Wi-Fi & mode profile (never commit secrets)
│   ├── first-boot-bootstrap.sh          # Idempotent systemd first-boot script
│   └── README.md                        # Step-by-step USB creation & hardware checklist
├── dashboard/
│   ├── index.html                       # Interactive visual architecture, roadmap & live status UI
│   ├── server.py                        # Zero-dependency localhost Azure CLI live bridge (127.0.0.1:8787)
│   └── README.md                        # Dashboard usage guide
├── scripts/
│   ├── gateway/
│   │   ├── export-tpm-ek.sh             # Kitter helper: export public TPM 2.0 EK to CSV (0 secrets)
│   │   └── onboard-arc-entra-ssh.sh     # Optional Azure Arc + Entra ID SSH (keeps Puppet/CM intact)
│   ├── preflight/
│   │   ├── check-azure-egress.sh        # Zero-credential DNS + TLS 443 + proxy detector
│   │   └── test-rtsp-camera.sh          # Local LAN RTSP probe + JPEG + 5s clip check
│   ├── synthetic-camera/
│   │   └── mediamtx-synthetic-cam.yaml  # In-cluster synthetic H.264 RTSP test pattern
│   ├── azure/
│   │   ├── deploy-sandbox.sh            # Full Arc + AIO + Media Connector private sandbox
│   │   ├── deploy-dps-fallback.sh       # IoT Hub + DPS TCP 443 fallback sandbox
│   │   ├── register-tpm-enrollments.sh  # IT helper: bulk-import kitter TPM CSV into Azure DPS
│   │   ├── bootstrap-arc-via-iothub.sh  # IT helper: push ephemeral Arc token over IoT Hub post-DPS
│   │   ├── simulate-dps-gateway.py      # Zero-dependency DPS + IoT Hub TCP 443 simulator
│   │   └── teardown-sandbox.sh          # Clean Resource Group deletion
│   └── generate_diagrams.py             # Reproducible SVG diagram generator
└── docs/
    ├── diagrams/                        # High-res SVG & PNG architecture diagrams
    ├── do-it-yourself-guide.md          # 5-step Do It Yourself guide in your own Azure environment
    ├── workshop-runbook.md              # Structured 2-day workshop guide
    ├── hardware-sizing-and-costs.md     # Hardware specs, provisioning comparison & costs
    └── troubleshooting.md               # Common Wi-Fi/TLS, AIO, and RTSP fixes
```

---

## Quickstart

### 1. On-Site Hardware & Network Preflight (Zero Azure Credentials Needed)

Run directly on the Ubuntu 24.04 edge gateway over site Wi-Fi:

```bash
chmod +x scripts/preflight/*.sh
./scripts/preflight/check-azure-egress.sh
./scripts/preflight/test-rtsp-camera.sh "rtsp://<user>:<pass>@<camera-ip>:554/axis-media/media.amp" ./captures
```

### 2. Deploy the Pre-Baked Synthetic Azure Sandbox (Primary AIO Path)

```bash
az login
chmod +x scripts/azure/*.sh
RESOURCE_GROUP=rg-edge-camera-demo LOCATION=eastus2 ./scripts/azure/deploy-sandbox.sh
```

### 3. Deploy & Test the IoT Hub + DPS Fallback Path (TCP 443 Only)

```bash
RESOURCE_GROUP=rg-edge-camera-demo LOCATION=eastus2 ./scripts/azure/deploy-dps-fallback.sh
```

### 4. Launch the Live Architecture & Onboarding Dashboard

```bash
RESOURCE_GROUP=rg-edge-camera-demo python3 dashboard/server.py
# Open http://127.0.0.1:8787
```

### 5. Clean Up

```bash
RESOURCE_GROUP=rg-edge-camera-demo ./scripts/azure/teardown-sandbox.sh
```

---

## Documentation

- [Unattended Ubuntu 24.04 Autoinstall USB Guide](./autoinstall/README.md)
- [Two-Day Workshop Runbook](./docs/workshop-runbook.md)
- [Hardware Sizing, Provisioning Trade-Offs & Azure Costs](./docs/hardware-sizing-and-costs.md)
- [Troubleshooting Guide](./docs/troubleshooting.md)

## License

[MIT](./LICENSE)
