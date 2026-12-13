#!/usr/bin/env python3
"""Zero-dependency Python simulator for Azure IoT Hub DPS enrollment + IoT Hub heartbeat over outbound TCP 443 (HTTPS).

Proves that an edge gateway behind an outbound-only TCP 443 Wi-Fi network can:
  1. Derive its per-device key from a DPS enrollment group (or use an individual device key).
  2. Self-enroll with global.azure-devices-provisioning.net over HTTPS (TCP 443).
  3. Receive its assigned IoT Hub hostname dynamically.
  4. Publish synthetic gateway heartbeat telemetry to IoT Hub over HTTPS (TCP 443).

For production fleets, replace symmetric-key attestation with hardware TPM 2.0 EK or X.509 certificates.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone


def derive_device_key(group_key_b64: str, registration_id: str) -> str:
    secret = base64.b64decode(group_key_b64)
    digest = hmac.new(secret, registration_id.encode("utf-8"), hashlib.sha256).digest()
    return base64.b64encode(digest).decode("utf-8")


def build_sas_token(resource_uri: str, key_b64: str, policy_name: str | None = None, ttl_sec: int = 3600) -> str:
    expiry = int(time.time()) + ttl_sec
    encoded_uri = urllib.parse.quote(resource_uri, safe="")
    to_sign = f"{encoded_uri}\n{expiry}".encode("utf-8")
    sig = base64.b64encode(hmac.new(base64.b64decode(key_b64), to_sign, hashlib.sha256).digest())
    encoded_sig = urllib.parse.quote(sig, safe="")
    token = f"SharedAccessSignature sr={encoded_uri}&sig={encoded_sig}&se={expiry}"
    if policy_name:
        token += f"&skn={policy_name}"
    return token


def http_json(method: str, url: str, headers: dict[str, str], body: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} for {method} {url}: {err_body}") from exc


def dps_register(id_scope: str, registration_id: str, device_key: str) -> tuple[str, str]:
    dps_host = "global.azure-devices-provisioning.net"
    api_ver = "2021-06-01"
    resource_uri = f"{id_scope}/registrations/{registration_id}"
    sas = build_sas_token(resource_uri, device_key, policy_name="registration")
    headers = {
        "Authorization": sas,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    put_url = f"https://{dps_host}/{id_scope}/registrations/{registration_id}/register?api-version={api_ver}"
    status, resp = http_json("PUT", put_url, headers, {"registrationId": registration_id})
    op_id = resp.get("operationId")
    if not op_id:
        raise RuntimeError(f"DPS register returned unexpected payload (HTTP {status}): {resp}")

    poll_url = f"https://{dps_host}/{id_scope}/registrations/{registration_id}/operations/{op_id}?api-version={api_ver}"
    for attempt in range(1, 20):
        time.sleep(2)
        _, poll = http_json("GET", poll_url, headers)
        state = poll.get("status", "unknown")
        print(f"  [DPS] Poll {attempt}: status={state}")
        if state == "assigned":
            reg_state = poll["registrationState"]
            return reg_state["assignedHub"], reg_state["deviceId"]
        if state == "failed":
            raise RuntimeError(f"DPS registration failed: {poll}")

    raise TimeoutError("Timed out waiting for DPS assignment.")


def send_telemetry(hub_host: str, device_id: str, device_key: str, count: int) -> None:
    resource_uri = f"{hub_host}/devices/{device_id}"
    sas = build_sas_token(resource_uri, device_key)
    url = f"https://{hub_host}/devices/{device_id}/messages/events?api-version=2021-04-12"
    headers = {
        "Authorization": sas,
        "Content-Type": "application/json",
    }
    for i in range(1, count + 1):
        payload = {
            "gatewayId": device_id,
            "mode": "dps-fallback-tcp443",
            "synthetic": True,
            "sequence": i,
            "uptimeSec": 120 + i * 5,
            "cameraLocalLanReachable": True,
            "timestampUtc": datetime.now(timezone.utc).isoformat(),
        }
        status, _ = http_json("POST", url, headers, payload)
        print(f"  [IoT Hub] Sent synthetic heartbeat #{i} over TCP 443 -> HTTP {status}")
        if i < count:
            time.sleep(1)


def main() -> None:
    parser = argparse.ArgumentParser(description="Simulate DPS enrollment and IoT Hub heartbeat over TCP 443.")
    parser.add_argument("--id-scope", required=True, help="DPS ID Scope (e.g. 0ne00XXXXXX)")
    parser.add_argument("--registration-id", required=True, help="Device registration ID")
    parser.add_argument("--group-key", help="Enrollment group primary/secondary symmetric key")
    parser.add_argument("--device-key", help="Individual device symmetric key (if not using group key)")
    parser.add_argument("--messages", type=int, default=3, help="Number of synthetic heartbeat messages to send")
    args = parser.parse_args()

    if args.device_key:
        device_key = args.device_key
    elif args.group_key:
        device_key = derive_device_key(args.group_key, args.registration_id)
    else:
        raise SystemExit("ERROR: Provide either --group-key or --device-key.")

    print(f"Enrolling '{args.registration_id}' with DPS scope '{args.id_scope}' over outbound HTTPS (TCP 443)...")
    assigned_hub, device_id = dps_register(args.id_scope, args.registration_id, device_key)
    print(f"Assigned to IoT Hub: {assigned_hub} (deviceId: {device_id})")

    send_telemetry(assigned_hub, device_id, device_key, args.messages)
    print("DPS fallback verification succeeded.")


if __name__ == "__main__":
    main()
