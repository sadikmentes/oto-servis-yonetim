"""
audit.py  —  Kullanıcı işlemlerini AuditLog tablosuna yazar.
"""
from flask import session, request


def log_action(action: str, table_name: str,
               record_id: int = None, details: str = None) -> None:
    """
    Mevcut oturum kullanıcısının yaptığı işlemi loglar.
    DB commit işlemi çağıran view tarafından yapılmalıdır.
    """
    try:
        from app.extensions import db
        from app.models.misc import AuditLog
        log = AuditLog(
            user_id    = session.get('user_id'),
            action     = action,
            table_name = table_name,
            record_id  = record_id,
            details    = details,
            ip_address = request.remote_addr,
        )
        db.session.add(log)
    except Exception:
        pass   # Loglama hatası uygulamayı durdurmamalı
