Keep repository content and the live environment in English. Use English for documentation, code comments, tests, interface text, terminal messages and commit messages.

Use `make iso` for private testing only. CI must never upload images or bundled binaries.
Run `make inventory ISO=build/private/<image>.iso` with xorriso and squashfs-tools to inspect the final packages, bundled tools, notices and assets.
Review the actual terms of every component and embedded dependency. Remove unresolved components and rebuild.
Record the exact image, evidence and accompanying materials in `manifests/redistribution.toml` and run `make release-check ISO=...` before redistribution.
This check validates review coverage and file digests. A human must verify the rights, notices and completeness of the corresponding source and ship all reviewed materials together.
