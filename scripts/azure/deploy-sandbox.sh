#!/usr/bin/env bash
# Deploy a self-contained, outbound-only Azure IoT Operations + Synthetic IP Camera sandbox.
#
# Security defaults:
#   - Private VNet + Azure NAT Gateway (simulates outbound-only Wi-Fi egress)
#   - NO public IP on the edge VM and NO inbound SSH/RDP rules
#   - Storage Account created with anonymous blob access disabled (--allow-blob-public-access false)
#   - Synthetic MediaMTX + FFmpeg H.264 test stream only (zero real video / PII)
#
# Prerequisites:
#   - Azure CLI logged in (`az login`) with Contributor/Owner access to target subscription
#   - Extensions: connectedk8s, k8s-extension, customlocation, azure-iot-ops
#
# Usage:
#   RESOURCE_GROUP=rg-edge-camera-demo LOCATION=eastus2 ./scripts/azure/deploy-sandbox.sh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

RESOURCE_GROUP="${RESOURCE_GROUP:-rg-edge-camera-demo}"
LOCATION="${LOCATION:-eastus2}"
PREFIX="${PREFIX:-edgecam}"
VM_SIZE="${VM_SIZE:-Standard_D4s_v6}"
AIO_SKU="${AIO_SKU:-Essentials}"
MEDIA_CONNECTOR_VERSION="${MEDIA_CONNECTOR_VERSION:-1.6.5}"
STATE_FILE="${REPO_ROOT}/.azure-sandbox-state"

# Deterministic short suffix per resource group so reruns are idempotent
SUFFIX="$(printf '%s' "${RESOURCE_GROUP}-${LOCATION}" | shasum -a 256 | cut -c1-6)"

VNET_NAME="${PREFIX}-vnet"
SUBNET_NAME="edge-subnet"
NSG_NAME="${PREFIX}-nsg"
NAT_PIP_NAME="${PREFIX}-nat-pip"
NAT_GW_NAME="${PREFIX}-natgw"
VM_NAME="${PREFIX}-gw-vm"
STORAGE_NAME="${PREFIX}st${SUFFIX}"
EH_NAMESPACE="${PREFIX}-eh-${SUFFIX}"
EH_NAME="camera-telemetry"
ARC_CLUSTER_NAME="${PREFIX}-arc-${SUFFIX}"
SCHEMA_REG_NAME="${PREFIX}-sr-${SUFFIX}"
ADR_NAMESPACE_NAME="${PREFIX}-adr-${SUFFIX}"
AIO_INSTANCE_NAME="${PREFIX}-aio-${SUFFIX}"
CUSTOM_LOCATION_NAME="${PREFIX}-cl-${SUFFIX}"

log() {
  echo ""
  echo "========================================================================"
  echo "[$(date -u +%H:%M:%S)] $*"
  echo "========================================================================"
}

require_cmd() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "ERROR: Missing required command '$1'." >&2
    exit 1
  fi
}

require_cmd az

SUB_ID="$(az account show --query id -o tsv)"
TENANT_ID="$(az account show --query tenantId -o tsv)"
echo "Subscription : ${SUB_ID}"
echo "Resource Grp : ${RESOURCE_GROUP} (${LOCATION})"
echo "Edge VM      : ${VM_NAME} (${VM_SIZE}, private IP only, NAT Gateway egress)"
echo "AIO Instance : ${AIO_INSTANCE_NAME} (SKU: ${AIO_SKU})"

log "1/9 Ensuring required Azure Resource Providers & CLI extensions"
for rp in \
  Microsoft.ExtendedLocation \
  Microsoft.SecretSyncController \
  Microsoft.Kubernetes \
  Microsoft.KubernetesConfiguration \
  Microsoft.IoTOperations \
  Microsoft.DeviceRegistry \
  Microsoft.EventHub \
  Microsoft.Storage; do
  state="$(az provider show -n "${rp}" --query registrationState -o tsv 2>/dev/null || echo "NotRegistered")"
  if [[ "${state}" != "Registered" ]]; then
    echo "Registering ${rp}..."
    az provider register -n "${rp}" --wait >/dev/null
  fi
done

for ext in connectedk8s k8s-extension customlocation azure-iot-ops; do
  if ! az extension show -n "${ext}" >/dev/null 2>&1; then
    az extension add --name "${ext}" --yes >/dev/null
  fi
done

log "2/9 Creating Resource Group & Private Outbound-Only Network (VNet + NAT Gateway)"
az group create --name "${RESOURCE_GROUP}" --location "${LOCATION}" --tags purpose=edge-camera-sandbox data=synthetic >/dev/null

az network nsg create -g "${RESOURCE_GROUP}" -n "${NSG_NAME}" -l "${LOCATION}" >/dev/null
az network public-ip create -g "${RESOURCE_GROUP}" -n "${NAT_PIP_NAME}" -l "${LOCATION}" --sku Standard --allocation-method Static >/dev/null
az network nat gateway create -g "${RESOURCE_GROUP}" -n "${NAT_GW_NAME}" -l "${LOCATION}" --public-ip-addresses "${NAT_PIP_NAME}" --idle-timeout 10 >/dev/null

az network vnet create \
  -g "${RESOURCE_GROUP}" -n "${VNET_NAME}" -l "${LOCATION}" \
  --address-prefixes 10.20.0.0/16 \
  --subnet-name "${SUBNET_NAME}" \
  --subnet-prefixes 10.20.1.0/24 \
  --network-security-group "${NSG_NAME}" >/dev/null

az network vnet subnet update \
  -g "${RESOURCE_GROUP}" --vnet-name "${VNET_NAME}" -n "${SUBNET_NAME}" \
  --nat-gateway "${NAT_GW_NAME}" >/dev/null

log "3/9 Creating Storage Account (HNS enabled, anonymous blob access OFF) & Event Hubs"
az storage account create \
  -g "${RESOURCE_GROUP}" -n "${STORAGE_NAME}" -l "${LOCATION}" \
  --sku Standard_LRS --kind StorageV2 \
  --enable-hierarchical-namespace true \
  --allow-blob-public-access false \
  --https-only true \
  --min-tls-version TLS1_2 >/dev/null

STORAGE_ID="$(az storage account show -g "${RESOURCE_GROUP}" -n "${STORAGE_NAME}" --query id -o tsv)"

az eventhubs namespace create -g "${RESOURCE_GROUP}" -n "${EH_NAMESPACE}" -l "${LOCATION}" --sku Standard >/dev/null
az eventhubs eventhub create -g "${RESOURCE_GROUP}" --namespace-name "${EH_NAMESPACE}" -n "${EH_NAME}" --partition-count 2 --cleanup-policy Delete --retention-time-in-hours 24 >/dev/null

log "4/9 Creating Ubuntu 24.04 Simulated Edge Gateway VM (NO Public IP)"
if ! az vm show -g "${RESOURCE_GROUP}" -n "${VM_NAME}" >/dev/null 2>&1; then
  az vm create \
    -g "${RESOURCE_GROUP}" -n "${VM_NAME}" -l "${LOCATION}" \
    --image Ubuntu2404 \
    --size "${VM_SIZE}" \
    --os-disk-size-gb 64 \
    --storage-sku Premium_LRS \
    --vnet-name "${VNET_NAME}" \
    --subnet "${SUBNET_NAME}" \
    --nsg "" \
    --public-ip-address "" \
    --admin-username edgeadmin \
    --generate-ssh-keys \
    --assign-identity \
    --security-type TrustedLaunch >/dev/null
else
  echo "VM ${VM_NAME} already exists; reusing."
fi

VM_PRINCIPAL_ID="$(az vm show -g "${RESOURCE_GROUP}" -n "${VM_NAME}" --query identity.principalId -o tsv)"
RG_SCOPE="/subscriptions/${SUB_ID}/resourceGroups/${RESOURCE_GROUP}"

# Grant temporary RG-scoped Contributor to the VM identity so it can self-connect to Arc via private egress
az role assignment create \
  --assignee-object-id "${VM_PRINCIPAL_ID}" \
  --assignee-principal-type ServicePrincipal \
  --role "Contributor" \
  --scope "${RG_SCOPE}" >/dev/null 2>&1 || true

# Allow RBAC propagation
sleep 15

CUSTOM_LOCATIONS_OID="$(az ad sp show --id bc313c14-388c-4e7d-a58e-70017303ee3b --query id -o tsv)"
echo "Custom Locations RP Object ID: ${CUSTOM_LOCATIONS_OID}"

log "5/9 Bootstrapping K3s (>=1.33) + Arc-Enabled Kubernetes inside the private Edge VM"
# Use az vm run-command invoke so we never expose port 22 on the internet
az vm run-command invoke \
  -g "${RESOURCE_GROUP}" -n "${VM_NAME}" \
  --command-id RunShellScript \
  --scripts "
set -eu
export DEBIAN_FRONTEND=noninteractive

# AIO kernel sysctl prerequisites
cat <<'EOF' > /etc/sysctl.d/99-azure-iot-ops.conf
fs.inotify.max_user_instances = 8192
fs.inotify.max_user_watches = 524288
fs.file-max = 100000
EOF
sysctl --system >/dev/null

# Install K3s v1.33 if not present
if ! command -v k3s >/dev/null 2>&1; then
  curl -sfL https://get.k3s.io | INSTALL_K3S_CHANNEL='v1.33' sh -s - --write-kubeconfig-mode 644
fi

export KUBECONFIG=/etc/rancher/k3s/k3s.yaml
for _ in \$(seq 1 30); do
  if kubectl get nodes 2>/dev/null | grep -q ' Ready '; then
    break
  fi
  sleep 3
done
kubectl wait --for=condition=Ready node --all --timeout=120s

# Install Azure CLI + connectedk8s extension if missing
if ! command -v az >/dev/null 2>&1; then
  curl -sL https://aka.ms/InstallAzureCLIDeb | bash >/dev/null
fi
az extension add --name connectedk8s --yes >/dev/null 2>&1 || true

# Authenticate with VM Managed Identity and connect K3s cluster to Azure Arc
az login --identity --allow-no-subscriptions >/dev/null
az account set --subscription '${SUB_ID}'

if ! az connectedk8s show -g '${RESOURCE_GROUP}' -n '${ARC_CLUSTER_NAME}' >/dev/null 2>&1; then
  az connectedk8s connect \
    --name '${ARC_CLUSTER_NAME}' \
    --resource-group '${RESOURCE_GROUP}' \
    --location '${LOCATION}' \
    --enable-oidc-issuer \
    --enable-workload-identity
fi

az connectedk8s enable-features \
  --name '${ARC_CLUSTER_NAME}' \
  --resource-group '${RESOURCE_GROUP}' \
  --custom-locations-oid '${CUSTOM_LOCATIONS_OID}' \
  --features cluster-connect custom-locations

kubectl get nodes -o wide
"

log "6/9 Deploying Synthetic RTSP Camera Pod (MediaMTX + FFmpeg testsrc2) inside K3s"
SYNTH_YAML_B64="$(base64 < "${REPO_ROOT}/scripts/synthetic-camera/mediamtx-synthetic-cam.yaml" | tr -d '\n')"
az vm run-command invoke \
  -g "${RESOURCE_GROUP}" -n "${VM_NAME}" \
  --command-id RunShellScript \
  --scripts "
set -eu
export KUBECONFIG=/etc/rancher/k3s/k3s.yaml
echo '${SYNTH_YAML_B64}' | base64 -d | kubectl apply -f -
kubectl -n synthetic-camera rollout status deployment/synthetic-camera --timeout=180s
kubectl -n synthetic-camera get pods,svc
"

log "7/9 Creating Schema Registry, Device Registry Namespace, and Azure IoT Operations Instance"
if ! az iot ops schema registry show -g "${RESOURCE_GROUP}" -n "${SCHEMA_REG_NAME}" >/dev/null 2>&1; then
  az iot ops schema registry create \
    -g "${RESOURCE_GROUP}" \
    -n "${SCHEMA_REG_NAME}" \
    --registry-namespace "${SCHEMA_REG_NAME}" \
    --sa-resource-id "${STORAGE_ID}" \
    --location "${LOCATION}" >/dev/null
fi
SR_ID="$(az iot ops schema registry show -g "${RESOURCE_GROUP}" -n "${SCHEMA_REG_NAME}" --query id -o tsv)"

if ! az iot ops ns show -g "${RESOURCE_GROUP}" -n "${ADR_NAMESPACE_NAME}" >/dev/null 2>&1; then
  az iot ops ns create \
    -g "${RESOURCE_GROUP}" \
    -n "${ADR_NAMESPACE_NAME}" \
    --location "${LOCATION}" >/dev/null
fi
NS_ID="$(az iot ops ns show -g "${RESOURCE_GROUP}" -n "${ADR_NAMESPACE_NAME}" --query id -o tsv)"

echo "Running az iot ops init (foundation extensions)..."
az iot ops init \
  --cluster "${ARC_CLUSTER_NAME}" \
  --resource-group "${RESOURCE_GROUP}" \
  --no-progress

if ! az iot ops show -g "${RESOURCE_GROUP}" -n "${AIO_INSTANCE_NAME}" >/dev/null 2>&1; then
  echo "Running az iot ops create (SKU: ${AIO_SKU})..."
  az iot ops create \
    --cluster "${ARC_CLUSTER_NAME}" \
    --resource-group "${RESOURCE_GROUP}" \
    --name "${AIO_INSTANCE_NAME}" \
    --sr-resource-id "${SR_ID}" \
    --ns-resource-id "${NS_ID}" \
    --custom-location "${CUSTOM_LOCATION_NAME}" \
    --sku "${AIO_SKU}" \
    --description "Synthetic Edge Camera Onboarding Sandbox" \
    --no-progress
fi

log "8/9 Configuring AIO Media Connector Template & Synthetic RTSP Device/Asset"
if ! az iot ops connector template show -g "${RESOURCE_GROUP}" -i "${AIO_INSTANCE_NAME}" -n "media-connector" >/dev/null 2>&1; then
  az iot ops connector template create \
    -g "${RESOURCE_GROUP}" \
    --instance "${AIO_INSTANCE_NAME}" \
    --name "media-connector" \
    --connector-metadata-ref "mcr.microsoft.com/azureiotoperations/akri-connectors/media-metadata:${MEDIA_CONNECTOR_VERSION}"
fi

if ! az iot ops ns device show -g "${RESOURCE_GROUP}" --ns "${ADR_NAMESPACE_NAME}" -n "synthetic-rtsp-cam-01" >/dev/null 2>&1; then
  az iot ops ns device create \
    -g "${RESOURCE_GROUP}" \
    --instance "${AIO_INSTANCE_NAME}" \
    --name "synthetic-rtsp-cam-01" \
    --manufacturer "SyntheticLab" \
    --model "MediaMTX-TestPattern"
fi

az iot ops ns device endpoint inbound add media \
  -g "${RESOURCE_GROUP}" \
  --instance "${AIO_INSTANCE_NAME}" \
  --device "synthetic-rtsp-cam-01" \
  --name "rtsp-cam1" \
  --endpoint-address "rtsp://synthetic-camera.synthetic-camera.svc.cluster.local:8554/cam1" \
  --replace true

if ! az iot ops ns asset show -g "${RESOURCE_GROUP}" --ns "${ADR_NAMESPACE_NAME}" -n "synthetic-cam-feed" >/dev/null 2>&1; then
  az iot ops ns asset media create \
    -g "${RESOURCE_GROUP}" \
    --instance "${AIO_INSTANCE_NAME}" \
    --name "synthetic-cam-feed" \
    --device "synthetic-rtsp-cam-01" \
    --endpoint "rtsp-cam1" \
    --display-name "Synthetic Camera Feed (H.264 Test Pattern)" \
    --description "Zero-PII synthetic testsrc2 RTSP stream for sandbox demos"
fi

az iot ops ns asset media stream add \
  -g "${RESOURCE_GROUP}" \
  --instance "${AIO_INSTANCE_NAME}" \
  --asset "synthetic-cam-feed" \
  --name "snapshot-stream" \
  --task-type "snapshot-to-mqtt" \
  --format "jpeg" \
  --snapshots-per-sec 0.2 \
  --destination topic="cameras/synthetic-cam-01/snapshots" qos=Qos1 retain=Never ttl=60 \
  --replace true

log "9/9 Writing local state summary & revoking temporary VM RG Contributor role"
az role assignment delete \
  --assignee "${VM_PRINCIPAL_ID}" \
  --role "Contributor" \
  --scope "${RG_SCOPE}" >/dev/null 2>&1 || true

cat <<EOF > "${STATE_FILE}"
RESOURCE_GROUP=${RESOURCE_GROUP}
LOCATION=${LOCATION}
VM_NAME=${VM_NAME}
ARC_CLUSTER_NAME=${ARC_CLUSTER_NAME}
AIO_INSTANCE_NAME=${AIO_INSTANCE_NAME}
ADR_NAMESPACE_NAME=${ADR_NAMESPACE_NAME}
SCHEMA_REG_NAME=${SCHEMA_REG_NAME}
STORAGE_NAME=${STORAGE_NAME}
EH_NAMESPACE=${EH_NAMESPACE}
EH_NAME=${EH_NAME}
EOF

echo "Sandbox deployment complete!"
echo "State saved to: ${STATE_FILE} (gitignored)"
echo "Verify pods via: az vm run-command invoke -g ${RESOURCE_GROUP} -n ${VM_NAME} --command-id RunShellScript --scripts 'KUBECONFIG=/etc/rancher/k3s/k3s.yaml kubectl get pods -A'"
