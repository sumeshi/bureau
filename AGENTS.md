Keep repository content and the live environment in English. Use English for documentation, code comments, tests, interface text, terminal messages and commit messages.
Leave README.md unchanged unless explicitly asked to edit it or a clear factual contradiction requires a minimal correction.

Make changes on `develop`. Fast-forward `main` to the tested commit for each release.
Prepare GitHub Releases from `main` using the ISO's UTC build date (`YYYY.MM.DD`) as the tag. Keep releases in draft until redistribution review is complete.

Use `make iso` for private testing only. Pushes to `feature/**` run unit tests. Pushes to `develop` and manual validation runs build, inspect and discard the ISO.
The main release workflow stages the checked mkarchiso output, its inventory and SHA256SUMS in an unpublished GitHub Release draft. Never use public Actions artifacts for unreviewed files.
Review that exact draft image. Do not substitute a local rebuild.
Run `make inventory ISO=build/private/<image>.iso` with xorriso and squashfs-tools to inspect the final packages, bundled tools, notices and assets.
Compare against the last reviewed inventory with `make review-plan ISO=... PREVIOUS=.../inventory.json`. Omit PREVIOUS for a first review.
Cover every shipped component, including Arch dependencies and boot files. Inspect new or changed tools, bundled libraries, artwork and custom terms individually. Remove unresolved components and rebuild.
Use `make arch-review ISO=...` to draft groups for new and changed Arch packages. Reuse decisions only for unchanged packages with matching notices.
Record the ISO digest, evidence and file hashes in `manifests/redistribution.toml`. Keep the matching sources, patches, build instructions and notices under `materials/` beside the ISO. To restore unchanged files, download an earlier release's source ZIPs and run `make reuse-materials ISO=... ZIPS=.../downloads`.
Run `make release-bundle ISO=...` to run the same checks as `make release-check` and create `sources/*.zip` beside the ISO. Attach all ZIPs to the draft before discarding local files. Commit the review through develop and fast-forward main. Only review records, root Markdown and docs may change after the build.
The maintainer's date tag on the current main commit authorizes publication. Tag only after a human verifies redistribution rights, notices and complete corresponding source. Push the tag separately. Actions rechecks the draft, updates SHA256SUMS and publishes that exact image and its materials.
