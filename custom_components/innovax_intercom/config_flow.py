"""Kurulum akışı: önce marka, sonra cihaz bilgileri.

Formdaki alanlar her sürücünün FIELDS tanımından üretilir; yeni bir
marka eklendiğinde bu dosyaya dokunmak gerekmez.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.components import webhook
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .const import CONF_BRAND, CONF_HOST, CONF_WEBHOOK_ID, DOMAIN
from .drivers import (
    CannotConnect,
    DriverError,
    FieldSpec,
    InvalidAuth,
    WrongBrand,
    brand_options,
    get_driver_class,
)

_LOGGER = logging.getLogger(__name__)

# Seçeneklerden değiştirilebilen alanlar (adres ve marka değişmez)
_OPTION_KEYS = {
    "rtsp_url",
    "rtsp_sub_url",
    "unlock_url",
    "unlock_method",
    "username",
    "password",
}


def _selector(spec: FieldSpec) -> Any:
    if spec.kind == "select":
        return SelectSelector(
            SelectSelectorConfig(
                options=list(spec.options), mode=SelectSelectorMode.DROPDOWN
            )
        )
    if spec.kind == "password":
        return TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
    if spec.kind == "url":
        return TextSelector(TextSelectorConfig(type=TextSelectorType.URL))
    return TextSelector()


def _schema(
    fields: tuple[FieldSpec, ...],
    current: Mapping[str, Any] | None = None,
    only: set[str] | None = None,
) -> vol.Schema:
    current = current or {}
    out: dict[Any, Any] = {}
    for spec in fields:
        if only is not None and spec.key not in only:
            continue
        default = current.get(spec.key, spec.default)
        kwargs = {} if default in (None, "") else {"default": default}
        marker = vol.Required if spec.required else vol.Optional
        out[marker(spec.key, **kwargs)] = _selector(spec)
    return vol.Schema(out)


def _clean(data: Mapping[str, Any]) -> dict[str, Any]:
    return {k: (v.strip() if isinstance(v, str) else v) for k, v in data.items()}


class IntercomConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._brand: str | None = None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """1. adım: marka seçimi."""
        if user_input is not None:
            self._brand = user_input[CONF_BRAND]
            return await self.async_step_device()

        options = [
            SelectOptionDict(value=value, label=label)
            for value, label in brand_options()
        ]
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_BRAND): SelectSelector(
                        SelectSelectorConfig(
                            options=options, mode=SelectSelectorMode.LIST
                        )
                    )
                }
            ),
        )

    async def async_step_device(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """2. adım: seçilen markanın istediği bilgiler."""
        assert self._brand is not None
        driver_cls = get_driver_class(self._brand)
        errors: dict[str, str] = {}

        if user_input is not None:
            data = _clean(user_input)
            driver = driver_cls(
                config=data, session=async_get_clientsession(self.hass)
            )
            try:
                info = await driver.probe()
            except InvalidAuth:
                errors["base"] = "invalid_auth"
            except WrongBrand:
                errors["base"] = "wrong_brand"
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except DriverError:
                _LOGGER.exception("Cihaz doğrulanamadı")
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(driver.unique_id())
                self._abort_if_unique_id_configured(updates={CONF_HOST: data[CONF_HOST]})
                title = f"{driver_cls.BRAND_NAME} {info.model or ''}".strip()
                title = f"{title} ({data[CONF_HOST]})"
                return self.async_create_entry(
                    title=title,
                    data={
                        CONF_BRAND: self._brand,
                        CONF_WEBHOOK_ID: webhook.async_generate_id(),
                        **data,
                    },
                )

        return self.async_show_form(
            step_id="device",
            data_schema=_schema(driver_cls.FIELDS, user_input),
            errors=errors,
            description_placeholders={"brand": driver_cls.BRAND_NAME},
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return IntercomOptionsFlow()


class IntercomOptionsFlow(OptionsFlow):
    """Adres ve marka dışındaki bilgileri sonradan değiştirme."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        driver_cls = get_driver_class(self.config_entry.data[CONF_BRAND])
        if user_input is not None:
            return self.async_create_entry(data=_clean(user_input))

        current = {**self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(
            step_id="init",
            data_schema=_schema(driver_cls.FIELDS, current, only=_OPTION_KEYS),
            description_placeholders={"urls": self._urls_text()},
        )

    def _urls_text(self) -> str:
        # Entegrasyon yüklü değilse (ör. cihaz çevrimdışı) adresler gösterilemez
        if getattr(self.config_entry, "runtime_data", None) is None:
            return "-"
        from .hooks import event_urls, format_urls

        urls = event_urls(self.hass, self.config_entry)
        return format_urls(urls) if urls else "-"
