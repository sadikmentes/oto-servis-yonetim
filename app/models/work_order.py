from datetime import datetime
from app.extensions import db


class WorkOrder(db.Model):
    __tablename__ = 'work_orders'

    id               = db.Column(db.Integer, primary_key=True)
    order_no         = db.Column(db.String(20), unique=True, nullable=False)
    vehicle_id       = db.Column(db.Integer, db.ForeignKey('vehicles.id'),  nullable=False)
    customer_id      = db.Column(db.Integer, db.ForeignKey('customers.id'), nullable=False)
    technician_id    = db.Column(db.Integer, db.ForeignKey('users.id'),     nullable=True)
    receptionist_id  = db.Column(db.Integer, db.ForeignKey('users.id'),     nullable=True)
    status           = db.Column(db.String(30), default='waiting')
    complaint        = db.Column(db.Text)
    notes            = db.Column(db.Text)
    estimated_delivery = db.Column(db.DateTime)
    actual_delivery  = db.Column(db.DateTime)
    mileage_in       = db.Column(db.Integer)
    created_at       = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at       = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    deleted_at       = db.Column(db.DateTime, nullable=True)

    operations   = db.relationship(
        'WorkOrderOperation', backref='work_order', lazy=True,
        order_by='WorkOrderOperation.sort_order, WorkOrderOperation.id'
    )
    parts_used   = db.relationship('WorkOrderPart',      backref='work_order', lazy=True)
    photos       = db.relationship(
        'WorkOrderPhoto', backref='work_order', lazy=True,
        order_by='WorkOrderPhoto.created_at'
    )
    technician   = db.relationship('User', foreign_keys=[technician_id])
    receptionist = db.relationship('User', foreign_keys=[receptionist_id])
    customer     = db.relationship('Customer', foreign_keys=[customer_id])
    payments     = db.relationship(
        'WorkOrderPayment', backref='work_order', lazy=True,
        order_by='WorkOrderPayment.created_at'
    )

    STATUS_MAP = {
        'waiting':       ('Bekliyor',       'warning'),
        'parts_waiting': ('Parça Bekliyor', 'info'),
        'completed':     ('Tamamlandı',     'success'),
    }

    @property
    def status_display(self) -> str:
        return self.STATUS_MAP.get(self.status, (self.status, 'secondary'))[0]

    @property
    def status_color(self) -> str:
        return self.STATUS_MAP.get(self.status, (self.status, 'secondary'))[1]

    @property
    def labor_total(self) -> float:
        """Sadece işçilik toplamı (CİRO hesabı bunu kullanır)."""
        return sum(op.labor_cost or 0 for op in self.operations)

    @property
    def operation_parts_total(self) -> float:
        """İşlemlere bağlı parça ücretleri (manuel girilen)."""
        return sum(op.parts_cost or 0 for op in self.operations)

    @property
    def parts_total(self) -> float:
        """Stoktan eklenen parçaların toplamı + işleme bağlı parça ücreti."""
        stock_parts = sum((p.quantity or 0) * (p.unit_price or 0) for p in self.parts_used)
        return stock_parts + self.operation_parts_total

    @property
    def total_cost(self) -> float:
        return self.labor_total + self.parts_total

    @property
    def total_paid(self) -> float:
        """İş emrine (fatura öncesi) alınan avans/parçalı ödemelerin toplamı."""
        return sum(p.amount or 0 for p in self.payments)

    @property
    def labor_paid(self) -> float:
        """İşçilik olarak tahsil edilen tutar (kategori boşsa işçilik sayılır)."""
        return sum(p.amount or 0 for p in self.payments if (p.category or 'labor') != 'parts')

    @property
    def parts_paid(self) -> float:
        """Parça olarak tahsil edilen tutar."""
        return sum(p.amount or 0 for p in self.payments if (p.category or 'labor') == 'parts')

    @property
    def labor_due(self) -> float:
        """Tahsil edilmemiş işçilik."""
        return max(0, self.labor_total - self.labor_paid)

    @property
    def parts_due(self) -> float:
        """Tahsil edilmemiş parça tutarı."""
        return max(0, self.parts_total - self.parts_paid)

    @property
    def balance_due(self) -> float:
        """Genel toplamdan alınan ödemeler düşülünce kalan tutar."""
        return max(0, self.total_cost - self.total_paid)

    @property
    def payment_status(self) -> str:
        if self.total_paid <= 0:
            return 'unpaid'
        if self.total_cost > 0 and self.total_paid >= self.total_cost:
            return 'paid'
        return 'partial'

    @property
    def payment_status_display(self) -> str:
        return {'unpaid': 'Ödenmedi', 'partial': 'Kısmi Ödendi', 'paid': 'Ödendi'}[self.payment_status]

    @property
    def payment_status_color(self) -> str:
        return {'unpaid': 'secondary', 'partial': 'warning', 'paid': 'success'}[self.payment_status]

    @property
    def is_overdue(self) -> bool:
        if self.estimated_delivery and self.status != 'completed':
            return datetime.utcnow() > self.estimated_delivery
        return False

    def __repr__(self) -> str:
        return f'<WorkOrder {self.order_no}>'


class WorkOrderOperation(db.Model):
    __tablename__ = 'work_order_operations'

    id            = db.Column(db.Integer, primary_key=True)
    work_order_id = db.Column(db.Integer, db.ForeignKey('work_orders.id'), nullable=False)
    description   = db.Column(db.Text, nullable=False)
    labor_cost    = db.Column(db.Float, default=0)   # İşçilik ücreti
    parts_cost    = db.Column(db.Float, default=0)   # Bu işleme bağlı parça ücreti
    sort_order    = db.Column(db.Integer, default=0) # Panelde gösterim sırası (düşük = üstte)
    created_by_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at    = db.Column(db.DateTime, default=datetime.utcnow)
    created_by    = db.relationship('User')

    @property
    def total_cost(self) -> float:
        return (self.labor_cost or 0) + (self.parts_cost or 0)


class WorkOrderPart(db.Model):
    __tablename__ = 'work_order_parts'

    id            = db.Column(db.Integer, primary_key=True)
    work_order_id = db.Column(db.Integer, db.ForeignKey('work_orders.id'), nullable=False)
    part_id       = db.Column(db.Integer, db.ForeignKey('parts.id'),       nullable=False)
    quantity      = db.Column(db.Integer, default=1)
    unit_price    = db.Column(db.Float,   default=0)
    created_at    = db.Column(db.DateTime, default=datetime.utcnow)
    part          = db.relationship('Part')


class WorkOrderPhoto(db.Model):
    __tablename__ = 'work_order_photos'

    id            = db.Column(db.Integer, primary_key=True)
    work_order_id = db.Column(db.Integer, db.ForeignKey('work_orders.id'), nullable=False)
    filename      = db.Column(db.String(200), nullable=False)
    photo_type    = db.Column(db.String(20), default='general')  # before | after | damage | general
    caption       = db.Column(db.String(200))
    created_at    = db.Column(db.DateTime, default=datetime.utcnow)


class WorkOrderPayment(db.Model):
    """İş emri faturalanmadan önce alınan avans / parçalı ödemeler."""
    __tablename__ = 'work_order_payments'

    id            = db.Column(db.Integer, primary_key=True)
    work_order_id = db.Column(db.Integer, db.ForeignKey('work_orders.id'), nullable=False)
    amount        = db.Column(db.Float,   nullable=False)
    method        = db.Column(db.String(20))   # cash | card | transfer
    category      = db.Column(db.String(20), default='labor')   # labor | parts
    notes         = db.Column(db.Text)
    user_id       = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at    = db.Column(db.DateTime, default=datetime.utcnow)
    user          = db.relationship('User')

    METHOD_MAP   = {'cash': 'Nakit', 'card': 'Kart', 'transfer': 'Havale/EFT'}
    CATEGORY_MAP = {'labor': 'İşçilik', 'parts': 'Parça'}

    @property
    def method_display(self) -> str:
        return self.METHOD_MAP.get(self.method, self.method or '–')

    @property
    def category_display(self) -> str:
        return self.CATEGORY_MAP.get(self.category or 'labor', 'İşçilik')
