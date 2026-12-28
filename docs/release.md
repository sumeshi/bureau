# Releasing Bureau

1. Push to `develop` for a private ISO build and a read-only source collection check. Fast-forward `main` to the tested commit. Actions stages the checked ISO, inventory and initial SHA256SUMS on an unpublished GitHub Release, then runs **Prepare draft sources** for that exact ISO.
2. Read the collection summary. Review the attached ZIPs, the proposed manifest diff, the rights to redistribute each component, complete corresponding source and notices. Test any replacement instructions. Compare inventories with `make review-plan ISO=... PREVIOUS=.../inventory.json`. Check the boot files, all dependencies, local modifications and any gaps in upstream metadata. Remove unresolved components and rebuild.
3. Commit reviewed changes to `manifests/redistribution.toml` through `develop` and fast-forward `main`. Only the review manifest, root Markdown and docs may change after the build. Run **Prepare draft sources** on `main` again with the ISO date to verify the committed review. Offline, extract every ZIP beside the ISO and run `make release-check ISO=...`.
4. Only after sign-off, push the ISO's UTC date tag (`YYYY.MM.DD`) separately on the current `main` commit. Actions checks the exact draft bytes against the committed review, updates SHA256SUMS and publishes.

## Collection and retries

For a full rehearsal on `develop`, include `[check-sources]` in the pushed commit message or select **check_sources** in **Validate live profile**. Read-only jobs fetch every Arch source, generate materials from the locked profile, verify the ZIP entries and discard all files. Use the job summaries for counts and missing inputs. Review the actual ISO separately on the release draft.

`make source-plan` lists each required path, origin and reviewed hash. Actions reuses draft files, optionally imports matching files from a prior published release, and checks official archives first. For unavailable Arch archives it runs `makepkg --allsource` on the matching packaging tag in disposable unprivileged containers. Check the included trees, submodules and patches. The availability check in **Validate live profile** only checks recipes.

Package notices are recovered by full SHA-256. For known entries in `[retain]`, Actions proposes credits, rebuild notes and dependency bundles using the image, versioned sources, locks and embedded package metadata. The bundles include download records. Review desktop library coverage, Ubuntu package mappings and relinking instructions in particular. Generated files and new hashes have no automatic approval.

`materials/notices/trivium-common-licenses.txt` lists the original line and license declaration for each corrected file reference. Actions uses the Ubuntu `base-files` version named in Trivium's credits. Unknown references, changed source bytes and stale supplements fail validation.

Re-run **Prepare draft sources** with the same date after interruption. It checkpoints ZIPs on the draft, skips existing paths and regenerates the review diff. To replace a rejected candidate, remove its ZIP from the draft and supply corrected files at the same paths in a ZIP under `materials/` before retrying. Each path must occur once. Keep irreplaceable inputs on the draft. Never use public Actions artifacts for unreviewed files.

For new materials, add the digest under `[materials]` and a public HTTPS origin under `[material_urls]` or an explanation under `[retain]`. Tool URLs already in `tools.lock.toml` are reused. Unknown retained inputs need a draft ZIP. The Bureau archive comes from the exact draft build commit using `git archive --prefix=bureau/ --format=tar.gz <commit>`.
