#!/usr/bin/env bash
# Onboard an Ubuntu 24.04 edge gateway to Azure Arc-enabled Servers for Microsoft Entra ID
# SSH access over outbound TCP 443 — WITHOUT replacing existing configuration management
# (e.g., Puppet, Ansible, Salt).
#
# Supports two zero-secret-in-image authentication modes:
#   1. Ephemeral Entra access token (RECOMMENDED — pushed over IoT Hub Direct Method after TPM -> DPS):
#        sudo ARC_ACCESS_TOKEN=<short-lived-jwt> ARC_TENANT_ID=<tenant> \
#             ARC_SUBSCRIPTION_ID=<sub> ARC_RESOURCE_GROUP=<rg> ARC_LOCATION=eastus2 \
#             /usr/local/bin/onboard-arc-entra-ssh.sh
#   2. Scoped onboarding Service Principal ("Azure Connected Machine Onboarding" role only):
#        sudo ARC_SP_APP_ID=<app-id> ARC_SP_SECRET=<secret> ARC_TENANT_ID=<tenant> \
#             ARC_SUBSCRIPTION_ID=<sub> ARC_RESOURCE_GROUP=<rg> ARC_LOCATION=eastus2 \
#             /usr/local/bin/onboard-arc-entra-ssh.sh
#
# Note: azcmagent is pre-baked (dormant, zero secrets) in autoinstall.yaml; if missing,
# this script installs it automatically.

set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "ERROR: Run with sudo/root." >&2
  exit 1
fi

ARC_TENANT_ID="${ARC_TENANT_ID:-}"
ARC_SUBSCRIPTION_ID="${ARC_SUBSCRIPTION_ID:-}"
ARC_RESOURCE_GROUP="${ARC_RESOURCE_GROUP:-}"
ARC_LOCATION="${ARC_LOCATION:-eastus2}"
ARC_ACCESS_TOKEN="${ARC_ACCESS_TOKEN:-}"
ARC_SP_APP_ID="${ARC_SP_APP_ID:-}"
ARC_SP_SECRET="${ARC_SP_SECRET:-}"
ARC_CLOUD="${ARC_CLOUD:-AzureCloud}"

for req in ARC_TENANT_ID ARC_SUBSCRIPTION_ID ARC_RESOURCE_GROUP; do
  if [[ -z "${!req}" ]]; then
    echo "ERROR: Required environment variable ${req} is not set." >&2
    exit 1
  fi
done

if [[ -z "${ARC_ACCESS_TOKEN}" && ( -z "${ARC_SP_APP_ID}" || -z "${ARC_SP_SECRET}" ) ]]; then
  echo "ERROR: Provide either ARC_ACCESS_TOKEN (preferred post-DPS handoff) or ARC_SP_APP_ID + ARC_SP_SECRET." >&2
  exit 1
fi

# 1. Use pre-baked azcmagent binary from golden image (or install if missing)
if ! command -v azcmagent >/dev/null 2>&1; then
  echo "[1/3] Installing Azure Connected Machine Agent (azcmagent)..."
  TMP_INSTALL="$(mktemp)"
  trap 'rm -f "${TMP_INSTALL}"' EXIT
  curl -fsSL https://aka.ms/azcmagent -o "${TMP_INSTALL}"
  bash "${TMP_INSTALL}"
else
  echo "[1/3] Using pre-baked azcmagent ($(azcmagent version | head -n 1))."
fi

# 2. Connect to Azure Arc over outbound TCP 443
COMMON_ARGS=(
  --tenant-id "${ARC_TENANT_ID}"
  --subscription-id "${ARC_SUBSCRIPTION_ID}"
  --resource-group "${ARC_RESOURCE_GROUP}"
  --location "${ARC_LOCATION}"
  --cloud "${ARC_CLOUD}"
  --tags "Onboarding=ZeroTouch" "ConfigManagement=Preserved" "ArcSQLServerExtensionDeployment=Disabled"
)

if [[ -n "${ARC_ACCESS_TOKEN}" ]]; then
  echo "[2/3] Connecting pre-baked azcmagent using ephemeral Entra access token (post-DPS handoff)..."
  azcmagent connect --access-token "${ARC_ACCESS_TOKEN}" "${COMMON_ARGS[@]}"
  unset ARC_ACCESS_TOKEN
else
  echo "[2/3] Connecting pre-baked azcmagent using scoped onboarding Service Principal..."
  azcmagent connect --service-principal-id "${ARC_SP_APP_ID}" --service-principal-secret "${ARC_SP_SECRET}" "${COMMON_ARGS[@]}"
  unset ARC_SP_SECRET
fi

# 3. Allow the outbound :443 Arc relay to forward SSH to local sshd (UFW stays deny-all-inbound)
echo "[3/3] Allowing local Arc SSH relay port 22 (zero external inbound firewall rules opened)..."
azcmagent config set incomingconnections.ports 22

echo ""
echo "Azure Arc onboarding complete. Existing configuration management (Puppet/Ansible) is untouched."
echo "Local Entra Managed Identity endpoint is now active on http://localhost:40342."
echo ""
echo "Next (from IT / Azure CLI) — enable Microsoft Entra ID SSH (no inbound port 22 required):"
echo "  az connectedmachine extension create \\"
echo "    --machine-name \"$(hostname -s)\" \\"
echo "    --resource-group \"${ARC_RESOURCE_GROUP}\" \\"
echo "    --location \"${ARC_LOCATION}\" \\"
echo "    --name AADSSHLoginForLinux \\"
echo "    --publisher Microsoft.Azure.ActiveDirectory \\"
echo "    --type AADSSHLoginForLinux"
echo ""
echo "Then connect with Entra ID over outbound TCP 443:"
echo "  az ssh arc -g \"${ARC_RESOURCE_GROUP}\" -n \"$(hostname -s)\""
