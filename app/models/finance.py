from datetime import datetime
from app.extensions import db


class Invoice(db.Model):
    __tablename__ = 'invoices'

    id            = db.Column(db.Integer, primary_key=True)
    invoice_no    = db.Column(db.String(20), unique=True, nullable=False)
    work_order_id = db.Column(db.Integer, db.ForeignKey('work_orders.id'),  nullable=False)
    customer_id   = db.Column(db.Integer, db.ForeignKey('customers.id'),    nullable=False)
    labor_total   = db.Column(db.Float,   default=0)
    parts_total   = db.Column(db.Float,   default=0)
    tax_rate      = db.Column(db.Float,   default=20)
    discount      = db.Column(db.Float,   default=0)
    total_amount  = db.Column(db.Float,   default=0)
    paid_amount   = db.Column(db.Float,   default=0)
    status        = db.Column(db.String(20), default='pending')   # pending | partial | paid
    notes         = db.Column(db.Text)
    created_at    = db.Column(db.DateTime, default=datetime.utcnow)

    work_order = db.relationship('WorkOrder', backref=db.backref('invoice', uselist=False))
    customer   = db.relationship('Customer',  backref='invoices')
    payments   = db.relationship('Payment',   backref='invoice', lazy=True)

    @property
    def remaining(self) -> float:
        return max(0, self.total_amount - self.paid_amount)

    @property
    def status_display(self) -> str:
        return {'pending': 'Bekliyor', 'partial': 'Kısmi Ödendi', 'paid': 'Ödendi'}.get(
            self.status, self.status
        )

    @property
    def status_color(self) -> str:
        return {'pending': 'danger', 'partial': 'warning', 'paid': 'success'}.get(
            self.status, 'secondary'
        )

    def __repr__(self) -> str:
        return f'<Invoice {self.invoice_no}>'


class Payment(db.Model):
    __tablename__ = 'payments'

    id         = db.Column(db.Integer, primary_key=True)
    invoice_id = db.Column(db.Integer, db.ForeignKey('invoices.id'), nullable=False)
    amount     = db.Column(db.Float,   nullable=False)
    method     = db.Column(db.String(20))   # cash | card | transfer
    category   = db.Column(db.String(20), default='labor')   # labor | parts
    notes      = db.Column(db.Text)
    user_id    = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user       = db.relationship('User')

    CATEGORY_MAP = {'labor': 'İşçilik', 'parts': 'Parça'}

    @property
    def category_display(self) -> str:
        return self.CATEGORY_MAP.get(self.category or 'labor', 'İşçilik')
