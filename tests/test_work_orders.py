"""İş emri akışları — en kritik modül. internal error / 500 senaryoları."""
from conftest import future_dt


def test_is_emri_mevcut_aracla(receptionist, ids, app):
    r = receptionist.post('/is-emirleri/yeni', data={
        'plate': '34ABC34', 'complaint': 'Motor sesi'})
    assert r.status_code == 302
    from app.models import WorkOrder
    with app.app_context():
        assert WorkOrder.query.count() == 1


def test_is_emri_yeni_arac_yeni_musteri(receptionist, app):
    r = receptionist.post('/is-emirleri/yeni', data={
        'plate': '06 YEN 17', 'brand': 'BMW', 'model': '320',
        'customer_name': 'Yeni Müşteri', 'customer_phone': '5550001122',
        'complaint': 'Fren'})
    assert r.status_code == 302
    from app.models import Vehicle, Customer
    with app.app_context():
        assert Vehicle.query.filter_by(plate='06YEN17').count() == 1
        assert Customer.query.filter_by(phone='5550001122').count() == 1


def test_is_emri_bos_plaka_500_yok(receptionist):
    r = receptionist.post('/is-emirleri/yeni', data={'plate': ''})
    assert r.status_code == 200


def test_is_emri_eksik_plaka_reddedilir(receptionist, app):
    """Eksik/hatalı plaka kabul edilmemeli."""
    r = receptionist.post('/is-emirleri/yeni', data={
        'plate': '34AB', 'customer_name': 'Test Kişi', 'customer_phone': '5551112299'})
    assert r.status_code == 200            # forma hata ile döner
    from app.models import Vehicle
    with app.app_context():
        assert Vehicle.query.filter_by(plate='34AB').count() == 0


def test_is_emri_isimde_rakam_reddedilir(receptionist, app):
    """Ad Soyad alanına rakam girilememeli."""
    r = receptionist.post('/is-emirleri/yeni', data={
        'plate': '34 XYZ 12', 'customer_name': 'Ahmet123', 'customer_phone': '5551112288'})
    assert r.status_code == 200
    from app.models import Customer
    with app.app_context():
        assert Customer.query.filter_by(phone='5551112288').count() == 0


def test_is_emri_telefonda_harf_reddedilir(receptionist, app):
    """Telefona harf girilememeli."""
    r = receptionist.post('/is-emirleri/yeni', data={
        'plate': '34 XYZ 13', 'customer_name': 'Ahmet Kaya', 'customer_phone': '555ABC1122'})
    assert r.status_code == 200
    from app.models import Vehicle
    with app.app_context():
        assert Vehicle.query.filter_by(plate='34XYZ13').count() == 0


def test_is_emri_yeni_arac_eksik_musteri_500_yok(receptionist):
    # araç yok + müşteri bilgisi yok -> hata mesajı, çökme yok
    r = receptionist.post('/is-emirleri/yeni', data={
        'plate': '99 NEW 99', 'customer_name': '', 'customer_phone': ''})
    assert r.status_code == 200


def test_is_emri_gecersiz_sayilar_500_yok(receptionist):
    r = receptionist.post('/is-emirleri/yeni', data={
        'plate': '34ABC34', 'mileage_in': 'çok', 'year': 'eski',
        'technician_id': 'abc', 'estimated_delivery': 'bozuk-tarih'})
    assert r.status_code == 302            # geçersizler None olur, çökmez


def test_is_emri_gecersiz_mevcut_musteri_id_500_yok(receptionist, app):
    # var olmayan existing_customer_id ile yeni araç -> eskiden customer.id çökerdi
    r = receptionist.post('/is-emirleri/yeni', data={
        'plate': '07 GHO 11', 'existing_customer_id': '999999',
        'customer_name': 'Yedek Ad', 'customer_phone': '5557776655'})
    assert r.status_code == 302            # yeni müşteriye düşer, çökmez


def test_is_emri_duzenle_formu_dolu_gelir(receptionist, app):
    """Düzenle ekranı boş değil — mevcut veriler forma gelir + geri linki detaya."""
    receptionist.post('/is-emirleri/yeni', data={
        'plate': '34ABC34', 'complaint': 'Fren sesi var', 'mileage_in': '85000'})
    from app.models import WorkOrder
    with app.app_context():
        wid = WorkOrder.query.first().id
    r = receptionist.get(f'/is-emirleri/{wid}/duzenle')
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert 'Fren sesi var' in html          # şikayet ön-dolu
    assert '85000' in html                   # km ön-dolu
    assert f'/is-emirleri/{wid}' in html     # geri/iptal linki detaya


def test_is_emri_duzenle_kaydeder(receptionist, app):
    receptionist.post('/is-emirleri/yeni', data={
        'plate': '34ABC34', 'complaint': 'Eski şikayet'})
    from app.models import WorkOrder
    with app.app_context():
        wid = WorkOrder.query.first().id
    r = receptionist.post(f'/is-emirleri/{wid}/duzenle', data={
        'plate': '34ABC34', 'brand': 'Ford', 'model': 'Kuga',
        'complaint': 'Yeni şikayet', 'notes': 'Eklenen not', 'mileage_in': '90000'})
    assert r.status_code == 302
    with app.app_context():
        wo = WorkOrder.query.get(wid)
        assert wo.complaint == 'Yeni şikayet'
        assert wo.notes == 'Eklenen not'
        assert wo.mileage_in == 90000
        assert wo.vehicle.model == 'Kuga'    # araç bilgisi de güncellendi


def test_is_emri_duzenle_musteri_plaka_degisir(receptionist, app):
    """Düzenlemeden müşteri ad/telefon ve plaka değiştirilebilir."""
    receptionist.post('/is-emirleri/yeni', data={
        'plate': '34ABC34', 'complaint': 'x'})
    from app.models import WorkOrder
    with app.app_context():
        wid = WorkOrder.query.first().id
    r = receptionist.post(f'/is-emirleri/{wid}/duzenle', data={
        'plate': '34 XYZ 99', 'brand': 'Ford', 'model': 'Focus',
        'customer_name': 'Güncel İsim', 'customer_phone': '5559998811',
        'complaint': 'x'})
    assert r.status_code == 302
    with app.app_context():
        wo = WorkOrder.query.get(wid)
        assert wo.vehicle.plate == '34XYZ99'
        assert wo.customer.name == 'Güncel İsim'
        assert wo.customer.phone == '5559998811'


def test_is_emri_duzenle_gecersiz_plaka_reddedilir(receptionist, app):
    receptionist.post('/is-emirleri/yeni', data={'plate': '34ABC34'})
    from app.models import WorkOrder
    with app.app_context():
        wid = WorkOrder.query.first().id
    r = receptionist.post(f'/is-emirleri/{wid}/duzenle', data={
        'plate': '34AB', 'brand': 'Ford', 'model': 'Focus',
        'customer_name': 'Ad Soyad', 'customer_phone': '5551112233', 'complaint': 'x'})
    assert r.status_code == 200            # hata ile döner, çökmez
    with app.app_context():
        assert WorkOrder.query.get(wid).vehicle.plate == '34ABC34'   # değişmedi


def test_usta_atama_sikayeti_silmez(receptionist, ids, app):
    """Detaydaki Usta kartı sadece technician_id gönderir; şikayet/not silinmemeli."""
    receptionist.post('/is-emirleri/yeni', data={
        'plate': '34ABC34', 'complaint': 'Korunmalı şikayet', 'notes': 'Korunmalı not'})
    from app.models import WorkOrder
    with app.app_context():
        wid = WorkOrder.query.first().id
    # Usta kartının gönderdiği gibi: yalnızca technician_id + gizli alanlar
    r = receptionist.post(f'/is-emirleri/{wid}/duzenle', data={
        'technician_id': str(ids['technician']), 'mileage_in': '', 'estimated_delivery': ''})
    assert r.status_code == 302
    with app.app_context():
        wo = WorkOrder.query.get(wid)
        assert wo.technician_id == ids['technician']
        assert wo.complaint == 'Korunmalı şikayet'   # SİLİNMEDİ
        assert wo.notes == 'Korunmalı not'           # SİLİNMEDİ


def test_is_emri_durum_degistir(receptionist, ids, app):
    receptionist.post('/is-emirleri/yeni', data={'plate': '34ABC34'})
    from app.models import WorkOrder
    with app.app_context():
        wid = WorkOrder.query.first().id
    r = receptionist.post(f'/is-emirleri/{wid}/durum', data={'status': 'completed'})
    assert r.status_code in (302, 200)
    with app.app_context():
        assert WorkOrder.query.get(wid).status == 'completed'


def test_panel_bekleyen_satir_detaya_baglanir(receptionist, app):
    """Panel'deki bekleyen iş emri satırı, listeye değil iş emri detayına gider."""
    receptionist.post('/is-emirleri/yeni', data={'plate': '34ABC34'})
    from app.models import WorkOrder
    with app.app_context():
        wid = WorkOrder.query.first().id
    html = receptionist.get('/panel').get_data(as_text=True)
    assert f"/is-emirleri/{wid}'" in html      # satır onclick → detay


def test_is_emri_detay_acilir_collapse_var(receptionist, app):
    """Detay sayfası render olur; fotoğraf ve zaman çizelgesi açılır-kapanır."""
    receptionist.post('/is-emirleri/yeni', data={'plate': '34ABC34'})
    from app.models import WorkOrder
    with app.app_context():
        wid = WorkOrder.query.first().id
    r = receptionist.get(f'/is-emirleri/{wid}')
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert 'id="photosCollapse"' in html
    assert 'id="timelineCollapse"' in html


def test_is_emri_parca_bekliyor_durumu(receptionist, app):
    """'Parça Bekliyor' durumu ayarlanabilir ve aktif listede görünür."""
    receptionist.post('/is-emirleri/yeni', data={'plate': '34ABC34'})
    from app.models import WorkOrder
    with app.app_context():
        wid = WorkOrder.query.first().id
    r = receptionist.post(f'/is-emirleri/{wid}/durum', data={'status': 'parts_waiting'})
    assert r.status_code == 302
    with app.app_context():
        wo = WorkOrder.query.get(wid)
        assert wo.status == 'parts_waiting'
        assert wo.actual_delivery is None        # tamamlanmadı
    # Aktif (bekleyen) listede görünmeli, biten işlerde görünmemeli
    aktif = receptionist.get('/is-emirleri').get_data(as_text=True)
    assert '34ABC34' in aktif
    biten = receptionist.get('/biten-isler').get_data(as_text=True)
    assert '34ABC34' not in biten


def test_ciro_parca_haric_parca_maliyeti_ayri(receptionist, ids, app):
    """Ciro yalnızca işçilik; parça alış maliyeti ayrı hesaplanır."""
    from app.services.stock_service import calc_revenue, calc_parts_cost
    from app.models import WorkOrder
    receptionist.post('/is-emirleri/yeni', data={'plate': '34ABC34'})
    with app.app_context():
        wid = WorkOrder.query.first().id
    # İşçilik 500 TL + işleme elle girilen parça ücreti 100 TL
    receptionist.post(f'/is-emirleri/{wid}/operasyon-ekle', data={
        'description': 'Yağ değişimi', 'labor_cost': '500', 'parts_cost': '100'})
    # Stok parça: 2 adet (seed parça alış=80, satış=150)
    receptionist.post(f'/is-emirleri/{wid}/parca-ekle', data={
        'part_id': str(ids['part']), 'quantity': '2'})
    # Tamamla (ciro/maliyet sadece tamamlananları sayar)
    receptionist.post(f'/is-emirleri/{wid}/durum', data={'status': 'completed'})
    with app.app_context():
        # Ciro = SADECE işçilik (ne stok parça ne de işlem parça ücreti)
        assert calc_revenue() == 500.0
        # Parça maliyeti = stok alış (2×80=160) + işlem parça ücreti (100) = 260
        assert calc_parts_cost() == 260.0


def test_islem_ucret_6_basamak_sinirli(receptionist, app):
    """İşçilik/parça ücreti 6 basamaklı tutarla (999999,99) sınırlanır."""
    receptionist.post('/is-emirleri/yeni', data={'plate': '34ABC34'})
    from app.models import WorkOrder, WorkOrderOperation
    with app.app_context():
        wid = WorkOrder.query.first().id
    receptionist.post(f'/is-emirleri/{wid}/operasyon-ekle', data={
        'description': 'Test işlem', 'labor_cost': '12345678', 'parts_cost': '99999999'})
    with app.app_context():
        op = WorkOrderOperation.query.filter_by(work_order_id=wid).first()
        assert op.labor_cost <= 999999.99
        assert op.parts_cost <= 999999.99


def test_islem_ucret_harf_sifir_olur(receptionist, app):
    """Ücret alanına harf gelirse 0 olur, çökmez."""
    receptionist.post('/is-emirleri/yeni', data={'plate': '34ABC34'})
    from app.models import WorkOrder, WorkOrderOperation
    with app.app_context():
        wid = WorkOrder.query.first().id
    r = receptionist.post(f'/is-emirleri/{wid}/operasyon-ekle', data={
        'description': 'Test', 'labor_cost': 'abc', 'parts_cost': 'xyz'})
    assert r.status_code == 302
    with app.app_context():
        op = WorkOrderOperation.query.filter_by(work_order_id=wid).first()
        assert op.labor_cost == 0
        assert op.parts_cost == 0


def test_panel_ciro_ve_parca_gizli(receptionist, app):
    """Ana sayfada (panel) ciro ve parça maliyeti görünmemeli."""
    html = receptionist.get('/panel').get_data(as_text=True)
    assert 'Bu Ay Ciro' not in html
    assert 'Parça Maliyeti' not in html


def test_is_emri_operasyon_ekle(receptionist, app):
    receptionist.post('/is-emirleri/yeni', data={'plate': '34ABC34'})
    from app.models import WorkOrder
    with app.app_context():
        wid = WorkOrder.query.first().id
    r = receptionist.post(f'/is-emirleri/{wid}/operasyon-ekle', data={
        'description': 'Yağ değişimi', 'labor_cost': 'abc', 'parts_cost': '250'})
    assert r.status_code == 302            # geçersiz labor 0 olur, çökmez


def test_is_emri_parca_ekle(receptionist, ids, app):
    receptionist.post('/is-emirleri/yeni', data={'plate': '34ABC34'})
    from app.models import WorkOrder, Part
    with app.app_context():
        wid = WorkOrder.query.first().id
    r = receptionist.post(f'/is-emirleri/{wid}/parca-ekle', data={
        'part_id': str(ids['part']), 'quantity': '2'})
    assert r.status_code == 302
    with app.app_context():
        assert Part.query.get(ids['part']).stock_quantity == 8   # 10 - 2


def test_is_emri_parca_gecersiz_miktar_500_yok(receptionist, ids, app):
    receptionist.post('/is-emirleri/yeni', data={'plate': '34ABC34'})
    from app.models import WorkOrder
    with app.app_context():
        wid = WorkOrder.query.first().id
    r = receptionist.post(f'/is-emirleri/{wid}/parca-ekle', data={
        'part_id': str(ids['part']), 'quantity': 'çok'})
    assert r.status_code == 302            # miktar 1'e düşer, çökmez


def test_is_emri_parca_yetersiz_stok(receptionist, ids, app):
    receptionist.post('/is-emirleri/yeni', data={'plate': '34ABC34'})
    from app.models import WorkOrder
    with app.app_context():
        wid = WorkOrder.query.first().id
    r = receptionist.post(f'/is-emirleri/{wid}/parca-ekle', data={
        'part_id': str(ids['part']), 'quantity': '9999'})
    assert r.status_code == 302            # yetersiz stok mesajı, çökme yok


def test_mevcut_aracla_birden_fazla_is_emri_500_yok(receptionist, ids, app):
    """Aynı (silinmemiş) araçla tekrar tekrar iş emri açılabilmeli — yeni araç
    EKLENMEMELİ, sadece mevcut araca bağlı yeni iş emri oluşmalı."""
    from app.models import Vehicle, WorkOrder
    for i in range(3):
        r = receptionist.post('/is-emirleri/yeni',
                              data={'plate': '34ABC34', 'complaint': f'{i}. ziyaret'},
                              follow_redirects=True)
        assert r.status_code == 200            # asla 500
    with app.app_context():
        # Tek araç kalmalı (mükerrer eklenmemeli), 3 iş emri olmalı
        assert Vehicle.query.filter_by(plate='34ABC34').count() == 1
        assert WorkOrder.query.count() == 3


def test_is_emri_silinmis_plakayla_500_yok(receptionist, ids, app):
    """Soft-delete edilmiş araç plakasıyla iş emri açınca UNIQUE çakışması
    olmamalı; araç geri canlandırılmalı (canlıdaki 500 hatasının senaryosu)."""
    from datetime import datetime
    from app.models import Vehicle, WorkOrder
    with app.app_context():
        v = Vehicle.query.get(ids['vehicle'])
        v.deleted_at = datetime.utcnow()      # aracı sil
        from app.extensions import db
        db.session.commit()
    r = receptionist.post('/is-emirleri/yeni',
                          data={'plate': '34ABC34', 'complaint': 'tekrar gelen araç'},
                          follow_redirects=True)
    assert r.status_code == 200               # 500 DEĞİL
    with app.app_context():
        v = Vehicle.query.filter_by(plate='34ABC34').first()
        assert v.deleted_at is None           # geri canlandırıldı
        assert WorkOrder.query.count() == 1


def test_arac_el_degistirince_sahip_guncellenir(receptionist, ids, app):
    """Kayıtlı araca farklı müşteri girilirse aracın sahibi güncellenmeli
    (araç satıldı, yeni sahip aynı araçla servise geldi)."""
    from app.models import Vehicle, WorkOrder, Customer
    with app.app_context():
        eski_sahip_id = Vehicle.query.get(ids['vehicle']).customer_id
    # Aynı plaka, YENİ müşteri (existing_customer_id boş)
    r = receptionist.post('/is-emirleri/yeni', data={
        'plate': '34ABC34',
        'customer_name': 'Yeni Sahip', 'customer_phone': '5559990000',
        'complaint': 'el değiştirdi'}, follow_redirects=True)
    assert r.status_code == 200
    with app.app_context():
        v = Vehicle.query.filter_by(plate='34ABC34').first()
        yeni = Customer.query.filter_by(phone='5559990000').first()
        assert yeni is not None
        assert v.customer_id == yeni.id            # sahip güncellendi
        assert v.customer_id != eski_sahip_id
        assert WorkOrder.query.first().customer_id == yeni.id


def test_kayitli_arac_musteri_girilmezse_eski_sahip_korunur(receptionist, ids, app):
    """Müşteri bilgisi girilmezse mevcut sahip korunur, hata olmaz."""
    from app.models import Vehicle, WorkOrder
    with app.app_context():
        eski = Vehicle.query.get(ids['vehicle']).customer_id
    r = receptionist.post('/is-emirleri/yeni',
                          data={'plate': '34ABC34', 'complaint': 'normal ziyaret'},
                          follow_redirects=True)
    assert r.status_code == 200
    with app.app_context():
        assert Vehicle.query.filter_by(plate='34ABC34').first().customer_id == eski
        assert WorkOrder.query.first().customer_id == eski


def test_teknisyen_kendine_ait_olmayan_is_emri_goremez(technician, receptionist, app):
    receptionist.post('/is-emirleri/yeni', data={'plate': '34ABC34'})
    from app.models import WorkOrder
    with app.app_context():
        wid = WorkOrder.query.first().id
    r = technician.get(f'/is-emirleri/{wid}')
    assert r.status_code == 302            # erişim engellenir
