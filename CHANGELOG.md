# Değişiklikler

## 0.3.0 (geliştirme)

- **SIP köprüsü (sip_core panelleri için):** Tabletler ve telefonlar Asterisk'e `/api/innovax_intercom/sip_ws` üzerinden bağlanır. Erişim anahtarı kullanıcıya özeldir ve diskte saklanan sırla imzalanır. Home Assistant yeniden başlasa ya da güncellense de geçerli kalır. Önceden HA'nın imzalı yolu kullanılıyordu; her açılışta geçersiz kalıyordu ve zil, panel yenilenene kadar çalmıyordu.
- Tarayıcı modülü `innovax_sip.js` her sayfaya otomatik yüklenir, elle kaynak eklemek gerekmez. sip_core'un bağlantı adresini köprüye çevirir. Bağlantı bir dakika kopuk kalırsa yeni adres alır. sip_core yüklü değilse hiçbir şey yapmaz. Yönetici olmayan kullanıcılarda da çalışır, sip_core'a yama gerekmez.
- Geçersiz anahtarla gelen istekler HA'nın hatalı giriş kaydına işlenir (bildirim ve `ip_ban` kuralları).
- Yeni servis `innovax_intercom.rotate_sip_key` (yalnız yönetici): anahtarı yeniler. Açık paneller yeni adresi kendileri alır.
- Olay adresleri: HA'da iç adres (internal URL) tanımlı değilse artık dış adres değil, HA'nın yerel IP'si ve portu gösterilir. Webhook'lar yalnız yerel ağdan kabul edildiği için dış adres çalışmıyordu. HA önünde bir proxy varsa (ör. NGINX, port 80) **Ayarlar → Sistem → Ağ** altında yerel adresi tanımlayın.
- Yeni servis `innovax_intercom.trigger_event`: cihaz olayını (ör. `ring`) elle tetikler. Cihaz yazılımında HTTP Event yoksa (bazı DNAKE C112 sürümleri) zil SIP üzerinden algılanır (Asterisk/ha-sip) ve bir otomasyon bu servisle Innovax entity'lerine iletir.
- sip_core arama ekranı başlıkları Türkçe (HA dili Türkçe ise): "Ana Kapı arıyor", "… aranıyor", "… ile görüşülüyor", "Aktif arama yok".
- `innovax_sip.js` adresine dosya özeti eklenir; güncellemeden sonra tarayıcı önbelleği kendiliğinden yenilenir.
- Belgeler: HTTP Event olmayan cihazlar için `trigger_event` örneği; Asterisk'in yalnızca panel köprüsü için gerektiği netleştirildi.
- İsteğe bağlı YAML: `innovax_intercom: {sip_bridge: false}` köprüyü kapatır. `asterisk_ws_url` Asterisk adresini değiştirir (varsayılan `ws://172.30.32.1:8088/ws`).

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
