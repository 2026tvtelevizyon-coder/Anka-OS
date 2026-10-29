# Anka OS

Debian tabanlı, arayüzü tamamen kendimize ait, APK dosyalarını çift tıklamayla kurup çalıştıran
bir masaüstü işletim sistemi projesi.

**Durum:** planlama (kod yazımı henüz başlamadı)

- Yol haritası ve mimari: [docs/PLAN.md](docs/PLAN.md)

## Özet mimari

```
Anka Kabuğu (GTK4 + Wayland)  →  Anka APK Katmanı (Waydroid/LXC)  →  Debian 13 tabanı
```
