"""Finans / fatura / ödeme akışları."""


def _create_wo(client, app):
    client.post('/is-emirleri/yeni', data={'plate': '34ABC34'})
    from app.models import WorkOrder
    with app.app_context():
        return WorkOrder.query.first().id


def test_fatura_olustur(admin, app):
    wid = _create_wo(admin, app)
    r = admin.post(f'/finans/fatura-olustur/{wid}', data={
        'labor_total': '500', 'parts_total': '250', 'tax_rate': '20', 'discount': '50'})
    assert r.status_code == 302
    from app.models import Invoice
    with app.app_context():
        inv = Invoice.query.first()
        assert inv is not None
        # 750 + %20 - 50 = 850
        assert abs(inv.total_amount - 850) < 0.01


def test_fatura_gecersiz_tutarlar_500_yok(admin, app):
    wid = _create_wo(admin, app)
    r = admin.post(f'/finans/fatura-olustur/{wid}', data={
        'labor_total': 'abc', 'parts_total': '', 'tax_rate': 'xx', 'discount': 'yy'})
    assert r.status_code == 302            # geçersizler 0/varsayılan, çökmez


def test_fatura_virgullu_tutar(admin, app):
    wid = _create_wo(admin, app)
    r = admin.post(f'/finans/fatura-olustur/{wid}', data={
        'labor_total': '500,50', 'parts_total': '0', 'tax_rate': '0', 'discount': '0'})
    assert r.status_code == 302
    from app.models import Invoice
    with app.app_context():
        assert abs(Invoice.query.first().labor_total - 500.50) < 0.01


def test_ayni_is_emrine_ikinci_fatura_engellenir(admin, app):
    wid = _create_wo(admin, app)
    admin.post(f'/finans/fatura-olustur/{wid}',
               data={'labor_total': '100', 'parts_total': '0'})
    r = admin.post(f'/finans/fatura-olustur/{wid}',
                   data={'labor_total': '100', 'parts_total': '0'})
    assert r.status_code == 302            # mevcut faturaya yönlendirir
    from app.models import Invoice
    with app.app_context():
        assert Invoice.query.count() == 1


def test_odeme_ekle(admin, app):
    wid = _create_wo(admin, app)
    admin.post(f'/finans/fatura-olustur/{wid}',
               data={'labor_total': '1000', 'parts_total': '0', 'tax_rate': '0'})
    from app.models import Invoice
    with app.app_context():
        iid = Invoice.query.first().id
    r = admin.post(f'/finans/fatura/{iid}/odeme', data={'amount': '1000', 'method': 'cash'})
    assert r.status_code == 302
    with app.app_context():
        inv = Invoice.query.get(iid)
        assert inv.status == 'paid'
        assert abs(inv.paid_amount - 1000) < 0.01


def test_odeme_gecersiz_tutar_500_yok(admin, app):
    wid = _create_wo(admin, app)
    admin.post(f'/finans/fatura-olustur/{wid}',
               data={'labor_total': '1000', 'parts_total': '0', 'tax_rate': '0'})
    from app.models import Invoice
    with app.app_context():
        iid = Invoice.query.first().id
    r = admin.post(f'/finans/fatura/{iid}/odeme', data={'amount': 'bedava'})
    assert r.status_code == 302            # 0 sayılır -> "geçerli tutar girin", çökmez


def test_finans_yetkisiz_teknisyen(technician):
    r = technician.get('/finans')
    assert r.status_code == 302            # erişim yok
