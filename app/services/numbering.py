"""
numbering.py  —  Sıralı ve benzersiz numara üreticileri.

Format: <ÖNEK><GG><AA><YY><toplam_kayıt_sırası>
  • GG AA YY  → günün/ayın iki hanesi + yılın son iki hanesi
  • sıra      → sistemdeki toplam kayıt sırası (sürekli artar, sıfırlanmaz)

Örn: IS07062619  → 07.06.2026, sistemdeki 19. iş emri kaydı
     FAT07062619 → 07.06.2026, sistemdeki 19. fatura kaydı
"""
from datetime import date


def generate_order_no() -> str:
    """IS + GGAAYY + toplam kayıt sırası. Örn: IS07062619"""
    from app.models.work_order import WorkOrder
    # Toplam kayıt sırası: silinmişler dahil tüm kayıtlar sayılır ki numara
    # asla tekrar etmesin (soft-delete sonrası çakışmayı önler).
    seq = WorkOrder.query.count() + 1
    return f"IS{date.today().strftime('%d%m%y')}{seq}"


def generate_invoice_no() -> str:
    """FAT + GGAAYY + toplam kayıt sırası. Örn: FAT07062619"""
    from app.models.finance import Invoice
    seq = Invoice.query.count() + 1
    return f"FAT{date.today().strftime('%d%m%y')}{seq}"
