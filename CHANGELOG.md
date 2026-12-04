# Değişiklikler

## 0.2.1 (geliştirme)

- DNAKE: kapı açma artık elle adres girmeden çalışır. DNAKE destek makalesindeki CGI komutu kullanılır: `/cgi-bin/webapi.cgi?api=unlock&index=<röle-1>&username=...&password=<MD5>`. Cihazda **Open Relay via HTTP** açık olmalı.
- Hatalı şifre ve kapalı ayar için anlaşılır hata mesajları.

## 0.2.0 (geliştirme)

DNAKE C112 Kullanım Kılavuzu V3.3'e göre güncellendi.

- **Zil, SIP olmadan:** Her cihaza bir webhook adresi verilir. Cihaz olay anında bu adresi `?event=<anahtar>` ile çağırır (DNAKE: Advanced > HTTP Event > Action URL).
- Yeni entity'ler: **Zil** (event, doorbell), **Olaylar** (arama başladı/bitti, geçerli/geçersiz kart, QR kod, hareket), **Kapı rölesi** (Relay 1 Triggered/Closed'dan), **Giriş 1** ve **Giriş 2**.
- Olaylar HA olay yoluna `innovax_intercom_event` olarak da yayınlanır; otomasyonlarda tetikleyici olarak kullanılabilir.
- İlk kurulumda, cihaza yazılacak adresler bir bildirimle gösterilir. Liste, entegrasyonun **Yapılandır** ekranında her zaman görünür.
- DNAKE: RTSP adresi boş bırakılırsa `rtsp://kullanıcı:şifre@IP:8554/ch01` otomatik kullanılır. Kullanıcı adı varsayılan olarak `admin` gelir. Kurulum, RTSP kapalı olsa da tamamlanır.
- Seçenekler değiştiğinde yeniden yükleme yapılır; iç veri güncellemeleri yeniden yüklemeyi tetiklemez.
- Olay çözümleme ve DNAKE için yeni testler (toplam 28).


## 0.1.0 (geliştirme)

- Entegrasyonun adı **Innovax SmartHome Intercom**, alan adı `innovax_intercom`.
- Marka seçimli kurulum akışı; formlar her sürücünün alan tanımından otomatik oluşur.
- Sürücü katmanı (`IntercomDriver`), sürücü kaydı ve iki sürücü:
  - **Genel SIP + RTSP**: elle girilen RTSP ve kapı açma adresi.
  - **DNAKE (deneysel)**: web arayüzü kontrolü; giriş, kapı açma ve RTSP'nin otomatik okunması HAR kaydı bekliyor.
- Entity'ler: kamera (RTSP, anlık fotoğraf), kapıyı aç butonu, bağlantı durumu.
- Seçeneklerden RTSP, kapı açma adresi ve kimlik bilgilerini değiştirme.
- Türkçe ve İngilizce çeviriler.
- GitHub Actions: hassfest, HACS doğrulaması, sürücü testleri.
