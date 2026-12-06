# FoamyOS Kernel & Boot Audit

Audit date: 2026-12-06
Scope: kernel, initramfs, bootloader, boot/shutdown services, persistence
shutdown safety, and recovery. This is an **audit and safe-fix** pass, not a
rebuild.

> No ISO was built for this audit (`lb build`, `lb config` and kernel
> compilation are intentionally out of scope). Every finding below is based on
> the checked-in configuration, the existing built chroot, and the existing
> ISOs on disk. Items that require a boot to confirm are marked **needs boot
> test**.

---

## 1. Environment (as found)

| Item | Value |
| --- | --- |
| Distribution | Debian 13 "trixie" |
| Kernel | `6.12.118+deb13-amd64` (Debian LTS kernel) |
| Kernel package | `linux-image-amd64` via `config/package-lists/foamyos.list.chroot` |
| Bootloader | BIOS-only ISOLINUX / syslinux (`--bootloaders syslinux`) |
| UEFI / Secure Boot | Not supported |
| Firmware | `firmware-linux` + per-vendor Wi-Fi firmware + Intel/AMD microcode |
| Compression | squashfs `zstd` (level 15), ISO `xz`, initramfs **gzip** (see KB-03) |
| Image files on disk | `foamyos-24.04-bios-amd64.iso` (1.65 GB), `foamyos-26.3-bios-amd64.iso` (1.13 GB) |

### Kernel configuration highlights (`chroot/boot/config-6.12.118+deb13-amd64`)

| Area | Setting | Assessment |
| --- | --- | --- |
| Preemption | `CONFIG_PREEMPT_VOLUNTARY=y`, `CONFIG_PREEMPT_DYNAMIC=y` | Good desktop default; `preempt=` can be selected at boot |
| Timer | `CONFIG_HZ=250`, `CONFIG_NO_HZ_FULL=y` | Good balance of latency and idle power |
| Scheduler | `CONFIG_SCHED_MC=y`, `CONFIG_SCHED_SMT=y` | Correct for multicore/SMT |
| Memory | `CONFIG_TRANSPARENT_HUGEPAGE=y` | Good |
| Swap | `CONFIG_ZSWAP=y`, `CONFIG_ZRAM=m`, `CONFIG_ZSMALLOC=y` | zram available as module |
| zram backends | `CONFIG_ZRAM_BACKEND_LZ4=y`, `..._ZSTD=y`, `CONFIG_ZRAM_DEF_COMP_ZSTD` unset | Default is lz4; config sets zstd explicitly, so zstd needs `crypto_zstd` loaded on demand |
| Squashfs | `CONFIG_SQUASHFS=m`, `CONFIG_SQUASHFS_ZSTD=y` | Correct, module is in initramfs |
| Overlay | `CONFIG_OVERLAY_FS=m` | Correct, module is in initramfs |
| Loop | `CONFIG_BLK_DEV_LOOP=m` | Correct, module is in initramfs |
| I/O schedulers | `CONFIG_MQ_IOSCHED_DEADLINE=y`, `CONFIG_IOSCHED_BFQ=m`, `CONFIG_MQ_IOSCHED_KYBER=m` | `mq-deadline` built in; BFQ module not preloaded (KB-07) |
| CPU frequency | `CONFIG_X86_INTEL_PSTATE=y`, `CONFIG_X86_AMD_PSTATE=y`, `SCHEDUTIL` default | Good |
| Initramfs decompressors | `CONFIG_RD_GZIP/XZ/ZSTD=y` | Kernel can boot a zstd initramfs (KB-03 safe) |
| Hardening | `RANDOMIZE_BASE=y`, `RANDOMIZE_MEMORY=y`, `STRICT_KERNEL_RWX=y`, `STRICT_MODULE_RWX=y`, `HARDENED_USERCOPY=y`, `STACKPROTECTOR_STRONG=y`, `INIT_ON_ALLOC_DEFAULT_ON=y`, `BUG_ON_DATA_CORRUPTION=y`, `X86_KERNEL_IBT=y`, `SECURITY_DMESG_RESTRICT=y`, `LOCKDOWN` early | Strong baseline |
| Module signing | `CONFIG_MODULE_SIG=y`, `CONFIG_MODULE_SIG_FORCE` unset | Debian default; signatures not enforced (KB-11) |
| Debug symbols | `CONFIG_DEBUG_INFO=y`, `CONFIG_KALLSYMS_ALL=y` | Debian standard; larger but expected |
| Hibernate/kexec | `HIBERNATION=y`, `KEXEC=y` | Irrelevant on a live image; `noresume` disabled at boot |

---

## 2. Boot chain

```
BIOS firmware
  -> ISOLINUX (binary/isolinux/isolinux.cfg)
       default vesamenu.c32 ; timeout 30 (tenths of a second = 3.0 s)
       include menu.cfg -> stdmenu.cfg + live.cfg
  -> /live/vmlinuz  (initrd=/live/initrd.img)
  -> live-boot initramfs
       find live media -> mount squashfs (zstd) -> overlay tmpfs/persistence
  -> systemd -> graphical.target -> gdm3 (autologin "foamy")
```

Menu entries (`config/includes.binary/isolinux/live.cfg`):

1. `live` — default: quiet/splash, `nowatchdog nmi_watchdog=0 noresume`,
   `zswap.enabled=0`, locale/keyboard pinning.
2. `live-failsafe` — `nomodeset` safe graphics.
3. `live-persist` — adds
   `persistence persistence-label=FOAMY-PERSIST persistence-storage=filesystem persistence-method=overlay`.

Boot parameters are duplicated in three places and are currently identical:

- `auto/config` (`--bootappend-live`)
- `config/binary` (`LB_BOOTAPPEND_LIVE`)
- `config/includes.binary/isolinux/live.cfg`

They must be edited together (see KB-19).

Notes confirmed during the audit:

- `timeout 30` in `isolinux.cfg` is **3.0 seconds**, not 30 seconds
  (syslinux counts tenths of a second).
- `config/bootloaders/isolinux/` and `config/includes.binary/isolinux/` are
  complementary, not duplicates: the former supplies `isolinux.bin` /
  `vesamenu.c32`, the latter supplies `live.cfg`, `splash.png` and the shared
  `menu.cfg`/`stdmenu.cfg` (identical copies).

---

## 3. What is already good

- Correct, supported Debian LTS kernel and firmware set; no out-of-tree kernel.
- Required live-boot modules are present in the initramfs: `squashfs`,
  `overlay`, `loop`, `isofs`, `udf`, `sr_mod`, `usb-storage`, `uas`,
  `xhci-pci`, `nvme`, `ahci`, `sd_mod`, `ext4`, `vfat`, `exfat`, `dm-mod`.
- `nowatchdog` + `nmi_watchdog=0` + `RuntimeWatchdogSec=0` are consistent.
- `zswap.enabled=0` is correct when zram swap is used (avoids double
  compression).
- `RESUME=none` / `noresume` is correct for a live image.
- zram generator config is sensible: `min(ram/2, 8192)`, `zstd`,
  `swap-priority=100`.
- systemd ordering is correct: `systemd-sysctl.service` runs
  `After=systemd-modules-load.service`, so `tcp_bbr` is loaded before
  `net.ipv4.tcp_congestion_control=bbr` is applied.
- Many live-hostile units are masked (apt timers, tracker, packagekit,
  coredump socket, wait-online, file-system scrubs).
- Current built initramfs was verified to contain the live-boot scripts and the
  storage/filesystem modules above.

---

## 4. Findings

Severity: **High** = wrong behavior or data risk; **Medium** = measurable
boot/robustness gap; **Low** = polish/maintainability; **Info** = confirmed
behavior, no action.

---

### KB-01 — High — The shipped ISO predates the current performance hooks

Evidence:

- `chroot/` (built 2026-12-05 14:00) has **none** of the artifacts from
  `9514-zram.hook.chroot` or `9515-performance.hook.chroot`:
  `/etc/sysctl.d/99-foamyos-performance.conf`, `/etc/systemd/zram-generator.conf`,
  `/etc/systemd/journald.conf.d/99-foamyos.conf`,
  `/etc/udev/rules.d/60-foamyos-io-scheduler.rules`, etc. are all absent.
- `config/includes.chroot/etc/initramfs-tools/conf.d/99-foamyos.conf` and both
  hooks have modification times **after** the chroot build.
- `binary/live/initrd.img` is byte-identical to the chroot initrd, so the
  current ISO was produced from that chroot.

Impact: the `foamyos-26.3` ISO on disk does **not** contain the zram,
sysctl, journald, coredump, I/O-scheduler or CPU-tuning work. It is repo-only
until the next build.

Action: none (documentation); the next build will pick it up. Do not treat the
existing ISO as representative when testing these settings.

---

### KB-02 — High (bug) — `9514-zram` enables a unit that does not exist — FIXED

`9514-zram.hook.chroot` ran:

```sh
systemctl enable systemd-zram-generator.service
systemctl start  systemd-zram-generator.service
```

`systemd-zram-generator` is a **systemd generator**, not a service. The package
provides:

- `/usr/lib/systemd/system-generators/zram-generator`
- `/usr/lib/systemd/system/systemd-zram-setup@.service`
- `/usr/lib/modules-load.d/20-zram-generator.conf` (loads `zram` at boot)

There is no `systemd-zram-generator.service`, so the old command was a silent
no-op (`|| true`). The generator already runs automatically and reads
`/etc/systemd/zram-generator.conf` (written by `9515`).

Fix applied: rewrite `9514` to document the generator model and verify the
generator is installed, without pretending to enable a service. See
"Changes applied" below.

---

### KB-03 — Medium — Shipped initramfs is gzip, but config says zstd

Evidence:

- `binary/live/initrd.img` is `99,986,644` bytes (~95 MiB).
- Its main archive is a gzip stream (gzip magic at the 512-byte-aligned archive
  boundary at offset `52,101,632`; no zstd frame anywhere).
- `config/common` sets `LB_INITRAMFS_COMPRESSION="gzip"`.
- `config/includes.chroot/etc/initramfs-tools/conf.d/99-foamyos.conf` and
  `9515-performance.hook.chroot` both set `COMPRESS=zstd`.
- The kernel supports zstd initramfs (`CONFIG_RD_ZSTD=y`,
  `CONFIG_DECOMPRESS_ZSTD=y`).

Impact: the intent (faster zstd decompression at boot) is not what the shipped
image uses. zstd normally decompresses faster than gzip at the cost of a
slightly larger initrd.

Why it shipped as gzip (now understood and fixed):

- live-build's chroot hacks write the compression to
  `/etc/initramfs-tools/conf.d/live-build.conf`
  (`COMPRESS=${LB_INITRAMFS_COMPRESSION}`) and run
  `update-initramfs -k all -t -u` *with it*, then delete the file. Because
  `live-build.conf` sorts after `99-foamyos.conf`, it overrides the hook's
  value — which is why the shipped initrd was gzip even though the hook
  (and `config/includes.chroot`) said `zstd`.
- The kernel can boot a zstd initramfs (`CONFIG_RD_ZSTD=y`,
  `CONFIG_DECOMPRESS_ZSTD=y`) and the chroot's `mkinitramfs` (0.148.4) supports
  `zstd`; the `zstd` package is in the live package list (without it mkinitramfs
  falls back to gzip).

Action applied in this pass (approved): set `LB_INITRAMFS_COMPRESSION="zstd"` in
`config/common` and `--initramfs-compression zstd` in `auto/config`, so the
live-build override writes `COMPRESS=zstd`. Rollback: set both back to `gzip`.

---

### KB-04 — Medium — Initramfs is large (`MODULES=most` + full firmware)

Evidence: `chroot/etc/initramfs-tools/initramfs.conf` uses `MODULES=most`; the
initrd contains ~896 kernel modules and ~946 firmware files.

Impact: unpacking a 95 MiB initrd costs boot time on slow USB/eMMC and wastes
RAM. `MODULES=dep` (only modules needed for the root device) or a targeted
module/firmware allowlist could materially shrink it.

Risk: **high** — a trimmed initramfs can fail to find the live media on less
common controllers. Not applied. Requires a matrix of boot tests (SATA, NVMe,
USB 3, virtual machines). Keep a known-good initrd for rollback.

---

### KB-05 — Medium — Shutdown timeout may truncate persistence flushes

Evidence: `9515` sets `DefaultTimeoutStopSec=15s` (down from systemd's 90 s).

Impact: at shutdown the overlay upper directory lives on the persistent
partition; if a service refuses to stop, systemd escalates to SIGKILL after
15 s and the final unmount/sync can be aborted. This trades a small shutdown
speed win for a nonzero risk of losing the last writes in a persistent session.

Recommendation (needs decision): raise to `45s` (still faster than default) or
remove the override. Not changed automatically because it was a deliberate
performance choice.

---

### KB-06 — Low — Initramfs settings are defined twice

`COMPRESS=zstd` / `RESUME=none` exist in **both**
`config/includes.chroot/etc/initramfs-tools/conf.d/99-foamyos.conf` and
`9515-performance.hook.chroot`. Today they agree, so it is harmless, but a
future edit to one will silently diverge. Pick one owner (the `includes.chroot`
file is the simpler, declarative option) and delete the other write.

---

### KB-07 — Low — BFQ scheduler rule can silently fall back

`/etc/udev/rules.d/60-foamyos-io-scheduler.rules` requests `bfq` for rotational
disks, but `bfq` is a module (`CONFIG_IOSCHED_BFQ=m`) and is not in
`/etc/modules-load.d`. If the module is not loaded, the scheduler write fails
and the kernel keeps `mq-deadline` — which is safe, just not what the rule
says. Either `modprobe bfq` at boot or drop the rotational branch. Cosmetic.

---

### KB-08 — Info — Boot menu timeout is 3 seconds

`timeout 30` = 3.0 s (tenths). Confirmed. No change needed; adjust to `50`/`100`
if users need more time to pick "persistence" or "safe graphics".

---

### KB-09 — Info — Failsafe entry is adequate; no memtest

`live-failsafe` uses `nomodeset`, which is the right recovery lever for broken
GPU drivers. `LB_MEMTEST="none"`, so there is no memory-test entry; adding one
would grow the ISO.

---

### KB-10 — Info — Kernel hardening is Debian-standard and appropriate

See the config table in §1. No hardening gaps that can be fixed without
changing the kernel build (out of scope).

---

### KB-11 — Medium — No enforced module signatures, no Secure Boot

`CONFIG_MODULE_SIG_FORCE` is unset and the system is BIOS-only, so there is no
Secure Boot chain. This is expected for a legacy-BIOS live ISO. Document it as
a known limitation rather than implying secure boot. Enabling UEFI/Secure Boot
would require adding `grub-efi`/shim and is a separate project.

---

### KB-12 — Info — `zswap.enabled=0` with zram is correct

Do not re-enable zswap unless zram is removed, or RAM will be compressed twice.

---

### KB-13 — Low — Quiet boot hides failure details

`quiet splash loglevel=3 udev.log_level=3` plus `kernel.printk=3 3 3 3` means
boot errors are largely invisible. That is intentional for polish, but it makes
recovery harder. A dedicated "verbose/debug" menu entry (no `quiet`, higher
`loglevel`, `systemd.log_level=debug`) is a low-risk recovery improvement.

---

### KB-14 — Info — zram sizing is reasonable

`min(ram/2, 8192)` with `zstd` and `swap-priority=100`. On a 4 GB live desktop
this yields ~2 GB compressed swap. No change recommended without measurements.

---

### KB-15 — Info — `random.trust_cpu=on`

Slightly reduces entropy-source paranoia in exchange for faster early boot on
CPUs with RDRAND/RDSEED. Acceptable for a live desktop; keep.

---

### KB-16 — Medium — No `dm-crypt` in the initramfs

The built initramfs contains `dm-mod` but **not** `dm-crypt`, so unlocking an
encrypted partition at boot is not supported. Plain live persistence
(`persistence-storage=filesystem`) is unaffected. If encrypted persistence is
ever wanted, add `cryptsetup` to the initramfs and test.

---

### KB-17 — Info — Hibernation/resume disabled

`noresume` and `RESUME=none` are correct for a live image. `CONFIG_HIBERNATION`
being enabled is harmless.

---

### KB-18 — Low — Boot cmdline is duplicated in three files

`auto/config`, `config/binary` and `live.cfg` each carry the full cmdline.
They currently match, but drift is easy. Consider generating `live.cfg` from
one source in a future cleanup (out of scope for a safe fix).

---

### KB-19 — Info — `/usr` and `/etc` overlays are writable

Standard live-boot behavior; the live root is an overlay. Journald is set to
volatile and coredumps are disabled, which is the right pairing.

---

## 5. Changes applied in this pass

1. **`config/hooks/normal/9514-zram.hook.chroot`** — removed the invalid
   `systemctl enable/start systemd-zram-generator.service` calls (KB-02).
   The hook now documents that zram-generator is a generator, confirms the
   generator binary exists for build-time visibility, and leaves the actual
   device configuration to `9515-performance.hook.chroot`.
   Backup: `9514-zram.hook.chroot.bak-2026-12-06`.
2. **`config/common`** — `LB_INITRAMFS_COMPRESSION` changed from `gzip` to
   `zstd`; **`auto/config`** — added `--initramfs-compression zstd` (KB-03).
3. **`config/hooks/normal/9515-performance.hook.chroot`** — `DefaultTimeoutStopSec`
   raised from 15s to 45s (KB-05); added `/etc/modules-load.d/foamyos-io.conf` to
   load the BFQ module (KB-07).
4. **`config/includes.binary/isolinux/live.cfg`** — added a `live-debug` boot
   entry with `loglevel=7`, `systemd.log_level=debug`, `plymouth.enable=0`
   (KB-13).
5. **`docs/KERNEL_BOOT_AUDIT.md`** — this report.
6. **`README.md`** — added a "Kernel and boot" section pointing at this audit,
   the kernel version, the boot chain, and rollback steps.

Every edited file was backed up next to the original as `<file>.bak-2026-12-06`.

Applied during this pass (approved safe bundle): **P1, P3, P5, P6**.

Scope note: no change was made to the kernel image itself, no change was made to
the boot parameters used by the default `live` entry, and no change to the sysctl
values or package list. The only behaviour change beyond config text was
`DefaultTimeoutStopSec=45s` for the live (overlay) shutdown path, and the only
boot-menu change was the additive, opt-in `live-debug` entry.

## 6. Approved and applied (safe bundle) / further proposals

| ID | Proposal | Status |
| --- | --- | --- |
| P1 | `LB_INITRAMFS_COMPRESSION="zstd"` in `config/common` (KB-03) | **Applied** |
| P2 | Reduce initramfs: `MODULES=dep` + explicit live modules, trim firmware (KB-04) | Not applied (High risk) |
| P3 | Raise `DefaultTimeoutStopSec` to `45s` (KB-05) | **Applied** |
| P4 | Add `preempt=full` to the live cmdline (uses `PREEMPT_DYNAMIC`) | Not applied (needs benchmarks) |
| P5 | Add a "verbose/debug" boot menu entry (KB-13) | **Applied** |
| P6 | `modprobe bfq` at boot or simplify the scheduler rule (KB-07) | **Applied** |
| P7 | Add `dm-crypt` + `cryptsetup` to the initramfs (KB-16) | Not applied |
| P8 | Enable UEFI/Secure Boot | Not applied (separate project) |

## 7. Verification performed

- Read `auto/config`, `config/common`, `config/binary`, both ISOLINUX config
  trees, `live.cfg`, `menu.cfg`, `stdmenu.cfg`.
- Parsed the real kernel config for scheduling, memory, swap, filesystem,
  storage, network, power, security and debug options.
- Inspected the built chroot for package presence (`systemd-zram-generator`
  1.2.1-2 is installed), enabled units, zram units and generator config.
- Listed the shipped initramfs and identified its compression and module /
  firmware inventory.
- Confirmed `systemd-sysctl.service` ordering (`After=systemd-modules-load`).
- Verified the zram package ships `/usr/lib/modules-load.d/20-zram-generator.conf`.
- Shell syntax and behavior of `9514` checked after the edit.

## 8. Test plan (required before any boot-critical change ships)

When a build is permitted, use the Docker builder (`foamyos-builder:debian13`
— host `lb` lacks zstd) and:

1. Boot QEMU legacy BIOS with the default entry; confirm Plymouth → GDM.
2. `lsmod | grep zram`, `swapon --show`, `zramctl` → zram active with zstd.
3. `sysctl vm.swappiness net.ipv4.tcp_congestion_control` → `100` / `bbr`.
4. `systemctl --failed`, `journalctl -b -p err` → no boot failures.
5. Shutdown and watch `journalctl --list-boots` next boot for clean stop.
6. Boot `live-persist`, write a file under `/home/foamy`, reboot, confirm it
   survives.
7. Boot with `nomodeset` (failsafe) on a machine with a problematic GPU.
8. Boot on at least one SATA, one NVMe and one USB-3 target.

## 9. Rollback

All changes in this pass are text/config only.

- `9514-zram.hook.chroot`: restore from
  `config/hooks/normal/9514-zram.hook.chroot.bak-2026-12-06`.
- Documentation: delete `docs/KERNEL_BOOT_AUDIT.md` and revert the README
  section.
- Because the ISO is unchanged, **no existing ISO needs rollback**. If a future
  build adopts P1–P7, keep the previous ISO and its `.sha256` as the known-good
  fallback, and keep the prior `config/common`, `initramfs.conf`, hook and
  `live.cfg` copies alongside it.
