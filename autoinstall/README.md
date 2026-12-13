# Unattended Ubuntu 24.04 Autoinstall USB Guide

This folder contains the blueprint for building a **reusable, unattended Ubuntu Server 24.04 LTS (`amd64`) USB installer** for industrial x86 edge gateways (such as DIN-rail DIN/fanless gateways with outbound-only Wi-Fi).

## Core Security Principle: Separate Image from Site Secrets

Do **not** bake Wi-Fi passphrases, Azure service principal secrets, or per-device certificates into the golden USB image. Instead:

1. **Golden USB (`Ubuntu 24.04 + autoinstall.yaml`)**: Reusable across every gateway globally. Installs Ubuntu 24.04 LTS, applies Azure IoT Operations kernel `sysctl` limits, locks down UFW (`deny incoming`, `allow outgoing`), and installs the `edge-first-boot.service` systemd unit.
2. **Per-Site Profile (`site-config.env`)**: Placed on a small separate FAT32 USB labeled `SITECONFIG` (or dropped into `/etc/edge-onboarding/site-config.env` during 3rd-party staging). Never committed to Git.

## Quick Build Steps (Seed-Partition Method — No ISO Repacking Required)

1. Download the official **Ubuntu Server 24.04 LTS (`amd64`)** ISO from [ubuntu.com](https://ubuntu.com/download/server).
2. Flash the ISO to USB Drive #1 using [Rufus](https://rufus.ie/) (DD mode), Balena Etcher, or `dd`.
3. Format a second small USB drive (or a second FAT32 partition) with volume label **`CIDATA`** and copy:
   - `autoinstall.yaml` renamed to **`user-data`** (after replacing the SHA-512 password hash and SSH public key)
   - An empty file named **`meta-data`**
   - `first-boot-bootstrap.sh` and `../scripts/preflight/check-azure-egress.sh` if you want them copied during `late-commands`
4. Boot the target x86 gateway in UEFI mode with both drives attached and append `autoinstall` to the GRUB kernel line (or bake `autoinstall ds=nocloud` into `grub.cfg` when repacking with `xorriso` for hands-free factory kitting).

## Hardware Verification Checklist (Physical Gateway)

Before scaling a golden image to a 3rd-party staging partner, validate these five items on one physical unit:

- [ ] **Disk target**: Run `lsblk -o NAME,SIZE,MODEL,TRAN` to verify `storage.layout.match` targets the internal NVMe/SATA/CFast drive and never the installer USB.
- [ ] **RAM & CPU**: Confirm `nproc >= 4` and `free -h >= 16 GiB` for production Azure IoT Operations (use `ONBOARDING_MODE=dps` on 8 GB units).
- [ ] **Wi-Fi driver on Ubuntu 24.04**: Confirm `nmcli device status` lists the wireless NIC without out-of-tree drivers.
- [ ] **TPM 2.0 presence**: Confirm `/dev/tpmrm0` exists (`tpm2_getcap properties-fixed`) if using hardware attestation.
- [ ] **Cold power-cycle recovery**: Unplug power, reconnect, and verify Wi-Fi reconnects and Azure heartbeats resume automatically without interactive login.
