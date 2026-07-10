"""
uploads.py  —  Dosya yükleme yardımcıları.
"""
import os
import uuid
from flask import current_app


def allowed_file(filename: str) -> bool:
    """Uzantı whitelist kontrolü."""
    allowed = current_app.config.get('ALLOWED_EXTENSIONS', set())
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in allowed


def save_upload(file, subfolder: str, record_id: int) -> str | None:
    """
    Dosyayı static/uploads/<subfolder>/<record_id>/ altına UUID ile kaydeder.
    Başarıysa filename döner, hata varsa None.
    """
    if not file or not file.filename:
        return None
    if not allowed_file(file.filename):
        return None
    ext      = file.filename.rsplit('.', 1)[1].lower()
    filename = f"{uuid.uuid4().hex}.{ext}"
    target_dir = os.path.join(
        current_app.config['UPLOAD_FOLDER'], subfolder, str(record_id)
    )
    os.makedirs(target_dir, exist_ok=True)
    file.save(os.path.join(target_dir, filename))
    return filename


def delete_upload(subfolder: str, record_id: int, filename: str) -> None:
    """Fiziksel dosyayı siler, hata varsa sessizce devam eder."""
    try:
        fp = os.path.join(
            current_app.config['UPLOAD_FOLDER'], subfolder, str(record_id), filename
        )
        if os.path.exists(fp):
            os.remove(fp)
    except Exception:
        pass
