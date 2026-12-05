#!/bin/bash
# Anka OS APK calistirma kaniti (Faz D) - yalnizca CI kanit kosusu icin.
# cmdline'de anka.apkproof=1 yoksa hicbir sey yapmaz.
# Akis: ag bekla -> APK indir -> waydroid init -> session -> app install
#       -> app list -> launch. Her adim seri konsola ANKA_APKPROOF yazir.
set -u
# KOSU 23/24/25: betik 'status' marker'indan sonra SESSIZCE asili kaliyor
# (nabiz calisiyor, baska hicbir cikti yok). Hangi komutta takildigini
# BILMEDEN her kosu 2 saat yakiyor. set -x her komutu stdout'a (hook ile
# seri konsola -> log kanalina) izler: bir sonraki kosuda logda gorunen
# SON '+' satiri takilan komuttur.
set -x
OUT=/dev/console
# AYRI SERI KANAL: /dev/ttyS1 (ui-test ikinci -serial ile host dosyasina
# baglar). Konsol (ttyS0) Android/kernel seliyle paylasildigi icin marker
# yazilari kayboluyor/bloklaniyordu; ttyS1'i YALNIZCA biz kullaniriz.
# Yoksa (eski ISO) konsola duser.
if [ -e /dev/ttyS1 ]; then OUT=/dev/ttyS1; fi
stty -F "$OUT" -echo -echonl 2>/dev/null || true
exec >>"$OUT" 2>&1
emit() { echo "ANKA_APKPROOF: $*" > "$OUT" 2>/dev/null || true; }
# Seri konsol kernel ile paylasik: kosu 22'de binder_debug seli (219 satir) +
# Android init backtrace'i konsolu doyurdu ve marker'lar boguldu. Seviye 3:
# kernel'den konsola yalnizca hata ve uzeri (init hata satirlari yine gorunur).
dmesg -n 3 2>/dev/null || true
# Bagimsiz kalp atisi (setsid): betik olse bile 2 dk'da bir konsola yazar.
# Kosu 22'de marker'lar 'status'tan sonra tamamen sustu: betik mi oldu,
# konsol mu boguldu ayirt edilemedi. ANKA_APKPROOF oneki YOK -> annotation
# butcesi harcanmaz, yalnizca log kanalinda (b64) gorunur.
OUTN="$OUT" setsid sh -c 'i=0; while :; do i=$((i+1)); echo "ANKA nabiz $i" > "$OUTN" 2>/dev/null || true; sleep 120; done' >/dev/null 2>&1 &
# Tani dokumleri hook'tan BAGIMSIZ dogrudan konsola: eski hook'lu ISO'da
# betigin stdout'u journal'a gidiyor ve dokumler kayboluyordu.
konsol() { echo "$*" > "$OUT" 2>/dev/null || true; }
dokum_konsol() { cat > "$OUT" 2>/dev/null || true; }
# jdump BIRIM SATIR: bir systemd biriminin journal'ini konsola dok.
# Kosu 31/32'de konteyner 250-633sn'de STOPPED oldu ama nedeni hicbir
# marker'da yoktu: waydroid-container servisinin kendi logu (lxc-stop /
# timeout / Android init hatasi) tek gercek kaynaktir.
jdump() { # jdump birim satir
	konsol "---- ANKA journal ${1:-?} (son ${2:-60}) ----"
	timeout 25 journalctl -u "${1:-waydroid-container}" --no-pager -n "${2:-60}" 2>&1 | dokum_konsol
}
# KOSU 23/24 KOK NEDENI: `timeout` yalnizca dogrudan cocugu (waydroid python)
# oldurur; D-state'e dusmus TORUN lxc-attach boruyu acik tutar, `tr|tail` EOF
# gormez ve komut ikamesi SONSUZA dek bekler (2 sa boyunca tek bekle satiri
# yoktu). Cozum: waydroid ciktisini boruya degil DOSYAYA yazdir; timeout ne
# yaparsa yapsin dosya aninda okunur, asili torun kimseyi bloklamaz.
WOUT=/tmp/anka-wsh.out
wsh() { # wsh TIMEOUT_sn waydroid-arglari...
	local T=$1; shift
	# Benzersiz dosya: ayni anda calisan baska wsh (arkaplan ekrani_acik_tut)
	# paylasilan dosyayi ezince onplan okumasi bos donuyordu (kosu 31:
	# svc=bos / BOOT bos iken konteyner RUNNING idi).
	WOUT=$(mktemp /tmp/anka-wsh.XXXXXX 2>/dev/null || echo "/tmp/anka-wsh.$$.${BASHPID:-$}.out")
	timeout --kill-after=10 "$T" waydroid "$@" >"$WOUT" 2>&1 || true
}

# ---- Waydroid uyku/dondurma davranisi (kosu 20'de kanitlandi) ----
# Android ekrani kapaninca IHardware.suspend() cagrilir; waydroid'de
# suspend_action=freeze (varsayilan) oldugu icin KONTEYNER DONDURULUR
# (tools/services/hardware_manager.py:27). Ustune `waydroid shell`, `app list`
# ve `app install` FROZEN konteyneri gecici cozer ve isi bitince YENIDEN
# DONDURUR (tools/helpers/lxc.py:476-531, tools/actions/app_manager.py:36,58).
# Bu yuzden "Container:RUNNING olana kadar bekle" dongusu asla kazanamaz ve
# uygulama baslatilsa bile Android donmus kaldigi icin pencere hic cizilmez.
# Dogru mudahale: durumu acikca `waydroid container unfreeze` ile RUNNING'e
# cekmek ve ekrani acik tutarak suspend zincirini hic tetiklememek.
konteyner_durumu() {
	# SINIRSIZ waydroid status BEKLEMEZ (kosu 25 sessiz asilma suphelisi):
	KD=$(timeout 20 waydroid status 2>/dev/null | tr -d ' \t' | grep -ao "Container:[A-Z]*" | head -n1)
	if [ -z "$KD" ]; then
		# KOSU 38 KOK NEDENI: 'waydroid status' kendisi lxc-attach clone
		# ENOMEM ile duserse BOS doner ve SAGLIKLI boot yanlisma 'olu'
		# sayilir (fail konteyner_olu durum=yok 1512sn oysa dmesg'de Android
		# init hala ilerliyordu). lxc-info clone YAPMAZ (salt sorgu):
		# ikincil kaynak olarak kullanilir.
		LI=$(timeout 15 lxc-info -P /var/lib/waydroid/lxc -n waydroid -s -H 2>/dev/null | tr -d ' \r\n')
		case "$LI" in
			RUNNING) KD=Container:RUNNING;;
			STOPPED) KD=Container:STOPPED;;
			FROZEN) KD=Container:FROZEN;;
			*) KD=Container:bilinmiyor;;
		esac
	fi
	echo "$KD"
}
buzu_coz() {
	st=$(konteyner_durumu)
	i=0
	while [ "$st" = "Container:FROZEN" ] && [ "$i" -lt 3 ]; do
		i=$((i + 1))
		timeout --kill-after=10 30 waydroid container unfreeze >>"$LOGD" 2>&1 || true
		st=$(konteyner_durumu)
	done
	echo "${st:-Container:bilinmiyor}"
}
ekrani_acik_tut() {
	# ONEMLI (kosu 32 teshisi): boot tamamlanmadan 'svc power stayon'
	# calistirilinca Android tarafinda IPowerManager.wakeUp NullPointerException
	# FATAL EXCEPTION uretiyor ve crash tamponunu BIZIM hatamizla dolduruyor;
	# gercek olum nedeni gorulemiyordu. Once boot_completed=1 bekle.
	i=0
	while [ "$i" -lt 90 ]; do
		i=$((i + 1))
		wsh 25 shell -- getprop sys.boot_completed
		if [ "$(tr -d '\r\n' < "$WOUT" 2>/dev/null | tail -n1)" = "1" ]; then
			konsol "ANKA ekrani_acik_tut: boot tamamlandi (${i} deneme), ekran ayarlari uygulanıyor"
			break
		fi
		sleep 20
	done
	for c in "svc power stayon true" \
		"settings put system screen_off_timeout 2147483647" \
		"settings put global stay_on_while_plugged_in 7" \
		"input keyevent 224"; do
		wsh 90 shell -- $c
	done
}

grep -q anka.apkproof=1 /proc/cmdline 2>/dev/null || exit 0
# Konuk SWAP'i (kosu 37 teshisi): Android boot+install sonrasi bellek tukendi,
# lxc_attach clone ENOMEM aldi ve konteyner STOPPED oldu. zram sikistirmali
# swap fiziksel RAM'e net kazanc saglar (dosya swap'i tmpfs kokunde anlamsiz).
modprobe zram num_devices=1 2>/dev/null || true
if [ -b /dev/zram0 ]; then
	echo 6G > /sys/block/zram0/disksize 2>/dev/null || true
	mkswap /dev/zram0 >/dev/null 2>&1 || true
	swapon /dev/zram0 2>/dev/null || true
fi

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

# Waydroid tools/helpers/arch.py, /proc/cpuinfo icinde ssse3 ve sse4_2 arar:
#   ssse3 yok  -> ValueError "x86/x86_64 CPU must support SSSE3!"
#   sse4_2 yok -> x86_64 yerine 32-bit "x86" imajina duser.
# QEMU varsayilan cpu (qemu64) ikisini de sunmaz; ui-test.sh -cpu max verir.
CPUF="$(grep -qm1 ssse3 /proc/cpuinfo && echo ssse3 || echo SSSE3-YOK)"
CPUF="$CPUF $(grep -qm1 sse4_2 /proc/cpuinfo && echo sse4_2 || echo SSE4_2-YOK)"
emit "start uid=$(id -u) wayland=${WAYLAND_DISPLAY:-yok} arch=$(uname -m) cpu=$CPUF"
emit "mem=$(free -m 2>/dev/null | awk '/^Mem:/{printf "%sMB-total %sMB-free", $2, $7}')"
case "$CPUF" in *YOK*) emit "fail cpu_ozellikleri_yetersiz $CPUF"; exit 1;; esac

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
[ "$net" = "var" ] || { emit "fail ag yok"; exit 1; }

# 1) test APK'sini indir (~30 MB, sabit surum)
if ! wget -q -O "$APK" "$APK_URL" 2>>"$LOGD"; then
	emit "fail apk indirilemedi"
	exit 1
fi
emit "hazir ag=var apk=$(du -h "$APK" 2>/dev/null | cut -f1)"
emit "swap=$(free -m 2>/dev/null | awk '/^Swap:/{print $2"MB"}') zram=$(cat /sys/block/zram0/disksize 2>/dev/null || echo yok)"

# 1b) Android verisi icin gercek disk bagla.
#     Canli oturumda kok overlay'dir, ust katman tmpfs'te (~2.2 GB bos) ve
#     Waydroid VANILLA imaji ~847 MB zip + ~2 GB system.img ister; tmpfs'e
#     sigmaz. CI kosusu bu yuzden QEMU'ya virtio veri diski takiyor.
WD=/var/lib/waydroid
MNTUNIT=/etc/systemd/system/var-lib-waydroid.mount
DEV=""
for d in /dev/vda /dev/vdb /dev/sda /dev/sdb; do
	[ -b "$d" ] || continue
	# bolumlu diskleri atla: yalnizca bolumsuz, tek parca disk istiyoruz
	if ls "${d}"[0-9] >/dev/null 2>&1; then continue; fi
	DEV="$d"
	break
done
if [ -z "$DEV" ]; then
	DISKDURUM="veri_diski=yok"
else
	if ! blkid -s TYPE -o value "$DEV" 2>/dev/null | grep -q .; then
		mkfs.ext4 -q -F -E lazy_itable_init=1,lazy_journal_init=1 "$DEV" >>"$LOGD" 2>&1 \
			|| DISKDURUM="mkfs_basarisiz"
	fi
	if [ -r "$MNTUNIT" ]; then
		sed -i "s#^What=.*#What=${DEV}#" "$MNTUNIT" 2>/dev/null || true
		systemctl daemon-reload >/dev/null 2>&1 || true
		systemctl start var-lib-waydroid.mount >>"$LOGD" 2>&1
	fi
	# birim calismazsa dogrudan mount dene
	if ! mountpoint -q "$WD" 2>/dev/null; then
		mkdir -p "$WD" 2>/dev/null || true
		mount -t ext4 "$DEV" "$WD" >>"$LOGD" 2>&1 || true
	fi
	if mountpoint -q "$WD" 2>/dev/null; then
		DISKDURUM="veri_diski=${DEV} baglandi"
	else
		DISKDURUM="veri_diski=${DEV} BAGLANAMADI"
	fi
fi
# imajlar ~3-4 GB yer ister; yetmiyorsa bosuna 40 dk bekleme, hemen bildir
BOSKB=$(df -Pk "$WD" 2>/dev/null | awk 'NR==2{print $4}')
emit "disk=${DISKDURUM} bos=$(df -h "$WD" 2>/dev/null | awk 'NR==2{print $4}') yaz=$(touch "$WD/.t" 2>/dev/null && rm -f "$WD/.t" && echo evet || echo hayir)"
if [ "${BOSKB:-0}" -lt 4194304 ]; then
	emit "fail disk_yetersiz bos_kb=${BOSKB:-0} (${DISKDURUM})"
	exit 1
fi
# konteyner servisi yol degisikligini gorsun
# KOSU 22-26 KOK NEDENI (kosu 26'da set -x ile sucustu): Android init'in
# 'Could not find android.hardware.sensors@1.0::ISensors/default for
# ctl.interface_start' yeniden-deneme seli seri KONSOLO doyuruyor;
# /dev/console'a yazan her komut (emit, set -x izi, nabiz) tampon
# bosalmadigi icin SONSUZA dek bloklaniyor -> betik 'sessizce asili'
# gorunuyordu (kosu 23/24/25/26). Conteyner konsolunu DOSYAYA yonlendir:
# sel dosyaya akar, seri konsol marker'lara kalir.
LXCC=/var/lib/waydroid/lxc/waydroid/config
if [ -f "$LXCC" ]; then
	if grep -q '^lxc.console.path' "$LXCC"; then
		sed -i 's|^lxc.console.path.*|lxc.console.path = none|' "$LXCC"
	else
		echo 'lxc.console.path = none' >> "$LXCC"
	fi
	emit "lxc_konsol=$(grep -a '^lxc.console.path' "$LXCC" | head -n1 | tr -d ' \t')"
fi
systemctl restart waydroid-container >>"$LOGD" 2>&1 || true

# 2) waydroid init oncesi kanal tanilamasi.
#    Gercek OTA sunucusu ota.waydro.id (waydroid/tools/config -> channels_defaults).
#    Debian paketi /usr/share/waydroid-extra/channels.cfg dosyasini GONDERMIYOR,
#    bu yuzden kanallar bos kalip "error: -1" uretebiliyor; -c/-v ile sabitliyoruz.
SYS_CH="https://ota.waydro.id/system"
VND_CH="https://ota.waydro.id/vendor"
CFGCH=/usr/share/waydroid-extra/channels.cfg
OTA_JSON="$SYS_CH/lineage/waydroid_x86_64/VANILLA.json"
if wget -q -T 45 -O /tmp/ota-probe.json "$OTA_JSON" 2>>"$LOGD"; then
	OTAHTTP="200/$(wc -c </tmp/ota-probe.json 2>/dev/null)b"
else
	OTAHTTP="hata$?"
fi
emit "ota dns=$(getent hosts ota.waydro.id >/dev/null 2>&1 && echo var || echo yok) http=${OTAHTTP} cfg=$([ -r "$CFGCH" ] && echo var || echo yok) ca=$(ls /etc/ssl/certs/*.pem 2>/dev/null | wc -l)"

# 2) waydroid init: Android sistem imajlarini indirir (~1 GB, en uzun adim)
#    --details-to-stdout: hata ayrintilari seri konsola dussun (waydroid uyarisi)
#    -c/-v/-s: kanal ve imaj turunu kendimiz sabitliyoruz (bos channels.cfg
#    veya eksik varsayilan bizi durdurmasin).
# KOSU 28'de goruldu ki /var/lib/waydroid/lxc/waydroid/config henüz yokken
# uygulanan yonlendirme SESSIZCE atlanir; config sonradan (konteyner/servis
# baslatirken) SAPLONLARDAN uretilir ve sel eski konsola akmaya devam eder.
# Bu yuzden once KAYNAK SAPLONLARI duzenlenir: uretilen her config dogar.
for T in /usr/lib/waydroid/data/configs/config_base /usr/lib/waydroid/data/configs/config_[0-9]*; do
	[ -f "$T" ] || continue
	if grep -q '^lxc.console.path' "$T"; then
		sed -i 's|^lxc.console.path.*|lxc.console.path = none|' "$T"
	else
		echo 'lxc.console.path = none' >> "$T"
	fi
done
emit "saplon_konsol=$(grep -al 'lxc.console.path' /usr/lib/waydroid/data/configs/config_base 2>/dev/null | head -n1 | tr -d ' \t')"
timeout 3000 waydroid --details-to-stdout init -f -c "$SYS_CH" -v "$VND_CH" -s VANILLA >>"$LOGD" 2>&1
rc=$?
if [ "$rc" -ne 0 ]; then
	# KOSU 39: OTA indirme 0.5 MB/s'e dusup 475/847 MB'da kaldi ve init rc=1
	# dondu; kosu bosa gitti. Tek yeniden deneme (waydroid kismi indirmeyi
	# surdurebilir; ikinci hat genelde daha hizli).
	konsol "ANKA: init basarisiz rc=$rc - 45sn sonra TEK yeniden deneme"
	sleep 45
	timeout 2400 waydroid --details-to-stdout init -f -c "$SYS_CH" -v "$VND_CH" -s VANILLA >>"$LOGD" 2>&1
	rc=$?
	emit "init_yeniden rc=$rc"
fi
emit "init_done rc=$rc"
if [ -f /var/lib/waydroid/lxc/waydroid/config ]; then
	grep -q '^lxc.console.path = none' /var/lib/waydroid/lxc/waydroid/config \
		|| sed -i 's|^lxc.console.path.*|lxc.console.path = none|' /var/lib/waydroid/lxc/waydroid/config
	emit "init_sonrasi_konsol=$(grep -a '^lxc.console.path' /var/lib/waydroid/lxc/waydroid/config | head -n1 | tr -d ' \t')"
fi
if [ "$rc" -ne 0 ]; then
	# gercek hata metni (ERROR: ... / istisna tipi) + traceback'in BASI.
	# tools/__init__.py once "ERROR: <mesaj>" yazar, ardindan traceback gelir;
	# bu yuzden kuyruk degil, mesaj ve ilk kareler onemli.
	ERRMSG=$(grep -aE "ERROR: |Error: |Exception" "$LOGD" 2>/dev/null | tail -n 1 | cut -c1-420)
	[ -n "$ERRMSG" ] || ERRMSG=$(grep -aE "^ +raise |^[A-Za-z_.]*(Error|Exception)" "$LOGD" 2>/dev/null | tail -n 1 | cut -c1-420)
	emit "init_err=${ERRMSG:-yok}"
	grep -a -A 12 "Traceback" "$LOGD" 2>/dev/null | head -n 6 \
		| sed 's/^/ANKA_APKPROOF: init_tb /' > "$OUT" || true
	tail -n 3 "$LOGD" 2>/dev/null | sed 's/^/ANKA_APKPROOF: init_log /' > "$OUT" || true
	emit "fail init rc=$rc"
	exit 1
fi

# 2b) Goruntu/isleme (render) ayari. Android'in acilmasi icin GL sart.
#     Belirti birebir ayniydi: init.svc.surfaceflinger yeniden baslayip duruyor,
#     sys.boot_completed hic 1 olmuyor, IP address UNKNOWN, bootanim takili.
#     Neden: 3D'siz GPU'da Waydroid ro.hardware.egl=mesa seciyor ve
#     SurfaceFlinger cokme dongusune giriyor. Cozum (Waydroid belgeleri +
#     dogrulanmis VM deneyimi): [properties] altinda gralloc=default ve
#     egl=swiftshader, ardindan 'waydroid upgrade -o' ile
#     /var/lib/waydroid/waydroid_base.prop'u YENIDEN urettirmek.
#     SIRA KRITIK: init -> cfg -> upgrade -o -> konteyner restart -> session.
DRI=$(ls /dev/dri/renderD* 2>/dev/null | tr '\n' ',' | sed 's/,$//')
CFGF=/var/lib/waydroid/waydroid.cfg
if [ -f "$CFGF" ]; then
	grep -q '^\[properties\]' "$CFGF" 2>/dev/null || echo '[properties]' >> "$CFGF"
	for KV in "ro.hardware.gralloc = default" "ro.hardware.egl = swiftshader"; do
		K="${KV%% =*}"
		grep -q "^${K}[ =]" "$CFGF" 2>/dev/null || echo "$KV" >> "$CFGF"
	done
	GPUDUR="cfg=var satir=$(wc -l <"$CFGF")"
else
	GPUDUR="cfg_dosyasi_yok"
fi
# KOSU 40 KOK NEDENI (dmesg): "Service vold has 'reboot_on_failure' option
# and failed, shutting down system." -> vold TCG'de dusunce Android init
# TUM SISTEMI KAPATIYOR ve konteyner STOPPED oluyor (kosu 31/32/34/40 ayni
# imza). rootfs BIZE ait: vold.rc'den reboot_on_failure secenegini silerek
# vold hatasini olumcul olmaktan cikaririz; /metadata/bootstat eksigi de
# vold/init yazmalarini rahatlatir.
# KOSU 41: rootfs dizin degil, system.img LOOP baglanarak sunuluyor;
# bu yuzduen vold.rc ancak imaj bagliyken duzenlenebilir.
SYSIMG=$(ls /var/lib/waydroid/system.img /var/lib/waydroid/images/system.img 2>/dev/null | head -n1)
if [ -n "$SYSIMG" ]; then
	mkdir -p /mnt/sysimg 2>/dev/null || true
	if mount -o loop,rw "$SYSIMG" /mnt/sysimg 2>/dev/null; then
		VRC=/mnt/sysimg/system/etc/init/vold.rc
		if [ -f "$VRC" ]; then
			sed -i '/reboot_on_failure/d' "$VRC" 2>/dev/null || true
			emit "voldfix=silindi kalan=$(grep -ac reboot_on_failure "$VRC" 2>/dev/null || echo 0)"
		else
			emit "voldfix=rc_yok"
		fi
		mkdir -p /mnt/sysimg/metadata/bootstat 2>/dev/null || true
		umount /mnt/sysimg 2>/dev/null || true
	else
		emit "voldfix=mount_basarisiz"
	fi
else
	emit "voldfix=img_yok"
fi

# base prop'u yeniden uret (ag gerektirmeyen kip)
timeout 600 waydroid upgrade -o >>"$LOGD" 2>&1
UPRC=$?
# render bilgisi ayri marker acmaz (annotation butcesi); status markerina eklendi

# 3) konteyner servisi + wayland oturumu icinde session
systemctl restart waydroid-container >>"$LOGD" 2>&1 || true
sleep 5
# Konteyner BASLAMADAN son garanti: config yeniden uretilmisse bile sel
# dosyaya aksin (lxc konsolu konteyner baslarken acar).
if [ -f /var/lib/waydroid/lxc/waydroid/config ]; then
	grep -q '^lxc.console.path = none' /var/lib/waydroid/lxc/waydroid/config \
		|| sed -i 's|^lxc.console.path.*|lxc.console.path = none|' /var/lib/waydroid/lxc/waydroid/config
	emit "restart_sonrasi_konsol=$(grep -a '^lxc.console.path' /var/lib/waydroid/lxc/waydroid/config | head -n1 | tr -d ' \t')"
fi
( timeout 7200 waydroid session start >>"$LOGD" 2>&1 & )
sleep 30
# Ekrani boot beklemesinden ONCE acik tut: suspend->freeze zinciri boot
# sirasinda tetiklenip konteyneri donduruyordu (kosu 20/23). Arkaplanda:
# boot'un kendisini yavaslatmasin.
( ekrani_acik_tut ) >>"$LOGD" 2>&1 &
emit "status dri=${DRI:-yok} ${GPUDUR} upg_rc=${UPRC} ss=$(grep -ac swiftshader /var/lib/waydroid/waydroid_base.prop 2>/dev/null) | $(waydroid status 2>&1 | tr '\n' ';' | cut -c1-160)"

# 3b) Android'in GERCEKTEN acilmasini bekle.
#     `status=Session:RUNNING Container:RUNNING` tek basina yetmez: Android
#     servisleri ayaga kalkmadan `waydroidplatform` DBus servisi kayitli
#     olmuyor ve `app install` "Failed to get service waydroidplatform" ile
#     zaman asimina (rc=124) dusuyor. TCG oykunmesinde Android acilisi
#     dakikalar surer; bu yuzden sabit uyku yerine yokluyoruz.
# Yoklama: Android'in kendi "onyukleme bitti" bayragi. `waydroid prop get`
# HOST ozelliklerini okur; konteyner ICINDEKI Android ozellikleri icin
# `waydroid shell -- getprop` gerekir.
PLAT=hayir
BOOT=""
# Sabit tur sayisi DEGIL gercek gecen sure: `waydroid shell` takilirsa her tur
# zaman asimina kadar surer ve tur x uyku hesabi gercek sureyi tutmaz.
# SECONDS betigin BASINDAN beri isliyor (init ~15 dk suruyor); bu yuzden
# bekleme suresi GORELI olculur, yoksa pencere yanlislikla kisalir.
BOOT_DEADLINE="${BOOT_DEADLINE:-3600}"
WAIT_START=$SECONDS
i=0
WAITED=0
OLU=0
DIRILT=0
CRASH_SHOWN=""
BOOTANIM_STOP=""
while :; do
	WAITED=$((SECONDS - WAIT_START))
	[ "$WAITED" -ge "$BOOT_DEADLINE" ] && break
	i=$((i + 1))
	# KOSU 23 KOK NEDENI: konteyner FROZEN iken `waydroid shell` (lxc-attach)
	# donmus cgroup'a girip D-state'e dusuyor; timeout SIGTERM'i donmus task'i
	# olduremedigi icin betik SONSUZA dek bekliyor (2 sa boyunca tek bekle
	# satiri yoktu, nabiz calisti). Tur basinda unfreeze bunu kokten keser.
	buzu_coz >/dev/null 2>&1
	wsh 25 shell -- getprop sys.boot_completed
	BOOT=$(tr -d '
' < "$WOUT" | tail -n1)
	if [ "$BOOT" = "1" ]; then
		PLAT="evet(${WAITED}sn)"
		break
	fi
	# ilerleme ornegi (~4 dk'da bir): Android'in kendi boot bayraklari +
	# bootanim durumu. Acilisin nerede takildigini gormek icin sart;
	# onceki kosuda sdk=33 okunuyordu ama boot_completed hic 1 olmadi ve
	# elde Android tarafi log yoktu.
	if [ $((i % 12)) -eq 0 ]; then
		# tum init.svc.* durumlarini TEK seferde al: surfaceflinger/zygote
		# yeniden baslayip duruyorsa (crash-loop) burada gorunur.
		wsh 45 shell -- getprop
		SVCS=$(tr -d '
' < "$WOUT" \
			| grep -aE "^\[init\.svc\.(surfaceflinger|zygote|zygote_secondary|bootanim|servicemanager|vold|hwservicemanager)\]" \
			| tr -d '[]' | tr '
' ' ' | cut -c1-260)
		wsh 45 shell -- pm path com.android.shell
		PKG=$(tr -d '
' < "$WOUT" | wc -l)
		wsh 60 shell -- logcat -b crash -d
		CRASH=$(tr -d '
' < "$WOUT" | tail -n 60 | grep -aiE "Abort message|F DEBUG|FATAL|surfaceflinger" | tail -n 1 | cut -c1-150)
		# Ilk crash goruldugu anda TAMPONUN TAMAMINI konsola bas: annotation
		# butcesi sinirli ama log kanali (ci-artifacts b64) tasir; stack'i
		# goremeden kosu 21'deki FATAL EXCEPTION'larin sahibi bilinemedi.
		if [ -n "$CRASH" ] && [ -z "$CRASH_SHOWN" ]; then
			CRASH_SHOWN=1
			konsol "---- ANKA CRASH TAMPONU (ilk gorulme ${WAITED}sn) ----"
			wsh 60 shell -- logcat -b crash -d; tr -d '\r' < "$WOUT" | head -n 60 | dokum_konsol
			konsol "---- ANKA CRASH TAMPONU SON ----"
		fi
		# Boot animasyonu swiftshader + TCG'de surekli YAZILIM render yapar;
		# kosu 21'de 41 dk boyunca bootanim running kaldi ve boot_completed
		# hic 1 olmadi. Durdurmak system_server'a CPU birakir; ekran
		# goruntusunde bunun yerine baslatici gorunur (kanit icin daha iyi).
		if [ -z "$BOOTANIM_STOP" ] && [ "$WAITED" -gt 300 ]; then
			BOOTANIM_STOP=1
			wsh 45 shell -- stop bootanim
			konsol "ANKA: bootanim durduruldu (${WAITED}sn) - swiftshader yukunu azalt"
		fi
		# Canli logcat'i sakla: konteyner olurse (kosu 22: Android init
		# segfault -> yarim olu konteyner) baska dokum firsati olmayabilir.
		wsh 90 shell -- logcat -d; tr -d '
' < "$WOUT" > /tmp/anka-logcat-live.txt || true
		# Konteyner OLDU ise 60 dk beklemenin anlami yok: erken fail + tam
		# dokum. FROZEN hariC (boot sirasinda ekran kararmasi normaldir).
		KD=$(konteyner_durumu)
		# YALNIZCA kesin STOPPED olum sayilir (kosu 38: bos/bilinmeyen
		# durum saglikli boot'u olduruyordu); digerleri tur atlar.
		if [ "$KD" = "Container:STOPPED" ]; then
			OLU=$((OLU + 1))
		else
			OLU=0
		fi
		# DIRILTME (kosu 31/32): konteyner 250-633sn arasinda KENDILIGINDEN
		# STOPPED oluyor ve kosu orada bitiyordu. Olumun NEDENINI journal
		# dokumuyle kaydet, sonra konteyneri+oturumu yeniden baslat ve
		# BEKLEMEYE DEVAM ET (en fazla 2 kez). Boylece tek kosuda hem
		# olum nedeni adlandirilir hem de gecici bir olumse kanit yine de
		# uretilir. Ikinci olumde fail + tam dokum.
		if [ "$OLU" -ge 3 ] && [ "$DIRILT" -lt 2 ]; then
			DIRILT=$((DIRILT + 1))
			OLU=0
			konsol "---- ANKA KONTEYNER OLDU, DIRILTME ${DIRILT}/2 (${WAITED}sn, saat=$(date -u +%H:%M:%S)) ----"
			jdump "waydroid-container" 90
			jdump "waydroid-session@" 40
			timeout 30 systemctl restart waydroid-container >/dev/null 2>&1 || true
			sleep 8
			timeout --kill-after=10 60 waydroid session start >/dev/null 2>&1 &
			sleep 25
			konsol "---- ANKA DIRILTME ${DIRILT} sonrasi durum: $(konteyner_durumu) ----"
		fi
		if [ "$OLU" -ge 3 ]; then
			konsol "---- ANKA KONTEYNER OLU: durum=${KD:-yok} (${WAITED}sn) ----"
			# Kosu 31/32: konteyner 250-633sn arasi STOPPED oluyor ama NEDEN
			# oldugu gorulemiyordu (Android crash tamponunda yalnizca bizim
			# 'svc power stayon' FATAL'imiz vardi). Olum aninda host servis
			# gunlukleri + lxc izi + OOM kontrolu dokulur: konteyneri kim
			# durdurdu (systemd timeout / lxc hatasi / Android init) ancak
			# boyle adlandirilabilir.
			jdump "waydroid-container" 70
			jdump "waydroid-session@" 30
			konsol "---- ANKA OLU dmesg (son 25) ----"
			timeout 20 dmesg 2>/dev/null | tail -n 60 | dokum_konsol
			konsol "---- ANKA OLU lxc izi ----"
			timeout 20 lxc-info -P /var/lib/waydroid/lxc -n waydroid 2>&1 | dokum_konsol
			timeout 20 cat /var/lib/waydroid/lxc/waydroid/lxc.conf 2>/dev/null | tail -n 12 | dokum_konsol
			tail -n 40 /tmp/anka-logcat-live.txt 2>/dev/null | dokum_konsol
			wsh 60 shell -- logcat -b crash -d; tr -d '\r' < "$WOUT" | head -n 60 | dokum_konsol
			konsol "---- ANKA KONTEYNER OLU SON ----"
			emit "fail konteyner_olu durum=${KD:-yok} ${WAITED}sn"
			exit 1
		fi
		emit "bekle_${WAITED}sn saat=$(date -u +%H:%M:%S) boot=${BOOT:-0} pm=${PKG} svc=${SVCS:-bos} crash=${CRASH:-yok}"
	fi
	sleep 20
done
wsh 60 shell -- getprop ro.build.version.sdk
SDK=$(tr -d '
' < "$WOUT" | tail -n1)
[ -n "$SDK" ] || SDK=$(timeout 60 waydroid prop get ro.build.version.sdk 2>/dev/null | tr -d '\r' | tail -n1)
emit "android_acildi=$PLAT boot=${BOOT:-0} sdk=${SDK:-yok} ip=$(timeout 60 waydroid status 2>/dev/null | awk -F'\t' '/IP address/{print $2}')"
if [ "$PLAT" = "hayir" ]; then
	emit "lxc_yol=$(ls /var/lib/waydroid/lxc/waydroid 2>/dev/null | tr '\n' ',' | cut -c1-120)"
	emit "ag_kopr=$(ip -o link show 2>/dev/null | awk -F': ' '{print $2}' | grep -c waydroid) mod_nft=$(lsmod 2>/dev/null | grep -c '^nft_')"
	tail -n 8 "$LOGD" 2>/dev/null | tr '\n' '~' | cut -c1-420 \
		| sed 's/^/ANKA_APKPROOF: boot_log=/' > "$OUT" || true
	# Android tarafi logu AYRI dosyaya al: $LOGD waydroid istemci loguyla
	# karistik ve grep desenleri logcat'in 'E tag( pid):' bicimini kaciriyordu.
	wsh 180 shell -- logcat -d; tr -d '
' < "$WOUT" > /tmp/anka-logcat.txt || true
	emit "logcat_satir=$(wc -l </tmp/anka-logcat.txt 2>/dev/null) bayt=$(wc -c </tmp/anka-logcat.txt 2>/dev/null)"
	grep -aiE "FATAL|ANR in|Watchdog|boot_completed|Boot is finished|BootAnimation|E SurfaceFlinger|E gralloc|E hwcomposer|E libEGL|E OpenGLRenderer" \
		/tmp/anka-logcat.txt 2>/dev/null | tail -n 3 | tr '\n' '~' | cut -c1-420 \
		| sed 's/^/ANKA_APKPROOF: logcat_kritik=/' > "$OUT" || true
	tail -n 2 /tmp/anka-logcat.txt 2>/dev/null | tr '\n' '~' | cut -c1-300 \
		| sed 's/^/ANKA_APKPROOF: logcat_son=/' > "$OUT" || true
	wsh 120 shell -- logcat -b crash -d; tr -d '
' < "$WOUT" > /tmp/anka-crash.txt || true
	grep -aiE "Abort message|F DEBUG|FATAL" /tmp/anka-crash.txt 2>/dev/null | tail -n 2 | tr '\n' '~' | cut -c1-400 \
		| sed 's/^/ANKA_APKPROOF: crash=/' > "$OUT" || true
	wsh 45 shell -- ls /dev/dri
	emit "ic_dri=$(tr -d '
' < "$WOUT" | tr '
' ',' | cut -c1-100)"
	# Konsola (log kanalina) ayrinti: annotation butcesi sinirli, b64 kanali degil.
	konsol "---- ANKA BOOT ILERLEMESI (logcat kuyrugu) ----"
	grep -aiE "SystemServerTiming|ActivityTaskManager|PackageManager|BootAnimation|Zygote|system_server|Watchdog|sensors" /tmp/anka-logcat.txt 2>/dev/null | tail -n 25 | dokum_konsol
	konsol "---- ANKA CRASH TAMPONU (tamami, ilk 80 satir) ----"
	head -n 80 /tmp/anka-crash.txt 2>/dev/null | dokum_konsol
	konsol "---- ANKA CRASH TAMPONU SON ----"
	emit "fail android_acilmadi boot_completed ${WAITED}sn (60 dk) icinde 1 olmadi"
	exit 1
fi

# 3c) Ekrani acik tut + Android penceresini cizen Wayland istemcisini baslat.
#     Kosu 20 sonucu: boot 1021 sn'de tamam, kurulum DOGRULANDI
#     (list=Name: NewPipe; packageName: org.schabi.newpipe; pm=package:org.schabi.newpipe)
#     ama `konteyner=Container:FROZEN` ve `pencere YOK`. Sebep: ekran kararmasi
#     -> suspend -> freeze. show-full-ui olmadan Android'in cizilecegi bir
#     Wayland yuzeyi de yoktur; uygulama "baslatilsa" bile gorunmez.
ekrani_acik_tut
( timeout 3600 waydroid show-full-ui >>"$LOGD" 2>&1 & )
sleep 20
buzu_coz >/dev/null

# 4) APK'yi kur (Android acildiktan sonra da ilk deneme isinmayabilir; 2 deneme)
wsh 45 shell -- setprop dalvik.vm.dex2oat-threads 2
rc=1
for deneme in 1 2; do
	# KOSU 41: 'waydroid app install' binder yolunda 900sn asildi (rc=124 x2).
	# BINDER'SIZ yol: APK'yi Android /data bind dizisine kopyala ve
	# 'pm install -r' (waydroid shell = lxc-attach, binder gerektirmez).
	if [ "$deneme" -eq 1 ]; then
		mkdir -p /var/lib/waydroid/data/local/tmp 2>/dev/null || true
		cp "$APK" /var/lib/waydroid/data/local/tmp/anka-app.apk 2>/dev/null || true
		emit "apk_data_kopya=$(ls -l /var/lib/waydroid/data/local/tmp/anka-app.apk 2>/dev/null | awk '{print $5}')"
		wsh 600 shell -- pm install -r /data/local/tmp/anka-app.apk
		if grep -aq "Success" "$WOUT" 2>/dev/null; then rc=0; else rc=1; fi
		emit "pm_install rc=$rc cikti=$(tr -d '\r\n' < "$WOUT" | cut -c1-120)"
	fi
	if [ "$rc" -ne 0 ]; then
		timeout 900 waydroid app install "$APK" >>"$LOGD" 2>&1
		rc=$?
	fi
	# marker butcesi (~10 annotation): yalnizca basarida veya son denemede bas
	if [ "$rc" -eq 0 ] || [ "$deneme" -eq 2 ]; then
		emit "install_done rc=$rc deneme=$deneme"
	fi
	[ "$rc" -eq 0 ] && break
	sleep 45
done
if [ "$rc" -ne 0 ]; then
	tail -n 6 "$LOGD" 2>/dev/null | tr '\n' '~' | cut -c1-500 \
		| sed 's/^/ANKA_APKPROOF: inst_err=/' > "$OUT" || true
	emit "fail install rc=$rc"
	exit 1
fi

# 5) Kurulumu IKI bagimsiz kaynakla dogrula.
#    install rc=0 tek basina yetmez: onceki kosuda (apk-proof-7) rc=0 geldi ama
#    `waydroid app list` bos dondu. Bu yuzden hem app list hem de konteyner
#    icindeki Android paket yoneticisi (pm) sorgulanir.
PKG=org.schabi.newpipe
# Once konteynerin GERCEKTEN ayakta oldugundan emin ol. Kosu 18'de kurulum
# rc=0 dondu ama hemen ardindan `app list`/`pm list packages` BOS dondu ve
# $LOGD kuyrugunda LXC config yenileme satirlari vardi: konteyner o anda
# olu/yeniden kuruluyor olmali. Android acildi diye konteyner sonsuza dek
# ayakta kalmaz; cokme/yonetici yeniden baslatmasi olabilir.
# Konteyneri RUNNING'e CEK: beklemek yetmez, FROZEN'i yalnizca unfreeze cozer.
# (Kosu 20'de buradaki 600 sn'lik bekleme bosuna yandi; durum hep FROZEN'di.)
CST=$(buzu_coz)
CSTART=$SECONDS
while [ $((SECONDS - CSTART)) -lt 300 ]; do
	[ "$CST" = "Container:RUNNING" ] && break
	CST=$(buzu_coz)
	sleep 15
done
LIST=""
PM=""
for _ in $(seq 1 8); do
	if [ -z "$LIST" ]; then wsh 120 app list; LIST=$(grep -iE "newpipe|schabi" < "$WOUT" | head -n2 | tr '
' ';'); fi
	if [ -z "$PM" ]; then wsh 120 shell -- pm list packages; PM=$(tr -d '
' < "$WOUT" | grep -iE "newpipe|schabi" | head -n2 | tr '
' ';'); fi
	[ -n "$LIST" ] && [ -n "$PM" ] && break
	sleep 10
done
wsh 120 app list
APP_SAYI=$(wc -l < "$WOUT")
emit "list=${LIST:-BOS} pm=${PM:-BOS} appsayi=$APP_SAYI konteyner=${CST:-bilinmiyor}"
if [ -z "$LIST" ] && [ -z "$PM" ]; then
	# ne app list ne pm paketi gormuyor: kurulum kanitlanmadi
	tail -n 8 "$LOGD" 2>/dev/null | tr '\n' '~' | cut -c1-500 \
		| sed 's/^/ANKA_APKPROOF: list_log=/' > "$OUT" || true
	emit "fail paket_listelenemedi install_rc=0 ama newpipe gorunmuyor"
	exit 1
fi

# ERKEN KANIT GORUNTUSU (kosu 38): konteyner launch evresinde olebiliyor
# (kosu 37); boot+install kanitlandigi anda Android framebuffer'ini al.
wsh 90 shell -- screencap -p /data/local/tmp/anka-erken.png
wsh 150 shell -- base64 /data/local/tmp/anka-erken.png
if [ -s "$WOUT" ]; then
	tr -d '\r\n' < "$WOUT" > /tmp/anka-erken.b64
	emit "erken_ekran_b64_bayt=$(wc -c < /tmp/anka-erken.b64)"
	konsol "---- ANKA ANDROID EKRAN B64 BASLA ----"
	dokum_konsol < /tmp/anka-erken.b64
	konsol ""
	konsol "---- ANKA ANDROID EKRAN B64 SON ----"
fi

# 6) Uygulamayi baslat ve PENCERENIN GERCEKTEN cizildigini dogrula.
#    `waydroid app launch` basarisizligi sessizdir (IPlatform'a ulasamazsa sadece
#    log basar, rc=0 doner); kosu 17/20'de ekran goruntusu bos masaustuydu. Bu
#    yuzden ciktiyi marker'a tasiyor, her turda buzu cozüyor ve ekrani
#    uyandiriyoruz; gerekirse etkinligi dogrudan Android'ten baslatiyoruz.
emit "adim_launch_oncesi durum=$(konteyner_durumu) mem=$(free -m 2>/dev/null | awk '/^Mem:/{print $7"MB-free"}')"
buzu_coz >/dev/null
wsh 60 shell -- svc power stayon true
wsh 60 shell -- input keyevent 224
buzu_coz >/dev/null
wsh 40 shell -- service list
emit "svc_way=$(grep -ai waydroid < "$WOUT" | tr -d '\r\n' | cut -c1-120)"
# show-full-ui binder servisine bagli ve servis duzensiz (kosu 33): tek atis
# yerine 3 deneme; her deneme Android tarafinda active_apps/policy ayarlar.
for sfu in 1 2 3; do
	( timeout 120 waydroid show-full-ui >>"$LOGD" 2>&1 & )
	sleep 15
done
for lh in 1 2 3; do
	wsh 180 app launch "$PKG"
	LAUNCH_OUT=$(tr -d '\r\n' < "$WOUT" | tr '\n' '~' | cut -c1-180)
	case "$LAUNCH_OUT" in
		*"Failed to get service"*)
			konsol "ANKA: app launch servise ulasamadi (hak $lh/3), buzu coz + yeniden"
			buzu_coz >/dev/null; sleep 10;;
		*) break;;
	esac
done
emit "adim_pencere_dongusu durum=$(konteyner_durumu) mem=$(free -m 2>/dev/null | awk '/^Mem:/{print $7"MB-free"}')"
PENCERE=""
WDUMP=""
AM_SHOWN=""
PSTART=$SECONDS
while [ $((SECONDS - PSTART)) -lt 480 ]; do
	wsh 90 shell -- dumpsys window windows
	WDUMP=$(tr -d '
' < "$WOUT")
	if echo "$WDUMP" | grep -q "$PKG"; then
		FOCUS=$(echo "$WDUMP" | grep -a "mCurrentFocus\|mFocusedApp" | head -n2 | tr '\n' ' ' | cut -c1-150)
		PENCERE="var focus=[$FOCUS]"
		break
	fi
	buzu_coz >/dev/null
	wsh 45 shell -- input keyevent 224
	if [ $((SECONDS - PSTART)) -gt 120 ]; then
		wsh 90 shell -- am start -W -n "$PKG/.MainActivity"
		if [ -z "$AM_SHOWN" ]; then
			AM_SHOWN=1
			emit "am_start=$(tr -d '\r\n' < "$WOUT" | cut -c1-220)"
		fi
	fi
	sleep 20
done
# Son caresi (kosu 34): launcher kategorisiyle monkey; am start componenti
# tutmadiysa bile launchable activity'yi bulur. Pencereyi yeniden yokla.
if [ -z "$PENCERE" ]; then
	wsh 120 shell -- monkey -p "$PKG" -c android.intent.category.LAUNCHER 1
	emit "monkey=$(tr -d '\r\n' < "$WOUT" | tail -c 200)"
	sleep 45
	wsh 90 shell -- dumpsys window windows
	WDUMP=$(tr -d '\n' < "$WOUT")
	if echo "$WDUMP" | grep -q "$PKG"; then
		FOCUS=$(echo "$WDUMP" | grep -a "mCurrentFocus\|mFocusedApp" | head -n2 | tr '\n' ' ' | cut -c1-150)
		PENCERE="var(monkey) focus=[$FOCUS]"
	fi
fi
wsh 90 shell -- pidof "$PKG"
PROC=$(tr -d '
' < "$WOUT" | tr '
' ' ')
if [ -n "$PENCERE" ]; then
	emit "pencere $PENCERE pid=${PROC:-yok} durum=$(konteyner_durumu) launch=[$LAUNCH_OUT]"
	# cizim icin ek sure: goruntu bundan sonra alinir (swiftshader + TCG yavas)
	sleep 90
else
	WLIST=$(echo "$WDUMP" | grep -a "Window #" | head -n4 | tr '\n' '~' | cut -c1-240)
	emit "pencere YOK pid=${PROC:-yok} durum=$(konteyner_durumu) launch=[$LAUNCH_OUT] pencereler=[$WLIST]"
	wsh 180 shell -- logcat -d; tr -d '
' < "$WOUT" > /tmp/anka-logcat.txt || true
	grep -aiE "FATAL|ANR in|AndroidRuntime|ActivityTaskManager" /tmp/anka-logcat.txt 2>/dev/null \
		| tail -n 3 | tr '\n' '~' | cut -c1-400 \
		| sed 's/^/ANKA_APKPROOF: pencere_log=/' > "$OUT" || true
	sleep 30
fi
# Kosu 36: host Wayland yuzeyi (show-full-ui/app launch) binder servisine
# bagli ve TCG'de duzensiz; Android'in KENDI framebuffer goruntusu bagimli
# degil. Boot olduysa + activity acildiysa bu PNG NewPipe'i gosterir.
wsh 90 shell -- screencap -p /data/local/tmp/anka-ekran.png
wsh 150 shell -- base64 /data/local/tmp/anka-ekran.png
if [ -s "$WOUT" ]; then
	tr -d '\r\n' < "$WOUT" > /tmp/anka-android-ekran.b64
	EB=$(wc -c < /tmp/anka-android-ekran.b64)
	emit "android_ekran_b64_bayt=$EB"
	if [ "$EB" -gt 1000 ]; then
		konsol "---- ANKA ANDROID EKRAN B64 BASLA ----"
		dokum_konsol < /tmp/anka-android-ekran.b64
		konsol ""
		konsol "---- ANKA ANDROID EKRAN B64 SON ----"
	fi
else
	emit "android_ekran=yok screencap bos dondu"
fi
emit "done rc=0 uygulama_pid=${PROC:-yok} pencere=${PENCERE:-yok}"
