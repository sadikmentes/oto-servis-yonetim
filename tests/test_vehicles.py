"""
Araç ekleme/düzenleme için kapsamlı testler.

Amaç: "internal error", "mükerrer kayıt" ve "500 sunucu hatası" sorunlarının
bir daha yaşanmadığını garanti etmek. Hem birim hem de gerçek son-kullanıcı
(login → form → CSRF token → submit) akışlarını kapsar.

Çalıştır:  python -m pytest tests/ -v
"""
import re
import uuid
import threading

import pytest

from app import create_app
from app.extensions import db
from app.models import Customer, Vehicle, User


# ─────────────────────────────────────────────────────────────────────────
#  Fixtures
# ─────────────────────────────────────────────────────────────────────────
@pytest.fixture
def app():
    app = create_app('testing')
    app.config.update(
        SQLALCHEMY_DATABASE_URI='sqlite:///:memory:',
        WTF_CSRF_ENABLED=False,          # birim testler için kapalı
        RATELIMIT_ENABLED=False,
    )
    with app.app_context():
        db.create_all()
        # Admin kullanıcı
        u = User(username='admin', name='Admin', role='admin', is_active=True)
        u.set_password('test1234')
        db.session.add(u)
        # Müşteri
        c = Customer(name='Test Müşteri', phone='5550000000')
        db.session.add(c)
        db.session.commit()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def auth_client(app):
    """Giriş yapmış (admin) test client."""
    c = app.test_client()
    with c.session_transaction() as s:
        with app.app_context():
            u = User.query.filter_by(username='admin').first()
            s['user_id'] = u.id
            s['user_name'] = u.name
            s['user_role'] = u.role
    return c


def _customer_id(app):
    with app.app_context():
        return Customer.query.first().id


def _base_form(cid, plate='34 ABC 100'):
    return {
        'plate': plate, 'brand': 'Ford', 'model': 'Focus',
        'customer_id': str(cid),
    }


# ─────────────────────────────────────────────────────────────────────────
#  1. Mutlu yol — normal araç ekleme
# ─────────────────────────────────────────────────────────────────────────
def test_normal_ekleme(auth_client, app):
    cid = _customer_id(app)
    r = auth_client.post('/araclar/yeni', data=_base_form(cid), follow_redirects=False)
    assert r.status_code == 302               # detaya yönlendirir
    with app.app_context():
        v = Vehicle.query.filter_by(plate='34ABC100').first()
        assert v is not None
        assert v.brand == 'Ford'
        assert v.qr_token                     # QR token üretilmiş


def test_plaka_bosluk_buyukharf_normalize(auth_client, app):
    cid = _customer_id(app)
    auth_client.post('/araclar/yeni', data=_base_form(cid, plate=' 34 abc 100 '))
    with app.app_context():
        assert Vehicle.query.filter_by(plate='34ABC100').count() == 1


# ─────────────────────────────────────────────────────────────────────────
#  2. Mükerrer kayıt — ASLA aynı plakadan iki tane olmamalı
# ─────────────────────────────────────────────────────────────────────────
def test_ayni_plaka_iki_kez_500_yok_mukerrer_yok(auth_client, app):
    cid = _customer_id(app)
    r1 = auth_client.post('/araclar/yeni', data=_base_form(cid))
    r2 = auth_client.post('/araclar/yeni', data=_base_form(cid))
    assert r1.status_code == 302
    assert r2.status_code == 302              # 500 DEĞİL — mevcut araca yönlendirir
    with app.app_context():
        assert Vehicle.query.filter_by(plate='34ABC100', deleted_at=None).count() == 1


def test_cift_gonderim_hizli_ardisik(auth_client, app):
    """Kullanıcı butona hızlıca 5 kez basmış gibi — tek kayıt kalmalı."""
    cid = _customer_id(app)
    for _ in range(5):
        r = auth_client.post('/araclar/yeni', data=_base_form(cid, plate='06 XY 999'))
        assert r.status_code in (200, 302)    # hiçbiri 500 olmamalı
    with app.app_context():
        assert Vehicle.query.filter_by(plate='06XY999', deleted_at=None).count() == 1


def test_silinmis_plaka_tekrar_eklenebilir(auth_client, app):
    cid = _customer_id(app)
    auth_client.post('/araclar/yeni', data=_base_form(cid, plate='35 AA 12'))
    with app.app_context():
        v = Vehicle.query.filter_by(plate='35AA12').first()
        from datetime import datetime
        v.deleted_at = datetime.utcnow()
        db.session.commit()
    # silindikten sonra aynı plaka tekrar eklenebilmeli (500 yok)
    r = auth_client.post('/araclar/yeni', data=_base_form(cid, plate='35 AA 12'))
    assert r.status_code == 302


# ─────────────────────────────────────────────────────────────────────────
#  3. Internal error / 500 — geçersiz girişlerde ÇÖKMEMELİ
# ─────────────────────────────────────────────────────────────────────────
def test_bos_musteri_500_yok(auth_client, app):
    r = auth_client.post('/araclar/yeni',
                         data={'plate': '34 A 1', 'brand': 'X', 'model': 'Y', 'customer_id': ''})
    assert r.status_code == 200               # form hatayla döner, 500 yok
    with app.app_context():
        assert Vehicle.query.filter_by(plate='34A1').count() == 0


def test_gecersiz_musteri_id_500_yok(auth_client, app):
    r = auth_client.post('/araclar/yeni',
                         data={'plate': '34 A 2', 'brand': 'X', 'model': 'Y', 'customer_id': '999999'})
    assert r.status_code == 200
    with app.app_context():
        assert Vehicle.query.filter_by(plate='34A2').count() == 0


def test_musteri_id_metin_500_yok(auth_client, app):
    r = auth_client.post('/araclar/yeni',
                         data={'plate': '34 A 3', 'brand': 'X', 'model': 'Y', 'customer_id': 'abc'})
    assert r.status_code == 200


def test_bos_plaka_500_yok(auth_client, app):
    cid = _customer_id(app)
    r = auth_client.post('/araclar/yeni',
                         data={'plate': '   ', 'brand': 'X', 'model': 'Y', 'customer_id': str(cid)})
    assert r.status_code == 200


def test_eksik_plaka_reddedilir(auth_client, app):
    """Eksik/hatalı plaka (örn. son haneleri yok) kabul edilmemeli."""
    cid = _customer_id(app)
    r = auth_client.post('/araclar/yeni',
                         data={'plate': '34 AB', 'brand': 'X', 'model': 'Y', 'customer_id': str(cid)})
    assert r.status_code == 200               # forma hatayla döner
    with app.app_context():
        assert Vehicle.query.filter_by(plate='34AB').count() == 0


def test_gecersiz_tarih_ve_sayilar_500_yok(auth_client, app):
    cid = _customer_id(app)
    r = auth_client.post('/araclar/yeni', data={
        'plate': '34 GEC 12', 'brand': 'X', 'model': 'Y', 'customer_id': str(cid),
        'inspection_date': 'çöp', 'year': 'xxxx', 'mileage': 'çok',
        'next_oil_change_km': '???',
    })
    assert r.status_code == 302               # kaydedilir, bozuk alanlar None
    with app.app_context():
        v = Vehicle.query.filter_by(plate='34GEC12').first()
        assert v is not None
        assert v.year is None
        assert v.mileage is None
        assert v.inspection_date is None


# ─────────────────────────────────────────────────────────────────────────
#  4. Teknik alanlar gerçekten kaydediliyor mu?
# ─────────────────────────────────────────────────────────────────────────
def test_teknik_alanlar_kaydediliyor(auth_client, app):
    cid = _customer_id(app)
    auth_client.post('/araclar/yeni', data={
        'plate': '34 TEK 12', 'brand': 'BMW', 'model': '320', 'customer_id': str(cid),
        'oil_type': '5W-30', 'oil_brand': 'Castrol', 'next_oil_change_km': '120000',
        'tire_size': '205/55 R16', 'battery_info': '60Ah Varta', 'engine_cc': '2000',
        'turbo': 'on', 'notes': 'kronik arıza notu', 'color': 'Beyaz',
        'inspection_date': '2027-01-15', 'year': '2020', 'mileage': '85000',
    })
    with app.app_context():
        v = Vehicle.query.filter_by(plate='34TEK12').first()
        assert v.oil_type == '5W-30'
        assert v.oil_brand == 'Castrol'
        assert v.next_oil_change_km == 120000
        assert v.tire_size == '205/55 R16'
        assert v.battery_info == '60Ah Varta'
        assert v.engine_cc == '2000'
        assert v.turbo is True
        assert v.notes == 'kronik arıza notu'
        assert v.year == 2020
        assert v.mileage == 85000
        assert str(v.inspection_date) == '2027-01-15'


def test_turbo_isaretsiz_false(auth_client, app):
    cid = _customer_id(app)
    auth_client.post('/araclar/yeni', data=_base_form(cid, plate='34 NT 12'))
    with app.app_context():
        assert Vehicle.query.filter_by(plate='34NT12').first().turbo is False


# ─────────────────────────────────────────────────────────────────────────
#  5. Düzenleme akışı
# ─────────────────────────────────────────────────────────────────────────
def test_duzenleme_teknik_alan_korunur(auth_client, app):
    cid = _customer_id(app)
    auth_client.post('/araclar/yeni', data={
        'plate': '34 ED 12', 'brand': 'Ford', 'model': 'Focus', 'customer_id': str(cid),
        'oil_type': '5W-30',
    })
    with app.app_context():
        vid = Vehicle.query.filter_by(plate='34ED12').first().id
    r = auth_client.post(f'/araclar/{vid}/duzenle', data={
        'plate': '34 ED 12', 'brand': 'Ford', 'model': 'Focus', 'customer_id': str(cid),
        'oil_type': '0W-20', 'mileage': '90000',
    })
    assert r.status_code == 302
    with app.app_context():
        v = Vehicle.query.get(vid)
        assert v.oil_type == '0W-20'
        assert v.mileage == 90000


def test_duzenleme_baska_aracin_plakasi_500_yok(auth_client, app):
    cid = _customer_id(app)
    auth_client.post('/araclar/yeni', data=_base_form(cid, plate='34 DA 11'))
    auth_client.post('/araclar/yeni', data=_base_form(cid, plate='34 DB 22'))
    with app.app_context():
        v2 = Vehicle.query.filter_by(plate='34DB22').first()
        vid = v2.id
    # v2'yi v1'in plakasına çevirmeye çalış -> hata mesajı, 500 yok
    r = auth_client.post(f'/araclar/{vid}/duzenle',
                         data=_base_form(cid, plate='34 DA 11'))
    assert r.status_code == 200
    with app.app_context():
        assert Vehicle.query.get(vid).plate == '34DB22'   # değişmemiş


def test_duzenleme_bos_musteri_500_yok(auth_client, app):
    cid = _customer_id(app)
    auth_client.post('/araclar/yeni', data=_base_form(cid, plate='34 EB 12'))
    with app.app_context():
        vid = Vehicle.query.filter_by(plate='34EB12').first().id
    r = auth_client.post(f'/araclar/{vid}/duzenle',
                         data={'plate': '34 EB 12', 'brand': 'X', 'model': 'Y', 'customer_id': ''})
    assert r.status_code == 200


# ─────────────────────────────────────────────────────────────────────────
#  6. Yetki & erişim kontrolleri
# ─────────────────────────────────────────────────────────────────────────
def test_giris_yapmadan_yonlendirme(client):
    r = client.get('/araclar/yeni')
    assert r.status_code == 302               # login'e yönlendirir


def test_yetkisiz_rol_engellenir(app):
    c = app.test_client()
    with c.session_transaction() as s:
        s['user_id'] = 1
        s['user_role'] = 'mechanic'           # admin/receptionist değil
    r = c.post('/araclar/yeni', data=_base_form(1), follow_redirects=False)
    assert r.status_code == 302               # dashboard'a yönlendirir, eklemez


# ─────────────────────────────────────────────────────────────────────────
#  7. GERÇEK SON-KULLANICI AKIŞI — CSRF token dahil tam tur
# ─────────────────────────────────────────────────────────────────────────
def test_uctan_uca_csrf_ile_gercek_kullanici():
    """
    Tarayıcıdaki gerçek kullanıcıyı simüle eder:
    login POST -> form GET (CSRF token meta'dan) -> araç ekle POST (token ile).
    CSRF AÇIK olarak test edilir.
    """
    app = create_app('testing')
    app.config.update(SQLALCHEMY_DATABASE_URI='sqlite:///:memory:',
                      WTF_CSRF_ENABLED=True, RATELIMIT_ENABLED=False)
    with app.app_context():
        db.create_all()
        u = User(username='admin', name='Admin', role='admin', is_active=True)
        u.set_password('test1234')
        db.session.add(u)
        db.session.add(Customer(name='M', phone='5551112233'))
        db.session.commit()
        cid = Customer.query.first().id

    c = app.test_client()

    # 1) Login sayfasından CSRF token al
    login_page = c.get('/giris' if _route_exists(app, '/giris') else '/login')
    token = _extract_csrf(login_page.get_data(as_text=True))

    # 2) Giriş yap
    login_url = _login_url(app)
    r = c.post(login_url, data={'username': 'admin', 'password': 'test1234',
                                'csrf_token': token}, follow_redirects=True)
    assert r.status_code == 200

    # 3) Yeni araç formunu aç, meta'dan CSRF token çek (gerçek tarayıcı gibi)
    form_page = c.get('/araclar/yeni')
    assert form_page.status_code == 200
    form_token = _extract_csrf(form_page.get_data(as_text=True))
    assert form_token, "Formda CSRF token bulunamadı (meta etiketi)"

    # 4) Token ile araç ekle
    r = c.post('/araclar/yeni', data={
        'plate': '34 EE 12', 'brand': 'Ford', 'model': 'Focus',
        'customer_id': str(cid), 'csrf_token': form_token,
    }, follow_redirects=False)
    assert r.status_code == 302, "Geçerli token ile ekleme başarısız oldu"

    with app.app_context():
        assert Vehicle.query.filter_by(plate='34EE12').count() == 1


def _route_exists(app, path):
    return any(str(r.rule) == path for r in app.url_map.iter_rules())


def _login_url(app):
    for r in app.url_map.iter_rules():
        if r.endpoint == 'auth.login':
            return str(r.rule)
    return '/login'


def _extract_csrf(html):
    # meta etiketi veya hidden input'tan token çek
    m = re.search(r'name="csrf-token"\s+content="([^"]+)"', html)
    if m:
        return m.group(1)
    m = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
    return m.group(1) if m else ''
