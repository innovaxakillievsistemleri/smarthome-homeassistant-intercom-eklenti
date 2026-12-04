"""Innovax SmartHome Intercom sabitleri."""

from __future__ import annotations

DOMAIN = "innovax_intercom"
NAME = "Innovax SmartHome Intercom"

# Yapılandırma anahtarları
CONF_BRAND = "brand"
CONF_HOST = "host"
CONF_USERNAME = "username"
CONF_PASSWORD = "password"
CONF_RTSP_URL = "rtsp_url"
CONF_RTSP_SUB_URL = "rtsp_sub_url"
CONF_UNLOCK_URL = "unlock_url"
CONF_UNLOCK_METHOD = "unlock_method"

CONF_WEBHOOK_ID = "webhook_id"
# Olay adresleri bildirimi bir kez gösterildi mi
CONF_URLS_NOTIFIED = "urls_notified"

UNLOCK_METHODS = ("GET", "POST")

# Cihazdan gelen olaylar bu sinyalle entity'lere dağıtılır: f"{SIGNAL_EVENT}_{entry_id}"
SIGNAL_EVENT = f"{DOMAIN}_event"
# HA olay yoluna da yayınlanır; otomasyonlarda tetikleyici olarak kullanılabilir
BUS_EVENT = f"{DOMAIN}_event"

# Cihazın çevrimiçi olup olmadığını kontrol etme aralığı (saniye)
PING_INTERVAL = 30
# Ağ işlemleri için zaman aşımı (saniye)
NETWORK_TIMEOUT = 5
