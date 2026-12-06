#!/bin/bash
# FoamyOS Build Script
# Builds a custom Ubuntu 24.04 LTS based ISO with GNOME, Catppuccin Mocha theme, Fish+Starship, and persistence

set -euo pipefail

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
UBUNTU_VERSION="24.04"
UBUNTU_CODENAME="noble"
BASE_ISO_URL="https://releases.ubuntu.com/24.04/ubuntu-24.04.1-desktop-amd64.iso"
BASE_ISO_NAME="ubuntu-24.04.1-desktop-amd64.iso"
WORK_DIR="/home/micro-mic/Desktop/projects/[it_is_here]/code editor/foamyos/build"
ISO_OUTPUT_DIR="/home/micro-mic/Desktop/projects/[it_is_here]/code editor/foamyos/iso"
SCRIPTS_DIR="/home/micro-mic/Desktop/projects/[it_is_here]/code editor/foamyos/scripts"
CONFIG_DIR="/home/micro-mic/Desktop/projects/[it_is_here]/code editor/foamyos/config"
PLYMOUTH_DIR="/home/micro-mic/Desktop/projects/[it_is_here]/code editor/foamyos/plymouth"
SKEL_DIR="/home/micro-mic/Desktop/projects/[it_is_here]/code editor/foamyos/skel"

# Build directories
CHROOT_DIR="${WORK_DIR}/chroot"
ISO_EXTRACT_DIR="${WORK_DIR}/iso-extract"
ISO_BUILD_DIR="${WORK_DIR}/iso-build"

log() {
    echo -e "${BLUE}[$(date '+%H:%M:%S')]${NC} $1"
}

success() {
    echo -e "${GREEN}✓${NC} $1"
}

warn() {
    echo -e "${YELLOW}⚠${NC} $1"
}

error() {
    echo -e "${RED}✗${NC} $1"
    exit 1
}

check_root() {
    if [[ $EUID -ne 0 ]]; then
        error "This script must be run as root (use sudo)"
    fi
}

check_dependencies() {
    log "Checking build dependencies..."
    local deps=(
        "debootstrap" "squashfs-tools" "xorriso" "isolinux" "syslinux-common"
        "grub-pc-bin" "grub-efi-amd64-bin" "mtools" "dosfstools" "wget" "curl"
        "qemu-system-x86" "qemu-utils" "ovmf" "git" "rsync"
    )
    
    for dep in "${deps[@]}"; do
        if ! dpkg -l | grep -q "^ii  $dep "; then
            warn "Installing missing dependency: $dep"
            apt-get update && apt-get install -y "$dep"
        fi
    done
    success "All dependencies satisfied"
}

download_base_iso() {
    log "Downloading Ubuntu 24.04 base ISO..."
    mkdir -p "${ISO_OUTPUT_DIR}"
    
    if [[ ! -f "${ISO_OUTPUT_DIR}/${BASE_ISO_NAME}" ]]; then
        wget -c "${BASE_ISO_URL}" -O "${ISO_OUTPUT_DIR}/${BASE_ISO_NAME}"
        success "Base ISO downloaded"
    else
        log "Base ISO already exists, skipping download"
    fi
}

extract_iso() {
    log "Extracting base ISO..."
    rm -rf "${ISO_EXTRACT_DIR}" "${ISO_BUILD_DIR}"
    mkdir -p "${ISO_EXTRACT_DIR}" "${ISO_BUILD_DIR}"
    
    # Mount and extract
    mount -o loop "${ISO_OUTPUT_DIR}/${BASE_ISO_NAME}" /mnt
    rsync -a /mnt/ "${ISO_EXTRACT_DIR}/"
    umount /mnt
    
    # Extract squashfs
    mkdir -p "${CHROOT_DIR}"
    unsquashfs -f -d "${CHROOT_DIR}" "${ISO_EXTRACT_DIR}/casper/filesystem.squashfs"
    success "ISO extracted and squashfs unpacked"
}

prepare_chroot() {
    log "Preparing chroot environment..."
    
    # Mount necessary filesystems
    mount --bind /dev "${CHROOT_DIR}/dev"
    mount --bind /dev/pts "${CHROOT_DIR}/dev/pts"
    mount --bind /proc "${CHROOT_DIR}/proc"
    mount --bind /sys "${CHROOT_DIR}/sys"
    mount --bind /run "${CHROOT_DIR}/run"
    
    # Copy DNS resolution
    cp /etc/resolv.conf "${CHROOT_DIR}/etc/resolv.conf"
    
    success "Chroot environment prepared"
}

cleanup_chroot() {
    log "Cleaning up chroot mounts..."
    umount -lf "${CHROOT_DIR}/dev/pts" 2>/dev/null || true
    umount -lf "${CHROOT_DIR}/dev" 2>/dev/null || true
    umount -lf "${CHROOT_DIR}/proc" 2>/dev/null || true
    umount -lf "${CHROOT_DIR}/sys" 2>/dev/null || true
    umount -lf "${CHROOT_DIR}/run" 2>/dev/null || true
    success "Chroot cleaned up"
}

run_in_chroot() {
    chroot "${CHROOT_DIR}" /bin/bash -c "$1"
}

configure_apt() {
    log "Configuring APT sources..."
    run_in_chroot "cat > /etc/apt/sources.list << 'EOF'
deb http://archive.ubuntu.com/ubuntu/ noble main restricted universe multiverse
deb http://archive.ubuntu.com/ubuntu/ noble-updates main restricted universe multiverse
deb http://archive.ubuntu.com/ubuntu/ noble-backports main restricted universe multiverse
deb http://security.ubuntu.com/ubuntu/ noble-security main restricted universe multiverse
EOF"
    
    run_in_chroot "apt-get update"
    success "APT configured"
}

install_core_packages() {
    log "Installing core packages..."
    run_in_chroot "DEBIAN_FRONTEND=noninteractive apt-get install -y \
        ubuntu-desktop-minimal \
        gdm3 \
        gnome-shell \
        gnome-terminal \
        gnome-control-center \
        gnome-tweaks \
        gnome-shell-extensions \
        chrome-gnome-shell \
        network-manager \
        network-manager-gnome \
        firefox \
        flatpak \
        gnome-software-plugin-flatpak \
        plymouth \
        plymouth-theme-ubuntu-logo \
        casper \
        lupin-casper \
        discover \
        snapd \
        curl \
        wget \
        git \
        fish \
        starship \
        fastfetch \
        htop \
        btop \
        neovim \
        unzip \
        p7zip-full \
        gvfs-backends \
        gvfs-fuse \
        udisks2 \
        policykit-1-gnome \
        gnome-keyring \
        seahorse \
        fonts-noto-color-emoji \
        fonts-jetbrains-mono \
        adwaita-icon-theme \
        yaru-theme-gtk \
        yaru-theme-icon \
        yaru-theme-sound"
    success "Core packages installed"
}

configure_gdm_autologin() {
    log "Configuring GDM auto-login for user 'foamy'..."
    
    # Create foamy user
    run_in_chroot "useradd -m -s /usr/bin/fish -G sudo,adm,dialout,cdrom,floppy,audio,dip,video,plugdev,netdev foamy"
    run_in_chroot "echo 'foamy:foamy' | chpasswd"
    run_in_chroot "echo 'root:foamy' | chpasswd"
    
    # Configure GDM auto-login
    run_in_chroot "mkdir -p /etc/gdm3"
    run_in_chroot "cat > /etc/gdm3/custom.conf << 'EOF'
[daemon]
AutomaticLoginEnable=true
AutomaticLogin=foamy
WaylandEnable=true

[security]

[xdmcp]

[chooser]

[debug]
EOF"
    
    # Ensure graphical target
    run_in_chroot "systemctl set-default graphical.target"
    run_in_chroot "systemctl enable gdm3"
    run_in_chroot "systemctl disable getty@tty1.service 2>/dev/null || true"
    
    success "GDM auto-login configured"
}

configure_fish_starship() {
    log "Configuring Fish shell and Starship prompt..."
    
    # System-wide fish config
    run_in_chroot "mkdir -p /etc/fish/conf.d"
    run_in_chroot "cat > /etc/fish/conf.d/foamy.fish << 'EOF'
# FoamyOS Fish Configuration
set -gx STARSHIP_CONFIG /etc/starship.toml
set -gx FASTFETCH_CONFIG /etc/fastfetch/config.jsonc

# Aliases
alias ls='lsd --group-dirs=first'
alias ll='ls -l'
alias la='ls -la'
alias cat='batcat'
alias grep='rg'
alias find='fd'
alias top='btop'
alias vim='nvim'

# Starship prompt
starship init fish | source

# Fastfetch on login (only in interactive shells)
if status is-interactive
    fastfetch --config /etc/fastfetch/config.jsonc
end
EOF"
    
    # Starship configuration
    run_in_chroot "cat > /etc/starship.toml << 'EOF'
# FoamyOS Starship Configuration - Catppuccin Mocha
format = """
$username\
$hostname\
$directory\
$git_branch\
$git_status\
$cmd_duration\
$line_break\
$character"""

[username]
style_user = "bold #cdd6f4"
style_root = "bold #f38ba8"
format = "[$user]($style) "
show_always = true

[hostname]
ssh_only = false
format = "[$hostname]($style) "
style = "bold #89b4fa"
disabled = false

[directory]
style = "bold #cba6f7"
format = "[$path]($style) "
truncation_length = 3
truncation_symbol = "…/"

[git_branch]
symbol = " "
format = "[$symbol$branch]($style) "
style = "bold #f9e2af"

[git_status]
format = '([$all_status$ahead_behind]($style) )'
style = "#fab387"
conflicted = "⚔"
ahead = "⇡"
behind = "⇣"
diverged = "⇕"
untracked = "?"
stashed = "$"
modified = "!"
deleted = "✘"
renamed = "»"
typechanged = ""

[cmd_duration]
format = "[$duration]($style) "
style = "#a6e3a1"
min_time = 2000
show_notifications = true

[line_break]
disabled = false

[character]
success_symbol = "[❯](bold #a6e3a1)"
error_symbol = "[❯](bold #f38ba8)"
vicmd_symbol = "[❮](bold #f9e2af)"

[palette]
catppuccin_rosewater = "#f5e0dc"
catppuccin_flamingo = "#f2cdcd"
catppuccin_pink = "#f5c2e7"
catppuccin_mauve = "#cba6f7"
catppuccin_red = "#f38ba8"
catppuccin_maroon = "#eba0ac"
catppuccin_peach = "#fab387"
catppuccin_yellow = "#f9e2af"
catppuccin_green = "#a6e3a1"
catppuccin_teal = "#94e2d5"
catppuccin_sky = "#89dceb"
catppuccin_sapphire = "#74c7ec"
catppuccin_blue = "#89b4fa"
catppuccin_lavender = "#b4befe"
catppuccin_text = "#cdd6f4"
catppuccin_subtext1 = "#bac2de"
catppuccin_subtext0 = "#a6adc8"
catppuccin_overlay2 = "#9399b2"
catppuccin_overlay1 = "#7f849c"
catppuccin_overlay0 = "#6c7086"
catppuccin_surface2 = "#585b70"
catppuccin_surface1 = "#45475a"
catppuccin_surface0 = "#313244"
catppuccin_base = "#1e1e2e"
catppuccin_mantle = "#181825"
catppuccin_crust = "#11111b"
EOF"
    
    # Fastfetch configuration
    run_in_chroot "mkdir -p /etc/fastfetch"
    run_in_chroot "cat > /etc/fastfetch/config.jsonc << 'EOF'
{
    "$schema": "https://github.com/fastfetch-cli/fastfetch/raw/dev/doc/json_schema.json",
    "logo": {
        "source": "foamyos",
        "color": ["blue", "magenta", "cyan"],
        "padding": {
            "top": 1,
            "left": 2
        }
    },
    "display": {
        "separator": "  ",
        "color": "blue"
    },
    "modules": [
        "title",
        "separator",
        "os",
        "host",
        "kernel",
        "uptime",
        "packages",
        "shell",
        "display",
        "de",
        "wm",
        "theme",
        "icons",
        "font",
        "cpu",
        "gpu",
        "memory",
        "disk",
        "network",
        "battery",
        "locale",
        "break",
        "colors"
    ],
    "title": {
        "format": "FoamyOS {#1} ({#2})",
        "color": "blue"
    },
    "os": {
        "format": "OS: {name} {version} ({codename})",
        "color": "green"
    },
    "kernel": {
        "format": "Kernel: {version} ({arch})",
        "color": "yellow"
    },
    "uptime": {
        "format": "Uptime: {days}d {hours}h {minutes}m",
        "color": "magenta"
    },
    "packages": {
        "format": "Packages: {count} ({managers})",
        "color": "cyan"
    },
    "shell": {
        "format": "Shell: {name} {version}",
        "color": "blue"
    },
    "cpu": {
        "format": "CPU: {name} ({cores} cores) @ {freq} GHz",
        "color": "red"
    },
    "memory": {
        "format": "RAM: {used} / {total} ({percent_used}%)",
        "color": "green"
    },
    "disk": {
        "format": "Disk: {used} / {total} ({percent_used}%)",
        "color": "yellow"
    },
    "colors": {
        "format": "{color1}{color2}{color3}{color4}{color5}{color6}{color7}{color8}",
        "color1": "███",
        "color2": "███",
        "color3": "███",
        "color4": "███",
        "color5": "███",
        "color6": "███",
        "color7": "███",
        "color8": "███"
    }
}
EOF"
    
    # Copy to skel for new users
    mkdir -p "${SKEL_DIR}/.config/fish"
    cp /home/micro-mic/Desktop/projects/\[it_is_here\]/code\ editor/foamyos/config/fish-config.fish "${SKEL_DIR}/.config/fish/config.fish" 2>/dev/null || true
    cp /home/micro-mic/Desktop/projects/\[it_is_here\]/code\ editor/foamyos/config/starship.toml "${SKEL_DIR}/.config/starship.toml" 2>/dev/null || true
    mkdir -p "${SKEL_DIR}/.config/fastfetch"
    cp /home/micro-mic/Desktop/projects/\[it_is_here\]/code\ editor/foamyos/config/fastfetch.jsonc "${SKEL_DIR}/.config/fastfetch/config.jsonc" 2>/dev/null || true
    
    # Also set up for the live user
    run_in_chroot "mkdir -p /home/foamy/.config/fish"
    run_in_chroot "cp /etc/fish/conf.d/foamy.fish /home/foamy/.config/fish/config.fish"
    run_in_chroot "cp /etc/starship.toml /home/foamy/.config/starship.toml"
    run_in_chroot "mkdir -p /home/foamy/.config/fastfetch"
    run_in_chroot "cp /etc/fastfetch/config.jsonc /home/foamy/.config/fastfetch/config.jsonc"
    run_in_chroot "chown -R foamy:foamy /home/foamy/.config"
    
    success "Fish and Starship configured"
}

install_catppuccin_theme() {
    log "Installing Catppuccin Mocha theme..."
    
    # Install GTK theme
    run_in_chroot "cd /tmp && git clone https://github.com/catppuccin/gtk.git --depth=1"
    run_in_chroot "cd /tmp/gtk && ./install.sh --theme mocha --color blue --size standard --libadwaita --tweaks black rimless float"
    
    # Install icon theme
    run_in_chroot "cd /tmp && git clone https://github.com/catppuccin/icons.git --depth=1"
    run_in_chroot "cd /tmp/icons && ./install.sh --theme mocha"
    
    # Install GNOME Shell theme
    run_in_chroot "cd /tmp && git clone https://github.com/catppuccin/gnome-shell.git --depth=1"
    run_in_chroot "cd /tmp/gnome-shell && ./install.sh --theme mocha"
    
    # Set as default
    run_in_chroot "gsettings set org.gnome.desktop.interface gtk-theme 'catppuccin-mocha-blue-standard+default'"
    run_in_chroot "gsettings set org.gnome.desktop.interface icon-theme 'catppuccin-mocha-blue'"
    run_in_chroot "gsettings set org.gnome.desktop.interface cursor-theme 'catppuccin-mocha-blue'"
    run_in_chroot "gsettings set org.gnome.shell.extensions.user-theme name 'catppuccin-mocha-blue-standard+default'"
    
    # Configure for live user
    run_in_chroot "sudo -u foamy dbus-launch gsettings set org.gnome.desktop.interface gtk-theme 'catppuccin-mocha-blue-standard+default'"
    run_in_chroot "sudo -u foamy dbus-launch gsettings set org.gnome.desktop.interface icon-theme 'catppuccin-mocha-blue'"
    run_in_chroot "sudo -u foamy dbus-launch gsettings set org.gnome.desktop.interface cursor-theme 'catppuccin-mocha-blue'"
    run_in_chroot "sudo -u foamy dbus-launch gsettings set org.gnome.shell.extensions.user-theme name 'catppuccin-mocha-blue-standard+default'"
    
    success "Catppuccin Mocha theme installed"
}

configure_plymouth() {
    log "Configuring custom Plymouth theme..."
    
    # Create custom Plymouth theme directory
    run_in_chroot "mkdir -p /usr/share/plymouth/themes/foamyos"
    
    # Copy our custom theme files
    cp -r "${PLYMOUTH_DIR}"/* "${CHROOT_DIR}/usr/share/plymouth/themes/foamyos/"
    
    # Set as default theme
    run_in_chroot "plymouth-set-default-theme -R foamyos"
    run_in_chroot "update-initramfs -u"
    
    # Configure GRUB for quiet splash
    run_in_chroot "sed -i 's/GRUB_CMDLINE_LINUX_DEFAULT=\"quiet splash\"/GRUB_CMDLINE_LINUX_DEFAULT=\"quiet splash vt.handoff=7\"/' /etc/default/grub"
    run_in_chroot "update-grub"
    
    success "Plymouth theme configured"
}

configure_persistence() {
    log "Configuring live persistence..."
    
    # Create persistence configuration
    run_in_chroot "mkdir -p /etc/casper"
    run_in_chroot "cat > /etc/casper.conf << 'EOF'
# FoamyOS Persistence Configuration
PERSISTENT_PATH="/"
PERSISTENT_LABEL="FOAMY-PERSIST"
PERSISTENT_SIZE="4G"
EOF"
    
    # Create persistence setup script
    run_in_chroot "cat > /usr/local/bin/setup-persistence << 'EOF'
#!/bin/bash
# FoamyOS Persistence Setup Script
# Run this from the live system to set up persistence on a USB drive

set -e

PERSIST_LABEL="FOAMY-PERSIST"
PERSIST_SIZE="4G"

echo "Setting up FoamyOS persistence..."

# Find the USB device (not the live ISO)
USB_DEVICE=$(lsblk -o NAME,TYPE,SIZE,MOUNTPOINT,LABEL | grep -E "disk|part" | grep -v "iso9660" | head -1 | awk '{print $1}')

if [[ -z "$USB_DEVICE" ]]; then
    echo "No suitable USB device found for persistence"
    exit 1
fi

echo "Found USB device: /dev/$USB_DEVICE"

# Create persistence partition
echo "Creating persistence partition..."
parted -s "/dev/$USB_DEVICE" mkpart primary ext4 100% -1
PART_NUM=$(lsblk -o NAME /dev/$USB_DEVICE | tail -1 | sed 's/[^0-9]*//g')
PERSIST_PART="/dev/${USB_DEVICE}${PART_NUM}"

# Format with ext4 and label
mkfs.ext4 -L "$PERSIST_LABEL" "$PERSIST_PART"

# Mount and create persistence structure
mkdir -p /mnt/persist
mount "$PERSIST_PART" /mnt/persist

# Create upper and work directories for overlayfs
mkdir -p /mnt/persist/upper
mkdir -p /mnt/persist/work

# Create casper-rw compatibility symlink
ln -sf /mnt/persist /mnt/persist/casper-rw

umount /mnt/persist
rmdir /mnt/persist

echo "Persistence partition created: $PERSIST_PART"
echo "Label: $PERSIST_LABEL"
echo "Reboot to use persistence"
EOF"
    
    run_in_chroot "chmod +x /usr/local/bin/setup-persistence"
    
    # Add persistence hook to casper
    run_in_chroot "mkdir -p /etc/initramfs-tools/scripts/casper-bottom"
    run_in_chroot "cat > /etc/initramfs-tools/scripts/casper-bottom/99foamyos-persistence << 'EOF'
#!/bin/sh
# FoamyOS Persistence Mount Script

PREREQ=""
prereqs() {
    echo "$PREREQ"
}

case $1 in
prereqs)
    prereqs
    exit 0
    ;;
esac

. /scripts/casper-functions

# Mount persistence if label exists
if [ -n "${PERSISTENT_LABEL}" ]; then
    log_begin_msg "Mounting FoamyOS persistence (${PERSISTENT_LABEL})"
    
    # Find persistence partition
    PERSIST_DEV=$(blkid -L "${PERSISTENT_LABEL}" 2>/dev/null || true)
    
    if [ -n "${PERSIST_DEV}" ]; then
        mkdir -p /persist
        mount -t ext4 "${PERSIST_DEV}" /persist
        
        # Set up overlay for root
        if [ -d /persist/upper ] && [ -d /persist/work ]; then
            mount -t overlay overlay -o lowerdir=/,upperdir=/persist/upper,workdir=/persist/work /root
            log_end_msg 0
        else
            log_end_msg 1
        fi
    else
        log_end_msg 1
    fi
fi
EOF"
    
    run_in_chroot "chmod +x /etc/initramfs-tools/scripts/casper-bottom/99foamyos-persistence"
    run_in_chroot "update-initramfs -u"
    
    success "Persistence configured"
}

install_additional_packages() {
    log "Installing additional packages..."
    
    # Add Flatpak remote
    run_in_chroot "flatpak remote-add --if-not-exists flathub https://flathub.org/repo/flathub.flatpakrepo"
    
    # Install Brave browser
    run_in_chroot "curl -fsSLo /usr/share/keyrings/brave-browser-archive-keyring.gpg https://brave-browser-apt-release.s3.brave.com/brave-browser-archive-keyring.gpg"
    run_in_chroot "echo 'deb [signed-by=/usr/share/keyrings/brave-browser-archive-keyring.gpg] https://brave-browser-apt-release.s3.brave.com/ stable main' > /etc/apt/sources.list.d/brave-browser-release.list"
    run_in_chroot "apt-get update && apt-get install -y brave-browser"
    
    # Install media codecs
    run_in_chroot "DEBIAN_FRONTEND=noninteractive apt-get install -y \
        ubuntu-restricted-extras \
        gstreamer1.0-plugins-bad \
        gstreamer1.0-plugins-ugly \
        gstreamer1.0-libav \
        libdvd-pkg \
        ffmpeg"
    
    # Configure libdvd-pkg
    run_in_chroot "dpkg-reconfigure -f noninteractive libdvd-pkg"
    
    # Install useful GNOME extensions
    run_in_chroot "apt-get install -y \
        gnome-shell-extension-appindicator \
        gnome-shell-extension-dash-to-panel \
        gnome-shell-extension-gsconnect \
        gnome-shell-extension-caffeine \
        gnome-shell-extension-system-monitor"
    
    # Clean up
    run_in_chroot "apt-get autoremove -y && apt-get clean"
    run_in_chroot "rm -rf /var/lib/apt/lists/* /tmp/* /var/tmp/*"
    
    success "Additional packages installed"
}

configure_skel() {
    log "Configuring /etc/skel for new users..."
    
    # Copy all skel files
    cp -r "${SKEL_DIR}"/* "${CHROOT_DIR}/etc/skel/" 2>/dev/null || true
    
    # Create default directories
    run_in_chroot "mkdir -p /etc/skel/{Desktop,Documents,Downloads,Music,Pictures,Videos,.config,.local/share}"
    
    # Create welcome file
    run_in_chroot "cat > /etc/skel/README-FOAMYOS.txt << 'EOF'
Welcome to FoamyOS! 🐧

This is a custom Ubuntu-based Linux distribution featuring:
- GNOME Shell with Catppuccin Mocha theme
- Fish shell with Starship prompt
- Fastfetch system info
- Live persistence support
- Pre-installed: Brave, Firefox, Flatpak, media codecs

Default user: foamy
Default password: foamy

To set up persistence on USB:
  sudo setup-persistence

Enjoy your foamy experience!
EOF"
    
    success "Skeleton configured"
}

build_squashfs() {
    log "Building new squashfs filesystem..."
    
    # Clean up chroot before building
    run_in_chroot "apt-get clean"
    run_in_chroot "rm -rf /tmp/* /var/tmp/* /var/lib/apt/lists/*"
    run_in_chroot "rm -f /etc/resolv.conf"
    run_in_chroot "rm -f /root/.bash_history"
    run_in_chroot "rm -f /home/foamy/.bash_history"
    
    # Unmount chroot filesystems
    cleanup_chroot
    
    # Build squashfs
    mksquashfs "${CHROOT_DIR}" "${ISO_BUILD_DIR}/casper/filesystem.squashfs" \
        -comp xz -Xdict-size 100% -b 1M -noappend -processors $(nproc)
    
    success "Squashfs built"
}

build_iso() {
    log "Building final ISO..."
    
    # Copy extracted ISO to build directory
    rsync -a "${ISO_EXTRACT_DIR}/" "${ISO_BUILD_DIR}/"
    
    # Replace squashfs
    cp "${ISO_BUILD_DIR}/casper/filesystem.squashfs" "${ISO_BUILD_DIR}/casper/filesystem.squashfs.bak" 2>/dev/null || true
    cp "${WORK_DIR}/casper/filesystem.squashfs" "${ISO_BUILD_DIR}/casper/filesystem.squashfs"
    
    # Update filesystem.size
    du -sx --block-size=1 "${CHROOT_DIR}" | cut -f1 > "${ISO_BUILD_DIR}/casper/filesystem.size"
    
    # Update md5sums
    cd "${ISO_BUILD_DIR}"
    find . -type f -print0 | xargs -0 md5sum | grep -v isolinux/boot.cat | grep -v md5sum.txt > md5sum.txt
    
    # Build ISO with xorriso
    OUTPUT_ISO="${ISO_OUTPUT_DIR}/foamyos-${UBUNTU_VERSION}-$(date +%Y%m%d)-amd64.iso"
    
    xorriso -as mkisofs \
        -iso-level 3 \
        -full-iso9660-filenames \
        -volid "FoamyOS ${UBUNTU_VERSION}" \
        -pubid "FoamyOS" \
        -preparer "FoamyOS Build System" \
        -appid "FoamyOS Live/Install" \
        -eltorito-boot boot/grub/efi.img \
        -eltorito-catalog boot/grub/boot.cat \
        -no-emul-boot \
        -boot-load-size 4 \
        -boot-info-table \
        --eltorito-alt-boot \
        -e boot/grub/efi.img \
        -no-emul-boot \
        -isohybrid-gpt-basdat \
        -isohybrid-apm-hfsplus \
        -output "${OUTPUT_ISO}" \
        "${ISO_BUILD_DIR}"
    
    # Make ISO hybrid bootable for USB
    isohybrid "${OUTPUT_ISO}"
    
    success "ISO built: ${OUTPUT_ISO}"
    echo "${OUTPUT_ISO}"
}

create_run_script() {
    log "Creating QEMU run script..."
    
    cat > "${ISO_OUTPUT_DIR}/run.sh" << 'EOF'
#!/bin/bash
# FoamyOS QEMU Launch Script
# Boots the FoamyOS ISO in QEMU with KVM, UEFI, and virtio graphics

set -euo pipefail

ISO_FILE=""
PERSISTENCE_SIZE="4G"
ENABLE_KVM=true
ENABLE_UEFI=true
RAM="4G"
CPUS="2"
DISK_SIZE="20G"

# Find the latest ISO
LATEST_ISO=$(ls -t foamyos-*.iso 2>/dev/null | head -1)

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
    $0 -i foamyos-24.04.iso -p  # Boot specific ISO with persistence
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
EOF
    
    chmod +x "${ISO_OUTPUT_DIR}/run.sh"
    success "Run script created"
}

main() {
    log "Starting FoamyOS build process..."
    
    check_root
    check_dependencies
    download_base_iso
    extract_iso
    prepare_chroot
    
    # Trap to ensure cleanup on exit
    trap cleanup_chroot EXIT
    
    configure_apt
    install_core_packages
    configure_gdm_autologin
    configure_fish_starship
    install_catppuccin_theme
    configure_plymouth
    configure_persistence
    install_additional_packages
    configure_skel
    
    build_squashfs
    build_iso
    create_run_script
    
    success "FoamyOS build complete!"
    log "ISO location: ${ISO_OUTPUT_DIR}/foamyos-${UBUNTU_VERSION}-$(date +%Y%m%d)-amd64.iso"
    log "Run with: cd ${ISO_OUTPUT_DIR} && ./run.sh"
}

main "$@"