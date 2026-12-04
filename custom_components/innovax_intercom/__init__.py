"""Innovax SmartHome Intercom: markadan bağımsız görüntülü interkom entegrasyonu."""

from __future__ import annotations

import logging

from homeassistant.components import webhook
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from . import hooks
from .const import CONF_BRAND, CONF_WEBHOOK_ID
from .coordinator import IntercomConfigEntry, IntercomCoordinator, IntercomData
from .drivers import CannotConnect, DriverError, get_driver_class

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.CAMERA,
    Platform.EVENT,
]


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
