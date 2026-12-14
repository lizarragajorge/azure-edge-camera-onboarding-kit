#!/usr/bin/env bash
# IT Bulk-Import Helper: Register hardware TPM 2.0 Individual Enrollments in Azure DPS
# from a CSV manifest produced by a 3rd-party kitter (scripts/gateway/export-tpm-ek.sh).
#
# Expected CSV header:
#   registration_id,device_id,hostname,serial,endorsement_key
#
# Usage:
#   RESOURCE_GROUP=rg-edge-camera-demo DPS_NAME=<your-dps> \
#     ./scripts/azure/register-tpm-enrollments.sh ./tpm-kitting-manifest.csv

set -euo pipefail

CSV_FILE="${1:-}"
RESOURCE_GROUP="${RESOURCE_GROUP:-rg-edge-camera-demo}"
DPS_NAME="${DPS_NAME:-}"
EDGE_ENABLED="${EDGE_ENABLED:-true}"

if [[ -z "${CSV_FILE}" || ! -f "${CSV_FILE}" ]]; then
  echo "Usage: RESOURCE_GROUP=<rg> DPS_NAME=<dps-name> $0 <tpm-kitting-manifest.csv>" >&2
  exit 1
fi

if ! az extension show -n azure-iot >/dev/null 2>&1; then
  az extension add --name azure-iot --yes >/dev/null
fi

if [[ -z "${DPS_NAME}" ]]; then
  DPS_NAME="$(az iot dps list -g "${RESOURCE_GROUP}" --query "[0].name" -o tsv || true)"
fi

if [[ -z "${DPS_NAME}" ]]; then
  echo "ERROR: No DPS instance found in resource group '${RESOURCE_GROUP}'. Set DPS_NAME explicitly." >&2
  exit 1
fi

echo "========================================================================"
echo " Importing Hardware TPM 2.0 Enrollments into Azure DPS"
echo " Resource Group : ${RESOURCE_GROUP}"
echo " DPS Instance   : ${DPS_NAME}"
echo " IoT Edge Mode  : ${EDGE_ENABLED}"
echo " Manifest CSV   : ${CSV_FILE}"
echo "========================================================================"

IMPORTED=0
LINE_NO=0

while IFS=, read -r REG_ID DEVICE_ID HOSTNAME SERIAL EK_B64; do
  LINE_NO=$((LINE_NO + 1))
  # Skip header, empty lines, and comments
  [[ "${LINE_NO}" -eq 1 && "${REG_ID}" == "registration_id" ]] && continue
  [[ -z "${REG_ID}" || "${REG_ID}" == \#* ]] && continue

  REG_ID="$(printf '%s' "${REG_ID}" | tr -d '[:space:]\r')"
  DEVICE_ID="$(printf '%s' "${DEVICE_ID:-${REG_ID}}" | tr -d '[:space:]\r')"
  HOSTNAME="$(printf '%s' "${HOSTNAME:-${DEVICE_ID}}" | tr -d '[:space:]\r')"
  SERIAL="$(printf '%s' "${SERIAL:-unknown}" | tr -d '[:space:]\r')"
  EK_B64="$(printf '%s' "${EK_B64}" | tr -d '[:space:]\r')"

  if [[ -z "${EK_B64}" ]]; then
    echo "[SKIP] Line ${LINE_NO}: missing endorsement_key for '${REG_ID}'" >&2
    continue
  fi

  TAGS_JSON="$(printf '{"hostname":"%s","serial":"%s","onboarding":"zero-touch-tpm"}' "${HOSTNAME}" "${SERIAL}")"

  if az iot dps enrollment show -g "${RESOURCE_GROUP}" --dps-name "${DPS_NAME}" --enrollment-id "${REG_ID}" >/dev/null 2>&1; then
    echo "[UPDATE] Updating existing TPM enrollment '${REG_ID}' (deviceId=${DEVICE_ID})..."
    az iot dps enrollment update \
      -g "${RESOURCE_GROUP}" \
      --dps-name "${DPS_NAME}" \
      --enrollment-id "${REG_ID}" \
      --endorsement-key "${EK_B64}" \
      --device-id "${DEVICE_ID}" \
      --edge-enabled "${EDGE_ENABLED}" \
      --initial-twin-tags "${TAGS_JSON}" >/dev/null
  else
    echo "[CREATE] Creating TPM individual enrollment '${REG_ID}' (deviceId=${DEVICE_ID})..."
    az iot dps enrollment create \
      -g "${RESOURCE_GROUP}" \
      --dps-name "${DPS_NAME}" \
      --enrollment-id "${REG_ID}" \
      --attestation-type tpm \
      --endorsement-key "${EK_B64}" \
      --device-id "${DEVICE_ID}" \
      --edge-enabled "${EDGE_ENABLED}" \
      --initial-twin-tags "${TAGS_JSON}" >/dev/null
  fi
  IMPORTED=$((IMPORTED + 1))
done < "${CSV_FILE}"

echo ""
echo "Done. Registered/updated ${IMPORTED} hardware TPM 2.0 enrollment(s) in '${DPS_NAME}'."
echo "Devices can now attest over outbound TCP 443 with zero baked secrets and zero custom CA."
