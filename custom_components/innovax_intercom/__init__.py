"""Innovax SmartHome Intercom: markadan bağımsız görüntülü interkom entegrasyonu."""

from __future__ import annotations

import logging

from homeassistant.components import webhook
from homeassistant.config_entries import ConfigEntry
import voluptuous as vol

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ConfigEntryNotReady, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from . import hooks
from .const import (
    CONF_ASTERISK_WS_URL,
    CONF_BRAND,
    CONF_SIP_BRIDGE,
    CONF_WEBHOOK_ID,
    DEFAULT_ASTERISK_WS_URL,
    DOMAIN,
)
from .coordinator import IntercomConfigEntry, IntercomCoordinator, IntercomData
from .drivers import CannotConnect, DriverError, get_driver_class
from .sip_bridge import async_setup_sip_bridge

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.CAMERA,
    Platform.EVENT,
]

# İsteğe bağlı YAML: SIP köprüsünü kapatmak ya da Asterisk adresini değiştirmek için
#   innovax_intercom:
#     sip_bridge: false
#     asterisk_ws_url: ws://172.30.32.1:8088/ws
CONFIG_SCHEMA = vol.Schema(
    {
        DOMAIN: vol.Schema(
            {
                vol.Optional(CONF_SIP_BRIDGE, default=True): cv.boolean,
                vol.Optional(
                    CONF_ASTERISK_WS_URL, default=DEFAULT_ASTERISK_WS_URL
                ): cv.string,
            }
        )
    },
    extra=vol.ALLOW_EXTRA,
)


SERVICE_TRIGGER_EVENT = "trigger_event"
ATTR_CONFIG_ENTRY_ID = "config_entry_id"
ATTR_EVENT = "event"

TRIGGER_EVENT_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(ATTR_EVENT, default="ring"): cv.string,
    }
)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Alan adı kurulumu: SIP köprüsü (sip_core panelleri için) ve servisler."""
    conf = config.get(DOMAIN) or {}
    if conf.get(CONF_SIP_BRIDGE, True):
        await async_setup_sip_bridge(
            hass, conf.get(CONF_ASTERISK_WS_URL, DEFAULT_ASTERISK_WS_URL)
        )

    async def _trigger_event(call: ServiceCall) -> None:
        """Cihaz olayını elle tetikler (cihazda HTTP Event yoksa, ör. zil SIP ile algılanınca)."""
        entry = hass.config_entries.async_get_entry(call.data[ATTR_CONFIG_ENTRY_ID])
        if entry is None or entry.domain != DOMAIN:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="entry_not_found"
            )
        data = getattr(entry, "runtime_data", None)
        if data is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="entry_not_loaded"
            )
        event = call.data[ATTR_EVENT].strip().lower()
        if event not in data.driver.EVENTS:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="unknown_event",
                translation_placeholders={
                    "event": event,
                    "events": ", ".join(data.driver.EVENTS),
                },
            )
        hooks.async_fire_event(hass, entry, event)

    hass.services.async_register(
        DOMAIN, SERVICE_TRIGGER_EVENT, _trigger_event, schema=TRIGGER_EVENT_SCHEMA
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: IntercomConfigEntry) -> bool:
    """Bir interkom cihazını kurar."""
    # Eski kayıtlarda webhook kimliği yoksa oluştur
    if CONF_WEBHOOK_ID not in entry.data:
        hass.config_entries.async_update_entry(
            entry, data={**entry.data, CONF_WEBHOOK_ID: webhook.async_generate_id()}
        )

    config = {**entry.data, **entry.options}
    driver_cls = get_driver_class(entry.data[CONF_BRAND])
    driver = driver_cls(config=config, session=async_get_clientsession(hass))

    try:
        await driver.probe()
    except CannotConnect as err:
        raise ConfigEntryNotReady(f"Cihaza ulaşılamadı: {err}") from err
    except DriverError as err:
        raise ConfigEntryNotReady(str(err)) from err

    coordinator = IntercomCoordinator(hass, entry, driver)
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = IntercomData(
        driver=driver, coordinator=coordinator, options_snapshot=dict(entry.options)
    )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    if driver.EVENTS:
        hooks.async_register(hass, entry)
        hooks.async_notify_urls_once(hass, entry)

    # Dinleyici en sona eklenir: yukarıdaki veri güncellemeleri yeniden
    # yüklemeyi tetiklemesin
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: IntercomConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_options_updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
    data = getattr(entry, "runtime_data", None)
    if data is not None and dict(entry.options) == data.options_snapshot:
        return  # yalnızca entry.data değişti (ör. bildirim bayrağı)
    await hass.config_entries.async_reload(entry.entry_id)
