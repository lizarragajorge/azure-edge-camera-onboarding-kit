# Troubleshooting Guide

## 1. Outbound Wi-Fi Preflight Fails (`check-azure-egress.sh`)

- **Symptom:** `DNS=OK`, `TLS:443=OK`, but issuer shows `[CHECK TLS PROXY]`.
  - **Cause:** Corporate Wi-Fi is performing SSL/TLS inspection (man-in-the-middle proxy).
  - **Fix:** Either request a TLS-inspection bypass for Azure Arc / MCR / IoT Hub FQDNs (recommended by Microsoft), or install the corporate root CA into `/usr/local/share/ca-certificates/` and K3s/containerd trust stores.
- **Symptom:** `DNS=FAIL` or `TLS:443=FAIL` for `mcr.microsoft.com` or `*.azure.com`.
  - **Fix:** Confirm outbound TCP 443 is permitted without captive-portal login. Azure Arc and IoT Operations require zero inbound ports.

## 2. Azure IoT Operations Pods Pending or OOMKilled

- **Symptom:** Pods in `azure-iot-operations` remain `Pending` or restart with `OOMKilled`.
  - **Fix:** Check `free -h` and `kubectl describe nodes`. Production AIO requires **>= 4 vCPU and 16 GB RAM** plus the `fs.inotify` kernel limits in `/etc/sysctl.d/99-azure-iot-ops.conf`. On 8 GB hardware, switch to the IoT Hub + DPS fallback path (`scripts/azure/deploy-dps-fallback.sh`).

## 3. Media Connector Pod Does Not Start for an Asset

- **Symptom:** Device and Media Asset exist in Azure Device Registry, but no media connector pod is created in `azure-iot-operations`.
  - **Fix:**
    1. Verify the Media Connector template is deployed:
       `az iot ops connector template list -g <rg> -i <aio-instance>`
    2. Verify the inbound endpoint has a valid `--version` matching the template metadata (`az iot ops ns device show ...`).
    3. Verify the RTSP URL is reachable from inside the K3s cluster (`ffprobe -rtsp_transport tcp <rtsp-url>`).

## 4. Physical IP Camera RTSP Connection Refused or Timeout

- **Symptom:** `test-rtsp-camera.sh` fails with `401 Unauthorized` or timeout.
  - **Fix:**
    - Confirm the gateway has a route on the camera's local VLAN/subnet (`ip route`, `ping <camera-ip>`).
    - Verify RTSP over TCP (`-rtsp_transport tcp`) is enabled on the camera and check for special characters in passwords (URL-encode `@`, `#`, `:`, `/`).
    - On Axis cameras, confirm the RTSP stream path (typically `/axis-media/media.amp`) and ensure an RTSP viewer user is enabled in the camera's web UI.

## 5. Custom Locations Feature Fails During Arc Onboarding

- **Symptom:** `az connectedk8s enable-features --features cluster-connect custom-locations` fails with missing Object ID.
  - **Fix:** Ensure `Microsoft.ExtendedLocation` is registered (`az provider register -n Microsoft.ExtendedLocation --wait`), then fetch the tenant-specific Enterprise App Object ID:
    ```bash
    az ad sp show --id bc313c14-388c-4e7d-a58e-70017303ee3b --query id -o tsv
    ```
