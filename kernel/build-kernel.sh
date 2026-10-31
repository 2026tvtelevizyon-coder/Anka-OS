#!/bin/bash
# Anka cekirdegi (linux-image-*-anka) derler.
#
# Yontem: Debian'in kendi cekirdek yapilandirmasi (linux-image-*-amd64
# paketinin icindeki /boot/config-*) alinir, kernel/binder.fragment
# parcacigi ile birlestirilir ve ayni surumdeki kararli upstream kaynak
# agaciyla `make bindeb-pkg` calistirilir. Sonuc: Debian davranisi +
# binder/binderfs/PSI = Waydroid hazir cekirdek.
#
# Debian 13 (trixie) konteynerinde, root olarak calistirilmalidir.
#   bash kernel/build-kernel.sh [cikti-dizini]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${1:-$ROOT/kernel/out}"
WORK="${ANKA_KERNEL_DIR:-/tmp/anka-kernel}"
FRAGMENT="$ROOT/kernel/binder.fragment"
JOBS="$(nproc)"

log() { printf '\033[1;31m[anka-kernel]\033[0m %s\n' "$*"; }

if [ "$(id -u)" -ne 0 ]; then
	echo "Bu betik root gerektirir." >&2
	exit 1
fi
[ -f "$FRAGMENT" ] || { echo "Fragment yok: $FRAGMENT" >&2; exit 1; }

log "derleme bagimliliklari kuruluyor"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends \
	build-essential flex bison bc rsync kmod cpio wget ca-certificates \
	libssl-dev libelf-dev libncurses-dev dwarves dpkg-dev python3 file >/dev/null

mkdir -p "$WORK" "$OUT"
cd "$WORK"

# --- 1) Debian cekirdek paketini bul ve indir -----------------------------
log "Debian cekirdek paketi cozumluyor (linux-image-amd64 -> gercek paket)"
apt-get install -y -qq --no-install-recommends apt-utils >/dev/null || true
apt-get update -qq
DEB_PKG="$(apt-cache depends linux-image-amd64 2>/dev/null \
	| awk '/Depends: linux-image-[0-9]/{print $2; exit}')"
if [ -z "${DEB_PKG:-}" ]; then
	echo "linux-image-amd64 bagimliligi cozulemedi" >&2
	exit 1
fi
log "Debian cekirdek paketi: $DEB_PKG"
rm -f ./*.deb
apt-get download "$DEB_PKG" >/dev/null
DEB_FILE="$(ls linux-image-*.deb 2>/dev/null | head -n1)"
[ -n "$DEB_FILE" ] || { echo "deb indirilemedi" >&2; exit 1; }

# --- 2) /boot/config-* dosyasini cikar ------------------------------------
rm -rf debroot && mkdir debroot
dpkg-deb -x "$DEB_FILE" debroot
BASE_CONFIG="$(find debroot/boot -name 'config-*' | head -n1)"
[ -n "$BASE_CONFIG" ] || { echo "deb icinde config bulunamadi" >&2; exit 1; }
DEB_VER="$(basename "$BASE_CONFIG" | sed 's/^config-//')"
UPSTREAM="$(echo "$DEB_VER" | grep -oE '^[0-9]+\.[0-9]+\.[0-9]+')"
log "Debian surumu: $DEB_VER  ->  upstream kaynak: $UPSTREAM"

# --- 3) upstream kaynak tarball -------------------------------------------
TARBALL="linux-$UPSTREAM.tar.xz"
if [ ! -f "$TARBALL" ]; then
	log "kaynak indiriliyor: $TARBALL"
	wget -q "https://cdn.kernel.org/pub/linux/kernel/v${UPSTREAM%%.*}.x/$TARBALL"
fi
rm -rf "linux-$UPSTREAM"
tar -xf "$TARBALL"
cd "linux-$UPSTREAM"

# --- 4) Debian config + Anka parcacigi ------------------------------------
cp "$BASE_CONFIG" .config
./scripts/kconfig/merge_config.sh -m .config "$FRAGMENT"
make olddefconfig
log "parcacik dogrulamasi:"
grep -E '^CONFIG_ANDROID_BINDER_IPC=|^CONFIG_ANDROID_BINDERFS=|^CONFIG_PSI=' .config \
	|| { echo "binder/PSI ayarlari .config'e girmedi" >&2; exit 1; }

# --- 5) derle ve .deb uret -------------------------------------------------
log "cekirdek derleniyor (-j$JOBS, bu 60-120 dakika surebilir)"
make -j"$JOBS" bindeb-pkg LOCALVERSION=-anka KDEB_PKGVERSION="$UPSTREAM-anka-1" \
	2>&1 | tail -n 40
log "derleme bitti; deb'ler tasinuyor"
cd ..
mkdir -p "$OUT"
mv linux-image-*-anka_*.deb linux-headers-*-anka_*.deb "$OUT/" 2>/dev/null || \
	mv linux-image-*-anka_*.deb "$OUT/"
log "uretilen paketler:"
ls -lh "$OUT"/linux-image-*-anka_*.deb
echo "ANKA_KERNEL_VERSION=$UPSTREAM-anka" > "$OUT/kernel-version.txt"
log "TAMAM"
