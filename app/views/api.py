from flask import Blueprint, request, jsonify, session
from sqlalchemy import or_
from app.extensions import db, csrf, limiter
from app.models import Customer, Vehicle, Part, Notification
from app.utils.decorators import login_required

api_bp = Blueprint('api', __name__)


# ── GET endpoint'leri — CSRF gerektirmez ────────────────────────────────────

@api_bp.route('/api/musteriler/ara')
@login_required
@limiter.limit("30 per minute")
def customer_search():
    q = request.args.get('q', '').strip()[:100]
    if len(q) < 2:
        return jsonify([])
    customers_list = Customer.query.filter(
        Customer.deleted_at == None,
        or_(Customer.name.ilike(f'%{q}%'), Customer.phone.ilike(f'%{q}%')),
    ).limit(10).all()
    return jsonify([{'id': c.id, 'name': c.name, 'phone': c.phone} for c in customers_list])


@api_bp.route('/api/musteri/<int:id>/araclar')
@login_required
def customer_vehicles(id):
    vehicles_list = Vehicle.query.filter_by(customer_id=id, deleted_at=None).all()
    return jsonify([{
        'id': v.id, 'plate': v.plate, 'brand': v.brand, 'model': v.model,
    } for v in vehicles_list])


@api_bp.route('/api/araclar/ara')
@login_required
@limiter.limit("30 per minute")
def vehicle_search():
    q = request.args.get('q', '').strip()[:100]
    if len(q) < 2:
        return jsonify([])
    vehicles_list = Vehicle.query.filter(
        Vehicle.deleted_at == None,
        or_(Vehicle.plate.ilike(f'%{q}%'), Vehicle.brand.ilike(f'%{q}%')),
    ).limit(10).all()
    return jsonify([{
        'id': v.id, 'plate': v.plate, 'brand': v.brand, 'model': v.model,
        'customer_name': v.customer.name,
    } for v in vehicles_list])


@api_bp.route('/api/parcalar/ara')
@login_required
@limiter.limit("30 per minute")
def part_search():
    q = request.args.get('q', '').strip()[:100]
    if len(q) < 2:
        return jsonify([])
    parts = Part.query.filter(
        Part.deleted_at == None,
        or_(
            Part.name.ilike(f'%{q}%'),
            Part.barcode.ilike(f'%{q}%'),
            Part.oem_code.ilike(f'%{q}%'),
        ),
    ).limit(15).all()
    return jsonify([{
        'id': p.id, 'name': p.name, 'stock': p.stock_quantity,
        'price': p.sale_price, 'barcode': p.barcode or '',
    } for p in parts])


@api_bp.route('/api/plaka-kontrol')
@login_required
@limiter.limit("20 per minute")
def check_plate():
    plate = request.args.get('plate', '').strip().upper().replace(' ', '')[:10]
    if not plate:
        return jsonify({'found': False})
    v = Vehicle.query.filter_by(plate=plate, deleted_at=None).first()
    if v:
        return jsonify({
            'found': True,
            'vehicle_id': v.id, 'plate': v.plate,
            'brand': v.brand,   'model': v.model,
            'year': v.year,     'fuel_type': v.fuel_type or '',
            'mileage': v.mileage or '',
            'customer_id': v.customer_id,
            'customer_name': v.customer.name,
            'customer_phone': v.customer.phone,
        })
    return jsonify({'found': False, 'plate': plate})


# ── POST endpoint'leri — CSRF token X-CSRFToken header ile gönderilir ───────

@api_bp.route('/api/bildirim/<int:id>/oku', methods=['POST'])
@login_required
def mark_notification_read(id):
    n = Notification.query.get_or_404(id)
    # Sahiplik kontrolü (IDOR koruması): kullanıcı yalnızca kendi bildirimini
    # veya herkese açık (user_id NULL) bildirimi okundu işaretleyebilir.
    if n.user_id is not None and n.user_id != session['user_id']:
        return jsonify({'hata': 'Yetkiniz yok.'}), 403
    n.is_read = True
    db.session.commit()
    return jsonify({'ok': True})


@api_bp.route('/api/tum-bildirimleri-oku', methods=['POST'])
@login_required
def mark_all_read():
    Notification.query.filter(
        or_(
            Notification.user_id == session['user_id'],
            Notification.user_id == None,
        ),
        Notification.is_read == False,
    ).update({'is_read': True})
    db.session.commit()
    return jsonify({'ok': True})


# session import (mark_all_read için)
from flask import session  # noqa: E402
