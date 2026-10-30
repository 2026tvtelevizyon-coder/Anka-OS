#!/bin/bash
# Anka ISO arayuz testi: QEMU icinde acilis + seri konsoldan tani + ekran goruntusu
#
#   1) ISO'daki cekirdek/initrd ile QEMU baslatilir (grafik + seri konsol)
#   2) Seri konsoldan oturum acilip tanı komutlari calistirilir (distro/probe.cmds)
#   3) QEMU monitorunden screendump ile framebuffer goruntusu alinir
#   4) Ozet GitHub Actions bildirimi olarak yazilir
#
# Kullanim: bash distro/ui-test.sh [iso]
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ISO="${1:-$(ls /work/distro/out/*.iso 2>/dev/null | head -n1)}"
WORK="${UI_WORK:-/tmp/anka-ui}"
LOG="${BOOT_LOG:-/work/boot-ui.log}"
SHOTS="${SHOTS:-/work/screenshots}"
WAIT="${BOOT_TIMEOUT:-1200}"
SER="${WORK}/serial.sock"
MON="${WORK}/monitor.sock"

[ -n "${ISO}" ] && [ -f "${ISO}" ] || { echo "ISO bulunamadi" >&2; exit 1; }

rm -rf "${WORK}" "${SHOTS}"
mkdir -p "${WORK}" "${SHOTS}"

echo "ISO: ${ISO} ($(du -h "${ISO}" | cut -f1))"
xorriso -osirrox on -indev "${ISO}" -extract /live/vmlinuz "${WORK}/vmlinuz" 2>/dev/null
xorriso -osirrox on -indev "${ISO}" -extract /live/initrd.img "${WORK}/initrd.img" 2>/dev/null
[ -s "${WORK}/vmlinuz" ] || { echo "::error title=UI Testi::cekirdek cikarilamadi"; exit 1; }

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
	-serial "unix:${SER},server=on,wait=off" \
	-no-reboot -net none \
	-kernel "${WORK}/vmlinuz" -initrd "${WORK}/initrd.img" \
	-append "boot=live components quiet console=ttyS0,115200 systemd.show_status=1" \
	-cdrom "${ISO}" &
QEMU_PID=$!

echo "--- konukta oturum acilip tanı calistiriliyor (uzun surebilir)"
# seri konsolu okuyup komutlari calistiran istemci; ciktiyi da dosyaya yazar
python3 "${HERE}/guest-serial.py" \
	--socket "${SER}" \
	--commands-file "${HERE}/probe.cmds" \
	--boot-timeout "${WAIT}" \
	--transcript "${WORK}/serial-transcript.txt" 2>&1 | tee "${WORK}/probe-out.txt"
probe_status=${PIPESTATUS[0]}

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
time.sleep(1.5)
try:
    s.recv(65536)
except Exception:
    pass
s.close()
PY
}

echo "--- ekran goruntuleri"
shot "01-tani-sonrasi"
sleep 20
shot "02-bekleme"

# PPM -> PNG (netpbm varsa)
for ppm in "${SHOTS}"/*.ppm; do
	[ -f "${ppm}" ] || continue
	if command -v pnmtopng >/dev/null 2>&1; then
		pnmtopng "${ppm}" > "${ppm%.ppm}.png" 2>/dev/null || true
	fi
done

python3 - "${SHOTS}" <<'PY'
import glob, os, sys
shots = sys.argv[1]
print("\n--- ekran analizi ---")
summary = []
for ppm in sorted(glob.glob(os.path.join(shots, "*.ppm"))):
    try:
        data = open(ppm, "rb").read()
        header, dims, _maxv, pixels = data.split(b"\n", 3)
        w, h = (int(x) for x in dims.split())
        unique = set()
        step = max(1, len(pixels) // 60000)
        for i in range(0, len(pixels) - 3, 3 * step):
            unique.add(pixels[i:i + 3])
        state = "DOLU" if len(unique) > 30 else ("BOS" if len(unique) <= 3 else "AZ RENKLI")
        line = f"{os.path.basename(ppm)}: {w}x{h} {len(unique)} renk -> {state}"
    except Exception as exc:  # noqa: BLE001
        line = f"{os.path.basename(ppm)}: okunamadi ({exc})"
    print(line)
    summary.append(line)
print(f"::notice title=Ekran Analizi::{'; '.join(summary)}")
PY

if [ -f "${WORK}/probe-out.txt" ]; then
	head -c 1200 "${WORK}/probe-out.txt" | tr '\n' ' ' > "${WORK}/probe-head.txt" || true
	echo "::notice title=Konuk Tani (ilk)::$(cat "${WORK}/probe-head.txt")"
fi
echo "tani durumu: ${probe_status}"
exit 0
