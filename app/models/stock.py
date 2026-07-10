from datetime import datetime
from app.extensions import db


class Part(db.Model):
    __tablename__ = 'parts'

    id                  = db.Column(db.Integer, primary_key=True)
    name                = db.Column(db.String(120), nullable=False)
    category            = db.Column(db.String(60),  default='Diğer')
    barcode             = db.Column(db.String(50))
    oem_code            = db.Column(db.String(50))
    brand               = db.Column(db.String(50))
    supplier            = db.Column(db.String(100))
    unit                = db.Column(db.String(20),  default='Adet')   # Adet | Litre | Metre | Kg
    purchase_price      = db.Column(db.Float,       default=0)
    sale_price          = db.Column(db.Float,       default=0)
    stock_quantity      = db.Column(db.Integer,     default=0)
    critical_stock_level = db.Column(db.Integer,    default=5)
    shelf_location      = db.Column(db.String(30))
    compatible_vehicles = db.Column(db.Text)
    notes               = db.Column(db.Text)
    created_at          = db.Column(db.DateTime,    default=datetime.utcnow)
    deleted_at          = db.Column(db.DateTime,    nullable=True)

    @property
    def is_critical(self) -> bool:
        return self.stock_quantity <= self.critical_stock_level

    @property
    def profit_margin(self) -> float:
        if self.purchase_price and self.purchase_price > 0:
            return ((self.sale_price - self.purchase_price) / self.purchase_price) * 100
        return 0

    def __repr__(self) -> str:
        return f'<Part {self.name}>'


class PartPhoto(db.Model):
    __tablename__ = 'part_photos'

    id         = db.Column(db.Integer, primary_key=True)
    part_id    = db.Column(db.Integer, db.ForeignKey('parts.id'), nullable=False)
    filename   = db.Column(db.String(200), nullable=False)
    caption    = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    part       = db.relationship('Part', backref='photos')


class StockMovement(db.Model):
    __tablename__ = 'stock_movements'

    id            = db.Column(db.Integer, primary_key=True)
    part_id       = db.Column(db.Integer, db.ForeignKey('parts.id'),  nullable=False)
    movement_type = db.Column(db.String(10))   # in | out
    quantity      = db.Column(db.Integer)
    reference     = db.Column(db.String(50))
    notes         = db.Column(db.Text)
    user_id       = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at    = db.Column(db.DateTime, default=datetime.utcnow)
    part          = db.relationship('Part', backref='movements')
    user          = db.relationship('User')
