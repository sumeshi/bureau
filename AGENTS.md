Keep repository content and the live environment in English. Use English for documentation, code comments, tests, interface text, terminal messages and commit messages.

Make changes on `develop`. Fast-forward `main` to the tested commit for each release.
Prepare GitHub Releases from `main` using the ISO's UTC build date (`YYYY.MM.DD`) as the tag. Keep releases in draft until redistribution review is complete.

Use `make iso` for private testing only. The develop validation workflow discards all images.
The main release workflow stages the checked mkarchiso output, its inventory and SHA256SUMS in an unpublished GitHub Release draft. Never use public Actions artifacts for unreviewed files.
Review that exact draft image. Do not substitute a local rebuild. Include the source materials and update SHA256SUMS before publishing.
Run `make inventory ISO=build/private/<image>.iso` with xorriso and squashfs-tools to inspect the final packages, bundled tools, notices and assets.
Review the terms of the components and dependencies shipped in the image. Remove unresolved components and rebuild.
Use `make arch-review ISO=...` to draft groups for new and changed Arch packages. Reuse decisions only for unchanged packages with matching notices.
Record the exact image, evidence and accompanying materials in `manifests/redistribution.toml` and run `make release-check ISO=...` before redistribution.
This check validates review coverage and file digests. A human must verify the rights, notices and completeness of the corresponding source and ship all reviewed materials together.
