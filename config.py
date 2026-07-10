"""
config.py  —  Ortam bazlı yapılandırma sınıfları.
Gizli değerler .env dosyasından python-dotenv ile okunur.
"""
import os
from datetime import timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


class Config:
    """Tüm ortamların paylaştığı temel ayarlar."""

    # ── Güvenlik ─────────────────────────────────────────────────
    # .env'de SECRET_KEY tanımla! Yoksa uygulama başlamaz (production).
    SECRET_KEY = os.environ.get('SECRET_KEY')

    SESSION_COOKIE_HTTPONLY   = True
    SESSION_COOKIE_SAMESITE   = 'Lax'
    PERMANENT_SESSION_LIFETIME = timedelta(days=30)

    # ── CSRF (Flask-WTF) ─────────────────────────────────────────
    WTF_CSRF_ENABLED      = True
    WTF_CSRF_TIME_LIMIT   = 3600          # 1 saat token geçerliliği

    # ── Rate Limiter ─────────────────────────────────────────────
    RATELIMIT_DEFAULT          = "500 per day;100 per hour"
    RATELIMIT_STORAGE_URI      = "memory://"
    RATELIMIT_HEADERS_ENABLED  = True     # X-RateLimit-* başlıkları

    # ── Veritabanı ───────────────────────────────────────────────
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'DATABASE_URL',
        'sqlite:///' + os.path.join(BASE_DIR, 'instance', 'otoservis.db'),
    )

    # ── Dosya yükleme ─────────────────────────────────────────────
    UPLOAD_FOLDER      = os.path.join(BASE_DIR, 'static', 'uploads')
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
    MAX_CONTENT_LENGTH = 32 * 1024 * 1024   # 32 MB

    # ── Uygulama sabitleri ────────────────────────────────────────
    BASE_URL       = os.environ.get('BASE_URL', 'https://mentesotomotiv.com')


class DevelopmentConfig(Config):
    DEBUG                 = True
    SESSION_COOKIE_SECURE = False

    # Dev'de SECRET_KEY yoksa otomatik üret (production'da ZORUNLU)
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-only-not-for-production-' + os.urandom(16).hex())

    SQLALCHEMY_ECHO = False


class ProductionConfig(Config):
    DEBUG                   = False
    SESSION_COOKIE_SECURE   = True
    TEMPLATES_AUTO_RELOAD   = True   # Şablon değişiklikleri restart gerektirmez

    @classmethod
    def validate(cls):
        """Production başlangıcında kritik ayarları doğrula."""
        if not os.environ.get('SECRET_KEY'):
            raise RuntimeError(
                "HATA: SECRET_KEY environment variable tanımlanmamış!\n"
                "  export SECRET_KEY=\"$(python -c 'import secrets; print(secrets.token_hex(32))')\""
            )


class TestingConfig(Config):
    TESTING               = True
    DEBUG                 = True
    SESSION_COOKIE_SECURE = False
    # Testler production gibi dosya tabanlı SQLite kullanır (init_db'deki DDL
    # migration ayrı bağlantı açtığı için :memory: ile veri kaybı yaşanır).
    # conftest.py her test için benzersiz geçici dosya yolu enjekte eder.
    SQLALCHEMY_DATABASE_URI = os.environ.get('TEST_DATABASE_URI', 'sqlite:///:memory:')
    WTF_CSRF_ENABLED      = False
    SECRET_KEY            = 'test-secret-key'


config = {
    'development': DevelopmentConfig,
    'production':  ProductionConfig,
    'testing':     TestingConfig,
    'default':     DevelopmentConfig,
}
