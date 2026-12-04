"""Cihazın çevrimiçi durumunu izleyen coordinator ve çalışma zamanı verisi."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import DOMAIN, PING_INTERVAL
from .drivers import IntercomDriver

_LOGGER = logging.getLogger(__name__)


@dataclass
class IntercomState:
    online: bool


@dataclass
class IntercomData:
    driver: IntercomDriver
    coordinator: IntercomCoordinator
    # Yalnızca seçenekler değişince yeniden yükleme yapmak için
    options_snapshot: dict


type IntercomConfigEntry = ConfigEntry[IntercomData]


class IntercomCoordinator(DataUpdateCoordinator[IntercomState]):
    """Belirli aralıklarla cihaza ulaşılabildiğini kontrol eder."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, driver: IntercomDriver
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {driver.host}",
            update_interval=timedelta(seconds=PING_INTERVAL),
        )
        self.driver = driver

    async def _async_update_data(self) -> IntercomState:
        # Çevrimdışı olmak bir hata değil, bir durumdur: binary_sensor bunu
        # gösterir, diğer entity'ler kullanılamaz olur.
        return IntercomState(online=await self.driver.ping())
