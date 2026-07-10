from datetime import datetime, date
from app.extensions import db


class Vehicle(db.Model):
    __tablename__ = 'vehicles'

    id               = db.Column(db.Integer, primary_key=True)
    plate            = db.Column(db.String(20),  nullable=False, unique=True)
    brand            = db.Column(db.String(50),  nullable=False)
    model            = db.Column(db.String(50),  nullable=False)
    package          = db.Column(db.String(50))
    year             = db.Column(db.Integer)
    mileage          = db.Column(db.Integer)
    chassis_no       = db.Column(db.String(50))
    engine_no        = db.Column(db.String(50))
    fuel_type        = db.Column(db.String(20))
    transmission     = db.Column(db.String(20))
    color            = db.Column(db.String(30))
    owner_name       = db.Column(db.String(120))
    insurance_info   = db.Column(db.Text)
    inspection_date  = db.Column(db.Date)
    last_service_date = db.Column(db.Date)
    # Teknik detaylar
    oil_type         = db.Column(db.String(50))    # 5W-30, 5W-40
    oil_brand        = db.Column(db.String(50))
    next_oil_change_km = db.Column(db.Integer)
    tire_size        = db.Column(db.String(30))    # 205/55 R16
    battery_info     = db.Column(db.String(100))
    engine_cc        = db.Column(db.String(20))    # 1600, 2000
    turbo            = db.Column(db.Boolean, default=False)
    notes            = db.Column(db.Text)
    qr_token         = db.Column(db.String(36), unique=True, nullable=True)
    customer_id      = db.Column(db.Integer, db.ForeignKey('customers.id'), nullable=False)
    created_at       = db.Column(db.DateTime, default=datetime.utcnow)
    deleted_at       = db.Column(db.DateTime, nullable=True)

    work_orders = db.relationship(
        'WorkOrder', backref='vehicle', lazy=True,
        primaryjoin="and_(WorkOrder.vehicle_id==Vehicle.id, WorkOrder.deleted_at==None)"
    )
    photos = db.relationship(
        'VehiclePhoto', backref='vehicle', lazy=True,
        order_by='VehiclePhoto.created_at'
    )

    # ── Muayene uyarıları ────────────────────────────────────────
    @property
    def inspection_expired(self) -> bool:
        return bool(self.inspection_date and self.inspection_date < date.today())

    @property
    def inspection_soon(self) -> bool:
        if not self.inspection_date:
            return False
        days = (self.inspection_date - date.today()).days
        return 0 <= days <= 30

    def __repr__(self) -> str:
        return f'<Vehicle {self.plate}>'


class VehiclePhoto(db.Model):
    __tablename__ = 'vehicle_photos'

    id         = db.Column(db.Integer, primary_key=True)
    vehicle_id = db.Column(db.Integer, db.ForeignKey('vehicles.id'), nullable=False)
    filename   = db.Column(db.String(200), nullable=False)
    caption    = db.Column(db.String(200))
    photo_type = db.Column(db.String(20), default='general')  # general | before | after | damage
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
