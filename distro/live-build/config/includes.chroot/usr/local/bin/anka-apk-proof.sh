#!/bin/bash
# Anka OS APK calistirma kaniti (Faz D) - yalnizca CI kanit kosusu icin.
# cmdline'de anka.apkproof=1 yoksa hicbir sey yapmaz.
# Akis: ag bekla -> APK indir -> waydroid init -> session -> app install
#       -> app list -> launch. Her adim seri konsola ANKA_APKPROOF yazir.
set -u
OUT=/dev/console
emit() { echo "ANKA_APKPROOF: $*" > "$OUT" 2>/dev/null || true; }

grep -q anka.apkproof=1 /proc/cmdline 2>/dev/null || exit 0

# Kendini guncelle: ISO'daki kopya eski olsa bile daldaki guncel betigi
# konukta indirip onunla devam et (ISO yeniden derlemeyi beklemeyiz).
if [ "${PROOF_LIVE:-0}" != "1" ]; then
	SELF="https://raw.githubusercontent.com/2026tvtelevizyon-coder/Anka-OS/arena/e12108ea-anka-os/distro/live-build/config/includes.chroot/usr/local/bin/anka-apk-proof.sh"
	if wget -q -T 20 -O /tmp/anka-apk-proof-live.sh "$SELF" 2>/dev/null && [ -s /tmp/anka-apk-proof-live.sh ]; then
		chmod +x /tmp/anka-apk-proof-live.sh
		echo "ANKA_APKPROOF: live_betik=indirildi" > "$OUT" 2>/dev/null || true
		PROOF_LIVE=1 exec /tmp/anka-apk-proof-live.sh
	fi
	echo "ANKA_APKPROOF: live_betik=yok ISO kopyasiyla devam" > "$OUT" 2>/dev/null || true
fi

emit "start uid=$(id -u) wayland=${WAYLAND_DISPLAY:-yok}"

APK_URL="https://github.com/TeamNewPipe/NewPipe/releases/download/v0.27.2/NewPipe_v0.27.2.apk"
APK=/tmp/proof-app.apk
LOGD=/var/log/anka-apk-proof.log
: > "$LOGD" 2>/dev/null || LOGD=/tmp/anka-apk-proof.log

command -v waydroid >/dev/null 2>&1 || { emit "fail waydroid komutu yok"; exit 1; }

# 0) ag (user-mode NAT) hazir olana kadar bekle
net=yok
for _ in $(seq 1 30); do
	if getent hosts github.com >/dev/null 2>&1; then net=var; break; fi
	sleep 2
done
emit "net=$net"
[ "$net" = "var" ] || { emit "fail ag yok"; exit 1; }

# 1) test APK'sini indir (~30 MB, sabit surum)
if ! wget -q -O "$APK" "$APK_URL" 2>>"$LOGD"; then
	emit "fail apk indirilemedi"
	exit 1
fi
emit "apk_indi boyut=$(du -h "$APK" 2>/dev/null | cut -f1)"

emit "arch=$(uname -m)"
emit "ota_dns=$(getent hosts ota.waydroid.org >/dev/null 2>&1 && echo var || echo yok)"

# 2) waydroid init: Android sistem imajlarini indirir (~1 GB, en uzun adim)
#    --details-to-stdout: hata ayrintilari seri konsola dussun (waydroid uyarisi)
emit "init_start"
timeout 2700 waydroid --details-to-stdout init >>"$LOGD" 2>&1
rc=$?
emit "init_done rc=$rc"
tail -n 12 "$LOGD" 2>/dev/null | sed 's/^/ANKA_APKPROOF: init_log /' > "$OUT" || true
if [ "$rc" -ne 0 ]; then
	# istisna metnini TEK satirda tasi (annotation limiti satirlari yutuyor)
	emit "init_err=$(tail -n 6 "$LOGD" 2>/dev/null | tr '\n' '~' | cut -c1-700)"
	emit "fail init rc=$rc"
	exit 1
fi

# 3) konteyner servisi + wayland oturumu icinde session
systemctl restart waydroid-container >>"$LOGD" 2>&1 || true
sleep 5
( timeout 900 waydroid session start >>"$LOGD" 2>&1 & ) 
sleep 25
emit "status=$(waydroid status 2>&1 | tr '\n' ';' | cut -c1-220)"

# 4) APK'yi kur
emit "install_start"
timeout 600 waydroid app install "$APK" >>"$LOGD" 2>&1
rc=$?
emit "install_done rc=$rc"
tail -n 12 "$LOGD" 2>/dev/null | sed 's/^/ANKA_APKPROOF: inst_log /' > "$OUT" || true

# 5) kurulu listede mi
LIST=$(timeout 120 waydroid app list 2>/dev/null | grep -i newpipe | head -n2 | tr '\n' ';')
emit "list=${LIST:-BOS}"

# 6) uygulamayi baslat (pencere kaniti ekran goruntusunde)
timeout 90 waydroid app action android.intent.action.MAIN org.schabi.newpipe/.MainActivity >>"$LOGD" 2>&1 || true
sleep 20
emit "done rc=0"
