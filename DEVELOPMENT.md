# FoamyOS Development

This page describes the development workflow, debugging and testing practices.

## Development environment

- Source checkout: see [CONTRIBUTING.md](CONTRIBUTING.md).
- Build: see [BUILD.md](BUILD.md).

## Development workflow

1. Create a branch for the change.
2. Make the change; keep it focused.
3. Build and boot the result (QEMU preferred, real hardware for boot-critical
   changes).
4. Update documentation (README, `docs/`, relevant component docs) in the same
   change.
5. Open a pull request.

## Common development tasks

| Task | Where |
| --- | --- |
| Add a package to the live image | `config/package-lists/foamyos.list.chroot` |
| Change boot menu | `config/includes.binary/isolinux/live.cfg` |
| Change boot / performance tuning | `config/hooks/normal/9515-performance.hook.chroot`, `config/common` |
| Change Plymouth theme | `config/hooks/normal/9504-plymouth-theme.hook.chroot`, `config/includes.chroot/usr/share/plymouth/themes/foamys/` |
| Change branding | `config/hooks/normal/9507-foamyos-branding.hook.chroot`, `branding/`, `scripts/make-*.py` |
| Change persistence | `config/hooks/normal/9505-persistence.hook.chroot`, `chroot/usr/local/bin/setup-persistence` |
| Change kernel/initramfs | `config/includes.chroot/etc/initramfs-tools/conf.d/99-foamyos.conf`, `9515` |
| Change tests / helpers | `scripts/` |

## Testing

- Boot test: `./scripts/test-iso-bios.sh [ISO] [WAIT_SECONDS] [SERIAL_LOG] [SCREENSHOT]`.
- Interactive boot: `./run.sh [-i <iso>] [-p]`.
- Live viewer: `python3 scripts/view-qemu.py`.

There is no automated unit test suite yet; contributions that add tests should
follow the same "no fake tests" rule.

## Debugging

- Build logs: `build/*.log`.
- QEMU serial log: pass a log path to `scripts/test-iso-bios.sh`.
- Runtime journal: `journalctl -b` inside the booted live system.
- Boot diagnostics: `live-debug` menu entry; `loglevel=7`, `systemd.log_level=debug`.

## Logging and diagnostics conventions

- Boot logs: kernel `loglevel`, systemd `systemd.log_level`, udev `udev.log_level`.
- Hooks must be idempotent and must not fail the build when optional pieces are
  absent (`|| true` where intentional).

## Documentation conventions

- Update `README.md`, relevant `docs/*.md`, and `BUILD*.md` together with the
  functionality they describe.
- Only document commands and functionality that exist or have been implemented.

## Continuous integration

None configured at present; contributions are reviewed manually with a QEMU
boot test before merge.
