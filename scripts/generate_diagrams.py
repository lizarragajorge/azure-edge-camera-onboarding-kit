#!/usr/bin/env python3
"""Generate card-style Azure architecture SVG diagrams for the public onboarding kit."""

from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

OUT_DIR = Path(__file__).resolve().parent.parent / "docs" / "diagrams"
OUT_DIR.mkdir(parents=True, exist_ok=True)

FONT = "Segoe UI, -apple-system, BlinkMacSystemFont, Helvetica Neue, Arial, sans-serif"

DEFS = """<defs>
  <marker id="arr-blue" markerWidth="9" markerHeight="9" refX="7.5" refY="4.5" orient="auto">
    <path d="M0,1 L8,4.5 L0,8 Z" fill="#0078D4"/>
  </marker>
  <marker id="arr-slate" markerWidth="9" markerHeight="9" refX="7.5" refY="4.5" orient="auto">
    <path d="M0,1 L8,4.5 L0,8 Z" fill="#64748B"/>
  </marker>
  <marker id="arr-green" markerWidth="9" markerHeight="9" refX="7.5" refY="4.5" orient="auto">
    <path d="M0,1 L8,4.5 L0,8 Z" fill="#1E7E5A"/>
  </marker>
  <marker id="arr-amber" markerWidth="9" markerHeight="9" refX="7.5" refY="4.5" orient="auto">
    <path d="M0,1 L8,4.5 L0,8 Z" fill="#B45309"/>
  </marker>
</defs>"""


def icon_svg(name: str, x: float, y: float, scale: float = 0.95) -> str:
    icons = {
        "camera": """
            <rect x="3" y="8" width="18" height="14" rx="3" fill="#EFF7FF" stroke="#0078D4" stroke-width="2"/>
            <polygon points="21,12 29,8 29,22 21,18" fill="#0078D4" fill-opacity="0.18" stroke="#0078D4" stroke-width="2" stroke-linejoin="round"/>
            <circle cx="11.5" cy="15" r="3.2" fill="#0078D4"/>
        """,
        "gateway": """
            <rect x="3" y="7" width="26" height="18" rx="3" fill="#EFF7FF" stroke="#0078D4" stroke-width="2"/>
            <line x1="7" y1="13" x2="15" y2="13" stroke="#0078D4" stroke-width="2" stroke-linecap="round"/>
            <line x1="7" y1="18" x2="13" y2="18" stroke="#0078D4" stroke-width="2" stroke-linecap="round"/>
            <circle cx="22" cy="13" r="2" fill="#1E7E5A"/>
            <circle cx="22" cy="19" r="2" fill="#0078D4"/>
        """,
        "aio": """
            <polygon points="16,2 28,9 28,23 16,30 4,23 4,9" fill="#0078D4" fill-opacity="0.12" stroke="#0078D4" stroke-width="2"/>
            <circle cx="16" cy="16" r="4" fill="#0078D4"/>
            <path d="M16,6 V12 M16,20 V26 M7.5,11 L12.5,14 M19.5,18 L24.5,21 M24.5,11 L19.5,14 M12.5,18 L7.5,21" stroke="#0078D4" stroke-width="1.8" stroke-linecap="round"/>
        """,
        "cloud": """
            <path d="M9,24 H23 A5.5,5.5 0 0 0 24,13.1 A7,7 0 0 0 10.6,11.2 A5,5 0 0 0 9,24 Z" fill="#EFF7FF" stroke="#0078D4" stroke-width="2" stroke-linejoin="round"/>
        """,
        "arc": """
            <rect x="3" y="6" width="11" height="20" rx="2" fill="#0078D4"/>
            <rect x="18" y="6" width="11" height="20" rx="2" fill="#50E6FF"/>
            <path d="M10,16 H22" stroke="#FFFFFF" stroke-width="2.6" stroke-linecap="round"/>
            <circle cx="16" cy="16" r="3" fill="#005A9E"/>
        """,
        "dps": """
            <path d="M16,3 L27,8 V16 C27,22.5 22.3,27 16,29 C9.7,27 5,22.5 5,16 V8 Z" fill="#ECFDF5" stroke="#1E7E5A" stroke-width="2" stroke-linejoin="round"/>
            <path d="M11.5,16 L14.8,19.2 L21,12.8" fill="none" stroke="#1E7E5A" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
        """,
        "hub": """
            <rect x="4" y="6" width="24" height="20" rx="4" fill="#ECFDF5" stroke="#1E7E5A" stroke-width="2"/>
            <circle cx="10" cy="16" r="2.6" fill="#1E7E5A"/>
            <circle cx="22" cy="11.5" r="2.4" fill="#1E7E5A"/>
            <circle cx="22" cy="20.5" r="2.4" fill="#1E7E5A"/>
            <path d="M12.5,15 L19.6,12 M12.5,17 L19.6,20" stroke="#1E7E5A" stroke-width="1.8"/>
        """,
        "usb": """
            <rect x="9" y="10" width="14" height="17" rx="3" fill="#EFF7FF" stroke="#0078D4" stroke-width="2"/>
            <rect x="11.5" y="4" width="9" height="6" rx="1" fill="#FFFFFF" stroke="#0078D4" stroke-width="2"/>
            <line x1="14" y1="6.5" x2="14" y2="8" stroke="#0078D4" stroke-width="1.6"/>
            <line x1="18" y1="6.5" x2="18" y2="8" stroke="#0078D4" stroke-width="1.6"/>
            <circle cx="16" cy="18.5" r="2.5" fill="#0078D4"/>
        """,
        "code": """
            <rect x="3" y="5" width="26" height="22" rx="3" fill="#EFF7FF" stroke="#0078D4" stroke-width="2"/>
            <path d="M11,12 L7,16 L11,20 M21,12 L25,16 L21,20 M17.5,11 L14.5,21" fill="none" stroke="#0078D4" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
        """,
        "box": """
            <polygon points="16,3 28,9.5 16,16 4,9.5" fill="#EFF7FF" stroke="#0078D4" stroke-width="2" stroke-linejoin="round"/>
            <polygon points="4,9.5 16,16 16,28.5 4,22" fill="#FFFFFF" stroke="#0078D4" stroke-width="2" stroke-linejoin="round"/>
            <polygon points="28,9.5 16,16 16,28.5 28,22" fill="#0078D4" fill-opacity="0.12" stroke="#0078D4" stroke-width="2" stroke-linejoin="round"/>
        """,
        "wifi": """
            <path d="M5,13 A15,15 0 0 1 27,13" fill="none" stroke="#0078D4" stroke-width="2.2" stroke-linecap="round"/>
            <path d="M9,17.5 A10,10 0 0 1 23,17.5" fill="none" stroke="#0078D4" stroke-width="2.2" stroke-linecap="round"/>
            <path d="M13,22 A4.5,4.5 0 0 1 19,22" fill="none" stroke="#0078D4" stroke-width="2.2" stroke-linecap="round"/>
            <circle cx="16" cy="25.5" r="2" fill="#1E7E5A"/>
        """,
        "check": """
            <rect x="5" y="4" width="22" height="20" rx="3" fill="#EFF7FF" stroke="#0078D4" stroke-width="2"/>
            <path d="M9,10 H23 M9,14.5 H18" stroke="#0078D4" stroke-width="1.8" stroke-linecap="round"/>
            <circle cx="22" cy="22" r="5.5" fill="#1E7E5A"/>
            <path d="M19.5,22 L21.2,23.7 L24.8,20.1" fill="none" stroke="#FFFFFF" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
        """,
    }
    return f'<g transform="translate({x},{y}) scale({scale})">{icons[name]}</g>'


def header(eyebrow: str, badge: str, title: str, subtitle: str, width: int = 1600) -> str:
    badge_w = max(170, len(badge) * 8 + 36)
    badge_x = width - 56 - badge_w
    return "\n".join([
        f'<path d="M56,36 H92" stroke="#0078D4" stroke-width="4" stroke-linecap="round"/>',
        f'<text x="106" y="41" font-family="{FONT}" font-size="12.5" font-weight="700" letter-spacing="0.8" fill="#526775">{escape(eyebrow)}</text>',
        f'<rect x="{badge_x}" y="22" width="{badge_w}" height="30" rx="6" fill="#F1F5F9" stroke="#CBD5E1" stroke-width="1"/>',
        f'<text x="{badge_x + badge_w/2:.1f}" y="42" text-anchor="middle" font-family="{FONT}" font-size="12" font-weight="700" letter-spacing="0.5" fill="#475569">{escape(badge)}</text>',
        f'<text x="56" y="84" font-family="{FONT}" font-size="33" font-weight="700" fill="#243746">{escape(title)}</text>',
        f'<text x="56" y="114" font-family="{FONT}" font-size="17" font-weight="400" fill="#526775">{escape(subtitle)}</text>',
    ])


def pill(x: float, y: float, label: str, fill: str, stroke: str, text_color: str, width: float | None = None) -> str:
    w = width if width is not None else max(74, len(label) * 7.6 + 22)
    return (
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="24" rx="12" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="1"/>'
        f'<text x="{x + w/2:.1f}" y="{y + 16:.1f}" text-anchor="middle" '
        f'font-family="{FONT}" font-size="11" font-weight="700" letter-spacing="0.4" '
        f'fill="{text_color}">{escape(label)}</text>'
    )


def card(
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    icon: str,
    lines: list[tuple[str, str, str]],
    *,
    fill: str = "#FFFFFF",
    stroke: str = "#9DAFBE",
    stroke_width: float = 1.3,
    dashed: bool = False,
    badge: tuple[str, str, str, str] | None = None,
    footer_note: tuple[str, str] | None = None,
) -> str:
    dash_attr = ' stroke-dasharray="6,4"' if dashed else ""
    parts = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="{stroke_width}"{dash_attr}/>',
        icon_svg(icon, x + 15, y + 14, 0.90),
        f'<text x="{x + 51}" y="{y + 35}" font-family="{FONT}" font-size="16" font-weight="700" fill="#243746">{escape(title)}</text>',
    ]
    if badge:
        blabel, bfill, bstroke, bcolor = badge
        bw = max(62, len(blabel) * 6.9 + 18)
        parts.append(pill(x + w - 14 - bw, y + 17, blabel, bfill, bstroke, bcolor, bw))
    parts.append(f'<path d="M{x + 16},{y + 54} H{x + w - 16}" stroke="#D7E1E8" stroke-width="1"/>')
    cy = y + 78
    for text, weight, color in lines:
        parts.append(
            f'<text x="{x + 18}" y="{cy}" font-family="{FONT}" font-size="14" font-weight="{weight}" fill="{color}">{escape(text)}</text>'
        )
        cy += 23
    if footer_note:
        ftext, fcolor = footer_note
        parts.append(
            f'<text x="{x + 18}" y="{y + h - 18}" font-family="{FONT}" font-size="13" font-weight="700" fill="{fcolor}">{escape(ftext)}</text>'
        )
    return "\n".join(parts)


def arrow_h(x1: float, x2: float, y: float, color: str, marker: str, top_label: str = "", bot_label: str = "", dashed: bool = False) -> str:
    dash = ' stroke-dasharray="6,4"' if dashed else ""
    mx = (x1 + x2) / 2
    parts = [
        f'<line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="{color}" stroke-width="2"{dash} marker-end="url(#{marker})"/>'
    ]
    if top_label:
        parts.append(
            f'<text x="{mx:.1f}" y="{y - 10:.1f}" text-anchor="middle" font-family="{FONT}" font-size="11" font-weight="700" letter-spacing="0.4" fill="{color}">{escape(top_label)}</text>'
        )
    if bot_label:
        parts.append(
            f'<text x="{mx:.1f}" y="{y + 18:.1f}" text-anchor="middle" font-family="{FONT}" font-size="11" font-weight="500" fill="#526775">{escape(bot_label)}</text>'
        )
    return "\n".join(parts)


def footer(y: float, label: str, message: str, sub: str, width: int = 1600) -> str:
    return "\n".join([
        f'<path d="M56,{y - 26} H{width - 56}" stroke="#E2E8F0" stroke-width="1"/>',
        f'<text x="56" y="{y}" font-family="{FONT}" font-size="12.5" font-weight="700" letter-spacing="0.5" fill="#0078D4">{escape(label)}</text>',
        f'<text x="{56 + len(label)*8.2 + 16:.1f}" y="{y}" font-family="{FONT}" font-size="13.5" font-weight="500" fill="#243746">{escape(message)}</text>',
        f'<text x="56" y="{y + 24}" font-family="{FONT}" font-size="12" font-weight="400" fill="#64748B">{escape(sub)}</text>',
    ])


def wrap_svg(title: str, body: str, width: int = 1600, height: int = 1040) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">\n'
        f'<title>{escape(title)}</title>\n'
        f'<rect width="{width}" height="{height}" fill="#FFFFFF"/>\n'
        f'{DEFS}\n'
        f'{body}\n'
        f'</svg>\n'
    )


def build_diagram_1() -> None:
    parts = [
        header(
            "REFERENCE ARCHITECTURE · AZURE IOT OPERATIONS & EDGE MEDIA",
            "OUTBOUND TCP 443 ONLY",
            "Industrial Edge Gateway & IP Camera Onboarding",
            "Primary Azure IoT Operations path over outbound-only Wi-Fi, with a lightweight IoT Hub + DPS fallback for constrained hardware.",
        ),
        # Band 1: Primary Path
        f'<text x="56" y="162" font-family="{FONT}" font-size="13" font-weight="700" letter-spacing="0.7" fill="#0078D4">1 · PRIMARY ARCHITECTURE — AZURE ARC + AZURE IOT OPERATIONS (PRODUCTION TARGET)</text>',
        '<rect x="56" y="174" width="1488" height="350" rx="10" fill="#F8FBFF" stroke="#BBD7F4" stroke-width="1.4"/>',
        # Sub-zone labels inside Band 1
        f'<text x="80" y="200" font-family="{FONT}" font-size="11.5" font-weight="700" letter-spacing="0.6" fill="#526775">SITE LOCAL NETWORK (NO INBOUND INTERNET EXPOSURE)</text>',
        f'<text x="1192" y="200" font-family="{FONT}" font-size="11.5" font-weight="700" letter-spacing="0.6" fill="#0078D4">AZURE CLOUD REGION</text>',
        '<rect x="74" y="210" width="1042" height="296" rx="8" fill="#FFFFFF" fill-opacity="0.55" stroke="#CFE0EE" stroke-width="1.1" stroke-dasharray="5,4"/>',
        card(
            90, 226, 286, 264,
            "IP Camera (LAN)", "camera",
            [
                ("ONVIF / RTSP IP Camera", "600", "#243746"),
                ("H.264 / H.265 / AV1 streams", "400", "#526775"),
                ("PoE on isolated camera LAN", "400", "#526775"),
                ("No public IP or internet route", "400", "#526775"),
                ("Authenticated RTSP pull only", "400", "#526775"),
            ],
            badge=("LOCAL", "#F1F5F9", "#CBD5E1", "#475569"),
            footer_note=("rtsp://<cam-ip>:554/...", "#526775"),
        ),
        arrow_h(376, 444, 358, "#0078D4", "arr-blue", "RTSP :554", "Local LAN"),
        card(
            446, 226, 300, 264,
            "Edge Gateway", "gateway",
            [
                ("Ubuntu Server 24.04 LTS", "600", "#243746"),
                ("x86 DIN-rail (4+ vCPU, 16 GB)", "400", "#526775"),
                ("Single-node K3s (>= 1.33.6)", "400", "#526775"),
                ("Outbound Wi-Fi (WPA2/WPA3)", "400", "#526775"),
                ("Arc-enabled Kubernetes agent", "400", "#526775"),
            ],
            badge=("PRIMARY", "#EFF7FF", "#0078D4", "#0078D4"),
            footer_note=("Unattended Autoinstall USB", "#0078D4"),
        ),
        arrow_h(746, 796, 358, "#0078D4", "arr-blue", "PODS", "K3s"),
        card(
            798, 226, 304, 264,
            "IoT Operations", "aio",
            [
                ("Media Connector (Akri)", "600", "#243746"),
                ("snapshot-to-mqtt (JPEG)", "400", "#526775"),
                ("clip-to-fs & stream-to-rtsp", "400", "#526775"),
                ("Local MQTT broker + buffer", "400", "#526775"),
                ("Data flows (offline resilient)", "400", "#526775"),
            ],
            fill="#EFF7FF", stroke="#0078D4", stroke_width=1.6,
            badge=("EDGE", "#FFFFFF", "#0078D4", "#0078D4"),
            footer_note=("Essentials ~$70/mo · Std ~$175/mo", "#0078D4"),
        ),
        arrow_h(1116, 1188, 358, "#0078D4", "arr-blue", "TLS 443", "Outbound"),
        card(
            1190, 226, 330, 264,
            "Azure Cloud", "cloud",
            [
                ("Azure Arc & Device Registry", "600", "#243746"),
                ("Event Hubs / Event Grid ingest", "400", "#526775"),
                ("Blob Storage (Managed Identity)", "400", "#526775"),
                ("Key Vault Secret Store sync", "400", "#526775"),
                ("Optional: Fabric / ADX downstream", "400", "#526775"),
            ],
            fill="#FFFFFF", stroke="#0078D4", stroke_width=1.4,
            badge=("CLOUD", "#EFF7FF", "#0078D4", "#0078D4"),
            footer_note=("Zero inbound firewall rules", "#1E7E5A"),
        ),
        # Band 2: Fallback Path
        f'<text x="56" y="574" font-family="{FONT}" font-size="13" font-weight="700" letter-spacing="0.7" fill="#1E7E5A">2 · LIGHTWEIGHT FALLBACK — IOT HUB + DPS (8 GB RAM HARDWARE OR ARC POLICY HOLD)</text>',
        '<rect x="56" y="586" width="1488" height="330" rx="10" fill="#F4FAF6" stroke="#A7D8BE" stroke-width="1.4" stroke-dasharray="6,4"/>',
        card(
            80, 616, 316, 270,
            "Constrained Node", "gateway",
            [
                ("Ubuntu 24.04 + TPM 2.0", "600", "#243746"),
                ("Runs on 8 GB RAM / 2-4 cores", "400", "#526775"),
                ("No Kubernetes control plane", "400", "#526775"),
                ("Lightweight Python/container agent", "400", "#526775"),
                ("Optional Arc-enabled Server ($0)", "400", "#526775"),
            ],
            stroke="#86BFA3",
            badge=("8 GB OK", "#ECFDF5", "#86BFA3", "#1E7E5A"),
            footer_note=("Same Autoinstall USB image", "#1E7E5A"),
        ),
        arrow_h(396, 464, 751, "#1E7E5A", "arr-green", "WSS :443", "TPM / X.509"),
        card(
            466, 616, 304, 270,
            "IoT Hub DPS", "dps",
            [
                ("Zero-touch enrollment", "600", "#243746"),
                ("Hardware TPM 2.0 EK attestation", "400", "#526775"),
                ("Or X.509 cert group enrollment", "400", "#526775"),
                ("Assigns target IoT Hub dynamically", "400", "#526775"),
                ("Survives reboot w/ same identity", "400", "#526775"),
            ],
            stroke="#86BFA3",
            badge=("AUTO", "#ECFDF5", "#86BFA3", "#1E7E5A"),
            footer_note=("$0.10 / 1,000 operations", "#1E7E5A"),
        ),
        arrow_h(770, 838, 751, "#1E7E5A", "arr-green", "MQTT/WSS", "TCP 443"),
        card(
            840, 616, 304, 270,
            "Azure IoT Hub", "hub",
            [
                ("Gateway identity & heartbeat", "600", "#243746"),
                ("Device Twins & C2D (S1 tier)", "400", "#526775"),
                ("Telemetry routing to Event Hubs", "400", "#526775"),
                ("Direct file-upload SAS to Blob", "400", "#526775"),
                ("Outbound TCP 443 only", "400", "#526775"),
            ],
            stroke="#86BFA3",
            badge=("FALLBACK", "#ECFDF5", "#86BFA3", "#1E7E5A"),
            footer_note=("F1 Free · B1 $10/mo · S1 $25/mo", "#1E7E5A"),
        ),
        arrow_h(1144, 1212, 751, "#64748B", "arr-slate", "RTSP", "Custom", dashed=True),
        card(
            1214, 616, 306, 270,
            "Camera Bridge", "camera",
            [
                ("Pulls RTSP on local LAN", "600", "#243746"),
                ("FFmpeg snapshot / clip capture", "400", "#526775"),
                ("Uploads media via Blob / SAS", "400", "#526775"),
                ("Publishes metadata to IoT Hub", "400", "#526775"),
                ("No AIO Media Connector UI", "400", "#B45309"),
            ],
            stroke="#9DAFBE",
            dashed=True,
            badge=("CUSTOM", "#FFFBEB", "#FCD34D", "#B45309"),
            footer_note=("Upgrade to AIO when 16 GB + Arc ready", "#526775"),
        ),
        footer(
            980,
            "KEY DISTINCTION",
            "Azure IoT Operations requires >= 4 vCPU and 16 GB RAM for production and provides managed Media Connector + Arc governance; DPS fallback runs on 8 GB hardware over TCP 443.",
            "Reference design · All cloud connections are outbound HTTPS/WebSockets (TCP 443) · Keep camera traffic strictly on the local site LAN.",
        ),
    ]
    (OUT_DIR / "01-edge-camera-architecture.svg").write_text(
        wrap_svg("Industrial Edge Gateway & IP Camera Architecture", "\n".join(parts), 1600, 1040)
    )


def build_diagram_2() -> None:
    parts = [
        header(
            "OPERATING MODEL · GLOBAL EDGE ROLLOUT",
            "3RD-PARTY KITTING FLOW",
            "Zero-Touch Provisioning & Global Staging Workflow",
            "How central IT automates the golden image so a 3rd-party partner kits and ships gateways globally without IT touching hardware on campus.",
        ),
        # Band 1: 4-Stage Lifecycle
        f'<text x="56" y="162" font-family="{FONT}" font-size="13" font-weight="700" letter-spacing="0.7" fill="#526775">1 · END-TO-END GLOBAL PROVISIONING WORKFLOW (IT AUTOMATION -> 3RD-PARTY STAGING -> FIELD)</text>',
        card(
            56, 178, 342, 276,
            "1 · IT Automates", "code",
            [
                ("Central IT / Platform Team", "600", "#243746"),
                ("Maintains Ubuntu 24.04 ISO", "400", "#526775"),
                ("Versioned autoinstall.yaml", "400", "#526775"),
                ("First-boot onboarding service", "400", "#526775"),
                ("GitOps / IaC workload manifests", "400", "#526775"),
                ("Zero static secrets in image", "600", "#1E7E5A"),
            ],
            badge=("BLUEPRINT", "#EFF7FF", "#0078D4", "#0078D4"),
            footer_note=("Output: Reusable Golden USB", "#0078D4"),
        ),
        arrow_h(398, 434, 316, "#0078D4", "arr-blue"),
        card(
            436, 178, 342, 276,
            "2 · Partner Kits", "box",
            [
                ("3rd-Party Staging Partner", "600", "#243746"),
                ("Receives gateway + IP camera", "400", "#526775"),
                ("Boots unattended Autoinstall USB", "400", "#526775"),
                ("Captures serial / TPM EK / cert", "400", "#526775"),
                ("Runs hardware + LAN check", "400", "#526775"),
                ("Packs & ships kit to site", "400", "#526775"),
            ],
            badge=("STAGING", "#F1F5F9", "#CBD5E1", "#475569"),
            footer_note=("No Azure portal access needed", "#526775"),
        ),
        arrow_h(778, 814, 316, "#0078D4", "arr-blue"),
        card(
            816, 178, 342, 276,
            "3 · IT Approves", "arc",
            [
                ("Remote IT Approval Gate", "600", "#243746"),
                ("Registers device identity in Azure", "400", "#526775"),
                ("Issues scoped credential / token", "400", "#526775"),
                ("Assigns site Wi-Fi & camera cfg", "400", "#526775"),
                ("Verifies Arc / Hub online state", "400", "#526775"),
                ("Marks kit Ready to Ship", "600", "#0078D4"),
            ],
            fill="#EFF7FF", stroke="#0078D4", stroke_width=1.5,
            badge=("GATE", "#FFFFFF", "#0078D4", "#0078D4"),
            footer_note=("100% remote · scales globally", "#0078D4"),
        ),
        arrow_h(1158, 1194, 316, "#1E7E5A", "arr-green"),
        card(
            1196, 178, 348, 276,
            "4 · Site Deploys", "wifi",
            [
                ("Local Site Technician", "600", "#243746"),
                ("Mounts DIN-rail gateway + camera", "400", "#526775"),
                ("Connects PoE LAN + power", "400", "#526775"),
                ("Gateway joins outbound Wi-Fi", "400", "#526775"),
                ("Auto-connects to Azure (TCP 443)", "400", "#526775"),
                ("Survives power loss & reboot", "600", "#1E7E5A"),
            ],
            fill="#F4FAF6", stroke="#1E7E5A", stroke_width=1.5,
            badge=("ZERO-TOUCH", "#FFFFFF", "#1E7E5A", "#1E7E5A"),
            footer_note=("Camera configured remotely via Arc", "#1E7E5A"),
        ),
        # Band 2: Provisioning Option Comparison
        f'<text x="56" y="510" font-family="{FONT}" font-size="13" font-weight="700" letter-spacing="0.7" fill="#0078D4">2 · PROVISIONING MECHANISM COMPARISON (SELECT BASED ON HARDWARE &amp; SCALE)</text>',
        '<rect x="56" y="522" width="1488" height="394" rx="10" fill="#F8FBFF" stroke="#BBD7F4" stroke-width="1.4"/>',
        card(
            80, 548, 464, 342,
            "Ubuntu 24.04 Autoinstall USB", "usb",
            [
                ("Best for: Immediate pilot on Moxa / generic x86", "600", "#0078D4"),
                ("• Stock Ubuntu Server 24.04 ISO + autoinstall.yaml", "400", "#526775"),
                ("• Works offline during install; connects on first boot", "400", "#526775"),
                ("• Site Wi-Fi & enrollment keys injected outside image", "400", "#526775"),
                ("• Supports both K3s+Arc+AIO and DPS fallback modes", "400", "#526775"),
                ("• Hardware check: verify Wi-Fi driver & 16 GB RAM", "400", "#B45309"),
                ("• Same USB reuses cleanly across multiple devices", "400", "#526775"),
            ],
            fill="#EFF7FF", stroke="#0078D4", stroke_width=1.6,
            badge=("RECOMMENDED PILOT", "#FFFFFF", "#0078D4", "#0078D4"),
            footer_note=("Included in this repository (autoinstall/)", "#0078D4"),
        ),
        card(
            568, 548, 464, 342,
            "Azure Local SFF + FDO", "arc",
            [
                ("Best for: Standardized fleet on validated OEM hardware", "600", "#243746"),
                ("• Azure-managed Linux OS + signed kernel updates", "400", "#526775"),
                ("• FDO ownership vouchers (.pem) written per serial", "400", "#526775"),
                ("• One USB works for many boxes (no reflash per unit)", "400", "#526775"),
                ("• OEM FDO (e.g. OnLogic) removes USB imaging step", "400", "#526775"),
                ("• Constraint: Preview · only 7 validated OEM devices", "400", "#B45309"),
                ("• Constraint: Wired Ethernet required at install time", "400", "#B45309"),
            ],
            badge=("PREVIEW · FLEET", "#FFFBEB", "#FCD34D", "#B45309"),
            footer_note=("Revisit when standardizing on validated OEM hardware", "#526775"),
        ),
        card(
            1056, 548, 464, 342,
            "IoT Hub DPS + TPM 2.0", "dps",
            [
                ("Best for: Pure TPM attestation or 8 GB RAM boxes", "600", "#1E7E5A"),
                ("• Uses hardware TPM 2.0 endorsement key (EK)", "400", "#526775"),
                ("• Manufacturer/partner only exports TPM EK + reg ID", "400", "#526775"),
                ("• Zero-touch enrollment over outbound TCP 443 WSS", "400", "#526775"),
                ("• Minimal OS footprint — no Kubernetes required", "400", "#526775"),
                ("• Add Arc-enabled Server ($0) for host inventory/SSH", "400", "#526775"),
                ("• Trade-off: No built-in AIO Media Connector UI", "400", "#B45309"),
            ],
            stroke="#86BFA3",
            badge=("TPM FALLBACK", "#ECFDF5", "#86BFA3", "#1E7E5A"),
            footer_note=("Included in this repository (scripts/azure/)", "#1E7E5A"),
        ),
        footer(
            980,
            "KEY DISTINCTION",
            "Keep per-device credentials and Wi-Fi passphrases out of the golden USB image; supply a site profile at staging or first boot so one image scales safely.",
            "Provisioning blueprint · Supports unattended UEFI installation, outbound-only connectivity, and deterministic identity recovery across reboots.",
        ),
    ]
    (OUT_DIR / "02-zero-touch-provisioning-workflow.svg").write_text(
        wrap_svg("Global 3rd-Party Kitting & Zero-Touch Provisioning", "\n".join(parts), 1600, 1040)
    )


def build_diagram_3() -> None:
    parts = [
        header(
            "WORKSHOP & LAB SIMULATION · SYNTHETIC DATA ONLY",
            "PRE-BAKED SANDBOX",
            "Pre-Baked Azure Lab vs. On-Site Hardware Validation",
            "Rehearse 85% of the cloud onboarding and camera pipeline in a synthetic sandbox before validating physical hardware and site Wi-Fi.",
        ),
        # Band 1: Pre-Baked Synthetic Sandbox
        f'<text x="56" y="162" font-family="{FONT}" font-size="13" font-weight="700" letter-spacing="0.7" fill="#0078D4">1 · PRE-BAKED AZURE SANDBOX (REHEARSE BEFORE SESSION · SYNTHETIC DATA ONLY)</text>',
        '<rect x="56" y="174" width="1488" height="332" rx="10" fill="#F8FBFF" stroke="#BBD7F4" stroke-width="1.4"/>',
        f'<text x="80" y="200" font-family="{FONT}" font-size="11.5" font-weight="700" letter-spacing="0.6" fill="#0078D4">ISOLATED PRIVATE VNET · NAT GATEWAY EGRESS · NO PUBLIC VM IP · NO OPEN SSH</text>',
        card(
            80, 214, 326, 268,
            "Synthetic Camera", "camera",
            [
                ("MediaMTX + FFmpeg Pod", "600", "#243746"),
                ("Loops synthetic H.264 test pattern", "400", "#526775"),
                ("Exposes rtsp://mediamtx:8554/cam1", "400", "#526775"),
                ("Runs inside cluster (ClusterIP)", "400", "#526775"),
                ("Zero real facility / PII footage", "600", "#1E7E5A"),
            ],
            badge=("SYNTHETIC", "#ECFDF5", "#86BFA3", "#1E7E5A"),
            footer_note=("scripts/synthetic-camera/", "#526775"),
        ),
        arrow_h(406, 464, 348, "#0078D4", "arr-blue", "RTSP", "Cluster"),
        card(
            466, 214, 346, 268,
            "Simulated Edge VM", "gateway",
            [
                ("Ubuntu 24.04 (Standard_D4s_v5)", "600", "#243746"),
                ("4 vCPU · 16 GB RAM · 64 GB disk", "400", "#526775"),
                ("Outbound-only via NAT Gateway", "400", "#526775"),
                ("K3s + Arc K8s + Azure IoT Ops", "400", "#526775"),
                ("AIO Media Connector configured", "400", "#526775"),
            ],
            fill="#EFF7FF", stroke="#0078D4", stroke_width=1.6,
            badge=("LIVE DEMO", "#FFFFFF", "#0078D4", "#0078D4"),
            footer_note=("Access via Bastion / Run Command / Arc", "#0078D4"),
        ),
        arrow_h(812, 870, 348, "#0078D4", "arr-blue", "TLS 443", "Outbound"),
        card(
            872, 214, 300, 268,
            "Cloud Targets", "cloud",
            [
                ("Azure Arc + Device Registry", "600", "#243746"),
                ("Event Hubs (telemetry stream)", "400", "#526775"),
                ("Blob Storage (snapshots/clips)", "400", "#526775"),
                ("Anonymous Blob access: OFF", "600", "#1E7E5A"),
                ("Managed Identity auth only", "400", "#526775"),
            ],
            stroke="#0078D4",
            badge=("AIO PATH", "#EFF7FF", "#0078D4", "#0078D4"),
            footer_note=("scripts/azure/deploy-sandbox.sh", "#0078D4"),
        ),
        arrow_h(1172, 1222, 348, "#1E7E5A", "arr-green", "ALT", "Fallback", dashed=True),
        card(
            1224, 214, 296, 268,
            "DPS Sandbox", "dps",
            [
                ("IoT Hub (S1/F1) + DPS", "600", "#243746"),
                ("Proves MQTT over WSS :443", "400", "#526775"),
                ("Simulated enrollment + heartbeat", "400", "#526775"),
                ("Demonstrates TPM/X.509 flow", "400", "#526775"),
                ("Clean teardown script included", "400", "#526775"),
            ],
            stroke="#86BFA3",
            badge=("FALLBACK", "#ECFDF5", "#86BFA3", "#1E7E5A"),
            footer_note=("scripts/azure/deploy-dps-fallback.sh", "#1E7E5A"),
        ),
        # Band 2: On-Site Hardware Validation
        f'<text x="56" y="560" font-family="{FONT}" font-size="13" font-weight="700" letter-spacing="0.7" fill="#1E7E5A">2 · ON-SITE HARDWARE &amp; NETWORK VALIDATION (WHAT ONLY PHYSICAL HARDWARE CAN PROVE)</text>',
        '<rect x="56" y="572" width="1488" height="332" rx="10" fill="#F4FAF6" stroke="#A7D8BE" stroke-width="1.4"/>',
        card(
            80, 600, 336, 276,
            "1 · USB & Hardware", "usb",
            [
                ("Target: Physical x86 Gateway", "600", "#243746"),
                ("UEFI boot from Autoinstall USB", "400", "#526775"),
                ("Verify right disk (CFast/NVMe)", "400", "#526775"),
                ("Confirm CPU cores & RAM size", "400", "#526775"),
                ("Test Wi-Fi chipset on 24.04", "400", "#526775"),
                ("Cold power-cycle auto-reconnect", "600", "#1E7E5A"),
            ],
            stroke="#86BFA3",
            badge=("DAY 1", "#ECFDF5", "#86BFA3", "#1E7E5A"),
            footer_note=("autoinstall/autoinstall.yaml", "#1E7E5A"),
        ),
        arrow_h(416, 454, 738, "#1E7E5A", "arr-green"),
        card(
            456, 600, 336, 276,
            "2 · Site Wi-Fi Egress", "wifi",
            [
                ("Zero-Credential Preflight", "600", "#243746"),
                ("DNS resolution on site Wi-Fi", "400", "#526775"),
                ("TLS 443 to Arc & MCR endpoints", "400", "#526775"),
                ("WebSockets to *.servicebus", "400", "#526775"),
                ("TLS 443 to DPS & IoT Hub", "400", "#526775"),
                ("Detects proxy / TLS inspection", "600", "#B45309"),
            ],
            stroke="#86BFA3",
            badge=("DAY 1", "#ECFDF5", "#86BFA3", "#1E7E5A"),
            footer_note=("scripts/preflight/check-azure-egress.sh", "#1E7E5A"),
        ),
        arrow_h(792, 830, 738, "#1E7E5A", "arr-green"),
        card(
            832, 600, 336, 276,
            "3 · Local IP Camera", "camera",
            [
                ("Physical Camera on Site LAN", "600", "#243746"),
                ("Verify PoE power & IP reachability", "400", "#526775"),
                ("Validate RTSP credentials/profile", "400", "#526775"),
                ("Probe H.264/H.265/AV1 codec", "400", "#526775"),
                ("Capture 1 local JPEG + 5s clip", "400", "#526775"),
                ("Stays 100% local during testing", "600", "#1E7E5A"),
            ],
            stroke="#86BFA3",
            badge=("DAY 1-2", "#ECFDF5", "#86BFA3", "#1E7E5A"),
            footer_note=("scripts/preflight/test-rtsp-camera.sh", "#1E7E5A"),
        ),
        arrow_h(1168, 1206, 738, "#0078D4", "arr-blue"),
        card(
            1208, 600, 312, 276,
            "4 · Target Replay", "check",
            [
                ("Replayable IaC / CLI Bundle", "600", "#243746"),
                ("Run in customer-owned tenant", "400", "#526775"),
                ("Zero hardcoded tenant/sub IDs", "400", "#526775"),
                ("Onboard gateway when policy clears", "400", "#526775"),
                ("Wire Media Connector to camera", "400", "#526775"),
                ("Clean handoff & documentation", "600", "#0078D4"),
            ],
            fill="#EFF7FF", stroke="#0078D4", stroke_width=1.5,
            badge=("HANDOFF", "#FFFFFF", "#0078D4", "#0078D4"),
            footer_note=("Parameterized for any Azure sub", "#0078D4"),
        ),
        footer(
            976,
            "KEY DISTINCTION",
            "Keep synthetic cloud demos strictly isolated from real site footage and corporate tenants; carry over only clean scripts and verified USB artifacts.",
            "Lab & workshop pattern · All sandbox workloads use synthetic streams, Managed Identity, and outbound-only NAT with no public SSH or anonymous Blob access.",
        ),
    ]
    (OUT_DIR / "03-prebaked-sandbox-simulation.svg").write_text(
        wrap_svg("Pre-Baked Azure Sandbox vs. On-Site Hardware Validation", "\n".join(parts), 1600, 1040)
    )


if __name__ == "__main__":
    build_diagram_1()
    build_diagram_2()
    build_diagram_3()
    print(f"Generated 3 SVG diagrams in {OUT_DIR}")
