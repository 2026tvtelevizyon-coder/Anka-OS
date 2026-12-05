# Anka OS — Kurulum, Test ve ISO Üretimi

## 1. APK motorunu denemek (herhangi bir Linux'ta, kurulum gerekmez)

```bash
cd pkgs/anka-apk
python3 scripts/fetch_fixtures.py     # gerçek test APK'ları (isteğe bağlı)
python3 -m pytest -q                  # 72 test

# kendi APK'nızı inceleyin
PYTHONPATH=. python3 -m ankapk.cli info /yol/uygulama.apk --check
```

Örnek çıktı:

```
Ad           : A2DP Volume
Paket        : a2dp.Vol
Sürüm        : 2.12.9.2 (kod 137)
SDK          : min 15 · hedef 25
ABI          : saf Java/Kotlin (native kod yok)
İmza         : v1
İzinler      :
  ▲ Hassas konum (android.permission.ACCESS_FINE_LOCATION)
  ! Dosyaları değiştirme (android.permission.WRITE_EXTERNAL_STORAGE)
Uyumluluk    : Kurulabilir, dikkat: Hassas izinler: …
```

Waydroid kurulu bir sistemde:

```bash
sudo waydroid init            # Android imajını indirir (ilk seferde)
PYTHONPATH=. python3 -m ankapk.cli doctor      # 16 kontrol, Türkçe teşhis
PYTHONPATH=. python3 -m ankapk.cli install uygulama.apk
PYTHONPATH=. python3 -m ankapk.cli list
PYTHONPATH=. python3 -m ankapk.cli launch a2dp.Vol
```

## 2. Masaüstü kabuğunu denemek

```bash
sudo apt install python3-gi gir1.2-gtk-4.0 libgtk-4-1   # Debian/Ubuntu
PYTHONPATH=pkgs/anka-shell python3 -m anka_shell
```
Wayland oturumunda (labwc/sway/GNOME) çalışır. `gtk4-layer-shell` varsa panel ekrana sabitlenir.
Bir `.apk` dosyasını argüman olarak verirseniz kurulum sihirbazı açılır:

```bash
PYTHONPATH=pkgs/anka-shell python3 -m anka_shell /indirilen/uygulama.apk
```

## 3. ISO üretmek

Gereksinimler: Debian 13 ortamı (veya Docker), root, `live-build`, `debootstrap`,
`squashfs-tools`, `xorriso`, `isolinux`, `syslinux-common`, `grub-efi-amd64-bin`, `grub-pc-bin`.

```bash
sudo bash distro/build-iso.sh
# çıktı: distro/out/anka-os-0.1.0-alpha-amd64.iso  (+ .sha256)
```

Docker ile (temiz ortam, CI'ın yaptığı):

```bash
docker run --rm --privileged -v "$PWD":/work -w /work debian:trixie bash -c '
  apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    live-build debootstrap squashfs-tools xorriso isolinux syslinux-common \
    grub-efi-amd64-bin grub-pc-bin mtools dosfstools zstd file ca-certificates
  bash distro/build-iso.sh'
```

ISO'yu USB'ye yazma:

```bash
sudo dd if=distro/out/anka-os-0.1.0-alpha-amd64.iso of=/dev/sdX bs=4M status=progress oflag=sync
# veya: sudo cp ... /dev/sdX  (dosya adı .iso olduğu için GNOME/KDE de yazabilir)
```

Açılışta otomatik giriş yapılır (`anka` kullanıcısı, şifresiz sudo). Masaüstü kabuğu
labwc oturumunda otomatik başlar.

## 4. GitHub Actions ile ISO

`ISO` iş akışı (`Actions → ISO → Run workflow`) Debian 13 konteynerinde imajı üretir ve
`anka-os-iso` artefaktı olarak yükler. Derleme günlüğü hata durumunda `build-log` artefaktındadır.

## 5. Bilinen sınırlar (v0.1.0-alpha)

| Konu | Durum |
|---|---|
| Waydroid / APK çalıştırma | **ISO'ya dahil değil.** Çekirdek binder desteği yerleşik değil → `anka doctor` uyarır. Sonraki adım: `linux-image-anka`. |
| ISO açılışı | QEMU'da (TCG) doğrulandı: çekirdek + live-boot + systemd, `ANKA_BOOT_OK`, `anka login:` |
| Grafik hızlandırma | Labwc + Mesa yazılım çizimi güvenli varsayılan. |
| Kurulum (Calamares) | Henüz yok; ISO canlı oturum olarak çalışır. |
| Panel sabitleme | `gtk4-layer-shell` varsa; yoksa normal pencere. |
| Gerçek donanım testi | GPU/WiFi/uyku yalnızca kullanıcı makinesinde doğrulanabilir. |

## 6. Sorun giderme

- **Kabuk açılmıyor:** `journalctl --user -b`, `labwc -d` çıktısına bakın; `WAYLAND_DISPLAY` tanımlı mı?
- **APK kurulmuyor:** `anka doctor` çıktısını paylaşın; en sık neden `binder` aygıtının olmaması.
- **ARM-only APK:** Ayarlar → Android → ARM çeviri katmanı (lisansı size ait) veya x86_64 sürümünü indirin.
- **Pencere açılmıyor:** `waydroid session start` ve `persist.waydroid.multi_windows true` gerekir.
