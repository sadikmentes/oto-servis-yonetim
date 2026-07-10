"""
logging_config.py  —  Yapısal rotating log sistemi.
"""
import os
import logging
from logging.handlers import RotatingFileHandler


LOG_FORMAT  = "%(asctime)s [%(levelname)-8s] %(name)s — %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def configure_logging(app) -> None:
    """
    Flask uygulamasına iki handler ekler:
    1. Console (stdout) — tüm ortamlarda
    2. Rotating dosya — logs/app.log (max 10 MB × 5 dosya)
    """
    log_level = logging.DEBUG if app.debug else logging.INFO

    formatter = logging.Formatter(LOG_FORMAT, datefmt=DATE_FORMAT)

    # ── Console handler ──────────────────────────────────────────
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.setLevel(log_level)

    # ── Rotating dosya handler ───────────────────────────────────
    log_dir  = os.path.join(app.root_path, '..', 'logs')
    log_dir  = os.path.abspath(log_dir)
    os.makedirs(log_dir, exist_ok=True)
    log_path = os.path.join(log_dir, 'app.log')

    file_handler = RotatingFileHandler(
        log_path,
        maxBytes    = 10 * 1024 * 1024,   # 10 MB
        backupCount = 5,
        encoding    = 'utf-8',
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(log_level)

    # ── Flask uygulama logger'ı ──────────────────────────────────
    app.logger.handlers.clear()
    app.logger.addHandler(console_handler)
    app.logger.addHandler(file_handler)
    app.logger.setLevel(log_level)

    # ── Werkzeug & SQLAlchemy sustur (production'da) ─────────────
    if not app.debug:
        logging.getLogger('werkzeug').setLevel(logging.WARNING)
        logging.getLogger('sqlalchemy.engine').setLevel(logging.WARNING)

    app.logger.info("Logging sistemi başlatıldı → %s", log_path)
