"""
stock_service.py  —  Stok alarmı ve gelir hesaplama servisleri.
"""
from app.extensions import db
from sqlalchemy import func


def check_stock_alerts() -> None:
    """
    Kritik stok seviyesine düşmüş parçalar için
    okunmamış bildirim yoksa yeni Notification oluşturur.
    """
    from app.models.stock import Part
    from app.models.misc  import Notification

    critical_parts = Part.query.filter(
        Part.deleted_at == None,
        Part.stock_quantity <= Part.critical_stock_level
    ).all()

    for part in critical_parts:
        existing = Notification.query.filter(
            Notification.notification_type == 'stock',
            Notification.link    == '/stok',
            Notification.is_read == False,
            Notification.message.like(f'%{part.name}%'),
        ).first()
        if not existing:
            n = Notification(
                message           = f'Kritik stok: {part.name} – Kalan: {part.stock_quantity} adet',
                notification_type = 'stock',
                link              = '/stok',
            )
            db.session.add(n)


def calc_revenue(start_dt=None, end_dt=None) -> float:
    """
    CİRO = SADECE İŞÇİLİK TOPLAMI.
    Parça satışları ciroya dahil edilmez (kar marjı zaten parça fiyatında).
    Tamamlanmış iş emirlerinden işçilik ücretleri toplanır.
    """
    from app.models.work_order import WorkOrder, WorkOrderOperation

    labor_q = db.session.query(func.sum(WorkOrderOperation.labor_cost))\
        .join(WorkOrder, WorkOrder.id == WorkOrderOperation.work_order_id)\
        .filter(WorkOrder.status == 'completed', WorkOrder.deleted_at == None)

    if start_dt:
        labor_q = labor_q.filter(WorkOrder.actual_delivery >= start_dt)
    if end_dt:
        labor_q = labor_q.filter(WorkOrder.actual_delivery <= end_dt)

    return float(labor_q.scalar() or 0)


def calc_parts_cost(start_dt=None, end_dt=None) -> float:
    """
    Tamamlanmış iş emirlerindeki TOPLAM PARÇA TUTARI (ciroya dahil DEĞİL):
      1) Stoktan kullanılan parçalar  → adet × parçanın alış (purchase) fiyatı
      2) "Yapılan İşlemler"e elle girilen parça ücreti (WorkOrderOperation.parts_cost)
    İkisinin toplamı tek bir parça maliyeti göstergesi olarak döner.
    """
    from app.models.work_order import WorkOrder, WorkOrderPart, WorkOrderOperation
    from app.models.stock      import Part

    # 1) Stok parçalarının alış maliyeti
    stock_q = db.session.query(
        func.sum(WorkOrderPart.quantity * Part.purchase_price)
    ).join(WorkOrder, WorkOrder.id == WorkOrderPart.work_order_id)\
     .join(Part,      Part.id == WorkOrderPart.part_id)\
     .filter(WorkOrder.status == 'completed', WorkOrder.deleted_at == None)

    # 2) İşlemlere elle girilen parça ücretleri
    op_q = db.session.query(
        func.sum(WorkOrderOperation.parts_cost)
    ).join(WorkOrder, WorkOrder.id == WorkOrderOperation.work_order_id)\
     .filter(WorkOrder.status == 'completed', WorkOrder.deleted_at == None)

    if start_dt:
        stock_q = stock_q.filter(WorkOrder.actual_delivery >= start_dt)
        op_q    = op_q.filter(WorkOrder.actual_delivery >= start_dt)
    if end_dt:
        stock_q = stock_q.filter(WorkOrder.actual_delivery <= end_dt)
        op_q    = op_q.filter(WorkOrder.actual_delivery <= end_dt)

    return float(stock_q.scalar() or 0) + float(op_q.scalar() or 0)


def calc_labor_collection() -> dict:
    """
    İşçilik bazlı tahsilat görünümü (parça/KDV ciroya dahil DEĞİL).

    Ödeme alınırken kullanıcı tutarın İŞÇİLİK mi PARÇA mı olduğunu seçer
    (WorkOrderPayment.category / Payment.category). Ciro yalnızca İŞÇİLİK
    kategorili tahsilatlardan oluşur:
      • collected_labor = Σ min(işçilik tahsilatı, işçilik tutarı)
        → işçilik için alınan avans/ödeme ANINDA ciroya girer, çift sayım yok.
      • expected_labor  = Σ max(0, işçilik tutarı − işçilik tahsilatı)
        → henüz tahsil edilmemiş işçilik = "Beklenen Ödeme" (işçilik).

    İşçilik tahsilatı = iş emri avansları (WorkOrderPayment, kategori=işçilik) +
    faturaya geçmiş ödemeler (Payment, kategori=işçilik). Fatura kesilince
    avanslar kategorisiyle birlikte faturaya taşınır; bir iş ikisinden yalnızca
    birinde sayılır. (Kategori boş/eski kayıtlar işçilik kabul edilir.)
    """
    from sqlalchemy import or_
    from app.models.work_order import WorkOrder, WorkOrderOperation, WorkOrderPayment
    from app.models.finance    import Invoice, Payment

    _is_labor_wop = or_(WorkOrderPayment.category == 'labor', WorkOrderPayment.category.is_(None))
    _is_labor_pay = or_(Payment.category == 'labor',          Payment.category.is_(None))

    # İş başına işçilik toplamı (silinmemiş iş emirleri)
    labor_rows = db.session.query(
        WorkOrderOperation.work_order_id,
        func.sum(WorkOrderOperation.labor_cost),
    ).join(WorkOrder, WorkOrder.id == WorkOrderOperation.work_order_id)\
     .filter(WorkOrder.deleted_at == None)\
     .group_by(WorkOrderOperation.work_order_id).all()
    labor_map = {wid: float(v or 0) for wid, v in labor_rows}

    # İş başına İŞÇİLİK tahsilatı: avanslar (kategori=işçilik) + fatura ödemeleri (kategori=işçilik)
    labor_paid: dict = {}
    for wid, v in db.session.query(
        WorkOrderPayment.work_order_id, func.sum(WorkOrderPayment.amount)
    ).filter(_is_labor_wop).group_by(WorkOrderPayment.work_order_id).all():
        labor_paid[wid] = labor_paid.get(wid, 0.0) + float(v or 0)
    for wid, v in db.session.query(
        Invoice.work_order_id, func.sum(Payment.amount)
    ).join(Payment, Payment.invoice_id == Invoice.id)\
     .filter(_is_labor_pay).group_by(Invoice.work_order_id).all():
        labor_paid[wid] = labor_paid.get(wid, 0.0) + float(v or 0)

    collected_labor = 0.0
    expected_labor  = 0.0
    for wid, labor in labor_map.items():
        paid = labor_paid.get(wid, 0.0)
        collected_labor += min(paid, labor)
        expected_labor  += max(0.0, labor - paid)

    return {'collected_labor': collected_labor, 'expected_labor': expected_labor}
