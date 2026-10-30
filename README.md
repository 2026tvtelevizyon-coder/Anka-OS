# Anka OS

Debian tabanlı, arayüzü tamamen kendimize ait, **APK dosyalarını çift tıklamayla kurup çalıştıran**
bir masaüstü işletim sistemi projesi.

**Durum:** `v0.1.0-alpha` — canlı ISO yayında ve QEMU'da açılış testinden geçti.
Güncel durum ve indirme: [docs/STATUS.md](docs/STATUS.md)

| Bileşen | Klasör | Durum |
|---|---|---|
| APK motoru (AXML/ARSC parser, kurulum, doctor) | [`pkgs/anka-apk`](pkgs/anka-apk) | ✅ 72 test |
| Masaüstü kabuğu (panel, launcher, APK sihirbazı) | [`pkgs/anka-shell`](pkgs/anka-shell) | ✅ 13 test, alpha |
| ISO hattı (live-build, Türkçe, otomatik giriş) | [`distro`](distro) | ✅ CI'da derleniyor |
| Plan ve yol haritası | [`docs/PLAN.md`](docs/PLAN.md) | — |
| Durum raporu + ISO indirme | [`docs/STATUS.md`](docs/STATUS.md) | ✅ |
| Kurulum / derleme / test | [`docs/BUILD.md`](docs/BUILD.md) | — |

## Hızlı başlangıç

```bash
# APK motorunu hiçbir şey kurmadan dene
cd pkgs/anka-apk && python3 -m pytest -q
PYTHONPATH=. python3 -m ankapk.cli info /yol/uygulama.apk --check

# ISO üret (Debian 13, root)
sudo bash distro/build-iso.sh
```

ISO indirmek için: depo **Releases** sayfası veya **Actions → ISO** artefaktları.

## Mimari

```
Anka Kabuğu (GTK4 + Wayland) → Anka APK Katmanı (Waydroid/LXC) → Debian 13 tabanı
```

APK'lar çalıştırılabilir dosyalar değildir; Android çalışma zamanı gerektirirler. Bu yüzden
"doğrudan açma" deneyimi Waydroid konteyneri üzerinden sağlanır: çift tık → Anka Paketçisi →
kurulum → launcher'da simge → normal masaüstü penceresi.
