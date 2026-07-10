"""
app/__init__.py  —  Application Factory
Tüm uzantılar, blueprint'ler, güvenlik başlıkları ve kancalar burada bağlanır.
"""
import os
from flask import Flask
from .extensions import db, csrf, limiter
from config import config


# ── Güvenli HTTP Başlık Politikası ──────────────────────────────────────────
_CSP = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' cdn.jsdelivr.net cdnjs.cloudflare.com; "
    "style-src 'self' 'unsafe-inline' cdn.jsdelivr.net cdnjs.cloudflare.com fonts.googleapis.com; "
    "font-src 'self' cdn.jsdelivr.net cdnjs.cloudflare.com fonts.gstatic.com data:; "
    "img-src 'self' data: blob:; "
    "connect-src 'self'; "
    "frame-src 'self' https://www.google.com; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "frame-ancestors 'none';"
)


def create_app(config_name: str = 'default') -> Flask:
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    app = Flask(
        __name__,
        template_folder = os.path.join(base_dir, 'templates'),
        static_folder   = os.path.join(base_dir, 'static'),
    )
    app.config.from_object(config[config_name])

    # Production'da SECRET_KEY zorunluluğunu kontrol et
    if config_name == 'production':
        try:
            config['production'].validate()
        except RuntimeError as e:
            raise RuntimeError(str(e)) from e

    # ── Uzantılar ────────────────────────────────────────────────
    db.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)

    # ── Güvenli HTTP Başlıkları ───────────────────────────────────
    @app.after_request
    def set_security_headers(response):
        # Clickjacking koruması
        response.headers['X-Frame-Options'] = 'SAMEORIGIN'
        # MIME type sniffing koruması
        response.headers['X-Content-Type-Options'] = 'nosniff'
        # XSS filtresi (eski tarayıcılar için)
        response.headers['X-XSS-Protection'] = '1; mode=block'
        # Referrer bilgisi sınırla
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        # Konum, kamera, mikrofon izinleri (tümü kapalı)
        response.headers['Permissions-Policy'] = (
            'geolocation=(), camera=(), microphone=()'
        )
        # Content Security Policy
        response.headers['Content-Security-Policy'] = _CSP
        # HSTS: Production'da HTTPS zorunlu — 1 yıl
        if not app.debug:
            response.headers['Strict-Transport-Security'] = (
                'max-age=31536000; includeSubDomains; preload'
            )
        # Server bilgisini gizle
        response.headers.pop('Server', None)
        return response

    # ── Logging ──────────────────────────────────────────────────
    from .utils.logging_config import configure_logging
    configure_logging(app)

    # ── Template filtreleri ──────────────────────────────────────
    from .utils.filters import register_filters
    register_filters(app)

    # ── Context processor'lar + hata handler'ları ─────────────────
    from .utils.context import register_context_processors, register_error_handlers
    register_context_processors(app)
    register_error_handlers(app)

    # ── Blueprint kayıtları ──────────────────────────────────────
    from .views.auth         import auth_bp
    from .views.dashboard    import dashboard_bp
    from .views.customers    import customers_bp
    from .views.vehicles     import vehicles_bp
    from .views.work_orders  import work_orders_bp
    from .views.stock        import stock_bp
    from .views.finance      import finance_bp
    from .views.appointments import appointments_bp
    from .views.reminders    import reminders_bp
    from .views.reports      import reports_bp
    from .views.admin        import admin_bp
    from .views.api          import api_bp

    for bp in (
        auth_bp, dashboard_bp, customers_bp, vehicles_bp,
        work_orders_bp, stock_bp, finance_bp, appointments_bp,
        reminders_bp, reports_bp, admin_bp, api_bp,
    ):
        app.register_blueprint(bp)

    # ── Veritabanı başlatma ──────────────────────────────────────
    with app.app_context():
        from .models import init_db
        init_db()

    app.logger.info("Uygulama başlatıldı — ortam: %s", config_name)
    return app
