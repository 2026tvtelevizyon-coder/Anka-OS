# Anka OS — Uygulama Planı (v1)

> Hedef: Debian tabanlı, **arayüzü tamamen bize ait**, **APK dosyalarını çift tıklamayla kuran ve çalıştıran**,
> günlük kullanılabilir bir masaüstü işletim sistemi.
> Belge tarihi: 2026-10-29 · Durum: taslak (onay bekliyor)

---

## 1. Bir cümlelik mimari

**Debian 13 (trixie) çekirdek + systemd + Wayland oturumu + kendi yazdığımız GTK4 kabuk (panel/launcher/ayarlar/dosya yöneticisi) + Waydroid tabanlı APK katmanı + live-build ile üretilen kendi ISO'muz.**

```
┌──────────────────────────────────────────────────────────────┐
│  ANKA KABUĞU (bizim kodumuz, GTK4 + Wayland istemcisi)       │
│  panel · launcher · dock/taskbar · bildirimler · kilit        │
│  Anka Ayarlar · Anka Dosyalar · Anka Paketçisi (APK) · tema   │
├──────────────────────────────────────────────────────────────┤
│  ANKA APK KATMANI                                            │
│  MIME kaydı → AXML/APK analiz → kurulum sihirbazı →          │
│  waydroid app install → .desktop üretimi → pencere olarak aç │
├──────────────────────────────────────────────────────────────┤
│  Waydroid (LXC konteyner, Android 13/16 imajı)  │  Yerel     │
│  binder + ashmem (çekirdekte yerleşik)          │  Linux app │
├──────────────────────────────────────────────────────────────┤
│  Wayland compositor (labwc/wlroots) · PipeWire · NetworkManager│
├──────────────────────────────────────────────────────────────┤
│  Debian 13 tabanı · linux-image-anka (Debian config + binder) │
└──────────────────────────────────────────────────────────────┘
```

## 2. Kritik gerçek: "APK'yı doğrudan açmak" ne demek?

APK **çalıştırılabilir dosya değil**, Android için derlenmiş bir paket: içinde Dalvik/ART bytecode (DEX),
Android framework API çağrıları, native kütüphaneler var. Linux çekirdeği bunu kendi başına çalıştıramaz.
Dünyada bunun tek yaygın yolu **Android çalışma zamanını konteyner içinde barındırmak** (Waydroid, Anbox, ChromeOS ARC).

Yani hedefimiz şu şekilde gerçekçi ve **kullanıcı açısından "doğrudan"** olacak:

1. Kullanıcı `.apk` dosyasına çift tıklar (veya Dosyalar/indirmeler'den açar).
2. **Anka Paketçisi** açılır: ikon, isim, sürüm, izinler, uyumluluk uyarıları (Türkçe, sade dil).
3. "Kur" → arka planda Waydroid'e kurulur, ilerleme gösterilir.
4. Uygulama launcher'a ve dock'a düşer; açıldığında **normal bir masaüstü penceresi** olarak görünür (multi-window).
5. Kaldırma, güncelleme, depolama yönetimi aynı arayüzden.

**Sınırlar (baştan söylüyorum):**
- Native Linux hızı değil; Waydroid/konteyner hızı. Basit uygulamalarda fark hissedilmez, ağır oyunlarda hissedilir.
- Google Play Hizmetleri **yok** (lisans gereği varsayılan gelmez). Buna bağımlı uygulamalar uyarı verir (WhatsApp, YouTube vb. çoğu uygulama çalışır; bazıları çalışmaz). İsteğe bağlı "Play ekle" adımı belgelenir, varsayılan kapalı.
- Yalnızca `arm64` derlenmiş uygulamalar x86_64'te doğrudan çalışmaz → opt-in çeviri katmanı (libndk/houdini) sunulur, lisansı gri olduğu için varsayılan kapalı.
- DRM'li uygulamalar (Netflix HD, banka uygulamalarının bir kısmı) çalışmayabilir.
- **NVIDIA** GPU'larda Waydroid sorunlu (yazılım render yavaş) → uyarı + belge.

## 3. Bileşenler ve sahiplik

| Bileşen | Nereden | Bizim işimiz |
|---|---|---|
| Çekirdek | Debian `linux-source-6.12` + kendi config'imiz | `CONFIG_ANDROID_BINDER_IPC=y`, `BINDERFS=y`, PSI, loop, netlink → `linux-image-anka` paketi (DKMS kırılganlığı yok) |
| Init / servisler | systemd | kendi unit'lerimiz, açılış süresi hedefi |
| Compositor | labwc (wlroots) | bizim kabuk istemcileri; ileride kendi compositor'ımıza geçiş kapısı açık |
| Kabuk (panel, launcher, dock, bildirim, kilit, ayarlar, dosyalar) | **%100 bizim** | GTK4 + kendi CSS temamız, kendi ikon setimiz |
| APK katmanı | Waydroid (LXC) | **%100 bizim**: MIME kaydı, AXML parser, kurulum sihirbazı, .desktop üretimi, uyumluluk denetimi, `anka doctor` |
| ISO / kurulum | live-build + Calamares | kendi marka, Türkçe dil, ilk açılış sihirbazı, Plymouth boot teması |
| Paket deposu | reprepro ile imzalı apt repo | kendi paketlerimizin güncelleme kanalı |

Kod dili kararı: **Python 3 + PyGObject (GTK4)** kabuk için (hızlı geliştirme, kullanıcı tarafından kolay düzenlenebilir),
**C/Rust** yalnızca darboğaz olan yerlerde. APK parser saf Python (harici bağımlılık yok) → test edilmesi çok kolay.

**Kilitlenen kararlar (2026-10-29):** Python + GTK4 kabuk · tam ISO + Calamares kurucu ·
yalnızca x86_64 UEFI hedefi · APK = Waydroid, ilk açılışta **isteğe bağlı "Play ekle"** adımı (varsayılan kapalı).

## 4. Depo düzeni (hedef)

```
Anka-OS/
├─ docs/PLAN.md              ← bu belge
├─ design/                   ← web prototip + tasarım token'ları (renk, tipografi, ikon)
├─ pkgs/
│  ├─ anka-apk/              ← APK analiz + kurulum + doctor  (ilk yazılacak gerçek kod)
│  ├─ anka-shell/            ← panel, launcher, dock, bildirim, kilit
│  ├─ anka-settings/
│  ├─ anka-files/
│  ├─ anka-theme/            ← GTK4 CSS, SVG ikonlar, imleç, ses
│  └─ anka-welcome/          ← ilk açılış sihirbazı
├─ kernel/                   ← Debian config üzerine yama + derleme notları
├─ distro/
│  ├─ live-build/            ← auto/config, package-lists, hooks, includes.chroot
│  ├─ calamares/             ← branding + Türkçe modüller
│  └─ Makefile               ← `make iso`, `make test-iso`
├─ tests/                    ← pytest + QEMU boot smoke testleri
└─ .github/workflows/        ← CI: birim test, GTK başsız ekran testi, ISO build + QEMU boot
```

## 5. Fazlar, kabul kriterleri

### Faz 0 — İskelet + APK çekirdek motoru (bu turdan itibaren)
Yapılacaklar: depo düzeni, CI iskeleti, `anka-apk` içinde **APK/AXML parser** (saf Python),
`anka doctor` iskeleti, Türkçe hata mesajları.
- **Kabul:** Gerçek bir APK'dan paket adı, sürüm, izinler, ikon, ABI listesi doğru çıkar; 20+ birim testi geçer.
- **Test:** burada, çevrimdışı, tam olarak çalıştırılabilir.

### Faz 1 — Arayüz tasarımı + kabuk iskeleti
Yapılacaklar: `design/` altında tarayıcıda çalışan **canlı prototip** (panel, launcher, ayarlar, dosyalar, APK sihirbazı ekranları),
tasarım token'ları; sonra bunların GTK4 karşılıkları: panel + launcher + dock + bildirim + kilit ekranı + tema.
- **Kabul:** Prototip tarayıcıda gezilebilir (Arena canlı önizleme); GTK4 sürümü CI'da başsız (headless) açılıp ekran görüntüsü üretir; panel + launcher klavyeyle çalışır.
- **Test:** web prototip anında görülebilir; GTK4 için CI'da Xvfb/broadway + `grim` ekran görüntüsü doğrulaması.

### Faz 2 — Waydroid + "APK'yı doğrudan aç" uçtan uca
Yapılacaklar: `binder` yerleşik çekirdek kontrolü, Waydroid oturum yönetimi (aç/kapat/durum), multi-window modu,
kurulum sihirbazının gerçek `waydroid app install/launch/list/remove` çağrıları, `.desktop` + ikon üretimi, launcher entegrasyonu,
dosya paylaşımı (`~/Android`), `anka doctor` (18 kontrol: binder, PSI, IPv6, loop, GPU, Wayland, imaj sürümü, disk...).
- **Kabul:** Temiz kurulumda: APK çift tık → sihirbaz → kurulum → launcher'da ikon → pencere olarak açılış. Kaldırma ve güncelleme de aynı akıştan.
- **Test:** sahte (mock) Waydroid backend'i ile tüm akış otomatik test edilir; gerçek Waydroid testi ISO VM'inde ve kullanıcının makinesinde `anka doctor` raporuyla.

### Faz 3 — ISO + kurulum
Yapılacaklar: `linux-image-anka` derlemesi, live-build config, Calamares markalama (Türkçe), Plymouth boot teması,
otomatik giriş + greeter, `anka-welcome` ilk açılış sihirbazı (dil/saat/Android imajı indirme).
- **Kabul:** CI'da üretilen ISO QEMU'da UEFI+BIOS açılır, kurulum tamamlanır, yeniden başlatmada masaüstü gelir; USB'ye yazılıp gerçek makinede açılır.
- **Test:** CI'da QEMU/KVM ile otomatik boot + smoke test; gerçek donanım testi sende (USB + log).

### Faz 4 — Günlük kullanım cilası
Yapılacaklar: Anka Ayarlar'ın tüm modülleri, dosya yöneticisi, ekran görüntüsü aracı, güncelleme merkezi (apt + kendi repomuz),
ARM uygulama desteği (opt-in), çoklu dil (TR varsayılan, EN), güç yönetimi, yazdırma, erişilebilirlik, performans (açılış < 15 sn hedef).
- **Kabul:** 1 hafta boyunca günlük kullanım senaryosu (tarayıcı, ofis, medya, APK uygulamaları) hatasız; güncelleme sorunsuz.

## 6. Test matrisi (dürüst versiyon)

| Katman | Nerede test edilir | Otomatik? |
|---|---|---|
| APK/AXML parser, .desktop üretimi, kurulum durum makinesi | bu sandbox (pytest) | ✅ tam |
| Kabuk UI mantığı, ayarlar şeması, tema token lint | bu sandbox + CI | ✅ |
| GTK4 arayüzünün gerçekten açılması, ekran görüntüsü | CI (Xvfb/broadway) | ✅ |
| ISO derlemesi | CI (GitHub Actions, Debian deposuna erişim var) | ✅ |
| Boot + kurulum + masaüstü açılışı | CI'da QEMU/KVM | ✅ |
| Waydroid / gerçek APK kurulumu | ISO VM'i + **senin makinen**, `anka doctor` raporu | ⚠️ yarı |
| GPU, WiFi, ses çipi, uyku, Secure Boot, yazıcı | **sadece senin gerçek donanımın** | ❌ manuel döngü |

Bu sandbox'ta apt deposu, QEMU, KVM **yok** (ölçtüm) → ağır işler GitHub Actions'ta koşacak.
Buradan yapabileceğim: Python mantığı, AXML parser, web prototipi (canlı önizleme), statik analiz, birim testleri.

## 7. Riskler ve önlemler

| Risk | Etki | Önlem |
|---|---|---|
| Waydroid NVIDIA'da kötü | APK katmanı yavaş | `anka doctor` uyarısı, yazılım render yolu, belge |
| Play Hizmetleri yok | Bazı popüler uygulamalar çalışmaz | Uyumluluk uyarısı + opt-in Play talimatı |
| arm64-only APK'lar | Kurulum sonrası açılmaz | Kurulum öncesi ABI kontrolü, net Türkçe hata |
| Kernel binder modülü tutarsızlığı | Waydroid açılmaz | Kendi çekirdeğimizde **yerleşik** binder |
| Secure Boot | İmzasız çekirdek açılmaz | v1'de Secure Boot kapalı + kendi MOK anahtarımızı imzalama yol haritası |
| Firmware eksikliği (WiFi) | Donanım çalışmaz | `non-free-firmware` dahil ISO |
| Kapsam şişmesi | Hiç bitmez | Faz kabul kriterleri; v1'de "yeterince iyi" listesi sabit |

## 8. Zaman beklentisi (dürüst)

- **v0.1** (APK motoru + web prototip + iskelet): birkaç tur.
- **v0.3** (çalışan kabuk + Waydroid akışı, kendi Debian kurulumunda): ~2–4 hafta yoğun çalışma.
- **v1.0 ISO** (kurulabilir, günlük kullanılabilir): ~2–3 ay, çoğu zaman gerçek donanım test döngülerinde geçer.
- **"Pardus seviyesi"** (kurumsal depo, imzalı güncellemeler, donanım sertifikasyonu, dokümantasyon, topluluk): 6–12 ay ve bir ekip.

## 9. İlk somut adım (onay sonrası)

1. `anka-apk` motoru: APK + binary AndroidManifest.xml parser'ı, 20+ pytest testi (bu turda bitebilir).
2. `design/` altında panel + launcher + APK kurulum sihirbazının tarayıcı prototipi (canlı önizleme ile).
3. CI iskeleti: birim test + ISO build + QEMU boot iş akışları.

## 10. Alınan kararlar (2026-10-29)

- [x] Kabuk dili: **Python 3 + PyGObject / GTK4** (darboğazlar için ileride C uzantı)
- [x] v1 dağıtım biçimi: **tam ISO + Calamares kurucu** (UEFI + BIOS, canlı oturum dahil)
- [x] Hedef donanım: **yalnızca x86_64** (UEFI birincil, CSM/BIOS ikincil)
- [x] APK yaklaşımı: **Waydroid konteyneri kabul**; ilk açılış sihirbazında isteğe bağlı "Play Hizmetleri ekle" adımı, **varsayılan kapalı**

### Bu kararların pratik sonuçları

1. **Python + GTK4** → kabuk `anka-shell` paketi olarak `python3-gi` üzerinde çalışır; dağıtımda `.pyc` derlenir,
   açılışta tek bir `anka-session` süreci panel/launcher/dock/bildirimleri yönetir. Tema saf GTK4 CSS olduğu için
   web prototipindeki tasarım neredeyse birebir taşınır.
2. **Tam ISO** → `distro/live-build` ağacı, `linux-image-anka` (binder yerleşik), Calamares markalaması ve
   Plymouth teması zorunlu bileşenler; ISO CI'da üretilip QEMU'da boot edilmeden "bitti" sayılmaz.
3. **x86_64** → tek imaj, tek mimari test matrisi; ARM için ayrı faz yok.
4. **Waydroid + opt-in Play** → Play adımı ayrı bir "uygulama imajı değiştirme" işlemi olarak modellenir
   (`anka-android setup --gapps`), varsayılan akışta çağrılmaz; bu adımın hukuki/lisans metni sihirbaza konur.


---

## 11. Çekirdek binder yaması ile Waydroid arasındaki fark (2026-10-30)

Bunlar birbirinin alternatifi değil, **iki ayrı katman**:

| Katman | Ne yapar | Örnek |
|---|---|---|
| Çekirdek `binder` (`android_binder` + `binderfs`) | Süreçler arası çağrı (IPC) taşıyıcısı. Android'in *tüm* sistem servisleri buna dayanır. | `/dev/binder`, `hwbinder`, `vndbinder` |
| Android kullanıcı alanı | Uygulamaları gerçekten çalıştıran ART/Dalvik sanal makinesi, framework, servisler, SurfaceFlinger | Waydroid konteyneri |

Yani: **binder'lı çekirdek = gerekli altyapı**, **Waydroid = o altyapıyı kullanan Android çalışma zamanı**.
Kendi çekirdeğimiz binder'ı getirir; APK'yı çalıştıran şey hâlâ Waydroid'dir. (Sıfırdan kendi Android
çalışma zamanımızı yazmak, projenin kendisinden kat kat büyük bir iş olurdu.)

### Neden kendi çekirdeğimiz? (binder'ı "yoldan" temin etmenin diğer yollarıyla kıyas)

| Yol | Artısı | Eksisi |
|---|---|---|
| **Kendi çekirdeğimiz (seçilen)** | binder yerleşik (`=y`), DKMS yok, sürüm sabit, çekirdek güncellemesinde kırılmaz, `binderfs` + çoklu aygıt garantili | CI'da ~40 dk derleme, ISO ~100–150 MB büyür, çekirdek güvenlik güncellemelerini biz takip ederiz |
| `anbox-modules-dkms` / `binder_linux-dkms` | Hızlı | Debian depolarından kaldırıldı; her çekirdek güncellemesinde yeniden derleme; sık kırılır |
| Dağıtımın hazır çekirdeği | Bedava | Debian'ın `amd64` çekirdeğinde binder yok → Waydroid açılmaz (bugünkü durum) |
| Android'i tam VM'de çalıştırmak (Android-x86) | Host çekirdeğinde binder gerekmez | GPU hızlandırma yok, ~1.5 GB RAM fazladan, dosya/pano paylaşımı yok, pencere entegrasyonu yok → "çift tıkla aç" deneyimi kaybolur |

### Waydroid'in alternatifleri (aynı işi yapan çalışma zamanları)

| Çözüm | Durum | Not |
|---|---|---|
| **Waydroid** (LXC + host çekirdek) | Aktif, Android 13/16 | En hafif, çoklu pencere var, Wayland ile pencere entegrasyonu; **seçimimiz** |
| Anbox | Bakımsız | Aynı fikir, Android 9'da dondu |
| ARCVM / ChromeOS yaklaşımı | Google'a özel | KVM tabanlı VM + virtio; çok ağır |
| Waydroid + libndk/libhoudini | Eklenti | ARM-only APK'lar için çeviri; lisansı gri, varsayılan kapalı |

### Kullanıcı açısından ne değişir (ISO'ya Waydroid dahil olduğunda)

Öncesi: `anka doctor` → "binder aygıtı yok", APK kurulamaz.
Sonrası: çift tık → Anka Paketçisi → kur → launcher'da ikon → normal masaüstü penceresi.
Değişmeyen sınırlar: Play Hizmetleri yok, DRM'li uygulamalar ve NVIDIA'da performans sorunlu.

---

## 12. Kendi kendini doğrulama planı (kullanıcı testi olmadan)

Kullanıcı testi beklenmeden ilerlemek için üç otomatik kanıt katmanı kuruyoruz:

1. **Görsel kanıt (ekran görüntüsü):** QEMU, konuk sisteme hiçbir araç kurmadan kendi
   monitöründen `screendump` ile framebuffer'ı PPM olarak alır. CI bunu açılıştan 20/45/90 saniye
   sonra üç kez alır, PNG'ye çevirir ve artefakt olarak yükler; ben de görüntüyü inceleyip
   "panel çizildi mi, launcher açıldı mı" sorusunu kendim cevaplarım.
   Ek olarak kabuğa `ANKA_SELFTEST=1` modu eklenir: açılışta launcher'ı açar ve 3 saniye sonra kapanır →
   iki farklı ekran görüntüsü kanıtı.
2. **Davranış kanıtı:** seri konsolda `ANKA_BOOT_OK`, `/proc/devices` içinde `binder`, `ls /dev/binder*`,
   `systemctl is-active waydroid-container`, `waydroid status`, kurulum sonrası
   `waydroid app list | grep <paket>` — hepsi QEMU içinde betikle denetlenir.
3. **Uçtan uca APK kanıtı:** QEMU'ya kullanıcı modu ağ (`-net user`) verilir, Waydroid imajı indirilir,
   test APK'sı (fixture) kurulur, başlatılır ve **ekran görüntüsü alınır**. Bu, "APK çift tıkla açılıyor"
   iddiasının makine tarafından kanıtlanmış hâlidir.

Bu üç katman, "ben göremiyorum, sen test et" bağımlılığını ortadan kaldırır; yalnızca **donanıma özgü**
konular (WiFi çipi, GPU, uyku, yazıcı) kullanıcı testine kalır.

## 13. Sıradaki fazlar (kilitlenen sıra)

| Faz | İş | Kanıt (kabul) |
|---|---|---|
| **A. Arayüz doğrulama** | QEMU `screendump` + `ANKA_SELFTEST` | Panel + launcher ekran görüntüsü artefaktta görünüyor |
| **B. `linux-image-anka`** | Debian `linux-source` + resmî Debian config + config parçası (`ANDROID_BINDER_IPC=y`, `BINDERFS=y`, `PSI=y`, `ANDROID_BINDER_DEVICES="binder,hwbinder,vndbinder"`) → `.deb` | Konukta `/dev/binder` var, `anka doctor` binder satırı ✓ |
| **C. Waydroid dahil** | `waydroid`, `lxc`, `nftables`, imaj indirme sihirbazı, çoklu pencere | `waydroid status` çalışıyor, test APK'sı kuruluyor |
| **D. Uçtan uca** | APK kur → pencere → ekran görüntüsü | Ekran görüntüsünde uygulama penceresi |
| **E. Kalıcılık + kurulum** | canlı oturumda persistence bölümü, sonra Calamares | Yeniden başlatmada ayarlar korunuyor |
