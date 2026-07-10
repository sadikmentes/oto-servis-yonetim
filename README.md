# Menteş Otomotiv — Servis Yönetim Sistemi

Oto servis için müşteri, araç, iş emri, stok, fatura ve randevu yönetimi sağlayan
Flask tabanlı web uygulaması. Ayrıca araçlara özel **QR kodlu, herkese açık servis
geçmişi** sayfası ve müşterilerin **plaka + telefon** ile geçmişlerini sorgulayabildiği
bir tanıtım sitesi içerir.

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
