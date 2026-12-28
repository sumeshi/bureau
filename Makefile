PYTHON ?= python3

.PHONY: test fetch verify profile smoke iso check-iso inventory source-plan review-plan reuse-materials arch-review release-check release-bundle wallpaper

test:
	$(PYTHON) -m unittest discover -s tests -v

fetch:
	$(PYTHON) scripts/tools.py fetch

verify:
	$(PYTHON) scripts/tools.py verify

profile: fetch
	$(PYTHON) scripts/tools.py profile

smoke: profile
	bash tests/smoke.sh build/profile
	$(PYTHON) -m scripts.source_plan --profile

iso: profile
	@echo "Private testing only. Do not distribute the image without a full redistribution review." >&2
	@command -v mkarchiso >/dev/null || { echo "Install archiso on an Arch Linux x86_64 builder." >&2; exit 1; }
	@work=$$(mktemp -d "$(CURDIR)/build/work.XXXXXXXX") && \
		mkarchiso -v -r -w "$$work/archiso" -o "$(CURDIR)/build/private" "$(CURDIR)/build/profile" && \
		rmdir "$$work"

check-iso:
	bash tests/iso.sh "$(ISO)"

inventory arch-review release-check release-bundle:
	@$(PYTHON) scripts/redistribution.py $@ "$(ISO)"

source-plan:
	@$(PYTHON) -m scripts.source_plan

reuse-materials:
	@$(PYTHON) scripts/redistribution.py $@ "$(ISO)" $(if $(ZIPS),--zips "$(ZIPS)")

review-plan:
	@$(PYTHON) scripts/redistribution.py $@ "$(ISO)" $(if $(PREVIOUS),--previous "$(PREVIOUS)")

wallpaper:
	$(PYTHON) scripts/wallpaper.py
