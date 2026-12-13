# Two-Day Industrial Edge & IP Camera Onboarding Workshop Runbook

This runbook organizes an on-site or hybrid two-day working session into concrete, time-boxed validation milestones. It works seamlessly whether the target cloud subscription is ready on Day 1 **or** cloud governance/policies are still being finalized (by pairing physical local validation with a separate synthetic sandbox demo).

## Day 1 — Gateway OS, Zero-Touch USB & Outbound Connectivity

### Block 1: Hardware & Network Reality Check (60–90 min)
1. Confirm physical gateway inventory (`nproc`, `free -h`, `lsblk`, `nmcli device status`, `/dev/tpmrm0`).
2. Confirm whether the unit meets **Azure IoT Operations production minimums** (`>= 4 vCPU`, `>= 16 GB RAM`) or should start on the **IoT Hub + DPS fallback path** (`8 GB RAM`).
3. Run the zero-credential outbound egress preflight over the site Wi-Fi:
   ```bash
   ./scripts/preflight/check-azure-egress.sh
   ```
4. Capture any blocked FQDNs or TLS-inspection proxies immediately so site network teams can whitelist outbound TCP 443.

### Block 2: Unattended Ubuntu 24.04 USB Build & First Boot (90–120 min)
1. Customize `autoinstall/autoinstall.yaml` with a staging SSH key and SHA-512 password hash.
2. Prepare a separate `SITECONFIG` USB containing `site-config.env` (`ONBOARDING_MODE="preflight-only"` initially) — keeping Wi-Fi passphrases and Azure credentials out of the golden USB image.
3. Boot the physical gateway via UEFI and verify unattended installation completes without interactive prompts.
4. Perform a **cold power-cycle test** (unplug/replug) and verify Wi-Fi auto-reconnects and `edge-first-boot.service` runs cleanly.

### Block 3: Local IP Camera Verification (60 min)
1. Connect the PoE IP camera on the local site LAN (no public internet exposure).
2. Run the local RTSP probe from the gateway:
   ```bash
   ./scripts/preflight/test-rtsp-camera.sh "rtsp://<user>:<pass>@<camera-ip>:554/<stream-path>" ./captures
   ```
3. Verify codec (H.264/H.265/AV1), resolution, frame rate, 1 JPEG snapshot, and a 5-second MP4 clip locally.

---

## Day 2 — Cloud Onboarding, Media Pipeline & Global Kitting Plan

### Block 1: Azure IoT Operations & Media Connector Walkthrough (90 min)
- **If the target Azure tenant is ready**: Run `scripts/azure/deploy-sandbox.sh` (or connect the physical K3s gateway directly to Arc + AIO) and bind the AIO Media Connector (`Microsoft.Media`) to the physical camera's local RTSP endpoint.
- **If the target Azure tenant is still in policy review**: Walk through the live synthetic sandbox (MediaMTX `testsrc2` stream -> AIO Media Connector -> MQTT snapshots -> Event Hubs / Blob Storage) and hand over the parameterized CLI bundle for replay once policies are approved.

### Block 2: Lightweight Fallback Demo (45 min)
- Demonstrate `scripts/azure/deploy-dps-fallback.sh` + `simulate-dps-gateway.py` proving outbound-only TCP 443 enrollment and heartbeat resilience for constrained 8 GB gateways.

### Block 3: 3rd-Party Partner Global Kitting Blueprint (60 min)
Align IT, security, and staging partners on the 4-stage operating model illustrated in [`02-zero-touch-provisioning-workflow.png`](./diagrams/02-zero-touch-provisioning-workflow.png):
1. **IT Automates** — Maintains versioned Ubuntu 24.04 Autoinstall USB & IaC manifests with zero baked secrets.
2. **Partner Kits** — Images gateway + tests camera locally, captures serial / TPM Endorsement Key (EK) or CSR, ships kit.
3. **IT Approves** — Registers hardware identity remotely in Azure and issues scoped site profile.
4. **Site Deploys** — Local technician mounts hardware, connects PoE + power, and gateway auto-connects over outbound TCP 443.
