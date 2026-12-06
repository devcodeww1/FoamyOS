#!/bin/bash
# FoamyOS QEMU Launch Script
# Boots the FoamyOS ISO in QEMU with KVM and legacy BIOS (ISOLinux) graphics

set -euo pipefail

ISO_FILE=""
PERSISTENCE_SIZE="4G"
ENABLE_KVM=true
ENABLE_UEFI=false
RAM="4G"
CPUS="2"
DISK_SIZE="20G"

# Find the latest ISO
LATEST_ISO=$(ls -t foamyos-*.iso live-image-*.iso 2>/dev/null | head -1)

usage() {
    cat << USAGE
Usage: $0 [OPTIONS]

Options:
    -i, --iso FILE        ISO file to boot (default: latest foamyos-*.iso)
    -p, --persistence     Enable persistence with a virtual disk
    -s, --persist-size    Persistence disk size (default: 4G)
    -r, --ram SIZE        RAM allocation (default: 4G)
    -c, --cpus N          CPU cores (default: 2)
    -d, --disk SIZE       Virtual disk size for install (default: 20G)
    --no-kvm              Disable KVM acceleration
    --no-uefi             Disable UEFI boot (use BIOS)
    -h, --help            Show this help

Examples:
    $0                          # Boot latest ISO with defaults
    $0 -p                       # Boot with persistence
    $0 -i foamyos-26.3.iso -p  # Boot specific ISO with persistence
USAGE
}

while [[ $# -gt 0 ]]; do
    case $1 in
        -i|--iso)
            ISO_FILE="$2"
            shift 2
            ;;
        -p|--persistence)
            PERSISTENCE=true
            shift
            ;;
        -s|--persist-size)
            PERSISTENCE_SIZE="$2"
            shift 2
            ;;
        -r|--ram)
            RAM="$2"
            shift 2
            ;;
        -c|--cpus)
            CPUS="$2"
            shift 2
            ;;
        -d|--disk)
            DISK_SIZE="$2"
            shift 2
            ;;
        --no-kvm)
            ENABLE_KVM=false
            shift
            ;;
        --no-uefi)
            ENABLE_UEFI=false
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "Unknown option: $1"
            usage
            exit 1
            ;;
    esac
done

# Use latest ISO if not specified
if [[ -z "$ISO_FILE" ]]; then
    if [[ -n "$LATEST_ISO" ]]; then
        ISO_FILE="$LATEST_ISO"
        echo "Using latest ISO: $ISO_FILE"
    else
        echo "No ISO file found. Please specify with -i or build first."
        exit 1
    fi
fi

if [[ ! -f "$ISO_FILE" ]]; then
    echo "ISO file not found: $ISO_FILE"
    exit 1
fi

# Build QEMU command
QEMU_CMD=(qemu-system-x86_64)

# Machine and acceleration
if [[ "$ENABLE_KVM" == true ]]; then
    QEMU_CMD+=(-enable-kvm -machine q35,accel=kvm)
else
    QEMU_CMD+=(-machine q35,accel=tcg)
fi

# CPU
QEMU_CMD+=(-cpu host -smp "$CPUS")

# Memory
QEMU_CMD+=(-m "$RAM")

# UEFI
if [[ "$ENABLE_UEFI" == true ]]; then
    QEMU_CMD+=(
        -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE.fd
        -drive if=pflash,format=raw,file=/tmp/OVMF_VARS.fd
    )
    # Copy OVMF vars for persistence
    cp /usr/share/OVMF/OVMF_VARS.fd /tmp/OVMF_VARS.fd
fi

# Graphics
QEMU_CMD+=(-vga virtio -display gtk,gl=on)

# Audio
QEMU_CMD+=(-audiodev pa,id=audio0 -device intel-hda -device hda-duplex,audiodev=audio0)

# Network
QEMU_CMD+=(-netdev user,id=net0,hostfwd=tcp::2222-:22 -device virtio-net-pci,netdev=net0)

# ISO
QEMU_CMD+=(-cdrom "$ISO_FILE")

# Persistence / Install disk
if [[ "${PERSISTENCE:-false}" == true ]]; then
    PERSIST_DISK="foamyos-persistence.img"
    if [[ ! -f "$PERSIST_DISK" ]]; then
        echo "Creating persistence disk: $PERSIST_DISK ($PERSISTENCE_SIZE)"
        qemu-img create -f qcow2 "$PERSIST_DISK" "$PERSISTENCE_SIZE"
    fi
    QEMU_CMD+=(-drive file="$PERSIST_DISK",format=qcow2,if=virtio)
elif [[ -f "foamyos-disk.qcow2" ]]; then
    QEMU_CMD+=(-drive file=foamyos-disk.qcow2,format=qcow2,if=virtio)
else
    # Create install disk if it doesn't exist
    if [[ ! -f "foamyos-disk.qcow2" ]]; then
        echo "Creating install disk: foamyos-disk.qcow2 ($DISK_SIZE)"
        qemu-img create -f qcow2 foamyos-disk.qcow2 "$DISK_SIZE"
    fi
    QEMU_CMD+=(-drive file=foamyos-disk.qcow2,format=qcow2,if=virtio)
fi

# USB support for persistence setup
QEMU_CMD+=(-device qemu-xhci -device usb-tablet)

echo "Starting QEMU with command:"
printf '%q ' "${QEMU_CMD[@]}"
echo

exec "${QEMU_CMD[@]}"