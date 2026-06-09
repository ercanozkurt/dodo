# DODO İçerik Deposu

Bu depo, DODO uygulamasının **uzaktan güncellenen** içeriğini barındırır
(hikâye, kelime, soru vb.). Uygulama haftada bir bu depoyu kontrol eder,
yeni içerik varsa indirir ve cihaza önbelleğe alır. İnternet yokken son
indirilen içerik kullanılır (offline-first).

## Dosyalar
- `manifest.json` — sürüm + güncellenecek dosyaların listesi. **Uygulama yalnızca
  `version` artınca indirir.**
- `stories.json`, `vocabulary.json`, `math_exercises.json`, … — içerik dosyaları.
- `generate_content.py` + `.github/workflows/weekly-content.yml` — otomatik üretim.

## Otomatik Haftalık İçerik Üretimi (yapay zekâ)

Her hafta **kendi kendine yeni Türkçe hikâye üretip** depoya işleyen bir GitHub
Actions iş akışı kuruludur. Sen hiçbir şey yapmazsın; uygulama da otomatik çeker.

### Tek seferlik kurulum
1. **API anahtarını ekle:** GitHub'da depo → **Settings → Secrets and variables →
   Actions → New repository secret**
   - Name: `ANTHROPIC_API_KEY`
   - Secret: Anthropic Console'dan aldığın API anahtarı (`sk-ant-...`)
2. **Actions'ı aç:** Deponun **Actions** sekmesine gir, istenirse iş akışlarını etkinleştir.
3. Bu kadar. İş akışı her **Pazartesi 06:00 (UTC)** otomatik çalışır.

### Elle çalıştırma / test
**Actions** sekmesi → **Haftalık İçerik Üretimi** → **Run workflow**
(istersen "Üretilecek hikâye sayısı"nı değiştir). Birkaç dakika içinde yeni
hikâyeler `stories.json`'a eklenir, `manifest.json` sürümü artar ve commit'lenir.

### Nasıl çalışır
- `generate_content.py`, `claude-opus-4-8` modelinden çocuk dostu, öğretici,
  düzgün Türkçe (ç, ğ, ı, ö, ş, ü) hikâyeler ister (yapılandırılmış çıktı ile).
- Her hikâye doğrulanır (4 seçenek, geçerli kapak simgesi, en az 3 soru); geçersizler atlanır.
- Yeni hikâyeler eklenir, `manifest.json` sürümü +1 yapılır, iş akışı commit + push eder.
- **Yalnızca hikâye** otomatik üretilir. Matematik/kelime gibi tek-doğru-cevaplı
  içerikler doğruluk riski taşıdığından elle eklenir.

## Elle içerik ekleme (istediğin zaman)
1. İlgili JSON dosyasını düzenle.
2. `manifest.json` içindeki `version` değerini **bir artır**.
3. Uygulama bir sonraki kontrolde yeni içeriği indirir.

## Maliyet
Haftada ~3 hikâye üretimi çok düşük maliyetlidir (birkaç sent). Üretim
sıklığını/sayısını iş akışındaki `cron` ve `story_count` ile ayarlayabilirsin.
