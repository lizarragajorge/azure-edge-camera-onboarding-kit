#!/usr/bin/env bash
# Deploy the lightweight Azure IoT Hub + Device Provisioning Service (DPS) fallback sandbox.
# Use this path for 8 GB RAM gateways or when Azure Arc / Azure IoT Operations is on policy hold.
# Proves zero-touch enrollment and outbound-only TCP 443 telemetry (HTTPS / MQTT over WebSockets).
#
# Usage:
#   RESOURCE_GROUP=rg-edge-camera-demo LOCATION=eastus2 ./scripts/azure/deploy-dps-fallback.sh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

RESOURCE_GROUP="${RESOURCE_GROUP:-rg-edge-camera-demo}"
LOCATION="${LOCATION:-eastus2}"
PREFIX="${PREFIX:-edgecam}"
IOTHUB_SKU="${IOTHUB_SKU:-S1}"
ENROLLMENT_GROUP_ID="${ENROLLMENT_GROUP_ID:-edge-gateways-sim}"
SIM_DEVICE_ID="${SIM_DEVICE_ID:-sim-gw-01}"

SUFFIX="$(printf '%s' "${RESOURCE_GROUP}-${LOCATION}" | shasum -a 256 | cut -c1-6)"
IOTHUB_NAME="${PREFIX}-iothub-${SUFFIX}"
DPS_NAME="${PREFIX}-dps-${SUFFIX}"

echo "========================================================================"
echo " Deploying IoT Hub + DPS Fallback Sandbox"
echo " Resource Group : ${RESOURCE_GROUP} (${LOCATION})"
echo " IoT Hub        : ${IOTHUB_NAME} (SKU: ${IOTHUB_SKU})"
echo " DPS            : ${DPS_NAME}"
echo "========================================================================"

if ! az extension show -n azure-iot >/dev/null 2>&1; then
  az extension add --name azure-iot --yes >/dev/null
fi

az group create --name "${RESOURCE_GROUP}" --location "${LOCATION}" --tags purpose=edge-camera-sandbox data=synthetic >/dev/null

if ! az iot hub show -g "${RESOURCE_GROUP}" -n "${IOTHUB_NAME}" >/dev/null 2>&1; then
  echo "[1/4] Creating Azure IoT Hub (${IOTHUB_SKU})..."
  az iot hub create -g "${RESOURCE_GROUP}" -n "${IOTHUB_NAME}" -l "${LOCATION}" --sku "${IOTHUB_SKU}" --partition-count 2 >/dev/null
else
  echo "[1/4] IoT Hub ${IOTHUB_NAME} already exists; reusing."
fi

if ! az iot dps show -g "${RESOURCE_GROUP}" -n "${DPS_NAME}" >/dev/null 2>&1; then
  echo "[2/4] Creating Azure IoT Hub DPS..."
  az iot dps create -g "${RESOURCE_GROUP}" -n "${DPS_NAME}" -l "${LOCATION}" --sku S1 >/dev/null
else
  echo "[2/4] DPS ${DPS_NAME} already exists; reusing."
fi

echo "[3/4] Linking IoT Hub to DPS..."
HUB_CONN_STR="$(az iot hub connection-string show -g "${RESOURCE_GROUP}" -n "${IOTHUB_NAME}" --policy-name iothubowner --query connectionString -o tsv)"
if ! az iot dps linked-hub list -g "${RESOURCE_GROUP}" --dps-name "${DPS_NAME}" --query "[?contains(name, '${IOTHUB_NAME}')]" -o tsv | grep -q .; then
  az iot dps linked-hub create -g "${RESOURCE_GROUP}" --dps-name "${DPS_NAME}" --connection-string "${HUB_CONN_STR}" --location "${LOCATION}" >/dev/null
fi

echo "[4/4] Creating DPS enrollment group '${ENROLLMENT_GROUP_ID}' (sandbox symmetric-key demo; use TPM/X.509 in production)..."
if ! az iot dps enrollment-group show -g "${RESOURCE_GROUP}" --dps-name "${DPS_NAME}" --enrollment-id "${ENROLLMENT_GROUP_ID}" >/dev/null 2>&1; then
  az iot dps enrollment-group create \
    -g "${RESOURCE_GROUP}" \
    --dps-name "${DPS_NAME}" \
    --enrollment-id "${ENROLLMENT_GROUP_ID}" \
    --allocation-policy hashed >/dev/null
fi

ID_SCOPE="$(az iot dps show -g "${RESOURCE_GROUP}" -n "${DPS_NAME}" --query properties.idScope -o tsv)"
PRIMARY_KEY="$(az iot dps enrollment-group show -g "${RESOURCE_GROUP}" --dps-name "${DPS_NAME}" --enrollment-id "${ENROLLMENT_GROUP_ID}" --show-keys --query attestation.symmetricKey.primaryKey -o tsv)"

echo ""
echo "Running outbound TCP 443 DPS enrollment + IoT Hub heartbeat simulation for '${SIM_DEVICE_ID}'..."
python3 "${SCRIPT_DIR}/simulate-dps-gateway.py" \
  --id-scope "${ID_SCOPE}" \
  --registration-id "${SIM_DEVICE_ID}" \
  --group-key "${PRIMARY_KEY}" \
  --messages 3

echo ""
echo "Verifying device identity in IoT Hub:"
az iot hub device-identity show -g "${RESOURCE_GROUP}" --hub-name "${IOTHUB_NAME}" --device-id "${SIM_DEVICE_ID}" --query "{deviceId:deviceId,status:status,connectionState:connectionState,lastActivityTime:lastActivityTime}" -o table
