# Working on Bureau

Run `make help` at the repository root. Use `make test` for offline tests and `make smoke` to stage and exercise the locked tools. Use the system Python with Pillow installed, for example `make smoke PYTHON=/usr/bin/python3`.

| Task | Files |
| --- | --- |
| Change the live system or boot options | `archiso/` |
| Update artwork, themes or tool notices | `branding/` |
| Update tool versions and hashes | `manifests/tools.lock.toml`, `manifests/eztools.lock.toml` |
| Stage the profile and build the tools | `scripts/profile/` |
| Collect sources, licenses and replacement instructions | `scripts/sources/` |
| Review an ISO and manage its draft | `scripts/release/`, `manifests/redistribution.toml` |
| Check behavior and automation | `tests/`, `.github/workflows/` |

## Build and check

- `feature/**` runs the offline tests.
- `develop` builds, inspects and discards an ISO. It uses the same package snapshot and checks with lighter compression. Add `[check-sources]` to the pushed commit message to exercise all source and notice generators.
- On an Arch builder, `make iso-fast` uses the validation settings. `make iso` uses release compression. Both write private images to `build/private/`.
- Follow the [release procedure](release.md) for the exact draft built on `main`. Review its inventory and materials before tagging.

Generated files stay in `build/`. The cache can be rebuilt from the locks. Keep irreplaceable release inputs on the unpublished draft.
