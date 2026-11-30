"""Модуль обратной совместимости с исходным именем файла elleptic_curve.py."""

from .elliptic_curve import EllipticCurve, CURVE_PRESETS

__all__ = ["EllipticCurve", "CURVE_PRESETS"]
