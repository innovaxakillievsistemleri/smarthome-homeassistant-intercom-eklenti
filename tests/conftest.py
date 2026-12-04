"""Sürücü testleri Home Assistant kurulmadan çalışır.

Entegrasyonun __init__.py dosyası Home Assistant'ı içe aktardığı için,
paket burada boş bir ad alanı olarak kaydedilir; böylece yalnızca
const ve drivers modülleri yüklenir.
"""

from __future__ import annotations

import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG_DIR = ROOT / "custom_components" / "innovax_intercom"

for name, path in (
    ("custom_components", ROOT / "custom_components"),
    ("custom_components.innovax_intercom", PKG_DIR),
):
    if name not in sys.modules:
        mod = types.ModuleType(name)
        mod.__path__ = [str(path)]
        sys.modules[name] = mod
