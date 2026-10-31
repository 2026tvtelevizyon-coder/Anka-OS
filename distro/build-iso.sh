#!/bin/bash
# Anka OS ISO imajini uretir.
#
# Gereksinimler: Debian 13 (trixie) veya uyumlu bir sistem, root/sudo,
# live-build paketi.  GitHub Actions'ta docker ile calisir.
#
#   sudo bash distro/build-iso.sh [--no-clean]
#
# Cikti: distro/out/anka-os-<surum>-amd64.iso
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION="${ANKA_VERSION:-0.1.0-alpha}"
WORK="${ANKA_BUILD_DIR:-/tmp/anka-build}"
OUT="${ROOT}/distro/out"

log() { printf '\033[1;31m[anka]\033[0m %s\n' "$*"; }

if [ "$(id -u)" -ne 0 ]; then
	echo "Bu betik root gerektirir: sudo bash distro/build-iso.sh" >&2
	exit 1
fi

for tool in lb debootstrap mksquashfs xorriso; do
	command -v "$tool" >/dev/null 2>&1 || {
		echo "Eksik arac: $tool (live-build, debootstrap, squashfs-tools, xorriso kurun)" >&2
		exit 1
	}
done

log "calisma dizini hazirlaniyor: $WORK"
rm -rf "$WORK"
mkdir -p "$WORK"
cp -a "$ROOT/distro/live-build/." "$WORK/"

# --- Anka bilesenlerini ISO icine yerlestir ---------------------------------
ANKA_INCLUDE="$WORK/config/includes.chroot/usr/lib/anka"
mkdir -p "$ANKA_INCLUDE"
log "anka-apk ve anka-shell kopyalaniyor"
cp -a "$ROOT/pkgs/anka-apk/ankapk" "$ANKA_INCLUDE/"
cp -a "$ROOT/pkgs/anka-shell/anka_shell" "$ANKA_INCLUDE/"
find "$ANKA_INCLUDE" -name '__pycache__' -type d -prune -exec rm -rf {} +
find "$ANKA_INCLUDE" -name '*.pyc' -delete

# marka dosyalari (duvar kagidi, ikonlar)
if [ -d "$ROOT/design/branding" ]; then
	mkdir -p "$WORK/config/includes.chroot/usr/share/anka/branding"
	cp -a "$ROOT/design/branding/." "$WORK/config/includes.chroot/usr/share/anka/branding/"
fi

# kabuk simgeleri (SVG)
if [ -d "$ROOT/design/icons" ]; then
	mkdir -p "$WORK/config/includes.chroot/usr/share/anka/icons"
	cp -a "$ROOT/design/icons/." "$WORK/config/includes.chroot/usr/share/anka/icons/"
fi

# varsayilan duvar kagidi yoksa uret
if [ ! -f "$WORK/config/includes.chroot/usr/share/anka/branding/anka-wallpaper.png" ]; then
	python3 "$ROOT/design/make-wallpaper.py" 2>/dev/null || echo "[anka] uyari: duvar kagidi uretilemedi"
	mkdir -p "$WORK/config/includes.chroot/usr/share/anka/branding"
	[ -f "$ROOT/design/branding/anka-wallpaper.png" ] && \
		cp "$ROOT/design/branding/anka-wallpaper.png" \
		"$WORK/config/includes.chroot/usr/share/anka/branding/"
fi

# --- Anka cekirdegi (linux-image-*-anka) ----------------------------------
# kernel/ hatti bir .deb uretti ve depo kokunde kernel-deb/ altina birakildiysa
# live-build onu packages.chroot uzerinden chroot'a kendisi kurar.
ANKA_KERNEL_DEB="${ANKA_KERNEL_DEB_DIR:-$ROOT/kernel-deb}"
if ls "$ANKA_KERNEL_DEB"/linux-image-*-anka_*.deb >/dev/null 2>&1; then
	mkdir -p "$WORK/config/packages.chroot"
	cp "$ANKA_KERNEL_DEB"/linux-image-*-anka_*.deb "$WORK/config/packages.chroot/"
	log "Anka cekirdegi ISO'ya ekleniyor: $(ls "$WORK/config/packages.chroot/")"
else
	log "Anka cekirdegi bulunamadi; Debian cekirdegi ile devam ediliyor"
fi

cd "$WORK"

log "lb config"
./auto/config

log "lb build (bu adim 20-40 dakika surebilir)"
if ! lb build 2>&1 | tee "$WORK/build.log"; then
	log "DERLEME BASARISIZ - son 60 satir:"
	tail -n 60 "$WORK/build.log" || true
	exit 1
fi

ISO="$(ls -1 "$WORK"/live-image-*.hybrid.iso 2>/dev/null | head -n1 || true)"
if [ -z "$ISO" ]; then
	log "ISO dosyasi bulunamadi"
	exit 1
fi

mkdir -p "$OUT"
TARGET="$OUT/anka-os-${VERSION}-amd64.iso"
mv "$ISO" "$TARGET"
sha256sum "$TARGET" | tee "${TARGET}.sha256"
log "hazir: $TARGET ($(du -h "$TARGET" | cut -f1))"
