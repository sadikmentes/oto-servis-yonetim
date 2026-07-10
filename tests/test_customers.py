"""Müşteri ekleme/düzenleme/silme — son kullanıcı akışları."""


def test_musteri_ekle(admin, app):
    r = admin.post('/musteriler/yeni',
                   data={'name': 'Mehmet Demir', 'phone': '5559998877'})
    assert r.status_code == 302
    from app.models import Customer
    with app.app_context():
        assert Customer.query.filter_by(phone='5559998877').count() == 1


def test_musteri_eksik_ad_500_yok(admin):
    r = admin.post('/musteriler/yeni', data={'name': '', 'phone': '5551234567'})
    assert r.status_code == 200            # validasyon hatası, çökme yok


def test_musteri_eksik_telefon_500_yok(admin):
    r = admin.post('/musteriler/yeni', data={'name': 'Ali', 'phone': ''})
    assert r.status_code == 200


def test_musteri_gecersiz_tc_500_yok(admin):
    r = admin.post('/musteriler/yeni',
                   data={'name': 'Ali Veli', 'phone': '5551234567', 'tc_no': '123'})
    assert r.status_code == 200            # TC 11 hane değil -> hata mesajı


def test_musteri_uzun_alan_500_yok(admin):
    r = admin.post('/musteriler/yeni', data={
        'name': 'Ali Veli', 'phone': '5551234567', 'notes': 'x' * 5000})
    assert r.status_code in (200, 302)     # çökmemeli


def test_musteri_duzenle(admin, ids, app):
    r = admin.post(f"/musteriler/{ids['customer']}/duzenle",
                   data={'name': 'Ahmet Y. Güncel', 'phone': '5551112233'})
    assert r.status_code == 302
    from app.models import Customer
    with app.app_context():
        assert Customer.query.get(ids['customer']).name == 'Ahmet Y. Güncel'


def test_musteri_sil_sadece_admin(receptionist, ids):
    # resepsiyonist silemez -> dashboard'a yönlendirilir, 500 yok
    r = receptionist.post(f"/musteriler/{ids['customer']}/sil")
    assert r.status_code == 302


def test_musteri_sil_admin(admin, ids, app):
    r = admin.post(f"/musteriler/{ids['customer']}/sil")
    assert r.status_code == 302
    from app.models import Customer
    with app.app_context():
        assert Customer.query.get(ids['customer']).deleted_at is not None
