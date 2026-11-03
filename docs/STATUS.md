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
| **APK çalıştırma** | Waydroid paketleri ISO'da değil | **Faz B kanıtlandı (b29):** Debian 13 çekirdeği binder'ı modül taşıyor (`CONFIG_ANDROID_BINDER_IPC=m`; ISO içerik testi `binder_linux.ko.xz` dosyasını gördü, `ok=21 eksik=0`). Açılışta modül yükleniyor ve `/dev/binder,/dev/hwbinder,/dev/vndbinder` oluşuyor (QEMU tanısı). **binderfs Debian çekirdeğinde YOK** (`CONFIG_ANDROID_BINDERFS` config'te yok, `mount -t binder` → unknown filesystem) → legacy aygıtlar kullanılıyor; Debian da Waydroid'i kendi çekirdeğine aynı koşullarda paketliyor. Faz C: Waydroid paketleri |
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
| **C — Waydroid** | ISO'ya waydroid + lxc + nftables (trixie-backports); Ayarlar → Android → "Android katmanını hazırla" (waydroid init) | **SÜRÜYOR** — paketler + servis + buton eklendi (b31 koşusu); içerik testi `/usr/bin/waydroid` + `/usr/bin/lxc-start` arayacak |
| **D — APK kanıtı** | CI'da örnek APK'yı kur + pencerede çalıştır, ekran görüntüsü | sıradaki |
| **E — Kurulum** | Calamares + diske kurulum + kalıcılık | sıradaki |

## Nasıl test edilir (kendi makinende)

```bash
# 1) ISO'yu USB'ye yaz, aç
# 2) açıldıktan sonra:
anka-apk doctor                       # 16 kontrol, Türkçe teşhis
anka-apk info /path/bir.apk --check   # APK analizi + uyumluluk
```
