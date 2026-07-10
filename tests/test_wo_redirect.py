"""İş emri oluşturma SONRASI detay sayfasının render edilmesini test eder."""


def test_is_emri_olustur_ve_detay_render(receptionist, app):
    r = receptionist.post('/is-emirleri/yeni',
                          data={'plate': '34ABC34', 'complaint': 'test arıza'},
                          follow_redirects=True)
    assert r.status_code == 200, r.get_data(as_text=True)[:2000]


def test_is_emri_form_get_render(receptionist):
    r = receptionist.get('/is-emirleri/yeni')
    assert r.status_code == 200


def test_is_emri_yeni_arac_olustur_ve_detay(receptionist, app):
    r = receptionist.post('/is-emirleri/yeni', data={
        'plate': '06 NEW 99', 'brand': 'BMW', 'model': '320',
        'customer_name': 'Yeni', 'customer_phone': '5550009988',
        'complaint': 'fren'}, follow_redirects=True)
    assert r.status_code == 200, r.get_data(as_text=True)[:2000]
