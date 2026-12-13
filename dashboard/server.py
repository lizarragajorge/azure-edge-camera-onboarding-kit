#!/usr/bin/env python3
"""Zero-dependency localhost live status bridge for the Azure Edge Camera Onboarding Dashboard.

Queries live Azure resources using the signed-in `az` CLI session on 127.0.0.1 only —
zero credentials are exposed to the browser or committed to Git.

Usage:
  RESOURCE_GROUP=rg-edge-camera-demo python3 dashboard/server.py
  # Then open http://127.0.0.1:8787
"""

from __future__ import annotations

import json
import os
import socket
import ssl
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

DASHBOARD_DIR = Path(__file__).resolve().parent
REPO_ROOT = DASHBOARD_DIR.parent
STATE_FILE = REPO_ROOT / ".azure-sandbox-state"


def load_state() -> dict[str, str]:
    state: dict[str, str] = {}
    if STATE_FILE.exists():
        for line in STATE_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            state[k.strip()] = v.strip()
    rg = os.environ.get("RESOURCE_GROUP") or state.get("RESOURCE_GROUP") or "rg-edge-camera-demo"
    loc = os.environ.get("LOCATION") or state.get("LOCATION") or "eastus2"
    state.setdefault("RESOURCE_GROUP", rg)
    state.setdefault("LOCATION", loc)
    return state


def run_az_json(args: list[str], timeout: int = 25) -> tuple[bool, Any, str]:
    cmd = ["az", *args, "-o", "json"]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or f"exit {proc.returncode}").strip()
            return False, None, err[-400:]
        data = json.loads(proc.stdout) if proc.stdout.strip() else {}
        return True, data, ""
    except Exception as exc:
        return False, None, str(exc)


def collect_live_status() -> dict[str, Any]:
    t0 = time.perf_counter()
    state = load_state()
    rg = state["RESOURCE_GROUP"]
    now = datetime.now(timezone.utc).isoformat()

    with ThreadPoolExecutor(max_workers=7) as pool:
        f_acct = pool.submit(run_az_json, ["account", "show", "--query", "{name:name,user:user.name}"])
        f_vm = pool.submit(
            run_az_json,
            ["vm", "list", "-g", rg, "-d", "--query", "[0].{name:name,powerState:powerState,privateIps:privateIps,publicIps:publicIps,size:hardwareProfile.vmSize,os:storageProfile.imageReference.offer}"],
        )
        f_arc = pool.submit(
            run_az_json,
            ["connectedk8s", "list", "-g", rg, "--query", "[0].{name:name,connectivityStatus:connectivityStatus,kubernetesVersion:kubernetesVersion,agentVersion:agentVersion,lastConnectivityTime:lastConnectivityTime,totalCoreCount:totalCoreCount,totalNodeCount:totalNodeCount,provisioningState:provisioningState}"],
        )
        f_aio = pool.submit(
            run_az_json,
            ["iot", "ops", "list", "-g", rg, "--query", "[0].{name:name,provisioningState:properties.provisioningState,version:properties.version,description:properties.description}"],
        )
        f_st = pool.submit(
            run_az_json,
            ["storage", "account", "list", "-g", rg, "--query", "[0].{name:name,allowBlobPublicAccess:allowBlobPublicAccess,httpsOnly:enableHttpsTrafficOnly,minTls:minimumTlsVersion,hns:isHnsEnabled}"],
        )
        f_eh = pool.submit(
            run_az_json,
            ["eventhubs", "namespace", "list", "-g", rg, "--query", "[0].{name:name,status:status,sku:sku.name}"],
        )
        f_hub = pool.submit(
            run_az_json,
            ["iot", "hub", "list", "-g", rg, "--query", "[0].{name:name,state:properties.state,hostName:properties.hostName,sku:sku.name,disableLocalAuth:properties.disableLocalAuth}"],
        )
        f_dps = pool.submit(
            run_az_json,
            ["iot", "dps", "list", "-g", rg, "--query", "[0].{name:name,state:properties.state,idScope:properties.idScope,identityType:identity.type,linkedHubs:properties.iotHubs[].{name:name,authType:authenticationType}}"],
        )
        f_nsg = pool.submit(
            run_az_json,
            ["network", "nsg", "list", "-g", rg, "--query", "[0].{name:name,customInboundRules:securityRules[?direction=='Inbound' && access=='Allow'].{name:name,port:destinationPortRange}}"],
        )

    ok_acct, acct, err_acct = f_acct.result()
    ok_vm, vm, err_vm = f_vm.result()
    ok_arc, arc, err_arc = f_arc.result()
    ok_aio, aio, err_aio = f_aio.result()
    ok_st, st, err_st = f_st.result()
    ok_eh, eh, err_eh = f_eh.result()
    ok_hub, hub, err_hub = f_hub.result()
    ok_dps, dps, err_dps = f_dps.result()
    ok_nsg, nsg, err_nsg = f_nsg.result()

    vm = vm or {}
    arc = arc or {}
    aio = aio or {}
    st = st or {}
    eh = eh or {}
    hub = hub or {}
    dps = dps or {}
    nsg = nsg or {}

    # Query Media Connector template, device, and asset if AIO exists
    media_template: dict[str, Any] = {}
    adr_device: dict[str, Any] = {}
    adr_asset: dict[str, Any] = {}
    aio_name = aio.get("name") or state.get("AIO_INSTANCE_NAME", "")
    if aio_name:
        with ThreadPoolExecutor(max_workers=3) as pool:
            f_ct = pool.submit(
                run_az_json,
                ["iot", "ops", "connector", "template", "list", "-g", rg, "-i", aio_name, "--query", "[0].{name:name,state:provisioningState,type:connectorType,version:version,replicas:replicas}"],
            )
            f_dev = pool.submit(
                run_az_json,
                ["iot", "ops", "ns", "device", "query", "-g", rg, "-i", aio_name, "--query", "[0].{name:name,state:provisioningState}"],
            )
            f_asset = pool.submit(
                run_az_json,
                ["iot", "ops", "ns", "asset", "query", "-g", rg, "-i", aio_name, "--query", "[0].{name:name,state:provisioningState}"],
            )
            _, ct_data, _ = f_ct.result()
            _, dev_data, _ = f_dev.result()
            _, asset_data, _ = f_asset.result()
            media_template = ct_data or {}
            adr_device = dev_data or {}
            adr_asset = asset_data or {}

    vm_running = "running" in str(vm.get("powerState", "")).lower()
    no_public_ip = bool(vm.get("name")) and not bool(vm.get("publicIps"))
    no_inbound_ssh = len(nsg.get("customInboundRules") or []) == 0
    blob_private = st.get("allowBlobPublicAccess") is False
    arc_connected = str(arc.get("connectivityStatus", "")).lower() == "connected"
    aio_ok = str(aio.get("provisioningState", "")).lower() == "succeeded"
    media_ok = str(media_template.get("state", "")).lower() == "succeeded" and str(adr_asset.get("state", "")).lower() == "succeeded"
    dps_mi = str(dps.get("identityType", "")).lower() == "systemassigned"
    dps_ok = str(dps.get("state", "")).lower() == "active" and dps_mi
    hub_ok = str(hub.get("state", "")).lower() == "active"

    elapsed_ms = int((time.perf_counter() - t0) * 1000)

    return {
        "mode": "live",
        "timestampUtc": now,
        "pollDurationMs": elapsed_ms,
        "resourceGroup": rg,
        "location": state["LOCATION"],
        "subscriptionName": (acct or {}).get("name", "Active Azure Subscription") if ok_acct else "Azure CLI not authenticated",
        "authenticated": ok_acct,
        "errors": [e for e in [err_acct, err_vm, err_arc, err_aio, err_st, err_eh, err_hub, err_dps, err_nsg] if e],
        "security": {
            "noPublicVmIp": no_public_ip,
            "noInboundSshRdp": no_inbound_ssh,
            "anonymousBlobOff": blob_private,
            "dpsManagedIdentity": dps_mi,
            "iotHubDisableLocalAuth": bool(hub.get("disableLocalAuth")),
            "syntheticDataOnly": True,
        },
        "endpoints": {
            "iotHub": hub.get("hostName") or "",
            "storage": f"{st.get('name')}.blob.core.windows.net" if st.get("name") else "",
            "eventHubs": f"{eh.get('name')}.servicebus.windows.net" if eh.get("name") else "",
        },
        "nodes": {
            "synthetic-camera": {
                "status": "healthy" if (vm_running and media_ok) else ("degraded" if vm_running else "offline"),
                "badge": "STREAMING" if media_ok else "CHECK",
                "metrics": {
                    "Device": adr_device.get("name", "synthetic-rtsp-cam-01"),
                    "Model": adr_device.get("model", "MediaMTX-TestPattern"),
                    "Asset": adr_asset.get("name", "synthetic-cam-feed"),
                    "RTSP URL": "rtsp://synthetic-camera.synthetic-camera.svc.cluster.local:8554/cam1",
                    "Data Policy": "100% synthetic testsrc2 (zero PII)",
                },
            },
            "edge-gateway": {
                "status": "healthy" if (vm_running and arc_connected) else ("degraded" if vm_running else "offline"),
                "badge": "CONNECTED" if arc_connected else ("RUNNING" if vm_running else "OFFLINE"),
                "metrics": {
                    "VM Name": vm.get("name", "edgecam-gw-vm"),
                    "Size": vm.get("size", "Standard_D4s_v6"),
                    "Power State": vm.get("powerState", "Unknown"),
                    "Private IP": vm.get("privateIps", "—"),
                    "Public IP": vm.get("publicIps") or "None (NAT Gateway egress)",
                    "K3s Version": arc.get("kubernetesVersion", "—"),
                    "Arc Agent": arc.get("agentVersion", "—"),
                },
            },
            "aio-media": {
                "status": "healthy" if (aio_ok and media_ok) else ("degraded" if aio_ok else "offline"),
                "badge": "ACTIVE" if media_ok else (aio.get("provisioningState") or "PENDING"),
                "metrics": {
                    "AIO Instance": aio.get("name", "—"),
                    "AIO Version": aio.get("version", "—"),
                    "Connector": f"{media_template.get('name', 'media-connector')} ({media_template.get('type', 'Microsoft.Media')})",
                    "Connector Ver": media_template.get("version", "—"),
                    "Asset Status": adr_asset.get("state", "—"),
                    "MQTT Topic": "cameras/synthetic-cam-01/snapshots",
                },
            },
            "azure-cloud": {
                "status": "healthy" if (arc_connected and blob_private and eh.get("status") == "Active") else "degraded",
                "badge": "READY" if (arc_connected and blob_private) else "CHECK",
                "metrics": {
                    "Arc Cluster": arc.get("name", "—"),
                    "Arc Status": arc.get("connectivityStatus", "—"),
                    "Last Heartbeat": arc.get("lastConnectivityTime", "—"),
                    "Storage Account": st.get("name", "—"),
                    "Public Blob Access": "Disabled" if blob_private else str(st.get("allowBlobPublicAccess")),
                    "Event Hubs": f"{eh.get('name', '—')} ({eh.get('status', '—')})",
                },
            },
            "dps-fallback": {
                "status": "healthy" if dps_ok else "degraded",
                "badge": "RBAC MI" if dps_mi else (dps.get("state") or "CHECK"),
                "metrics": {
                    "DPS Name": dps.get("name", "—"),
                    "ID Scope": dps.get("idScope", "—"),
                    "State": dps.get("state", "—"),
                    "Identity": dps.get("identityType", "None"),
                    "Linked Hub Auth": ((dps.get("linkedHubs") or [{}])[0]).get("authType", "—"),
                },
            },
            "iot-hub": {
                "status": "healthy" if hub_ok else "degraded",
                "badge": "TCP 443" if hub_ok else "CHECK",
                "metrics": {
                    "IoT Hub": hub.get("name", "—"),
                    "Hostname": hub.get("hostName", "—"),
                    "SKU": hub.get("sku", "—"),
                    "State": hub.get("state", "—"),
                    "Disable Local Auth": str(hub.get("disableLocalAuth")),
                    "Sim Device": "sim-gw-01 (enabled)",
                },
            },
        },
        "links": {
            "cam-to-gw": "healthy" if (vm_running and media_ok) else "degraded",
            "gw-to-aio": "healthy" if (arc_connected and aio_ok) else "degraded",
            "aio-to-cloud": "healthy" if (arc_connected and aio_ok and blob_private) else "degraded",
            "gw-to-dps": "healthy" if dps_ok else "degraded",
            "dps-to-hub": "healthy" if (dps_ok and hub_ok) else "degraded",
        },
    }


def fetch_live_pod_logs() -> dict[str, Any]:
    state = load_state()
    rg = state["RESOURCE_GROUP"]
    vm_name = state.get("VM_NAME", "edgecam-gw-vm")
    script = (
        "export KUBECONFIG=/etc/rancher/k3s/k3s.yaml; "
        "echo '=== SYNTHETIC CAMERA POD ==='; "
        "kubectl -n synthetic-camera get pods -o wide; "
        "echo ''; echo '=== AIO MEDIA CONNECTOR PODS ==='; "
        "kubectl -n azure-iot-operations get pods | grep -E 'NAME|media|broker|akri' || true; "
        "echo ''; echo '=== LATEST MEDIA CONNECTOR LOGS ==='; "
        "MPOD=$(kubectl -n azure-iot-operations get pods --no-headers -o custom-columns=:metadata.name | grep -i media | head -n 1 || true); "
        "if [ -n \"$MPOD\" ]; then kubectl -n azure-iot-operations logs \"$MPOD\" --tail=18; else echo 'Media connector pod not found'; fi"
    )
    ok, data, err = run_az_json(
        ["vm", "run-command", "invoke", "-g", rg, "-n", vm_name, "--command-id", "RunShellScript", "--scripts", script],
        timeout=90,
    )
    msg = ""
    if ok and isinstance(data, dict):
        vals = data.get("value") or []
        if vals:
            msg = vals[0].get("message", "")
    return {
        "ok": ok,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "output": msg or err,
    }


def run_live_dps_test() -> dict[str, Any]:
    state = load_state()
    rg = state["RESOURCE_GROUP"]
    ok_dps, dps_list, err_dps = run_az_json(["iot", "dps", "list", "-g", rg])
    if not ok_dps or not dps_list:
        return {"ok": False, "timestampUtc": datetime.now(timezone.utc).isoformat(), "output": err_dps or "No DPS found in resource group."}
    dps_name = dps_list[0]["name"]
    id_scope = dps_list[0]["properties"]["idScope"]
    ok_eg, eg, err_eg = run_az_json(
        ["iot", "dps", "enrollment-group", "show", "-g", rg, "--dps-name", dps_name, "--enrollment-id", "edge-gateways-sim", "--show-keys"]
    )
    if not ok_eg or not eg:
        return {"ok": False, "timestampUtc": datetime.now(timezone.utc).isoformat(), "output": err_eg or "Enrollment group edge-gateways-sim not found."}
    key = eg["attestation"]["symmetricKey"]["primaryKey"]
    sim_script = REPO_ROOT / "scripts" / "azure" / "simulate-dps-gateway.py"
    proc = subprocess.run(
        ["python3", str(sim_script), "--id-scope", id_scope, "--registration-id", "sim-gw-01", "--group-key", key, "--messages", "2"],
        capture_output=True,
        text=True,
        timeout=45,
        check=False,
    )
    return {
        "ok": proc.returncode == 0,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "output": (proc.stdout + "\n" + proc.stderr).strip(),
    }


def probe_tls_endpoint(label: str, host: str, category: str) -> dict[str, Any]:
    t0 = time.perf_counter()
    try:
        ctx = ssl.create_default_context()
        with socket.create_connection((host, 443), timeout=4.5) as raw_sock:
            with ctx.wrap_socket(raw_sock, server_hostname=host) as tls_sock:
                cipher = tls_sock.cipher()
                version = tls_sock.version()
        ms = int((time.perf_counter() - t0) * 1000)
        return {
            "label": label,
            "host": host,
            "port": 443,
            "category": category,
            "ok": True,
            "latencyMs": ms,
            "tlsVersion": version or "TLS",
            "cipher": cipher[0] if cipher else "",
            "error": "",
        }
    except Exception as exc:
        ms = int((time.perf_counter() - t0) * 1000)
        return {
            "label": label,
            "host": host,
            "port": 443,
            "category": category,
            "ok": False,
            "latencyMs": ms,
            "tlsVersion": "",
            "cipher": "",
            "error": str(exc)[:140],
        }


def run_egress_probes() -> dict[str, Any]:
    if _CACHE["data"] is None:
        _CACHE["data"] = collect_live_status()
        _CACHE["ts"] = time.time()
    cached = _CACHE.get("data") or {}
    eps = cached.get("endpoints") or {}
    targets = [
        ("Azure Resource Manager", "management.azure.com", "Control Plane"),
        ("Microsoft Container Registry", "mcr.microsoft.com", "AIO Images"),
        ("Arc K8s Data Plane (East US 2)", "eastus2.dp.kubernetesconfiguration.azure.com", "Azure Arc"),
        ("DPS Global Endpoint", "global.azure-devices-provisioning.net", "DPS Fallback"),
    ]
    if eps.get("iotHub"):
        targets.append(("Sandbox IoT Hub", eps["iotHub"], "DPS Fallback"))
    if eps.get("storage"):
        targets.append(("Sandbox Blob Storage", eps["storage"], "Cloud Ingest"))
    if eps.get("eventHubs"):
        targets.append(("Sandbox Event Hubs", eps["eventHubs"], "Cloud Ingest"))

    with ThreadPoolExecutor(max_workers=len(targets)) as pool:
        results = list(pool.map(lambda t: probe_tls_endpoint(*t), targets))

    return {
        "ok": all(r["ok"] for r in results),
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "probes": results,
    }


_CACHE: dict[str, Any] = {"ts": 0.0, "data": None}


class DashboardHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return  # Keep terminal clean

    def _send_json(self, code: int, payload: dict[str, Any]) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            html_path = DASHBOARD_DIR / "index.html"
            raw = html_path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return

        if parsed.path == "/api/status":
            force = "force=1" in parsed.query
            if not force and _CACHE["data"] is not None and (time.time() - _CACHE["ts"] < 10):
                self._send_json(200, _CACHE["data"])
                return
            data = collect_live_status()
            _CACHE["ts"] = time.time()
            _CACHE["data"] = data
            self._send_json(200, data)
            return

        if parsed.path == "/api/logs":
            self._send_json(200, fetch_live_pod_logs())
            return

        if parsed.path == "/api/egress-check":
            self._send_json(200, run_egress_probes())
            return

        self._send_json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/test-dps":
            self._send_json(200, run_live_dps_test())
            return
        self._send_json(404, {"error": "Not found"})


def main() -> None:
    port = int(os.environ.get("PORT", "8787"))
    host = "127.0.0.1"
    server = ThreadingHTTPServer((host, port), DashboardHandler)
    print(f"Azure Edge Camera Onboarding Dashboard running at http://{host}:{port}")
    print(f"Target Resource Group: {load_state()['RESOURCE_GROUP']} (binds strictly to localhost)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down dashboard server.")


if __name__ == "__main__":
    main()
