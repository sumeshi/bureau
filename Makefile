PYTHON ?= python3

.PHONY: test fetch verify profile smoke iso check-iso wallpaper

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

iso: profile
	@command -v mkarchiso >/dev/null || { echo "Install archiso on an Arch Linux x86_64 builder." >&2; exit 1; }
	@work=$$(mktemp -d "$(CURDIR)/build/work.XXXXXXXX") && \
		mkarchiso -v -r -w "$$work/archiso" -o "$(CURDIR)/out" "$(CURDIR)/build/profile" && \
		rmdir "$$work"

check-iso:
	bash tests/iso.sh "$(ISO)"

wallpaper:
	$(PYTHON) scripts/wallpaper.py
