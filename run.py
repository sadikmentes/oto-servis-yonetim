"""
run.py  —  Uygulama giriş noktası.
.env dosyasını yükler, Flask uygulamasını oluşturur.

Geliştirme: FLASK_ENV=development python run.py
Production:  gunicorn "run:app" -w 3 -b 127.0.0.1:5000
"""
import os
from dotenv import load_dotenv

# .env dosyasını yükle (varsa; production'da env var'lar doğrudan set edilir)
load_dotenv()

from app import create_app  # noqa: E402 — dotenv önce yüklenmeli

env = os.environ.get('FLASK_ENV', 'production')
app = create_app(env)

if __name__ == '__main__':
    debug = (env == 'development')
    app.run(debug=debug, host='127.0.0.1', port=5000)
