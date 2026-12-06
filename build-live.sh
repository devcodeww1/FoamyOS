#!/bin/bash
# FoamyOS Build Script using live-build
# Simpler and more reliable than custom debootstrap approach

set -euo pipefail

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log() { echo -e "${BLUE}[$(date '+%H:%M:%S')]${NC} $1"; }
success() { echo -e "${GREEN}✓${NC} $1"; }
warn() { echo -e "${YELLOW}⚠${NC} $1"; }
error() { echo -e "${RED}✗${NC} $1"; exit 1; }

check_root() {
    if [[ $EUID -ne 0 ]]; then
        error "This script must be run as root (use sudo)"
    fi
}

check_dependencies() {
    log "Checking live-build dependencies..."
    local deps=("live-build" "debootstrap" "squashfs-tools" "xorriso" "isolinux" "syslinux-common" "grub-pc-bin" "grub-efi-amd64-bin" "mtools" "dosfstools" "qemu-system-x86" "qemu-utils" "ovmf" "git" "rsync" "wget" "curl")
    
    for dep in "${deps[@]}"; do
        if ! dpkg -l | grep -q "^ii  $dep "; then
            warn "Installing missing dependency: $dep"
            apt-get update && apt-get install -y "$dep"
        fi
    done
    success "All dependencies satisfied"
}

clean_build() {
    log "Cleaning previous build..."
    lb clean --purge 2>/dev/null || true
    rm -f *.iso *.img *.log
    success "Clean complete"
}

build_iso() {
    log "Configuring live-build..."
    lb config
    
    log "Building ISO (this may take 10-30 minutes)..."
    lb build
    
    # Find the built ISO
    ISO_FILE=$(ls -t *.iso 2>/dev/null | head -1)
    if [[ -n "$ISO_FILE" ]]; then
        success "Build complete! ISO: $ISO_FILE"
        echo "$ISO_FILE"
    else
        error "ISO not found after build"
    fi
}

test_qemu() {
    local iso_file="$1"
    log "Testing in QEMU..."
    
    # Create test disk
    qemu-img create -f qcow2 test-disk.qcow2 10G 2>/dev/null || true
    
    qemu-system-x86_64 \
        -enable-kvm \
        -machine q35,accel=kvm \
        -cpu host -smp 2 \
        -m 4G \
        -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE.fd \
        -drive if=pflash,format=raw,file=/tmp/OVMF_VARS.fd \
        -vga virtio -display gtk,gl=on \
        -cdrom "$iso_file" \
        -drive file=test-disk.qcow2,format=qcow2,if=virtio \
        -netdev user,id=net0 -device virtio-net-pci,netdev=net0 \
        -device qemu-xhci -device usb-tablet
}

main() {
    log "Starting FoamyOS build with live-build..."
    
    check_root
    check_dependencies
    
    case "${1:-build}" in
        clean)
            clean_build
            ;;
        build)
            clean_build
            build_iso
            ;;
        test)
            ISO_FILE=$(ls -t *.iso 2>/dev/null | head -1)
            if [[ -z "$ISO_FILE" ]]; then
                error "No ISO found. Run 'build' first."
            fi
            test_qemu "$ISO_FILE"
            ;;
        *)
            echo "Usage: $0 [clean|build|test]"
            exit 1
            ;;
    esac
}

main "$@"