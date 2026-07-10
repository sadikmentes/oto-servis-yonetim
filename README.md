# Menteş Otomotiv — Servis Yönetim Sistemi

Oto servis için müşteri, araç, iş emri, stok, fatura ve randevu yönetimi sağlayan
Flask tabanlı web uygulaması. Ayrıca araçlara özel **QR kodlu, herkese açık servis
geçmişi** sayfası ve müşterilerin **plaka + telefon** ile geçmişlerini sorgulayabildiği
bir tanıtım sitesi içerir.

<img width="1904" height="908" alt="Ekran görüntüsü 2026-07-11 004223" src="https://github.com/user-attachments/assets/760d95c7-3f73-48e8-be57-72ddc6d1bd12" />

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
