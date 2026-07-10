"""
models/__init__.py  —  Tüm modelleri tek noktadan dışa aktarır + DB'yi başlatır.
"""
from .user        import User
from .customer    import Customer
from .vehicle     import Vehicle, VehiclePhoto
from .work_order  import (WorkOrder, WorkOrderOperation, WorkOrderPart,
                          WorkOrderPhoto, WorkOrderPayment)
from .stock       import Part, PartPhoto, StockMovement
from .finance     import Invoice, Payment
from .appointment import Appointment
from .misc        import AuditLog, Notification, ServiceReminder


def _add_columns_if_missing(db) -> None:
    """
    Yeni eklenen kolonları mevcut DB'ye migrate eder.
    GÜVENLİK: Tablo/kolon adları SADECE bu hardcoded listeden alınır,
    hiçbir kullanıcı girdisi bu fonksiyona ulaşmaz.
    """
    from sqlalchemy import text, inspect

    # ── Yalnızca bu sabit listeden migrate edilir ────────────────
    # Her tuple: (tablo_adi, kolon_adi, sql_tipi)
    # Tüm değerler kodda sabittir — kullanıcı girdisi YOK.
    SAFE_MIGRATIONS: list[tuple[str, str, str]] = [
        ("vehicles", "oil_type",           "VARCHAR(50)"),
        ("vehicles", "oil_brand",          "VARCHAR(50)"),
        ("vehicles", "next_oil_change_km", "INTEGER"),
        ("vehicles", "tire_size",          "VARCHAR(30)"),
        ("vehicles", "battery_info",       "VARCHAR(100)"),
        ("vehicles", "engine_cc",          "VARCHAR(20)"),
        ("vehicles", "turbo",              "BOOLEAN DEFAULT 0"),
        ("vehicles", "notes",              "TEXT"),
        ("vehicles", "qr_token",           "VARCHAR(36)"),
        ("users",    "deleted_at",         "DATETIME"),
        ("users",    "must_change_password", "BOOLEAN DEFAULT 0"),
        ("work_order_operations", "parts_cost", "FLOAT DEFAULT 0"),
        ("work_order_operations", "sort_order", "INTEGER"),
        ("work_order_payments", "category", "VARCHAR(20)"),
        ("payments",            "category", "VARCHAR(20)"),
    ]

    # İzin verilen tablo ve kolon adları whitelist'i (ekstra güvence)
    ALLOWED_TABLES  = {"vehicles", "users", "customers", "parts",
                       "work_orders", "work_order_operations",
                       "work_order_payments", "payments"}
    ALLOWED_TYPES   = {"VARCHAR(50)", "VARCHAR(30)", "VARCHAR(36)", "VARCHAR(20)",
                       "VARCHAR(100)", "INTEGER", "BOOLEAN DEFAULT 0", "TEXT",
                       "DATETIME", "FLOAT DEFAULT 0"}

    insp = inspect(db.engine)
    with db.engine.connect() as conn:
        for table, col, col_type in SAFE_MIGRATIONS:
            # Whitelist doğrulaması — beklenmedik bir değer girerse atla
            if table not in ALLOWED_TABLES or col_type not in ALLOWED_TYPES:
                continue
            # Kolon adı sadece harf, rakam ve alt çizgi içermeli
            if not col.replace('_', '').isalnum():
                continue
            try:
                existing = [c["name"] for c in insp.get_columns(table)]
                if col not in existing:
                    # SQL sabit string olarak yazılır, değerler interpolasyonla değil
                    # whitelist kontrolünden geçmiş sabit tuple değerleridir
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col} {col_type}"))  # noqa: S608
                    conn.commit()
                    print(f"[MIGRATE] {table}.{col} eklendi")
            except Exception:
                pass   # Zaten var veya hata — sessizce geç


def init_db():
    """Tabloları oluşturur ve varsayılan kullanıcıları ekler."""
    from app.extensions import db
    import uuid, os, secrets

    db.create_all()

    # ── Eksik kolonları güvenli şekilde ekle (eski DB uyumluluğu) ─
    # must_change_password kolonu kullanıcı seed'inden ÖNCE eklenmeli ki
    # aşağıda bu alana yazabilelim.
    _add_columns_if_missing(db)

    # ── Varsayılan kullanıcılar ──────────────────────────────────
    # Parolalar artık kodda SABİT DEĞİL:
    #   • İlgili env değişkeni tanımlıysa o kullanılır.
    #   • Yoksa kriptografik olarak rastgele üretilip konsola bir kez yazılır.
    # Her seed kullanıcı ilk girişte şifre değiştirmeye zorlanır.
    SEED_USERS = [
        dict(username='admin',      name='Sistem Yöneticisi', role='admin',
             email='admin@otoservis.com', phone='05001234567',
             env='SEED_ADMIN_PASSWORD', weak='admin123'),
        dict(username='usta1',      name='Ahmet Usta',        role='technician',
             email=None, phone='05001234568',
             env='SEED_USTA_PASSWORD',  weak='usta123'),
        dict(username='resepsiyon', name='Ayşe Hanım',        role='receptionist',
             email=None, phone='05001234569',
             env='SEED_RES_PASSWORD',   weak='res123'),
    ]

    for spec in SEED_USERS:
        existing = User.query.filter_by(username=spec['username']).first()
        if existing is None:
            pw = os.environ.get(spec['env'])
            generated = pw is None
            if generated:
                pw = secrets.token_urlsafe(12)
            u = User(username=spec['username'], name=spec['name'], role=spec['role'],
                     email=spec['email'], phone=spec['phone'],
                     must_change_password=True)
            u.set_password(pw)
            db.session.add(u)
            if generated:
                print(f"[SEED] '{spec['username']}' geçici parolası: {pw}")
                print(f"       → İlk girişte değiştirilmesi ZORUNLUDUR.")
        elif existing.check_password(spec['weak']):
            # Eski kurulumda hâlâ bilinen zayıf parola kullanılıyorsa
            # ilk girişte değişime zorla.
            existing.must_change_password = True

    # ── Mevcut araçlara token ata ────────────────────────────────
    from sqlalchemy import text
    with db.engine.connect() as conn:
        rows = conn.execute(text("SELECT id FROM vehicles WHERE qr_token IS NULL")).fetchall()
    for row in rows:
        v = Vehicle.query.get(row[0])
        if v:
            v.qr_token = str(uuid.uuid4())

    # ── İşlem sırası: eski kayıtlarda sort_order'ı id ile başlat ──
    # (mevcut gösterim sırası korunur; sonrasında elle sıralanabilir)
    # Aynı oturum içinde çalıştır — ayrı bağlantı SQLite kilidine yol açar.
    db.session.execute(text(
        "UPDATE work_order_operations SET sort_order = id WHERE sort_order IS NULL"
    ))

    db.session.commit()
    print("[DB] Veritabanı hazırlandı.")


__all__ = [
    'User', 'Customer',
    'Vehicle', 'VehiclePhoto',
    'WorkOrder', 'WorkOrderOperation', 'WorkOrderPart', 'WorkOrderPhoto',
    'WorkOrderPayment',
    'Part', 'PartPhoto', 'StockMovement',
    'Invoice', 'Payment',
    'Appointment',
    'AuditLog', 'Notification', 'ServiceReminder',
    'init_db',
]
