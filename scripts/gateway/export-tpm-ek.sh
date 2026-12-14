#!/usr/bin/env bash
# Kitter / Staging Helper: Extract a gateway's hardware TPM 2.0 public Endorsement Key (EK)
# and deterministic Registration ID for Azure IoT Hub DPS Individual Enrollment.
#
# Safe for 3rd-party staging partners: exports ONLY the PUBLIC Endorsement Key (no secrets,
# no Azure credentials required on the staging bench).
#
# Usage:
#   sudo ./scripts/gateway/export-tpm-ek.sh [--registration-id <custom-id>] [--csv <path/to/manifest.csv>]
#
# Example:
#   sudo ./scripts/gateway/export-tpm-ek.sh --csv ./tpm-kitting-manifest.csv

set -euo pipefail

CUSTOM_REG_ID=""
CSV_FILE=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --registration-id)
      CUSTOM_REG_ID="${2:-}"
      shift 2
      ;;
    --csv)
      CSV_FILE="${2:-}"
      shift 2
      ;;
    -h|--help)
      sed -n '2,12p' "$0"
      exit 0
      ;;
    *)
      echo "ERROR: Unknown argument: $1" >&2
      exit 1
      ;;
  esac
done

if [[ "${EUID}" -ne 0 ]]; then
  echo "ERROR: Run with sudo/root so tpm2-tools can access /dev/tpmrm0." >&2
  exit 1
fi

if [[ ! -e /dev/tpmrm0 && ! -e /dev/tpm0 ]]; then
  echo "ERROR: No hardware TPM 2.0 device (/dev/tpmrm0 or /dev/tpm0) detected on this host." >&2
  exit 1
fi

for bin in tpm2_readpublic tpm2_createek tpm2_createprimary tpm2_evictcontrol tpm2_flushcontext sha256sum base64; do
  if ! command -v "${bin}" >/dev/null 2>&1; then
    echo "ERROR: Required tool '${bin}' not found. Install with: sudo apt-get install -y tpm2-tools" >&2
    exit 1
  fi
done

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "${TMP_DIR}"' EXIT
EK_PUB="${TMP_DIR}/ek.pub"
SRK_CTX="${TMP_DIR}/srk.ctx"

# Read existing RSA EK at persistent handle 0x81010001; initialize EK + SRK if blank
if ! tpm2_readpublic -Q -c 0x81010001 -o "${EK_PUB}" 2>/dev/null; then
  tpm2_createek -c 0x81010001 -G rsa -u "${EK_PUB}" >/dev/null
  tpm2_createprimary -Q -C o -c "${SRK_CTX}" >/dev/null
  tpm2_evictcontrol -c "${SRK_CTX}" 0x81000001 >/dev/null
  tpm2_flushcontext -t >/dev/null
fi

# Official Microsoft Learn formula for deterministic TPM Registration ID (lowercase alphanumeric)
DERIVED_REG_ID="$(sha256sum -b "${EK_PUB}" | cut -d' ' -f1 | sed -e 's/[^[:alnum:]]//g')"
REG_ID="${CUSTOM_REG_ID:-${DERIVED_REG_ID}}"
EK_B64="$(base64 -w0 "${EK_PUB}")"
HOST_NAME="$(hostname -s 2>/dev/null || echo unknown)"
SERIAL="$(cat /sys/class/dmi/id/product_serial 2>/dev/null | tr -d '[:space:],' || echo unknown)"

echo "========================================================================"
echo " Hardware TPM 2.0 Provisioning Identity (PUBLIC DATA ONLY — NO SECRETS)"
echo "========================================================================"
echo "Hostname        : ${HOST_NAME}"
echo "Hardware Serial : ${SERIAL}"
echo "Registration ID : ${REG_ID}"
echo "Endorsement Key : ${EK_B64}"
echo "========================================================================"

if [[ -n "${CSV_FILE}" ]]; then
  if [[ ! -f "${CSV_FILE}" ]]; then
    echo "registration_id,device_id,hostname,serial,endorsement_key" > "${CSV_FILE}"
  fi
  echo "${REG_ID},${HOST_NAME},${HOST_NAME},${SERIAL},${EK_B64}" >> "${CSV_FILE}"
  echo "Appended to kitting manifest: ${CSV_FILE}"
  echo "Hand this CSV to IT to import via: ./scripts/azure/register-tpm-enrollments.sh"
fi
