"""Servis hatırlatma akışları."""


def test_hatirlatma_ekle_sure_ile(receptionist, ids, app):
    r = receptionist.post('/hatirlatmalar/yeni', data={
        'vehicle_id': str(ids['vehicle']), 'service_type': 'Yağ Değişimi',
        'duration_days': '90'})
    assert r.status_code == 302
    from app.models import ServiceReminder
    with app.app_context():
        assert ServiceReminder.query.count() == 1


def test_hatirlatma_ekle_tarih_ile(receptionist, ids, app):
    r = receptionist.post('/hatirlatmalar/yeni', data={
        'vehicle_id': str(ids['vehicle']), 'service_type': 'Muayene',
        'due_date': '2027-01-15'})
    assert r.status_code == 302


def test_hatirlatma_gecersiz_arac_id_500_yok(receptionist):
    r = receptionist.post('/hatirlatmalar/yeni', data={
        'vehicle_id': 'abc', 'service_type': 'Test', 'duration_days': '30'})
    assert r.status_code in (302, 404)     # 500 DEĞİL


def test_hatirlatma_arac_secilmemis_500_yok(receptionist):
    r = receptionist.post('/hatirlatmalar/yeni', data={
        'service_type': 'Test', 'duration_days': '30'})
    assert r.status_code in (302, 404)


def test_hatirlatma_gecersiz_tarih_500_yok(receptionist, ids):
    r = receptionist.post('/hatirlatmalar/yeni', data={
        'vehicle_id': str(ids['vehicle']), 'service_type': 'Test',
        'due_date': 'bozuk-tarih'})
    assert r.status_code == 302            # "geçersiz tarih", çökme yok


def test_hatirlatma_sure_de_tarih_de_yok_500_yok(receptionist, ids):
    r = receptionist.post('/hatirlatmalar/yeni', data={
        'vehicle_id': str(ids['vehicle']), 'service_type': 'Test'})
    assert r.status_code == 302            # "süre veya tarih girilmeli"


def test_hatirlatma_tamamla(receptionist, ids, app):
    receptionist.post('/hatirlatmalar/yeni', data={
        'vehicle_id': str(ids['vehicle']), 'service_type': 'Test', 'duration_days': '30'})
    from app.models import ServiceReminder
    with app.app_context():
        rid = ServiceReminder.query.first().id
    r = receptionist.post(f'/hatirlatmalar/{rid}/tamam')
    assert r.status_code == 302
    with app.app_context():
        assert ServiceReminder.query.get(rid).is_completed is True
