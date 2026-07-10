"""
qr_service.py  —  QR kod PNG üretici.
"""
import io
from flask import current_app, Response
import qrcode
import qrcode.constants


def generate_qr_png(token: str) -> Response:
    """
    Araç QR token'ı için PNG Response döner.
    """
    base_url = current_app.config.get('BASE_URL', 'https://mentesotomotiv.com')
    url = f'{base_url}/arac/{token}'

    qr = qrcode.QRCode(
        version         = 1,
        error_correction = qrcode.constants.ERROR_CORRECT_M,
        box_size        = 8,
        border          = 2,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color='#1e3a5f', back_color='white')

    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)
    return Response(
        buf.read(),
        mimetype = 'image/png',
        headers  = {'Cache-Control': 'public, max-age=86400'},
    )
