PYTHON ?= python3
.DEFAULT_GOAL := test

.PHONY: help test fetch verify profile profile-fast smoke smoke-fast wallpaper
.PHONY: iso iso-fast check-iso inventory source-plan source-collector review-plan reuse-materials arch-review release-check release-bundle

help: ## List the available commands
	@awk -F ':.*## ' '/^## / { print "\n" substr($$0, 4) } /^[a-z-]+:.*## / { printf "  make %-16s %s\n", $$1, $$2 }' Makefile

## Profile and tools

test: ## Run offline unit tests (default)
	$(PYTHON) -m unittest discover -s tests -v

fetch: ## Download missing locked inputs and verify all digests
	$(PYTHON) -m scripts.profile.tools fetch

verify: ## Check the cached inputs without downloading
	$(PYTHON) -m scripts.profile.tools verify

profile: fetch ## Stage the live system in build/profile
profile-fast: fetch
profile profile-fast:
	$(PYTHON) -m scripts.profile.tools $@

smoke: profile ## Test the staged tools, notices and source archives
smoke-fast: profile-fast
smoke smoke-fast:
	bash tests/smoke.sh build/profile
	$(PYTHON) -m scripts.sources.source_plan --profile

wallpaper: ## Regenerate the background from the artwork
	$(PYTHON) -m scripts.profile.wallpaper

## Private images

iso: profile ## Build a private ISO with release compression
iso-fast: profile-fast ## Build a larger private ISO with faster compression
iso iso-fast:
	@echo "Private testing only. Do not distribute the image without a full redistribution review." >&2
	@command -v mkarchiso >/dev/null || { echo "Install archiso on an Arch Linux x86_64 builder." >&2; exit 1; }
	@work=$$(mktemp -d "$(CURDIR)/build/work.XXXXXXXX") && \
		mkarchiso -v -r -w "$$work/archiso" -o "$(CURDIR)/build/private" "$(CURDIR)/build/profile" && \
		rmdir "$$work"

check-iso: ## Inspect a finished ISO with ISO=path
	bash tests/iso.sh "$(ISO)"

## Redistribution review

source-plan: ## List source and notice origins without downloading
	@$(PYTHON) -m scripts.sources.source_plan

source-collector: ## Build the isolated Arch source collector with Docker
	docker build -f scripts/sources/arch/Dockerfile -t bureau-archive .

inventory: ## Inventory the exact image with ISO=path
arch-review: ## Draft Arch package groups with ISO=path
release-check: ## Verify the reviewed ISO and extracted materials with ISO=path
release-bundle: ## Verify and package reviewed materials with ISO=path
inventory arch-review release-check release-bundle:
	@$(PYTHON) -m scripts.release.redistribution $@ "$(ISO)"

reuse-materials: ## Restore matching inputs with ISO=path and ZIPS=directory
	@$(PYTHON) -m scripts.release.redistribution $@ "$(ISO)" $(if $(ZIPS),--zips "$(ZIPS)")

review-plan: ## Compare inventories with ISO=path and optional PREVIOUS=path
	@$(PYTHON) -m scripts.release.redistribution $@ "$(ISO)" $(if $(PREVIOUS),--previous "$(PREVIOUS)")
