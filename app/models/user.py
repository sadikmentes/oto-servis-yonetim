from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import db


class User(db.Model):
    __tablename__ = 'users'

    id           = db.Column(db.Integer, primary_key=True)
    username     = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    name         = db.Column(db.String(120), nullable=False)
    role         = db.Column(db.String(20), nullable=False)   # admin | technician | receptionist
    email        = db.Column(db.String(120))
    phone        = db.Column(db.String(20))
    is_active    = db.Column(db.Boolean, default=True)
    created_at   = db.Column(db.DateTime, default=datetime.utcnow)
    deleted_at   = db.Column(db.DateTime, nullable=True)
    # True ise kullanıcı bir sonraki girişinde şifresini değiştirmeye zorlanır.
    # Seed (varsayılan) kullanıcılarda ve bilinen zayıf parolalarda True yapılır.
    must_change_password = db.Column(db.Boolean, default=False, nullable=False)

    # ── Şifre yönetimi ──────────────────────────────────────────
    def set_password(self, password: str) -> None:
        """Şifreyi küçük harfe normalleştirip hash'ler."""
        self.password_hash = generate_password_hash(password.lower())

    def check_password(self, password: str) -> bool:
        """Büyük/küçük harf duyarsız doğrulama + eski hash uyumluluğu."""
        if check_password_hash(self.password_hash, password.lower()):
            return True
        return check_password_hash(self.password_hash, password)

    # ── Görünüm yardımcıları ────────────────────────────────────
    @property
    def role_display(self) -> str:
        return {'admin': 'Admin', 'technician': 'Usta', 'receptionist': 'Resepsiyon'}.get(
            self.role, self.role
        )

    @property
    def role_badge(self) -> str:
        return {'admin': 'danger', 'technician': 'primary', 'receptionist': 'success'}.get(
            self.role, 'secondary'
        )

    def __repr__(self) -> str:
        return f'<User {self.username}>'
