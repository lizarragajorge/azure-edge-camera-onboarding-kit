#!/usr/bin/env bash
# Tear down the entire Azure sandbox Resource Group cleanly to stop all ongoing billing.
#
# Usage:
#   RESOURCE_GROUP=rg-edge-camera-demo ./scripts/azure/teardown-sandbox.sh

set -euo pipefail

RESOURCE_GROUP="${RESOURCE_GROUP:-rg-edge-camera-demo}"

echo "WARNING: This will permanently delete Resource Group '${RESOURCE_GROUP}' and ALL resources inside it."
read -r -p "Type the resource group name ('${RESOURCE_GROUP}') to confirm: " CONFIRM

if [[ "${CONFIRM}" != "${RESOURCE_GROUP}" ]]; then
  echo "Confirmation did not match. Aborting."
  exit 1
fi

az group delete --name "${RESOURCE_GROUP}" --yes --no-wait
echo "Deletion initiated for Resource Group '${RESOURCE_GROUP}'."
echo "Track progress with: az group show -n ${RESOURCE_GROUP} --query properties.provisioningState -o tsv"
