"""Kapıyı aç butonu."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .coordinator import IntercomConfigEntry
from .drivers import DriverError, NotSupported
from .entity import IntercomEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: IntercomConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([UnlockButton(entry)])


class UnlockButton(IntercomEntity, ButtonEntity):
    _attr_translation_key = "unlock"

    def __init__(self, entry: IntercomConfigEntry) -> None:
        super().__init__(entry, "unlock")

    async def async_press(self) -> None:
        try:
            await self.driver.unlock(1)
        except NotSupported as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="unlock_not_configured",
            ) from err
        except DriverError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="unlock_failed",
                translation_placeholders={"error": str(err)},
            ) from err
