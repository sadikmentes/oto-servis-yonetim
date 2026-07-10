"""Randevu akışları — internal error / 500 senaryoları dahil."""
from conftest import future_dt


def test_randevu_ekle(receptionist, ids, app):
    r = receptionist.post('/randevular/yeni', data={
        'customer_id': str(ids['customer']),
        'appointment_datetime': future_dt(2),
        'service_type': 'Periyodik Bakım',
    })
    assert r.status_code == 302
    from app.models import Appointment
    with app.app_context():
        assert Appointment.query.count() == 1


def test_randevu_bos_musteri_500_yok(receptionist):
    r = receptionist.post('/randevular/yeni',
                          data={'customer_id': '', 'appointment_datetime': future_dt()})
    assert r.status_code == 200


def test_randevu_gecersiz_tarih_500_yok(receptionist, ids):
    r = receptionist.post('/randevular/yeni', data={
        'customer_id': str(ids['customer']), 'appointment_datetime': 'çöp-tarih'})
    assert r.status_code == 200            # 500 DEĞİL


def test_randevu_gecersiz_musteri_id_500_yok(receptionist):
    r = receptionist.post('/randevular/yeni', data={
        'customer_id': 'abc', 'appointment_datetime': future_dt()})
    assert r.status_code == 200


def test_randevu_olmayan_musteri_500_yok(receptionist):
    r = receptionist.post('/randevular/yeni', data={
        'customer_id': '999999', 'appointment_datetime': future_dt()})
    assert r.status_code == 200


def test_randevu_gecersiz_sure_500_yok(receptionist, ids, app):
    r = receptionist.post('/randevular/yeni', data={
        'customer_id': str(ids['customer']), 'appointment_datetime': future_dt(),
        'duration_minutes': 'abc'})
    assert r.status_code == 302            # süre varsayılan 60 olur, çökmez


def test_randevu_duzenle_gecersiz_tarih_500_yok(receptionist, ids, app):
    # önce geçerli bir randevu oluştur
    receptionist.post('/randevular/yeni', data={
        'customer_id': str(ids['customer']), 'appointment_datetime': future_dt()})
    from app.models import Appointment
    with app.app_context():
        aid = Appointment.query.first().id
    r = receptionist.post(f'/randevular/{aid}/duzenle', data={
        'customer_id': str(ids['customer']), 'appointment_datetime': 'bozuk'})
    assert r.status_code == 200            # 500 DEĞİL


def test_randevu_durum_degistir(receptionist, ids, app):
    receptionist.post('/randevular/yeni', data={
        'customer_id': str(ids['customer']), 'appointment_datetime': future_dt()})
    from app.models import Appointment
    with app.app_context():
        aid = Appointment.query.first().id
    r = receptionist.post(f'/randevular/{aid}/durum/confirmed')
    assert r.status_code == 302
    with app.app_context():
        assert Appointment.query.get(aid).status == 'confirmed'


def test_randevu_gecersiz_durum_500_yok(receptionist, ids, app):
    receptionist.post('/randevular/yeni', data={
        'customer_id': str(ids['customer']), 'appointment_datetime': future_dt()})
    from app.models import Appointment
    with app.app_context():
        aid = Appointment.query.first().id
    r = receptionist.post(f'/randevular/{aid}/durum/HACKED')
    assert r.status_code == 302            # geçersiz durum reddedilir
