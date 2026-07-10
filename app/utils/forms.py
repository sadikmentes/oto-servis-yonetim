"""
Form girdilerini güvenle dönüştürmek için yardımcılar.

Amaç: kullanıcı boş/geçersiz değer gönderdiğinde uygulamanın 500 hatası
(ValueError/TypeError) vermesini önlemek. Geçersiz değerlerde `default` döner.
"""
from datetime import datetime


def to_int(value, default=None):
    """'5' -> 5, '' / None / 'abc' -> default."""
    try:
        value = (value if value is not None else '')
        value = str(value).strip()
        return int(value) if value else default
    except (TypeError, ValueError):
        return default


def to_float(value, default=None):
    """'5,5' ve '5.5' -> 5.5, '' / None / 'abc' -> default."""
    try:
        value = (value if value is not None else '')
        value = str(value).strip().replace(',', '.')
        return float(value) if value else default
    except (TypeError, ValueError):
        return default


def to_date(value, fmt='%Y-%m-%d', default=None):
    """'2026-01-15' -> date, geçersizse default."""
    try:
        value = (value or '').strip()
        return datetime.strptime(value, fmt).date() if value else default
    except (TypeError, ValueError):
        return default


def to_datetime(value, fmt='%Y-%m-%dT%H:%M', default=None):
    """'2026-01-15T14:30' -> datetime, geçersizse default."""
    try:
        value = (value or '').strip()
        return datetime.strptime(value, fmt) if value else default
    except (TypeError, ValueError):
        return default
