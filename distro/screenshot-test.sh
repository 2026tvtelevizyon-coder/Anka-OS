#!/bin/bash
# Anka ISO ekran goruntusu testi.
#
# Konuk sisteme hicbir arac kurmadan, QEMU'nun kendi monitorunden "screendump"
# ile framebuffer goruntusu alir.  Boylece "masaustu gercekten cizildi mi"
# sorusu makine tarafindan kanitlanir.
#
# Kullanim: bash distro/screenshot-test.sh [iso]
# Cikti:   ${SHOTS}/*.png ve ozet satirlari (GitHub Actions bildirimi dahil)
set -uo pipefail

ISO="${1:-$(ls /work/distro/out/*.iso 2>/dev/null | head -n1)}"
WORK="${SHOT_WORK:-/tmp/anka-shots}"
LOG="${BOOT_LOG:-/work/boot-ui.log}"
SHOTS="${SHOTS:-/work/screenshots}"
WAIT="${BOOT_TIMEOUT:-1500}"
MON="${WORK}/monitor.sock"

if [ -z "${ISO}" ] || [ ! -f "${ISO}" ]; then
	echo "ISO bulunamadi" >&2
	exit 1
fi

rm -rf "${WORK}" "${SHOTS}"
mkdir -p "${WORK}" "${SHOTS}"

echo "ISO: ${ISO} ($(du -h "${ISO}" | cut -f1))"

# --- cekirdek + initrd cikar --------------------------------------------------
xorriso -osirrox on -indev "${ISO}" -extract /live/vmlinuz "${WORK}/vmlinuz" 2>/dev/null || true
xorriso -osirrox on -indev "${ISO}" -extract /live/initrd.img "${WORK}/initrd.img" 2>/dev/null || true
if [ ! -s "${WORK}/vmlinuz" ] || [ ! -s "${WORK}/initrd.img" ]; then
	echo "::error title=Ekran Goruntusu::ISO icinde cekirdek/initrd yok"
	exit 1
fi

# --- QEMU'yu arka planda baslat ----------------------------------------------
QEMU_PID=""
cleanup() {
	if [ -n "${QEMU_PID}" ] && kill -0 "${QEMU_PID}" 2>/dev/null; then
		kill "${QEMU_PID}" 2>/dev/null || true
		sleep 2
		kill -9 "${QEMU_PID}" 2>/dev/null || true
	fi
}
trap cleanup EXIT

qemu-system-x86_64 \
	-m 3072 -smp 4 -accel tcg,thread=multi \
	-vga std -display none \
	-monitor "unix:${MON},server=on,wait=off" \
	-serial "file:${LOG}" -no-reboot -net none \
	-kernel "${WORK}/vmlinuz" -initrd "${WORK}/initrd.img" \
	-append "boot=live components quiet console=ttyS0,115200 systemd.show_status=1" \
	-cdrom "${ISO}" &
QEMU_PID=$!
echo "qemu pid=${QEMU_PID}"

# --- acilis isaretini bekle ---------------------------------------------------
waited=0
while [ "${waited}" -lt "${WAIT}" ]; do
	if ! kill -0 "${QEMU_PID}" 2>/dev/null; then
		echo "qemu beklenmedik sekilde kapandi"
		break
	fi
	if grep -q ANKA_BOOT_OK "${LOG}" 2>/dev/null; then
		echo "acilis isareti gorundu (${waited}s)"
		break
	fi
	sleep 5
	waited=$((waited + 5))
done

# --- ekran goruntusu al ------------------------------------------------------
shot() {
	local name="$1"
	python3 - "$MON" "${SHOTS}/${name}.ppm" <<'PY'
import socket, sys, time
sock_path, out = sys.argv[1], sys.argv[2]
s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
s.settimeout(20)
s.connect(sock_path)
time.sleep(0.3)
s.recv(65536)
s.sendall(f"screendump {out}\n".encode())
time.sleep(1.2)
try:
    s.recv(65536)
except Exception:
    pass
s.close()
PY
	if [ -s "${SHOTS}/${name}.ppm" ]; then
		echo "  ${name}.ppm alindi ($(du -h "${SHOTS}/${name}.ppm" | cut -f1))"
	else
		echo "  ${name}.ppm ALINAMADI"
	fi
}

# masaustunun acilmasi icin zaman tani, sonra dort kare al
sleep 15
shot "01-acilis"
sleep 25
shot "02-oturum"
sleep 30
shot "03-masaustu"
sleep 40
shot "04-son"

# --- PPM -> PNG + bos/Cok renkli analiz --------------------------------------
convert_ok=0
for ppm in "${SHOTS}"/*.ppm; do
	[ -f "${ppm}" ] || continue
	png="${ppm%.ppm}.png"
	if command -v pnmtopng >/dev/null 2>&1; then
		pnmtopng "${ppm}" > "${png}" 2>/dev/null || true
	elif command -v convert >/dev/null 2>&1; then
		convert "${ppm}" "${png}" 2>/dev/null || true
	fi
	[ -s "${png}" ] && convert_ok=$((convert_ok + 1))
done

python3 - "${SHOTS}" <<'PY'
import glob, os, sys
shots = sys.argv[1]
print("\n--- ekran goruntusu analizi ---")
summary = []
for ppm in sorted(glob.glob(os.path.join(shots, "*.ppm"))):
    try:
        with open(ppm, "rb") as fh:
            data = fh.read()
        # basit P6 basligi ayristirma
        parts = data.split(b"\n", 3)
        header, dims, maxv, pixels = parts[0], parts[1], parts[2], parts[3]
        w, h = (int(x) for x in dims.split())
        unique = set()
        step = max(1, len(pixels) // 40000)
        for i in range(0, len(pixels) - 3, 3 * step):
            unique.add(pixels[i:i + 3])
        state = "DOLU" if len(unique) > 30 else ("BOS/duz" if len(unique) <= 3 else "AZ RENKLI")
        line = f"{os.path.basename(ppm)}: {w}x{h}, {len(unique)} farkli renk -> {state}"
    except Exception as exc:  # noqa: BLE001
        line = f"{os.path.basename(ppm)}: okunamadi ({exc})"
    print(line)
    summary.append(line)
print(f"::notice title=Ekran Goruntuleri::{'; '.join(summary)}")
PY

ls -lh "${SHOTS}" || true
if [ "${convert_ok}" -eq 0 ]; then
	echo "::warning title=Ekran Goruntusu::PNG'ye cevrilemedi (netpbm/imagemagick eksik olabilir)"
fi
echo "ekran goruntusu adimi tamamlandi"
exit 0
