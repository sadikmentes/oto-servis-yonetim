from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from sqlalchemy import or_
from app.extensions import db
from app.models import Part, PartPhoto, StockMovement
from app.utils.decorators import login_required, role_required
from app.utils.audit import log_action
from app.utils.uploads import save_upload, delete_upload
from app.services.stock_service import check_stock_alerts
from app.utils.forms import to_int, to_float

stock_bp = Blueprint('stock', __name__)


@stock_bp.route('/stok')
@login_required
@role_required('admin', 'receptionist', 'technician')
def list():
    q               = request.args.get('q',        '').strip()
    show_critical   = request.args.get('critical', '')
    category_filter = request.args.get('category', '')
    query = Part.query.filter(Part.deleted_at == None)
    if q:
        query = query.filter(or_(
            Part.name.ilike(f'%{q}%'),
            Part.barcode.ilike(f'%{q}%'),
            Part.oem_code.ilike(f'%{q}%'),
            Part.brand.ilike(f'%{q}%'),
            Part.compatible_vehicles.ilike(f'%{q}%'),
        ))
    if show_critical:
        query = query.filter(Part.stock_quantity <= Part.critical_stock_level)
    if category_filter:
        query = query.filter(Part.category == category_filter)
    parts         = query.order_by(Part.category, Part.name).all()
    critical_count = Part.query.filter(
        Part.deleted_at == None,
        Part.stock_quantity <= Part.critical_stock_level,
    ).count()
    total_value = sum(
        p.stock_quantity * p.purchase_price
        for p in Part.query.filter(Part.deleted_at == None).all()
    )
    return render_template('stock/index.html', parts=parts, q=q,
                           critical_count=critical_count, show_critical=show_critical,
                           category_filter=category_filter, total_value=total_value)


@stock_bp.route('/stok/yeni', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'technician')
def new():
    if request.method == 'POST':
        is_tech = session.get('user_role') == 'technician'
        p = Part(
            name                = request.form.get('name',     '').strip(),
            category            = request.form.get('category', 'Diğer'),
            barcode             = request.form.get('barcode',  '').strip() or None,
            oem_code            = request.form.get('oem_code', '').strip() or None,
            brand               = request.form.get('brand',    '').strip() or None,
            supplier            = request.form.get('supplier', '').strip() or None,
            unit                = request.form.get('unit', 'Adet'),
            purchase_price      = 0 if is_tech else to_float(request.form.get('purchase_price'), 0),
            sale_price          = 0 if is_tech else to_float(request.form.get('sale_price'),     0),
            stock_quantity      = to_int(request.form.get('stock_quantity'),      0),
            critical_stock_level = to_int(request.form.get('critical_stock_level'), 5),
            shelf_location      = request.form.get('shelf_location',      '').strip() or None,
            compatible_vehicles = request.form.get('compatible_vehicles', '').strip() or None,
            notes               = request.form.get('notes', '').strip() or None,
        )
        if not p.name:
            flash('Parça adı zorunludur.', 'danger')
            return render_template('stock/form.html', part=None)
        db.session.add(p)
        db.session.flush()
        if p.stock_quantity > 0:
            db.session.add(StockMovement(
                part_id       = p.id,
                movement_type = 'in',
                quantity      = p.stock_quantity,
                reference     = 'İlk giriş',
                user_id       = session['user_id'],
            ))
        log_action('OLUŞTUR', 'parts', p.id, f'Parça: {p.name}')
        db.session.commit()
        flash(f'{p.name} stoka eklendi.', 'success')
        return redirect(url_for('stock.list'))
    return render_template('stock/form.html', part=None)


@stock_bp.route('/stok/<int:id>/duzenle', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def edit(id):
    p = Part.query.filter_by(id=id, deleted_at=None).first_or_404()
    if request.method == 'POST':
        p.name                = request.form.get('name',     '').strip()
        p.category            = request.form.get('category', 'Diğer')
        p.barcode             = request.form.get('barcode',  '').strip() or None
        p.oem_code            = request.form.get('oem_code', '').strip() or None
        p.brand               = request.form.get('brand',    '').strip() or None
        p.supplier            = request.form.get('supplier', '').strip() or None
        p.unit                = request.form.get('unit', 'Adet')
        p.purchase_price      = to_float(request.form.get('purchase_price'), 0)
        p.sale_price          = to_float(request.form.get('sale_price'),     0)
        p.critical_stock_level = to_int(request.form.get('critical_stock_level'), 5)
        p.shelf_location      = request.form.get('shelf_location',      '').strip() or None
        p.compatible_vehicles = request.form.get('compatible_vehicles', '').strip() or None
        p.notes               = request.form.get('notes', '').strip() or None
        log_action('GÜNCELLE', 'parts', p.id, f'Parça güncellendi: {p.name}')
        db.session.commit()
        flash('Parça güncellendi.', 'success')
        return redirect(url_for('stock.list'))
    movements = StockMovement.query.filter_by(part_id=id)\
        .order_by(StockMovement.created_at.desc()).limit(20).all()
    return render_template('stock/form.html', part=p, movements=movements)


@stock_bp.route('/stok/<int:id>/hareket', methods=['POST'])
@login_required
@role_required('admin')
def movement(id):
    p             = Part.query.filter_by(id=id, deleted_at=None).first_or_404()
    movement_type = request.form.get('movement_type')
    qty           = to_int(request.form.get('quantity'), 0)
    if qty <= 0:
        flash('Geçerli bir miktar girin.', 'danger')
        return redirect(url_for('stock.edit', id=id))
    if movement_type == 'out' and p.stock_quantity < qty:
        flash('Yetersiz stok.', 'danger')
        return redirect(url_for('stock.edit', id=id))
    if movement_type == 'in':
        p.stock_quantity += qty
    else:
        p.stock_quantity -= qty
    db.session.add(StockMovement(
        part_id       = id,
        movement_type = movement_type,
        quantity      = qty,
        reference     = request.form.get('reference', ''),
        notes         = request.form.get('notes',     ''),
        user_id       = session['user_id'],
    ))
    check_stock_alerts()
    log_action('STOK HAREKETİ', 'parts', id, f'{movement_type} {qty} adet')
    db.session.commit()
    flash('Stok hareketi kaydedildi.', 'success')
    return redirect(url_for('stock.edit', id=id))


@stock_bp.route('/stok/<int:id>/sil', methods=['POST'])
@login_required
@role_required('admin')
def delete(id):
    p = Part.query.filter_by(id=id, deleted_at=None).first_or_404()
    p.deleted_at = datetime.utcnow()
    log_action('SİL', 'parts', id, f'Parça silindi: {p.name}')
    db.session.commit()
    flash(f'{p.name} silindi.', 'info')
    return redirect(url_for('stock.list'))


@stock_bp.route('/stok/<int:id>/foto-yukle', methods=['POST'])
@login_required
@role_required('admin')
def photo_upload(id):
    p        = Part.query.filter_by(id=id, deleted_at=None).first_or_404()
    files    = request.files.getlist('photo')
    caption  = request.form.get('caption', '')
    uploaded = 0
    for file in files:
        filename = save_upload(file, 'parts', id)
        if filename:
            db.session.add(PartPhoto(part_id=id, filename=filename, caption=caption))
            uploaded += 1
    if uploaded:
        db.session.commit()
        flash(f'{uploaded} fotoğraf yüklendi.', 'success')
    else:
        flash('Geçerli fotoğraf seçilmedi.', 'danger')
    return redirect(url_for('stock.edit', id=id))


@stock_bp.route('/stok/<int:id>/foto-sil/<int:photo_id>', methods=['POST'])
@login_required
@role_required('admin')
def photo_delete(id, photo_id):
    photo = PartPhoto.query.filter_by(id=photo_id, part_id=id).first_or_404()
    delete_upload('parts', id, photo.filename)
    db.session.delete(photo)
    db.session.commit()
    flash('Fotoğraf silindi.', 'info')
    return redirect(url_for('stock.edit', id=id))
