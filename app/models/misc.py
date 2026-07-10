"""
misc.py  —  AuditLog, Notification, ServiceReminder modelleri
"""
from datetime import datetime, date
from app.extensions import db


class AuditLog(db.Model):
    __tablename__ = 'audit_logs'

    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey('users.id'))
    action     = db.Column(db.String(100))
    table_name = db.Column(db.String(50))
    record_id  = db.Column(db.Integer)
    details    = db.Column(db.Text)
    ip_address = db.Column(db.String(45))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user       = db.relationship('User')


class Notification(db.Model):
    __tablename__ = 'notifications'

    id                = db.Column(db.Integer, primary_key=True)
    user_id           = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    message           = db.Column(db.Text, nullable=False)
    notification_type = db.Column(db.String(30))   # stock | appointment | workorder | reminder
    link              = db.Column(db.String(200))
    is_read           = db.Column(db.Boolean, default=False)
    created_at        = db.Column(db.DateTime, default=datetime.utcnow)


class ServiceReminder(db.Model):
    __tablename__ = 'service_reminders'

    id            = db.Column(db.Integer, primary_key=True)
    vehicle_id    = db.Column(db.Integer, db.ForeignKey('vehicles.id'),    nullable=False)
    customer_id   = db.Column(db.Integer, db.ForeignKey('customers.id'),   nullable=False)
    work_order_id = db.Column(db.Integer, db.ForeignKey('work_orders.id'), nullable=True)
    service_type  = db.Column(db.String(100), nullable=False)
    due_date      = db.Column(db.Date,        nullable=False)
    notes         = db.Column(db.Text)
    is_completed  = db.Column(db.Boolean,     default=False)
    completed_at  = db.Column(db.DateTime)
    created_at    = db.Column(db.DateTime,    default=datetime.utcnow)
    created_by_id = db.Column(db.Integer, db.ForeignKey('users.id'))

    vehicle    = db.relationship('Vehicle')
    customer   = db.relationship('Customer')
    work_order = db.relationship('WorkOrder')
    created_by = db.relationship('User')

    @property
    def days_until(self) -> int:
        return (self.due_date - date.today()).days

    @property
    def status_color(self) -> str:
        if self.is_completed:
            return 'success'
        d = self.days_until
        if d < 0:
            return 'danger'
        if d <= 7:
            return 'warning'
        if d <= 30:
            return 'info'
        return 'secondary'

    @property
    def status_label(self) -> str:
        if self.is_completed:
            return 'Tamamlandı'
        d = self.days_until
        if d < 0:
            return f'{-d} gün gecikti'
        if d == 0:
            return 'Bugün'
        if d == 1:
            return 'Yarın'
        if d <= 7:
            return f'{d} gün sonra'
        return f'{d} gün kaldı'
