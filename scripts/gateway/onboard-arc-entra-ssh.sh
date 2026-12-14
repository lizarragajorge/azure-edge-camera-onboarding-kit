#!/usr/bin/env bash
# Optional Add-On: Onboard an Ubuntu 24.04 edge gateway to Azure Arc-enabled Servers
# for Microsoft Entra ID SSH access over outbound TCP 443 — WITHOUT replacing existing
# configuration management (e.g., Puppet, Ansible, Salt).
#
# Uses a least-privilege Microsoft Entra Service Principal scoped ONLY to the
# "Azure Connected Machine Onboarding" role on the target resource group.
#
# Usage:
#   sudo ARC_TENANT_ID=<tenant> ARC_SUBSCRIPTION_ID=<sub> ARC_RESOURCE_GROUP=<rg> \
#        ARC_LOCATION=eastus2 ARC_SP_APP_ID=<app-id> ARC_SP_SECRET=<secret> \
#        ./scripts/gateway/onboard-arc-entra-ssh.sh
#
# After onboarding, engineers connect via Entra ID (no inbound port 22, no public IP):
#   az ssh arc --resource-group <rg> --name <gateway-hostname> --local-user <user>

set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "ERROR: Run with sudo/root." >&2
  exit 1
fi

ARC_TENANT_ID="${ARC_TENANT_ID:-}"
ARC_SUBSCRIPTION_ID="${ARC_SUBSCRIPTION_ID:-}"
ARC_RESOURCE_GROUP="${ARC_RESOURCE_GROUP:-}"
ARC_LOCATION="${ARC_LOCATION:-eastus2}"
ARC_SP_APP_ID="${ARC_SP_APP_ID:-}"
ARC_SP_SECRET="${ARC_SP_SECRET:-}"
ARC_CLOUD="${ARC_CLOUD:-AzureCloud}"

for req in ARC_TENANT_ID ARC_SUBSCRIPTION_ID ARC_RESOURCE_GROUP ARC_SP_APP_ID ARC_SP_SECRET; do
  if [[ -z "${!req}" ]]; then
    echo "ERROR: Required environment variable ${req} is not set." >&2
    exit 1
  fi
done

# 1. Install Azure Connected Machine Agent (azcmagent) if missing
if ! command -v azcmagent >/dev/null 2>&1; then
  echo "[1/2] Installing Azure Connected Machine Agent (azcmagent)..."
  TMP_INSTALL="$(mktemp)"
  trap 'rm -f "${TMP_INSTALL}"' EXIT
  curl -fsSL https://aka.ms/azcmagent -o "${TMP_INSTALL}"
  bash "${TMP_INSTALL}"
else
  echo "[1/2] azcmagent already installed ($(azcmagent version | head -n 1))."
fi

# 2. Connect to Azure Arc over outbound TCP 443 using scoped onboarding Service Principal
#    Tags explicitly disable automatic SQL extension deployment and note existing CM is preserved.
echo "[2/2] Connecting gateway to Azure Arc (${ARC_RESOURCE_GROUP} / ${ARC_LOCATION})..."
azcmagent connect \
  --service-principal-id "${ARC_SP_APP_ID}" \
  --service-principal-secret "${ARC_SP_SECRET}" \
  --tenant-id "${ARC_TENANT_ID}" \
  --subscription-id "${ARC_SUBSCRIPTION_ID}" \
  --resource-group "${ARC_RESOURCE_GROUP}" \
  --location "${ARC_LOCATION}" \
  --cloud "${ARC_CLOUD}" \
  --tags "Onboarding=ZeroTouch" "ConfigManagement=Preserved" "ArcSQLServerExtensionDeployment=Disabled"

echo ""
echo "Azure Arc onboarding complete. Existing configuration management (Puppet/Ansible) is untouched."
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
