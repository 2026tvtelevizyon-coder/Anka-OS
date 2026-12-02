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

## Bu sürümde ne ÇALIŞMIYOR (dürüst liste)

| Konu | Neden | Plan |
|---|---|---|
| **APK çalıştırma** | Waydroid ISO'da; Android imajı kullanıcı tarafından indiriliyor | **Faz B kanıtlandı (b29):** Debian 13 çekirdeği binder'ı modül taşıyor (`CONFIG_ANDROID_BINDER_IPC=m`; ISO içerik testi `binder_linux.ko.xz` dosyasını gördü, `ok=21 eksik=0`). Açılışta modül yükleniyor ve `/dev/binder,/dev/hwbinder,/dev/vndbinder` oluşuyor (QEMU tanısı). **binderfs Debian çekirdeğinde YOK** (`CONFIG_ANDROID_BINDERFS` config'te yok, `mount -t binder` → unknown filesystem) → legacy aygıtlar kullanılıyor; Debian da Waydroid'i kendi çekirdeğine aynı koşullarda paketliyor. Faz C kapandı: waydroid+lxc+nftables+python3-gbinder ISO'da, `waydroid-container.service` active. Faz D'de canlı oturumda `waydroid init` + gerçek APK kurulumu CI'da kanıtlandı (`init_done rc=0`, `install_done rc=0`); kurulumun liste doğrulaması sürüyor |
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
| **D — APK kanıtı** | Canlı ISO içinde Waydroid'i kur, gerçek bir APK'yı (NewPipe v0.27.2) indir/kur/çalıştır; kanıt = seri konsoldaki `ANKA_APKPROOF` satırları + `03-apk-kanit` ekran görüntüsü | **SÜRÜYOR — kritik eşik aşıldı, doğrulama eksik.** Koşu `46938582784` (etiket `apk-proof-7`, sha `571dd0a`) gerçek kanıt üretti: `cpu=ssse3 sse4_2` → `disk=veri_diski=/dev/vda baglandi bos=23G yaz=evet` → `ota dns=var http=200/75914b cfg=yok ca=148` → **`init_done rc=0`** (Android imajı gerçekten indi/kuruldu) → `status Session:RUNNING Container:RUNNING Wayland display:wayland-0` → **`install_done rc=0`** → `done rc=0`. **İkinci eşik de aşıldı:** koşu `46972466132`'de Android gerçekten açıldı — `android_acildi=evet(740sn) boot=1 sdk=33 ip=192.168.240.112` ve `init.svc.*` durumları (surfaceflinger/zygote/servicemanager/vold) `running`, crash yok. Bunu sağlayan, 3D'siz ortamda SurfaceFlinger'ın çökme döngüsünü kıran yazılım işleme ayarı (`ro.hardware.gralloc=default` + `ro.hardware.egl=swiftshader`, `waydroid upgrade -o` ile uygulandı; QEMU GL kipi yedeğe düştüğü için `dri=yok`). **Ama `list=BOS`**: `waydroid app list` paketi göstermedi, yani kurulum henüz bağımsız ikinci kaynakla doğrulanmadı; ekran görüntüsü boş masaüstüydü (uygulama penceresi yok). `8c0349e` bunu sıkılaştırıyor: konteyner içindeki Android paket yöneticisi de sorgulanıyor (`waydroid shell -- pm list packages`), ikisi de boş kalırsa koşu **başarısız** sayılıyor (sessiz yeşil yok), başlatma `waydroid app launch` + `pidof` ile ölçülüyor. Bu arada iki altyapı engeli kökünden çözüldü: (1) canlı oturumda kök `overlay` ve üst katman tmpfs'te yalnızca 2.2 GB boştu, Waydroid VANILLA imajı ise 847 MB zip + ~2 GB `system.img` istiyor → QEMU'ya virtio veri diski takılıp `/var/lib/waydroid`'e bağlanıyor (`var-lib-waydroid.mount`); (2) QEMU'nun varsayılan sanal CPU'su SSSE3/SSE4.2 sunmuyordu, `waydroid/tools/helpers/arch.py` bunu denetleyip `ValueError: x86/x86_64 CPU must support SSSE3!` ile düşüyordu → `-cpu max`. **Ekran görüntüsü henüz görsel olarak doğrulanmadı** (NewPipe penceresinin görünür olduğu teyit edilmedi) |
| **E — Kurulum** | Calamares + diske kurulum + kalıcılık | sıradaki |

## Nasıl test edilir (kendi makinende)

```bash
# 1) ISO'yu USB'ye yaz, aç
# 2) açıldıktan sonra:
anka-apk doctor                       # 16 kontrol, Türkçe teşhis
anka-apk info /path/bir.apk --check   # APK analizi + uyumluluk
```
