from datetime import datetime
from sqlalchemy import func
from app.extensions import db


class Customer(db.Model):
    __tablename__ = 'customers'

    id         = db.Column(db.Integer, primary_key=True)
    name       = db.Column(db.String(120), nullable=False)
    phone      = db.Column(db.String(20),  nullable=False)
    email      = db.Column(db.String(120))
    address    = db.Column(db.Text)
    tc_no      = db.Column(db.String(11))
    notes      = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    deleted_at = db.Column(db.DateTime, nullable=True)

    # Yalnızca silinmemiş araçlar
    vehicles = db.relationship(
        'Vehicle', backref='customer', lazy=True,
        primaryjoin="and_(Vehicle.customer_id==Customer.id, Vehicle.deleted_at==None)"
    )

    # ── Hesaplanan özellikler ────────────────────────────────────
    @property
    def total_spent(self) -> float:
        from app.models.finance import Invoice
        return db.session.query(func.sum(Invoice.total_amount)).filter(
            Invoice.customer_id == self.id
        ).scalar() or 0

    @property
    def total_debt(self) -> float:
        from app.models.finance import Invoice
        paid  = db.session.query(func.sum(Invoice.paid_amount)).filter(
            Invoice.customer_id == self.id
        ).scalar() or 0
        total = db.session.query(func.sum(Invoice.total_amount)).filter(
            Invoice.customer_id == self.id
        ).scalar() or 0
        return max(0, total - paid)

    @property
    def last_service(self):
        from app.models.work_order import WorkOrder
        wo = WorkOrder.query.filter_by(customer_id=self.id, deleted_at=None)\
            .order_by(WorkOrder.created_at.desc()).first()
        return wo.created_at if wo else None

    def __repr__(self) -> str:
        return f'<Customer {self.name}>'
