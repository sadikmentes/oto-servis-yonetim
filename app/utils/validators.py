"""
validators.py  —  Form alanı doğrulama yardımcıları.
Tüm fonksiyonlar (temizlenmiş_değer, hata_mesajı | None) döner.
"""
import re
from typing import Optional

# Ad/soyad: yalnızca harf (TR dahil), boşluk, tire, kesme işareti ve nokta.
# Rakam veya başka sembol kabul edilmez.
_NAME_RE = re.compile(r"^[A-Za-zÇĞİıÖŞÜçğöşü\s.'\-]+$")


def validate_name(value: str, field: str = "Ad") -> Optional[str]:
    """2–120 karakter, yalnızca harf; rakam/sembol olamaz."""
    v = value.strip()
    if not v:
        return f"{field} boş bırakılamaz."
    if len(v) < 2:
        return f"{field} en az 2 karakter olmalıdır."
    if len(v) > 120:
        return f"{field} en fazla 120 karakter olabilir."
    if not _NAME_RE.match(v):
        return f"{field} yalnızca harf içerebilir (rakam veya sembol olamaz)."
    return None


_USERNAME_RE = re.compile(r'^[A-Za-z0-9_.]+$')


def validate_username(value: str) -> Optional[str]:
    """3–30 karakter; yalnızca harf, rakam, nokta ve alt çizgi."""
    v = value.strip()
    if not v:
        return "Kullanıcı adı boş bırakılamaz."
    if len(v) < 3:
        return "Kullanıcı adı en az 3 karakter olmalıdır."
    if len(v) > 30:
        return "Kullanıcı adı en fazla 30 karakter olabilir."
    if not _USERNAME_RE.match(v):
        return "Kullanıcı adı yalnızca harf, rakam, nokta ve alt çizgi içerebilir."
    return None


def validate_phone(value: str) -> Optional[str]:
    """10–20 karakter; rakam, boşluk, tire, artı işaretine izin ver."""
    v = value.strip()
    if not v:
        return "Telefon boş bırakılamaz."
    # Sadece rakam, boşluk, tire ve artı işaretine izin ver
    cleaned = re.sub(r'[\s\-\+\(\)]', '', v)
    if not cleaned.isdigit():
        return "Telefon yalnızca rakam içermelidir."
    if len(cleaned) < 10 or len(cleaned) > 15:
        return "Telefon 10–15 rakam arasında olmalıdır."
    return None


def validate_email(value: str) -> Optional[str]:
    """Basit e-posta format kontrolü."""
    v = value.strip()
    if not v:
        return None   # E-posta isteğe bağlı
    pattern = r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$'
    if not re.match(pattern, v):
        return "Geçerli bir e-posta adresi girin."
    if len(v) > 120:
        return "E-posta en fazla 120 karakter olabilir."
    return None


def validate_plate(value: str) -> Optional[str]:
    """Türk plaka formatı — 34ABC1234 veya 34AB1234 gibi."""
    v = value.strip().upper().replace(' ', '')
    if not v:
        return "Plaka boş bırakılamaz."
    # Genel Türk plakası: 2 rakam + 1-3 harf + 2-4 rakam
    if not re.match(r'^\d{2}[A-Z]{1,3}\d{2,4}$', v):
        return "Geçerli bir Türk plakası girin (örn: 34ABC1234)."
    return None


def validate_text(value: str, field: str = "Alan",
                  max_length: int = 1000, required: bool = False) -> Optional[str]:
    """Genel metin alanı — maksimum uzunluk kontrolü."""
    v = value.strip()
    if required and not v:
        return f"{field} boş bırakılamaz."
    if len(v) > max_length:
        return f"{field} en fazla {max_length} karakter olabilir."
    return None


def validate_positive_number(value: str, field: str = "Değer") -> Optional[str]:
    """Sıfırdan büyük sayı kontrolü."""
    try:
        n = float(value)
        if n <= 0:
            return f"{field} sıfırdan büyük olmalıdır."
    except (ValueError, TypeError):
        return f"{field} geçerli bir sayı olmalıdır."
    return None


def collect_errors(*error_msgs) -> list[str]:
    """None olmayanları topla."""
    return [e for e in error_msgs if e is not None]
