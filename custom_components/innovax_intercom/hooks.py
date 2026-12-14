"""Cihazdan gelen olaylar için webhook.

Her cihazın kendi webhook adresi vardır. Cihaz (örneğin DNAKE C112'nin
Advanced > HTTP Event sayfası) olay anında bu adresi `?event=<anahtar>`
ile çağırır. Gelen olay entity'lere sinyal olarak ve HA olay yoluna
`innovax_intercom_event` olarak yayınlanır.
"""

from __future__ import annotations

import logging

from aiohttp import web
from homeassistant.components import persistent_notification, webhook
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.network import NoURLAvailableError, get_url

from .const import BUS_EVENT, CONF_URLS_NOTIFIED, CONF_WEBHOOK_ID, DOMAIN, SIGNAL_EVENT
from .coordinator import IntercomConfigEntry
from .events import build_event_url, parse_event

_LOGGER = logging.getLogger(__name__)


def event_urls(hass: HomeAssistant, entry: IntercomConfigEntry) -> dict[str, str]:
    """Cihaz arayüzündeki olay adı -> cihaza yazılacak adres."""
    driver = entry.runtime_data.driver
    try:
        # Cihaz yerel ağda olduğu için iç adres tercih edilir
        base = get_url(hass, allow_external=False, allow_cloud=False)
    except NoURLAvailableError:
        # İç adres tanımlı değil. Dış adres (bulut, Cloudflare) işe yaramaz: webhook
        # yalnız yerel ağdan kabul edilir. HA'nın yerel IP'si ve portu kullanılır.
        api = hass.config.api
        if api is not None and api.local_ip:
            scheme = "https" if api.use_ssl else "http"
            base = f"{scheme}://{api.local_ip}:{api.port}"
        else:
            base = get_url(hass)
    path = webhook.async_generate_path(entry.data[CONF_WEBHOOK_ID])
    return {
        device_name: build_event_url(base, path, key)
        for key, device_name in driver.EVENTS.items()
    }


def format_urls(urls: dict[str, str]) -> str:
    return "\n".join(f"- **{name}**: `{url}`" for name, url in urls.items())


@callback
def async_fire_event(hass: HomeAssistant, entry: IntercomConfigEntry, event: str) -> None:
    """Olayı cihazın entity'lerine ve HA olay yoluna dağıtır.

    Kaynak webhook (cihazın HTTP Event'i) ya da trigger_event servisi olabilir
    (ör. zil SIP üzerinden algılandığında: Asterisk/ha-sip otomasyonu).
    """
    async_dispatcher_send(hass, f"{SIGNAL_EVENT}_{entry.entry_id}", event)
    hass.bus.async_fire(
        BUS_EVENT,
        {"entry_id": entry.entry_id, "device": entry.title, "event": event},
    )


@callback
def async_register(hass: HomeAssistant, entry: IntercomConfigEntry) -> None:
    driver = entry.runtime_data.driver
    known = frozenset(driver.EVENTS)

    async def handle(
        hass: HomeAssistant, webhook_id: str, request: web.Request
    ) -> web.Response:
        body = await request.read() if request.can_read_body else None
        event = parse_event(request.query, body, known)
        if event is None:
            _LOGGER.debug(
                "%s: bilinmeyen olay isteği: %s", entry.title, request.query_string
            )
            return web.Response(status=400, text="unknown event")
        _LOGGER.debug("%s: olay %s", entry.title, event)
        async_fire_event(hass, entry, event)
        return web.Response(status=200, text="ok")

    webhook.async_register(
        hass,
        DOMAIN,
        entry.title,
        entry.data[CONF_WEBHOOK_ID],
        handle,
        local_only=True,
        allowed_methods=("GET", "POST", "PUT"),
    )
    entry.async_on_unload(
        lambda: webhook.async_unregister(hass, entry.data[CONF_WEBHOOK_ID])
    )


@callback
def async_notify_urls_once(hass: HomeAssistant, entry: IntercomConfigEntry) -> None:
    """İlk kurulumda olay adreslerini bir bildirimle gösterir."""
    if entry.data.get(CONF_URLS_NOTIFIED) or not entry.runtime_data.driver.EVENTS:
        return
    urls = event_urls(hass, entry)
    persistent_notification.async_create(
        hass,
        (
            f"**{entry.title}** cihazının zil ve diğer olayları Home Assistant'a "
            "bu adreslerle gelir. Cihazın web arayüzünde olay ayarları sayfasını "
            "açın (DNAKE: Advanced > HTTP Event), özelliği etkinleştirin ve her "
            "satırın Action URL alanına karşısındaki adresi yazın. En azından zil "
            "satırını doldurun. Cihazda bu sayfa yoksa zili "
            "`innovax_intercom.trigger_event` eylemiyle iletin (README: HTTP Event "
            "olmayan cihazlar).\n\n"
            f"{format_urls(urls)}\n\n"
            "Bu liste her zaman entegrasyonun **Yapılandır** ekranında da görünür."
        ),
        title="Innovax SmartHome Intercom: olay adresleri",
        notification_id=f"{DOMAIN}_{entry.entry_id}_urls",
    )
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, CONF_URLS_NOTIFIED: True}
    )
