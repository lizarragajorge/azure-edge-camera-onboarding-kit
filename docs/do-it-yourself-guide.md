# Do It Yourself in Your Own Environment

Follow these five steps to reproduce **Zero-Touch Edge Gateway Provisioning (Ubuntu 24.04 + Hardware TPM 2.0 → Azure DPS + Pre-Baked `azcmagent` Entra SSH + Post-Cloud IP Camera)** in your own Azure subscription on real hardware (or a Hyper-V Gen 2 VM with virtual TPM enabled).

![Interactive Device Twin Workbench](./screenshots/01-device-twin-workbench.png)

## Prerequisites (~5 min)

- **Azure CLI** signed into your target subscription (`az login`).
- **One `amd64` edge gateway** with a TPM 2.0 chip (`/dev/tpmrm0`) — or a Generation 2 VM with vTPM enabled for desk testing.
- **USB drives:**
  1. Official **Ubuntu Server 24.04 LTS (`amd64`)** ISO flashed to USB #1.
  2. Small FAT32 USB labeled **`CIDATA`** for unattended install files (zero secrets).
  3. *(Optional, for Wi-Fi sites)* Small FAT32 USB labeled **`SITECONFIG`** for per-site `site-config.env`.
- **Outbound TCP 443** internet access on the target site network (no public IP, no inbound firewall rules).

---

## Step 1 — Clone the Kit & Deploy Your Azure DPS + IoT Hub (~10 min)

Run this from your laptop against your own Azure subscription:

```bash
git clone https://github.com/lizarragajorge/azure-edge-camera-onboarding-kit.git
cd azure-edge-camera-onboarding-kit

az login
az account set --subscription "<your-subscription-id>"

# Deploy IoT Hub + DPS linked via System-Assigned Managed Identity RBAC (zero SAS keys)
RESOURCE_GROUP=rg-edge-ztp LOCATION=eastus2 ./scripts/azure/deploy-dps-fallback.sh
```

Capture your DPS **ID Scope** for Step 4:

```bash
az iot dps list -g rg-edge-ztp --query "[0].{name:name,idScope:properties.idScope}" -o table
```

> **Optional (16 GB+ gateways):** If you also want to test the full Azure Arc + Azure IoT Operations + Media Connector stack in your subscription, run `RESOURCE_GROUP=rg-edge-ztp LOCATION=eastus2 ./scripts/azure/deploy-sandbox.sh`.

---

## Step 2 — Build Your Secret-Free Golden USB (`CIDATA`) (~10 min)

1. Generate a temporary staging password hash and insert it + your SSH public key into `autoinstall/autoinstall.yaml`:
   ```bash
   openssl passwd -6 'ReplaceWithYourStagingPassword'
   ```
2. Copy these files to the root of your FAT32 **`CIDATA`** USB drive (notice: **zero Wi-Fi passwords and zero Azure keys**):
   - `autoinstall/autoinstall.yaml` → renamed to **`user-data`**
   - An empty file named **`meta-data`**
   - `autoinstall/first-boot-bootstrap.sh`
   - `scripts/preflight/check-azure-egress.sh`
   - `scripts/gateway/export-tpm-ek.sh`
   - `scripts/gateway/onboard-arc-entra-ssh.sh`
3. Boot the gateway in UEFI mode with both USB drives attached (`autoinstall` kernel arg). Ubuntu 24.04 installs hands-free, copies the scripts into `/usr/local/bin/`, locks `ufw` to deny all inbound traffic, and reboots.

---

## Step 3 — Export the Gateway's Public TPM Key & Register It in Azure DPS (~5 min)

### On the gateway (kitting / staging bench — no Azure access required):
```bash
sudo /usr/local/bin/export-tpm-ek.sh --csv ./tpm-kitting-manifest.csv
```
This exports **only the public TPM 2.0 Endorsement Key** and a deterministic Registration ID into `tpm-kitting-manifest.csv`.

### On your laptop (IT — imports the CSV into Azure DPS, no custom CA needed):
```bash
RESOURCE_GROUP=rg-edge-ztp ./scripts/azure/register-tpm-enrollments.sh ./tpm-kitting-manifest.csv
```

---

## Step 4 — Boot Anywhere on Arbitrary Wi-Fi (Outbound :443 Only) (~5 min)

1. Copy `autoinstall/site-config.env.example` to **`site-config.env`** on your **`SITECONFIG`** FAT32 USB and fill in only your site Wi-Fi and DPS ID Scope (leave `DPS_REGISTRATION_ID` blank to auto-match the TPM key exported in Step 3):
   ```bash
   ONBOARDING_MODE="dps"
   DPS_ATTESTATION_TYPE="tpm"
   DPS_ID_SCOPE="<your-dps-id-scope>"
   WIFI_SSID="<your-site-wifi>"
   WIFI_PSK="<your-site-wifi-password>"
   ```
2. Plug the **`SITECONFIG`** USB into the gateway and power on (or run `sudo /usr/local/bin/first-boot-bootstrap.sh`).
   - Imports `site-config.env` (`chmod 600`) and unmounts the USB.
   - Joins Wi-Fi via `nmcli` and verifies outbound TCP 443.
   - Installs `moby-engine` (`local` log driver) + `aziot-edge`, applies `/etc/udev/rules.d/tpmaccess.rules`, writes `/etc/aziot/config.toml` (`method = "tpm"`, `UpstreamProtocol = "MqttWs"` over `:443`), and runs `iotedge config apply`.
3. Verify the gateway is enrolled and communicating over `:443`:
   ```bash
   sudo iotedge system status
   sudo iotedge check --dont-run container-engine-is-moby
   ```

### Step 4b: Activate the Pre-Baked `azcmagent` via Post-DPS Token Handoff (Zero Secrets in Image!)
`autoinstall.yaml` pre-bakes the **`azcmagent`** package into the Golden Ubuntu image completely dormant (zero credentials on disk). Once the gateway enrolls in DPS/IoT Hub via hardware TPM 2.0, deliver a **short-lived Entra access token** over the already-authenticated IoT Hub `:443` channel so `azcmagent` activates automatically (keeping Puppet / existing config management untouched):

```bash
# Option 1 (Automated "DPS Bootstraps Arc" via IoT Hub Direct Method over :443):
RESOURCE_GROUP=rg-edge-ztp HUB_NAME="<your-iothub>" DEVICE_ID="<gateway-hostname>" \
  ./scripts/azure/bootstrap-arc-via-iothub.sh

# Option 2 (Direct on gateway with a short-lived ARM access token or scoped onboarding SP):
sudo ARC_ACCESS_TOKEN="<short-lived-arm-token>" ARC_TENANT_ID="<tenant>" \
     ARC_SUBSCRIPTION_ID="<sub>" ARC_RESOURCE_GROUP="rg-edge-ztp" ARC_LOCATION="eastus2" \
     /usr/local/bin/onboard-arc-entra-ssh.sh
```

Enable Entra ID SSH from your laptop (zero inbound port 22 required — `onboard-arc-entra-ssh.sh` already configures `azcmagent config set incomingconnections.ports 22`):

```bash
az connectedmachine extension create \
  --machine-name "<gateway-hostname>" --resource-group rg-edge-ztp --location eastus2 \
  --name AADSSHLoginForLinux --publisher Microsoft.Azure.ActiveDirectory --type AADSSHLoginForLinux

az ssh arc --resource-group rg-edge-ztp --name "<gateway-hostname>"
```

---

## Step 5 — Configure the Local Camera & Run the Cold Power-Cycle Test (~5 min)

1. Plug your IP camera into the gateway's **private Ethernet LAN** (no direct internet route) and validate RTSP locally:
   ```bash
   ./scripts/preflight/test-rtsp-camera.sh "rtsp://<user>:<pass>@<camera-ip>:554/<stream-path>" ./captures
   ```
2. **Cold power-cycle test:** Unplug power, wait 10 seconds, plug back in. Confirm Wi-Fi reconnects automatically, `first-boot-bootstrap.sh` exits cleanly via `.bootstrap-complete`, and `iotedge` resumes over outbound `:443`.
3. **Clean up when done** (stops all sandbox Azure charges):
   ```bash
   RESOURCE_GROUP=rg-edge-ztp ./scripts/azure/teardown-sandbox.sh
   ```

---

## Alternative Track Notes

- **No TPM 2.0 / Skipping DPS (Arc-Only):** Skip Steps 1 and 3 and onboard `azcmagent` directly using a short-lived Service Principal scoped **only** to the `Azure Connected Machine Onboarding` role on a staging/quarantine Resource Group (`ARC_SP_APP_ID` + `ARC_SP_SECRET` with `/usr/local/bin/onboard-arc-entra-ssh.sh`), then wipe the secret immediately after connect.
- **Adding Azure IoT Operations + Media Connector (16 GB+ RAM gateways):** Run `RESOURCE_GROUP=rg-edge-ztp LOCATION=eastus2 ./scripts/azure/deploy-sandbox.sh` to deploy the full K3s + Arc-enabled Kubernetes + AIO + `Microsoft.Media` connector stack with the synthetic `MediaMTX` RTSP camera, then update the ADR asset endpoint to your physical camera's local LAN RTSP URL.
- **Troubleshooting `az ssh arc` password prompt:** Omit `--local-user` when using Microsoft Entra ID SSH (`az ssh arc -g <rg> -n <hostname>`), confirm the `AADSSHLoginForLinux` extension is `Succeeded`, and verify you have the `Virtual Machine Administrator Login` (or `User Login`) RBAC role assigned on the Arc machine.
