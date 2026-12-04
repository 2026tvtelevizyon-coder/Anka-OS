# Anka OS — Durum Raporu

**Sürüm:** `v0.2.0-alpha` · **Tarih:** 2026-10-31 · **Dal:** `arena/e12108ea-anka-os` (PR #1)

## İndirilebilir ISO

| | |
|---|---|
| Sürüm | [v0.2.0-alpha.b21](https://github.com/2026tvtelevizyon-coder/Anka-OS/releases/tag/v0.2.0-alpha.b21) (en güncel `b*` sürümü kullanın) |
| Dosya | `anka-os-0.2.0-alpha-amd64.iso` (~1.4 GB) + `.sha256` |
| Mimari | x86_64, UEFI + BIOS (hybrid) |
| Kök dosya sistemi | ~3 GB squashfs, Debian 13 (trixie) |
| Çekirdek | Debian `linux-image-amd64` — binder desteği **modül olarak içinde** (`binder_linux`, açılışta otomatik yükleniyor; Debian bug #1033176) |

USB'ye yazma:

```bash
sha256sum -c anka-os-0.2.0-alpha-amd64.iso.sha256
sudo dd if=anka-os-0.2.0-alpha-amd64.iso of=/dev/sdX bs=4M status=progress oflag=sync
```

Açılışta otomatik giriş: kullanıcı **anka**, şifre **anka** (yerel sudo şifresiz).

## Doğrulanan şeyler (otomatik, CI'da — kanıtlı)

| Kontrol | Sonuç | Kanıt |
|---|---|---|
| APK motoru birim testleri | **72/72 geçti** | `test.yml` koşuları |
| Kabuk mantık testleri | **13/13 + desktop_model 25/25 geçti** | `test.yml` koşuları |
| Gerçek APK'lar üzerinde parser | **334 dosya → 324 başarılı**, 10 hata gerçekten bozuk dosyalar | test günlüğü |
| ISO içerik doğrulaması | kabuk, anka-apk, otostart, MIME, servisler, duvar kâğıdı, **SVG ikonlar**, rc.xml, çekirdek+initrd yerinde | her ISO koşusunda `ISO Icerik` bildirimi |
| ISO açılış testi (QEMU) | **geçti** — `ANKA_BOOT_OK`, systemd, otomatik giriş | `boot-test.sh` günlüğü |
| **Arayüz çizimi (QEMU + ekran görüntüsü)** | **geçti** — görev çubuğu ekranın ALTINDA, Windows düzeni: Başlat (Anka logosu), sabit uygulama ikonları (Dosyalar, Firefox, Terminal, APK Kur), tepsi (ses/ağ/güç) + saat; duvar kâğıdı ve masaüstü simgeleri görünüyor | sürüm eklerindeki `*.png` ekran görüntüleri (b21+); kullanıcı tarafından da görsel olarak onaylandı |
| SHA-256 | sürüm ekinde (`*.sha256`) | |

Not: Ekran görüntüsü kanıtı b19'da ilk kez çubuğu boyanmış (ancak ekran ortasında) gösterdi;
b21'de çubuk alta sabitlendi ve elle yazılmış SVG ikonlarla (`design/icons/`) yeniden çizildi.
Kök nedenler: GTK4 `CssProvider.load_from_data` çağrı biçimi (b19'da düzeltildi) ve labwc
`windowRule identifier=` kuralının app_id eşleştirmesi (`title=` kurallarına geçildi, b21).

## Bu sürümde ne ÇALIŞIYOR

- Canlı ISO açılıyor, otomatik giriş yapılıyor, Türkçe locale + TR klavye.
- Wayland oturumu (labwc) + **tamamı bize ait GTK4 kabuk**: altta görev çubuğu (Windows düzeni,
  SVG ikonlu), üst panel, uygulama başlatıcı (ızgara + arama), masaüstü simgeleri, kendi CSS temamız.
- APK motoru (analiz tarafı): `anka-apk info/install/list/launch/doctor`, AXML + ARSC ayrıştırma,
  izin analizi, uyumluluk denetimi, `.desktop` + ikon üretimi.
- `.apk` dosyaları MIME kaydıyla Anka Paketçisi'ne bağlı; çift tıklayınca sihirbaz açılıyor.
- **İkon seti kullanıcının Drive paketinden geliyor** (`ANKA-OS-Tum-Ikonlar-SVG.zip`: 192 ikon × 2 stil = 384 SVG + `manifest.json`).
  Görev çubuğu "Görev Çubuğu (Düz)", masaüstü "Masaüstü (Neon Cam)" stiliyle çiziliyor; paketin tamamı kaynak olarak
  `design/icons/paket/` altında duruyor, ISO'ya `/usr/share/anka/icons` olarak giriyor (görev çubuğu + masaüstü kabuk kodu bağlı).

## Bu sürümde ne ÇALIŞMIYOR (dürüst liste)

| Konu | Neden | Plan |
|---|---|---|
| **APK çalıştırma** | Waydroid ISO'da; Android imajı kullanıcı tarafından indiriliyor | **Faz B kanıtlandı (b29):** Debian 13 çekirdeği binder'ı modül taşıyor (`CONFIG_ANDROID_BINDER_IPC=m`; ISO içerik testi `binder_linux.ko.xz` dosyasını gördü, `ok=21 eksik=0`). Açılışta modül yükleniyor ve `/dev/binder,/dev/hwbinder,/dev/vndbinder` oluşuyor (QEMU tanısı). **binderfs Debian çekirdeğinde YOK** (`CONFIG_ANDROID_BINDERFS` config'te yok, `mount -t binder` → unknown filesystem) → legacy aygıtlar kullanılıyor; Debian da Waydroid'i kendi çekirdeğine aynı koşullarda paketliyor. Faz C kapandı: waydroid+lxc+nftables+python3-gbinder ISO'da, `waydroid-container.service` active. Faz D'de canlı oturumda `waydroid init` + gerçek APK kurulumu CI'da kanıtlandı (`init_done rc=0`, `install_done rc=0`); kurulum iki bağımsız kaynakla doğrulandı (koşu 20: `list=Name: NewPipe`, `pm=package:org.schabi.newpipe`); uygulama penceresinin doğrulaması sürüyor |
| Kurulum (diske) | Calamares henüz yok | Faz E |
| Gerçek donanım | Hiç fiziksel makinede test edilmedi; tüm kanıtlar QEMU'dan | Faz E sonrası donanım döngüsü |
| Ayarlar / dosya yöneticisi | Çalışır ama temel düzeyde | sonraki fazlar |
| GPU / WiFi / uyku / yazıcı | Yalnızca gerçek donanımda test edilebilir | `anka doctor` raporu ile |

`anka doctor` eksikleri Türkçe raporlar:

```
$ anka-apk doctor
[✗] Binder aygıtı: binder aygıtı yok (/dev/binder)
    → Çekirdek binder desteği olmadan Android katmanı çalışmaz. linux-image-anka paketini kurun.
```

## Merdiven (fazlar) ve anlık durum

| Faz | Hedef | Durum |
|---|---|---|
| **A — Görsel** | Alt görev çubuğu + SVG ikonlar + masaüstü, ekran görüntüsüyle kanıtlı | **TAMAM** (b21 ekran görüntüleri, kullanıcı onaylı) |
| **B — Binder** | Debian çekirdeğinde binder etkin: modül açılışta yükleniyor, üç legacy aygıt oluşuyor; ISO içerik testi modülü doğruluyor; `anka doctor` binder ✓ | **KAPANDI (b29 kanıtlı)** — binderfs Debian çekirdeğinde olmadığı için legacy aygıtlarla; özel çekirdek hattı (`kernel/`) rafa kaldırıldı (gerek kalmadı + 2 çekirdekli koşucu). `kernel.yml` yalnızca elle tetiklenir. Masaüstü simgeleri + başlatıcıdaki GTK4 API hataları (`set_child`/`set_maximized`) düzeltildi, b30 koşusunda görsel doğrulama bekleniyor |
| **C — Waydroid** | ISO'ya waydroid + lxc + nftables + python3-gbinder (trixie-backports); Ayarlar → Android → "Android katmanını hazırla" (waydroid init) | **KAPANDI (b31 kanıtlı)** — yayın `v0.2.0-alpha.b31` (2026-11-03T13:41:09Z, sha `2bcbcbf`). ISO içerik testi `ok=23 eksik=0`, boyut 3.1G. Konuk tanısı: `waydroid_bin=/usr/bin/waydroid | waydroid_svc=active | binder=/dev/binder,/dev/hwbinder,/dev/vndbinder | binder_mod=1`. Android sistem imajı bilerek ISO'ya gömülmedi (~1 GB); kullanıcı Ayarlar'daki düğmeyle indirir |
| **D — APK kanıtı** | Canlı ISO içinde Waydroid'i kur, gerçek bir APK'yı (NewPipe v0.27.2) indir/kur/çalıştır; kanıt = seri konsoldaki `ANKA_APKPROOF` satırları + `03-apk-kanit` ekran görüntüsü | **SÜRÜYOR — kurulum iki bağımsız kaynakla DOĞRULANDI, pencere doğrulaması kaldı.** Koşu `47049696005` (run 20, sha `722a052`, 51 dk): `android_acildi=evet(1021sn) boot=1 sdk=33 ip=192.168.240.112` → `install_done rc=0` → **`list=Name: NewPipe;packageName: org.schabi.newpipe;` ve `pm=package:org.schabi.newpipe;`** (ilk kez hem waydroid uygulama listesi hem konteyner içi Android paket yöneticisi paketi görüyor) → ama `appsayi=0 konteyner=Container:FROZEN` ve `pencere YOK pid=yok`. **Kök neden waydroid kaynağında bulundu:** `suspend_action` varsayılanı `freeze`; Android ekranı karardığında `IHardware.suspend()` çağrılıyor ve waydroid konteyneri donduruyor (`tools/services/hardware_manager.py:27`). Üstüne `waydroid shell`/`app list`/`app install` donmuş konteyneri geçici çözüp iş bitince **yeniden donduruyor** (`tools/helpers/lxc.py:476-531`, `tools/actions/app_manager.py:36,58`) → "Container:RUNNING olana kadar bekle" döngüsü asla kazanamaz (koşu 20'de 10 dk boşa yandı) ve uygulama başlatılsa bile Android donmuş kaldığı için pencere çizilmiyor. Düzeltme: `waydroid container unfreeze` ile durumu açıkça RUNNING'e çekmek, ekranı açık tutmak (`svc power stayon true`, `screen_off_timeout` en büyük değer, `input keyevent 224`), Android'i çizecek gerçek Wayland istemcisini arka planda başlatmak (`waydroid show-full-ui`), `app launch` çıktısını marker'a taşımak (sessiz başarısızlık artık görünür), gerekirse `am start -n org.schabi.newpipe/.MainActivity` ile etkinliği doğrudan başlatmak ve başarısızlıkta gerçek logcat'i basmak. İki eski hata da düzeltildi: `waydroid logcat -d` **geçersiz** bir çağrıydı (`unrecognized arguments: -d`) — Android loguna giden tek yol `waydroid shell -- logcat -d`; ve `BOOT_DEADLINE` 1500→2400 sn (koşu 19, 1545 sn'de boşa başarısız sayıldı; koşu 20 aynı imajla 1021 sn'de açıldı — TCG+swiftshader açılışı değişken). Önceki eşikler: `init_done rc=0` (koşu `46938582784`), Android açılışı `evet(740sn)` (koşu `46972466132`, `ro.hardware.egl=swiftshader` ile), altyapı: 24G virtio veri diski `/var/lib/waydroid`'e bağlı + `-cpu max` (SSSE3/SSE4.2). **Henüz kanıtlanmayan:** uygulama penceresi/PID ve `03-apk-kanit` görüntüsünde NewPipe'ın görünmesi |
| **E — Kurulum** | Calamares + diske kurulum + kalıcılık | sıradaki |

### Faz D teknik günlük (koşu 17-27, kanıt zinciri)

- **Kosu 17/18/20:** Android gercekten acildi (`evet(740sn)` / `evet(572sn)` / `evet(1021sn)`, `boot=1 sdk=33`).
  Kosu 20'de kurulum IKI bagimsiz kaynakla dogrulandi: `list=Name: NewPipe;packageName: org.schabi.newpipe;`
  ve `pm=package:org.schabi.newpipe;`.
- **Kosu 20 analizi:** waydroid `suspend_action=freeze` varsayilani; ekran kararinca `IHardware.suspend()`
  konteyneri donduruyor (`tools/services/hardware_manager.py:27`); `waydroid shell/app list/app install`
  donmus konteyneri gecici cozip is bitince yeniden donduruyor (`tools/helpers/lxc.py:476-531`).
- **Kosu 22:** Android ~13. dk'da SICAK KAPATMAYA gecti (`powerctl_shutdown_time_ms`) ve kendi init'i
  kapatma yolunda segfault oldu (`InitFatalReboot: signal 11`, PropertyServiceThread).
- **Kosu 23/24:** `FROZEN` cgroup'a giren `lxc-attach` D-state'e duser; `timeout` olduremez -> dongu
  deadlock'u. Duzeltme: tur basinda `buzu_coz` + `--kill-after`.
- **Kosu 24/25:** `timeout` torunu D-state'te BORUYU acik tutar; `tr|tail` EOF gormez -> komut ikamesi
  sonsuza dek bekler. Duzeltme: `wsh()` yardimcisi, waydroid ciktisi boruya degil DOSYAYA.
- **Kosu 26 (`set -x` sucustu):** gercek katil Android init'in `Could not find
  android.hardware.sensors@1.0::ISensors/default for ctl.interface_start` yeniden-deneme seli; seri
  konsol tamponu dolunca `/dev/console`'a yazan her komut (emit/iz/nabiz) SONSUZA dek bloklaniyor.
  Duzeltme (`d1f59ab`): `lxc.console.path = /var/log/anka-android-console.log` (sel dosyaya akar).
  Bu sel olasiliksal oldugu icin 17/18/20 gecmis, 19/21-26 olmustu.
- **2026-12-04 10:18:** GitHub Actions hesap odemesi nedeniyle tum kosular reddedildi; repo
  kullanici karariyla **public** yapildi (public repolarda Actions ücretsiz) ve kanit kosusu yeniden
  tetiklendi. Pencere kaniti (`pencere var` + `03-apk-kanit` goruntusu) hâlâ bu kosuyu bekliyor.

## Nasıl test edilir (kendi makinende)

```bash
# 1) ISO'yu USB'ye yaz, aç
# 2) açıldıktan sonra:
anka-apk doctor                       # 16 kontrol, Türkçe teşhis
anka-apk info /path/bir.apk --check   # APK analizi + uyumluluk
```
