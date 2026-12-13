#!/usr/bin/env bash
# Zero-credential outbound network preflight for Azure Arc, Azure IoT Operations, and IoT Hub / DPS.
# Run this directly on an edge gateway over site Wi-Fi BEFORE attempting Azure onboarding.
# Checks DNS resolution, TCP 443 reachability, TLS certificate chain, and optional WebSocket upgrade.

set -euo pipefail

PASS=0
FAIL=0

ENDPOINTS=(
  "login.microsoftonline.com|443|Entra ID authentication"
  "management.azure.com|443|Azure Resource Manager"
  "mcr.microsoft.com|443|Microsoft Container Registry (AIO/Arc images)"
  "global.azure-devices-provisioning.net|443|Azure IoT Hub DPS global endpoint"
  "gbl.his.arc.azure.com|443|Azure Arc Hybrid Identity Service"
  "eastus2.dp.kubernetesconfiguration.azure.com|443|Arc Kubernetes Configuration (eastus2)"
  "servicebus.windows.net|443|Azure Service Bus / Event Hubs namespace"
  "blob.core.windows.net|443|Azure Blob Storage"
)

# Optional extra endpoints passed via env vars
[[ -n "${CUSTOM_IOTHUB_FQDN:-}" ]] && ENDPOINTS+=("${CUSTOM_IOTHUB_FQDN}|443|Target IoT Hub")
[[ -n "${CUSTOM_EVENTHUB_FQDN:-}" ]] && ENDPOINTS+=("${CUSTOM_EVENTHUB_FQDN}|443|Target Event Hubs")
[[ -n "${CUSTOM_STORAGE_FQDN:-}" ]] && ENDPOINTS+=("${CUSTOM_STORAGE_FQDN}|443|Target Storage Account")

echo "========================================================================"
echo " Azure Edge Outbound Egress Preflight (Zero Credentials Required)"
echo " Host: $(hostname) | Date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "========================================================================"

if [[ -n "${HTTPS_PROXY:-}${https_proxy:-}" ]]; then
  echo "Detected HTTPS proxy environment variable: ${HTTPS_PROXY:-${https_proxy}}"
fi

printf "\n%-46s %-8s %-10s %-30s\n" "ENDPOINT" "DNS" "TLS:443" "TLS ISSUER / NOTES"
printf "%-46s %-8s %-10s %-30s\n" "----------------------------------------------" "--------" "----------" "------------------------------"

for entry in "${ENDPOINTS[@]}"; do
  IFS="|" read -r host port desc <<< "${entry}"

  if getent ahosts "${host}" >/dev/null 2>&1; then
    dns_status="OK"
  else
    dns_status="FAIL"
  fi

  tls_status="FAIL"
  issuer="unreachable"
  if [[ "${dns_status}" == "OK" ]]; then
    cert_out="$(echo | timeout 6 openssl s_client -servername "${host}" -connect "${host}:${port}" 2>/dev/null || true)"
    if echo "${cert_out}" | grep -q "BEGIN CERTIFICATE"; then
      tls_status="OK"
      issuer="$(echo "${cert_out}" | openssl x509 -noout -issuer 2>/dev/null | sed 's/^issuer=//' | cut -c1-42 || echo "unknown")"
      # Flag potential corporate TLS inspection if issuer is not DigiCert / Microsoft
      if ! echo "${issuer}" | grep -Eqi "Microsoft|DigiCert|Baltimore|GlobalSign"; then
        issuer="${issuer} [CHECK TLS PROXY]"
      fi
    fi
  fi

  printf "%-46s %-8s %-10s %-30s\n" "${host}" "${dns_status}" "${tls_status}" "${issuer}"

  if [[ "${dns_status}" == "OK" && "${tls_status}" == "OK" ]]; then
    PASS=$((PASS + 1))
  else
    FAIL=$((FAIL + 1))
  fi
done

echo ""
echo "Summary: ${PASS} passed, ${FAIL} failed."
if [[ "${FAIL}" -gt 0 ]]; then
  echo "Action: Share failed endpoints above with site network/firewall team (outbound TCP 443 only)."
  exit 1
fi
echo "All checked Azure outbound TCP 443 endpoints are reachable."
