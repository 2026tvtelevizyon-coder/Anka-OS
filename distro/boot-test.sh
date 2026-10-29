#!/bin/bash
# Anka ISO acilis testi - Debian konteyneri icinde calisir.
#
# Kullanim: bash distro/boot-test.sh [iso-yolu]
# Basarili sayilir: sistem acilir ve /etc/systemd/system/anka-boot-marker.service
# seri konsola ANKA_BOOT_OK yazar.
set -uo pipefail

ISO="${1:-$(ls /work/distro/out/*.iso 2>/dev/null | head -n1)}"
LOG="${BOOT_LOG:-/work/boot.log}"
WAIT="${BOOT_TIMEOUT:-1200}"

if [ -z "${ISO}" ] || [ ! -f "${ISO}" ]; then
	echo "ISO bulunamadi" >&2
	exit 1
fi

echo "test edilen ISO: ${ISO} ($(du -h "${ISO}" | cut -f1))"

# Yazilim emulasyonu (TCG): KVM olmayan ortamlar icin tek secenek.
timeout "${WAIT}" qemu-system-x86_64 \
	-m 3072 -smp 4 -accel tcg,thread=multi \
	-display none -serial stdio -no-reboot -net none \
	-boot order=d -cdrom "${ISO}" > "${LOG}" 2>&1 || true

lines=$(wc -l < "${LOG}")
kernel=$(grep -c "Linux version" "${LOG}")
systemd=$(grep -c "systemd\[1\]" "${LOG}")
ok=$(grep -c "ANKA_BOOT_OK" "${LOG}")
last=$(tail -n 1 "${LOG}" | tr -s ' ' | cut -c1-300)
first=$(head -n 8 "${LOG}" | tr '\n' ' ' | tr -s ' ' | cut -c1-600)

echo "gunluk: ${LOG} (${lines} satir)"
echo "kernel=${kernel} systemd=${systemd} isaret=${ok}"
echo "::notice title=Acilis Verisi::satir=${lines} kernel=${kernel} systemd=${systemd} isaret=${ok} son=${last}"
echo "::notice title=Acilis Baslangici::${first}"

if [ "${ok}" -gt 0 ]; then
	echo "::notice title=Acilis Testi::basarili - ANKA_BOOT_OK goruldu"
	echo "ACILIS TESTI BASARILI"
	exit 0
fi

echo "::error title=Acilis Testi::basarisiz - son satirlar: $(tail -n 3 "${LOG}" | tr '\n' ' ' | tr -s ' ' | cut -c1-600)"
echo "ACILIS TESTI BASARISIZ"
tail -n 40 "${LOG}"
exit 1
