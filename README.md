# Menteş Otomotiv — Servis Yönetim Sistemi

Oto servis için müşteri, araç, iş emri, stok, fatura ve randevu yönetimi sağlayan, işletme sahibinin aylık mali raporlarını görebildiği müşterilerine bakım hatırlatması ve randevu oluşturma özellikleri olan
Flask tabanlı web uygulaması. Ayrıca araçlara özel **QR kodlu servis geçmişi görüntüleyebilme özelliği  ya da müşterilerin **plaka + telefon** ile geçmişlerini sorgulayabildiği
bir tanıtım sitesi içerir.

<img width="1904" height="908" alt="Ekran görüntüsü 2026-07-11 004223" src="https://github.com/user-attachments/assets/760d95c7-3f73-48e8-be57-72ddc6d1bd12" />
<img width="1905" height="843" alt="image" src="https://github.com/user-attachments/assets/f4252b56-c2c9-438d-9bbe-c6bc256dd5a2" />
<img width="1915" height="909" alt="Ekran görüntüsü 2026-07-11 003746" src="https://github.com/user-attachments/assets/34365f68-9205-4597-a2a7-8c89c8ee0a27" />
<img width="1916" height="909" alt="Ekran görüntüsü 2026-07-11 004950" src="https://github.com/user-attachments/assets/9c2256b4-8ebc-4991-b74b-4b8e33ae84fe" />

<img width="1669" height="849" alt="Ekran görüntüsü 2026-07-11 003816" src="https://github.com/user-attachments/assets/a6d6f722-7855-4b28-86de-fd9c5d62ad49" />
<img width="1904" height="903" alt="Ekran görüntüsü 2026-07-11 003839" src="https://github.com/user-attachments/assets/8fd3c205-6a81-470f-ba6a-db728034ba9d" />



## Teknolojiler
- Python / Flask, SQLAlchemy (SQLite)
- Bootstrap 5, Jinja2
- Flask-WTF (CSRF), Flask-Limiter

## Kurulum
```bash
python -m venv venv
venv/Scripts/activate        # Windows
pip install -r requirements.txt
cp .env.example .env         # .env içindeki SECRET_KEY vb. doldurun
python run.py
```
Uygulama varsayılan olarak `http://127.0.0.1:5000` adresinde çalışır.

## Ortam Değişkenleri
`.env.example` dosyasını `.env` olarak kopyalayıp doldurun. En az `SECRET_KEY`
tanımlanmalıdır (production'da zorunlu).

## Testler
```bash
python -m pytest -q
```

## Notlar
- Gerçek veritabanı (`instance/*.db`), yüklenen dosyalar (`static/uploads/`),
  `.env` ve kişisel deploy scriptleri git dışıdır (bkz. `.gitignore`).
- Bu depo yalnızca uygulama kaynak kodunu içerir; müşteri verisi içermez.
