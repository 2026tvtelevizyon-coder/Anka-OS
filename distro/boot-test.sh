#!/bin/bash
# Anka ISO acilis testi - Debian konteyneri icinde calisir.
#
# Iki asama:
#   1) Yapisal kontrol: ISO icinde BIOS (isolinux) ve UEFI (EFI/BOOT) yukleyicileri var mi
#   2) Gercek acilis: ISO'daki cekirdek + initrd ile live-boot baslatilir ve
#      anka-boot-marker.service'in seri konsola ANKA_BOOT_OK yazmasi beklenir.
#
# Yukleyici menusu (isolinux/GRUB) VGA'ya cizdigi icin seri konsolda gorunmez;
# bu yuzden yukleyici varligi yapisal olarak dogrulanir, cekirdek yolu ise
# gercekten calistirilir.
#
# Kullanim: bash distro/boot-test.sh [iso]
set -uo pipefail

ISO="${1:-$(ls /work/distro/out/*.iso 2>/dev/null | head -n1)}"
WORK="${BOOT_WORK:-/tmp/anka-boot}"
LOG="${BOOT_LOG:-/work/boot.log}"
WAIT="${BOOT_TIMEOUT:-1200}"

if [ -z "${ISO}" ] || [ ! -f "${ISO}" ]; then
	echo "ISO bulunamadi" >&2
	exit 1
fi

echo "test edilen ISO: ${ISO} ($(du -h "${ISO}" | cut -f1))"
rm -rf "${WORK}" && mkdir -p "${WORK}"

# --- 1) yapisal: yukleyiciler -------------------------------------------------
echo "--- yukleyici dosyalari"
xorriso -indev "${ISO}" -find / -maxdepth 4 2>/dev/null > "${WORK}/iso-tree.txt" || true
boot_ok=0
# live-build surumune gore yollar degisebilir: her bilesen icin alternatifler
check_any() {
	label="$1"; shift
	for f in "$@"; do
		if grep -qi "^${f}$" "${WORK}/iso-tree.txt"; then
			echo "  var: ${f} (${label})"
			return 0
		fi
	done
	echo "  YOK: ${label} (${*})"
	boot_ok=1
	return 1
}
check_any "BIOS yukleyici" /isolinux/isolinux.bin /boot/isolinux/isolinux.bin
check_any "BIOS menu" /isolinux/ldlinux.c32 /isolinux/vesamenu.c32 /isolinux/menu.c32
check_any "UEFI yukleyici" /efi/boot/bootx64.efi /EFI/BOOT/BOOTX64.EFI /efi.img /boot/grub/efi.img
check_any "cekirdek" /live/vmlinuz /live/vmlinuz-*
count_isolinux=$(grep -ci "isolinux" "${WORK}/iso-tree.txt" || true)
count_efi=$(grep -ci "efi/boot" "${WORK}/iso-tree.txt" || true)
echo "::notice title=Yukleyici::isolinux_satir=${count_isolinux} efi_satir=${count_efi} eksik=${boot_ok}"

# --- cekirdek ve initrd -------------------------------------------------------
xorriso -osirrox on -indev "${ISO}" -extract /live/vmlinuz "${WORK}/vmlinuz" 2>/dev/null || true
xorriso -osirrox on -indev "${ISO}" -extract /live/initrd.img "${WORK}/initrd.img" 2>/dev/null || true
if [ ! -s "${WORK}/vmlinuz" ] || [ ! -s "${WORK}/initrd.img" ]; then
	echo "::error title=Acilis Testi::ISO icinde /live/vmlinuz veya /live/initrd.img yok"
	exit 1
fi
echo "cekirdek: $(du -h "${WORK}/vmlinuz" | cut -f1)  initrd: $(du -h "${WORK}/initrd.img" | cut -f1)"

# --- 2) gercek acilis ---------------------------------------------------------
: > "${LOG}"
timeout "${WAIT}" qemu-system-x86_64 \
	-m 3072 -smp 4 -accel tcg,thread=multi \
	-display none -serial stdio -no-reboot -net none \
	-kernel "${WORK}/vmlinuz" -initrd "${WORK}/initrd.img" \
	-append "boot=live components quiet console=ttyS0,115200 systemd.show_status=1" \
	-cdrom "${ISO}" > "${LOG}" 2>&1 || true

lines=$(wc -l < "${LOG}")
kernel=$(grep -c "Linux version" "${LOG}" || true)
systemd=$(grep -c "systemd\[1\]" "${LOG}" || true)
ok=$(grep -c "ANKA_BOOT_OK" "${LOG}" || true)
last=$(tail -n 1 "${LOG}" | tr -s ' ' | cut -c1-300)
first=$(head -n 6 "${LOG}" | tr '\n' ' ' | tr -s ' ' | cut -c1-600)

echo "gunluk: ${LOG} (${lines} satir)"
echo "kernel=${kernel} systemd=${systemd} isaret=${ok}"
echo "::notice title=Acilis Verisi::satir=${lines} kernel=${kernel} systemd=${systemd} isaret=${ok} son=${last}"
echo "::notice title=Acilis Baslangici::${first}"

if [ "${ok}" -gt 0 ]; then
	echo "::notice title=Acilis Testi::basarili - ANKA_BOOT_OK goruldu"
	echo "ACILIS TESTI BASARILI"
	exit 0
fi

echo "::error title=Acilis Testi::basarisiz - son satirlar: $(tail -n 3 "${LOG}" | tr '\n' ' ' | tr -s ' ' | cut -c1-500)"
echo "ACILIS TESTI BASARISIZ"
tail -n 30 "${LOG}"
exit 1
