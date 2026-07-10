from datetime import datetime
from app.extensions import db


class Appointment(db.Model):
    __tablename__ = 'appointments'

    id                   = db.Column(db.Integer, primary_key=True)
    customer_id          = db.Column(db.Integer, db.ForeignKey('customers.id'), nullable=False)
    vehicle_id           = db.Column(db.Integer, db.ForeignKey('vehicles.id'),  nullable=True)
    appointment_datetime = db.Column(db.DateTime, nullable=False)
    duration_minutes     = db.Column(db.Integer,  default=60)
    service_type         = db.Column(db.String(100))
    notes                = db.Column(db.Text)
    status               = db.Column(db.String(20), default='scheduled')
    # scheduled | confirmed | completed | cancelled
    created_by_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at    = db.Column(db.DateTime, default=datetime.utcnow)

    customer   = db.relationship('Customer', backref='appointments')
    vehicle    = db.relationship('Vehicle',  backref='appointments')
    created_by = db.relationship('User')

    @property
    def status_display(self) -> str:
        return {
            'scheduled':  'Planlandı',
            'confirmed':  'Onaylandı',
            'completed':  'Tamamlandı',
            'cancelled':  'İptal',
        }.get(self.status, self.status)

    @property
    def status_color(self) -> str:
        return {
            'scheduled': 'info',
            'confirmed': 'primary',
            'completed': 'success',
            'cancelled': 'danger',
        }.get(self.status, 'secondary')

    def __repr__(self) -> str:
        return f'<Appointment {self.id} – {self.customer_id}>'
