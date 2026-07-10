"""
Ortak test fixture'ları — tüm modüller için.

Bellek içi SQLite, CSRF ve rate-limit kapalı (birim testler için).
Her rol (admin / receptionist / technician) için giriş yapmış client sağlar
ve temel seed veriyi (müşteri, araç, parça) hazırlar.
"""
import os
import tempfile
from datetime import datetime, timedelta

import pytest

import config as config_module
from app import create_app
from app.extensions import db
from app.models import User, Customer, Vehicle, Part


@pytest.fixture
def app():
    # Her test için izole, geçici dosya tabanlı SQLite (production davranışı).
    # init_db()'deki DDL migration ayrı bağlantı açtığı için :memory: ile veri
    # kaybı olur; dosya DB bunu çözer.
    fd, db_path = tempfile.mkstemp(suffix='.db', prefix='test_otoservis_')
    os.close(fd)
    uri = 'sqlite:///' + db_path.replace('\\', '/')
    # Sınıf özniteliği create_app'ten ÖNCE ayarlanmalı (config import anında okunur).
    _orig_uri = config_module.TestingConfig.SQLALCHEMY_DATABASE_URI
    config_module.TestingConfig.SQLALCHEMY_DATABASE_URI = uri

    # Seed kullanıcı parolaları artık koddan kaldırıldı; testlerin bilinen
    # kimlik bilgileriyle gerçek giriş akışını sınayabilmesi için env'den verilir.
    os.environ.setdefault('SEED_ADMIN_PASSWORD', 'admin123')
    os.environ.setdefault('SEED_USTA_PASSWORD',  'usta123')
    os.environ.setdefault('SEED_RES_PASSWORD',   'res123')

    # create_app('testing') tabloları kurar ve varsayılan kullanıcıları
    # (admin / usta1 / resepsiyon) init_db() ile oluşturur.
    app = create_app('testing')
    app.config.update(RATELIMIT_ENABLED=False)
    with app.app_context():
        _seed()
        yield app
        db.session.remove()
        db.engine.dispose()

    config_module.TestingConfig.SQLALCHEMY_DATABASE_URI = _orig_uri
    try:
        os.remove(db_path)
    except OSError:
        pass


def _seed():
    """Temel test verisi (müşteri / araç / parça). Kullanıcılar init_db'den gelir."""
    c = Customer(name='Ahmet Yılmaz', phone='5551112233')
    db.session.add(c)
    db.session.flush()
    v = Vehicle(plate='34ABC34', brand='Ford', model='Focus',
                customer_id=c.id, qr_token='test-token-1')
    p = Part(name='Yağ Filtresi', category='Filtre', sale_price=150,
             purchase_price=80, stock_quantity=10, critical_stock_level=3)
    db.session.add_all([v, p])
    db.session.commit()


# ── Seed kayıtlara kolay erişim ────────────────────────────────────────
@pytest.fixture
def ids(app):
    with app.app_context():
        return {
            'admin':        User.query.filter_by(role='admin').first().id,
            'receptionist': User.query.filter_by(role='receptionist').first().id,
            'technician':   User.query.filter_by(role='technician').first().id,
            'customer':     Customer.query.first().id,
            'vehicle':      Vehicle.query.first().id,
            'part':         Part.query.first().id,
        }


def _login_client(app, role):
    c = app.test_client()
    with app.app_context():
        u = User.query.filter_by(role=role).first()
        uid, uname = u.id, u.name
    with c.session_transaction() as s:
        s['user_id'] = uid
        s['user_name'] = uname
        s['user_role'] = role
    return c


@pytest.fixture
def admin(app):
    return _login_client(app, 'admin')


@pytest.fixture
def receptionist(app):
    return _login_client(app, 'receptionist')


@pytest.fixture
def technician(app):
    return _login_client(app, 'technician')


@pytest.fixture
def anon(app):
    return app.test_client()


def future_dt(days=1):
    """Form formatında ('YYYY-MM-DDTHH:MM') gelecekteki tarih."""
    return (datetime.now() + timedelta(days=days)).strftime('%Y-%m-%dT%H:%M')
