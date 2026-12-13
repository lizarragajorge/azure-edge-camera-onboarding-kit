# Hardware Sizing, Provisioning Trade-Offs & Monthly Azure Cost Guide

## 1. Gateway Hardware Requirements

| Architecture Path | Minimum CPU / RAM | OS & Runtime | Best Fit |
|---|---|---|---|
| **Azure Arc + Azure IoT Operations (Primary)** | **4+ vCPU, 16 GB RAM** (production minimum), 30+ GB SSD | Ubuntu Server 24.04 LTS + K3s (`>= 1.33.6`) | Full managed MQTT broker, **Media Connector** (`snapshot-to-mqtt`, `clip-to-fs`, `stream-to-rtsp`), offline buffering, Azure Device Registry |
| **IoT Hub + DPS Fallback** | **2+ vCPU, 8 GB RAM** | Ubuntu Server 24.04 LTS (no Kubernetes required) | Constrained 8 GB industrial DIN-rail boxes, or sites waiting on Arc/Kubernetes governance |
| **Azure Local Small Form Factor (Preview)** | Validated OEM hardware (7 OEM models) | Azure-managed Linux OS + FDO | Future fleet standardization when procuring validated OEM hardware with wired Ethernet at install time |

> **Important hardware check:** Many stock industrial fanless x86 gateways ship with **8 GB RAM** by default. Verify installed RAM (`free -h`) before deploying production Azure IoT Operations; either upgrade to 16 GB RAM or start on the IoT Hub + DPS fallback path.

---

## 2. Estimated Monthly Azure Cloud Cost (Per Edge Site, U.S. Pay-As-You-Go)

| Component | Tier / SKU | Estimated Monthly Cost | Notes |
|---|---|---|---|
| **Azure Arc-enabled Kubernetes** (Control Plane) | Standard | **$0 / mo** | Basic cluster connection & inventory included |
| **Azure Arc-enabled Servers** (Fallback host mgmt) | Standard | **$0 / mo** | Inventory, tags, RBAC, and SSH over Arc included |
| **Azure IoT Operations — Essentials** | Single-node edge (no OPC UA) | **~$70 / mo** (`$0.09589/hr`) | Ideal for single-gateway camera & MQTT sites |
| **Azure IoT Operations — Standard** | Full edge platform | **~$175 / mo** (`$0.240/hr`) | Adds full OPC UA and multi-workload scale |
| **Azure IoT Hub (Fallback)** | `F1` Free / `B1` / `S1` | **$0** (F1) · **$10** (B1) · **$25 / mo** (S1) | S1 adds Device Twins & Cloud-to-Device commands |
| **Azure IoT Hub DPS (Fallback)** | Standard `S1` | **~$0.10 / 1,000 ops** | Effectively pennies per gateway per year |
| **Event Hubs + Blob Storage** | Standard / Hot LRS | **~$15–$40 / mo** | Scales with snapshot frequency and retention policy |

> Prices are indicative U.S. public list estimates and vary by region, EA discount, snapshot interval, and retention period. Always validate with the [Azure Pricing Calculator](https://azure.microsoft.com/pricing/calculator/).

---

## 3. Provisioning Option Comparison (3rd-Party Kitting)

| Question | Ubuntu 24.04 Autoinstall USB | Azure Local SFF + FDO (Preview) | IoT Hub DPS + TPM 2.0 |
|---|---|---|---|
| Works on generic x86 DIN-rail hardware? | **Yes** | Limited to validated OEM list | **Yes** |
| Supports outbound-only Wi-Fi at install/first boot? | **Yes** (Wi-Fi via `site-config.env`) | Wired Ethernet expected at install | **Yes** |
| Single golden USB reusable across many units? | **Yes** (secrets stay outside image) | **Yes** (FDO vouchers per serial) | **Yes** |
| Hardware TPM 2.0 attestation? | Optional (via Arc / DPS) | Built-in via FDO | **Built-in** (TPM EK endorsement) |
| Requires BMC / iDRAC / IPMI? | **No** | **No** | **No** |
