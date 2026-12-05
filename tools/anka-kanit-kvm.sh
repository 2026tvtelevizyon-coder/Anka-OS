#!/usr/bin/env bash
# Anka-OS Faz D kanit kosusu -- KVM'li GERCEK makine surumu.
#
# Neden bu betik var: GitHub Actions kosucularinda KVM YOK (yalnizca TCG
# yazilim emulasyonu). Waydroid/Android boot'u TCG uzerinde stokastik bicimde
# kirilgan (vold reboot_on_failure, surfaceflinger HIDL abort, init yeniden
# boot'u -- kosu 31-42 gunlugu). KVM'de ayni zincir dakikalar icinde ve
# guvenilir bicimde calisir; ekran goruntusu kaniti icin dogru ortam
# kullanıcının KVM'li makinesidir.
#
# Kullanim:
#   sudo apt install qemu-system-x86 qemu-utils netpbm   # bir kez
#   bash tools/anka-kanit-kvm.sh [iso-yolu]
#     iso-yolu verilmezse en guncel yayin ISO'su indirilir (gh veya curl).
#
# Cikti: ./kanit-sonuc/ dizininde
#   03-apk-kanit.png        : host (Anka masaustu + Android yuzeyi) goruntusu
#   04-android-ekran.png    : Android'in KENDI framebuffer'i (NewPipe ekranda)
#   kanit.log               : tum ANKA_APKPROOF marker'lari
set -u
ISO="${1:-}"
OUT=kanit-sonuc
mkdir -p "$OUT"
MEM="${ANKA_MEM:-8192}"
SMP="${ANKA_SMP:-4}"
BEKLE="${ANKA_BEKLE:-2700}"   # KVM'de boot genelde 3-8 dk; 45 dk pay

command -v qemu-system-x86_64 >/dev/null || { echo "HATA: qemu-system-x86_64 yok (sudo apt install qemu-system-x86)"; exit 1; }
[ -e /dev/kvm ] || { echo "HATA: /dev/kvm yok -- bu betik KVM gerektirir (TCG degil). Sanal makine icinde calistirmayin."; exit 1; }

# --- ISO ---------------------------------------------------------------------
if [ -z "$ISO" ]; then
	ISO="$OUT/anka-live.iso"
	if command -v gh >/dev/null 2>&1; then
		URL=$(gh api repos/2026tvtelevizyon-coder/Anka-OS/releases/latest --jq '.assets[] | select(.name|test("iso")) | .browser_download_url' | head -n1)
	else
		URL=$(curl -s https://api.github.com/repos/2026tvtelevizyon-coder/Anka-OS/releases/latest | grep -o 'https://.*\.iso"' | head -n1 | tr -d '"')
	fi
	[ -n "${URL:-}" ] || { echo "HATA: ISO indirme baglantisi alinamadi; iso yolunu arguman olarak verin."; exit 1; }
	echo "ISO indiriliyor: $URL"
	curl -L -o "$ISO" "$URL" || { echo "HATA: ISO indirilemedi"; exit 1; }
fi
[ -f "$ISO" ] || { echo "HATA: ISO bulunamadi: $ISO"; exit 1; }

# --- ISO'dan cekirdek/initrd (ui-test.sh ile ayni yontem) ----------------------
command -v xorriso >/dev/null || { echo "HATA: xorriso yok (sudo apt install xorriso)"; exit 1; }
xorriso -osirrox on -indev "$ISO" -extract /live/vmlinuz "$OUT/vmlinuz" >/dev/null 2>&1
xorriso -osirrox on -indev "$ISO" -extract /live/initrd.img "$OUT/initrd.img" >/dev/null 2>&1
[ -s "$OUT/vmlinuz" ] && [ -s "$OUT/initrd.img" ] || { echo "HATA: ISO'dan vmlinuz/initrd cikarilamadi"; exit 1; }

# --- disk + monitor + serial --------------------------------------------------
DATA="$OUT/veri.qcow2"
[ -f "$DATA" ] || qemu-img create -f qcow2 "$DATA" 24G >/dev/null
LOG="$OUT/kanit.log"; MARK="$OUT/kanit-mark.log"; MON="$OUT/mon.sock"
rm -f "$LOG" "$MARK" "$MON"

qemu_baslat() {
	qemu-system-x86_64 \
		-enable-kvm -cpu host -m "$MEM" -smp "$SMP" \
		-kernel "$OUT/vmlinuz" -initrd "$OUT/initrd.img" \
		-drive file="$ISO",media=cdrom,if=virtio \
		-drive file="$DATA",format=qcow2,if=virtio \
		-netdev user,id=n0 -device virtio-net-pci,netdev=n0 \
		-monitor unix:"$MON",server,nowait \
		-serial file:"$LOG" -serial file:"$MARK" \
		-no-reboot "$@" \
		-append "boot=live components quiet console=ttyS0,115200 anka.apkproof=1" \
		>/dev/null 2>&1 &
	QEMU_PID=$!
}
# KVM'de GL yolu gereksiz; std VGA + monitor screendump yeterli ve sade.
qemu_baslat -vga std -display none
echo "qemu pid=$QEMU_PID (KVM). Kanit bekleniyor (en fazla ${BEKLE}s)..."

# --- kanit marker'ini bekle ----------------------------------------------------
S=0
while [ "$S" -lt "$BEKLE" ]; do
	if ! kill -0 "$QEMU_PID" 2>/dev/null; then echo "qemu erken cikti (${S}s)"; break; fi
	if grep -aq "ANKA_APKPROOF: done\|ANKA_APKPROOF: fail" "$LOG" "$MARK" 2>/dev/null; then
		echo "kanit tamamlandi (${S}s)"; break
	fi
	sleep 10; S=$((S + 10))
done
grep -a "ANKA_APKPROOF:" "$LOG" "$MARK" 2>/dev/null | tail -n 14 | sed 's/^/KANIT| /'

# --- ekran goruntuleri (monitor screendump) ------------------------------------
shot() {
	python3 - "$MON" "$OUT/$1.ppm" <<'PY'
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
	if [ -s "$OUT/$1.ppm" ] && command -v pnmtopng >/dev/null 2>&1; then
		pnmtopng "$OUT/$1.ppm" > "$OUT/$1.png" 2>/dev/null || true
		echo "  $1.png alindi"
	fi
}
sleep 5
shot 01-masaustu
sleep 10
shot 03-apk-kanit

# --- Android framebuffer goruntusunu log kanalindan coz -------------------------
cat "$LOG" "$MARK" 2>/dev/null | awk '/ANDROID EKRAN B64 BASLA/{f=1;next} /ANDROID EKRAN B64 SON/{f=0} f' \
	| tr -d '\r\n ' > "$OUT/04-android-ekran.b64"
if [ -s "$OUT/04-android-ekran.b64" ] && [ "$(wc -c < "$OUT/04-android-ekran.b64")" -gt 1000 ]; then
	base64 -d "$OUT/04-android-ekran.b64" > "$OUT/04-android-ekran.png" 2>/dev/null \
		&& echo "  04-android-ekran.png alindi (Android framebuffer, NewPipe ekranda)"
fi

kill "$QEMU_PID" 2>/dev/null || true
echo
echo "SONUC: $OUT/ dizininde:"; ls -l "$OUT" | sed 's/^/  /'
echo "Kanıt satırları: $OUT/kanit.log  (pencere=var ve 04-android-ekran.png varsa Faz D gorsel olarak kanitlanmistir)"
