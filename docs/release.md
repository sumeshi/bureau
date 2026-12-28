# Releasing Bureau

1. Fast-forward `main` to the tested `develop` commit. Actions puts the checked ISO, `inventory.json` and initial `SHA256SUMS` in an unpublished GitHub Release. Review this ISO, never a local rebuild.
2. Run `make source-plan` to list each expected file, SHA-256 and origin. To check Arch locations, run **Validate live profile** with **check_origins**. The package name, epoch, version and release must match. A PKGBUILD alone does not supply the sources.
3. Update `manifests/redistribution.toml` through `develop`. Pin the draft's full build commit and ISO digest. Check notices, all shipped dependencies and boot files. Review changes against the previous inventory with `make review-plan ISO=... PREVIOUS=.../inventory.json`. Remove unresolved components and rebuild. Fast-forward `main` after review. Only review records, root Markdown and docs may change after the build.
4. Put irreplaceable materials in ZIPs on the **draft**. Each ZIP contains unique files under `materials/` at the paths in the manifest. Keep custom credits, source bundles, patches and rebuild or relinking instructions there. Avoid duplicate paths. Never use public Actions artifacts for unreviewed files.
5. Run **Prepare draft sources** on `main` with the ISO date and optionally an earlier published release date. It reuses matching files, fetches missing pinned archives, verifies the actual ISO and attaches the remaining ZIPs. It never publishes. If a download disappears, supply the matching file in a draft ZIP or review and pin a replacement.
6. After a human verifies redistribution rights, notices and complete corresponding source, push the ISO's UTC date tag (`YYYY.MM.DD`) separately on the current `main` commit. This authorizes publication. Actions verifies the attached bytes again, updates `SHA256SUMS` and publishes.

## Updating the source plan

Record each digest under `[materials]`. Use `[material_urls]` for public HTTPS downloads and `[retain]` for files that must come from a release ZIP. Tool source URLs already pinned in `tools.lock.toml` are reused. Package-specific credits under `materials/notices/<package>/<12-digit SHA prefix>-<filename>` also require a ZIP.

For a missing Arch archive, follow the versioned packaging link in the plan. Review the PKGBUILD, patches, keys and sources before using `makepkg --allsource` as an unprivileged user on a disposable Arch builder. Check the actual source trees, submodules and vendored dependencies. Repackaging can change the digest and requires a fresh review.

Bureau's own archive is `materials/bureau-<first seven commit digits>.tar.gz`. Recreate it from the draft's build commit with `git archive --prefix=bureau/ --format=tar.gz <commit>`. A fresh checkout and the GitHub Releases contain the records needed to restart. Do not rely on a runner, a cache or a CI log for the only copy of a required file.
