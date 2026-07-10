"""Stok / parça akışları."""


def test_parca_ekle(admin, app):
    r = admin.post('/stok/yeni', data={
        'name': 'Fren Balatası', 'category': 'Fren', 'purchase_price': '200',
        'sale_price': '350', 'stock_quantity': '20', 'critical_stock_level': '5'})
    assert r.status_code == 302
    from app.models import Part
    with app.app_context():
        p = Part.query.filter_by(name='Fren Balatası').first()
        assert p.sale_price == 350
        assert p.stock_quantity == 20


def test_parca_bos_ad_500_yok(admin):
    r = admin.post('/stok/yeni', data={'name': '', 'sale_price': '100'})
    assert r.status_code == 200


def test_parca_gecersiz_fiyat_500_yok(admin, app):
    r = admin.post('/stok/yeni', data={
        'name': 'Test Parça', 'purchase_price': 'bedava', 'sale_price': 'pahalı',
        'stock_quantity': 'çok', 'critical_stock_level': 'az'})
    assert r.status_code == 302            # geçersizler 0/varsayılan, çökmez
    from app.models import Part
    with app.app_context():
        p = Part.query.filter_by(name='Test Parça').first()
        assert p.purchase_price == 0
        assert p.stock_quantity == 0


def test_parca_virgullu_fiyat(admin, app):
    admin.post('/stok/yeni', data={'name': 'Virgül Parça', 'sale_price': '99,90'})
    from app.models import Part
    with app.app_context():
        assert abs(Part.query.filter_by(name='Virgül Parça').first().sale_price - 99.90) < 0.01


def test_teknisyen_parca_ekleyebilir_fiyat_sifir(technician, app):
    r = technician.post('/stok/yeni', data={
        'name': 'Tekn Parça', 'sale_price': '999', 'stock_quantity': '5'})
    assert r.status_code == 302
    from app.models import Part
    with app.app_context():
        p = Part.query.filter_by(name='Tekn Parça').first()
        assert p.sale_price == 0            # teknisyen fiyat giremez


def test_stok_hareket_giris(admin, ids, app):
    r = admin.post(f"/stok/{ids['part']}/hareket", data={
        'movement_type': 'in', 'quantity': '5'})
    assert r.status_code == 302
    from app.models import Part
    with app.app_context():
        assert Part.query.get(ids['part']).stock_quantity == 15   # 10 + 5


def test_stok_hareket_gecersiz_miktar_500_yok(admin, ids):
    r = admin.post(f"/stok/{ids['part']}/hareket", data={
        'movement_type': 'in', 'quantity': 'çok'})
    assert r.status_code == 302            # 0 -> "geçerli miktar girin", çökmez


def test_stok_cikis_yetersiz(admin, ids, app):
    r = admin.post(f"/stok/{ids['part']}/hareket", data={
        'movement_type': 'out', 'quantity': '9999'})
    assert r.status_code == 302            # yetersiz stok mesajı
    from app.models import Part
    with app.app_context():
        assert Part.query.get(ids['part']).stock_quantity == 10   # değişmedi


def test_parca_sil_sadece_admin(technician, ids):
    r = technician.post(f"/stok/{ids['part']}/sil")
    assert r.status_code == 302            # teknisyen silemez
