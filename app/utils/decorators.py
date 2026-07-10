"""
decorators.py  —  Kimlik doğrulama ve yetki dekoratörleri.
"""
from functools import wraps
from flask import session, redirect, url_for, flash


def login_required(f):
    """Oturum açılmamışsa giriş sayfasına yönlendir."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Giriş yapmanız gerekiyor.', 'warning')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated


def role_required(*roles):
    """Belirtilen roller dışındaki kullanıcıları dashboard'a yönlendir."""
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if 'user_id' not in session:
                return redirect(url_for('auth.login'))
            if session.get('user_role') not in roles:
                flash('Bu sayfaya erişim yetkiniz yok.', 'danger')
                return redirect(url_for('dashboard.index'))
            return f(*args, **kwargs)
        return decorated
    return decorator
