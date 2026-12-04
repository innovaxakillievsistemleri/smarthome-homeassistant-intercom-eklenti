"""Marka sürücüleri kaydı.

Yeni marka eklemek için: drivers/ altına IntercomDriver'dan türeyen bir
sınıf yazın ve aşağıdaki DRIVERS listesine ekleyin. Kurulumdaki marka
listesi buradan oluşur.
"""

from __future__ import annotations

from .base import (
    CannotConnect,
    Capabilities,
    DriverError,
    FieldSpec,
    IntercomDriver,
    IntercomInfo,
    InvalidAuth,
    NotSupported,
    StreamUrls,
    WrongBrand,
)
from .dnake import DnakeDriver
from .generic_sip import GenericSipDriver

# Kurulum listesindeki sıra
DRIVERS: tuple[type[IntercomDriver], ...] = (
    DnakeDriver,
    GenericSipDriver,
)

_BY_BRAND = {cls.BRAND: cls for cls in DRIVERS}


def get_driver_class(brand: str) -> type[IntercomDriver]:
    try:
        return _BY_BRAND[brand]
    except KeyError as err:
        raise WrongBrand(f"Bilinmeyen marka: {brand}") from err


def brand_options() -> list[tuple[str, str]]:
    """Kurulum formu için (değer, etiket) listesi."""
    out = []
    for cls in DRIVERS:
        label = cls.BRAND_NAME + (" (deneysel)" if cls.EXPERIMENTAL else "")
        out.append((cls.BRAND, label))
    return out


__all__ = [
    "DRIVERS",
    "CannotConnect",
    "Capabilities",
    "DriverError",
    "FieldSpec",
    "IntercomDriver",
    "IntercomInfo",
    "InvalidAuth",
    "NotSupported",
    "StreamUrls",
    "WrongBrand",
    "brand_options",
    "get_driver_class",
]
