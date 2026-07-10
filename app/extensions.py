"""
extensions.py  —  Flask uzantıları tek yerden başlatılır.
create_app() içinde .init_app(app) ile uygulamaya bağlanır.
"""
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

db      = SQLAlchemy()
csrf    = CSRFProtect()
limiter = Limiter(
    key_func       = get_remote_address,
    default_limits = ["500 per day", "100 per hour"],
    storage_uri    = "memory://",
)
