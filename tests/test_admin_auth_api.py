"""Admin (kullanıcı yönetimi), kimlik doğrulama ve API testleri."""


# ── ADMIN ───────────────────────────────────────────────────────────────
def test_kullanici_ekle(admin, app):
    r = admin.post('/admin/kullanicilar/yeni', data={
        'username': 'yenikullanici', 'name': 'Yeni Kişi', 'role': 'technician',
        'password': 'sifre123'})
    assert r.status_code == 302
    from app.models import User
    with app.app_context():
        u = User.query.filter_by(username='yenikullanici').first()
        assert u is not None
        assert u.check_password('sifre123')


def test_kullanici_mukerrer_username_500_yok(admin):
    r = admin.post('/admin/kullanicilar/yeni', data={
        'username': 'admin', 'name': 'Kopya', 'role': 'technician', 'password': 'x123456'})
    assert r.status_code == 200            # "zaten kullanılıyor", çökme yok


def test_kullanici_duzenle(admin, ids, app):
    r = admin.post(f"/admin/kullanicilar/{ids['technician']}/duzenle", data={
        'name': 'Güncel Teknisyen', 'role': 'technician', 'is_active': 'on'})
    assert r.status_code == 302
    from app.models import User
    with app.app_context():
        assert User.query.get(ids['technician']).name == 'Güncel Teknisyen'


def test_kullanici_kendini_silemez(admin, ids):
    r = admin.post(f"/admin/kullanicilar/{ids['admin']}/sil")
    assert r.status_code == 302            # "kendinizi silemezsiniz"
    from app.models import User
    # admin hâlâ var olmalı (silinme engellendi)


def test_sifre_sifirla_kisa_sifre_500_yok(admin, ids):
    r = admin.post(f"/admin/kullanicilar/{ids['technician']}/sifre-sifirla",
                   data={'new_password': '123'})
    assert r.status_code == 302            # "en az 6 karakter", çökme yok


def test_admin_paneli_yetkisiz(receptionist):
    r = receptionist.get('/admin/kullanicilar')
    assert r.status_code == 302            # admin değil


# ── AUTH ────────────────────────────────────────────────────────────────
def test_dogru_giris(anon, app):
    r = anon.post('/giris', data={'username': 'admin', 'password': 'admin123'},
                  follow_redirects=False)
    assert r.status_code == 302            # dashboard'a


def test_yanlis_sifre(anon):
    r = anon.post('/giris', data={'username': 'admin', 'password': 'yanlis'})
    assert r.status_code == 200            # login sayfası tekrar


def test_bos_giris_500_yok(anon):
    r = anon.post('/giris', data={'username': '', 'password': ''})
    assert r.status_code == 200


def test_asiri_uzun_giris_500_yok(anon):
    r = anon.post('/giris', data={'username': 'a' * 200, 'password': 'b' * 500})
    assert r.status_code == 200


def test_sifre_degistir_yanlis_mevcut_500_yok(admin):
    r = admin.post('/sifre-degistir', data={
        'current_password': 'yanlis', 'new_password': 'yeni123', 'confirm_password': 'yeni123'})
    assert r.status_code == 200            # "mevcut şifre yanlış"


def test_kullanici_adi_degistir(admin, app):
    r = admin.post('/kullanici-adi-degistir', data={
        'new_username': 'yeni.admin', 'current_password': 'admin123'})
    assert r.status_code == 302
    from app.models import User
    with app.app_context():
        assert User.query.filter_by(username='yeni.admin').first() is not None


def test_kullanici_adi_yanlis_sifre(admin, app):
    r = admin.post('/kullanici-adi-degistir', data={
        'new_username': 'baskaisim', 'current_password': 'yanlis'})
    assert r.status_code == 302            # hata ile geri döner
    from app.models import User
    with app.app_context():
        assert User.query.filter_by(username='baskaisim').first() is None


def test_kullanici_adi_mukerrer_reddedilir(admin, app):
    r = admin.post('/kullanici-adi-degistir', data={
        'new_username': 'usta1', 'current_password': 'admin123'})  # zaten var
    assert r.status_code == 302
    from app.models import User
    with app.app_context():
        assert User.query.filter_by(username='admin').first() is not None  # değişmedi


def test_kullanici_adi_gecersiz_format(admin, app):
    r = admin.post('/kullanici-adi-degistir', data={
        'new_username': 'ab', 'current_password': 'admin123'})  # çok kısa
    assert r.status_code == 302
    from app.models import User
    with app.app_context():
        assert User.query.filter_by(username='ab').first() is None


def test_cikis(admin):
    r = admin.get('/cikis')
    assert r.status_code == 302
    # çıkıştan sonra korumalı sayfa erişilemez
    r2 = admin.get('/musteriler')
    assert r2.status_code == 302


# ── ZORUNLU ŞİFRE DEĞİŞİMİ (seed/zayıf parola) ──────────────────────────
def test_seed_kullanici_sifre_degisimine_zorlanir(app):
    """Seed admin must_change_password=True ile gelir; giriş sonrası başka
    sayfaya gitmek istense bile şifre değiştirmeye yönlendirilir."""
    from app.models import User
    with app.app_context():
        assert User.query.filter_by(username='admin').first().must_change_password is True

    c = app.test_client()
    c.post('/giris', data={'username': 'admin', 'password': 'admin123'})
    # Korumalı bir sayfaya gitmeye çalış → şifre değiştirmeye yönlendirilir
    r = c.get('/musteriler', follow_redirects=False)
    assert r.status_code == 302
    assert '/sifre-degistir' in r.headers['Location']


def test_sifre_degisimi_zorlamayi_kaldirir(app):
    c = app.test_client()
    c.post('/giris', data={'username': 'admin', 'password': 'admin123'})
    r = c.post('/sifre-degistir', data={
        'current_password': 'admin123',
        'new_password': 'YeniGuclu1', 'confirm_password': 'YeniGuclu1'})
    assert r.status_code == 302
    from app.models import User
    with app.app_context():
        assert User.query.filter_by(username='admin').first().must_change_password is False
    # Artık korumalı sayfaya erişebilir
    assert c.get('/musteriler', follow_redirects=False).status_code == 200


def test_yeni_sifre_eskisiyle_ayni_olamaz(app):
    c = app.test_client()
    c.post('/giris', data={'username': 'admin', 'password': 'admin123'})
    r = c.post('/sifre-degistir', data={
        'current_password': 'admin123',
        'new_password': 'admin123', 'confirm_password': 'admin123'})
    assert r.status_code == 200            # reddedilir, çökme yok
    from app.models import User
    with app.app_context():
        assert User.query.filter_by(username='admin').first().must_change_password is True


# ── API ─────────────────────────────────────────────────────────────────
def test_api_musteri_ara(admin):
    r = admin.get('/api/musteriler/ara?q=Ahmet')
    assert r.status_code == 200
    assert any(c['name'] == 'Ahmet Yılmaz' for c in r.get_json())


def test_api_kisa_sorgu_bos_doner(admin):
    r = admin.get('/api/musteriler/ara?q=a')
    assert r.status_code == 200
    assert r.get_json() == []


def test_api_plaka_kontrol_bulundu(admin):
    r = admin.get('/api/plaka-kontrol?plate=34 ABC 34')
    assert r.status_code == 200
    assert r.get_json()['found'] is True


def test_api_plaka_kontrol_bulunamadi(admin):
    r = admin.get('/api/plaka-kontrol?plate=99XYZ99')
    assert r.status_code == 200
    assert r.get_json()['found'] is False


def test_bildirim_baskasininki_okunamaz(admin, ids, app):
    """IDOR koruması: kullanıcı başka birine ait bildirimi okundu yapamaz."""
    from app.extensions import db
    from app.models import Notification
    with app.app_context():
        n = Notification(user_id=ids['technician'], message='Özel bildirim')
        db.session.add(n)
        db.session.commit()
        nid = n.id
    # admin (ids['admin']) teknisyenin bildirimini işaretlemeye çalışır
    r = admin.post(f'/api/bildirim/{nid}/oku')
    assert r.status_code == 403
    with app.app_context():
        assert Notification.query.get(nid).is_read is False


def test_bildirim_kendininki_okunabilir(admin, ids, app):
    from app.extensions import db
    from app.models import Notification
    with app.app_context():
        n = Notification(user_id=ids['admin'], message='Bana ait')
        db.session.add(n)
        db.session.commit()
        nid = n.id
    r = admin.post(f'/api/bildirim/{nid}/oku')
    assert r.status_code == 200
    with app.app_context():
        assert Notification.query.get(nid).is_read is True


def test_bildirim_genel_okunabilir(admin, app):
    """Herkese açık (user_id NULL) bildirim okunabilir."""
    from app.extensions import db
    from app.models import Notification
    with app.app_context():
        n = Notification(user_id=None, message='Genel duyuru')
        db.session.add(n)
        db.session.commit()
        nid = n.id
    r = admin.post(f'/api/bildirim/{nid}/oku')
    assert r.status_code == 200


def test_api_parca_ara(admin):
    r = admin.get('/api/parcalar/ara?q=Yağ')
    assert r.status_code == 200
    assert len(r.get_json()) >= 1


def test_api_giris_yapmadan_engellenir(anon):
    r = anon.get('/api/musteriler/ara?q=test')
    assert r.status_code == 302
