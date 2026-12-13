#!/usr/bin/env bash
# Local LAN RTSP IP Camera verification script.
# Probes an IP camera's RTSP stream, inspects video/audio codecs, and captures
# one local JPEG snapshot + a short 5-second MP4 clip without uploading anything to the cloud.
#
# Usage:
#   ./test-rtsp-camera.sh "rtsp://user:pass@192.168.1.50:554/axis-media/media.amp" [output_dir]

set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <rtsp_url> [output_dir]" >&2
  echo "Example: $0 'rtsp://viewer:secret@192.168.10.20:554/axis-media/media.amp' ./captures" >&2
  exit 1
fi

RTSP_URL="$1"
OUT_DIR="${2:-./captures}"
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"

for bin in ffprobe ffmpeg; do
  if ! command -v "${bin}" >/dev/null 2>&1; then
    echo "ERROR: '${bin}' is required. Install with: sudo apt-get update && sudo apt-get install -y ffmpeg" >&2
    exit 1
  fi
done

mkdir -p "${OUT_DIR}"

# Mask password in console output
SAFE_URL="$(echo "${RTSP_URL}" | sed -E 's#(rtsp://[^:/]+):[^@]+@#\1:****@#')"

echo "========================================================================"
echo " Local IP Camera RTSP Preflight (100% Local — No Cloud Upload)"
echo " Target: ${SAFE_URL}"
echo " Output: ${OUT_DIR}"
echo "========================================================================"

echo "[1/3] Probing RTSP stream metadata (TCP transport)..."
ffprobe -v error -rtsp_transport tcp \
  -show_entries stream=index,codec_type,codec_name,width,height,r_frame_rate,bit_rate \
  -of default=noprint_wrappers=1 "${RTSP_URL}"

SNAP_PATH="${OUT_DIR}/snapshot-${TIMESTAMP}.jpg"
CLIP_PATH="${OUT_DIR}/clip-5s-${TIMESTAMP}.mp4"

echo ""
echo "[2/3] Capturing single JPEG snapshot -> ${SNAP_PATH}"
ffmpeg -hide_banner -loglevel error -y \
  -rtsp_transport tcp -i "${RTSP_URL}" \
  -frames:v 1 -q:v 2 "${SNAP_PATH}"
ls -lh "${SNAP_PATH}"

echo ""
echo "[3/3] Capturing 5-second stream-copied clip -> ${CLIP_PATH}"
ffmpeg -hide_banner -loglevel error -y \
  -rtsp_transport tcp -i "${RTSP_URL}" \
  -t 5 -c copy -movflags +faststart "${CLIP_PATH}"
ls -lh "${CLIP_PATH}"

echo ""
echo "SUCCESS: Camera RTSP stream is reachable and readable from this gateway."
echo "Next step: Configure the same RTSP endpoint inside Azure IoT Operations Media Connector."
