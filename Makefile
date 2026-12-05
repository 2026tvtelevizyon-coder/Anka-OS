# Anka OS - gelistirici kisayollari
PY ?= python3

.PHONY: help test test-apk fixtures lint shell iso clean

help:
	@echo "make test      : APK motoru testlerini calistir"
	@echo "make fixtures  : gercek APK test dosyalarini indir"
	@echo "make shell     : masaustu kabugunu (GTK4) baslat"
	@echo "make iso       : Anka ISO imajini uret (Debian gerekli, root)"
	@echo "make clean     : gecici dosyalari temizle"

fixtures:
	$(PY) pkgs/anka-apk/scripts/fetch_fixtures.py

test-apk:
	cd pkgs/anka-apk && $(PY) -m pytest

test: test-apk

shell:
	PYTHONPATH=pkgs/anka-shell $(PY) -m anka_shell

iso:
	cd distro && sudo make iso

clean:
	rm -rf build dist out
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
