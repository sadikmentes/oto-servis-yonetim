"""
filters.py  —  Jinja2 şablon filtreleri.
"""
import json
import builtins
from datetime import datetime, date


def register_filters(app) -> None:
    """Tüm özel filtreleri ve global değişkenleri uygulamaya kaydeder."""

    @app.template_filter('tr_date')
    def tr_date(value):
        if not value:
            return '-'
        if isinstance(value, (datetime, date)):
            return value.strftime('%d.%m.%Y')
        return str(value)

    @app.template_filter('tr_datetime')
    def tr_datetime(value):
        if not value:
            return '-'
        if isinstance(value, datetime):
            return value.strftime('%d.%m.%Y %H:%M')
        return str(value)

    @app.template_filter('currency')
    def currency(value):
        if value is None:
            return '0,00 TL'
        return f'{float(value):,.2f} TL'.replace(',', 'X').replace('.', ',').replace('X', '.')

    @app.template_filter('from_json')
    def from_json_filter(value):
        try:
            return json.loads(value)
        except Exception:
            return []

    # Yerleşik Python fonksiyonlarını şablona aç
    app.jinja_env.globals['enumerate'] = builtins.enumerate
    app.jinja_env.globals['min']       = builtins.min
    app.jinja_env.globals['max']       = builtins.max
    app.jinja_env.filters['enumerate'] = builtins.enumerate
    app.jinja_env.filters['min']       = builtins.min
    app.jinja_env.filters['max']       = builtins.max
