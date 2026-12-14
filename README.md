# Innovax SmartHome Intercom

Home Assistant için markadan bağımsız görüntülü interkom entegrasyonu. Kamera, kapı açma ve cihaz olayları için Asterisk, ha-sip ya da ayrı bir SIP sunucusu gerekmez. Panel SIP köprüsü isteğe bağlıdır; yalnızca evde Asterisk ve sip_core kullanılıyorsa devreye girer.

> **Durum: 0.3.0 (geliştirme sürümü).** Marka seçimli kurulum, kamera, kapı açma, zil ve cihaz olayları (webhook ile) çalışıyor. Panel SIP köprüsü 0.3 ile geldi. Panel popup kartı (0.4) ve iki yönlü konuşma (0.5) sonraki sürümlerde gelecek.

## Desteklenen markalar

| Marka | Durum | Not |
| --- | --- | --- |
| DNAKE (C112) | Deneysel | RTSP adresi otomatik (`:8554/ch01`). Zil ve 12 olay HTTP Event ile gelir; HTTP Event olmayan yazılımlarda zil `trigger_event` servisiyle iletilir. Kapı açma, DNAKE'in CGI komutuyla adres girmeden çalışır. |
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
   - Bazı C112 yazılımlarında **HTTP Event sayfası yoktur**. O durumda bu adımı atlayın; zil, aşağıdaki [HTTP Event olmayan cihazlar](#http-event-olmayan-cihazlar) bölümündeki gibi iletilir.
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

## HTTP Event olmayan cihazlar

Cihaz olayları adrese gönderemiyorsa zil başka bir yoldan algılanıp entegrasyona iletilebilir. Örneğin kapı ünitesi SIP ile Asterisk'i ya da ha-sip'i arıyorsa, aramayı yakalayan otomasyona şu adımı ekleyin:

```yaml
action: innovax_intercom.trigger_event
data:
  config_entry_id: 01ABCDEF...   # Ayarlar > Cihazlar ve hizmetler > Innovax SmartHome Intercom > cihaz
  event: ring                    # isteğe bağlı, varsayılan ring
```

Servis, cihazın kendi HTTP Event'i gelmiş gibi çalışır: zil event entity'si tetiklenir ve `innovax_intercom_event` olayı yayınlanır. `event` alanına sürücünün tanıdığı her olay yazılabilir (`ring`, `relay1_open`, `motion` vb.); tanınmayan olay hata verir.

## sip_core panelleri için SIP köprüsü

Evde sip_core ve Asterisk eklentisiyle çalışan paneller (tablet, telefon) varsa, entegrasyon bunları Asterisk'e kendi köprüsüyle bağlar. Ayar gerekmez.

- Paneller `/api/innovax_intercom/sip_ws` adresine kullanıcıya özel bir anahtarla bağlanır. Anahtar Home Assistant yeniden başlasa da güncellense de değişmez, zil yeniden başlatmadan sonra kendiliğinden çalışmaya devam eder.
- `innovax_sip.js` her sayfaya otomatik yüklenir. sip_core'a yama ya da Lovelace kaynağı eklemek gerekmez. Yönetici olmayan panel kullanıcılarında da çalışır.
- Anahtarı yenilemek için: **Geliştirici araçları → Eylemler → `innovax_intercom.rotate_sip_key`**.
- Köprüyü kapatmak ya da Asterisk adresini değiştirmek için `configuration.yaml`:

```yaml
innovax_intercom:
  sip_bridge: true
  asterisk_ws_url: ws://172.30.32.1:8088/ws
```

## Yeni marka eklemek (geliştiriciler için)

1. `custom_components/innovax_intercom/drivers/` altına `IntercomDriver`'dan türeyen bir sınıf yazın: `probe`, `capabilities`, `stream_urls`, `unlock`, `ping`.
2. Kurulum formunda sorulacak alanları `FIELDS` ile tanımlayın; form bunlardan otomatik oluşur.
3. Sınıfı `drivers/__init__.py` içindeki `DRIVERS` listesine ekleyin.
4. `tests/` altına sahte oturumla testlerini yazın (`pytest -q tests`, Home Assistant kurulumu gerekmez).

## Lisans

Apache License 2.0. Ayrıntılar için [LICENSE](LICENSE) dosyasına bakın.

---

*Vendor-neutral video intercom integration for Home Assistant. Camera, door unlock and device events need no Asterisk or external SIP server; the optional panel SIP bridge is used only with Asterisk and sip_core. Development release; see the plan for the roadmap.*
