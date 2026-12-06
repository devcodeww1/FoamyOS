## Description

<!-- What does this PR change, and why? Link the related issue if any. -->

## Type of change

- [ ] Bug fix (non-breaking)
- [ ] New feature / improvement
- [ ] Documentation
- [ ] Build / CI / tooling
- [ ] Breaking change (will require a migration note)

## Risk level

<!-- For kernel, boot, persistence or packaging changes, be explicit. -->

- [ ] Low (config/docs only)
- [ ] Medium (behavior change, still reversible)
- [ ] High (changes the default boot path / initramfs / kernel cmdline)

> High-risk changes must be approved before becoming the default and must
> include rollback notes.

## What changed

-

## How it was tested

- [ ] QEMU legacy-BIOS boot (`./scripts/test-iso-bios.sh`)
- [ ] QEMU boot with persistence (`./run.sh -i <iso> -p`)
- [ ] Real hardware
- [ ] Not applicable / not testable here

## Checklist

- [ ] Existing functionality preserved (no unnecessary rewrites).
- [ ] Docs updated (`README.md`, `docs/`, relevant component docs).
- [ ] No unverified change made the default.
- [ ] Rollback path documented.
