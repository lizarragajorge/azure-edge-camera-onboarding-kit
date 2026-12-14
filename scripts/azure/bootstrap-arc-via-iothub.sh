#!/usr/bin/env bash
# IT Bridge Helper: "DPS Bootstraps Arc" (Zero Secrets Baked into the Golden OS Image)
#
# After a gateway proves its hardware TPM 2.0 identity to Azure DPS and connects to IoT Hub
# over outbound TCP 443, run this script from IT (or an Azure Function / Logic App) to:
#   1. Mint a short-lived ARM Entra access token (never stored on USB or at the manufacturer).
#   2. Push that ephemeral token over the authenticated IoT Hub Direct Method ("ConnectAzureArc")
#      to the gateway's pre-baked azcmagent onboarding module/handler.
#   3. Wait for the Arc-enabled Server to appear and enable Microsoft Entra ID SSH (AADSSHLoginForLinux).
#
# Usage:
#   RESOURCE_GROUP=rg-edge-ztp HUB_NAME=<iothub> DEVICE_ID=<gw-id> MODULE_ID=arc-bootstrapper \
#     ./scripts/azure/bootstrap-arc-via-iothub.sh

set -euo pipefail

RESOURCE_GROUP="${RESOURCE_GROUP:-rg-edge-ztp}"
LOCATION="${LOCATION:-eastus2}"
HUB_NAME="${HUB_NAME:-}"
DEVICE_ID="${DEVICE_ID:-}"
MODULE_ID="${MODULE_ID:-arc-bootstrapper}"
METHOD_NAME="${METHOD_NAME:-ConnectAzureArc}"

if [[ -z "${HUB_NAME}" || -z "${DEVICE_ID}" ]]; then
  echo "Usage: RESOURCE_GROUP=<rg> HUB_NAME=<iothub> DEVICE_ID=<gw-id> [MODULE_ID=arc-bootstrapper] $0" >&2
  exit 1
fi

SUB_ID="$(az account show --query id -o tsv)"
TENANT_ID="$(az account show --query tenantId -o tsv)"

echo "[1/3] Minting short-lived Microsoft Entra ARM access token (ephemeral — never written to disk)..."
ACCESS_TOKEN="$(az account get-access-token --resource https://management.azure.com --query accessToken -o tsv)"

PAYLOAD="$(python3 -c '
import json, os
print(json.dumps({
    "accessToken": os.environ["ACCESS_TOKEN"],
    "tenantId": os.environ["TENANT_ID"],
    "subscriptionId": os.environ["SUB_ID"],
    "resourceGroup": os.environ["RESOURCE_GROUP"],
    "location": os.environ["LOCATION"],
}))
' ACCESS_TOKEN="${ACCESS_TOKEN}" TENANT_ID="${TENANT_ID}" SUB_ID="${SUB_ID}" RESOURCE_GROUP="${RESOURCE_GROUP}" LOCATION="${LOCATION}")"

echo "[2/3] Sending ephemeral token over authenticated IoT Hub Direct Method '${METHOD_NAME}' (:443) -> ${DEVICE_ID}/${MODULE_ID}..."
az iot hub invoke-module-method \
  --hub-name "${HUB_NAME}" \
  --device-id "${DEVICE_ID}" \
  --module-id "${MODULE_ID}" \
  --method-name "${METHOD_NAME}" \
  --method-payload "${PAYLOAD}" \
  --timeout 60 \
  --auth-type login

unset ACCESS_TOKEN PAYLOAD

echo "[3/3] Once '${DEVICE_ID}' shows Connected in Azure Arc, enable Entra ID SSH:"
echo "  az connectedmachine extension create \\"
echo "    --machine-name \"${DEVICE_ID}\" --resource-group \"${RESOURCE_GROUP}\" --location \"${LOCATION}\" \\"
echo "    --name AADSSHLoginForLinux --publisher Microsoft.Azure.ActiveDirectory --type AADSSHLoginForLinux"
echo "  az ssh arc --resource-group \"${RESOURCE_GROUP}\" --name \"${DEVICE_ID}\""
