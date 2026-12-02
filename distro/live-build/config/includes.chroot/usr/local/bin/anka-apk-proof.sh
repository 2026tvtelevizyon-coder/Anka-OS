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

# 2) waydroid init oncesi kanal tanilamasi.
#    Gercek OTA sunucusu ota.waydro.id (waydroid/tools/config -> channels_defaults).
#    Fedora hatalarindaki "error: -1" + bos host deseni, kanalin hic
#    cozulmedigini gosteriyor; bu yuzden kanallari ACIKCA veriyoruz.
SYS_CH="https://ota.waydro.id/system"
VND_CH="https://ota.waydro.id/vendor"
emit "ota_dns=$(getent hosts ota.waydro.id >/dev/null 2>&1 && echo var || echo yok)"
CFGCH=/usr/share/waydroid-extra/channels.cfg
if [ -r "$CFGCH" ]; then
	emit "channels_cfg=$(tr '\n' ';' < "$CFGCH" | cut -c1-200)"
else
	emit "channels_cfg=yok"
fi
OTA_JSON="$SYS_CH/lineage/waydroid_x86_64/VANILLA.json"
if wget -q -T 45 -O /tmp/ota-probe.json "$OTA_JSON" 2>>"$LOGD"; then
	emit "ota_http=200 bayt=$(wc -c </tmp/ota-probe.json 2>/dev/null)"
else
	emit "ota_http=hata wget_rc=$?"
fi
emit "ca_certs=$(ls /etc/ssl/certs/*.pem 2>/dev/null | wc -l)"

# /var/lib/waydroid yazilabilir mi? setup_config son adimi cfg'i buraya yazar
# (tools.config.save -> /var/lib/waydroid/waydroid.cfg); canli oturumda kok
# dosya sistemi overlay/tmpfs olabilir. Yazilamazsa init rc=1 ile duser.
mkdir -p /var/lib/waydroid 2>/dev/null || true
if touch /var/lib/waydroid/.anka-wtest >/dev/null 2>&1; then
	rm -f /var/lib/waydroid/.anka-wtest 2>/dev/null || true
	emit "wd_yazilabilir=evet"
else
	emit "wd_yazilabilir=hayir"
fi
emit "wd_var_mount=$(findmnt -n -o FSTYPE,TARGET /var 2>/dev/null | tr '\n' ',' | cut -c1-80)"
emit "kok_mount=$(findmnt -n -o FSTYPE,TARGET / 2>/dev/null | tr '\n' ',' | cut -c1-80)"
emit "bos_disk=$(df -h /var/lib 2>/dev/null | awk 'NR==2{print $4}')"

# 2) waydroid init: Android sistem imajlarini indirir (~1 GB, en uzun adim)
#    --details-to-stdout: hata ayrintilari seri konsola dussun (waydroid uyarisi)
#    -c/-v/-s: kanal ve imaj turunu kendimiz sabitliyoruz (bos channels.cfg
#    veya eksik varsayilan bizi durdurmasin).
emit "init_start"
timeout 3000 waydroid --details-to-stdout init -f -c "$SYS_CH" -v "$VND_CH" -s VANILLA >>"$LOGD" 2>&1
rc=$?
emit "init_done rc=$rc"
# once GERCEK hata metni (ERROR: ... / istisna tipi), sonra traceback kuyrugu
ERRMSG=$(grep -aE "^[0-9:]* *ERROR: |Error: |Exception" "$LOGD" 2>/dev/null | tail -n 1 | cut -c1-420)
[ -n "$ERRMSG" ] || ERRMSG=$(grep -aE "^ +raise |^[A-Za-z_.]*(Error|Exception)" "$LOGD" 2>/dev/null | tail -n 1 | cut -c1-420)
emit "init_err=${ERRMSG:-yok}"
grep -a "Traceback" -A 200 "$LOGD" 2>/dev/null | tail -n 40 | head -n 7 \
	| sed 's/^/ANKA_APKPROOF: init_tb /' > "$OUT" || true
tail -n 4 "$LOGD" 2>/dev/null | sed 's/^/ANKA_APKPROOF: init_log /' > "$OUT" || true
if [ "$rc" -ne 0 ]; then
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
