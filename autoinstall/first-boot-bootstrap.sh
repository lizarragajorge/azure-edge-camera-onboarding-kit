#!/usr/bin/env bash
# First-boot onboarding service for Ubuntu 24.04 industrial edge gateways.
# Runs idempotently on boot:
#   1. Imports site-config.env from a mounted SITECONFIG USB volume if present.
#   2. Configures outbound Wi-Fi via NetworkManager (if WIFI_SSID is set).
#   3. Verifies hardware sizing (CPU, RAM, TPM 2.0) and logs warnings.
#   4. Executes the selected ONBOARDING_MODE (preflight-only | aio | dps).

set -euo pipefail

CONFIG_DIR="/etc/edge-onboarding"
CONFIG_FILE="${CONFIG_DIR}/site-config.env"
STAMP_FILE="${CONFIG_DIR}/.bootstrap-complete"
LOG_TAG="edge-first-boot"

log() {
  echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] [${LOG_TAG}] $*"
}

mkdir -p "${CONFIG_DIR}"

# 1. Check for a removable staging USB labeled SITECONFIG
if [[ ! -f "${CONFIG_FILE}" ]]; then
  SITE_DEV="$(blkid -L SITECONFIG 2>/dev/null || true)"
  if [[ -n "${SITE_DEV}" ]]; then
    MNT_DIR="/mnt/siteconfig"
    mkdir -p "${MNT_DIR}"
    if mount -o ro "${SITE_DEV}" "${MNT_DIR}"; then
      if [[ -f "${MNT_DIR}/site-config.env" ]]; then
        install -m 600 "${MNT_DIR}/site-config.env" "${CONFIG_FILE}"
        log "Imported site-config.env from SITECONFIG USB (${SITE_DEV})."
      fi
      umount "${MNT_DIR}" || true
    fi
  fi
fi

if [[ ! -f "${CONFIG_FILE}" ]]; then
  log "No ${CONFIG_FILE} found yet. Leaving gateway ready for manual staging."
  exit 0
fi

# shellcheck disable=SC1090
source "${CONFIG_FILE}"

# 2. Hardware inventory & sizing check
CPU_CORES="$(nproc)"
RAM_MB="$(awk '/MemTotal/ {printf "%d", $2/1024}' /proc/meminfo)"
TPM_PRESENT="no"
[[ -e /dev/tpmrm0 || -e /dev/tpm0 ]] && TPM_PRESENT="yes"

log "Hardware inventory: CPU=${CPU_CORES} cores, RAM=${RAM_MB} MB, TPM2=${TPM_PRESENT}, Kernel=$(uname -r)"

if [[ "${ONBOARDING_MODE:-preflight-only}" == "aio" && "${RAM_MB}" -lt 15000 ]]; then
  log "WARNING: Azure IoT Operations production minimum is 16 GB RAM (detected ${RAM_MB} MB)."
  log "Consider upgrading RAM or switching ONBOARDING_MODE=dps for 8 GB gateways."
fi

# 3. Configure outbound Wi-Fi via NetworkManager if requested
if [[ -n "${WIFI_SSID:-}" ]]; then
  log "Ensuring Wi-Fi profile for SSID '${WIFI_SSID}'..."
  if ! nmcli -t -f NAME connection show | grep -Fxq "${WIFI_SSID}"; then
    NM_ARGS=(device wifi connect "${WIFI_SSID}")
    [[ -n "${WIFI_PSK:-}" ]] && NM_ARGS+=(password "${WIFI_PSK}")
    [[ -n "${WIFI_INTERFACE:-}" ]] && NM_ARGS+=(ifname "${WIFI_INTERFACE}")
    nmcli "${NM_ARGS[@]}" || log "WARNING: Initial Wi-Fi connection failed; NetworkManager will retry."
  else
    nmcli connection up "${WIFI_SSID}" || true
  fi
fi

# Wait briefly for outbound DNS/HTTPS reachability
for i in $(seq 1 15); do
  if curl -fsS --max-time 5 https://mcr.microsoft.com/v2/ >/dev/null 2>&1; then
    log "Outbound HTTPS connectivity verified on attempt ${i}."
    break
  fi
  sleep 2
done

# 4. Run mode-specific setup (idempotent)
if [[ -f "${STAMP_FILE}" ]]; then
  log "Bootstrap already completed ($(cat "${STAMP_FILE}")). Exiting cleanly."
  exit 0
fi

case "${ONBOARDING_MODE:-preflight-only}" in
  preflight-only)
    log "ONBOARDING_MODE=preflight-only. Running outbound egress check if installed..."
    if [[ -x /usr/local/bin/check-azure-egress.sh ]]; then
      /usr/local/bin/check-azure-egress.sh || true
    fi
    ;;

  aio)
    log "ONBOARDING_MODE=aio. Installing single-node K3s (v1.33.x)..."
    if ! command -v k3s >/dev/null 2>&1; then
      curl -sfL https://get.k3s.io | INSTALL_K3S_CHANNEL="v1.33" sh -s - --write-kubeconfig-mode 644
    fi
    log "K3s installed. Complete Arc + AIO enrollment using scripts/azure/deploy-sandbox.sh or your tenant's scoped onboarding token."
    ;;

  dps)
    log "ONBOARDING_MODE=dps. Configuring Azure IoT Edge (outbound TCP 443) with DPS attestation..."
    if [[ -z "${DPS_ID_SCOPE:-}" ]]; then
      log "ERROR: DPS_ID_SCOPE must be set in ${CONFIG_FILE} for ONBOARDING_MODE=dps."
      exit 1
    fi

    # Install Microsoft Ubuntu 24.04 package repo, Moby engine (local log driver), and aziot-edge
    if ! command -v iotedge >/dev/null 2>&1; then
      log "Installing Microsoft Ubuntu 24.04 package repository, moby-engine, and aziot-edge..."
      curl -fsSL https://packages.microsoft.com/config/ubuntu/24.04/packages-microsoft-prod.deb -o /tmp/packages-microsoft-prod.deb
      dpkg -i /tmp/packages-microsoft-prod.deb
      rm -f /tmp/packages-microsoft-prod.deb
      apt-get update -qq
      DEBIAN_FRONTEND=noninteractive apt-get install -y -qq moby-engine aziot-edge

      mkdir -p /etc/docker
      if [[ ! -f /etc/docker/daemon.json ]]; then
        printf '{\n  "log-driver": "local"\n}\n' > /etc/docker/daemon.json
        systemctl restart docker || true
      fi
    fi

    ATTEST_TYPE="${DPS_ATTESTATION_TYPE:-tpm}"
    REG_ID="${DPS_REGISTRATION_ID:-}"

    if [[ "${ATTEST_TYPE}" == "tpm" ]]; then
      if [[ "${TPM_PRESENT}" != "yes" ]]; then
        log "ERROR: DPS_ATTESTATION_TYPE=tpm requires /dev/tpmrm0 or /dev/tpm0."
        exit 1
      fi

      # Grant aziottpm daemon access to hardware TPM (official Microsoft Learn udev rule)
      cat <<'EOF' > /etc/udev/rules.d/tpmaccess.rules
KERNEL=="tpm0", SUBSYSTEM=="tpm", OWNER="root", GROUP="aziottpm", MODE="0660"
KERNEL=="tpmrm0", SUBSYSTEM=="tpmrm", OWNER="root", GROUP="aziottpm", MODE="0660"
EOF
      udevadm control --reload-rules || true
      udevadm trigger --subsystem-match=tpm --subsystem-match=tpmrm || true

      # Derive deterministic Registration ID from hardware TPM EK if not explicitly specified
      if [[ -z "${REG_ID}" ]]; then
        TMP_EK="$(mktemp)"
        if ! tpm2_readpublic -Q -c 0x81010001 -o "${TMP_EK}" 2>/dev/null; then
          tpm2_createek -c 0x81010001 -G rsa -u "${TMP_EK}" >/dev/null
          tpm2_createprimary -Q -C o -c /tmp/srk.ctx >/dev/null
          tpm2_evictcontrol -c /tmp/srk.ctx 0x81000001 >/dev/null
          tpm2_flushcontext -t >/dev/null
          rm -f /tmp/srk.ctx
        fi
        REG_ID="$(sha256sum -b "${TMP_EK}" | cut -d' ' -f1 | sed -e 's/[^[:alnum:]]//g')"
        rm -f "${TMP_EK}"
      fi

      log "Writing /etc/aziot/config.toml (TPM 2.0 DPS attestation, UpstreamProtocol=MqttWs over TCP 443)..."
      mkdir -p /etc/aziot
      cat <<EOF > /etc/aziot/config.toml
hostname = "$(hostname -f 2>/dev/null || hostname -s)"

[provisioning]
source = "dps"
global_endpoint = "https://global.azure-devices-provisioning.net"
id_scope = "${DPS_ID_SCOPE}"

[provisioning.attestation]
method = "tpm"
registration_id = "${REG_ID}"

[agent]
name = "edgeAgent"
type = "docker"

[agent.env]
"UpstreamProtocol" = "MqttWs"
EOF
    elif [[ "${ATTEST_TYPE}" == "symmetric-key" ]]; then
      if [[ -z "${REG_ID}" || -z "${DPS_SYMMETRIC_KEY:-}" ]]; then
        log "ERROR: DPS_REGISTRATION_ID and DPS_SYMMETRIC_KEY required for symmetric-key mode."
        exit 1
      fi
      log "Writing /etc/aziot/config.toml (symmetric-key sandbox mode, UpstreamProtocol=MqttWs over TCP 443)..."
      mkdir -p /etc/aziot
      cat <<EOF > /etc/aziot/config.toml
hostname = "$(hostname -f 2>/dev/null || hostname -s)"

[provisioning]
source = "dps"
global_endpoint = "https://global.azure-devices-provisioning.net"
id_scope = "${DPS_ID_SCOPE}"

[provisioning.attestation]
method = "symmetric_key"
registration_id = "${REG_ID}"
symmetric_key = { value = "${DPS_SYMMETRIC_KEY}" }

[agent]
name = "edgeAgent"
type = "docker"

[agent.env]
"UpstreamProtocol" = "MqttWs"
EOF
    else
      log "ERROR: Unsupported DPS_ATTESTATION_TYPE '${ATTEST_TYPE}' (expected 'tpm' or 'symmetric-key')."
      exit 1
    fi

    chmod 600 /etc/aziot/config.toml
    iotedge config apply -c /etc/aziot/config.toml
    log "IoT Edge DPS provisioning applied (registration_id=${REG_ID}, attestation=${ATTEST_TYPE})."

    # Optional: Also connect Azure Arc-enabled Servers for Entra ID SSH (keeps Puppet/existing CM intact)
    if [[ "${ENABLE_ARC_ENTRA_SSH:-false}" == "true" && -x /usr/local/bin/onboard-arc-entra-ssh.sh ]]; then
      log "ENABLE_ARC_ENTRA_SSH=true -> running Azure Arc onboarding..."
      /usr/local/bin/onboard-arc-entra-ssh.sh || log "WARNING: Azure Arc onboarding failed; DPS/IoT Edge remains active."
    fi
    ;;

  *)
    log "ERROR: Unknown ONBOARDING_MODE '${ONBOARDING_MODE}'."
    exit 1
    ;;
esac

date -u +%Y-%m-%dT%H:%M:%SZ > "${STAMP_FILE}"
log "First-boot bootstrap finished."
