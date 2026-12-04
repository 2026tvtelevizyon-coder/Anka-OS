#!/bin/bash
# Anka ISO arayuz testi: acilis + konuk tanisi + ekran goruntusu
#
# Konuk sisteme hicbir arac kurulmadan:
#   1) ISO'daki cekirdek/initrd ile QEMU baslatilir (grafik + seri konsol)
#   2) Konuktaki anka-boot-diag.service durumu "ANKA_DIAG:" satirlari olarak yazar
#   3) QEMU monitorunden screendump ile framebuffer goruntusu alinir
#   4) Tum bulgular GitHub Actions bildirimleri olarak ozetlenir
#
# Kullanim: bash distro/ui-test.sh [iso]
set -uo pipefail

ISO="${1:-$(ls /work/distro/out/*.iso 2>/dev/null | head -n1)}"
WORK="${UI_WORK:-/tmp/anka-ui}"
LOG="${BOOT_LOG:-/work/boot-ui.log}"
# Ikinci seri kanal: konuk /dev/ttyS1 -> kanit betiginin OZEL cikti yolu
MARK="${BOOT_MARK:-/work/boot-mark.log}"
SHOTS="${SHOTS:-/work/screenshots}"
WAIT="${BOOT_TIMEOUT:-1500}"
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

# APK kanit kipi: konukta ag (user NAT) + anka.apkproof=1 + daha cok RAM
NET_ARGS="-net none"
MEM=3072
DISK_ARGS=""
CPU_ARGS=""
APPEND="boot=live components quiet console=ttyS0,115200 systemd.show_status=1"
if [ "${APK_PROOF:-0}" = "1" ]; then
	NET_ARGS="-netdev user,id=n0 -device virtio-net-pci,netdev=n0"
	MEM=8192
	# QEMU'nun varsayilan sanal CPU'su (qemu64) SSSE3/SSE4.2 SUNMAZ. Waydroid
	# tools/helpers/arch.py icinde bu ikisini /proc/cpuinfo'dan denetler:
	#   ssse3 yok  -> ValueError "x86/x86_64 CPU must support SSSE3!"
	#   sse4_2 yok -> x86_64 yerine 32-bit "x86" imajina duser
	# Bu yuzden TCG'nin destekledigi tum ozellikleri acan "-cpu max" sart.
	CPU_ARGS="-cpu max"
	APPEND="${APPEND} anka.apkproof=1"
	# Waydroid imaji (~847 MB zip, acilinca ~2 GB system.img) tmpfs'e sigmaz;
	# konuga gercek bir veri diski takiyoruz. Konukta /var/lib/waydroid'e
	# baglanir (bkz. /etc/systemd/system/var-lib-waydroid.mount).
	# Disk, konteynerin overlay /tmp'sinde DEGIL /work (baglanan depo) altinda
	# buyusun; aksi halde docker overlay ust katmani tikanir.
	DATA_DIR="${DATA_DIR:-/work/distro/out}"
	mkdir -p "${DATA_DIR}" 2>/dev/null || DATA_DIR="${WORK}"
	rm -f "${DATA_DIR}/waydroid-data.qcow2" "${DATA_DIR}/waydroid-data.raw" 2>/dev/null || true
	DATA_DISK="${DATA_DIR}/waydroid-data.qcow2"
	if command -v qemu-img >/dev/null 2>&1; then
		qemu-img create -q -f qcow2 "${DATA_DISK}" 24G >/dev/null 2>&1 \
			&& DISK_ARGS="-drive file=${DATA_DISK},format=qcow2,if=virtio"
	else
		# qemu-img yoksa seyrek (sparse) ham dosya; ayni sekilde calisir
		truncate -s 24G "${DATA_DIR}/waydroid-data.raw" 2>/dev/null \
			&& DISK_ARGS="-drive file=${DATA_DIR}/waydroid-data.raw,format=raw,if=virtio"
	fi
	echo "APK KANIT KIP: ag acik, cmdline anka.apkproof=1, RAM=${MEM}, veri diski=${DISK_ARGS:-YOK}"
fi

qemu_baslat() {
	# $1 = grafik/goruntu argumanlari
	qemu-system-x86_64 \
		-m "${MEM}" -smp 4 -accel tcg,thread=multi ${CPU_ARGS} \
		$1 \
		-monitor "unix:${MON},server=on,wait=off" \
		-serial "file:${LOG}" -serial "file:${MARK}" -no-reboot ${NET_ARGS} ${DISK_ARGS} \
		-kernel "${WORK}/vmlinuz" -initrd "${WORK}/initrd.img" \
		-append "${APPEND}" \
		-cdrom "${ISO}" &
	QEMU_PID=$!
}

# Android'in acilabilmesi icin GL yetenegi sart. '-vga std' hic DRI render
# dugumu (/dev/dri/renderD128) saglamaz; Waydroid o zaman ro.hardware.egl=mesa
# secip SurfaceFlinger'i cokme dongusune sokar ve sys.boot_completed hic 1
# olmaz. 'virtio-vga-gl + egl-headless' konukta render dugumu olusturur ve
# monitor 'screendump' da egl-headless ile calismaya devam eder.
# QEMU bu ayagi kabul etmezse (virglrenderer/egl yok) '-vga std -display none'
# yedegine dusulur; o durumda kanit betigi yazilimla islemeye (swiftshader)
# yonelir.
qemu_baslat "-device virtio-vga-gl -display egl-headless"
sleep 20
if kill -0 "${QEMU_PID}" 2>/dev/null; then
	echo "qemu GL kipi kabul edildi (virtio-vga-gl + egl-headless)"
else
	echo "qemu GL kipi BASARISIZ -> '-vga std -display none' yedegi"
	rm -f "${MON}" 2>/dev/null || true
	qemu_baslat "-vga std -display none"
fi
echo "qemu pid=${QEMU_PID}"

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
	if [ -s "${SHOTS}/${name}.ppm" ]; then
		echo "  ${name}.ppm alindi"
	else
		echo "  ${name}.ppm ALINAMADI"
	fi
}

# --- taninin tamamlanmasini bekle -------------------------------------------
waited=0
while [ "${waited}" -lt "${WAIT}" ]; do
	kill -0 "${QEMU_PID}" 2>/dev/null || { echo "qemu kapandi"; break; }
	if grep -q "ANKA_DIAG: diag_done" "${LOG}" 2>/dev/null; then
		echo "tanı tamamlandi (${waited}s)"
		break
	fi
	if grep -q "ANKA_BOOT_OK" "${LOG}" 2>/dev/null && [ "${waited}" -gt 600 ]; then
		break
	fi
	sleep 10
	waited=$((waited + 10))
done

# --- kabugun cizilmesini bekle (GTK ilk kare TCG'de gecikebilir) -------------
waited2=0
while [ "${waited2}" -lt 300 ]; do
	kill -0 "${QEMU_PID}" 2>/dev/null || break
	if grep -q "ANKA_SHELL_UI: ready" "${LOG}" 2>/dev/null; then
		echo "kabuk hazir (${waited2}s ek bekleme)"
		break
	fi
	if grep -q "ANKA_DIAG2: done" "${LOG}" 2>/dev/null && [ "${waited2}" -ge 60 ]; then
		echo "diag2 tamamlandi, kabuk isareti yok (${waited2}s)"
		break
	fi
	sleep 10
	waited2=$((waited2 + 10))
done
sleep 10

# --- APK kaniti beklemesi (yalnizca kanit kipi) ------------------------------
if [ "${APK_PROOF:-0}" = "1" ]; then
	pw=0
	PW_MAX="${PROOF_WAIT:-5400}"
	while [ "${pw}" -lt "${PW_MAX}" ]; do
		kill -0 "${QEMU_PID}" 2>/dev/null || { echo "qemu kapandi (kanit)"; break; }
		if grep -qE "ANKA_APKPROOF: (done|fail)" "${LOG}" "${MARK}" 2>/dev/null; then
			echo "apk kaniti isareti geldi (${pw}s)"
			break
		fi
		sleep 15
		pw=$((pw + 15))
	done
	sleep 10
	# ttyS1 kanalini ana loga ekle: workflow annotation + b64 bundan okur
	if [ -s "${MARK}" ]; then
		{ echo; echo "---- ANKA MARK KANALI (ttyS1) ----"; cat "${MARK}"; } >> "${LOG}" 2>/dev/null || true
	fi
	grep -a "ANKA_APKPROOF" "${LOG}" 2>/dev/null | tail -n 12 | sed 's/^/KANIT| /'
fi

# --- ekran goruntuleri -------------------------------------------------------
echo "--- ekran goruntuleri"
shot "01-masaustu"
sleep 20
shot "02-bekleme"
if [ "${APK_PROOF:-0}" = "1" ]; then
	sleep 10
	shot "03-apk-kanit"
fi

# --- PPM -> PNG + analiz -----------------------------------------------------
for ppm in "${SHOTS}"/*.ppm; do
	[ -f "${ppm}" ] || continue
	pnmtopng "${ppm}" > "${ppm%.ppm}.png" 2>/dev/null || true
done

# kucuk PNG surumleri (base64 parcalari en sonda gonderilir)
for ppm in "${SHOTS}"/*.ppm; do
	[ -f "${ppm}" ] || continue
	base="${ppm%.ppm}"
	if command -v pamscale >/dev/null 2>&1; then
		pamscale -width 640 "${ppm}" 2>/dev/null | pnmtopng > "${base}-kucuk.png" 2>/dev/null || true
	fi
done

python3 - "${SHOTS}" "${LOG}" <<'PY'
import glob, os, sys, re
shots, log = sys.argv[1], sys.argv[2]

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
        left_half = pixels[: len(pixels) // 2]
        top_colors = len(set(left_half[:: max(1, len(left_half) // 2000)]))
        state = "DOLU" if len(unique) > 200 else ("AZ RENKLI" if len(unique) > 3 else "BOS")
        line = f"{os.path.basename(ppm)}: {w}x{h} {len(unique)} renk (sol yarı {top_colors}) -> {state}"
    except Exception as exc:  # noqa: BLE001
        line = f"{os.path.basename(ppm)}: okunamadi ({exc})"
    print(line)
    summary.append(line)
print(f"::notice title=Ekran Analizi::{'; '.join(summary)}")

# ASCII onizleme: duzen hakkinda hizli fikir verir
RAMP = " .:-=+*#%@"
for ppm in sorted(glob.glob(os.path.join(shots, "*.ppm"))):
    try:
        data = open(ppm, "rb").read()
        _h, dims, _m, pixels = data.split(b"\n", 3)
        w, h = (int(x) for x in dims.split())
        cols, rows = 78, 26
        lines = []
        for ry in range(rows):
            y = int(ry * h / rows)
            row = []
            for rx in range(cols):
                x = int(rx * w / cols)
                off = (y * w + x) * 3
                r, g, b = pixels[off], pixels[off + 1], pixels[off + 2]
                lum = (r * 299 + g * 587 + b * 114) // 1000
                row.append(RAMP[min(len(RAMP) - 1, lum * len(RAMP) // 256)])
            lines.append("".join(row))
        print(f"\n[{os.path.basename(ppm)}] onizleme:")
        print("\n".join(lines))
    except Exception as exc:  # noqa: BLE001
        print(f"onizleme alinamadi: {exc}")

print("\n--- konuk tanisi ---")
diag = []
try:
    with open(log, encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            line = raw.strip()
            if "ANKA_DIAG:" in line:
                value = line.split("ANKA_DIAG:", 1)[1].strip()
                diag.append(value)
                print(f"  {value}")
except OSError as exc:
    print(f"  gunluk okunamadi: {exc}")

diag_text = " | ".join(diag)
for idx in range(0, len(diag_text), 3400):
    print(f"::notice title=Konuk Tani {idx // 3400 + 1}::{diag_text[idx:idx + 3400]}")

if not diag:
    print("::warning title=Konuk Tani::ANKA_DIAG satiri bulunamadi - gunluk kuyrugu asagida")
    try:
        with open(log, encoding="utf-8", errors="replace") as fh:
            tail = [l.rstrip() for l in fh.readlines()[-60:]]
        chunk = " | ".join(tail)[-1400:]
        print(f"::error title=Acilis Gunlugu::{chunk}")
    except OSError as exc:
        print(f"::error title=Acilis Gunlugu::okunamadi: {exc}")
else:
    session = next((d for d in diag if d.startswith("session_log=")), "")
    if session:
        print(f"::notice title=Oturum Gunlugu::{session[:1400]}")

# kabuk gercekten cizildi mi? (ANKA_SHELL_UI / ANKA_DIAG2 satirlari)
shell_lines = []
try:
    with open(log, encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            if ("ANKA_SHELL_UI:" in raw or "ANKA_DIAG2:" in raw
                    or "ANKA_SHELL_CRASH:" in raw):
                shell_lines.append(raw.strip())
except OSError as exc:
    print(f"  kabuk gunlugu okunamadi: {exc}")
if shell_lines:
    text = " | ".join(shell_lines)
    for idx in range(0, len(text), 3400):
        print(f"::notice title=Kabuk Durumu {idx // 3400 + 1}::{text[idx:idx + 3400]}")
    for line in shell_lines[:40]:
        print(f"  {line}")
else:
    print("::warning title=Kabuk Durumu::ANKA_SHELL_UI/ANKA_DIAG2 satiri yok - kabuk hic cizilmemis olabilir")
PY

# --- base64 parcalari (en sonda: tanilar adim olse bile zaten gitmis olur) ---
for kucuk in "${SHOTS}"/*-kucuk.png; do
	[ -f "${kucuk}" ] || continue
	b64=$(base64 -w0 "${kucuk}" 2>/dev/null) || continue
	total=$(( (${#b64} + 2999) / 3000 ))
	i=0
	while [ "${i}" -lt "${total}" ]; do
		chunk=$(printf '%s' "${b64}" | cut -c $((i*3000+1))-$((i*3000+3000)))
		echo "::notice title=Ekran Base64 $(basename "${kucuk}" .png) $((i+1))/${total}::${chunk}" || true
		i=$((i+1))
	done
done

echo "--- gunluk: ${LOG}"
grep -c "ANKA_DIAG" "${LOG}" 2>/dev/null || true
exit 0
