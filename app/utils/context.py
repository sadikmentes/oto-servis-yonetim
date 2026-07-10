"""
context.py  —  Context processor'lar ve hata handler'ları.
"""
from datetime import date
from flask import session, render_template, current_app
from sqlalchemy import or_


def register_context_processors(app) -> None:
    """Tüm şablonlara enjekte edilecek değişkenler."""

    @app.context_processor
    def inject_user_and_notifications():
        from app.models import User, Notification
        user          = None
        notifications = []
        unread_count  = 0
        if 'user_id' in session:
            user = User.query.get(session['user_id'])
            notifications = Notification.query.filter(
                or_(
                    Notification.user_id == session['user_id'],
                    Notification.user_id == None,
                ),
                Notification.is_read == False,
            ).order_by(Notification.created_at.desc()).limit(15).all()
            unread_count = len(notifications)
        return dict(
            current_user  = user,
            notifications = notifications,
            unread_count  = unread_count,
        )

    @app.context_processor
    def inject_globals():
        import os
        from app.constants import PART_CATEGORIES, COMMON_SERVICES

        def asset_v(filename):
            """Statik dosyanın değişiklik zamanını döndürür (cache-bust sürümü).
            Dosya değişince URL de değişir → tarayıcı yeni sürümü çeker."""
            try:
                return int(os.path.getmtime(os.path.join(app.static_folder, filename)))
            except OSError:
                return 0

        return {
            'today':           date.today(),
            'PART_CATEGORIES': PART_CATEGORIES,
            'COMMON_SERVICES': COMMON_SERVICES,
            'asset_v':         asset_v,
        }


def register_error_handlers(app) -> None:
    """HTTP hata sayfalarını kaydet."""

    @app.errorhandler(400)
    def bad_request(e):
        current_app.logger.warning("400 Bad Request: %s — %s", e, _get_path())
        return render_template('errors/400.html'), 400

    @app.errorhandler(403)
    def forbidden(e):
        current_app.logger.warning("403 Forbidden: %s — %s", e, _get_path())
        return render_template('errors/403.html'), 403

    @app.errorhandler(404)
    def not_found(e):
        return render_template('errors/404.html'), 404

    @app.errorhandler(429)
    def too_many_requests(e):
        current_app.logger.warning("429 Rate Limit: %s", _get_path())
        return render_template('errors/429.html'), 429

    @app.errorhandler(500)
    def internal_error(e):
        current_app.logger.error("500 Internal Error: %s — %s", e, _get_path(), exc_info=True)
        return render_template('errors/500.html'), 500


def _get_path() -> str:
    from flask import request
    try:
        return request.path
    except Exception:
        return '?'
