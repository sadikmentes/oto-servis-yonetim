"""
Smoke testleri — tüm GET sayfaları her rol için hatasız (500 yok) açılmalı.
Şablon hatalarını, eksik değişkenleri ve view çökmelerini erkenden yakalar.
"""
import pytest

# (yol, izinli roller)  — izinsiz rol yönlendirilir (302), izinli görür (200)
PAGES = [
    ('/panel',                 ['admin', 'receptionist', 'technician']),
    ('/musteriler',            ['admin', 'receptionist', 'technician']),
    ('/musteriler/yeni',       ['admin', 'receptionist']),
    ('/araclar',               ['admin', 'receptionist', 'technician']),
    ('/araclar/yeni',          ['admin', 'receptionist']),
    ('/is-emirleri',           ['admin', 'receptionist', 'technician']),
    ('/is-emirleri/yeni',      ['admin', 'receptionist', 'technician']),
    ('/biten-isler',           ['admin', 'receptionist', 'technician']),
    ('/randevular',            ['admin', 'receptionist', 'technician']),
    ('/randevular/yeni',       ['admin', 'receptionist']),
    ('/stok',                  ['admin', 'receptionist', 'technician']),
    ('/stok/yeni',             ['admin', 'technician']),
    ('/finans',                ['admin', 'receptionist']),
    ('/hatirlatmalar',         ['admin', 'receptionist', 'technician']),
    ('/raporlar',              ['admin']),
    ('/admin/kullanicilar',    ['admin']),
    ('/admin/kullanicilar/yeni', ['admin']),
    ('/sifre-degistir',        ['admin', 'receptionist', 'technician']),
]


@pytest.mark.parametrize('path,allowed', PAGES)
def test_sayfa_acilir_yetkili(app, path, allowed):
    """İzinli her rol için sayfa 200 dönmeli (asla 500)."""
    from conftest import _login_client
    for role in allowed:
        c = _login_client(app, role)
        r = c.get(path)
        assert r.status_code == 200, f'{path} ({role}) -> {r.status_code}'


@pytest.mark.parametrize('path,allowed', PAGES)
def test_sayfa_yetkisiz_500_yok(app, path, allowed):
    """İzinsiz roller 500 almamalı (302 yönlendirme veya 200/403)."""
    from conftest import _login_client
    all_roles = {'admin', 'receptionist', 'technician'}
    for role in all_roles - set(allowed):
        c = _login_client(app, role)
        r = c.get(path)
        assert r.status_code != 500, f'{path} ({role}) -> 500!'


def test_giris_yapmadan_korumali_sayfa_redirect(anon):
    r = anon.get('/musteriler')
    assert r.status_code == 302
    assert '/giris' in r.headers.get('Location', '')


def test_detay_sayfalari_acilir(admin, ids):
    assert admin.get(f"/musteriler/{ids['customer']}").status_code == 200
    assert admin.get(f"/araclar/{ids['vehicle']}").status_code == 200
    assert admin.get(f"/araclar/{ids['vehicle']}/duzenle").status_code == 200
    assert admin.get(f"/stok/{ids['part']}/duzenle").status_code == 200


def test_olmayan_kayit_404(admin):
    assert admin.get('/musteriler/999999').status_code == 404
    assert admin.get('/araclar/999999').status_code == 404
    assert admin.get('/is-emirleri/999999').status_code == 404
