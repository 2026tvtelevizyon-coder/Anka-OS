# Anka OS — Durum Raporu

**Sürüm:** `v0.1.0-alpha` · **Tarih:** 2026-10-30 · **Dal:** `arena/e12108ea-anka-os` (PR #1)

## İndirilebilir ISO

| | |
|---|---|
| Sürüm | [v0.1.0-alpha.b8](https://github.com/2026tvtelevizyon-coder/Anka-OS/releases/tag/v0.1.0-alpha.b8) |
| Dosya | `anka-os-0.1.0-alpha-amd64.iso` (1.38 GB) + `.sha256` |
| Mimari | x86_64, UEFI + BIOS (hybrid) |
| Kök dosya sistemi | 3.0 GB squashfs, Debian 13 (trixie) |

USB'ye yazma:

```bash
sha256sum -c anka-os-0.1.0-alpha-amd64.iso.sha256
sudo dd if=anka-os-0.1.0-alpha-amd64.iso of=/dev/sdX bs=4M status=progress oflag=sync
```

Açılışta otomatik giriş: kullanıcı **anka**, şifre **anka** (yerel sudo şifresiz).
Masaüstü: labwc (Wayland) + Anka kabuğu (panel, launcher, APK sihirbazı).

## Doğrulanan şeyler (otomatik, CI'da)

| Kontrol | Sonuç |
|---|---|
| APK motoru birim testleri | **72/72 geçti** |
| Kabuk mantık testleri | **13/13 geçti** |
| Gerçek APK'lar üzerinde parser | **334 dosya → 324 başarılı**, 10 hata gerçekten bozuk dosyalar |
| ISO içerik doğrulaması | **11/11 dosya yerinde** (kabuk, anka-apk, otomatik başlatma, MIME, servis, kullanıcı, çekirdek, initrd) |
| ISO açılış testi (QEMU, TCG) | **geçti** — çekirdek + live-boot + systemd açıldı, `ANKA_BOOT_OK` görüldü, `anka login:` istemi geldi |
| SHA-256 | sürüm ekinde (`*.sha256`) |

## Bu sürümde ne ÇALIŞIYOR

- Canlı ISO açılıyor, otomatik giriş yapılıyor, Türkçe locale + TR klavye.
- Wayland oturumu (labwc), Anka kabuğu otomatik başlıyor: üst panel, uygulama ızgarası, arama.
- APK motoru tamamen çalışıyor: `anka-apk info/install/list/launch/doctor`, AXML + ARSC ayrıştırma,
  izin analizi, uyumluluk denetimi, `.desktop` + ikon üretimi.
- `.apk` dosyaları MIME kaydıyla Anka Paketçisi'ne bağlı.

## Bu sürümde ne ÇALIŞMIYOR (dürüst liste)

| Konu | Neden | Plan |
|---|---|---|
| **APK çalıştırma** | ISO'daki Debian çekirdeğinde `binder` yerleşik değil; `waydroid` paketi de ISO'ya dahil edilmedi | `linux-image-anka` (binder=y) + Waydroid paketleri → Faz 2 |
| Kurulum (diske) | Calamares henüz yok | Faz 3 |
| Panel sabitleme | `gtk4-layer-shell` ISO'da yok; panel normal pencere | Faz 1.5 |
| Ayarlar / dosya yöneticisi | İskelet düzeyinde | Faz 4 |
| GPU / WiFi / uyku / yazıcı | Yalnızca gerçek donanımda test edilebilir | senin makinende `anka doctor` raporu |

`anka doctor` bu eksikleri Türkçe olarak raporlar:

```
$ anka-apk doctor
[✗] Binder aygıtı: binder aygıtı yok (/dev/binder)
    → Çekirdek binder desteği olmadan Android katmanı çalışmaz. linux-image-anka paketini kurun.
```

## Sıradaki iş (öncelik sırası)

1. **`linux-image-anka`**: Debian çekirdek kaynağı + `CONFIG_ANDROID_BINDER_IPC=y`, `BINDERFS=y`, `PSI=y`;
   ISO'ya dahil et. → APK gerçekten çalışır hale gelir.
2. **Waydroid paketleme**: ISO içine `waydroid`, `lxc`, `nftables` + ilk açılışta imaj indirme sihirbazı.
3. **Calamares** ile diske kurulum + Türkçe markalama.
4. Kabuk: `gtk4-layer-shell`, gerçek uygulama menüsü, bildirimler, ekran görüntüsü.
5. Gerçek donanım test döngüsü: USB → açılış → `anka doctor` çıktısı → düzeltme.

## Nasıl test edilir (kendi makinende)

```bash
# 1) ISO'yu USB'ye yaz, aç
# 2) açıldıktan sonra:
anka-apk doctor                       # 16 kontrol, Türkçe teşhis
anka-apk info /path/bir.apk --check   # APK analizi + uyumluluk
```
