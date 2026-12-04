# Innovax SmartHome Intercom

Home Assistant için markadan bağımsız görüntülü interkom entegrasyonu. Asterisk, ha-sip ya da ayrı bir SIP sunucusu gerektirmez.

> **Durum: 0.2.1 (geliştirme sürümü).** Marka seçimli kurulum, kamera, kapı açma, zil ve cihaz olayları (webhook ile) çalışıyor. Panel popup kartı (0.3) ve iki yönlü konuşma (0.4) sonraki sürümlerde gelecek.

## Desteklenen markalar

| Marka | Durum | Not |
| --- | --- | --- |
| DNAKE (C112) | Deneysel | RTSP adresi otomatik (`:8554/ch01`). Zil ve 12 olay HTTP Event ile gelir. Kapı açma, DNAKE'in CGI komutuyla adres girmeden çalışır. |
| Genel SIP + RTSP | Çalışıyor | Her marka için yedek seçenek. RTSP adresi ve kapı açma için HTTP adresi elle girilir. |

Plandaki diğer markalar: Akuvox, Hikvision, Dahua, 2N, Fanvil; ayrıca HA'da zaten çalışan Reolink, UniFi Protect, DoorBird, Aqara, Tapo, Xiaomi, Eufy, Tuya, Ezviz, Ring ve Nest için köprü sürücüleri.

## Kurulum (HACS)

1. HACS → sağ üstteki menü → **Özel depolar** → `https://github.com/innovaxakillievsistemleri/smarthome-homeassistant-intercom-eklenti` adresini ekleyin, kategori olarak **Integration** seçin.
2. **Innovax SmartHome Intercom**'u indirin ve Home Assistant'ı yeniden başlatın.
3. **Ayarlar → Cihazlar ve hizmetler → Entegrasyon ekle → Innovax SmartHome Intercom**.
4. Markayı seçin, ardından cihaz bilgilerini girin.

## DNAKE C112 hazırlığı

1. Web arayüzüne girin (varsayılan `admin` / `123456`; şifreyi değiştirin).
2. **Advanced > Video > Video Stream Setting**: Video Stream'i açın. RTSP kullanıcı adı ve şifresi web girişiyle aynı değilse, kurulumda RTSP adresini elle yazın.
3. Entegrasyonu ekledikten sonra HA bir bildirimle olay adreslerini gösterir. **Advanced > HTTP Event** sayfasında özelliği açın ve her satırın Action URL alanına ilgili adresi yazın. En azından **Push Call Button** (zil) satırını doldurun.
4. Kapı açma için **Access > Access Control > Open Relay via HTTP** açık olmalı. Home Assistant ile C112 aynı alt ağda olmalı.

## Oluşan entity'ler

| Entity | Görevi |
| --- | --- |
| Kamera | RTSP üzerinden canlı görüntü ve anlık fotoğraf |
| Zil (event) | Zil butonuna basıldığında tetiklenir |
| Olaylar (event) | Arama başladı/bitti, kart, QR kod, hareket |
| Kapı rölesi | Röle açıldı/kapandı olaylarından kilit durumu |
| Giriş 1, Giriş 2 | Kapı sensörü ya da çıkış butonu girişleri |
| Kapıyı aç (buton) | Kapı rölesini tetikler |
| Bağlantı (tanılama) | Cihaz çevrimiçi mi |

Otomasyonlarda `innovax_intercom_event` olayını da tetikleyici olarak kullanabilirsiniz (`event` alanı: `ring`, `relay1_open`, `motion` vb.).

## Yeni marka eklemek (geliştiriciler için)

1. `custom_components/innovax_intercom/drivers/` altına `IntercomDriver`'dan türeyen bir sınıf yazın: `probe`, `capabilities`, `stream_urls`, `unlock`, `ping`.
2. Kurulum formunda sorulacak alanları `FIELDS` ile tanımlayın; form bunlardan otomatik oluşur.
3. Sınıfı `drivers/__init__.py` içindeki `DRIVERS` listesine ekleyin.
4. `tests/` altına sahte oturumla testlerini yazın (`pytest -q tests`, Home Assistant kurulumu gerekmez).

---

*Vendor-neutral video intercom integration for Home Assistant, with no Asterisk or external SIP server required. Development release; see the plan for the roadmap.*
